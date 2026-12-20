# -*- coding: utf-8 -*-
"""
groq_判讀.py：用 Groq（免費額度）依 Bingler et al. (2024) 附錄 C.1／C.3／C.4 逐句判讀
=====================================================================================
輸入：英文年報_PDF到句子表.py 產生的 <代號>_句子表.xlsx
      只送「環境句(字典∪FinBERT)」= 1 的句子（沒有跑 FinBERT 時改用「字典句」）。
      每句附上前一句、後一句當上下文（只取「送下一步」= 1 的句子）。
輸出：輸出/LLM判讀/<代號>_LLM判讀.jsonl   每批一行，可中斷續跑
      輸出/LLM判讀/<代號>_LLM判讀.xlsx    句子表加上 LLM_環境、LLM_承諾、LLM_具體 等欄位
      輸出/LLM判讀/_耗時紀錄.csv           每批的秒數、token 數

用法（Windows，e5 環境；API key 先放在環境變數，不要寫進程式）：
  setx GROQ_API_KEY "你的key"          ← 只要設一次，設完要重開命令列視窗
  e5\\Scripts\\python groq_判讀.py --table_dir ..\\輸出\\句子表 --out_dir ..\\輸出\\LLM判讀
  先試 2 批看看：加 --max_batches 2
  不呼叫 API、只估 token：加 --dry_run

免費額度（2026-12 查 console.groq.com/docs/rate-limits）：
  openai/gpt-oss-120b：每分鐘 10 次、每天 100 次、每分鐘 8K token、每天 200K token
  每天的 token 用完時，程式會存檔後停下；隔天執行同一個指令，會從中斷處接著跑。
"""
import argparse
import csv
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import pandas as pd

API_URL = "https://api.groq.com/openai/v1/chat/completions"
HERE = Path(__file__).resolve().parent
CAND_COLS = ["環境句(字典∪FinBERT)", "字典句"]


# ---------------------------------------------------------------- 讀句子表
def load_table(path):
    df = pd.read_excel(path, sheet_name="句子表")
    cand_col = next((c for c in CAND_COLS if c in df.columns), None)
    if cand_col is None:
        sys.exit(f"{path.name} 沒有 {CAND_COLS} 任一欄")
    if cand_col == "字典句":
        print(f"  ⚠ {path.name} 沒有 FinBERT 欄位，只用字典句當候選（建議用 --finbert 重跑句子表）")
    df = df.sort_values("句子編號").reset_index(drop=True)
    return df, cand_col


def build_items(df, cand_col):
    """回傳 [(目標編號, 前句編號或None, 後句編號或None)]，以及 {編號: 句子}"""
    body = df[df["送下一步"] == 1]
    ids = body["句子編號"].tolist()
    text = dict(zip(body["句子編號"], body["英文句子"].astype(str).str.strip()))
    pos = {sid: i for i, sid in enumerate(ids)}
    targets = body.loc[body[cand_col] == 1, "句子編號"].tolist()
    items = []
    for t in targets:
        i = pos[t]
        prev_id = ids[i - 1] if i > 0 else None
        next_id = ids[i + 1] if i + 1 < len(ids) else None
        items.append((t, prev_id, next_id))
    return items, text


def make_user_msg(batch, text):
    """同一批裡相鄰的句子只出現一次；目標標 T、上下文標 C"""
    targets = {t for t, _, _ in batch}
    need = set()
    for t, p, n in batch:
        need.update(x for x in (p, t, n) if x is not None)
    lines = []
    for sid in sorted(need):
        tag = "T" if sid in targets else "C"
        lines.append(f"[{tag} {sid}] {text[sid]}")
    return "\n".join(lines)


def est_tokens(s):
    return int(len(s) / 3.8) + 1  # 英文粗估，約 4 個字元一個 token


# ---------------------------------------------------------------- 呼叫 Groq
class DailyLimit(Exception):
    pass


def call_groq(key, model, system, user, effort, timeout=120):
    import requests

    body = {
        "model": model,
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": user}],
        "temperature": 0,
        "seed": 42,
        "response_format": {"type": "json_object"},
        "max_completion_tokens": 3000,
    }
    if model.startswith("openai/gpt-oss"):
        body["reasoning_effort"] = effort
        body["include_reasoning"] = False
    for attempt in range(6):
        r = requests.post(API_URL, json=body, timeout=timeout,
                          headers={"Authorization": f"Bearer {key}"})
        if r.status_code == 200:
            return r.json(), r.headers
        msg = r.text[:500]
        if r.status_code == 429:
            wait = float(r.headers.get("retry-after", "20") or 20)
            if wait > 600 or re.search(r"per day|\bRPD\b|\bTPD\b", msg, re.I):
                raise DailyLimit(msg)
            print(f"    429 每分鐘額度，等 {wait:.0f} 秒")
            time.sleep(wait + 1)
            continue
        if r.status_code == 400 and "include_reasoning" in body and "include_reasoning" in msg:
            body.pop("include_reasoning")
            continue
        if r.status_code >= 500:
            time.sleep(10 * (attempt + 1))
            continue
        raise RuntimeError(f"HTTP {r.status_code}: {msg}")
    raise RuntimeError("重試 6 次仍失敗")


def pace(headers, next_tokens):
    """依回應標頭控制速度：剩餘的每分鐘 token 不夠下一批就先等"""
    try:
        remain = int(headers.get("x-ratelimit-remaining-tokens", "999999"))
        reset = headers.get("x-ratelimit-reset-tokens", "0s")
        secs = sum(float(v) * {"h": 3600, "m": 60, "s": 1, "ms": 0.001}[u]
                   for v, u in re.findall(r"([\d.]+)(ms|h|m|s)", reset))
    except Exception:
        return
    if remain < next_tokens:
        time.sleep(secs + 1)


# ---------------------------------------------------------------- 檢查輸出
VALID_COM_RULE = {"a", "b"}
VALID_SPE_RULE = {f"N{i}" for i in range(1, 5)} | {f"S{i}" for i in range(1, 5)}


def parse_results(content, want_ids):
    data = json.loads(content)
    rows = data.get("results", data if isinstance(data, list) else [])
    got, problems = {}, []
    for r in rows:
        try:
            sid = int(r.get("id"))
        except Exception:
            continue
        if sid not in want_ids:
            continue
        env, com, spe = r.get("env"), r.get("com"), r.get("spe")
        ok = env in (0, 1)
        if env == 0:
            com = spe = None
            r["com_rule"] = r["spe_rule"] = None
        elif env == 1:
            ok &= com in (0, 1)
            if com == 0:
                spe = None
                r["com_rule"] = r["spe_rule"] = None
            elif com == 1:
                ok &= spe in (0, 1)
        if not ok:
            problems.append(sid)
            continue
        got[sid] = {"id": sid, "env": env, "com": com, "com_rule": r.get("com_rule"),
                    "spe": spe, "spe_rule": r.get("spe_rule")}
    missing = [i for i in want_ids if i not in got]
    return got, missing + problems


# ---------------------------------------------------------------- 主程式
def done_ids(jsonl):
    s = set()
    if jsonl.exists():
        for line in jsonl.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                s.update(r["id"] for r in rec["results"])
    return s


RULES = pd.DataFrame([
    # 欄位, 代碼, 結果, 中文說明, 原文（Bingler et al. 2024 網路附錄）, 出處
    ("LLM_環境", 1, "環境句", "談到氣候變遷或任何環境主題（自然、排放、乾淨能源、化石燃料、能源使用與能源來源、洪水暴風等實體風險）",
     "It is a Yes, if the paragraph includes some wording on a climate-change or environment related topic", "附錄 C.1，p.48"),
    ("LLM_環境", 0, "非環境句", "和氣候政策、氣候變遷或環境主題完全無關；climate／environment 用在非環境意思（汽車空調、組織氣氛、工作環境）也算否〔自訂補充 E1〕",
     "It is a No, if the paragraph is not related to climate policy, climate change or an environmental topic at all.", "附錄 C.1，p.48"),
    ("LLM_承諾依據", "a", "有承諾：已做／已訂", "公司已進行的活動，或已設定、想設定、已達成的目標（回顧型）",
     "business or climate or any other activities undertaken and/or targets that the firm has set, wants to set and/or has already achieved.", "附錄 C.3 a)，p.49"),
    ("LLM_承諾依據", "b", "有承諾：未來打算", "公司尚未進行、但表示很可能在未來實施的活動或目標（前瞻型）",
     "future business or climate targets or any other activities that have not been undertaken, yet, by the firm, but where the firm reports that such activities and targets are likely to be implemented in the future.", "附錄 C.3 b)，p.50"),
    ("LLM_承諾", 0, "無承諾", "句子沒有公司的作為或目標，例如只描述法規、風險、外部趨勢或定義",
     "It is a no if the paragraph does not contain information on actions and/or targets.", "附錄 C.3，p.50"),
    ("LLM_具體依據", "N1", "不具體", "只提供一般事實與說明、問候語，或對政策法規的贊成或批評",
     "If the paragraph only provides general facts and explanations; greetings; approval or criticism of policies or regulations.", "附錄 C.4，p.51"),
    ("LLM_具體依據", "N2", "不具體", "適用所有情況、整個產業或一般公司的通用陳述",
     "General statements that apply to all situations and/or entire sector/ firms in general.", "附錄 C.4，p.51"),
    ("LLM_具體依據", "N3", "不具體", "訂出無形、無法驗證的目標，且沒有說明如何達成",
     "Definition of some intangible, non-verifiable goals, and no elaboration on the ways to achieve them.", "附錄 C.4，p.51"),
    ("LLM_具體依據", "N4", "不具體", "討論一般政策、法規等，但沒有具體說明公司已實施或打算實施什麼",
     "Discussion of general policies, regulations, etc., but not specific to what the company has implemented or plans to implement.", "附錄 C.4，p.52"),
    ("LLM_具體依據", "S1", "具體", "至少一項明確具體的資訊，關於可能影響公司營運、策略或業務特定部分的現在、過去或未來事件或發展",
     "If paragraph entails at least one clear and specific information on current, past and/or future specific events/developments that could impact specifically identified parts of the firms' operations and/or strategy and/or overall business activities.", "附錄 C.4，p.52"),
    ("LLM_具體依據", "S2", "具體", "訂出有形、可驗證的目標，並說明如何追蹤或達成",
     "Definition tangible, verifiable goals, and elaboration on the ways to track/achieve them.", "附錄 C.4，p.52"),
    ("LLM_具體依據", "S3", "具體", "提供明確具體的行動細節，以達成有形且定義清楚的目標",
     "Provide clear and specific details of action to achieve a tangible and clearly defined objective.", "附錄 C.4，p.52"),
    ("LLM_具體依據", "S4", "具體", "提供公司特有的詳細說明，讓讀者更能理解整體揭露的資訊",
     "Provide firm-specific detailed explanations to enable readers to better understand the overall information reported.", "附錄 C.4，p.52"),
    ("CTI", "", "公司分數", "CTI＝不具體承諾句數（承諾＝1 且具體＝0）÷ 承諾句數；越高代表承諾裡空話越多。原作以段落計，本專案以句子計",
     "", "正文式 (1)，p.5"),
    ("說明", "", "", "判斷順序：先判環境 → 環境句才判承諾 → 承諾句才判具體；沒判到的欄位留空。代碼 a／b、N1–N4、S1–S4 是本專案依附錄條文順序加的編號",
     "", "Bingler, Kraus, Leippold & Webersinke (2024), Journal of Banking & Finance 164, 107191"),
], columns=["欄位", "代碼", "結果", "中文說明", "原文", "出處"])


def write_excel(df, jsonl, out_xlsx, model, prompt_name):
    res = {}
    for line in jsonl.read_text(encoding="utf-8").splitlines():
        if line.strip():
            for r in json.loads(line)["results"]:
                res[r["id"]] = r
    cols = {"LLM_環境": "env", "LLM_承諾": "com", "LLM_承諾依據": "com_rule",
            "LLM_具體": "spe", "LLM_具體依據": "spe_rule"}
    for c, k in cols.items():
        df[c] = df["句子編號"].map(lambda i: res.get(i, {}).get(k))
    df["LLM_已判讀"] = df["句子編號"].isin(res).astype(int)
    note = pd.DataFrame({"項目": ["模型", "prompt", "產生時間"],
                         "內容": [model, prompt_name, datetime.now().strftime("%Y-%m-%d %H:%M")]})
    with pd.ExcelWriter(out_xlsx, engine="openpyxl") as w:
        df.to_excel(w, sheet_name="句子表", index=False)
        RULES.to_excel(w, sheet_name="判斷依據說明", index=False)
        note.to_excel(w, sheet_name="說明", index=False)
        ws = w.sheets["判斷依據說明"]
        from openpyxl.styles import Alignment, Font
        for col, wd in zip("ABCDEF", [14, 7, 18, 60, 70, 22]):
            ws.column_dimensions[col].width = wd
        for row in ws.iter_rows():
            for c in row:
                c.alignment = Alignment(wrap_text=True, vertical="top")
        for c in ws[1]:
            c.font = Font(bold=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--table_dir", required=True, help="放 *_句子表.xlsx 的資料夾")
    ap.add_argument("--out_dir", required=True)
    ap.add_argument("--prompt", default=str(HERE / "prompt_CTI_v1.txt"))
    ap.add_argument("--model", default="openai/gpt-oss-120b")
    ap.add_argument("--effort", default="low", choices=["low", "medium", "high"],
                    help="gpt-oss 的推理程度；越高越吃 token")
    ap.add_argument("--batch", type=int, default=25, help="每次呼叫送幾個目標句")
    ap.add_argument("--max_batches", type=int, default=0, help="測試用：最多跑幾批（0＝不限）")
    ap.add_argument("--only", default="", help="只跑檔名含這段文字的句子表，例如 TW0002409000")
    ap.add_argument("--dry_run", action="store_true", help="不呼叫 API，只估算批數與 token")
    args = ap.parse_args()

    system = Path(args.prompt).read_text(encoding="utf-8")
    prompt_name = Path(args.prompt).name
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    key = os.environ.get("GROQ_API_KEY", "")
    if not args.dry_run and not key:
        sys.exit("找不到環境變數 GROQ_API_KEY。先執行：setx GROQ_API_KEY \"你的key\"，再重開命令列視窗。")

    tables = sorted(p for p in Path(args.table_dir).glob("*_句子表.xlsx")
                    if not p.name.startswith("~$") and args.only in p.name)
    if not tables:
        sys.exit(f"{args.table_dir} 裡沒有 *_句子表.xlsx")

    log_path = out_dir / "_耗時紀錄.csv"
    new_log = not log_path.exists()
    logf = open(log_path, "a", newline="", encoding="utf-8-sig")
    logw = csv.writer(logf)
    if new_log:
        logw.writerow(["時間", "檔案", "批次", "目標句數", "秒數", "輸入token", "快取token",
                       "輸出token", "模型", "prompt", "狀態"])

    sys_tok = est_tokens(system)
    total_batches = 0
    grand = {"targets": 0, "tokens": 0}
    try:
        for tp in tables:
            code = tp.name.replace("_句子表.xlsx", "")
            df, cand_col = load_table(tp)
            items, text = build_items(df, cand_col)
            jsonl = out_dir / f"{code}_LLM判讀.jsonl"
            finished = done_ids(jsonl)
            todo = [it for it in items if it[0] not in finished]
            batches = [todo[i:i + args.batch] for i in range(0, len(todo), args.batch)]
            print(f"\n{code}：候選 {len(items)} 句，已完成 {len(finished)}，待判 {len(todo)}（{len(batches)} 批）")

            if args.dry_run:
                toks = [sys_tok + est_tokens(make_user_msg(b, text)) + 40 * len(b) for b in batches]
                print(f"  估計每批約 {sum(toks)/max(len(toks),1):,.0f} token（系統 prompt {sys_tok:,}），"
                      f"本檔共約 {sum(toks):,} token（未扣快取）")
                if batches:
                    print("  第一批送出的內容（前 600 字）：\n" + make_user_msg(batches[0], text)[:600])
                grand["targets"] += len(todo)
                grand["tokens"] += sum(toks)
                continue

            for bi, batch in enumerate(batches, 1):
                if args.max_batches and total_batches >= args.max_batches:
                    break
                user = make_user_msg(batch, text)
                want = [t for t, _, _ in batch]
                t0 = time.time()
                resp, headers = call_groq(key, args.model, system, user, args.effort)
                got, bad = parse_results(resp["choices"][0]["message"]["content"], want)
                if bad:  # 有漏判或格式錯，只重送那幾句一次
                    sub = [it for it in batch if it[0] in bad]
                    r2, headers = call_groq(key, args.model, system, make_user_msg(sub, text), args.effort)
                    g2, bad = parse_results(r2["choices"][0]["message"]["content"], [s for s, _, _ in sub])
                    got.update(g2)
                secs = time.time() - t0
                u = resp.get("usage", {})
                cached = (u.get("prompt_tokens_details") or {}).get("cached_tokens", 0)
                with open(jsonl, "a", encoding="utf-8") as f:
                    f.write(json.dumps({"batch_time": datetime.now().isoformat(timespec="seconds"),
                                        "model": args.model, "prompt": prompt_name,
                                        "results": list(got.values()), "failed": bad},
                                       ensure_ascii=False) + "\n")
                logw.writerow([datetime.now().strftime("%Y-%m-%d %H:%M:%S"), code, bi, len(batch),
                               round(secs, 1), u.get("prompt_tokens"), cached,
                               u.get("completion_tokens"), args.model, prompt_name,
                               "ok" if not bad else f"失敗 {len(bad)} 句"])
                logf.flush()
                total_batches += 1
                print(f"  批 {bi}/{len(batches)}：{len(got)}/{len(batch)} 句，{secs:.1f} 秒，"
                      f"token {u.get('total_tokens')}（快取 {cached}）")
                pace(headers, sys_tok + est_tokens(user) + 1500)

            if jsonl.exists():
                write_excel(df, jsonl, out_dir / f"{code}_LLM判讀.xlsx", args.model, prompt_name)
                print(f"  → {code}_LLM判讀.xlsx")
            if args.max_batches and total_batches >= args.max_batches:
                print("\n已達 --max_batches，停止。")
                break
    except DailyLimit as e:
        print("\n今天的免費額度用完了（每日上限）。已判的結果都存好了；"
              "明天執行同一個指令，會從中斷處接著跑。\n" + str(e)[:300])
    finally:
        logf.close()

    if args.dry_run:
        days = grand["tokens"] / 200_000
        print(f"\n合計待判 {grand['targets']:,} 句，約 {grand['tokens']:,} token；"
              f"以每天 200K token 計約 {days:.1f} 天（系統 prompt 若命中快取會更少）")


if __name__ == "__main__":
    main()

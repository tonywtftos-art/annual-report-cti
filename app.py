# -*- coding: utf-8 -*-
"""
年報「說到」與「做到」：上傳英文年報 PDF，自動算出 CTI
啟動：雙擊「啟動網頁.bat」，瀏覽器會自動打開。
流程：PDF → 句子表（字典 ∪ FinBERT）→ Groq 依 Bingler 附錄 C.1/C.3/C.4 判讀 → CTI
"""
import importlib.util
import os
import subprocess
import sys
import time
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent
PIPE = ROOT / "pipeline"
LLM = ROOT / "llm"
PDF_DIR = ROOT / "樣本年報"
TABLE_DIR = ROOT / "輸出" / "句子表"
JUDGE_DIR = ROOT / "輸出" / "LLM判讀"
for d in (PDF_DIR, TABLE_DIR, JUDGE_DIR):
    d.mkdir(parents=True, exist_ok=True)


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


G = load_module(LLM / "groq_判讀.py", "groq_judge")
C = load_module(LLM / "CTI計算.py", "cti_calc")
NAMES = dict(pd.read_csv(LLM / "公司名稱.csv", dtype=str).values) if (LLM / "公司名稱.csv").exists() else {}

st.set_page_config(page_title="年報 CTI 判讀", page_icon="📄", layout="wide")
st.title("年報「說到」與「做到」：CTI 自動判讀")
st.caption("上傳英文年報 PDF → 字典＋FinBERT 篩環境句 → LLM 依 Bingler et al. (2024) 附錄 C.1／C.3／C.4 判讀 → "
           "CTI＝不具體承諾句 ÷ 承諾句")

# ---------------------------------------------------------------- 側欄設定
with st.sidebar:
    st.header("設定")
    key = os.environ.get("GROQ_API_KEY", "")
    if key:
        st.success("已讀到 GROQ_API_KEY")
    else:
        key = st.text_input("Groq API key（只存在這次開啟的頁面，不會存檔）", type="password")
    model = st.selectbox("模型", ["openai/gpt-oss-120b", "openai/gpt-oss-20b"],
                         help="同一個研究裡請固定用同一個模型")
    prompt_files = sorted(p.name for p in LLM.glob("prompt_*.txt"))
    prompt_name = st.selectbox("判讀規則（prompt）", prompt_files, index=len(prompt_files) - 1)
    use_finbert = st.checkbox("篩句時加跑 FinBERT", value=True, key="fb")
    batch = st.number_input("每批句數", 5, 40, 25)
    st.caption("免費額度：每天約 200K token、100 次呼叫。額度用完會自動停，隔天再按一次「開始」會接著跑。")

# ---------------------------------------------------------------- 選 PDF
tab_up, tab_old = st.tabs(["上傳新的 PDF", "選已經上傳過的"])
pdf_path = None
with tab_up:
    up = st.file_uploader("英文年報 PDF（檔名建議用「代號_年度.pdf」，例如 TW0001731008_2024.pdf）", type="pdf")
    if up is not None:
        pdf_path = PDF_DIR / Path(up.name).name
        if not pdf_path.exists() or pdf_path.stat().st_size != up.size:
            pdf_path.write_bytes(up.getbuffer())
        st.info(f"已存到 樣本年報\\{pdf_path.name}")
with tab_old:
    olds = sorted(p.name for p in PDF_DIR.glob("*.pdf"))
    pick = st.selectbox("樣本年報資料夾裡的 PDF", ["（不選）"] + olds, key="pick")
    if pick != "（不選）" and up is None:
        pdf_path = PDF_DIR / pick

if pdf_path is None:
    st.stop()

code = pdf_path.stem
company = NAMES.get(code[:12], "")
table_path = TABLE_DIR / f"{code}_句子表.xlsx"
jsonl = JUDGE_DIR / f"{code}_LLM判讀.jsonl"
judged_xlsx = JUDGE_DIR / f"{code}_LLM判讀.xlsx"

st.subheader(f"{company} {code}".strip())
c1, c2, c3 = st.columns(3)
c1.metric("① 句子表", "已完成" if table_path.exists() else "未做")
n_done = len(G.done_ids(jsonl)) if jsonl.exists() else 0
m2, m3 = c2.empty(), c3.empty()
m2.metric("② LLM 已判句數", n_done)
m3.metric("③ CTI", "—")
redo_table = st.checkbox("重做句子表", value=False, disabled=not table_path.exists())
go = st.button("開始", type="primary", key="go")


# ---------------------------------------------------------------- 結果顯示
def show_result():
    if not judged_xlsx.exists():
        return
    row, ex = C.one_company(judged_xlsx)
    m2.metric("② LLM 已判句數", len(G.done_ids(jsonl)))
    m3.metric("③ CTI", "—" if row["CTI"] is None else f"{row['CTI']:.2f}")
    st.markdown("### 結果")
    m = st.columns(5)
    m[0].metric("候選句", row["候選句數（字典∪FinBERT）"])
    m[1].metric("LLM 判為環境句", row["LLM環境句數"])
    m[2].metric("承諾句", row["承諾句數"])
    m[3].metric("不具體承諾", row["不具體承諾句數"])
    m[4].metric("CTI", "—" if row["CTI"] is None else f"{row['CTI']:.2f}")
    st.caption("CTI 越高，代表公司的環境承諾裡，講得不具體的比例越高。"
               f"承諾中已做或已訂 {row['　已做或已訂（C.3 a）']} 句、未來打算 {row['　未來打算（C.3 b）']} 句。")
    df = pd.read_excel(judged_xlsx, sheet_name="句子表")
    df = df[df["LLM_已判讀"] == 1]
    lab = {1: "是", 0: "否"}
    view = pd.DataFrame({
        "句子編號": df["句子編號"],
        "英文句子": df["英文句子"],
        "環境": df["LLM_環境"].map(lab),
        "承諾": df["LLM_承諾"].map(lab),
        "承諾依據": df["LLM_承諾依據"],
        "具體": df["LLM_具體"].map(lab),
        "具體依據": df["LLM_具體依據"],
    })
    only = st.radio("顯示", ["不具體承諾（空話）", "具體承諾", "全部承諾", "全部已判讀"], horizontal=True)
    if only == "不具體承諾（空話）":
        view = view[(view["承諾"] == "是") & (view["具體"] == "否")]
    elif only == "具體承諾":
        view = view[(view["承諾"] == "是") & (view["具體"] == "是")]
    elif only == "全部承諾":
        view = view[view["承諾"] == "是"]
    st.dataframe(view, hide_index=True, width="stretch", height=420)
    st.caption("承諾依據：a＝已做／已訂／已達成，b＝未來打算（附錄 C.3）。"
               "具體依據：N1–N4 不具體、S1–S4 具體（附錄 C.4 條件順序）。")
    st.download_button("下載判讀結果 Excel", judged_xlsx.read_bytes(), file_name=judged_xlsx.name)


# ---------------------------------------------------------------- 執行
def run_table():
    cmd = [sys.executable, "-u", str(PIPE / "英文年報_PDF到句子表.py"), "--pdf", str(pdf_path),
           "--out_dir", str(TABLE_DIR), "--dict_dir", str(PIPE / "Dict_E")]
    if use_finbert:
        cmd.append("--finbert")
    box = st.empty()
    lines = []
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    p = subprocess.Popen(cmd, cwd=PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, encoding="utf-8", errors="replace", env=env)
    for line in p.stdout:
        lines.append(line.rstrip())
        box.code("\n".join(lines[-15:]))
    p.wait()
    return p.returncode == 0 and table_path.exists()


def run_llm():
    system = (LLM / prompt_name).read_text(encoding="utf-8")
    df, cand_col = G.load_table(table_path)
    items, text = G.build_items(df, cand_col)
    finished = G.done_ids(jsonl)
    todo = [it for it in items if it[0] not in finished]
    batches = [todo[i:i + batch] for i in range(0, len(todo), batch)]
    st.write(f"候選環境句 {len(items)} 句（{cand_col}），已判 {len(finished)} 句，這次要判 {len(todo)} 句，共 {len(batches)} 批。")
    if not batches:
        return True
    bar = st.progress(0.0, text="開始判讀…")
    tok_used = [0]
    t_start = time.time()
    import json
    from datetime import datetime
    for bi, b in enumerate(batches, 1):
        want = [t for t, _, _ in b]
        user = G.make_user_msg(b, text)
        try:
            resp, headers = G.call_groq(key, model, system, user, "low")
            got, bad = G.parse_results(resp["choices"][0]["message"]["content"], want)
            if bad:
                sub = [it for it in b if it[0] in bad]
                r2, headers = G.call_groq(key, model, system, G.make_user_msg(sub, text), "low")
                g2, bad = G.parse_results(r2["choices"][0]["message"]["content"], [s for s, _, _ in sub])
                got.update(g2)
        except G.DailyLimit:
            if jsonl.exists():
                G.write_excel(df, jsonl, judged_xlsx, model, prompt_name)
            st.warning("今天的免費額度用完了。已判的句子都存好了，明天再按一次「開始」會接著跑。")
            return False
        except Exception as e:
            if jsonl.exists():
                G.write_excel(df, jsonl, judged_xlsx, model, prompt_name)
            st.error(f"呼叫 Groq 失敗（已判的句子都存好了，修正後再按「開始」會接著跑）：{str(e)[:400]}")
            return False
        with open(jsonl, "a", encoding="utf-8") as f:
            f.write(json.dumps({"batch_time": datetime.now().isoformat(timespec="seconds"), "model": model,
                                "prompt": prompt_name, "results": list(got.values()), "failed": bad},
                               ensure_ascii=False) + "\n")
        u = resp.get("usage", {})
        cached = (u.get("prompt_tokens_details") or {}).get("cached_tokens", 0) or 0
        used = (u.get("total_tokens") or 0) - cached
        tok_used[0] += used
        log = JUDGE_DIR / "_耗時紀錄.csv"
        new = not log.exists()
        with open(log, "a", encoding="utf-8-sig") as f:
            if new:
                f.write("時間,檔案,批次,目標句數,輸入token,快取token,輸出token,計入額度token,模型,prompt\n")
            f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S},{code},{bi},{len(b)},{u.get('prompt_tokens')},{cached},"
                    f"{u.get('completion_tokens')},{used},{model},{prompt_name}\n")
        el = time.time() - t_start
        left = el / bi * (len(batches) - bi)
        bar.progress(bi / len(batches), text=f"第 {bi}/{len(batches)} 批完成，已用 {el/60:.1f} 分鐘，約剩 {left/60:.1f} 分鐘；"
                     f"這次已用 {tok_used[0]:,} token（約每日額度 {tok_used[0]/2000:.0f}%）")
        G.pace(headers, G.est_tokens(system) + G.est_tokens(user) + 1500)
    G.write_excel(df, jsonl, judged_xlsx, model, prompt_name)
    return True


if go:
    if not key:
        st.error("請先在左邊填 Groq API key，或用 setx GROQ_API_KEY 設定後重新啟動網頁。")
        st.stop()
    if redo_table or not table_path.exists():
        with st.status("① 轉句子表：PDF → 文字 → 切句 → 字典＋FinBERT 篩環境句（約 3～5 分鐘）", expanded=True) as s:
            ok = run_table()
            s.update(label="① 句子表完成" if ok else "① 句子表失敗，請看上面的訊息", state="complete" if ok else "error")
        if not ok:
            st.stop()
    with st.status("② LLM 判讀：環境 → 承諾 → 具體", expanded=True) as s:
        ok = run_llm()
        s.update(label="② 判讀完成" if ok else "② 暫停（額度用完）", state="complete" if ok else "error")

show_result()

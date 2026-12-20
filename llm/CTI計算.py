# -*- coding: utf-8 -*-
"""
CTI計算.py：依 Bingler et al. (2024) 式 (1) 算每家公司的 cheap talk 指數
=========================================================================
CTI ＝ 不具體的承諾句數 ÷ 全部承諾句數（原作以段落計，本專案以句子計）

輸入：輸出/LLM判讀/<代號>_LLM判讀.xlsx（groq_判讀.py 的結果）
輸出：輸出/CTI結果.xlsx、輸出/CTI結果.csv、輸出/CTI結果.json（給網頁用）

用法：
  e5\\Scripts\\python CTI計算.py --in_dir ..\\輸出\\LLM判讀 --out ..\\輸出\\CTI結果
  可加 --names 公司名稱對照.csv（兩欄：代號,公司），網頁上會顯示公司名
"""
import argparse
import json
from pathlib import Path

import pandas as pd


def one_company(path):
    df = pd.read_excel(path, sheet_name="句子表")
    code = path.name.replace("_LLM判讀.xlsx", "")
    cand = df[df["LLM_已判讀"] == 1]
    env = cand[cand["LLM_環境"] == 1]
    com = env[env["LLM_承諾"] == 1]
    spec = com[com["LLM_具體"] == 1]
    nonspec = com[com["LLM_具體"] == 0]
    n_com = len(com)
    row = {
        "代號": code,
        "候選句數（字典∪FinBERT）": len(cand),
        "LLM環境句數": len(env),
        "承諾句數": n_com,
        "　已做或已訂（C.3 a）": int((com["LLM_承諾依據"] == "a").sum()),
        "　未來打算（C.3 b）": int((com["LLM_承諾依據"] == "b").sum()),
        "具體承諾句數": len(spec),
        "不具體承諾句數": len(nonspec),
        "CTI": round(len(nonspec) / n_com, 4) if n_com else None,
        "環境句中承諾比例": round(n_com / len(env), 4) if len(env) else None,
    }
    for k in ["N1", "N2", "N3", "N4", "S1", "S2", "S3", "S4"]:
        row[f"依據{k}"] = int((com["LLM_具體依據"] == k).sum())
    examples = {
        "不具體承諾": nonspec["英文句子"].astype(str).head(5).tolist(),
        "具體承諾": spec["英文句子"].astype(str).head(5).tolist(),
    }
    return row, examples


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in_dir", required=True)
    ap.add_argument("--out", required=True, help="輸出檔名（不含副檔名）")
    ap.add_argument("--names", default="", help="代號,公司 對照 csv（選用）")
    args = ap.parse_args()

    files = sorted(p for p in Path(args.in_dir).glob("*_LLM判讀.xlsx") if not p.name.startswith("~$"))
    rows, ex = [], {}
    for p in files:
        r, e = one_company(p)
        rows.append(r)
        ex[r["代號"]] = e
    out = pd.DataFrame(rows)
    if args.names:
        names = pd.read_csv(args.names, dtype=str)
        out.insert(1, "公司", out["代號"].str[:12].map(dict(zip(names.iloc[:, 0], names.iloc[:, 1]))))
    out = out.sort_values("CTI", ascending=False, na_position="last")

    base = Path(args.out)
    base.parent.mkdir(parents=True, exist_ok=True)
    note = pd.DataFrame({"說明": [
        "CTI＝不具體承諾句數÷承諾句數；越高代表承諾裡空話越多（Bingler et al. 2024 式 1）",
        "承諾依附錄 C.3（已做、已訂、未來打算都算）；具體依附錄 C.4",
        "原作以段落為單位，本專案以單句＋前後各一句為單位",
        "依據 N1–N4＝不具體條件，S1–S4＝具體條件，編號依附錄 C.4 順序",
    ]})
    with pd.ExcelWriter(base.with_suffix(".xlsx")) as w:
        out.to_excel(w, sheet_name="CTI", index=False)
        note.to_excel(w, sheet_name="說明", index=False)
    out.to_csv(base.with_suffix(".csv"), index=False, encoding="utf-8-sig")
    base.with_suffix(".json").write_text(
        json.dumps({"companies": out.where(out.notna(), None).to_dict("records"), "examples": ex},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    print(out[["代號", "LLM環境句數", "承諾句數", "不具體承諾句數", "CTI"]].to_string(index=False))
    print(f"\n→ {base.with_suffix('.xlsx')}")


if __name__ == "__main__":
    main()

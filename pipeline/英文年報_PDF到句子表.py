#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
英文年報_PDF到句子表.py
=======================
英文年報 PDF → 句子表 → 篩環境句（字典，可選加 FinBERT）一支跑完。
2026-10-23 以友達 2025 英文年報建立，流程與依據見「切句流程說明.docx」。

流程
----
① PDF 轉 txt：pdf_to_txt_CN_表格修正.py（舊轉檔＋四個表格修正），表格一列轉成「欄名: 內容; 欄名: 內容」
② 表格列分流（B3）：拿掉欄名後符合任一條 → 數據列（另存，不進下一步）
     數字字元 ÷ 非空白字元 > 25%（Loughran & McDonald 2011 的表格門檻）
     英文字 < 6 個（自訂）
     整列沒有動詞（自訂；用 spaCy 詞性標註，沒裝 spaCy 就略過這條）
③ B2 接行＋標結構：只用 B2 的「把斷行接回同一段」「標 HEADING/TOC/INDEX/LIST/BODY」「判斷送不送下一步」；
   B2 自己的切句規則不用
④ PySBD 切句：內文每段切句；表格句子列 60 字以內整列一句，超過 60 字用 PySBD 切開，
   每句前面加項目欄前 12 個字
⑤ 篩環境句：字典（沿用 字典篩永續句.py；預設只用環境詞＝Dict 1～3＋Dict 4 標為 E 的詞，
   2026-10-24 改，見 keep_env_terms）；加 --finbert 再跑 finbert-esg，兩者取聯集

需要的檔（都放在 D:\E5test，跟這支同一層）
------------------------------------------
  pdf_to_txt_CN_表格修正.py、E5_B2_自己版.py、B2_sentence_splitter_切句規則.py、字典篩永續句.py、Dict\

需要的套件（第一次先裝）
------------------------
  e5\Scripts\pip install pysbd spacy nltk
  e5\Scripts\python -m spacy download en_core_web_sm

用法（在 D:\E5test 底下）
------------------------
  一份：
    e5\Scripts\python 英文年報_PDF到句子表.py --pdf "5組四向對照\英文年報\TW0002409000_2025.pdf" --out_dir "PySBD句子表"
  整個資料夾：
    e5\Scripts\python 英文年報_PDF到句子表.py --pdf_dir "5組四向對照\英文年報" --out_dir "PySBD句子表"
  加跑 FinBERT（會比較久）：
    ... --finbert
  已經有句子表（含 FinBERT 結果），只想用新字典重算字典句與聯集（不重轉檔、不重跑 FinBERT）：
    e5\Scripts\python 英文年報_PDF到句子表.py --redict "PySBD句子表\TW0002409000_2025_句子表.xlsx"
    → 另存成 <原檔名>_字典E版.xlsx

每份 PDF 輸出（放在 --out_dir）
------------------------------
  <代碼>.txt                 轉檔結果（含表格轉成的句子）
  _表格\<代碼>_表格.txt       轉檔程式另存的表格原貌
  <代碼>_句子表.xlsx          摘要／句子表／表格數據列／重切的表格
  <代碼>_句子表_EN.csv        送下一步的句子（句子編號、英文句子、B2結構），格式同舊流程
"""

import argparse
import importlib.util
import re
import sys
from pathlib import Path

import pandas as pd

BASE = Path(__file__).resolve().parent

LM_NUM_RATIO = 0.25        # Loughran & McDonald (2011, JF) 網路附錄：非空白字元超過 25% 是數字的表格移除
MIN_WORDS_ROW = 6          # 自訂：拿掉欄名後英文字少於 6 個 → 數據列
LONG_ROW_WORDS = 60        # 自訂：表格句子列超過 60 字才切開
LABEL_WORDS = 12           # 自訂：切開後每句前面掛的項目欄字數

KEY_RE = re.compile(r"(^|; )[^:;]{1,60}: ")


def load_module(path: Path, name: str):
    if not path.exists():
        sys.exit(f"找不到 {path}")
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# ② 表格列分流（B3）
# ---------------------------------------------------------------------------
def make_b3(nlp_pos):
    def classify(row_text: str):
        body = KEY_RE.sub(r"\1", row_text)
        nonblank = re.sub(r"\s", "", body)
        n_digit = len(re.findall(r"\d", body))
        why = []
        if n_digit / max(1, len(nonblank)) > LM_NUM_RATIO:
            why.append("數字>25%")
        if len(re.findall(r"[A-Za-z]{2,}", body)) < MIN_WORDS_ROW:
            why.append(f"英文字<{MIN_WORDS_ROW}")
        if nlp_pos is not None and not any(t.pos_ in ("VERB", "AUX") for t in nlp_pos(body)):
            why.append("無動詞")
        return ("表格數據列" if why else "表格句子列"), "、".join(why)
    return classify


# ---------------------------------------------------------------------------
# ①～④ 一份 PDF → 句子表
# ---------------------------------------------------------------------------
def pdf_to_rows(pdf: Path, out_dir: Path, conv, pipe, seg, b3):
    B2 = pipe.B2
    conv.TABLE_SENTS_LOG.clear()
    conv.REGRID_LOG.clear()
    txt = out_dir / f"{pdf.stem}.txt"
    conv.convert_pdf_to_txt(pdf, txt, verbose=True, overwrite=True)
    if not txt.exists():
        print(f"  轉檔失敗：{pdf.name}")
        return None, None, None
    regrid = [{"頁": p, "原列數": a, "重切後列數": b} for p, a, b in conv.REGRID_LOG]

    lines = txt.read_text(encoding="utf-8").split("\n")
    heads = {re.sub(r"\s+", " ", t)[:60] for t in conv.TABLE_SENTS_LOG}
    is_tab = [bool(l.strip()) and re.sub(r"\s+", " ", B2.normalize_line(l))[:60] in heads for l in lines]

    split = lambda t: [s.strip() for s in seg.segment(t) if s.strip()]
    rows = []

    # 表格列：② 分流＋④ 切句
    for i, (l, t) in enumerate(zip(lines, is_tab), start=1):
        if not t:
            continue
        text = B2.normalize_line(l)
        kind, why = b3(text)
        if kind == "表格數據列":
            rows.append(dict(txt行=i, 來源=kind, B2結構="TABLE", 英文句子=text, 送下一步=0, 數據列原因=why))
            continue
        if len(text.split()) <= LONG_ROW_WORDS:
            rows.append(dict(txt行=i, 來源=kind, B2結構="TABLE", 英文句子=text, 送下一步=1, 數據列原因=""))
            continue
        label, _, rest = text.partition("; ")
        if not rest:
            label, rest = "", text
        label = " ".join(label.split()[:LABEL_WORDS])
        for s in split(rest):
            rows.append(dict(txt行=i, 來源="表格句子列(長列切開)", B2結構="TABLE",
                             英文句子=f"{label} — {s}" if label else s, 送下一步=1, 數據列原因=""))

    # 內文：③ B2 接行＋標結構（表格列先挖空、保留行號）＋④ PySBD 切句
    masked = ["" if t else l for l, t in zip(lines, is_tab)]
    blocks, _ = pipe.repair_lines_lang(masked, "en")
    for b in blocks:
        if b["type"] == "BLANK":
            continue
        for s in (split(b["text"]) or [b["text"].strip()]):
            rows.append(dict(txt行=b["start_line"], 來源="內文", B2結構=b["type"], 英文句子=s,
                             送下一步=int(B2.candidate_keep(s, b["type"])), 數據列原因=""))

    df = pd.DataFrame(rows).sort_values("txt行", kind="stable").reset_index(drop=True)
    df.insert(0, "句子編號", range(1, len(df) + 1))
    df["字數"] = df["英文句子"].str.split().str.len()
    return df, regrid, txt


# ---------------------------------------------------------------------------
# ⑤ 篩環境句
# ---------------------------------------------------------------------------
def keep_env_terms(terms, dict_dir: Path, norm_term):
    """★ 2026-10-24：只留環境詞。
    Dict 4（Lin et al. 2024）是「環境＋社會」字典，友達 2025 實測：聯集 837 句中有 330 句只命中社會詞
    （information security、human rights、gender…），全是雜訊。
    規則：Dict 1～3 都是環境／氣候字典，全部保留；Dict 4 只留「E或S」欄為 E 的詞，
    S（社會）與 E&S（一般 E&S 用語，如 esg、sustainable development）不用。
    一個詞同時出現在 Dict 1～3 與 Dict 4 時，因為 Dict 1～3 而保留。"""
    x = [p for p in dict_dir.iterdir() if re.match(r"(?i)dict\s*4", p.name) and p.suffix.lower() == ".xlsx"
         and not p.name.startswith("~$")]
    if not x:
        print("注意：找不到 Dict 4 的 xlsx（需要「E或S」欄），字典維持全部詞。")
        return terms
    d4 = pd.read_excel(x[0], sheet_name="Dict4全部")
    es = {}
    for t, lab in zip(d4["詞"], d4["E或S"]):
        es[norm_term(t)] = str(lab).strip().upper()
    out = {}
    for t, info in terms.items():
        others = info["dicts"] - {"Dict4"}
        if others or es.get(t) == "E":
            out[t] = info
    print(f"只用環境詞：{len(terms)} → {len(out)} 個詞（拿掉 Dict 4 的社會詞與一般 E&S 用語）。")
    return out


def add_dict(df, terms, matcher):
    hit_terms, hit_dicts = [], []
    for keep, s in zip(df["送下一步"], df["英文句子"]):
        u = list(dict.fromkeys(matcher.find(s))) if keep == 1 else []
        hit_terms.append("；".join(u))
        hit_dicts.append("、".join(sorted({d for t in u for d in terms[t]["dicts"]})))
    df["命中的詞"] = hit_terms
    df["命中哪本字典"] = hit_dicts
    df["字典句"] = (df["命中的詞"] != "").astype(int)
    return df


def add_finbert(df, batch=32):
    import torch
    from transformers import AutoTokenizer, AutoModelForSequenceClassification
    name = "yiyanghkust/finbert-esg"
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    tok = AutoTokenizer.from_pretrained(name)
    model = AutoModelForSequenceClassification.from_pretrained(name).to(dev).eval()
    idx = df.index[df["送下一步"] == 1].tolist()
    texts = df.loc[idx, "英文句子"].tolist()
    labels, probs, env = [], [], []
    env_id = [k for k, v in model.config.id2label.items() if v.lower().startswith("env")][0]
    for i in range(0, len(texts), batch):
        enc = tok(texts[i:i + batch], padding=True, truncation=True, max_length=512, return_tensors="pt").to(dev)
        with torch.no_grad():
            p = torch.softmax(model(**enc).logits, dim=-1).cpu()
        for row in p:
            k = int(row.argmax())
            labels.append(model.config.id2label[k])
            probs.append(round(float(row[k]), 4))
            env.append(round(float(row[env_id]), 4))
        print(f"  FinBERT {min(i + batch, len(texts))}/{len(texts)}", end="\r", flush=True)
    print()
    df["esg_標籤"], df["esg_機率"], df["esg_Environmental機率"] = "", None, None
    df.loc[idx, "esg_標籤"] = labels
    df.loc[idx, "esg_機率"] = probs
    df.loc[idx, "esg_Environmental機率"] = env
    df["環境句(字典∪FinBERT)"] = ((df["字典句"] == 1) | (df["esg_標籤"] == "Environmental")).astype(int)
    return df


def summary(df, regrid, use_fb):
    K = df[df["送下一步"] == 1]
    s = [["全部句數", len(df)],
         ["送下一步", len(K)],
         ["　其中內文", int((K["來源"] == "內文").sum())],
         ["　其中表格句子列", int(K["來源"].str.startswith("表格句子列").sum())],
         ["表格數據列（另存）", int((df["來源"] == "表格數據列").sum())],
         ["重切的表格數", len(regrid)],
         ["字典句", int(K["字典句"].sum())]]
    if use_fb:
        s += [["FinBERT 判 Environmental", int((K["esg_標籤"] == "Environmental").sum())],
              ["環境句（字典∪FinBERT）", int(K["環境句(字典∪FinBERT)"].sum())]]
    return pd.DataFrame(s, columns=["項目", "數字"])


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--redict", help="既有的 _句子表.xlsx：只用新字典重算字典句與聯集")
    g.add_argument("--pdf", help="一份英文 PDF")
    g.add_argument("--pdf_dir", help="放英文 PDF 的資料夾（裡面每個 .pdf 都跑）")
    ap.add_argument("--out_dir", default="PySBD句子表")
    ap.add_argument("--finbert", action="store_true", help="加跑 finbert-esg，和字典取聯集")
    ap.add_argument("--conv", default=str(BASE / "pdf_to_txt_CN_表格修正.py"))
    ap.add_argument("--pipeline", default=str(BASE / "E5_B2_自己版.py"))
    ap.add_argument("--b2", default=str(BASE / "B2_sentence_splitter_切句規則.py"))
    ap.add_argument("--v1", default=str(BASE / "字典篩永續句.py"))
    ap.add_argument("--dict_dir", default=str(BASE / "Dict"))
    ap.add_argument("--dict_scope", choices=["E", "all"], default="E",
                    help="E＝只用環境詞（預設：Dict 1～3 全部＋Dict 4 標為 E 的詞）；all＝舊做法，Dict 4 的社會詞也用")
    args = ap.parse_args()


    conv = load_module(Path(args.conv), "conv_fixed")
    pipe = load_module(Path(args.pipeline), "e5_b2_self")
    pipe.B2 = pipe.load_b2_module(Path(args.b2))
    v1 = load_module(Path(args.v1), "dict_v1")
    terms, used = v1.load_dicts(Path(args.dict_dir))
    print(f"讀了字典：{used}，共 {len(terms)} 個詞。")
    if args.dict_scope == "E":
        terms = keep_env_terms(terms, Path(args.dict_dir), v1.norm_term)
    matcher = v1.Matcher(terms, v1.get_lemmatizer())

    if args.redict:
        src = Path(args.redict)
        xl = pd.read_excel(src, sheet_name=None, keep_default_na=False)
        df = xl["句子表"]
        df["送下一步"] = pd.to_numeric(df["送下一步"], errors="coerce").fillna(0).astype(int)
        df = add_dict(df, terms, matcher)
        use_fb = "esg_標籤" in df.columns
        if use_fb:
            df["環境句(字典∪FinBERT)"] = ((df["字典句"] == 1) | (df["esg_標籤"] == "Environmental")).astype(int)
        regrid = xl["重切的表格"].to_dict("records") if "重切的表格" in xl else []
        summ = summary(df, regrid, use_fb)
        out = src.with_name(src.stem + "_字典E版.xlsx")
        with pd.ExcelWriter(out) as w:
            summ.to_excel(w, sheet_name="摘要", index=False)
            df.to_excel(w, sheet_name="句子表", index=False)
            df[df["來源"] == "表格數據列"].to_excel(w, sheet_name="表格數據列", index=False)
            pd.DataFrame(regrid).to_excel(w, sheet_name="重切的表格", index=False)
        print(summ.to_string(index=False))
        print(f"  → {out}")
        return

    pdfs = [Path(args.pdf)] if args.pdf else sorted(Path(args.pdf_dir).glob("*.pdf"))
    if not pdfs:
        sys.exit("找不到任何 PDF")
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    import pysbd
    seg = pysbd.Segmenter(language="en", clean=False)
    try:
        import spacy
        nlp_pos = spacy.load("en_core_web_sm", disable=["parser", "ner", "lemmatizer"])
    except Exception:
        nlp_pos = None
        print("注意：沒有 spaCy 或 en_core_web_sm，表格數據列的「無動詞」規則略過。")
    b3 = make_b3(nlp_pos)

    for pdf in pdfs:
        print(f"\n=== {pdf.name} ===")
        df, regrid, txt = pdf_to_rows(pdf, out_dir, conv, pipe, seg, b3)
        if df is None:
            continue
        df = add_dict(df, terms, matcher)
        if args.finbert:
            df = add_finbert(df)
        summ = summary(df, regrid, args.finbert)
        xlsx = out_dir / f"{pdf.stem}_句子表.xlsx"
        with pd.ExcelWriter(xlsx) as w:
            summ.to_excel(w, sheet_name="摘要", index=False)
            df.to_excel(w, sheet_name="句子表", index=False)
            df[df["來源"] == "表格數據列"].to_excel(w, sheet_name="表格數據列", index=False)
            pd.DataFrame(regrid).to_excel(w, sheet_name="重切的表格", index=False)
        keep = df[df["送下一步"] == 1][["句子編號", "英文句子", "B2結構"]]
        keep.to_csv(out_dir / f"{pdf.stem}_句子表_EN.csv", index=False, encoding="utf-8-sig")
        print(summ.to_string(index=False))
        print(f"  → {xlsx}")


if __name__ == "__main__":
    main()

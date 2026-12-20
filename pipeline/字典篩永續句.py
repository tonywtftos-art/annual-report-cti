#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
字典篩永續句.py
================
第一步：用字典把英文報告書裡「在講永續」的句子先抓出來（老師建議的「先用字典篩」）。

做的事
------
1. 用 B2（E5_B2_pipeline.py 的英文切句）把補好句號的英文 txt 切成句子
   → 句子跟之後跑 E5 的句子是同一套，可以直接接下一步。
2. 每句英文跟 Dict 1～4 比對：句子裡只要出現任何一個字典詞，就算「永續句」。
   比對前先把字改回原形（emissions → emission、women → woman），字典詞也一樣處理。
3. 每句英文對回中文原文和 PDF 頁碼（靠翻譯程式的切句規則：英文第 k 行 = 中文第 k 段）。
4. （有給 --labels 才做）拿之前的「執行／計畫／其他」逐句標記檢查：
   標成執行、計畫的句子，有幾句被字典抓到？漏掉的是哪些？

不會改任何舊檔：只讀檔，結果存成一個新的 Excel。
用到的別人的程式（E5_B2_pipeline.py、B2_sentence_splitter_切句規則.py、中文翻譯成英文 code_GPU.py）
都是「借用」裡面的函式，不改它們。

需要的套件
----------
pandas、openpyxl、nltk（只用 WordNet 把字改回原形；你們的「文本分析for三字典_一次跑.py」本來就在用）。
第一次如果說找不到 wordnet，程式會自動試著下載。

用法（在 D:\E5test 底下）
------------------------
  python 字典篩永續句.py ^
    --en  "正式轉檔\txt_英文_補句號\TW0002409000_2024ESGCN_EN.txt" ^
    --cn  "正式轉檔\txt\TW0002409000_2024ESGCN.txt" ^
    --linemap "正式轉檔\txt\TW0002409000_2024ESGCN_MinerU_行對照.csv" ^
    --labels "E5結果_自己版\友達逐句標記_執行計畫_永續2024年報2025.xlsx" --label_sheet 永續2024 ^
    --out "字典篩選結果\字典篩永續句_TW0002409000_2024ESGCN.xlsx"

  --cn 一定要是「當初拿去翻譯的那一份中文 txt」，不然英文行對不回中文，程式會停下來告訴你。
  --linemap、--labels 可以不給（不給就沒有頁碼、不做標記檢查）。
  --dict_dir 預設 Dict（D:\E5test\Dict）。檔名開頭是「Dict 1」「Dict 2」「Dict 3」「Dict 4」的檔都會讀。
"""

import argparse
import importlib.util
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd

BASE = Path(__file__).resolve().parent


# ============================================================
# 0. 借用別人的程式（只 import，不改）
# ============================================================

def load_module(path: Path, name: str):
    if not path.exists():
        sys.exit(f"找不到 {path}")
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def load_translate_split(path: Path):
    """跟 機翻補句號.py 一樣：只拿翻譯程式前半段的切句函式，不載模型。"""
    if not path.exists():
        sys.exit(f"找不到翻譯程式：{path}")
    src = path.read_text(encoding="utf-8")
    head = src.split("# 裝置選擇")[0].rsplit("# ------", 1)[0]
    ns = {}
    exec(head, ns)
    return ns


# ============================================================
# 1. 中文：照翻譯程式的規則切段，但多記每段來自 txt 第幾行
# ============================================================

def cn_segments_with_lines(text: str, ns):
    """回傳 [(中文段, [行號...])]，切法跟翻譯程式 split_sentences 完全一樣。"""
    MARKER, TERMINAL = ns["_MARKER"], ns["_TERMINAL"]

    def n_cjk(s):
        return sum(1 for ch in s if "\u4e00" <= ch <= "\u9fff")

    # reflow_lines 的翻版：多帶一個「每個字來自哪一行」的清單
    out, buf, bl = [], "", []
    for ln_no, raw in enumerate(text.split("\n"), start=1):
        line = raw.strip()
        if not line:
            continue
        if buf == "":
            buf, bl = line, [ln_no] * len(line)
            continue
        start_break = bool(MARKER.match(line)) or (n_cjk(line) == 0 and len(line) < 8)
        end_break = buf[-1] in TERMINAL
        if start_break or end_break:
            out.append((buf, bl))
            buf, bl = line, [ln_no] * len(line)
        else:
            if buf[-1].isascii() and buf[-1].isalnum() and line[0].isascii() and line[0].isalnum():
                buf += " " + line
                bl += [ln_no] * (len(line) + 1)
            else:
                buf += line
                bl += [ln_no] * len(line)
    if buf:
        out.append((buf, bl))

    full = "\n".join(s for s, _ in out)
    lines_of = []
    for i, (s, l) in enumerate(out):
        if i:
            lines_of.append(None)
        lines_of.extend(l)

    segs = []
    for m in re.finditer(r"[^。！？!?；;\n]+", full):
        raw = m.group()
        s = raw.strip()
        if len(s) < 4:
            continue
        st = m.start() + (len(raw) - len(raw.lstrip()))
        pieces = [(s, st)] if len(s) <= 180 else [(s[k:k + 180], st + k) for k in range(0, len(s), 180)]
        for p, ps in pieces:
            if len(p) >= 4:
                ls = sorted({x for x in lines_of[ps:ps + len(p)] if x is not None})
                segs.append((p, ls))

    # 保險：確認跟翻譯程式切出來的一模一樣
    if [s for s, _ in segs] != ns["split_sentences"](text):
        sys.exit("中文切段跟翻譯程式不一致（不應該發生），請把這個訊息給 Claude。")
    return segs


# ============================================================
# 2. 字典
# ============================================================

def norm_term(s: str) -> str:
    s = str(s).lower().replace("_", " ").replace("-", " ")
    return re.sub(r"\s+", " ", s).strip()


def load_dicts(dict_dir: Path):
    """回傳 {詞: {"dicts": set, "sub": set}}。只讀檔名開頭 Dict 1～Dict 4 的檔。"""
    terms = defaultdict(lambda: {"dicts": set(), "sub": set()})
    files = sorted(p for p in dict_dir.iterdir() if p.is_file())
    used = []

    def add(t, d, sub=""):
        t = norm_term(t)
        if t and t != "nan":
            terms[t]["dicts"].add(d)
            if sub:
                terms[t]["sub"].add(sub)

    # Dict 4：有 xlsx 用 xlsx（帶子題），沒有才用 txt
    d4x = [p for p in files if re.match(r"(?i)dict\s*4", p.name) and p.suffix.lower() in (".xlsx", ".xls")]
    for p in files:
        m = re.match(r"(?i)dict\s*([1-4])", p.name)
        if not m or p.name.startswith("~$"):
            continue
        d = f"Dict{m.group(1)}"
        suf = p.suffix.lower()
        if d == "Dict4" and suf == ".txt" and d4x:
            continue
        if suf == ".pkl":
            obj = pd.read_pickle(p)
            items = obj.keys() if isinstance(obj, dict) else obj
            for t in items:
                if isinstance(t, (tuple, list)):
                    t = " ".join(map(str, t))
                add(t, d)
        elif suf == ".txt":
            for ln in p.read_text(encoding="utf-8", errors="replace").splitlines():
                add(ln, d)
        elif suf in (".xlsx", ".xls"):
            xl = pd.ExcelFile(p)
            if "Dict4全部" in xl.sheet_names:
                df = pd.read_excel(p, sheet_name="Dict4全部")
                for t, sub in zip(df["詞"], df["子題中文"]):
                    add(t, d, str(sub))
            else:
                df = pd.read_excel(p, sheet_name=0, header=None)   # 第一個詞不要被當成欄名
                for t in df[0].dropna():
                    add(t, d)
        else:
            continue
        used.append(p.name)
    return dict(terms), used


# ============================================================
# 3. 把字改回原形 + 比對
# ============================================================

def get_lemmatizer():
    import nltk
    from nltk.stem import WordNetLemmatizer
    lem = WordNetLemmatizer()
    try:
        lem.lemmatize("emissions")
    except LookupError:
        print("找不到 WordNet，試著下載…")
        nltk.download("wordnet", quiet=True)
        nltk.download("omw-1.4", quiet=True)
        lem.lemmatize("emissions")
    return lem


TOKEN_RE = re.compile(r"[a-z0-9]+")


class Matcher:
    def __init__(self, terms, lem):
        self.lem = lem
        self.cache = {}
        self.by_first = defaultdict(list)          # 第一個字的各種寫法 → [(詞, 每個字的寫法集合)]
        for t in terms:
            toks = TOKEN_RE.findall(t)
            if not toks:
                continue
            forms = [self.term_forms(w) for w in toks]
            for f in forms[0]:
                self.by_first[f].append((t, forms))

    def term_forms(self, w):
        return {w, self.lem.lemmatize(w, "n")}

    def word_forms(self, w):
        if w not in self.cache:
            self.cache[w] = {w, self.lem.lemmatize(w, "n"), self.lem.lemmatize(w, "v"), self.lem.lemmatize(w, "a")}
        return self.cache[w]

    def find(self, sentence):
        toks = TOKEN_RE.findall(sentence.lower())
        F = [self.word_forms(w) for w in toks]
        hits = []
        for i, fs in enumerate(F):
            cand = {}
            for f in fs:
                for t, forms in self.by_first.get(f, ()):
                    cand[t] = forms
            for t, forms in cand.items():
                n = len(forms)
                if i + n <= len(F) and all(forms[j] & F[i + j] for j in range(n)):
                    hits.append(t)
        return hits


# ============================================================
# 4. 標記檢查
# ============================================================

NZ = lambda s: re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]", "", str(s))


def grams(k, L=4):
    return {k[i:i + L] for i in range(max(1, len(k) - L + 1))}


def label_check(df_en, lab):
    """每句標記句 → 對到哪些英文句（用中文 4 字片段比對）→ 有沒有被字典抓到。"""
    idx = defaultdict(set)
    for i, zh in enumerate(df_en["對應中文"]):
        for g in grams(NZ(zh)):
            idx[g].add(i)
    keep = df_en["送進E5(1=是)"].values == 1
    hit = df_en["字典抓到(1=是)"].values == 1

    rows = []
    for _, r in lab.iterrows():
        k = NZ(r["句子"])
        if len(k) < 6:
            continue
        gs = grams(k)
        cnt = Counter()
        for g in gs:
            for i in idx.get(g, ()):
                cnt[i] += 1
        cand = [i for i, c in cnt.items() if c >= 2 and keep[i]]
        cov_any = sum(any(i in idx.get(g, ()) and keep[i] for i in cand) for g in gs) / len(gs) if cand else 0
        hit_ids = [i for i in cand if hit[i]]
        hit_set = set(hit_ids)
        cov_hit = sum(any(i in hit_set for i in idx.get(g, ())) for g in gs) / len(gs) if hit_ids else 0
        if cov_hit >= 0.5:
            st = "字典抓到"
        elif cov_any >= 0.5:
            st = "有對到英文句，但字典沒抓到"
        else:
            st = "對不到英文句（新版轉檔字不一樣，或被 B2 當標題沒送 E5）"
        best = max(cand, key=lambda i: cnt[i]) if cand else None
        rows.append({
            "舊句子編號": r.get("句子編號"),
            "標記": r["標記"],
            "轉檔切句品質": r.get("轉檔切句品質"),
            "結果": st,
            "中文（標記檔）": r["句子"],
            "最像的英文句": df_en["英文句子"].iat[best] if best is not None else "",
            "那句英文命中的詞": df_en["命中的詞"].iat[best] if best is not None else "",
            "英文句子編號": df_en["英文句子編號"].iat[best] if best is not None else "",
        })
    return pd.DataFrame(rows)


# ============================================================
# 5. 主程式
# ============================================================

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--en", required=True, help="補好句號的英文 txt")
    ap.add_argument("--cn", required=True, help="當初拿去翻譯的中文 txt")
    ap.add_argument("--out", required=True, help="輸出 Excel")
    ap.add_argument("--dict_dir", default=str(BASE / "Dict"))
    ap.add_argument("--linemap", default="", help="中文 txt 的 _行對照.csv（有就加頁碼）")
    ap.add_argument("--labels", default="", help="友達逐句標記_執行計畫_永續2024年報2025.xlsx（有就做標記檢查）")
    ap.add_argument("--label_sheet", default="永續2024")
    ap.add_argument("--pipeline", default=str(BASE / "E5_B2_自己版.py"))  # pipeline 已刪，切句函式搬進自己版
    ap.add_argument("--b2", default=str(BASE / "B2_sentence_splitter_切句規則.py"))
    ap.add_argument("--translate_py", default=str(BASE / "中文翻譯成英文 code_GPU.py"))
    args = ap.parse_args()

    # --- 中文切段 ---
    ns = load_translate_split(Path(args.translate_py))
    cn_text = Path(args.cn).read_text(encoding="utf-8", errors="ignore")
    segs = cn_segments_with_lines(cn_text, ns)
    en_path = Path(args.en)
    en_lines = en_path.read_text(encoding="utf-8").splitlines()
    if len(en_lines) != len(segs):
        sys.exit(f"英文有 {len(en_lines)} 行，中文切成 {len(segs)} 段，對不上。\n"
                 f"--cn 要給「當初拿去翻譯的那一份中文 txt」。")
    print(f"中文 {len(segs)} 段 ↔ 英文 {len(en_lines)} 行，對得上。")

    page_of = {}
    if args.linemap:
        lm = pd.read_csv(args.linemap)
        page_of = dict(zip(lm["line"], lm["page"]))

    # --- 英文 B2 切句 ---
    pipe = load_module(Path(args.pipeline), "e5_b2_pipeline")
    pipe.B2 = pipe.load_b2_module(Path(args.b2))
    rows, _, lang, _ = pipe.split_one_file(en_path, force_lang="en")
    print(f"英文 B2 切出 {len(rows)} 句，其中送進 E5（candidate_keep=1）{sum(r['candidate_keep'] == 1 for r in rows)} 句。")

    # --- 字典 ---
    terms, used = load_dicts(Path(args.dict_dir))
    print(f"讀了字典：{used}，共 {len(terms)} 個不重複的詞。")
    lem = get_lemmatizer()
    matcher = Matcher(terms, lem)

    out = []
    term_counter = Counter()
    for r in rows:
        a, b = int(r["source_start_line"]), int(r["source_end_line"])
        seg_ids = list(range(a - 1, b))
        zh = "".join(segs[i][0] + ("" if segs[i][0][-1:] in "。，；：" else "。") for i in seg_ids if 0 <= i < len(segs))
        cn_lines = sorted({l for i in seg_ids if 0 <= i < len(segs) for l in segs[i][1]})
        pages = sorted({int(page_of[l]) for l in cn_lines if l in page_of})
        hits = matcher.find(r["sentence"])
        uniq = list(dict.fromkeys(hits))
        if r["candidate_keep"] == 1:
            term_counter.update(uniq)
        ds = sorted({d for t in uniq for d in terms[t]["dicts"]})
        subs = sorted({s for t in uniq for s in terms[t]["sub"]})
        out.append({
            "英文句子編號": r["sentence_id"],
            "送進E5(1=是)": int(r["candidate_keep"] == 1),
            "字典抓到(1=是)": int(bool(uniq)),
            "永續句(送E5且字典抓到)": int(bool(uniq) and r["candidate_keep"] == 1),
            "命中幾個詞": len(uniq),
            "命中的詞": "；".join(uniq),
            "命中哪本字典": "、".join(ds),
            "Dict4子題": "、".join(subs),
            "英文句子": r["sentence"],
            "對應中文": zh,
            "頁碼": "、".join(map(str, pages)),
            "B2結構": r["structure_type"],
            "英文txt行": f"{a}" if a == b else f"{a}-{b}",
            "中文txt行": f"{cn_lines[0]}-{cn_lines[-1]}" if cn_lines else "",
        })
    df = pd.DataFrame(out)

    keep = df[df["送進E5(1=是)"] == 1]
    n_keep, n_hit = len(keep), int(keep["字典抓到(1=是)"].sum())
    summ = [
        ["英文 B2 切出的句子", len(df)],
        ["其中送進 E5 的句子（candidate_keep=1）", n_keep],
        ["送進 E5 的句子裡，字典抓到的（＝永續句）", n_hit],
        ["永續句比例", f"{n_hit / n_keep:.1%}" if n_keep else "-"],
    ]
    for d in ["Dict1", "Dict2", "Dict3", "Dict4"]:
        summ.append([f"  其中 {d} 有命中的句子", int(keep["命中哪本字典"].str.contains(d).sum())])
    summ.append(["  只有 Dict4 命中（舊字典抓不到）的句子", int((keep["命中哪本字典"] == "Dict4").sum())])
    summ_df = pd.DataFrame(summ, columns=["項目", "數字"])

    top = pd.DataFrame(term_counter.most_common(), columns=["詞", "命中幾句"])
    top["哪本字典"] = top["詞"].map(lambda t: "、".join(sorted(terms[t]["dicts"])))
    top["Dict4子題"] = top["詞"].map(lambda t: "、".join(sorted(terms[t]["sub"])))

    sheets = {"摘要": summ_df, "每句結果": df, "命中最多的詞": top}

    # --- 標記檢查 ---
    if args.labels:
        lab = pd.read_excel(args.labels, sheet_name=args.label_sheet)
        lab = lab[lab["標記"].isin(["執行", "計畫", "其他"])]
        chk = label_check(df, lab)
        chk["品質ok"] = chk["轉檔切句品質"].eq("ok")
        tab = (chk.groupby(["標記", "品質ok", "結果"]).size().unstack(fill_value=0))
        tab["合計"] = tab.sum(axis=1)
        if "字典抓到" in tab:
            tab["字典抓到的比例"] = (tab["字典抓到"] / tab["合計"]).map(lambda x: f"{x:.1%}")
        tab = tab.reset_index()
        tab["品質ok"] = tab["品質ok"].map({True: "ok", False: "有問題（碎片、黏句…）"})
        sheets["標記檢查_摘要"] = tab
        sheets["漏掉的執行計畫句"] = chk[(chk["標記"] != "其他") & (chk["結果"] != "字典抓到")].drop(columns=["品質ok"])
        sheets["標記檢查_逐句"] = chk.drop(columns=["品質ok"])
        print("\n標記檢查：")
        print(tab.to_string(index=False))

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(out_path) as w:
        for name, d in sheets.items():
            d.to_excel(w, sheet_name=name, index=False)
    print(f"\n送進 E5 的 {n_keep} 句裡，字典抓到 {n_hit} 句（{n_hit / max(1, n_keep):.1%}）。")
    print(f"結果 → {out_path}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-

r"""
E5_B2_自己版.py
================
B2 切句  +  自己的 esg_e5_score.py（模式B）

跟 E5_B2_pipeline.py 的差別：
  - 切句一樣用 B2（夥伴的中文規則 + 英文路徑）。
    ★ 2026-10-11：E5_B2_pipeline.py 已刪除，切句函式原封不動搬進這支（下面「B2 切句函式」那段），
      不再 import pipeline。中文B2句子表.py、英文報告_切句篩永續句.py 改借用這支的切句函式。
  - 評分和輸出改用 esg_e5_score.py 的模式B（run_mode_b）：
      每句對所有片語 query 取最高相似度 → ≥門檻算命中 →
      輸出「模式B摘要」「所有命中句」兩張表，格式跟原本一樣。
  - 兩支原檔都不改，只 import。

只多做兩件事：
  1. 「所有命中句」最右邊補兩欄 source_start_line / source_end_line
     （命中句在原 txt 的行號），方便機翻句對回中文原句。--no_lines 可關掉。
  2. 批次跑的時候，每個輸出資料夾多一個 _總表.xlsx：每份文件一列（總句數、命中句數、命中率）。

用法
----
  # 單一檔
  python E5_B2_自己版.py --input "5組四向對照\txt_翻譯後永續\TW0001569002_2024ESGCN_EN.txt" --output_dir E5結果_自己版\test

  # 一個資料夾
  python E5_B2_自己版.py --input_dir "5組四向對照\txt_中文永續" --query_lang zh --output_dir E5結果_自己版\中文永續_ZHq

  # 第一批 6 個工作一次跑（不給 --input / --input_dir 就跑這個）
  python E5_B2_自己版.py
  python E5_B2_自己版.py --only 機翻永續_ENq 中文永續_ZHq
  python E5_B2_自己版.py --split_only      # 只切句、不載模型，看句數

query：
  預設讀 中英文query.xlsx。--query_lang en 用 query 欄，zh 用 query_zh 欄。
  也可以 --queries 指定別的清單（例如 queries_B for 自己組片語測試.xlsx）。
"""

from collections import OrderedDict
from pathlib import Path
import argparse
import importlib.util
import re
import sys
import time
import types

import pandas as pd

BASE = Path(__file__).resolve().parent
DEFAULT_QUERIES = BASE / "中英文query.xlsx"
DEFAULT_B2 = BASE / "B2_sentence_splitter_切句規則.py"
SRC = BASE / "5組四向對照"
OUT_ROOT = BASE / "E5結果_自己版"

# 第一批（同 跑E5_第一批.py）：(工作名稱, 輸入資料夾, query 語言)
JOBS = [
    ("機翻永續_ENq", "txt_翻譯後永續", "en"),
    ("機翻年報_ENq", "txt_翻譯後年報", "en"),
    ("中文永續_ZHq", "txt_中文永續",   "zh"),
    ("中文永續_ENq", "txt_中文永續",   "en"),
    ("中文年報_ZHq", "txt_中文年報",   "zh"),
    ("中文年報_ENq", "txt_中文年報",   "en"),
]


# ============================================================
# B2 切句函式（原本在 E5_B2_pipeline.py，一字未改搬過來）
# ============================================================
DOC_KIND_MAP = OrderedDict([
    ("ESGCN_EN", "機翻永續"),
    ("ESGCN",    "中文永續"),
    ("ESG_EN",   "機翻永續"),
    ("ESG",      "英文永續"),
    ("CN_EN",    "機翻年報"),
    ("CN",       "中文年報"),
    ("EN",       "英文年報"),
    ("",         "英文年報"),
])


# ============================================================
# 1. 載入夥伴的 B2 模組
# ============================================================

def load_b2_module(path: Path):
    """
    用檔案路徑 import，因為檔名有中文而且不在 sys.path 上。
    這樣她的檔案完全不用動，她更新規則這邊自動吃到。
    """
    if not path.exists():
        raise SystemExit(
            f"找不到 B2 切句程式：{path}\n"
            f"請用 --b2 指定 {DEFAULT_B2} 的位置。"
        )

    spec = importlib.util.spec_from_file_location("b2_splitter", str(path))
    if spec is None or spec.loader is None:
        raise SystemExit(f"無法載入 B2 模組：{path}")

    mod = importlib.util.module_from_spec(spec)
    sys.modules["b2_splitter"] = mod
    spec.loader.exec_module(mod)

    needed = [
        "normalize_line", "classify_structure", "should_join", "concat_text",
        "split_strong_punctuation", "potential_fragment", "candidate_keep",
        "cjk_count", "alpha_word_count",
    ]
    missing = [n for n in needed if not hasattr(mod, n)]
    if missing:
        raise SystemExit(
            f"B2 模組缺少必要函式：{missing}\n"
            f"檔案：{path}\n"
            "可能是版本不同，請確認這支是 B2_sentence_splitter_切句規則.py。"
        )

    return mod


B2 = None   # 在 main() 裡填


# ============================================================
# 2. 英文路徑（B2 原本只寫中文）
# ============================================================

EN_ABBREV = {
    "inc", "ltd", "co", "corp", "llc", "plc", "mr", "mrs", "ms", "dr", "prof",
    "st", "no", "vs", "etc", "fig", "figs", "jr", "sr", "dept", "est", "approx",
    "e.g", "i.e", "u.s", "u.k", "ph.d", "m.s", "b.s", "al", "vol", "pp",
    "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "sept", "oct",
    "nov", "dec", "mon", "tue", "wed", "thu", "fri", "sat", "sun",
}

_EN_LAST_WORD = re.compile(r"([A-Za-z][A-Za-z.]*)$")
_EN_CLOSERS = "\"'’”)]》」』"
_EN_OPENERS = "\"'‘“([《「『"


def cjk_ratio(s: str) -> float:
    if not s:
        return 0.0
    cjk = len(re.findall(r"[\u4e00-\u9fff]", s))
    alnum = len(re.findall(r"[A-Za-z]", s))
    total = cjk + alnum
    return cjk / total if total else 0.0


def detect_lang(text: str, sample_chars: int = 200000) -> str:
    """整份文件看一次就好，不逐行判斷（逐行會被表格數字帶歪）。"""
    return "zh" if cjk_ratio(text[:sample_chars]) >= 0.30 else "en"


def _en_dot_is_terminal(text: str, dot_idx: int, next_idx: int) -> bool:
    """
    這個句點是不是真的句尾。擋掉三種假句尾：
      縮寫    Inc. / e.g. / Sept.
      人名縮寫 J. Smith
      小數    3.5（有空白才會走到這裡，通常已排除，保險再擋一次）
    """
    ch = text[dot_idx]

    if ch in "!?":
        return True

    # 句點後面必須是大寫、數字或引號開頭，否則多半是縮寫
    if next_idx < len(text):
        nxt = text[next_idx]
        if not (nxt.isupper() or nxt.isdigit() or nxt in _EN_OPENERS or nxt == "•"):
            return False

    m = _EN_LAST_WORD.search(text[:dot_idx])
    if m:
        word = m.group(1).rstrip(".")
        if word.lower() in EN_ABBREV:
            return False
        if len(word) == 1 and word.isupper():   # J. Smith
            return False

    if dot_idx > 0 and text[dot_idx - 1].isdigit():
        if next_idx < len(text) and text[next_idx].isdigit():
            return False

    return True


def split_sentences_en(text: str):
    """
    英文切句。跟 B2 中文版同樣的保守原則：
    括號 / 引號沒關就不切。
    """
    if not text:
        return []

    n = len(text)
    out = []
    start = 0
    i = 0
    rd = 0          # ()
    sqr = 0         # []
    dq = 0          # " 成對

    while i < n:
        ch = text[i]

        if ch == "(":
            rd += 1
        elif ch == ")":
            rd = max(0, rd - 1)
        elif ch == "[":
            sqr += 1
        elif ch == "]":
            sqr = max(0, sqr - 1)
        elif ch == '"':
            dq ^= 1
        elif ch == "“":
            dq = 1
        elif ch == "”":
            dq = 0

        if ch in ".!?" and rd == 0 and sqr == 0 and dq == 0:
            j = i + 1
            while j < n and text[j] in ".!?":     # !!! / ...
                j += 1
            while j < n and text[j] in _EN_CLOSERS:
                j += 1

            k = j
            while k < n and text[k].isspace():
                k += 1

            hit_end = k >= n
            has_space = k > j

            if hit_end or (has_space and _en_dot_is_terminal(text, i, k)):
                seg = text[start:j].strip()
                if seg:
                    out.append(seg)
                start = k
                i = k
                continue

        i += 1

    tail = text[start:].strip()
    if tail:
        out.append(tail)

    return out


def en_ends_sentence(s: str) -> bool:
    """英文行尾是不是已經結束。用來否決 B2 的接行規則。"""
    t = s.rstrip()
    while t and t[-1] in _EN_CLOSERS:
        t = t[:-1].rstrip()
    if not t or t[-1] not in ".!?":
        return False
    return _en_dot_is_terminal(t, len(t) - 1, len(t))


_EN_HEADING_BAD_END = (".", ",", ";", ":", "!", "?")


def is_heading_line_en(s: str) -> bool:
    """
    英文小標。刻意保守：寧可漏抓也不要把正文誤判成標題
    （標題會被 E5 丟掉，誤判等於刪資料）。
    """
    if len(s) > 60 or not s:
        return False
    if s.endswith(_EN_HEADING_BAD_END):
        return False
    if B2.LIST_RE.match(s):
        return False
    if B2.HEADING_NUM_RE.match(s) or B2.BULLET_HEADING_RE.match(s):
        return True

    words = [w for w in re.split(r"\s+", s) if w]
    if not (1 <= len(words) <= 8):
        return False

    alpha = [w for w in words if re.match(r"^[A-Za-z]", w)]
    if len(alpha) < 1:
        return False

    cap = sum(1 for w in alpha if w[0].isupper())
    return (cap / len(alpha)) >= 0.7


def classify_structure_lang(s: str, lang: str) -> str:
    if lang == "zh":
        return B2.classify_structure(s)

    if B2.is_index_line(s):
        return "INDEX"
    if B2.is_toc_line(s):
        return "TOC"
    if is_heading_line_en(s):
        return "HEADING"
    if B2.LIST_RE.match(s):
        return "LIST"
    if B2.is_table_row_like(s):
        return "TABLE_ROW"
    return "BODY"


def should_join_lang(prev, cur, lang):
    ok, reason = B2.should_join(prev, cur)
    if lang == "en" and ok and en_ends_sentence(prev["text"]):
        # B2 的 ends_strong 只認 。！？!?，英文的 "." 它看不到，
        # 不擋的話整段英文會一路黏成一句。
        return False, ""
    return ok, reason


def split_sentences_lang(text: str, lang: str):
    if lang == "zh":
        return B2.split_strong_punctuation(text)
    return split_sentences_en(text)


# ============================================================
# 3. B2 主流程（帶語言分支）
# ============================================================

def repair_lines_lang(lines, lang):
    blocks = []
    join_log = []

    for line_no, raw in enumerate(lines, start=1):
        s = B2.normalize_line(raw)

        if not s:
            blocks.append({
                "text": "", "start_line": line_no,
                "end_line": line_no, "type": "BLANK",
            })
            continue

        cur = {
            "text": s,
            "start_line": line_no,
            "end_line": line_no,
            "type": classify_structure_lang(s, lang),
        }

        if blocks and blocks[-1]["type"] != "BLANK":
            ok, reason = should_join_lang(blocks[-1], cur, lang)
            if ok:
                prev = blocks[-1]
                before = prev["text"]
                prev["text"] = B2.concat_text(prev["text"], cur["text"])
                prev["end_line"] = line_no
                if prev["type"] in {"BODY", "TABLE_ROW"}:
                    prev["type"] = classify_structure_lang(prev["text"], lang)
                join_log.append({
                    "start_line": prev["start_line"],
                    "joined_line": line_no,
                    "reason": reason,
                    "before": before,
                    "added": cur["text"],
                    "after": prev["text"],
                })
                continue

        blocks.append(cur)

    return blocks, join_log


def blocks_to_rows(blocks, lang, meta):
    rows = []
    sid = 0

    for block in blocks:
        if block["type"] == "BLANK":
            continue

        sentences = split_sentences_lang(block["text"], lang)
        if not sentences and block["text"].strip():
            sentences = [block["text"].strip()]

        for s in sentences:
            s = s.strip()
            if not s:
                continue
            sid += 1
            rows.append({
                "doc_id": meta["doc_id"],
                "company": meta["company"],
                "year": meta["year"],
                "doc_kind": meta["doc_kind"],
                "lang": lang,
                "version": "B2_line_repair",
                "sentence_id": sid,
                "source_start_line": block["start_line"],
                "source_end_line": block["end_line"],
                "structure_type": block["type"],
                "sentence": s,
                "char_count": len(s),
                "cjk_count": B2.cjk_count(s),
                "word_count": B2.alpha_word_count(s),
                "potential_fragment": B2.potential_fragment(s, block["type"]),
                "candidate_keep": B2.candidate_keep(s, block["type"]),
            })

    return rows


_STEM_RE = re.compile(
    r"^(?P<company>[A-Za-z0-9]+?)[_＿](?P<year>(?:19|20)\d{2})(?P<kind>.*)$"
)


def parse_doc_meta(path: Path):
    stem = path.stem
    m = _STEM_RE.match(stem)
    if m:
        company = m.group("company")
        year = m.group("year")
        kind_raw = m.group("kind").strip("_ ").upper()
    else:
        company, year, kind_raw = stem, "", ""

    doc_kind = None
    for key, label in DOC_KIND_MAP.items():
        if kind_raw == key:
            doc_kind = label
            break
    if doc_kind is None:
        doc_kind = kind_raw or "未知"

    return {
        "doc_id": stem,
        "company": company,
        "year": year,
        "doc_kind": doc_kind,
        "kind_raw": kind_raw,
    }


def split_one_file(path: Path, force_lang=None):
    text = path.read_text(encoding="utf-8", errors="replace")
    lang = force_lang or detect_lang(text)
    meta = parse_doc_meta(path)
    blocks, join_log = repair_lines_lang(text.splitlines(), lang)
    rows = blocks_to_rows(blocks, lang, meta)
    return rows, join_log, lang, meta


# ============================================================
# 以下是 E5_B2_自己版 原本的程式
# ============================================================

def _import_by_path(name, path: Path):
    if not path.exists():
        sys.exit(f"找不到 {path.name}：{path}")
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


# ------------------------------------------------------------
# query：run_mode_b 讀 'query' 欄；要用中文就先做一份暫存檔
# ------------------------------------------------------------
def prepare_query_file(qpath: Path, lang: str, tmp_dir: Path) -> Path:
    if lang == "en":
        return qpath
    df = pd.read_excel(qpath) if qpath.suffix.lower() != ".csv" else pd.read_csv(qpath)
    col = next((c for c in df.columns if str(c).strip().lower() in ("query_zh", "query_cn")), None)
    if col is None:
        sys.exit(f"--query_lang zh 但 {qpath.name} 沒有 query_zh 欄。現有欄位：{list(df.columns)}")
    tmp_dir.mkdir(parents=True, exist_ok=True)
    out = tmp_dir / "_query_zh暫存.csv"
    pd.DataFrame({"query": df[col]}).to_csv(out, index=False, encoding="utf-8")
    return out


# ------------------------------------------------------------
# 切句：B2
# ------------------------------------------------------------
def b2_sentences(pipe, path: Path):
    """回傳 [(句子, start_line, end_line), ...]、語言、切句前總列數"""
    rows, _join_log, lang, _meta = pipe.split_one_file(path)
    kept = [(r["sentence"], r["source_start_line"], r["source_end_line"])
            for r in rows if r["candidate_keep"] == 1]
    return kept, lang, len(rows)


def token_safe(es, kept, tokenizer):
    """逐句跑你的 enforce_token_limit，拆開的片段沿用原句行號。"""
    sents, lines = [], []
    n_over, max_seen = 0, 0
    for s, a, b in kept:
        pieces, rep = es.enforce_token_limit([s], tokenizer, prefix="passage: ", max_tokens=512)
        n_over += rep["num_over_512"]
        max_seen = max(max_seen, rep["max_tokens_seen"])
        sents.extend(pieces)
        lines.extend([(a, b)] * len(pieces))
    return sents, lines, n_over, max_seen


def add_line_columns(xlsx: Path, sents, lines):
    """在「所有命中句」最右邊補行號欄。"""
    look = {}
    for s, (a, b) in zip(sents, lines):
        look.setdefault(s, []).append((a, b))
    sheets = pd.read_excel(xlsx, sheet_name=None)
    hits = sheets.get("所有命中句")
    if hits is None or hits.empty:
        return
    starts, ends = [], []
    for s in hits["sentence"].astype(str):
        locs = look.get(s, [])
        starts.append(";".join(str(a) for a, _ in locs))
        ends.append(";".join(str(b) for _, b in locs))
    hits["source_start_line"] = starts
    hits["source_end_line"] = ends
    with pd.ExcelWriter(xlsx) as xw:
        for name, df in sheets.items():
            (hits if name == "所有命中句" else df).to_excel(xw, sheet_name=name, index=False)


def read_summary(xlsx: Path):
    try:
        s = pd.read_excel(xlsx, sheet_name="模式B摘要")
        return dict(zip(s["項目"], s["值"]))
    except Exception:          # noqa: BLE001
        return {}


# ------------------------------------------------------------
# 跑一個資料夾（或一個檔）
# ------------------------------------------------------------
def run_job(files, out_dir: Path, qfile: Path, args, pipe, es, model):
    out_dir.mkdir(parents=True, exist_ok=True)
    summary_rows = []
    for i, f in enumerate(files, 1):
        print(f"\n######## [{i}/{len(files)}] {f.name}")
        kept, lang, n_all = b2_sentences(pipe, f)
        print(f"B2 切句：{n_all} 句，candidate_keep=1 的 {len(kept)} 句（語言 {lang}）")

        if args.split_only:
            summary_rows.append({"doc_id": f.stem, "語言": lang,
                                 "B2總句數": n_all, "送E5句數": len(kept)})
            continue

        out = out_dir / f"E5判讀_{f.stem}.xlsx"
        if args.resume and out.exists():
            print(f"已存在，略過：{out.name}")
            summary_rows.append({"doc_id": f.stem, **read_summary(out)})
            continue

        sents, lines, n_over, max_seen = token_safe(es, kept, model.tokenizer)
        print(f"最長 {max_seen} token；超過 512 的 {n_over} 句已再切 → {len(sents)} 句")
        if not sents:
            print("⚠ 沒有句子，略過")
            continue

        sent_emb = es.embed(sents, model, "passage: ", batch_size=args.batch)
        ns = types.SimpleNamespace(threshold=args.threshold, queries_b=str(qfile),
                                   dict_dir=str(BASE), out=str(out))
        es.run_mode_b(sents, sent_emb, model, ns, f)

        if not args.no_lines and out.exists():
            try:
                add_line_columns(out, sents, lines)
            except PermissionError:
                print(f"⚠ {out.name} 被開啟中，沒補到行號欄")

        summary_rows.append({"doc_id": f.stem, "語言": lang, "B2總句數": n_all,
                             **read_summary(out)})

    if summary_rows:
        tot = out_dir / ("_切句總表.xlsx" if args.split_only else "_總表.xlsx")
        pd.DataFrame(summary_rows).to_excel(tot, index=False)
        print(f"\n總表：{tot}")


def main():
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--input", help="單一 txt")
    ap.add_argument("--input_dir", help="txt 資料夾")
    ap.add_argument("--output_dir", help="輸出資料夾（用 --input / --input_dir 時必填）")
    ap.add_argument("--query_lang", choices=["en", "zh"], default="en")
    ap.add_argument("--queries", default=str(DEFAULT_QUERIES))
    ap.add_argument("--only", nargs="*", help="第一批只跑指定工作")
    ap.add_argument("--model", default="intfloat/multilingual-e5-large")
    ap.add_argument("--threshold", type=float, default=0.82)
    ap.add_argument("--batch", type=int, default=64)
    ap.add_argument("--b2", default=str(DEFAULT_B2))
    ap.add_argument("--no_lines", action="store_true", help="不補行號欄")
    ap.add_argument("--split_only", action="store_true", help="只切句，不載模型")
    ap.add_argument("--resume", action="store_true", help="已有結果的檔案略過")
    args = ap.parse_args()

    pipe = sys.modules[__name__]          # 切句函式就在這支裡面
    pipe.B2 = pipe.load_b2_module(Path(args.b2))
    es = _import_by_path("esg_e5_score", BASE / "esg_e5_score.py")
    qpath = Path(args.queries)
    if not qpath.exists():
        sys.exit(f"找不到 query 檔：{qpath}")

    # 要跑的工作
    if args.input or args.input_dir:
        if not args.output_dir:
            sys.exit("用 --input / --input_dir 時請給 --output_dir")
        files = [Path(args.input)] if args.input else sorted(
            p for p in Path(args.input_dir).glob("*.txt") if "_可疑句" not in p.name)
        jobs = [("自訂", files, Path(args.output_dir), args.query_lang)]
    else:
        todo = JOBS
        if args.only:
            todo = [j for j in JOBS if j[0] in set(args.only)]
            if not todo:
                sys.exit(f"--only 沒選到工作，可用：{[j[0] for j in JOBS]}")
        jobs = []
        for name, sub, lang in todo:
            d = SRC / sub
            if not d.is_dir():
                print(f"⚠ 找不到資料夾，略過 {name}：{d}")
                continue
            files = sorted(p for p in d.glob("*.txt") if "_可疑句" not in p.name)
            jobs.append((name, files, OUT_ROOT / name, lang))

    model = None
    if not args.split_only:
        print(f"載入模型 {args.model} …")
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer(args.model)

    t0 = time.time()
    for name, files, out_dir, lang in jobs:
        print(f"\n==================== {name}：{len(files)} 份，query={lang} ====================")
        qfile = prepare_query_file(qpath, lang, out_dir)
        run_job(files, out_dir, qfile, args, pipe, es, model)
    print(f"\n全部完成，{(time.time() - t0) / 60:.1f} 分鐘")


if __name__ == "__main__":
    main()

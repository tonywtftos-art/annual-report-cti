#!/usr/bin/env python3
# -*- coding: utf-8 -*-

r"""
B2 中文切句規則｜Standalone
==========================

用途
----
只做「中文 TXT → B2 斷行修復 + 切句」。
不包含 E5、不包含 CKIP、不包含 A/B baseline。

主要處理：
1. PDF 假斷行修復
   - 括號 / 引號未關閉
   - 英文詞跨行
   - 數字 + 單位跨行
   - 58- / 70 這類範圍跨行
   - 「而 / 來」、「並 / ...」等接續語
   - 長句被 PDF 換行切斷
   - 年份 / 數字序列跨行

2. 結構辨識
   - BODY
   - LIST
   - TABLE_ROW
   - HEADING
   - TOC
   - INDEX

3. 中文切句
   - 主要以 。！？!? 為強句尾
   - 不預設用逗號、分號切句
   - 避免在未關閉括號 / 引號內切開

4. 產出
   - B2_line_repair_sentences.csv
   - B2_line_repair_sentences.txt
   - B2_join_log.csv
   - B2_summary.csv

預設輸入
--------
.\data
\TXT_ESG_新版\TW0003218004_2022ESGCN.txt

預設輸出
--------
.\data
\sentence_split_B2
"""

from pathlib import Path
import argparse
import csv
import re


# ============================================================
# 0. 預設路徑
# ============================================================

DEFAULT_INPUT = Path(
    r".\data"
    r"\TXT_ESG_新版\TW0003218004_2022ESGCN.txt"
)

DEFAULT_OUTPUT_DIR = Path(
    r".\data"
    r"\sentence_split_B2"
)


# ============================================================
# 1. 基本規則
# ============================================================

STRONG_END = set("。！？!?")

# 上一行以這些詞結尾，通常語意還沒結束
CONNECTOR_RE = re.compile(
    r"(而|並|與|及|或|由|以|為|將|讓|包含|例如|以及|因此|故|且|並且|"
    r"透過|採用|因|於|在|對|向|從|至|的|之|係|為了)$"
)

# 下一行若以這些詞起頭，也常是延續句
CONTINUATION_START_RE = re.compile(
    r"^(?:來[，、]|並|且|而|及|與|或|至|之|的|者|所|為|以|由)"
)

# 數字 + 單位跨行
UNIT_START_RE = re.compile(
    r"^(?:°C|℃|%|％|tCO2e|CO2e|CO₂e|kg|g|mg|GJ|MJ|kWh|MWh|GW|MW|"
    r"km|m|cm|mm|元|萬元|仟元|百萬元|人|次|年|月|日)"
)

# 章節編號標題，例如 4.1 能源管理 / 3 誠信治理
HEADING_NUM_RE = re.compile(
    r"^\s*(?:第[一二三四五六七八九十\d]+[章節]|"
    r"(?:\d+(?:\.\d+){0,3})\s+[\u4e00-\u9fffA-Za-z])"
)

# 一般條列
LIST_RE = re.compile(
    r"^\s*(?:(?:\(?\d+\)?[\.、．])|"
    r"(?:[一二三四五六七八九十]+[、.])|"
    r"[⚫●◼■◆◇✓✔❶❷❸❹❺❻❼❽❾])\s*"
)

# 短 bullet heading：例如「◼ 資通安全政策」
BULLET_HEADING_RE = re.compile(
    r"^\s*[⚫●◼■◆◇]\s*[\u4e00-\u9fffA-Za-z0-9（）()／/：:\-\s]{2,30}$"
)

# 短編號 heading：例如「1.員工福利」
SHORT_NUMBERED_HEADING_RE = re.compile(
    r"^\s*\d+(?:\.\d+)*[\.、．]?\s*[\u4e00-\u9fffA-Za-z]{2,18}$"
)

# GRI / SASB index 的保守判斷
# 避免把 2080年 這類年份誤判成 INDEX
GRI_CODE_RE = re.compile(
    r"^\s*(?:"
    r"\d{3}-\d+"
    r"|GRI\s*\d{3}"
    r"|HC-[A-Z]{2}-\d+[a-z]?\.\d+"
    r")\b",
    re.I
)

# 目錄式「標題 + 頁碼」
TOC_RE = re.compile(r"^.{2,45}\s+\d{1,3}$")

# Caption / 圖片標語尾巴，例如：完整句。 + 「商業服務業優良品牌」
TRAILING_SHORT_CAPTION_RE = re.compile(
    r"[。！？!?]\s*[「『“\"]?[\u4e00-\u9fffA-Za-z0-9\s\-／/]{2,20}[」』”\"]?$"
)


# ============================================================
# 2. 基礎工具
# ============================================================

def normalize_line(s: str) -> str:
    """
    統一常見 PDF glyph 與空白。
    """
    s = s.replace("\uf09f", "•").replace("\uf077", "•")
    s = re.sub(r"[ \t]+", " ", s)
    return s.strip()


def cjk_count(s: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fff]", s))


def alpha_word_count(s: str) -> int:
    return len(re.findall(r"[A-Za-z][A-Za-z'\-]*", s))


def has_unclosed_pair(s: str) -> bool:
    pairs = [
        ("(", ")"),
        ("（", "）"),
        ("「", "」"),
        ("『", "』"),
        ("“", "”"),
        ("《", "》"),
        ("【", "】"),
    ]
    return any(s.count(a) > s.count(b) for a, b in pairs)


def ends_strong(s: str) -> bool:
    return bool(s and s[-1] in STRONG_END)


# ============================================================
# 3. 結構辨識
# ============================================================

def is_index_line(s: str) -> bool:
    if GRI_CODE_RE.match(s):
        return True

    if "項目說明：" in s and "頁碼：" in s:
        return True

    if "會計揭露指標：" in s and "頁碼：" in s:
        return True

    if "指標代碼" in s and "頁碼：" in s:
        return True

    return False


def is_toc_line(s: str) -> bool:
    if len(s) > 60:
        return False

    if any(ch in s for ch in "。！？!?"):
        return False

    return bool(TOC_RE.match(s))


def is_heading_line(s: str) -> bool:
    """
    保守抓 heading。
    """
    if len(s) > 60:
        return False

    if any(ch in s for ch in "。！？!?"):
        return False

    if BULLET_HEADING_RE.match(s):
        return True

    if SHORT_NUMBERED_HEADING_RE.match(s):
        return True

    if HEADING_NUM_RE.match(s):
        return True

    # 短中文小標
    if (
        len(s) <= 18
        and cjk_count(s) >= 2
        and s.count("：") <= 1
        and not LIST_RE.match(s)
    ):
        return True

    return False


def is_table_row_like(s: str) -> bool:
    """
    不刪 TABLE_ROW，只標記。
    因為表格列常含具體永續行動。
    """
    if s.count("：") >= 2:
        return True

    keys = (
        "風險類別",
        "管理政策或策略",
        "溝通管道",
        "本公司因應措施",
        "發展目標",
        "氣候管理關鍵成果",
        "風險描述",
        "財務影響",
        "可能時點",
    )

    if s.count("，") >= 5 and any(k in s for k in keys):
        return True

    return False


def classify_structure(s: str) -> str:
    if is_index_line(s):
        return "INDEX"

    if is_toc_line(s):
        return "TOC"

    if is_heading_line(s):
        return "HEADING"

    if LIST_RE.match(s):
        return "LIST"

    if is_table_row_like(s):
        return "TABLE_ROW"

    return "BODY"


# ============================================================
# 4. B2 Line Reassembly
# ============================================================

def should_join(prev: dict, cur: dict):
    """
    判斷上一行與下一行是否應接回同一段。
    回傳：
      (True/False, reason)
    """
    p = prev["text"]
    c = cur["text"]

    # 結構型硬邊界
    if prev["type"] in {"HEADING", "TOC", "INDEX"}:
        return False, ""

    if cur["type"] in {"HEADING", "TOC", "INDEX"}:
        return False, ""

    # 新條列通常視為新單位
    if cur["type"] == "LIST":
        return False, ""

    # 上一行內部已有完整句號 + 短 caption 尾巴
    # 避免：完整句。「商業服務業優良品牌」 + 下一段正文
    if TRAILING_SHORT_CAPTION_RE.search(p):
        return False, ""

    # 括號 / 引號尚未關閉
    if has_unclosed_pair(p):
        return True, "unclosed_bracket_or_quote"

    # 數字 + 單位
    if re.search(r"\d$", p) and UNIT_START_RE.match(c):
        return True, "number_unit_wrap"

    # 58- / 70米每秒
    if p.endswith("-") and re.match(r"^\d", c):
        return True, "hyphen_number_wrap"

    # 已經以強句尾結束，不接
    if ends_strong(p):
        return False, ""

    # 上一行以「、」結尾，下一行從年份 / 數字繼續
    # 例：2060年、 \n 2080年、2100年...
    if p.endswith("、") and re.match(r"^\d{2,4}", c):
        return True, "numeric_sequence_wrap"

    # 行尾明顯未完
    if CONNECTOR_RE.search(p):
        return True, "connector_end"

    # 下一行明顯是接續語
    if CONTINUATION_START_RE.match(c):
        return True, "continuation_start"

    # 英文詞 / 片語跨行
    if re.search(r"[A-Za-z]$", p) and re.match(r"^[A-Za-z]", c):
        return True, "english_wrap"

    # 一般長句換行
    if (
        len(p) >= 25
        and not re.search(r"[。！？!?；;：:]$", p)
        and cur["type"] in {"BODY", "TABLE_ROW"}
    ):
        return True, "long_unfinished_line"

    return False, ""


def concat_text(p: str, c: str) -> str:
    """
    真正接回文字。
    """
    if p.endswith("-") and re.match(r"^\d", c):
        return p + c

    if re.search(r"\d$", p) and UNIT_START_RE.match(c):
        return p + c

    if re.search(r"[A-Za-z0-9]$", p) and re.match(r"^[A-Za-z0-9]", c):
        return p + " " + c

    return p + c


def repair_lines(lines):
    """
    將 TXT 原始行重組成 B2 blocks。
    """
    blocks = []
    join_log = []

    for line_no, raw in enumerate(lines, start=1):
        s = normalize_line(raw)

        if not s:
            blocks.append({
                "text": "",
                "start_line": line_no,
                "end_line": line_no,
                "type": "BLANK",
            })
            continue

        cur = {
            "text": s,
            "start_line": line_no,
            "end_line": line_no,
            "type": classify_structure(s),
        }

        # 不跨空白行硬接
        if blocks and blocks[-1]["type"] != "BLANK":
            ok, reason = should_join(blocks[-1], cur)

            if ok:
                prev = blocks[-1]
                before = prev["text"]

                prev["text"] = concat_text(prev["text"], cur["text"])
                prev["end_line"] = line_no

                # 合併後重新判斷類型
                if prev["type"] in {"BODY", "TABLE_ROW"}:
                    prev["type"] = classify_structure(prev["text"])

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


# ============================================================
# 5. 強句尾切句
# ============================================================

def split_strong_punctuation(text: str):
    """
    主要用 。！？!? 切句。
    不以逗號 / 分號預設切句。
    不在未關閉括號 / 引號裡切句。
    """
    if not text:
        return []

    out = []
    buf = []

    round_depth = 0
    zh_round_depth = 0
    quote1 = 0
    quote2 = 0
    quote3 = 0

    for ch in text:
        buf.append(ch)

        if ch == "(":
            round_depth += 1
        elif ch == ")":
            round_depth = max(0, round_depth - 1)

        elif ch == "（":
            zh_round_depth += 1
        elif ch == "）":
            zh_round_depth = max(0, zh_round_depth - 1)

        elif ch == "「":
            quote1 += 1
        elif ch == "」":
            quote1 = max(0, quote1 - 1)

        elif ch == "『":
            quote2 += 1
        elif ch == "』":
            quote2 = max(0, quote2 - 1)

        elif ch == "“":
            quote3 += 1
        elif ch == "”":
            quote3 = max(0, quote3 - 1)

        if (
            ch in STRONG_END
            and round_depth == 0
            and zh_round_depth == 0
            and quote1 == 0
            and quote2 == 0
            and quote3 == 0
        ):
            s = "".join(buf).strip()

            if s:
                out.append(s)

            buf = []

    tail = "".join(buf).strip()

    if tail:
        out.append(tail)

    return out


# ============================================================
# 6. Sentence 品質旗標
# ============================================================

def potential_fragment(sentence: str, structure_type: str) -> int:
    """
    只是 warning flag，不是最終刪除標準。
    """
    s = sentence.strip()

    if not s:
        return 1

    # Heading / TOC / Index 不當成 fragment，只是非正文
    if structure_type in {"HEADING", "TOC", "INDEX"}:
        return 0

    if has_unclosed_pair(s):
        return 1

    if CONNECTOR_RE.search(s):
        return 1

    if structure_type != "LIST":
        if cjk_count(s) < 8 and alpha_word_count(s) < 4:
            return 1

    return 0


def candidate_keep(sentence: str, structure_type: str) -> int:
    """
    預設可否送進後續 E5。
    TABLE_ROW 保留。
    """
    if structure_type in {"HEADING", "TOC", "INDEX"}:
        return 0

    if potential_fragment(sentence, structure_type):
        return 0

    if cjk_count(sentence) < 4 and alpha_word_count(sentence) < 4:
        return 0

    return 1


# ============================================================
# 7. Block → Sentence rows
# ============================================================

def blocks_to_sentence_rows(blocks):
    rows = []
    sentence_id = 0

    for block in blocks:
        if block["type"] == "BLANK":
            continue

        sentences = split_strong_punctuation(block["text"])

        if not sentences and block["text"].strip():
            sentences = [block["text"].strip()]

        for s in sentences:
            s = s.strip()

            if not s:
                continue

            sentence_id += 1

            rows.append({
                "version": "B2_line_repair",
                "sentence_id": sentence_id,
                "source_start_line": block["start_line"],
                "source_end_line": block["end_line"],
                "structure_type": block["type"],
                "sentence": s,
                "char_count": len(s),
                "cjk_count": cjk_count(s),
                "potential_fragment": potential_fragment(
                    s,
                    block["type"]
                ),
                "candidate_keep": candidate_keep(
                    s,
                    block["type"]
                ),
            })

    return rows


# ============================================================
# 8. 輸出
# ============================================================

def write_csv(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)

    if not rows:
        return

    with path.open(
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as f:
        w = csv.DictWriter(
            f,
            fieldnames=list(rows[0].keys())
        )
        w.writeheader()
        w.writerows(rows)


def write_txt(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(
                f"[{r['sentence_id']:05d}] "
                f"[L{r['source_start_line']}-L{r['source_end_line']}] "
                f"[{r['structure_type']}] "
                f"{r['sentence']}\n"
            )


def make_summary(rows, join_log):
    total = len(rows)
    frag = sum(r["potential_fragment"] for r in rows)
    keep = sum(r["candidate_keep"] for r in rows)

    by_type = {}
    for r in rows:
        t = r["structure_type"]
        by_type[t] = by_type.get(t, 0) + 1

    summary = [
        {
            "metric": "Total sentences",
            "value": total,
        },
        {
            "metric": "Candidate keep",
            "value": keep,
        },
        {
            "metric": "Potential fragments",
            "value": frag,
        },
        {
            "metric": "Potential fragment rate",
            "value": round(frag / total, 4) if total else 0,
        },
        {
            "metric": "Line joins performed",
            "value": len(join_log),
        },
    ]

    for t in sorted(by_type):
        summary.append({
            "metric": f"Structure_{t}",
            "value": by_type[t],
        })

    return summary


# ============================================================
# 9. Main
# ============================================================

def main():
    ap = argparse.ArgumentParser(
        allow_abbrev=False
    )

    ap.add_argument(
        "--input",
        default=str(DEFAULT_INPUT),
        help="最新版 PDF→TXT 產出的 TXT"
    )

    ap.add_argument(
        "--output_dir",
        default=str(DEFAULT_OUTPUT_DIR),
        help="B2 切句輸出資料夾"
    )

    args = ap.parse_args()

    input_path = Path(args.input)
    output_dir = Path(args.output_dir)

    if not input_path.exists():
        raise SystemExit(
            f"找不到 TXT：{input_path}\n"
            "請用 --input 指定正確檔案。"
        )

    output_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    text = input_path.read_text(
        encoding="utf-8",
        errors="replace"
    )

    lines = text.splitlines()

    blocks, join_log = repair_lines(lines)
    rows = blocks_to_sentence_rows(blocks)
    summary = make_summary(rows, join_log)

    write_csv(
        output_dir / "B2_line_repair_sentences.csv",
        rows
    )

    write_txt(
        output_dir / "B2_line_repair_sentences.txt",
        rows
    )

    write_csv(
        output_dir / "B2_join_log.csv",
        join_log
    )

    write_csv(
        output_dir / "B2_summary.csv",
        summary
    )

    print("=" * 72)
    print("B2 中文切句完成")
    print("=" * 72)
    print(f"Input：{input_path}")
    print(f"Output：{output_dir}")
    print()
    print(f"Sentence candidates：{len(rows):,}")
    print(
        f"Candidate keep："
        f"{sum(r['candidate_keep'] for r in rows):,}"
    )
    print(
        f"Potential fragments："
        f"{sum(r['potential_fragment'] for r in rows):,}"
    )
    print(f"Line joins：{len(join_log):,}")
    print()
    print("產出：")
    print("  B2_line_repair_sentences.csv")
    print("  B2_line_repair_sentences.txt")
    print("  B2_join_log.csv")
    print("  B2_summary.csv")


if __name__ == "__main__":
    main()

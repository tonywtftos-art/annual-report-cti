#!/usr/bin/env python3
r"""
批次將「中文」永續報告書 / 年報 PDF 轉成 TXT
（由使用者的英文版改造而來，保留全部版面處理精華，只改語言相關三處＋路徑參數化）

改造重點（相對原英文版）：
  1. 移除 remove_chinese_chars()      —— 原版會刪光中文，中文報告必須保留中文
  2. OCR 語言 eng → chi_tra+eng        —— 繁中為主、兼認英文夾雜
  3. 移除 fix_reversed_text() 的英文反轉偵測 —— 中文用不到，避免誤判
  4. 路徑改成命令列參數 --pdf_dir / --out_dir，不寫死

保留（與語言無關的精華，原樣沿用）：
  - 雙欄 / 橫向跨頁 / 表格 版面偵測與多策略抽取
  - 逐頁選最佳策略（品質評分）
  - 頁首頁尾 / 頁碼 偵測移除
  - (cid:xxx) broken font 亂碼偵測
  - fitz 快篩 + OCR fallback（掃描檔）
  - 斷點續傳 / 轉檔報告 CSV / 檔名對照 / 只重轉壞檔

★★ 表格分離版（pdf_to_txt_CN_表格分離.py）相對 pdf_to_txt_CN.py 的差別 ★★
  每一頁在做雙欄判斷「之前」，先用整頁找表格：
    1. find_tables() 靠框線找出表格外框座標
    2. 過濾假表格：只有 1 列/1 欄的（文字方框）、格子是長段落的（框起來的正文）、太小的
    3. 把中心點落在表格外框內的字與框線從頁面拿掉，剩下的頁面照原本流程抽正文
    4. 拿掉的表格一列一行、欄位用 tab 分隔，另存到  <out_dir>\_表格\<檔名>_表格.txt
       （放子資料夾是故意的：E5 / 翻譯 / 字典分數都只抓第一層 .txt，不會誤抓）
  其他邏輯（雙欄、跨頁、頁首頁尾、cid、OCR）完全沒動。
  限制：只抓得到有畫框線的表格；走 OCR 的檔沒有表格資訊，照舊。

用法：
  # 先拿一份測（--only 只轉檔名含這個字串的 PDF，輸出到新資料夾，不會蓋掉舊 txt）
  python pdf_to_txt_CN_表格分離.py --pdf_dir "C:\Users\user\OneDrive\Desktop\年報待擷取TXT" --out_dir "D:\\E5test\\表格分離測試" --only TW0001783009_2020CN

  # 對照組：同一份、不分離表格（等於舊版行為）
  python pdf_to_txt_CN_表格分離.py --pdf_dir "..." --out_dir "D:\\E5test\\表格分離測試_對照" --only KYG0488D1051_2017CN --no_table_split
"""
# ============================================================================
# ★ 本檔 = pdf_to_txt_CN_最新.py 的「表格修正版」（2026-10-23）
#   原檔完全沒動；這支只在表格處理多了四個修正（都以友達 2025 英文年報實測）：
#   1. merge_wrapped_rows：英文接行補空白（修 significant+impacts → significantimpacts）
#   2. merge_wrapped_rows：「項目」欄自己換行時也接回（有編號的表、第一欄空白的續行）
#   3. _per_line_grid / _regrid：表格底下墊白色矩形、一行文字被當成一列時，
#      只用看得見的框線重切，合併儲存格補上上方內容（第 51 頁氣候風險與機會表）
#   4. table_to_sentences：表格中間的子表頭、多層表頭（第 51、121 頁）
#   另外記錄 TABLE_SENTS_LOG（哪些行是表格轉成的句子）與 REGRID_LOG（哪些表格重切過）
#   給「英文年報_PDF到句子表.py」使用。
# ============================================================================

import argparse
import csv
import logging
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from collections import Counter

import fitz
import pdfplumber
from tqdm import tqdm


logging.getLogger("pdfminer").setLevel(logging.ERROR)


# ============================================================================
# 參數（語言 / 門檻）
# ============================================================================
OCR_MIN_CLEANED_CHARS = 500
OCR_DPI = 200
TESSERACT_LANG = "chi_tra+eng"      # ★ 改：繁中為主、兼認英文

MIN_CHARS_PER_PAGE_FOR_TEXT = 80
REDO_IF_VALID_CHARS_BELOW = 500
REDO_IF_CID_RATIO_ABOVE = 0.3

# ── 表格分離參數 ──
TABLE_SETTINGS = {"vertical_strategy": "lines", "horizontal_strategy": "lines"}  # 只認有框線的
TABLE_MIN_ROWS = 2          # 少於 2 列 → 多半是文字方框
TABLE_MIN_COLS = 2          # 少於 2 欄 → 同上
TABLE_MIN_W, TABLE_MIN_H = 20, 10          # 太小的外框是雜訊
TABLE_PAD = 1.0              # 判斷「在表格內」時外框往外放寬幾點，避免邊界上的字漏網
# 逐格判斷：表格裡的「說明型格子」放回正文（台灣年報的公司治理/企業社會責任運作情形都是這種表）
PROSE_CELL_MIN_LEN = 20      # 格子至少這麼多字
PROSE_CELL_MIN_CJK = 0.6     # 中文字佔比
PROSE_CELL_PUNCT = "，。；？：、"  # 至少要有一個中文標點，才算是句子而不是標籤


# ============================================================================
# 基本提取工具
# ============================================================================
_CID_PATTERN = re.compile(r"\(cid:\d+\)")


def dedupe(page):
    """★ 去掉「假粗體」的重複字。
    有些排版軟體要把標題變粗，不用粗體字型，而是把同一個字在幾乎一樣的位置重複畫好幾次，
    程式讀出來就變成「股股股股票票票票」。這裡把同一個字、位置差不到 1pt 的重複移除。
    正常的疊字（謝謝、常常）位置差一個字寬，不受影響。"""
    try:
        return page.dedupe_chars(tolerance=1)
    except Exception:
        return page


def cid_ratio(text):
    """壞字佔多少比例 —— 以「字」為單位，不是以「字元」為單位。

    ★ 修正 2026-09-27
      舊版寫 `sum(len(tok) for tok in findall(...))`，也就是把 `(cid:2801)`
      的「字串長度 10」當成 10 個壞字，但它其實只是 1 個字。
      比例被放大將近 10 倍。

      實測 KYG248111042_2022CN（字碼修復後）：
          真實壞字 7.9%  →  舊算法算出 43.7%
      超過 REDO_IF_CID_RATIO_ABOVE = 0.3，於是整份 199 頁被丟去 OCR，
      92% 讀得好的內容也一起被 OCR 的結果蓋掉，
      輸出變成「非訟→非詐、代理→伐理、工廠→工廣」加上逐字空格。

      正確算法：壞字數 / (好字數 + 壞字數)。
    """
    if not text:
        return 0.0
    n_bad = len(_CID_PATTERN.findall(text))            # 每個 (cid:N) 算 1 個字
    n_good = len(re.sub(r"\s+", "", _CID_PATTERN.sub("", text)))
    total = n_good + n_bad
    if total == 0:
        return 0.0
    return n_bad / total


# ★ 改：原版的 fix_reversed_text（用 eht=the 判斷反轉）中文用不到，直接移除。
#     若某些 PDF 真有反轉問題再另議；中文報告極少遇到。


def extract_manual_lr(page, split_x=None):
    x0, y0, x1, y1 = page.bbox
    mid_x = split_x if split_x is not None else (x0 + x1) / 2
    col1 = page.crop((x0, y0, mid_x, y1))
    col2 = page.crop((mid_x, y0, x1, y1))
    return (col1.extract_text() or "") + "\n" + (col2.extract_text() or "")


def extract_table_text(page):
    table = page.extract_table()
    if table and any(row and len(row) >= 2 for row in table):
        lines = []
        for row in table:
            if not row:
                continue
            cells = [(c or "").strip() for c in row]
            lines.append("\t".join(cells))
        text = "\n".join(lines).strip()
        if text:
            return text, True
    return (page.extract_text() or ""), False


def _split_lr(page):
    x0, y0, x1, y1 = page.bbox
    mid_x = (x0 + x1) / 2
    return page.crop((x0, y0, mid_x, y1)), page.crop((mid_x, y0, x1, y1))


def _split_tb(page):
    x0, y0, x1, y1 = page.bbox
    mid_y = (y0 + y1) / 2
    return page.crop((x0, y0, x1, mid_y)), page.crop((x0, mid_y, x1, y1))


def _extract_words_for_layout(page):
    try:
        return page.extract_words(x_tolerance=2, y_tolerance=3,
                                  keep_blank_chars=False, use_text_flow=False)
    except TypeError:
        return page.extract_words()


def _detect_two_column_split_words(page):
    width = page.width
    height = page.height
    if width > height * 1.3:
        return None
    words = _extract_words_for_layout(page)
    words = [w for w in words
             if (w.get("text") or "").strip()
             and float(w.get("x1", 0)) > float(w.get("x0", 0))]
    if len(words) < 80:
        # ★ 中文頁詞數常常不到 80（一行沒空格的中文只算 1 個詞），改用逐字判斷
        return detect_two_column_split_chars(page)
    x0, _, x1, _ = page.bbox
    page_width = x1 - x0
    center = x0 + page_width / 2
    gutter_half_width = page_width * 0.06
    left_words, right_words, center_words = [], [], []
    for w in words:
        wc = (float(w["x0"]) + float(w["x1"])) / 2
        if wc < center - gutter_half_width:
            left_words.append(w)
        elif wc > center + gutter_half_width:
            right_words.append(w)
        else:
            center_words.append(w)
    n = len(words)
    if (len(left_words) < n * 0.25 or len(right_words) < n * 0.25
            or len(center_words) > n * 0.12):
        return None
    bin_height = max(height / 40, 12)

    def y_bins(side):
        bins = set()
        for w in side:
            top = float(w.get("top", 0))
            bottom = float(w.get("bottom", top))
            bins.update(range(int(top // bin_height), int(bottom // bin_height) + 1))
        return bins

    lb, rb = y_bins(left_words), y_bins(right_words)
    overlap, union = len(lb & rb), len(lb | rb)
    if union == 0 or overlap / union < 0.35:
        return None
    left_edge = max(float(w["x1"]) for w in left_words)
    right_edge = min(float(w["x0"]) for w in right_words)
    if right_edge <= left_edge:
        return center
    if (right_edge - left_edge) < page_width * 0.035:
        return None
    split_x = (left_edge + right_edge) / 2
    lower, upper = x0 + page_width * 0.38, x0 + page_width * 0.62
    if not lower <= split_x <= upper:
        return center
    return split_x


def detect_two_column_split(page):
    """雙欄偵測（直式頁面）。先用詞判斷，詞太少就改逐字判斷；
    ★ 詞判斷的結果也要通過同樣的驗證：穿過欄間的行數、兩邊是不是數字表。"""
    words = _extract_words_for_layout(page)
    if len([w for w in words if (w.get("text") or "").strip()]) < 80:
        return detect_two_column_split_chars(page)
    sx = _detect_two_column_split_words(page)
    if sx is None:
        return None
    chars = [c for c in page.chars if (c.get("text") or "").strip()]
    band = page.width * 0.01
    crossing, _ = _rows_crossing(chars, sx - band, sx + band)
    if crossing > MAX_CROSSING_ROWS:
        return None
    left = [c for c in chars if (float(c["x0"]) + float(c["x1"])) / 2 < sx]
    right = [c for c in chars if (float(c["x0"]) + float(c["x1"])) / 2 >= sx]
    if _digit_ratio(left) > MAX_SIDE_DIGIT_RATIO or _digit_ratio(right) > MAX_SIDE_DIGIT_RATIO:
        return None
    return sx


def _rows_crossing(chars, gx0, gx1, row_tol=3.0):
    """有幾「行」文字穿過 [gx0, gx1] 這條溝。字依 top 座標分群成行。"""
    rows = {}
    for c in chars:
        key = round(float(c["top"]) / row_tol)
        rows.setdefault(key, []).append(c)
    crossing = 0
    for cs in rows.values():
        if any(float(c["x0"]) < gx1 and float(c["x1"]) > gx0 for c in cs):
            crossing += 1
    return crossing, len(rows)


def _digit_ratio(chars):
    ns = [c["text"] for c in chars if c["text"].strip()]
    if not ns:
        return 0.0
    return sum(1 for t in ns if t.isdigit() or t in ",.()%$-") / len(ns)


MAX_CROSSING_ROWS = 2        # 最多容許幾行穿過欄間（跨欄標題）
MAX_SIDE_DIGIT_RATIO = 0.4   # 溝的某一邊數字超過這個比例 → 沒框線的數字表，不是雙欄文章


def detect_two_column_split_chars(page, n_bins=120, min_chars=120,
                                  window=(0.35, 0.65), allow_landscape=False,
                                  min_side_frac=0.2, require_overlap=True,
                                  check_digits=True):
    """★ 用「每個字」的位置判斷雙欄（中文用）。

    原本的偵測器靠 pdfplumber 的「詞」，但一整行沒空格的中文只算 1 個詞，
    中文頁常常數不到 80 個詞就直接放棄 → 中文雙欄頁幾乎都沒被偵測到。

    做法：把頁寬切成 n_bins 個窄條，算每條上疊了多少字。
      單欄頁：字從左排到右，中間跟兩邊一樣滿 → 找不到空白溝
      雙欄頁：兩欄中間有一條幾乎沒字的空白溝
    在頁面中間 35%~65% 找最寬的空白溝；溝要夠寬、兩邊字都夠多、
    左右兩邊的字在同樣高度並排，才判定雙欄，回傳切分 x 座標。
    """
    width, height = page.width, page.height
    if width > height * 1.3 and not allow_landscape:
        return None
    chars = [c for c in page.chars if (c.get("text") or "").strip()]
    if len(chars) < min_chars:
        return None

    x0p, _, x1p, _ = page.bbox
    W = x1p - x0p
    bw = W / n_bins
    cov = [0] * n_bins
    for c in chars:
        a = int((float(c["x0"]) - x0p) / bw)
        b = int((float(c["x1"]) - x0p) / bw)
        for k in range(max(a, 0), min(b, n_bins - 1) + 1):
            cov[k] += 1
    occupied = sorted(v for v in cov if v > 0)
    if not occupied:
        return None
    ref = occupied[len(occupied) // 2]          # 有字的窄條，典型疊多少字
    thresh = max(1, ref * 0.08)                 # 低於典型值 8% 就算「空白」（容許一行跨欄標題）

    lo, hi = int(n_bins * window[0]), int(n_bins * window[1])
    best, run = None, None
    for k in range(lo, hi + 1):
        if cov[k] <= thresh:
            run = (run[0], k) if run else (k, k)
        else:
            if run and (best is None or run[1] - run[0] > best[1] - best[0]):
                best = run
            run = None
    if run and (best is None or run[1] - run[0] > best[1] - best[0]):
        best = run
    if best is None:
        return None
    gutter_w = (best[1] - best[0] + 1) * bw
    if gutter_w < W * 0.02:
        return None
    split_x = x0p + (best[0] + best[1] + 1) / 2 * bw

    # ★ 真正的雙欄/跨頁，除了頂端一兩行標題，不會有任何一行穿過欄間。
    #   用「行數」判斷，不用字量——幾行橫跨整頁的正文字量很小，但一樣會被切斷。
    # 溝的邊緣可能剛好碰到縮排、簽名欄之類的字，所以只拿「字最少的核心段」來數穿越行數
    seg = cov[best[0]:best[1] + 1]
    mn = min(seg)
    core, cur = None, None
    for k in range(best[0], best[1] + 1):
        if cov[k] == mn:
            cur = (cur[0], k) if cur else (k, k)
        else:
            if cur and (core is None or cur[1] - cur[0] > core[1] - core[0]):
                core = cur
            cur = None
    if cur and (core is None or cur[1] - cur[0] > core[1] - core[0]):
        core = cur
    gx0 = x0p + core[0] * bw
    gx1 = x0p + (core[1] + 1) * bw
    crossing, _n_rows = _rows_crossing(chars, gx0, gx1)
    if crossing > MAX_CROSSING_ROWS:
        return None

    left = [c for c in chars if (float(c["x0"]) + float(c["x1"])) / 2 < split_x]
    right = [c for c in chars if (float(c["x0"]) + float(c["x1"])) / 2 >= split_x]
    n = len(chars)
    if not left or not right:
        return None
    if len(left) < n * min_side_frac or len(right) < n * min_side_frac:
        return None                              # 一邊幾乎沒字 → 不是雙欄（例如只有左半邊的條列）
    if check_digits and (_digit_ratio(left) > MAX_SIDE_DIGIT_RATIO
                         or _digit_ratio(right) > MAX_SIDE_DIGIT_RATIO):
        return None                              # 一邊大多是數字 → 沒框線的數字表（科目＋金額），整頁抽才不會拆散
    if not require_overlap:
        return split_x

    bin_h = max(height / 40, 12)

    def rows(cs):
        s = set()
        for c in cs:
            s.update(range(int(float(c["top"]) // bin_h), int(float(c["bottom"]) // bin_h) + 1))
        return s
    lr, rr = rows(left), rows(right)
    union = len(lr | rr)
    if union == 0 or len(lr & rr) / union < 0.35:
        return None                              # 左右不是並排（上下兩塊），不算雙欄
    return split_x


def _extract_half_smart(half):
    """跨頁切開後的其中一頁：自己判斷單欄或雙欄。"""
    sx = detect_two_column_split(half)
    if sx is not None:
        return extract_manual_lr(half, split_x=sx), "double"
    return half.extract_text() or "", "single"


def extract_spread_smart(page):
    """★ 橫式頁面（寬 > 高 × 1.3）的處理。

    舊做法是 9 種左右組合拿去比品質分數，但分數幾乎都打平，結果靠「平手規則」決定，
    改一次平手規則就壞另一種頁面。現在改成：
      1. 在頁面正中間 40%~60% 找兩頁之間的空白溝 → 找到就是跨頁，從溝的位置切成左右兩頁
         找不到 → 只是一頁橫式排版（例如大表格），整頁照閱讀順序抽
      2. 左右兩頁各自判斷單欄或雙欄（逐字偵測），雙欄就再從該頁的欄間切開
    回傳 (文字, 版面標籤)。
    """
    # 跨頁只看「中間有沒有空白溝」：左右是兩張不同的頁，字數差很多、沒有並排都很正常
    sx = detect_two_column_split_chars(page, window=(0.40, 0.60), allow_landscape=True,
                                       min_chars=20, min_side_frac=0.0, require_overlap=False,
                                       check_digits=False)   # 跨頁兩邊都是財報數字也還是兩張頁
    if sx is None:
        return page.extract_text() or "", "landscape_single"
    x0, y0, x1, y1 = page.bbox
    left, right = page.crop((x0, y0, sx, y1)), page.crop((sx, y0, x1, y1))
    lt, lk = _extract_half_smart(left)
    rt, rk = _extract_half_smart(right)
    return lt + "\n" + rt, f"spread_{lk}_{rk}"


def _extract_single(page):
    return page.extract_text() or ""


def _extract_double(page):
    return extract_manual_lr(page)


def _extract_table(page):
    text, _ = extract_table_text(page)
    return text


# ============================================================================
# 各種 layout 提取策略（原樣保留）
# ============================================================================
def extract_spread_direct(page):
    l, r = _split_lr(page)
    return "\n".join([_extract_single(l), _extract_single(r)])


def extract_spread_quad(page):
    l, r = _split_lr(page)
    return "\n".join([_extract_double(l), _extract_double(r)])


def extract_spread_left_single_right_double(page):
    l, r = _split_lr(page)
    return "\n".join([_extract_single(l), _extract_double(r)])


def extract_spread_left_double_right_single(page):
    l, r = _split_lr(page)
    return "\n".join([_extract_double(l), _extract_single(r)])


def extract_spread_left_table_right_double(page):
    l, r = _split_lr(page)
    return "\n".join([_extract_table(l), _extract_double(r)])


def extract_spread_left_double_right_table(page):
    l, r = _split_lr(page)
    return "\n".join([_extract_double(l), _extract_table(r)])


def extract_spread_left_table_right_table(page):
    l, r = _split_lr(page)
    return "\n".join([_extract_table(l), _extract_table(r)])


def extract_spread_left_table_right_single(page):
    l, r = _split_lr(page)
    return "\n".join([_extract_table(l), _extract_single(r)])


def extract_spread_left_single_right_table(page):
    l, r = _split_lr(page)
    return "\n".join([_extract_single(l), _extract_table(r)])


def extract_top_single_bottom_table(page):
    t, b = _split_tb(page)
    return "\n".join([_extract_single(t), _extract_table(b)])


# ============================================================================
# 品質判斷與策略選擇（原樣保留，跟語言無關）
# ============================================================================
def analyze_extraction_quality(text):
    lines = text.split("\n")
    short_lines = sum(1 for ln in lines if 0 < len(ln.strip()) < 4)
    very_long_lines = sum(1 for ln in lines if len(ln) > 150)
    mixed_pattern = re.compile(r"\S.{3,}\s{6,}\S")
    mixed_lines = 0
    for ln in lines:
        if mixed_pattern.search(ln):
            parts = [p for p in re.split(r"\s{6,}", ln) if p.strip()]
            if len(parts) >= 2 and all(len(p.strip()) >= 4 for p in parts[:2]):
                mixed_lines += 1
    section_mix_pattern = re.compile(r"\b\d+\.\d+\b.*\b\d+\.\d+\b")
    mixed_section_lines = sum(1 for ln in lines if section_mix_pattern.search(ln))
    return {"short_lines": short_lines, "very_long_lines": very_long_lines,
            "mixed_lines": mixed_lines, "mixed_section_lines": mixed_section_lines,
            "char_count": len(text)}


def choose_best_strategy(candidates):
    """從候選抽法裡挑品質最好的。

    ★ 修正（單欄頁被從中間切半的 bug）：
      原本品質分數平手時比「字數多的贏」。但左右切（manual_lr）因為壓在中線上的字
      左右兩半都會抓到，字數永遠多一點 → 乾淨的單欄頁幾乎一定被切成兩半、每句斷兩截。
      現在平手時優先選 auto（整頁照閱讀順序抽），只有別的抽法「品質真的比較好」才換。
      保險：auto 字數不到最好者的一半（代表漏抽）就不享有優先權。
    """
    valid = {s: len(re.sub(r"\s+", "", t or "")) for s, t in candidates.items()}
    max_valid = max(valid.values()) if valid else 0

    best_strategy, best_score = None, None
    for strategy, text in candidates.items():
        q = analyze_extraction_quality(text)
        auto_pref = 0 if (strategy == "auto" and valid[strategy] >= 0.5 * max_valid) else 1
        score = (q["mixed_section_lines"], q["mixed_lines"], q["very_long_lines"],
                 q["short_lines"], auto_pref, -q["char_count"])
        if best_score is None or score < best_score:
            best_score, best_strategy = score, strategy
    return best_strategy


def inspect_page_strategy(page):
    width, height = page.width, page.height
    auto_text = page.extract_text() or ""
    if cid_ratio(auto_text) >= 0.3:
        return "auto"
    is_spread = width > height * 1.3
    if is_spread:
        candidates = {
            "auto": auto_text,
            "spread_direct": extract_spread_direct(page),
            "spread_quad": extract_spread_quad(page),
            "spread_left_single_right_double": extract_spread_left_single_right_double(page),
            "spread_left_double_right_single": extract_spread_left_double_right_single(page),
            "spread_left_table_right_double": extract_spread_left_table_right_double(page),
            "spread_left_double_right_table": extract_spread_left_double_right_table(page),
            "spread_left_table_right_table": extract_spread_left_table_right_table(page),
            "spread_left_table_right_single": extract_spread_left_table_right_single(page),
            "spread_left_single_right_table": extract_spread_left_single_right_table(page),
        }
    else:
        # ★ 直式頁面：偵測器說雙欄才左右切，否則一律整頁直接抽，不再拿候選比分數。
        #   原因：品質分數抓不到真正的雙欄交錯（pdfplumber 兩欄之間只放一個空格），
        #   卻會誤判——例如「新台幣 12.35 億元，較前一年度 10.21 億元」被當成
        #   「一行兩個章節編號」，導致單欄財務段落被從中間切半。
        split_x = detect_two_column_split(page)
        return "manual_lr" if split_x is not None else "auto"
        candidates = {  # 以下為舊版比分數邏輯，保留供參考，已不會執行
            "auto": auto_text,
            "manual_lr": extract_manual_lr(page),
            "top_single_bottom_table": extract_top_single_bottom_table(page),
        }
    table_text, has_table = extract_table_text(page)
    if has_table:
        candidates["table"] = table_text
    return choose_best_strategy(candidates)


def extract_by_strategy(page, strategy):
    strategy = (strategy or "auto").strip()
    dispatch = {
        "manual_lr": lambda p: extract_manual_lr(p),
        "table": lambda p: extract_table_text(p)[0],
        "top_single_bottom_table": extract_top_single_bottom_table,
        "spread_direct": extract_spread_direct,
        "spread_quad": extract_spread_quad,
        "spread_left_single_right_double": extract_spread_left_single_right_double,
        "spread_left_double_right_single": extract_spread_left_double_right_single,
        "spread_left_table_right_double": extract_spread_left_table_right_double,
        "spread_left_double_right_table": extract_spread_left_double_right_table,
        "spread_left_table_right_table": extract_spread_left_table_right_table,
        "spread_left_table_right_single": extract_spread_left_table_right_single,
        "spread_left_single_right_table": extract_spread_left_single_right_table,
    }
    if strategy in dispatch:
        return dispatch[strategy](page), strategy
    return page.extract_text() or "", "auto"


def extract_page_smart(page, strategy_override=None):
    if strategy_override:
        text, layout = extract_by_strategy(page, strategy_override)
    else:
        # ★ 橫式頁面走專門的跨頁偵測，不再用 9 種組合比分數（分數幾乎都打平，靠運氣）
        if page.width > page.height * 1.3 and cid_ratio(page.extract_text() or "") < 0.3:
            return extract_spread_smart(page)
        strategy = inspect_page_strategy(page)
        if strategy == "manual_lr":
            split_x = detect_two_column_split(page)
            text = extract_manual_lr(page, split_x=split_x)
            layout = "manual_lr_detected" if split_x is not None else "manual_lr"
        else:
            text, layout = extract_by_strategy(page, strategy)
    # ★ 改：不再呼叫 fix_reversed_text（中文不需要）
    return text, layout


# ============================================================================
# ★ 表格分離
# ============================================================================
_CJK = r"一-鿿"


def norm_cell(c):
    """整理格子文字：中文之間的換行直接接起來（培訓計\\n畫 → 培訓計畫），其餘換行變空白。"""
    c = c or ""
    c = re.sub(rf"(?<=[{_CJK}，。、；：？！）」』])\s*\n\s*(?=[{_CJK}（「『])", "", c)
    return re.sub(r"\s+", " ", c).strip()


def is_prose_cell(c):
    """這格是不是一段正文（要放回正文），而不是數字、打勾、人名、日期這類表格內容。"""
    if len(c) < PROSE_CELL_MIN_LEN:
        return False
    if LANG_MODE == "en":
        # 英文：看字母佔比（排掉純數字、日期、金額），並要求有句點或逗號
        alpha = sum(1 for ch in c if ch.isalpha())
        if alpha / len(c) < PROSE_CELL_MIN_ALPHA:
            return False
        return any(p in c for p in PROSE_CELL_PUNCT) or ("." in c or "," in c)
    n_cjk = sum(1 for ch in c if "一" <= ch <= "鿿")
    if n_cjk / len(c) < PROSE_CELL_MIN_CJK:
        return False
    return any(p in c for p in PROSE_CELL_PUNCT)


# ============================================================================
# ★ 2026-10-23：用「看得見的框線」重建表格（修正一行文字被當成一列）
# ============================================================================
# 友達 2025 年報第 51 頁：表格每一行文字底下都墊了一個白色矩形，pdfplumber 把白色矩形的
# 邊也當成框線，結果一行文字變一列，合併儲存格（Aspect=Business 跨三列）也被拆散。
# 做法：只有「逐行成列」的表才重抽；重抽時只用細的、非白色的矩形／線條當框線；
# 被合併儲存格蓋住的位置（pdfplumber 給 None）若是上方儲存格往下延伸，就補上上方的內容。
def _is_white(col):
    if col is None:
        return False
    if isinstance(col, (int, float)):
        return col >= 0.95
    col = tuple(col)
    if len(col) == 1:
        return col[0] >= 0.95
    if len(col) == 3:
        return all(x >= 0.95 for x in col)
    if len(col) == 4:                 # CMYK
        return all(x <= 0.05 for x in col)
    return False


def _per_line_grid(t, page):
    rows = [r for r in t.rows if r.bbox]
    if len(rows) < 8:
        return False
    hs = sorted(r.bbox[3] - r.bbox[1] for r in rows)
    med_h = hs[len(hs) // 2]
    sizes = sorted(c["size"] for c in page.within_bbox(t.bbox).chars) or [10]
    med_font = sizes[len(sizes) // 2]
    return med_h <= med_font * 1.8


def _regrid(page, t):
    try:
        crop = page.crop(t.bbox)
    except Exception:
        return None
    vis = []
    for r in crop.rects:
        if min(r["width"], r["height"]) <= 1.5 and not _is_white(r.get("non_stroking_color")):
            vis.append(r)
    for l in list(crop.lines) + list(crop.curves):
        if not _is_white(l.get("stroking_color")):
            vis.append(l)
    if len(vis) < 4:
        return None
    vlines = [o for o in vis if (o["x1"] - o["x0"]) <= (o["bottom"] - o["top"])]
    hlines = [o for o in vis if (o["x1"] - o["x0"]) > (o["bottom"] - o["top"])]
    ts = {"vertical_strategy": "explicit", "horizontal_strategy": "explicit",
          "explicit_vertical_lines": vlines, "explicit_horizontal_lines": hlines,
          "snap_tolerance": 3, "join_tolerance": 3, "intersection_tolerance": 3}
    try:
        cands = crop.find_tables(ts)
    except Exception:
        return None
    if not cands:
        return None
    nt = max(cands, key=lambda x: (x.bbox[2] - x.bbox[0]) * (x.bbox[3] - x.bbox[1]))
    raw = nt.extract()
    if not raw or len(raw) >= len(t.rows) * 0.7 or len(raw) < 3:
        return None
    # 防呆：重抽後格子變得超長（一整欄被接成一格）＝沒有可見的列分隔線，放棄重抽
    wc = sorted(len((c or "").split()) for r in raw for c in r if (c or "").strip())
    if not wc or wc[len(wc) // 2] > 40 or wc[-1] > 250:
        return None
    # 合併儲存格：往下延伸的格子補上上方內容
    cells = [list(r.cells) for r in nt.rows]
    for i in range(1, len(raw)):
        for j in range(len(raw[i])):
            if raw[i][j] is None and cells[i][j] is None:
                k = i - 1
                while k >= 0 and cells[k][j] is None:
                    k -= 1
                if k >= 0 and cells[k][j] is not None and cells[k][j][3] >= nt.rows[i].bbox[3] - 1:
                    raw[i][j] = raw[k][j]
    return raw


def find_real_tables(page):
    """找出這頁「真的是表格」的區塊。回傳 [(bbox, rows)]，rows 是二維字串清單。

    find_tables() 靠框線找格子，但框線不一定是表格——永續報告書很愛把段落框起來。
    所以找到之後再過濾三種假表格：太小、只有 1 列/1 欄、格子內容是長段落。
    """
    try:
        tables = page.find_tables(TABLE_SETTINGS)
    except Exception:
        return [], []
    real, rejected = [], []
    for t in tables:
        x0, top, x1, bottom = t.bbox
        if (x1 - x0) < TABLE_MIN_W or (bottom - top) < TABLE_MIN_H:
            rejected.append("太小")
            continue
        try:
            raw = t.extract()
        except Exception:
            rejected.append("解析失敗")
            continue
        if LANG_MODE == "en":
            try:
                if _per_line_grid(t, page):
                    rg = _regrid(page, t)
                    if rg:
                        raw = rg
                        REGRID_LOG.append((page.page_number, len(t.rows), len(rg)))
            except Exception:
                pass
        rows = [[norm_cell(c) for c in r] for r in raw if r]
        cells = [c for r in rows for c in r if c]
        if not cells:
            rejected.append("空表")
            continue
        nrows = len(rows)
        ncols = max(len(r) for r in rows)
        if nrows < TABLE_MIN_ROWS or ncols < TABLE_MIN_COLS:
            rejected.append("單列/單欄（文字方框）")
            continue
        # ★ 原本這裡還有一條「格子是長段落 → 當成框起來的正文，留在正文」的規則，已移除。
        #   公司治理／永續運作情形這類表的格子本來就是長段落，被留在正文後會被一行一行
        #   橫著讀，造成「評估專案」欄和「摘要說明」欄交錯。真正的裝飾方框只有一格，
        #   已被「至少 2 列 2 欄」擋掉，不需要這條規則。
        real.append((t.bbox, rows))
    return real, rejected


def remove_regions(page, bboxes, pad=TABLE_PAD):
    """回傳拿掉表格區域後的頁面：中心點落在任一外框內的物件（字、框線、矩形）都移除。
    移除框線是為了讓後面的程式不會又把同一個空表格認出來。"""
    boxes = [(x0 - pad, t - pad, x1 + pad, b + pad) for x0, t, x1, b in bboxes]

    def keep(obj):
        try:
            cx = (float(obj["x0"]) + float(obj["x1"])) / 2
            cy = (float(obj["top"]) + float(obj["bottom"])) / 2
        except (KeyError, TypeError, ValueError):
            return True
        for x0, t, x1, b in boxes:
            if x0 <= cx <= x1 and t <= cy <= b:
                return False
        return True

    return page.filter(keep)


TABLE_HEADER_MAX_LEN = 14      # 第一列每格短於這個字數才當成表頭標籤
TABLE_HEADER_MAX_LEN_EN = 40   # 英文表頭比中文長很多（Implementation Status 就 21 個字元）
TABLE_SENT_MIN_LEN = 8         # 轉成句子後太短就丟掉
TABLE_SENT_MIN_CJK = 8         # 轉成句子後中文字太少（純數字列、日期、金額）就不放回正文


MERGE_MIN_CJK = 150        # 整張表的中文字少於這個數 → 當成數字表，不放回正文
MERGE_MAX_NUM_CELL = 0.5   # 純數字格子佔比超過這個 → 數字表


# ────────────────────────────────────────────────────────────────
# 英文報告書支援
#
# 上面那三道「數中文字」的關卡（is_prose_cell / is_prose_table /
# table_to_sentences）在英文報告書上永遠是 0，結果是整份檔的表格內容
# 全部被擋在正文之外，只留在 _表格 檔裡。
#
# 中文年報：敘述型表格 → 寫成句子併回正文
# 英文年報：表格全部消失
#
# 拿這兩種輸出做「原生英文 vs 中文機翻」的比較，英文那邊會系統性地
# 少掉表格裡的揭露（溫室氣體數據、員工結構、董事會運作情形），
# 看起來像是原生報告揭露比較少，但那是轉檔造成的假象。
#
# 做法：整份檔先判斷語言，中文走原本的路（行為完全不變），
# 英文改用「單字數」當計量單位。
# ────────────────────────────────────────────────────────────────

LANG_MODE = "zh"           # 每份檔開始處理時會重設，見 detect_doc_lang()

MERGE_MIN_WORDS = 100      # 英文：整張表少於這麼多單字 → 當成數字表
                           # （150 個中文字翻成英文大約 90～110 個單字）
TABLE_SENT_MIN_WORDS = 5   # 英文：一列轉成句子後少於這麼多單字就丟掉
                           # （對應中文的 8 個字）
PROSE_CELL_MIN_ALPHA = 0.6 # 英文：格子裡字母佔比要夠高才算敘述，不是數字或日期

_WORD_RE = re.compile(r"[A-Za-z][A-Za-z'\-]*")


def n_words(s):
    """英文單字數。"""
    return len(_WORD_RE.findall(s or ""))


def n_cjk_chars(s):
    return sum(1 for ch in (s or "") if "一" <= ch <= "鿿")


def detect_doc_lang(pdf_path, sample_pages=6):
    """
    整份檔判斷語言：抽幾頁看中文字多還是英文單字多。
    回傳 'zh' 或 'en'。判斷不出來一律當中文，走原本的路比較保險。
    """
    try:
        import pymupdf as _pm
    except ImportError:
        import fitz as _pm
    try:
        d = _pm.open(pdf_path)
    except Exception:
        return "zh"
    try:
        n = d.page_count
        idx = [int(n * k / (sample_pages + 1)) for k in range(1, sample_pages + 1)]
        txt = "".join(d.load_page(min(i, n - 1)).get_text("text") for i in set(idx))
    except Exception:
        return "zh"
    finally:
        try:
            d.close()
        except Exception:
            pass
    cjk, words = n_cjk_chars(txt), n_words(txt)
    if cjk + words < 50:
        return "zh"
    # 中文一個字的資訊量約等於英文一個單字，所以直接比
    return "en" if words > cjk * 3 else "zh"


def is_prose_table(rows):
    """★ 這張表值不值得放回正文？
    年報有大量財報附註（項目＋金額），放回正文只會灌爆句數與字數，對分析沒有幫助；
    真正要救的是「永續發展執行情形」「氣候風險對策」這種寫滿文字的表。"""
    cells = [c.strip() for r in rows for c in r if c.strip()]
    if not cells:
        return False
    numish = sum(1 for c in cells if re.fullmatch(r"[\d,.\-()%$ 　]+", c))
    if numish / len(cells) > MERGE_MAX_NUM_CELL:
        return False
    if LANG_MODE == "en":
        # 英文：改數單字。數中文字在英文報告書上永遠是 0，整份檔的表格會全被擋掉。
        return sum(n_words(c) for c in cells) >= MERGE_MIN_WORDS
    cjk = sum(n_cjk_chars(c) for c in cells)
    return cjk >= MERGE_MIN_CJK


_ROW_END = "。；！？!?.)）」』"


_NEW_ITEM_RE = re.compile(r"^\s*(\(?\d{1,2}[.)、]|\(?[A-Za-z][.)]\s|[IVX]{1,4}\.|Case\s*\d|Note\s*\d)")


def _cell_join(a, b):
    """★ 修正（2026-10-23）：英文接行要補空白。原本直接相接，造成 significant+impacts → significantimpacts。
    中文維持直接相接；行尾是「字母-」（斷字）則不補空白。"""
    a, b = a.rstrip(), b.strip()
    if not a:
        return b
    if not b:
        return a
    if re.search(r"[A-Za-z0-9,;:.)%\]’”]$", a) and re.match(r"[A-Za-z0-9(“‘\[$]", b):
        if a.endswith("-") and b[:1].islower():
            return a + b
        return a + " " + b
    return a + b


def merge_wrapped_rows(rows):
    """★ 把「同一格裡換行」被當成獨立列的情況接回去。
    原規則：一列只有一格有字、而且上一列同一欄的內容沒有結束（沒有句號等結尾）→ 接上去。
    ★ 新增規則（2026-10-23，友達 2025 年報第 52 頁）：
      表格每一行文字都是一列時，「項目」欄自己也會換行，變成好幾格同時有字，原規則接不起來：
        ['3. Impact of Extreme Climate Events', 'AUO conducts ...']
        ['and Transition Actions on',          'perspective of ...']
        ['Financials',                          'and five opportunity ...']
      判斷：這張表第一欄有編號（≥2 列以 1. / (1) / a. 開頭）時，第一欄沒有編號、
      而且這列有字的格子上一列同欄也都有字 → 是續行，逐格接回。
      沒有編號的表：第一個有字的格子是小寫開頭、且上一列這些格子都沒結束 → 續行。
      有編號的表：第一欄空白的列一律接回上一個項目（讓同一項目的說明留在同一列）。"""
    rows = [list(r) for r in rows]
    numbered = sum(1 for r in rows if r and _NEW_ITEM_RE.match(r[0] or "")) >= 2
    out = []
    for r in rows:
        idx = [i for i, c in enumerate(r) if (c or "").strip()]
        if out and idx:
            prev = out[-1]
            ok_prev = all(i < len(prev) and (prev[i] or "").strip() for i in idx)
            if len(idx) == 1:
                i = idx[0]
                # 有編號的表：第一欄空白的列一定是上一個項目的續行（即使上一行以句號結尾）
                if ok_prev and (prev[i].rstrip()[-1] not in _ROW_END or (numbered and i != 0)):
                    prev[i] = _cell_join(prev[i], r[i])
                    continue
            elif ok_prev and len(out) >= 2:   # out[0] 是表頭，不接到表頭上
                first = (r[0] or "").strip()
                cont = False
                if numbered and first and not _NEW_ITEM_RE.match(first):
                    cont = True
                elif not numbered and r[idx[0]].strip()[:1].islower() and \
                        all(prev[i].rstrip()[-1] not in _ROW_END for i in idx):
                    cont = True
                if cont:
                    for i in idx:
                        prev[i] = _cell_join(prev[i], r[i])
                    continue
        out.append(r)
    return out


TABLE_SENTS_LOG = []
REGRID_LOG = []      # ★ 哪些頁的表格用可見框線重抽（頁碼, 原列數, 新列數）   # ★ 記錄所有轉成句子的表格列，給後續標記「這行來自表格」


def table_to_sentences(rows):
    """★ 把表格「一列轉成一句話」，用表頭當標籤接在每一格前面。
        項目 | 執行情形
        RE100 | 承諾2030年達30%再生能源
      → 「項目：RE100，執行情形：承諾2030年達30%再生能源。」
    這樣放回正文後，每列是一句完整的話，切句、翻譯、E5 都能正常處理，
    不會再出現「持股 持股 比率 比率」那種把表頭橫著讀出來的東西。"""
    rows = merge_wrapped_rows([r for r in rows if any(c.strip() for c in r)])
    if len(rows) < 2:
        return []
    head = rows[0]
    _hmax = TABLE_HEADER_MAX_LEN_EN if LANG_MODE == "en" else TABLE_HEADER_MAX_LEN
    use_head = (sum(1 for c in head if c.strip()) >= 2
                and all(len(c) <= _hmax for c in head if c.strip()))
    body = rows[1:] if use_head else rows
    # ★ 2026-10-23：多層表頭（友達 2025 年報第 121 頁）
    #     ['', '', 'Impact on Operating Model', '', 'Impact on Value Chain', '']
    #     ['Type', 'Description', '', '', '', '']
    #     ['', '', 'Current', 'Expect', 'Current', 'Expect']
    #   → Type | Description | Impact on Operating Model – Current | … – Expect | …
    #   開頭連續幾列都是「短標籤」（≤5 字、沒有數字、沒有句尾標點）就合成一列表頭；
    #   上層標籤往右延伸到下一個標籤之前（合併儲存格）。
    if LANG_MODE == "en":
        def _hdr_like(r):
            nz = [c.strip() for c in r if c.strip()]
            return bool(nz) and all(len(c.split()) <= 5 and not re.search(r"\d", c)
                                    and c[-1:] not in ".;:" for c in nz)
        k = 0
        while k < min(3, len(rows) - 1) and _hdr_like(rows[k]):
            k += 1
        if k >= 2:
            ncol = max(len(r) for r in rows[:k])
            H = [list(rows[x]) + [""] * (ncol - len(rows[x])) for x in range(k)]
            def _deeper(lvl, j):
                return any(H[y][j].strip() for y in range(lvl + 1, k))
            comb = [[] for _ in range(ncol)]
            _span_src = [False] * ncol
            for lvl in range(k):
                src = ""                       # 目前往右延伸中的上層標籤（只有下面還有子標籤的才延伸）
                for j in range(ncol):
                    c = H[lvl][j].strip()
                    if c:
                        _wrap = c.endswith("-") or c.split()[-1].lower() in {"of", "and", "the", "for", "in", "to", "on", "by", "with", "or", "&"}
                        # 以介系詞/連接詞結尾（Date of）＝表頭換行，不是跨欄的上層標籤
                        src = c if (_deeper(lvl, j) and not _wrap and not (j + 1 < ncol and H[lvl][j + 1].strip())) else ""
                        # 同一欄上下兩層都有字、而且不是合併的上層標籤 → 是表頭換行，用空白接（Date of + Establishment）
                        if comb[j] and comb[j][-1][1] == "direct" and not _span_src[j]:
                            comb[j][-1] = (comb[j][-1][0] + " " + c, "direct")
                        else:
                            comb[j].append((c, "direct"))
                        _span_src[j] = bool(src)
                    elif src and _deeper(lvl, j):
                        comb[j].append((src, "span"))
                        _span_src[j] = True
                    else:
                        src = "" if not _deeper(lvl, j) else src
            head = [" – ".join(x[0] for x in c) for c in comb]
            use_head = True
            body = rows[k:]
    en = (LANG_MODE == "en")
    sep = ": " if en else "："
    out, seen = [], set()
    for r in body:
        # ★ 2026-10-23：表格中間出現子表頭（例如「Aspect | Timeline | Risks | Opportunities」）時換用子表頭
        if en and use_head:
            nz = [(i, c.strip()) for i, c in enumerate(r) if c.strip()]
            sub = [(i, c) for i, c in nz if i > 0]
            if len(sub) >= 3 and all(len(c.split()) <= 3 and not re.search(r"\d", c)
                                     and c[:1].isupper() and c[-1:] not in ".;:" for _, c in sub):
                old_head = list(head) + [""] * (len(r) - len(head))
                multi = sum(1 for c in old_head if c.strip()) >= 3   # 原表頭本身是多欄表頭 → 合併成「上層 – 下層」
                head = list(old_head)
                for i, c in sub:
                    up = ""
                    if multi:
                        k = i
                        while k >= 0 and not old_head[k].strip():
                            k -= 1
                        up = old_head[k].strip() if k >= 0 else ""
                    head[i] = f"{up} – {c}" if up and up != c else c
                continue
        parts = []
        for i, c in enumerate(r):
            c = c.strip()
            if not c:
                continue
            h = head[i].strip() if (use_head and i < len(head)) else ""
            parts.append(f"{h}{sep}{c}" if h and h != c else c)
        # 用「，」連接：E5 與翻譯的切句都在 。！？；\n 斷句，用逗號才能讓整列保持一句
        if en:
            s = "; ".join(parts)
            if n_words(s) < TABLE_SENT_MIN_WORDS or s in seen:
                continue
            seen.add(s)
            out.append(s if s.rstrip()[-1:] in ".!?" else s + ".")
            TABLE_SENTS_LOG.append(out[-1])
            continue
        s = "，".join(parts)
        if len(s) < TABLE_SENT_MIN_LEN or n_cjk_chars(s) < TABLE_SENT_MIN_CJK or s in seen:
            continue      # 純數字列／日期／金額：留在表格檔，不進正文
        seen.add(s)
        out.append(s + "。")
    return out


def format_table_block(page_no, k, rows):
    lines = [f"=== 第 {page_no} 頁 表 {k}（{len(rows)} 列）==="]
    for r in rows:
        r = [_CID_PATTERN.sub("", c) for c in r]
        if any(r):
            lines.append("\t".join(r))
    return "\n".join(lines)


# ============================================================================
# 頁首頁尾偵測與文本清理
# ============================================================================
def detect_headers_footers(pdf_path, sample_pages=30):
    with pdfplumber.open(pdf_path) as pdf:
        total_pages = len(pdf.pages)
        pages_to_check = min(sample_pages, total_pages)
        top_lines, bottom_lines = [], []
        for i in range(pages_to_check):
            text = dedupe(pdf.pages[i]).extract_text() or ""
            lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
            if len(lines) < 6:
                continue
            for idx in range(min(3, len(lines))):
                top_lines.append(lines[idx])
            for idx in range(max(0, len(lines) - 3), len(lines)):
                bottom_lines.append(lines[idx])
        top_counter, bottom_counter = Counter(top_lines), Counter(bottom_lines)
        threshold = max(3, pages_to_check * 0.2)
        header_patterns = [ln for ln, c in top_counter.most_common(30)
                           if c >= threshold and len(ln) > 2
                           and not ln.isdigit() and not re.fullmatch(r"[\W_]+", ln)]
        footer_patterns = [ln for ln, c in bottom_counter.most_common(30)
                           if c >= threshold and len(ln) > 2
                           and not ln.isdigit() and not re.fullmatch(r"[\W_]+", ln)]
        return header_patterns, footer_patterns


# ★ 改：原版的 remove_chinese_chars() 會刪光中文，中文報告必須移除此邏輯。
#     這裡完全不刪中文，只做「頁首頁尾/頁碼移除、控制字元清理、空白正規化」。


def clean_text(text, header_patterns=None, footer_patterns=None):
    header_patterns = header_patterns or []
    footer_patterns = footer_patterns or []
    lines = text.splitlines()
    cleaned_lines = []
    for line in lines:
        s = line.strip()
        if not s:
            cleaned_lines.append(line)
            continue
        is_header = any(p in s for p in header_patterns)
        is_footer = any(p in s for p in footer_patterns)
        is_page_number = (
            s.isdigit()
            or re.fullmatch(r"-\s*\d+\s*-", s)
            or re.fullmatch(r"Page\s*\d+", s, re.I)
            or re.fullmatch(r"P\.\s*\d+", s, re.I)
            or re.fullmatch(r"[ivxlcdm]+", s, re.I)
            or re.fullmatch(r"第\s*\d+\s*頁", s)          # ★ 加：中文頁碼「第 12 頁」
        )
        if not (is_header or is_footer or is_page_number):
            cleaned_lines.append(line)
    text = "\n".join(cleaned_lines)
    text = _CID_PATTERN.sub("", text)

    # 控制字元 → 空白（保留換行）
    out = []
    for ch in text:
        code = ord(ch)
        if ch in ("\n", "\r"):
            out.append(ch)
        elif (0 <= code <= 9) or (11 <= code <= 12) or (14 <= code <= 31) or code == 127:
            out.append(" ")
        else:
            out.append(ch)
    text = "".join(out)

    # ★ 改：這裡「不」呼叫 remove_chinese_chars —— 中文完整保留

    # ★ 加：清掉目錄的「引導點」（標題……頁碼 那種一長串點）。
    #   只清「連續 3 個以上」的點，所以 94.7% / 3.4.1 這種單一小數點不受影響。
    text = re.sub(r"[.．‧·・…]{3,}", " ", text)        # 行內一長串引導點 → 一個空白
    text = re.sub(r"(?m)^[\s.．‧·・…]*$", "", text)    # 整行幾乎都是點/空白 → 清空

    text = re.sub(r"[ \t]+", " ", text)       # 多個水平空白縮成一個
    text = re.sub(r"\n{3,}", "\n\n", text)    # 3+ 換行壓成 2 個
    return text


# ============================================================================
# OCR fallback
# ============================================================================
def tesseract_available():
    return shutil.which("tesseract") is not None


def fitz_avg_chars_per_page(pdf_path):
    try:
        with fitz.open(pdf_path) as doc:
            n_pages = doc.page_count
            if n_pages == 0:
                return None, 0
            total = 0
            for i in range(n_pages):
                total += len(re.sub(r"\s+", "", doc.load_page(i).get_text("text")))
            return total / n_pages, n_pages
    except Exception:
        return None, 0


def ocr_pdf_to_text(pdf_path, dpi=OCR_DPI, lang=TESSERACT_LANG, verbose=True):
    if not tesseract_available():
        raise RuntimeError("tesseract is not installed or not on PATH")
    all_pages_text = []
    scale = dpi / 72
    matrix = fitz.Matrix(scale, scale)
    with fitz.open(pdf_path) as doc, tempfile.TemporaryDirectory() as tmpdir:
        tmpdir_path = Path(tmpdir)
        total_pages = doc.page_count
        for page_index in range(total_pages):
            page = doc.load_page(page_index)
            image_path = tmpdir_path / f"page_{page_index + 1:05d}.png"
            pix = page.get_pixmap(matrix=matrix, alpha=False)
            pix.save(image_path)
            cmd = ["tesseract", str(image_path), "stdout", "-l", lang, "--psm", "3"]
            result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                    text=True, encoding="utf-8", errors="replace", check=False)
            all_pages_text.append(result.stdout.strip() if (result.returncode == 0 and result.stdout) else "")
            if verbose and (page_index + 1) % 25 == 0:
                print(f"        OCR {page_index + 1}/{total_pages} 頁...", flush=True)
    return "\n\n".join(all_pages_text)


# ============================================================================
# 主轉換流程
# ============================================================================
def decrypt_copy(pdf_path, tmpdir):
    """★ 有加密（權限保護、不需密碼）的 PDF 先用 fitz 解開，存成未加密的暫存副本。
    pdfminer 用純 Python 逐位元組解密，碰到嵌入的中文字型檔（好幾 MB）會慢到像卡住，
    而且每一頁都重解一次。fitz（MuPDF，C 寫的）解密幾乎不花時間。
    回傳要拿來處理的路徑；沒加密就回傳原路徑。原始 PDF 不會被改動。"""
    try:
        with fitz.open(pdf_path) as doc:
            if not doc.is_encrypted and not (doc.metadata or {}).get("encryption"):
                return pdf_path, False
            if doc.needs_pass:
                return pdf_path, False          # 要密碼才能開的，解不了，照原樣處理
            out = Path(tmpdir) / Path(pdf_path).name   # 檔名不變，報告裡的名字才對得上
            doc.save(str(out), encryption=fitz.PDF_ENCRYPT_NONE)
            return out, True
    except Exception:
        return pdf_path, False


def _horizontal_ratio_unrotated(page):
    """這一頁的字，在「不套用頁面旋轉」的座標下有多少比例是橫排的。
    fitz 的 rawdict 座標與行方向 dir 都是以未旋轉的頁面為準。"""
    n_h = n_all = 0
    for b in page.get_text("rawdict")["blocks"]:
        for ln in b.get("lines", []):
            n = sum(len(sp["chars"]) for sp in ln["spans"])
            n_all += n
            dx, dy = ln["dir"]
            if dx > 0.9 and abs(dy) < 0.1:
                n_h += n
    return (n_h / n_all) if n_all else 0.0, n_all


ROTATE_FIX_MIN_HORIZONTAL = 0.8   # 旋轉頁在未旋轉狀態下至少這麼多字是橫排，才拿掉旋轉設定
ROTATE_FIX_MIN_VERTICAL = 0.6     # 沒設旋轉的頁，至少這麼多字是「躺著印」的，才幫它轉 90/270 度


def _vertical_dir_unrotated(page):
    """★ 這一頁有多少字是「躺著印」的（2026-10-11 加，台塑英文年報）。
    回傳 (躺著的比例, 朝上的字數, 朝下的字數, 總字數)。
    朝上 = 字由下往上排（fitz dir ≈ (0,-1)），要順時針轉 90 度才正；
    朝下 = 字由上往下排（dir ≈ (0,1)），要轉 270 度。"""
    n_up = n_down = n_all = 0
    for b in page.get_text("rawdict")["blocks"]:
        for ln in b.get("lines", []):
            n = sum(len(sp["chars"]) for sp in ln["spans"])
            n_all += n
            dx, dy = ln["dir"]
            if abs(dx) < 0.1 and dy < -0.9:
                n_up += n
            elif abs(dx) < 0.1 and dy > 0.9:
                n_down += n
    return ((n_up + n_down) / n_all) if n_all else 0.0, n_up, n_down, n_all


def unrotate_copy(pdf_path, tmpdir):
    """★ 側躺頁轉正（2026-09-28 加）。
    年報常把橫式大表格放在「橫式頁面 + 設定旋轉 270 度」的頁上，閱讀器裡整頁是側躺的
    （南亞 2024：205 頁裡 92 頁，整段公司治理報告都是）。
    PDF 內容本身是橫排文字，但 pdfplumber 會套用頁面旋轉，文字變直排、再照直排讀，
    每一行都倒過來：
        貳、公司治理報告  →  告報理治司公、貳
        (詳細內容請參閱南亞公司2024年TCFD報告  →  告報DFCT年4202司公亞南閱參請容內細詳(
    表格格子也整個倒反，E5 完全讀不懂。
    做法：逐頁檢查，旋轉頁的文字在「未旋轉」狀態下若是橫排（≥80%），就把旋轉設定拿掉
    （內容不動），存成暫存副本再處理。之後表格分離、雙欄判斷都照原本流程跑。
    旋轉後才是正向的頁（例如掃描後轉正的頁）文字不是橫排，不會被動到。

    ★ 反過來的情況（2026-10-11 加）：台塑 2024 英文年報 238 頁裡 93 頁，
    紙沒有設旋轉，但橫式大表格的字本身是「躺著印」在直式紙上。
    pdfplumber 照由左到右讀 → the 變 eht、and 變 dna，表格格子裡字的順序也亂掉。
    做法：沒設旋轉、且 ≥60% 的字是躺著的頁，依字躺的方向設成旋轉 90 或 270 度，
    pdfplumber 套用旋轉後字就變正的。一般直式頁、正常橫排的頁不會被動到。
    原始 PDF 不會被改動。回傳 (要處理的路徑, 轉正了幾頁)。"""
    try:
        with fitz.open(pdf_path) as doc:
            fix = {}                      # 頁碼 → 要設成的旋轉角度
            for page in doc:
                if page.rotation:
                    ratio, n = _horizontal_ratio_unrotated(page)
                    if n >= 20 and ratio >= ROTATE_FIX_MIN_HORIZONTAL:
                        fix[page.number] = 0
                else:
                    vratio, n_up, n_down, n = _vertical_dir_unrotated(page)
                    if n >= 20 and vratio >= ROTATE_FIX_MIN_VERTICAL:
                        fix[page.number] = 90 if n_up >= n_down else 270
            if not fix:
                return pdf_path, 0
            for pno, rot in fix.items():
                doc[pno].set_rotation(rot)
            out_dir = Path(tmpdir) / "_unrotated"
            out_dir.mkdir(exist_ok=True)
            out = out_dir / Path(pdf_path).name          # 檔名不變，報告裡的名字才對得上
            doc.save(str(out))
            return out, len(fix)
    except Exception as exc:
        print(f"  ⚠ 側躺頁轉正失敗（{type(exc).__name__}），照原檔處理")
        return pdf_path, 0


def convert_pdf_to_txt(pdf_path, output_path, verbose=True, overwrite=False, ocr_fallback=True,
                       split_tables=True, table_mode="merge"):
    if output_path.exists() and not overwrite:
        if verbose:
            print(f"[skip] 已存在，跳過: {output_path.name}")
        return {"pdf": Path(pdf_path).name, "status": "skipped_existing"}
    with tempfile.TemporaryDirectory() as tmpdir:
        work, decrypted = decrypt_copy(pdf_path, tmpdir)
        if decrypted and verbose:
            print(f"  🔓 {Path(pdf_path).name} 有加密（權限保護），已先解開成暫存副本再處理")
        work, n_unrot = unrotate_copy(work, tmpdir)
        if n_unrot and verbose:
            print(f"  ↻ {n_unrot} 頁是側躺的（頁面旋轉或躺著印的字），已先轉正再抽字（避免文字倒反）")
        r = _convert_pdf_to_txt_inner(Path(work), output_path, verbose=verbose, overwrite=True,
                                      ocr_fallback=ocr_fallback, split_tables=split_tables,
                                      table_mode=table_mode)
        if decrypted:
            r["decrypted"] = True
        if n_unrot:
            r["unrotated_pages"] = n_unrot
        return r


def _convert_pdf_to_txt_inner(pdf_path, output_path, verbose=True, overwrite=False, ocr_fallback=True,
                              split_tables=True, table_mode="merge"):
    if output_path.exists() and not overwrite:
        if verbose:
            print(f"[skip] 已存在，跳過: {output_path.name}")
        return {"pdf": pdf_path.name, "status": "skipped_existing"}

    if verbose:
        print(f"[處理] {pdf_path.name}")

    # ★ 整份檔先判斷語言：中文走原本的路（行為完全不變），英文改用「單字數」當計量單位。
    global LANG_MODE
    LANG_MODE = detect_doc_lang(pdf_path)
    if verbose:
        _lang_label = "英文" if LANG_MODE == "en" else "中文"
        print(f"  語言：{_lang_label}")

    # 快篩：圖形檔 → 直接 OCR
    if ocr_fallback:
        avg_chars, n_pages = fitz_avg_chars_per_page(pdf_path)
        if avg_chars is not None and n_pages > 0 and avg_chars < MIN_CHARS_PER_PAGE_FOR_TEXT:
            if verbose:
                print(f"  偵測到圖形檔（{n_pages} 頁，平均每頁僅 {avg_chars:.0f} 字），直接 OCR...")
            ocr_text = ocr_pdf_to_text(pdf_path, verbose=verbose)
            cleaned_text = clean_text(ocr_text, [], [])
            final_valid_chars = len(re.sub(r"\s+", "", cleaned_text))
            low_content = final_valid_chars < OCR_MIN_CLEANED_CHARS
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(cleaned_text, encoding="utf-8")
            if verbose:
                tag = "內容過少（請檢查）" if low_content else "輸出（OCR）"
                print(f"  {tag}: {output_path}  （{final_valid_chars:,} 有效字元）\n")
            return {"pdf": pdf_path.name, "status": "success", "pages": n_pages,
                    "layout_counts": {"ocr_image_based": n_pages}, "headers_found": 0,
                    "footers_found": 0, "original_chars": len(ocr_text),
                    "cleaned_chars": len(cleaned_text), "final_valid_chars": final_valid_chars,
                    "low_content": low_content, "removed_chars": 0, "ocr_used": True,
                    "ocr_chars": len(ocr_text)}

    # ★ pdfplumber 打不開（檔案結構壞掉，例如 Unexpected EOF）→ 改用 fitz。
    #   MuPDF 遇到壞掉的目錄會自己掃檔重建，pdfminer 會直接報錯停下來。
    #   fitz 路徑沒有雙欄偵測與表格分離，照 PDF 內部的文字順序輸出。
    try:
        with pdfplumber.open(pdf_path) as _probe:
            _ = len(_probe.pages)
            _probe.pages[0].extract_text()
    except Exception as exc:
        if verbose:
            print(f"  ⚠ pdfplumber 打不開（{type(exc).__name__}），改用 fitz 讀取...")
        with fitz.open(pdf_path) as doc:
            n_pages = doc.page_count
            raw = "\n\n".join(doc.load_page(i).get_text("text") for i in range(n_pages))
        cleaned_text = clean_text(raw, [], [])
        final_valid_chars = len(re.sub(r"\s+", "", cleaned_text))
        low_content = final_valid_chars < OCR_MIN_CLEANED_CHARS
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(cleaned_text, encoding="utf-8")
        if verbose:
            print(f"  輸出（fitz）: {output_path}  （{final_valid_chars:,} 有效字元）\n")
        return {"pdf": pdf_path.name, "status": "success", "pages": n_pages,
                "layout_counts": {"fitz_fallback": n_pages}, "headers_found": 0,
                "footers_found": 0, "original_chars": len(raw),
                "cleaned_chars": len(cleaned_text), "final_valid_chars": final_valid_chars,
                "low_content": low_content, "removed_chars": 0, "ocr_used": False,
                "ocr_chars": 0, "fitz_used": True}

    if verbose:
        print("  [1/3] 檢測頁首頁尾...")
    headers, footers = detect_headers_footers(pdf_path)
    if verbose:
        print(f"        找到 {len(headers)} 個頁首, {len(footers)} 個頁尾")
        print("  [2/3] 智能提取文字...")

    all_pages_text, layout_stats = [], []
    table_blocks, n_tables, n_table_pages, table_chars = [], 0, 0, 0
    n_merged_tables = 0
    n_prose_cells, prose_chars = 0, 0
    reject_counter = Counter()
    with pdfplumber.open(pdf_path) as pdf:
        for i, page in enumerate(pdf.pages, start=1):
            page = dedupe(page)
            body_page = page
            prose_back = []
            # ★ 表格分離：在雙欄判斷「之前」用整頁找，不然雙欄會先把表格從中間切成兩半
            if split_tables:
                found, rejected = find_real_tables(page)
                reject_counter.update(rejected)
                if found:
                    body_page = remove_regions(page, [bbox for bbox, _ in found])
                    n_table_pages += 1
                    for k, (bbox, rows) in enumerate(found, start=1):
                        block = format_table_block(i, k, rows)
                        table_blocks.append(block)
                        table_chars += len(re.sub(r"\s+", "", block))
                        n_tables += 1
                        if table_mode == "merge" and is_prose_table(rows):
                            # ★ 文字型表格：一列一句放回正文（表頭當標籤）。數字表留在表格檔
                            prose_back.extend(table_to_sentences(rows))
                            n_merged_tables += 1
                        else:
                            # separate 模式：只把說明型格子放回正文，其餘留在表格檔
                            for r in rows:
                                for c in r:
                                    if is_prose_cell(c):
                                        prose_back.append(c)
                    n_prose_cells += len(prose_back)
                    prose_chars += sum(len(c) for c in prose_back)
            text, layout = extract_page_smart(body_page)
            if prose_back:
                # 放在這頁正文後面，每格獨立成段；切句只看句子本身，位置前後不影響分析
                text = (text or "") + "\n\n" + "\n\n".join(prose_back)
            all_pages_text.append(text)
            layout_stats.append(layout)
            if verbose and i % 50 == 0:
                print(f"        處理 {i}/{len(pdf.pages)} 頁...")
    full_text = "\n\n".join(all_pages_text)
    layout_counts = Counter(layout_stats)
    if verbose:
        print(f"        完成 {len(layout_stats)} 頁；版面分佈: {dict(layout_counts)}")
        print(f"        原始長度: {len(full_text):,} 字元")
        if split_tables:
            print(f"        ★ 表格分離：{n_table_pages} 頁有表格，共移出 {n_tables} 個表、"
                  f"{table_chars:,} 字；" +
                  (f"其中 {n_merged_tables} 張文字型表轉成 {n_prose_cells} 句放回正文"
                   f"（{prose_chars:,} 字），其餘數字表留在表格檔" if table_mode == "merge"
                   else f"其中 {n_prose_cells} 個說明型格子（{prose_chars:,} 字）放回正文"))
            if reject_counter:
                print(f"          判定不是表格而保留在正文：{dict(reject_counter)}")
        print("  [3/3] 清理文本...")
    cleaned_text = clean_text(full_text, headers, footers)
    removed = len(full_text) - len(cleaned_text)
    if verbose:
        print(f"        清理完成: {len(cleaned_text):,} 字元 (移除 {removed:,})")

    ocr_used, ocr_chars = False, 0
    valid_char_count = len(re.sub(r"\s+", "", cleaned_text))
    raw_cid_ratio = cid_ratio(full_text)
    broken_font = raw_cid_ratio >= 0.3

    if ocr_fallback and (valid_char_count < OCR_MIN_CLEANED_CHARS or broken_font):
        if verbose:
            if broken_font:
                print(f"        偵測到大量 (cid) 亂碼 (約 {raw_cid_ratio:.0%})，改用 OCR...")
            else:
                print(f"        有效文字太少 ({valid_char_count:,})，改用 OCR...")
        ocr_text = ocr_pdf_to_text(pdf_path, verbose=verbose)
        ocr_chars = len(ocr_text)
        ocr_cleaned_text = clean_text(ocr_text, [], [])
        if len(ocr_cleaned_text.strip()) > len(cleaned_text.strip()):
            cleaned_text = ocr_cleaned_text
            ocr_used = True
            if verbose:
                print(f"        OCR 完成: {len(cleaned_text):,} 字元")
        elif verbose:
            print(f"        OCR 完成但文字仍不足: {len(ocr_cleaned_text.strip()):,}")

    final_valid_chars = len(re.sub(r"\s+", "", cleaned_text))
    low_content = final_valid_chars < OCR_MIN_CLEANED_CHARS
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(cleaned_text, encoding="utf-8")

    # ★ 表格另存（走 OCR 的話正文已換成 OCR 結果，表格資訊不可信，就不存）
    table_path = None
    if split_tables and table_blocks and not ocr_used:
        table_dir = output_path.parent / "_表格"
        table_dir.mkdir(parents=True, exist_ok=True)
        table_path = table_dir / f"{output_path.stem}_表格.txt"
        table_path.write_text("\n\n".join(table_blocks), encoding="utf-8")

    if verbose:
        if low_content:
            print(f"  內容過少 ({final_valid_chars:,})，已輸出但建議檢查: {output_path}\n")
        else:
            print(f"  輸出: {output_path}")
            if table_path:
                print(f"  表格: {table_path}")
            print()

    return {"pdf": pdf_path.name, "status": "success", "pages": len(layout_stats),
            "layout_counts": dict(layout_counts), "headers_found": len(headers),
            "footers_found": len(footers), "original_chars": len(full_text),
            "cleaned_chars": len(cleaned_text), "final_valid_chars": final_valid_chars,
            "low_content": low_content, "removed_chars": removed, "ocr_used": ocr_used,
            "ocr_chars": ocr_chars,
            "n_tables": n_tables if not ocr_used else 0,
            "n_table_pages": n_table_pages if not ocr_used else 0,
            "table_chars": table_chars if not ocr_used else 0,
            "n_prose_cells": n_prose_cells if not ocr_used else 0,
            "n_merged_tables": n_merged_tables if not ocr_used else 0}


def write_conversion_report(output_dir, results):
    report_path = output_dir / "_轉檔報告.csv"

    def status_label(r):
        st = str(r.get("status", ""))
        if st.startswith("error"):
            return "失敗（沒有輸出檔）"
        if st == "skipped_existing":
            return "已存在略過"
        if r.get("low_content"):
            return "內容過少（請檢查）"
        return "成功"

    def note(r):
        st = str(r.get("status", ""))
        if st.startswith("error"):
            return st[len("error:"):].strip() if st.startswith("error:") else st
        if r.get("low_content"):
            return "有效文字過少：可能掃描檔/字型損壞/OCR失敗，建議人工檢查"
        if r.get("fitz_used"):
            return "pdfplumber 打不開，改用 fitz 讀取（沒有雙欄偵測與表格分離）"
        if r.get("decrypted"):
            return "PDF 有加密（權限保護），已先解開再轉"
        return ""

    try:
        with open(report_path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["檔名", "狀態", "頁數", "有效字元", "使用OCR",
                        "移出表格數", "有表格的頁數", "移出表格字數", "放回正文的表數", "放回正文的句數", "備註"])
            for r in results:
                w.writerow([r.get("pdf", ""), status_label(r), r.get("pages", ""),
                            r.get("final_valid_chars", r.get("cleaned_chars", "")),
                            "是" if r.get("ocr_used") else "",
                            r.get("n_tables", ""), r.get("n_table_pages", ""),
                            r.get("table_chars", ""), r.get("n_merged_tables", ""),
                            r.get("n_prose_cells", ""), note(r)])
    except Exception as exc:
        print(f"轉檔報告寫入失敗: {type(exc).__name__}: {exc}")


def iter_pdf_files(pdf_dir):
    return sorted(p for p in pdf_dir.iterdir()
                  if p.is_file() and p.suffix.lower() == ".pdf")


def load_skip_set(healthcheck_csv, skip_grades):
    """讀健檢報告，回傳「要跳過的檔名(不含副檔名)集合」。
    skip_grades：判定欄裡包含這些關鍵字的就跳過（例如 ['嚴重']）。"""
    import csv as _csv
    skip = set()
    try:
        with open(healthcheck_csv, encoding="utf-8-sig", newline="") as f:
            for row in _csv.DictReader(f):
                verdict = str(row.get("判定", ""))
                name = str(row.get("檔名", "")).strip()
                if not name:
                    continue
                if any(kw in verdict for kw in skip_grades):
                    skip.add(Path(name).stem)     # 用 stem 比對，忽略副檔名
    except Exception as exc:
        raise SystemExit(f"讀健檢報告失敗：{healthcheck_csv}\n  {type(exc).__name__}: {exc}")
    return skip


def existing_txt_needs_redo(txt_path):
    try:
        text = txt_path.read_text(encoding="utf-8", errors="replace")
    except Exception as exc:
        return True, f"讀取失敗（{type(exc).__name__}）"
    ratio = cid_ratio(text)
    if ratio >= REDO_IF_CID_RATIO_ABOVE:
        return True, f"(cid) 亂碼佔比過高（{ratio:.0%}）"
    valid = len(re.sub(r"\s+", "", text))
    if valid < REDO_IF_VALID_CHARS_BELOW:
        return True, f"有效文字過少（{valid} 字元）"
    return False, ""


def batch_convert_pdfs(pdf_dir, output_dir, max_files=None, overwrite=False,
                       skip_set=None, only=None, split_tables=True, table_mode="merge"):
    output_dir.mkdir(parents=True, exist_ok=True)
    pdf_files = iter_pdf_files(pdf_dir)
    skip_set = skip_set or set()
    if only:
        pdf_files = [p for p in pdf_files if any(o in p.stem for o in only)]
        print(f"--only 篩選後剩 {len(pdf_files)} 份：{[p.name for p in pdf_files][:10]}")
        if not pdf_files:
            raise SystemExit("--only 沒有對到任何 PDF，檢查一下檔名。")
    print(f"表格分離：{'開啟' if split_tables else '關閉（舊版行為）'}"
          + (f"｜表格處理：{'一列一句放回正文（另存表格檔備查）' if table_mode=='merge' else '只留在表格檔'}" if split_tables else "") + "\n")

    # 依健檢報告先濾掉「要跳過」的檔（例如嚴重壞），這次不轉
    n_skipped_bad = 0
    if skip_set:
        kept = []
        for p in pdf_files:
            if p.stem in skip_set:
                n_skipped_bad += 1
            else:
                kept.append(p)
        pdf_files = kept
        print(f"⚠ 依健檢報告跳過『壞檔』 {n_skipped_bad} 份（留待之後處理），本次只處理其餘 {len(pdf_files)} 份。\n")

    to_convert, healthy_skipped = [], 0
    if overwrite:
        to_convert = [(p, "強制重轉") for p in pdf_files]
    else:
        for p in pdf_files:
            txt_path = output_dir / f"{p.stem}.txt"
            if not txt_path.exists():
                to_convert.append((p, "缺少 txt（新檔案）"))
            else:
                needs, reason = existing_txt_needs_redo(txt_path)
                if needs:
                    to_convert.append((p, reason))
                else:
                    healthy_skipped += 1
    if max_files:
        to_convert = to_convert[:max_files]

    print(f"來源共 {len(pdf_files)} 個 PDF｜既有正常沿用 {healthy_skipped}｜這次(重)轉 {len(to_convert)}")
    print(f"來源: {pdf_dir}\n輸出: {output_dir}")
    print("=" * 70 + "\n")

    results = []
    for pdf_path, reason in tqdm(to_convert, desc="轉換中"):
        output_path = output_dir / f"{pdf_path.stem}.txt"
        print(f"[原因] {reason}")
        try:
            result = convert_pdf_to_txt(pdf_path, output_path, verbose=True, overwrite=True,
                                        split_tables=split_tables, table_mode=table_mode)
            result["redo_reason"] = reason
            results.append(result)
        except Exception as exc:
            print(f"[錯誤] {pdf_path.name} | {type(exc).__name__}: {str(exc)[:100]}\n")
            results.append({"pdf": pdf_path.name,
                            "status": f"error: {type(exc).__name__}: {str(exc)[:100]}",
                            "redo_reason": reason})
        write_conversion_report(output_dir, results)

    success = sum(1 for r in results if r.get("status") == "success" and not r.get("low_content"))
    low = sum(1 for r in results if r.get("status") == "success" and r.get("low_content"))
    errors = sum(1 for r in results if str(r.get("status", "")).startswith("error"))
    print("=" * 70)
    print(f"完成｜成功 {success}｜內容過少 {low}｜既有沿用 {healthy_skipped}｜失敗 {errors}")
    print(f"轉檔報告: {output_dir / '_轉檔報告.csv'}")
    return results


def main():
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--pdf_dir", required=True, help="中文報告書 PDF 所在資料夾")
    ap.add_argument("--out_dir", required=True, help="輸出 txt 的資料夾")
    ap.add_argument("--max_files", type=int, default=None, help="最多處理幾份（先試一份可設 1）")
    ap.add_argument("--overwrite", action="store_true", help="不管好壞全部重轉")
    ap.add_argument("--healthcheck", default="",
                    help="健檢報告 _PDF健檢報告.csv 的路徑；提供後可用 --skip_grade 跳過壞檔")
    ap.add_argument("--skip_grade", default="嚴重",
                    help="判定欄含此關鍵字的檔跳過（預設『嚴重』＝只跳過嚴重壞，其餘照轉）")
    ap.add_argument("--only", default="",
                    help="只轉檔名含這些字串的 PDF，逗號分隔。例：KYG0488D1051_2017CN")
    ap.add_argument("--table_mode", choices=["merge","separate"], default="merge",
                    help="merge=表格一列轉成一句話放回正文（預設，一家公司一個檔）；"
                         "separate=表格只留在 _表格 子資料夾，不放回正文")
    ap.add_argument("--no_table_split", action="store_true",
                    help="關閉表格分離（等於舊版 pdf_to_txt_CN.py 的行為），做對照組用")
    args = ap.parse_args()

    pdf_dir = Path(args.pdf_dir)
    out_dir = Path(args.out_dir)
    if not pdf_dir.exists():
        raise SystemExit(f"找不到 PDF 資料夾：{pdf_dir}")
    out_dir.mkdir(parents=True, exist_ok=True)

    skip_set = set()
    if args.healthcheck:
        grades = [g for g in args.skip_grade.split(",") if g.strip()]
        skip_set = load_skip_set(args.healthcheck, grades)
        print(f"已讀健檢報告，將跳過判定含 {grades} 的 {len(skip_set)} 份檔。")

    print("=" * 70)
    print("批次 PDF 轉 TXT（中文版・表格分離）")
    print("=" * 70 + "\n")
    only = [o.strip() for o in args.only.split(",") if o.strip()]
    batch_convert_pdfs(pdf_dir, out_dir, max_files=args.max_files,
                       overwrite=args.overwrite, skip_set=skip_set,
                       only=only, split_tables=not args.no_table_split,
                       table_mode=args.table_mode)


if __name__ == "__main__":
    main()

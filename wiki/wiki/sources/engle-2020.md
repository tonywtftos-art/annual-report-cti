---
type: source
title: Engle et al. (2020) 氣候變遷詞彙（字典 3 的背景）
authors: Engle, Giglio, Kelly, Lee, Stroebel
year: 2020
journal: Review of Financial Studies
tier: A+
updated: 2026-12-19
verification: 全文
source_file: Engle字典.pdf
---

# Engle et al. (2020)：對沖氣候變遷新聞（字典 3 的背景）

## 一句話

作者把 74 份權威的氣候文件整理成「氣候變遷詞彙」（Climate Change Vocabulary，CCV），再比對《華爾街日報》每個月的內容，做出氣候新聞指數。**我們沒有直接用它當字典**；它是 [[li-2024]]（Dict 3）補充詞彙時引用的來源。

## 基本資料

| 項目 | 內容 |
|---|---|
| 作者 | Robert F. Engle、Stefano Giglio、Bryan Kelly、Heebum Lee、Johannes Stroebel |
| 篇名 | Hedging Climate Change News |
| 期刊 | *Review of Financial Studies*, 33(3), 1184–1216 |
| 等級 | 財務 A+ |
| 研究類型 | 方法＋實證（文字分析、資產定價） |

## 研究問題

能不能建立投資組合，動態對沖氣候變遷風險？（摘要 p.1184）`[全文]`

## 資料與方法

- **氣候變遷詞彙**（p.1192）`[全文]`：
  - 收集 19 份氣候白皮書（來源包括 IPCC、美國環保署 EPA 等）
  - 加上 55 份氣候名詞解釋（來源包括聯合國、NASA、IPCC、EPA 等）
  - 把 74 份文件合併成 CCV：所有不重複的詞（字根化後的單字和雙字詞）和出現頻率
- **新聞指數**：把《華爾街日報》每月內容和 CCV 都轉成 tf-idf，計算兩者的相關程度（pp.1186, 1193）`[全文]`

## 主要發現

- 用公司的 ESG 評分建立的對沖投資組合，在樣本內和樣本外都能有效對沖氣候新聞的變化（摘要 p.1184）`[全文]`

## 判斷標準

不是逐句分類；是整份報紙和 CCV 的相似度。

## 缺口與限制

- **我們看到的**：CCV 是用來衡量**新聞**的整體氣候熱度，不是用來判斷單句。我們流程中沒有直接使用 CCV。

## 對本專案的用處

| 用途 | 說明 |
|---|---|
| Dict 3 的來源背景 | [[li-2024]] 用 Engle et al. 提到的白皮書補充 bigram（Li et al. p.1790）`[全文]` |
| 文獻回顧 | 說明氣候文字分析從「新聞指數」發展到「公司層級字典」的脈絡 |

## 相關頁面

- [[li-2024]]、[[sautner-2023]]（Sautner 也拿 EGKLS 指數比較，p.1454）
- 流程：[[final-project-method]]

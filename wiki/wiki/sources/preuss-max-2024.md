---
type: source
title: Preuss & Max (2024) 字典 1：環境價值宣示 n-gram
authors: Preuss, Max
year: 2024
journal: Accounting, Organizations and Society
tier: A+
updated: 2026-12-19
verification: 全文
source_file: 字典來源1_Preuss, S., & Max, M. M. (2024)..pdf
---

# Preuss & Max (2024)：公司說的價值觀，和政治獻金一致嗎？（字典 1）

## 一句話

作者從 S&P 500 公司的年報、股東會資料和新聞稿中，人工挑出公司用來**表態支持多元或環保**的 2～4 字詞組（n-gram），做成字典。我們的 **Dict 1** 就是這份字典裡的「Environmental」詞組，用來在年報中找出談環境的句子。

## 基本資料

| 項目 | 內容 |
|---|---|
| 作者 | Susanne Preuss、Malte M. Max |
| 篇名 | Do firms put their money where their mouth is? Sociopolitical claims and corporate political activity |
| 期刊 | *Accounting, Organizations and Society*, 113, 101510 |
| 等級 | 會計 A+ |
| 研究類型 | 實證＋文字分析（字典法） |

## 研究問題

公司公開表態支持多元與環保（sociopolitical claims），它的政治獻金（PAC contributions）是不是也流向支持這些議題的政治人物？（摘要 p.1）`[全文]`

## 資料與方法

- **建字典的資料**：S&P 500 成分股 735 家公司、2010–2020 年共 372,946 份文件，包括 358,919 份新聞稿、7,390 份 10-K、6,647 份股東會委託書（p.5）`[全文]`
- **建字典的步驟**（p.5）`[全文]`：
  1. 從 Baier et al. (2020)、Bhagwat et al. (2020)、Larcker et al. (2018)、Mkrtchyan et al. (2021) 的詞表出發，搜尋所有文件。
  2. 文件太多無法逐句人工檢查，所以改成產生 **2～4 個字的詞組**（n-gram），**人工逐一檢查**這些詞組是不是穩定地用來表達和環境、多元有關的正面價值宣示。
  3. 最後的字典列在 Table 2，依主題分類（p.6）。
- **為什麼要人工檢查**："many keywords (e.g., 'climate change' and 'global warming'), are repeatedly used to describe laws that may adversely affect company cash flows and are thus unsuitable for identifying sociopolitical claims in company disclosures"（p.5）`[全文]`
- **為什麼選字典法而不是機器學習**：這類宣示常用固定措辭（例如 "netzero carbon"），比沒有明說的概念容易用詞組抓到（p.6）`[全文]`

## 主要發現

- 公司的政治獻金大多流向評分較低的政治人物，但做出較多環保或多元宣示的公司，獻金比較會流向評分較高的政治人物（摘要 p.1）`[全文]`

## 判斷標準

一句話（或一份文件）出現 Table 2 的環境詞組，就算有環境宣示。作者用兩種計數：
- `times`：一年內詞組出現的總次數
- `docs`：一年內至少含兩個不同環境詞組的文件數（p.5）`[全文]`

## 標準從哪來

起點詞表來自四篇先前研究（p.5）；最後的詞組是作者**人工檢查**後保留的 `[全文]`

## 缺口與限制

- **作者說的**：字典是用美國公司的英文文件建的（S&P 500）（p.5）`[全文]`
- **我們看到的**：
  - 這份字典抓的是**價值宣示**（例如 "commitment to the environment"、"protect our planet"），偏向「說」的語言，不是「做」的語言。所以它適合用來**找出談環境的句子**，不能用來判斷句子是否具體。`[推測]`
  - 台灣公司英文年報的措辭可能和美國公司不同，有些詞組可能抓不到。`[推測]`

## 對本專案的用處

| 用途 | 說明 |
|---|---|
| 篩環境句（Dict 1） | `pipeline/Dict_E/Dict 1.xlsx`，共 116 個詞組，取自 Table 2 的 Environmental 類（p.6） |
| 不負責判斷 | 只用來找候選環境句；承諾與具體由 LLM 判斷 |

## 相關頁面

- 篩句：[[env-sentence-filtering]]
- 流程：[[final-project-method]]
- 其他字典：[[sautner-2023]]、[[li-2024]]、[[lin-2024]]

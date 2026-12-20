---
type: source
title: Huang, Wang & Yang (2023) FinBERT
authors: Huang, Wang, Yang
year: 2023
journal: Contemporary Accounting Research
tier: A+
updated: 2026-12-19
verification: 全文
source_file: finbert.pdf
---

# Huang, Wang & Yang (2023)：FinBERT

## 一句話

作者用大量財經文字訓練出 FinBERT，它判斷財經句子的情緒、以及一句話屬於環境、社會、治理（ESG）哪一類，都比字典和傳統機器學習方法準。我們用作者公開的 **FinBERT-ESG** 模型，和字典一起**篩出環境句**。

## 基本資料

| 項目 | 內容 |
|---|---|
| 作者 | Allen H. Huang、Hui Wang、Yi Yang |
| 篇名 | FinBERT: A Large Language Model for Extracting Information from Financial Text |
| 期刊 | *Contemporary Accounting Research*, 40(2), 806–841 |
| 等級 | 會計 A+ |
| 研究類型 | 方法（語言模型） |
| 模型公開 | 作者公開微調好的情緒與 ESG 模型（https://github.com/yya518/FinBERT）（p.836）`[全文]` |

## 研究問題

專門用財經文字訓練的語言模型，能不能比字典和其他機器學習方法更準確地從財經文字中擷取資訊？（摘要 p.806）`[全文]`

## 資料與方法

- **預訓練資料**：財經文字共 49 億個字詞（4.9 billion tokens）（p.813）`[全文]`
- **情緒分類**：10,000 句分析師報告的句子（p.808）`[全文]`
- **ESG 分類**（p.824）`[全文]`：
  - 人工標註 2,000 **句**，分成環境、社會、治理、非 ESG 四類，分類依 MSCI (2022)
  - 環境的例子：氣候變遷、自然資本、污染與廢棄物、環境機會
  - 句子來自 CSR 報告與 10-K 的 MD&A；選每個 GICS 產業中最大和最小的 S&P 500 公司，共 20 家
  - 81% 訓練、9% 驗證、10% 測試

## 主要發現

- 情緒分類準確率 88.2%，高於字典法和其他方法（p.809）`[全文]`
- ESG 分類準確率 89.5%，高於其他非 BERT 方法（p.824）`[全文]`
- 訓練資料越少，FinBERT 的優勢越大（p.810）`[全文]`

## 判斷標準

只分「**主題**」（是不是 E、S、G），**不判斷**做了沒有、具不具體。

## 標準從哪來

ESG 四類依 MSCI (2022) 的分類（p.824）`[全文]`

## 缺口與限制

- **我們看到的**：
  - 它只能告訴我們「這句在講環境」，分不出「已經做了」和「計畫要做」。
  - 訓練句子來自美國公司的 CSR 報告和 10-K，和台灣公司英文年報的用語可能不同。`[推測]`

## 對本專案的用處

| 用途 | 說明 |
|---|---|
| 篩環境句 | `英文年報_PDF到句子表.py` 的 `add_finbert` 用 Hugging Face 上的 `yiyanghkust/finbert-esg`，句子被判為 Environmental 就算環境句，和字典取**聯集** |
| 方法依據 | 作者以**句子**為單位標註 ESG（p.824），支持我們逐句篩選的做法 |
| 不負責判斷 | 承諾與具體交給 LLM |

## 相關頁面

- 篩句：[[env-sentence-filtering]]
- 流程：[[final-project-method]]
- 對照：[[bingler-2024]]（同樣是 BERT 系列模型）

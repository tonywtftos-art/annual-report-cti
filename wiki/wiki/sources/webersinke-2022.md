---
type: source
title: Webersinke et al. (2022) ClimateBERT 語言模型
authors: Webersinke, Kraus, Bingler, Leippold
year: 2022
journal: arXiv:2110.12010（v3，2022）
tier: 不在清單（預印本）
updated: 2026-12-19
verification: 全文
source_file: climate bert.pdf
---

# Webersinke et al. (2022)：ClimateBERT

## 一句話

作者把一般的語言模型（DistilRoBERTa）再用 200 多萬段**氣候相關文字**訓練，做出懂氣候用語的 ClimateBERT。[[bingler-2024]] 判斷「承諾」「具體」的模型，就是在 ClimateBERT 上再訓練出來的。

## 基本資料

| 項目 | 內容 |
|---|---|
| 作者 | Nicolas Webersinke、Mathias Kraus、Julia Anna Bingler、Markus Leippold |
| 篇名 | ClimateBERT: A Pretrained Language Model for Climate-Related Text |
| 出處 | arXiv:2110.12010v3（2022 年 12 月版），預印本 |
| 等級 | **不在期刊清單**；只當工具來源，不當判斷規則依據 |
| 研究類型 | 方法（語言模型） |

## 研究問題

用氣候文字再訓練語言模型，能不能讓氣候相關的文字分析任務更準？（摘要 p.1）`[全文]`

## 資料與方法

- **起點**：DistilRoBERTa（一般領域的預訓練模型）（p.4）`[全文]`
- **氣候文字語料**（表 1，p.3）`[全文]`：
  - 新聞 1,025,412 段
  - 研究摘要 530,819 段
  - 公司氣候報告 490,292 段
  - 合計 2,046,523 段
- **測試任務**（表 4，p.4）`[全文]`：
  - 氣候相關與否：1,220 段（1,000 是／220 否），段落取自公司年報或永續報告書
  - 語氣（機會／中立／風險）：1,000 段
  - 事實查核：2,745 筆
- 模型與程式公開在 GitHub 和 Hugging Face（p.2）`[全文]`

## 主要發現

- 在遮字預測任務上進步 48%，各項氣候任務的錯誤率降低 3.57%～35.71%（摘要 p.1）`[全文]`

## 判斷標準

附錄的標註規則：只要段落和氣候相關就標「是」，這是 [[bingler-2024]] 附錄 C.1 的前身（p.8）`[全文]`

## 缺口與限制

- **作者說的**：測試資料集都很小（p.6）`[全文]`
- **我們看到的**：
  - 模型以**段落**訓練，我們以句子判讀，直接套用會有落差（[[bingler-2024]] 同樣的問題）。
  - 月會簡報（1117）第 17 頁的實測：模型把「climate control」（汽車空調）和「organizational climate」（組織氣氛）都以接近 1 的機率判成氣候相關 `[二手]`。這是我們**改用 LLM 判斷**的原因之一。

## 對本專案的用處

| 用途 | 說明 |
|---|---|
| 模型脈絡 | 說明 Bingler 的承諾／具體模型從哪裡來 |
| 不直接使用 | 我們沿用 Bingler 的**判斷規則與流程**，改用 LLM 判讀，不跑這個模型 |

## 相關頁面

- [[bingler-2024]]、[[cheap-talk-index]]、[[final-project-method]]

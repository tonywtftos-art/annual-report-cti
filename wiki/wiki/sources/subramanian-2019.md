---
type: source
title: Subramanian, Cohn & Baldwin (2019) 政見具體度（具體性的源頭）
authors: Subramanian, Cohn, Baldwin
year: 2019
journal: EMNLP-IJCNLP 2019（研討會論文）
tier: 不在清單（研討會）
updated: 2026-12-19
verification: 全文
source_file: cbert 具體來源.pdf
---

# Subramanian et al. (2019)：預測競選政見有多具體

## 一句話

作者把澳洲政黨的競選政見分成 7 個具體程度，訓練模型自動判斷。[[bingler-2024]] 附錄 C.4 的「具體／不具體」判斷條件，就是借用這套量表再改寫的。

## 基本資料

| 項目 | 內容 |
|---|---|
| 作者 | Shivashankar Subramanian、Trevor Cohn、Timothy Baldwin |
| 篇名 | Deep Ordinal Regression for Pledge Specificity Prediction |
| 出處 | *Proceedings of EMNLP-IJCNLP 2019*, pp. 1729–1740 |
| 等級 | **不在期刊清單**（研討會論文）；只作為 Bingler 定義的追溯來源 |
| 研究類型 | 方法（自然語言處理） |

## 研究問題

能不能用模型自動預測競選政見的具體程度？（摘要 p.1729）`[全文]`

## 資料與方法

- **資料**：澳洲兩大黨 1980–2016 年、11 次聯邦選舉的政見，超過 12,000 句人工標註（摘要 p.1729）`[全文]`
- **量表**：採用 Pomper and Lederman (1980) 的 7 級分類（表 1，p.1731）`[全文]`

| 等級 | 名稱 | 定義（表 1） |
|---|---|---|
| 1 | Not a pledge | 提供事實、問候、贊成或批評政策 |
| 2 | Rhetorical | 基於道德價值、適用所有人 |
| 3 | General | 無形的目標，也沒說怎麼做 |
| 4 | Continuity | 承諾維持現行政策 |
| 5 | Goal | 有形的成果和目標，但沒說怎麼做 |
| 6 | Action | 說了怎麼做，但沒有具體細節 |
| 7 | Detailed | 清楚說明達成目標的行動細節 |

- 作者說這個量表是一個**承諾與具體程度一起遞增**的非線性順序（p.1729）`[全文]`

## 主要發現

- 深度序數迴歸模型的表現優於基準方法（摘要 p.1729）`[全文]`

## 和 Bingler 附錄 C.4 的對應（月會簡報 1117 第 15 頁的整理）`[二手]`

- Bingler 的「不具體①」「不具體③」「具體③」幾乎直接改寫自第 1、3、7 級
- 第 4、6 級沒有被採用
- Bingler 把原本合在一起的「承諾」和「具體」**拆成兩個標籤**

## 對本專案的用處

| 用途 | 說明 |
|---|---|
| 追溯定義 | 說明 Bingler 具體性條件的來源 |
| prompt 例句 | 表 1 的例句可以幫助理解每一級，但它們是政治演說，不是企業揭露，不直接放進 prompt |

## 相關頁面

- [[bingler-2024]]、[[specificity]]、[[cheap-talk-index]]

---
type: source
title: Sautner et al. (2023) 字典 2：氣候變遷暴露 bigram
authors: Sautner, van Lent, Vilkov, Zhang
year: 2023
journal: Journal of Finance
tier: A+
updated: 2026-12-19
verification: 全文
source_file: 字典來源2_Sautner, Z., Van Lent, L., Vilkov, G. and Zhang, R. (2023).pdf
---

# Sautner et al. (2023)：公司層級的氣候變遷暴露（字典 2）

## 一句話

作者用**機器學習的關鍵詞探索演算法**，從法說會逐字稿中找出談氣候變遷的雙字詞組（bigram），分成「機會、實體、法規」三類，用來衡量公司受氣候變遷影響的程度。我們的 **Dict 2** 就是這三類 bigram。

## 基本資料

| 項目 | 內容 |
|---|---|
| 作者 | Zacharias Sautner、Laurence van Lent、Grigory Vilkov、Ruishen Zhang |
| 篇名 | Firm-Level Climate Change Exposure |
| 期刊 | *Journal of Finance*, 78(3), 1449–1498 |
| 等級 | 財務 A+ |
| 研究類型 | 方法＋實證（文字分析） |
| 資料公開 | 作者把暴露分數放在 OSF（p.1449 註腳）`[全文]` |

## 研究問題

能不能從法說會內容，衡量投資人和經理人有多關注一家公司受氣候變遷的影響？（摘要 p.1449）`[全文]`

## 資料與方法

- **資料**：34 國、超過 10,000 家公司、2002–2020 年的法說會逐字稿（摘要 p.1449）`[全文]`
- **為什麼不用現成詞表**：談氣候的用語很冷門、變化很快，而且常和法規、稅務抵減、技術突破混在一起討論；用訓練文庫或預先指定的詞表處理不好（p.1459）`[全文]`
- **找詞的方法**（pp.1459–1460）`[全文]`：
  1. 改編 King, Lam, and Roberts (2017) 的關鍵詞探索演算法。
  2. 先給一小組「明確和氣候變遷有關」的起始 bigram。
  3. 演算法用起始 bigram 找出明確談氣候的句子，再用監督式學習找出能區分氣候句和其他句的新 bigram。
  4. 對「機會、法規、實體」三個主題分別重跑一次，刪掉出現在兩個以上主題的 bigram，得到三組不重疊的詞。
- **計分**：法說會中氣候 bigram 出現次數 ÷ 全部 bigram 數（式 1，p.1461）`[全文]`

## 主要發現

- 這些暴露指標能預測綠色技術的就業和綠色專利，而且反映在選擇權和股票市場的價格中（摘要 p.1449）`[全文]`

## 判斷標準

一段文字出現某一組 bigram，就算談到該類氣候議題（機會／實體／法規）。

## 標準從哪來

改編 King, Lam, and Roberts (2017) 的演算法（p.1459）`[全文]`

## 缺口與限制

- **作者說的**：這些指標衡量的是法說會參與者的**關注程度**，不是公司真正的基本面暴露（p.1460）`[全文]`
- **我們看到的**：
  - 字典是從**法說會口語**找出來的，年報是書面語，有些 bigram（例如風場、電廠名稱）在台灣公司年報中幾乎不會出現。`[推測]`
  - bigram 很多，雜訊句可能會增加，所以後面要靠 LLM 再篩一次。`[推測]`

## 對本專案的用處

| 用途 | 說明 |
|---|---|
| 篩環境句（Dict 2） | `pipeline/Dict_E/Dict 2-*_bigrams_4.pkl`，三個檔（opportunity／physical／regulatory），合計 3,012 個 bigram。檔案來源（作者公開資料）尚待確認 `[二手]` |

## 相關頁面

- 篩句：[[env-sentence-filtering]]
- 流程：[[final-project-method]]
- 其他字典：[[preuss-max-2024]]、[[li-2024]]、[[lin-2024]]；背景：[[engle-2020]]

---
type: source
title: Bingler et al. (2024) 氣候揭露中的空話（含網路附錄）
authors: Bingler, Kraus, Leippold, Webersinke
year: 2024
journal: Journal of Banking & Finance
tier: A Tier-1
updated: 2026-12-19
verification: 全文
source_file: climate bert2.pdf；網路附錄 climatebert mmc1.pdf
---

# Bingler et al. (2024)：氣候揭露中的「空話」

## 一句話

作者用 AI 模型讀年報裡的氣候段落，先判斷段落有沒有講公司的**作為或目標**（承諾），再判斷**講得具不具體**，算出每家公司的「空話指數」（Cheap Talk Index，CTI）。**期末專案的公司分數就是照這篇的 CTI 做的**，只是把模型換成 LLM，判斷規則照抄網路附錄。

## 基本資料

| 項目 | 內容 |
|---|---|
| 作者 | Julia Anna Bingler、Mathias Kraus、Markus Leippold、Nicolas Webersinke |
| 篇名 | How cheap talk in climate disclosures relates to climate initiatives, corporate emissions, and reputation risk |
| 期刊 | *Journal of Banking & Finance*, 164, 107191 |
| 等級 | 財務 A Tier-1 |
| DOI | 10.1016/j.jbankfin.2024.107191 |
| 網路附錄 | 正文 Appendix B 註明補充資料在線上（p.15）；檔案為 `climatebert mmc1.pdf`，頁碼 46–62 |
| 研究類型 | 實證＋方法（文字分類模型） |

## 研究問題

加入氣候倡議（TCFD、SBTi、Climate Action 100+）的公司，氣候承諾是不是比較具體？空話多寡和排放、聲譽風險有沒有關係？（假說 1–6，p.4）`[全文]`

## 資料與方法

- **樣本**：MSCI World 指數成分股 1,543 家公司、14,618 份年報，2010–2020 年（p.5）`[全文]`
- **為什麼用年報**：TCFD 等倡議鼓勵在年報揭露；年報是利害關係人找財務相關資訊的地方；年報有法律約束，揭露誘因比永續報告書更準確（p.5）`[全文]`
- **分析單位：段落**。PDF 用 Apache Tika 轉文字，段落要超過 3 行、至少 30 字（其中至少 20 個不同字）、字母至少佔 70%、至少一個句點（附錄 E，p.54）`[全文]`
- **模型**：在 ClimateBERT（[[webersinke-2022]]）上分別微調，接力判斷（p.5）`[全文]`：
  1. 段落跟氣候有沒有關（無關的丟掉）
  2. 對所有氣候段落判斷承諾（commitment）和具體性（specificity）
  3. 依公司和年度加總
- **人工標註**（附錄 F，表 F.1，p.55）`[全文]`：

| 任務 | 段數 | 標籤分布 | Krippendorff's α |
|---|---|---|---|
| 氣候相關 | 1,600 | 是 1,320／否 280 | 0.7170 |
| 承諾與行動 | 1,320 | 是 523／否 797 | 0.5354 |
| 具體性 | 1,320 | 具體 522／不具體 798 | **0.1703** |

  每段至少 2 位、平均 4.0 位標註者；最後標籤要過半數同意，衝突由作者討論解決（pp.54–55）。作者也說具體性的一致度偏低，「可能比較難判斷或比較模糊」（p.55）`[全文]`

- **空話指數**（式 1，p.5）`[全文]`：

  > CTI ＝「承諾**而且**不具體」的氣候段落數 ÷「承諾」的氣候段落數

  以公司 × 年度計算。

- **驗證**：抽 100 段（具體、不具體承諾各 50 段）由 4 位作者各自標註，多數決後和模型比，一致率 72%（p.6）`[全文]`

## 主要發現

- 只有**實際被投資人議合**（CA100+）的公司空話比較少；自願性的揭露與目標倡議（TCFD、SBTi）沒有讓空話減少（摘要 p.1；結論 p.14）`[全文]`
- 空話多的公司，**負面新聞較多、排放成長較高**（摘要 p.1；結論 p.14）`[全文]`
- 2010–2020 年 MSCI World 公司的 CTI 上升將近 80%（p.8）`[全文]`

## 判斷標準（網路附錄原文）

### C.1 氣候相關（p.48）`[全文]`

> "As a general rule, we determined that just discussing nature/environment can be sufficient, and mentioning clean energy, emissions, fossil fuels, etc., can also be sufficient. It is a Yes, if the paragraph includes some wording on a climate-change or environment related topic (including transition and litigation risks, i.e., emission mitigation measures, energy consumption and energy sources etc.; and physical risks, i.e., increase in risk of floods, coastal area exposure, storms etc.)."

白話：**門檻很低，只要談到環境就算**，不限於氣候。範例見表 C.1（p.48）。

### C.3 承諾與行動（pp.49–50）`[全文]`

> "Commitments include both targets for the future and actions already taken in the past. Hence, commitment is both forward-looking and backward-looking. It entails activities that are explicitly being done and activities that are explicitly not being done (e.g., stop investing in fossil fuels)."（p.49）

標「是」的條件（pp.49–50）：
- a) 公司已進行的業務、氣候或其他活動，及／或公司已設定、想設定或已達成的目標
- b) 公司尚未進行、但表示很可能在未來實施的目標或活動

> "It is a no if the paragraph does not contain information on actions and/or targets."（p.50）

正文的一句話定義（p.5）：
> "A paragraph gets labeled as commitment-yes if it reports that the company undertook activities in this regard, if it reports that it will likely do so, or if the company sets targets in this paragraph."

範例見表 C.3（p.51）。**注意**：只報排放數字的段落判「否」（表 C.3 第 4 例，p.51）。

### C.4 具體性（pp.51–52）`[全文]`

借用 [[subramanian-2019]] 的政見具體度並改寫（p.51）。

**不具體**（符合以下情況，p.51–52）：
1. "If the paragraph only provides general facts and explanations; greetings; approval or criticism of policies or regulations."
2. "General statements that apply to all situations and/or entire sector/ firms in general."
3. "Definition of some intangible, non-verifiable goals, and no elaboration on the ways to achieve them."
4. "Discussion of general policies, regulations, etc., but not specific to what the company has implemented or plans to implement."

**具體**（符合任一條件，p.52）：
1. "If paragraph entails at least one clear and specific information on current, past and/or future specific events/developments that could impact specifically identified parts of the firms' operations and/or strategy and/or overall business activities."
2. "Definition tangible, verifiable goals, and elaboration on the ways to track/achieve them."
3. "Provide clear and specific details of action to achieve a tangible and clearly defined objective."
4. "Provide firm-specific detailed explanations to enable readers to better understand the overall information reported."

正文的定義（p.5）：
> "a paragraph gets labeled as specific if a paragraph contains detailed performance information, details of actions, or tangible and verifiable targets. It is labeled as non-specific if this is not the case."

範例見表 C.4（p.53）。**同一段排放數字**：承諾判「否」、具體判「具體」，可見兩個標籤是**分開判斷**的（表 C.3、C.4）。

正文的例子（p.6）：
- **不具體**：「我們的重點包括減少用電和天然氣、減少廢棄物、增加回收……」，讀者無從判斷減的是 0.5% 還是 50%
- **具體**：福斯金融服務提供 45 萬歐元給自然保育組織，復育特定河段

## 標準從哪來

- 具體性：正文依 IASB（2018）對重大性的定義（p.5）；附錄的判斷條件借自 Subramanian et al. (2019)（p.51）`[全文]`
- 承諾：正文與附錄都沒有引用文獻，是作者自行設計 `[全文]`

## 缺口與限制

- **作者說的**：
  - 段落層級可能誤判，但樣本大，不影響整體結果（p.6）`[全文]`
  - 具體性標註一致度低（p.55）`[全文]`
  - Tika 轉檔會遺失部分文字，也抓不到表格和圖（p.54）`[全文]`
  - 只看**寫得具不具體**，不判斷承諾夠不夠、有沒有符合國際減碳目標（p.6）`[全文]`
- **我們看到的**：
  - 規則都以**段落**寫成，我們改用**句子＋前後各一句**，CTI 的分子分母變成句數。這是和原作最大的差異，要在研究限制中說明。
  - 月會簡報（1117）用 Claude 依附錄重新檢查友達 2025 年報中模型判為氣候的 545 句：承諾約 71% 判對（錯誤幾乎都是漏判）、具體約 85% 判對 `[二手]`。這是改用 LLM 照規則判讀的主要原因。

## 對本專案的用處

| 用途 | 說明 |
|---|---|
| 公司分數 | 直接採用 CTI 公式（p.5） |
| LLM 判讀規則 | 第一關用 C.1 再篩環境句；第二關用 C.3 判承諾；第三關用 C.4 判具體 |
| 驗證設計 | 參考作者的 100 段人工驗證與多數決（p.6） |
| 資料來源 | 同樣用年報（p.5 的理由可以直接引用） |

## 相關頁面

- 概念：[[cheap-talk-index]]、[[specificity]]、[[symbolic-vs-substantive]]
- 模型來源：[[webersinke-2022]]；具體性來源：[[subramanian-2019]]
- 流程：[[final-project-method]]

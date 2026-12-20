---
type: raw
title: 原始資料清單
updated: 2026-12-19
---

# 原始資料清單

> 這一層是**原始資料**：AI 只讀不改。實際檔案放在本機，不複製進專案，也不上傳 GitHub。
> 每次整理新檔案（ingest），AI 要更新這張表的「wiki 頁面」和「狀態」。

## 存放位置

| 資料 | 本機位置 |
|---|---|
| 文獻 PDF | `C:\Users\user\OneDrive\Desktop\RA文獻\` |
| prompt、句子表、試跑結果、簡報 | `D:\E5test\` |

## 文獻 PDF（`RA文獻\`）

狀態：✅ 已建頁　⏳ 尚未建頁（先前對話讀過）　⬜ 尚未讀

| 檔名 | 文獻 | wiki 頁面 | 狀態 |
|---|---|---|---|
| `climate bert2.pdf` | Bingler et al. (2024), *JBF* | [[bingler-2024]] | ✅ |
| `1-s2.0-S0361368207000451-main.pdf` | Clarkson et al. (2008), *AOS* | [[clarkson-2008]] | ✅ |
| `Durand, Hawn & Ioannou (2019).pdf` | Durand, Hawn & Ioannou (2019), *AMR* | [[durand-hawn-ioannou-2019]] | ✅ |
| `Strategic Management Journal - 2015 - Hawn - Mind the gap ....pdf` | Hawn & Ioannou (2016), *SMJ* | [[hawn-ioannou-2016]] | ✅ |
| `sms漂綠.pdf` | Bothello et al. (2023), *SMJ* | [[bothello-2023]] | ✅ |
| `s41467-023-43116-2.pdf` | Cenci et al. (2023), *Nature Communications* | [[cenci-2023]] | ✅ |
| `41467_2023_43116_MOESM1_ESM.pdf` | Cenci et al. (2023) 補充資料 | [[cenci-2023]] | ⏳ 本次未讀 |
| `Bus Strat Env - 2025 - Hadro - ....pdf` | Hadro et al. (2026), *BSE* | [[hadro-2026]] | ✅ |
| `1013翁老師提供.pdf` | 指導老師提供，應與 Hadro et al. 同一篇〔待確認〕 | [[hadro-2026]] | ⏳ |
| `ContemporaryAcctingRes-2022-Huang-FinBERT....pdf` | Huang, Wang & Yang (2023), *CAR* | [[huang-2023]] | ✅ |
| `climate bert.pdf` | Webersinke et al. (2022), ClimateBERT | [[webersinke-2022]] | ✅ |
| `climatebert mmc1.pdf` | Bingler et al. (2024) 網路附錄（pp.46–62） | [[bingler-2024]] | ✅ |
| `cbert 具體來源.pdf` | Subramanian, Cohn & Baldwin (2019), EMNLP | [[subramanian-2019]] | ✅ |
| `finbert.pdf` | Huang, Wang & Yang (2023), *CAR* | [[huang-2023]] | ✅ |
| `字典來源1_Preuss, S., & Max, M. M. (2024)..pdf` | Preuss & Max (2024), *AOS* | [[preuss-max-2024]] | ✅ |
| `字典來源2_Sautner ... (2023).pdf` | Sautner et al. (2023), *JF* | [[sautner-2023]] | ✅ |
| `字典來源3_Li ... (2024)..pdf` | Li et al. (2024), *RFS* | [[li-2024]] | ✅ |
| `字典來源4_J of Accounting Research - 2024 - Lin.pdf` | Lin et al. (2024), *JAR* | [[lin-2024]] | ✅ |
| `09513579610109987.pdf` | Hackston & Milne (1996), *AAAJ*〔依 DOI 判斷，待確認〕 | — | ⏳ |
| `momin.pdf` | Momin et al. (2017), *JAOC* | — | ⏳ |
| `LLM使用.pdf` | de Kok (2025), *Management Science*〔待確認〕 | — | ⏳ |
| `2023.emnlp-demo.3.pdf` | EMNLP 2023 demo 論文 | — | ⬜ |
| `A framework to measure corporate sustainability performance.pdf` | — | — | ⬜ |
| `Comparing Textual Analysis Tools To Classify Sustainability Information In Corporate Reporting.pdf` | — | — | ⬜ |
| `Corporate Sustainability Transition Methodological.pdf` | — | — | ⬜ |
| `Does disclosure in sustainability reports indicate actual sustainability.pdf` | — | — | ⬜ |
| `Engle字典.pdf` | Engle et al. (2020), *RFS* | [[engle-2020]] | ✅ |
| `From greenwashing to ESG‐washing A focus on the circular economy field..pdf` | — | — | ⬜ |
| `Mapping_ESG_disclosure_and_rep.pdf` | — | — | ⬜ |
| `Pretending to be sustainable Is ESG disparity a symptom.pdf` | — | — | ⬜ |
| `Quantitative indicators for environmental and social.pdf` | — | — | ⬜ |
| `超挺逸澤帥哥論文.pdf` | 學長論文 | — | ⬜ |
| `科技部推薦期刊.pdf` | 期刊等級清單 | [[journal-list-rule]] | ✅ |

## 期末專案資料夾（`C:\Users\user\OneDrive\Desktop\AI課期末專案\`）

2026-12-19 從 `D:\E5test\` 和 `RA文獻\` **複製**過來，原檔不動。

| 位置 | 內容 |
|---|---|
| `pipeline\` | 轉檔、切句、字典＋FinBERT 篩句程式；`Dict_E\` 是採用的環境字典 |
| `文獻\` | 本次 10 份文獻 PDF（含 Bingler 網路附錄） |
| `參考資料\` | 1117 月會簡報、切句流程說明、舊 prompt v10.2 |
| `既有結果\友達2025\` | 友達 2025 英文年報 PDF 與句子表 |

## 專案檔案（`D:\E5test\`）

本次建立 wiki 時**沒有開啟**這個資料夾，以下來自先前對話紀錄 `[二手]`，之後整理時要逐一核對。

| 檔案 | 內容 | 對應頁面 |
|---|---|---|
| `環境作為_prompt_v10.txt`、`v10.1`、`v10.2` | LLM 判斷 prompt | [[rule-to-source]] |
| `PySBD句子表\TW0002409000_2025_v9vsv10判讀.xlsx` | 友達 2025 v9 與 v10 判讀比較 | 待建 results 頁 |
| `1027報告用\1027進度報告_新增prompt脈絡_v6.pptx` | 10/27 進度報告簡報 | 待建 meetings 頁 |
| `1027報告用\實質象徵具體_文獻定義盤點.xlsx` | 23 篇合格文獻的定義盤點 | [[symbolic-vs-substantive]] |

---
type: overview
title: 工作日誌
updated: 2026-12-19
---

# 工作日誌

> 新的放最上面。每筆開頭格式固定：`## [日期] 類型 | 標題`
> 類型：setup、ingest、query、lint、decision、meeting、result

## [2026-12-19] decision | 期末專案：樣本、模型、題目定位、驗證、prompt
- 樣本：先跑 `D:\E5test\5組四向對照\英文年報\` 的 6 份（業成、南亞、濱川、S-TECH、美吾華、友達），已複製到 `樣本年報\`
- 模型：只用 Groq 免費額度，`openai/gpt-oss-120b`（每天 100 次、200K token）
- 題目定位：說到 vs 做到實務上多用問卷訪談，受資料可取得性限制，改採 Bingler 的 CTI 做法
- 驗證：先跳過
- 不做 RAG：判讀標準要一致才可驗證，所以把規則直接寫成固定 prompt
- 新增 `llm/prompt_CTI_v1.txt`、`llm/groq_判讀.py`、`llm/CTI計算.py`；見 [[final-project-method]]

## [2026-12-19] ingest | 期末專案：字典、FinBERT、ClimateBERT 相關 10 份文件
- 複製本 wiki 到 `C:\Users\user\OneDrive\Desktop\AI課期末專案\wiki`（原本的 `D:\LLM wiki` 不動）
- 新增文獻頁：[[preuss-max-2024]]、[[sautner-2023]]、[[li-2024]]、[[lin-2024]]、[[engle-2020]]、[[webersinke-2022]]、[[subramanian-2019]]
- 更新：[[bingler-2024]]（讀網路附錄 `climatebert mmc1.pdf`，補 C.1／C.3／C.4 原文與表 F.1 標註數，取代原本標 `[二手]` 的訓練資料段數）、[[huang-2023]]（模型公開 p.836、我們用的 finbert-esg）
- 新增概念頁：[[cheap-talk-index]]、[[env-sentence-filtering]]
- 新增流程頁：[[final-project-method]]（每一步的文獻依據）
- 發現：
  - 「cbert_具體來源.pdf」是 Subramanian et al. (2019)，不是附錄；附錄是 `climatebert mmc1.pdf`
  - Dict 3 只是 Li et al. Table 2 的前 30 名關鍵詞（87 詞），不是完整的 1,686 詞
  - Engle et al. (2020) 沒有直接當字典用，是 Li et al. 補充詞彙的來源
  - 附錄 C.1 的「氣候相關」包含所有環境主題，所以舊頁面寫的「Bingler 只做氣候」已修正

## [2026-11-10] ingest | 第一批 8 篇文獻
- 重新開啟 PDF 核對頁碼與原文，新增：
  - [[bingler-2024]]、[[clarkson-2008]]、[[durand-hawn-ioannou-2019]]、[[hawn-ioannou-2016]]
  - [[bothello-2023]]、[[cenci-2023]]、[[hadro-2026]]、[[huang-2023]]
- 新增概念頁：[[symbolic-vs-substantive]]、[[hard-vs-soft-disclosure]]、[[specificity]]、[[decoupling]]
- 新增 [[rule-to-source]]：prompt 規則內容來自先前對話 `[二手]`，文獻頁碼已核對
- 新增 [[journal-list-rule]]、[[open-questions]]
- 發現：
  - Clarkson 表 1 註 a 的給分點 (3)「跟過去年度比」，可以當 CHANGE 規則的清單內依據
  - Clarkson A7-6（社區參與）算 soft，可以當 OUTSIDE 的依據
  - Cenci p.11「前後兩句」是上下文視窗的依據

## [2026-11-10] setup | 建立 wiki
- 參考 Karpathy 的 LLM Wiki 概念，建立三層架構：原始資料（`raw/`）、wiki（`wiki/`）、規則（`AGENTS.md`）
- 原始資料不複製，只在 `raw/README.md` 記錄位置
- 建立網站：`index.html` 讀取 `wiki/index.md` 產生選單，可用 GitHub Pages 公開

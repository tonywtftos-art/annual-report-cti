---
type: overview
title: 總目錄
updated: 2026-12-19
---

# 總目錄

> 每頁一行摘要。AI 回答問題時先讀這裡；網站左側選單也是從這一頁產生的。
> 新增頁面時，照同樣格式加一行：`- [[資料夾/檔名|顯示名稱]]｜一行摘要`

## 從這裡開始
- [[pipeline/final-project-method|期末專案：流程與文獻依據]]｜每一步用了哪篇文獻的哪個部分（文獻回顧）
- [[overview|專案全貌]]｜研究在做什麼、處理流程、目前進度、使用者背景
- [[prompt/rule-to-source|規則依據對照]]｜prompt 每一條規則對應哪篇文獻、第幾頁
- [[open-questions|待決事項]]｜要請老師決定、要自己決定、要補的資料
- [[log|工作日誌]]｜每次新增、查詢、檢查的紀錄

## 核心概念
- [[concepts/symbolic-vs-substantive|象徵 vs 實質]]｜六篇文獻的定義比較、共識與四個分歧
- [[concepts/hard-vs-soft-disclosure|Hard vs Soft 揭露]]｜Clarkson 的 45 題評分表，怎麼改成逐句判斷
- [[concepts/specificity|具體性]]｜什麼算具體；目標句是最大分歧
- [[concepts/decoupling|脫鉤]]｜說的和做的對不起來，各家怎麼衡量
- [[concepts/cheap-talk-index|空話指數 CTI]]｜不具體承諾 ÷ 全部承諾；期末專案的公司分數
- [[concepts/env-sentence-filtering|環境句篩選]]｜四本字典 ∪ FinBERT 先撒網，再由 LLM 依附錄 C.1 收網

## 文獻：定義與理論
- [[sources/durand-hawn-ioannou-2019|Durand, Hawn & Ioannou (2019) AMR]]｜象徵與實質回應的理論定義；遵法也可以是實質
- [[sources/clarkson-2008|Clarkson et al. (2008) AOS]]｜hard／soft 環境揭露評分表，主要操作定義候選
- [[sources/hadro-2026|Hadro et al. (2026) BSE]]｜原本 prompt 的定義來源，期刊不在清單，正在替換

## 文獻：衡量與實證
- [[sources/bingler-2024|Bingler et al. (2024) JBF]]｜空話指數（CTI）；含網路附錄 C.1／C.3／C.4 判斷規則原文
- [[sources/hawn-ioannou-2016|Hawn & Ioannou (2016) SMJ]]｜對外與對內 CSR 行動的落差
- [[sources/bothello-2023|Bothello et al. (2023) SMJ]]｜企業集團內的 CSR 脫鉤，象徵 CSR 與實質 CSR 指數
- [[sources/cenci-2023|Cenci et al. (2023) Nat Commun]]｜逐句抓出已執行的永續作為，14 種作為類型

## 文獻：工具與模型
- [[sources/huang-2023|Huang, Wang & Yang (2023) CAR]]｜FinBERT-ESG，和字典一起篩環境句
- [[sources/webersinke-2022|Webersinke et al. (2022) ClimateBERT]]｜Bingler 模型的底座；預印本，只當工具來源
- [[sources/subramanian-2019|Subramanian et al. (2019) EMNLP]]｜7 級政見具體度，Bingler 具體性條件的源頭

## 文獻：環境字典
- [[sources/preuss-max-2024|Preuss & Max (2024) AOS]]｜Dict 1：環境價值宣示詞組
- [[sources/sautner-2023|Sautner et al. (2023) JF]]｜Dict 2：氣候機會、實體、法規 bigram
- [[sources/li-2024|Li et al. (2024) RFS]]｜Dict 3：實體與轉型風險關鍵詞（用前 30 名）
- [[sources/lin-2024|Lin et al. (2024) JAR]]｜Dict 4：年報 E&S 字典（只用環境子題）
- [[sources/engle-2020|Engle et al. (2020) RFS]]｜氣候變遷詞彙；Dict 3 的詞彙來源背景

## 決策
- [[decisions/journal-list-rule|只用期刊清單內的文獻]]｜哪些期刊可以當規則依據

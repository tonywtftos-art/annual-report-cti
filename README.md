# 年報「說到」與「做到」：LLM 自動判讀環境揭露的空話指數（CTI）

上傳一份英文年報 PDF，系統會自動：

1. 把 PDF 轉成句子，用四本環境字典＋FinBERT-ESG 篩出可能的環境句
2. 用 LLM 依 Bingler et al. (2024) 網路附錄 C.1／C.3／C.4 的規則，逐句判斷「是否環境句 → 有沒有承諾 → 承諾具不具體」
3. 算出公司的 cheap talk 指數：**CTI＝不具體的承諾句 ÷ 全部承諾句**（越高代表承諾裡空話越多）

> 🎬 專案介紹影片：https://youtu.be/0TgH3bqAGWk
> 📚 文獻回顧（LLM Wiki）：開啟 GitHub Pages 後為 `https://<帳號>.github.io/annual-report-cti/wiki/`

## 為什麼做這個

年報常寫「致力淨零」「持續推動節能」，也寫「2030 年範疇一、二減碳 42%」。兩種都是承諾，但只有後者讀者能查證。「說到」與「做到」的落差實務上多靠問卷或訪談取得，受限於資料可取得性，本專案改採文獻做法：以承諾是否具體衡量揭露中的空話。目標使用者是需要比較多家公司環境揭露品質的永續研究者、ESG 分析師與投資人。

## 流程與文獻依據

| 步驟 | 做法 | 程式 | 依據 |
|---|---|---|---|
| ① | PDF → 文字 → 分離表格 → 切句（PySBD） | `pipeline/英文年報_PDF到句子表.py` | Loughran & McDonald (2011) 數字比例判斷表格列 |
| ② | 粗篩環境句：Dict 1–4 ∪ FinBERT-ESG，任一判是就留 | 同上（`--finbert --dict_dir Dict_E`） | Preuss & Max (2024) AOS；Sautner et al. (2023) JF；Li et al. (2024) RFS；Lin et al. (2024) JAR；Huang, Wang & Yang (2023) CAR |
| ③ | LLM 三關判讀（單句＋前後各一句當上下文，輸出 JSON） | `llm/groq_判讀.py`＋`llm/prompt_CTI_v1.txt` | Bingler et al. (2024) JBF 網路附錄 C.1、C.3、C.4；Subramanian et al. (2019) |
| ④ | 公司分數 CTI | `llm/CTI計算.py` | Bingler et al. (2024) 式 (1) |
| ⑤ | 上傳 PDF 自動跑完的網頁 | `app.py`（Streamlit） | — |

每一步用了哪篇文獻的哪一頁，詳見 [`wiki/wiki/pipeline/final-project-method.md`](wiki/wiki/pipeline/final-project-method.md)；開發過程的討論、決策與問題，見 [`docs/開發紀錄.md`](docs/開發紀錄.md)。

### 判讀 prompt 的設計

- 附錄 C.1、C.3、C.4 與正文 p.5 的定義以**英文原文**放進 prompt（逐句和 PDF 比對過），範例只用原作附錄表格的例句。
- **不用 RAG**：判讀標準要可驗證，每次的標準必須相同，所以把規則一次寫死在 prompt。
- LLM 回報依據哪一條：承諾 `a`（已做／已訂）、`b`（未來打算）；具體 `N1`–`N4`（不具體）、`S1`–`S4`（具體）。輸出的 Excel 有「判斷依據說明」工作表，列出每個代碼的中文說明與附錄原文。
- 模型：Groq 免費額度的 `openai/gpt-oss-120b`，temperature 0、固定 seed。

## 成果：友達光電 2025 英文年報

| 候選句 | LLM 判為環境句 | 承諾句 | 不具體承諾 | CTI |
|---:|---:|---:|---:|---:|
| 464 | 351 | 214（已做 161、未來 53） | 47 | **0.22** |

- 19 批、不到 20 分鐘跑完，0 句判讀失敗。
- 用 12 個人工核對過的例句測試，判對 10 個；錯在「組織氣氛（organizational climate）」被判成環境句，以及「與夥伴合作達成淨零」漏判承諾。
- 逐句結果：[`examples/TW0002409000_2025_LLM判讀.xlsx`](examples/)；公司分數：[`examples/CTI結果.csv`](examples/CTI結果.csv)

## 怎麼跑

需要 Python 3.10 以上、一組 [Groq API key](https://console.groq.com/keys)（免費）。

```bash
pip install -r requirements.txt
python -m spacy download en_core_web_sm
```

Windows：

```bat
setx GROQ_API_KEY "你的key"      :: 設一次，設完重開視窗；也可以在網頁左側貼 key
啟動網頁.bat                       :: 或 python -m streamlit run app.py
```

瀏覽器打開 `http://localhost:8501` 後，上傳英文年報 PDF（檔名建議 `代號_年度.pdf`），按「開始」。

- 結果存在 `輸出/句子表/`、`輸出/LLM判讀/`，可在網頁下載 Excel。
- 免費額度每天約 200K token、100 次呼叫，一份大型年報約用掉一半以上；額度用完會存檔暫停，隔天再按「開始」從中斷處接著跑。
- 命令列也可單獨執行 `llm/groq_判讀.py`（加 `--dry_run` 只估 token）與 `llm/CTI計算.py`，參數見各檔開頭。

## 資料夾結構

```
├── app.py                 上傳 PDF 自動跑分數的網頁
├── 啟動網頁.bat            Windows 一鍵啟動
├── requirements.txt
├── pipeline/              PDF 轉句子表、字典＋FinBERT 篩環境句
│   └── Dict_E/            採用的四本環境字典
├── llm/
│   ├── prompt_CTI_v1.txt  判讀規則（附錄 C.1/C.3/C.4 原文）
│   ├── groq_判讀.py        呼叫 Groq、檢查輸出、可中斷續跑
│   ├── CTI計算.py          公司層級 CTI
│   └── 公司名稱.csv
├── examples/              友達 2025 的判讀結果與 CTI
├── docs/開發紀錄.md        開發過程的討論與決策
└── wiki/                  文獻回顧 LLM Wiki（可用 GitHub Pages 瀏覽）
```

## 限制與未來

- CTI 衡量「承諾講得具不具體」，不是「有沒有做到」。
- 原作以段落為單位，本專案以句子為單位，數值不能直接和原作比較。
- 尚未做大規模人工驗證；prompt v1 的具體性判得偏寬鬆，有 6 句標籤與依據矛盾（以依據為準時 CTI 為 0.25）。
- 下一版：只讓 LLM 回報依據、由程式換算標籤；收緊具體性；能源使用明確算環境句；人工標註一批句子計算一致率；擴充到更多公司。

## 主要文獻

- Bingler, J. A., Kraus, M., Leippold, M., & Webersinke, N. (2024). How cheap talk in climate disclosures relates to climate initiatives, corporate emissions, and reputation risk. *Journal of Banking & Finance*, 164, 107191.
- Huang, A. H., Wang, H., & Yang, Y. (2023). FinBERT: A large language model for extracting information from financial text. *Contemporary Accounting Research*, 40(2), 806–841.
- Lin, Y., et al. (2024). *Journal of Accounting Research*, 62(5)；Li, Q., et al. (2024). *Review of Financial Studies*, 37(6)；Preuss, S., & Max, M. M. (2024). *Accounting, Organizations and Society*, 113；Sautner, Z., et al. (2023). *Journal of Finance*, 78(3)。完整書目與頁碼見 `wiki/wiki/sources/`。

文獻 PDF 有版權，不放在這個 repository；wiki 只引用短句並附頁碼。

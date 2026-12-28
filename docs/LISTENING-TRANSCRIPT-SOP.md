# 英語聽力逐字稿聽打與核對作業規範（LISTENING-TRANSCRIPT-SOP）

本規範定義 `CAP-exam` 英語聽力測驗（`subject: "english"`，`questionNumber: 101..121`，`sectionNumber: 2`）自製聽打文本的作業流程、稽核欄位與後續 Phase 6 音檔銜接原則。

## 一、著作權邊界與自製聲明

1. 英語聽力官方音檔屬錄音著作，**嚴禁提交至本公開倉或 Release bundle**（詳見 `NOTICE` 第 5 段）。
2. 官方聽力題本 PDF 僅含題號、題幹提示與選項（或圖片選項），不含播放之言談原文；本倉庫收錄之聽打文本屬**自製整理內容**，供 TTS 語音合成與缺檔年份練習使用。
3. 所有含聽打文本之檔案均須在 `provenance`（或 `provenance.note`）明確標記 transcript 來源聲明（例如：「聽打稿依據官方公開音檔進行二次聽打核對整理，非官方原始腳本；原始音檔不入倉」）。

## 二、二次獨立聽打核對原則

為降低單一聽打者遺漏、同音異字或專有名詞誤植風險，每屆英聽（21 題）須完成**二次獨立聽打核對**：

1. **第一遍（初稿聽打）：** 由 `transcriber`（人工或標註清楚之 AI 語音轉寫工具）依本機暫存之官方音檔逐題聽打對話、獨白與問題句，寫入對應題目之 `stemMd`，並以 `【播放內容】` 區段標記播放文本。
2. **第二遍（獨立核對）：** 由 `reviewer`（原則上應與初稿執行者分離，若採 AI 輔助初稿則須由人工逐題覆聽核對）重新播放音檔逐題核對文字、人名、時間、數字、否定詞與問題句是否與音檔完全一致。
3. **差異修正與紀錄：** 發現任何語意或關鍵數字差異，直接於 `stemMd` 修正並確認答案鍵（`101..121`）無誤；若於發布後勘誤，維持原 ID、遞增 `revision` 並填寫 `errataNote`。

## 三、AI 輔助聽打誠實標註

- 若初稿階段使用任何語音轉文字（ASR）或 AI 模型輔助聽打，**必須**於 `tools/transcript_audit_log.csv` 的 `ai_assisted` 欄位如實填寫（例如 `true` 或具體工具說明），不得隱匿或虛標為純人工聽打。
- AI 輔助初稿一律視為未核對草稿，須經人工覆聽核對後方可將 `result` 標記為 `pass`。

## 四、稽核紀錄欄位（`tools/transcript_audit_log.csv`）

每屆完成聽打核對後，須於 `tools/transcript_audit_log.csv` 新增一列，表頭固定順序為：

```csv
subject,year,sampled_numbers,transcriber,reviewer,ai_assisted,result,date,audio_source_url,note
```

| 欄位 | 說明 |
|---|---|
| `subject` | 固定為 `english` |
| `year` | 民國年度（如 `114`） |
| `sampled_numbers` | 核對題號清單（建議涵蓋全部 `101-121` 或抽查題號以 `-` 分隔） |
| `transcriber` | 第一遍聽打者（人名或工具名稱） |
| `reviewer` | 第二遍獨立核對者（人工姓名） |
| `ai_assisted` | 是否使用 AI 輔助初稿（如實填寫 `true`／`false`／說明） |
| `result` | `pass`、`fail` 或 `pending` |
| `date` | 核對完成日期（`YYYY-MM-DD`） |
| `audio_source_url` | 官方音檔來源頁面 URL（`https://cap.rcpet.edu.tw/exam/{year}/{year}exam.html`） |
| `note` | 備註（如音檔 availability 狀態、勘誤或特殊語速／口音註記） |

## 五、`stemMd` 標記格式與 Phase 6 銜接

1. **聽打文字標記：** `stemMd` 以 `【播放內容】` 開頭標記聽打逐字稿（對話者以 `Man:` / `Woman:` 或 `Boy:` / `Girl:` 分行，問題句獨立一段標明 `Question:`），後方銜接題本印刷之題幹或問句提示；圖片選項仍走 `images`（`role: "option"`＋`optionKey`）。
2. **Phase 2 不填 `audios`：** 因音檔切檔與託管屬 Phase 6，Phase 2 產出之聽力題**不填寫**題側 `audios` 欄位（也不建立 `manifest.json` 之 `audio` 條目），避免空白或無效 SHA-256。
3. **Phase 6 銜接：** 待 Phase 6 完成每題單檔切音（`.m4a`）與託管定案後，依相同題目 ID（`english-{year}-101..121`）補填 `audios` 陣列（含 `path`、`sha256`、`ownerType: "question"`、`ownerId`）與 cue 時間資訊，並啟用 validator 音檔對配檢查；聽打文字本身毋須更動。

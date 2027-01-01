# 國中教育會考題庫轉錄、裁圖與驗證規範（RULES）

本文件規範 `CAP-exam` 題庫從心測中心官方 PDF 轉錄為結構化 JSON 與 WebP 圖檔的所有技術規則與品質標準。所有產物必須通過 `python tools/validate_qbank.py --strict`、`python tools/generate_contract_snapshot.py --check` 與 CI 紅線掃描方可合併至 `main`。

---

## 一、版權四紅線與官方版本政策

1. **四條版權紅線（詳見 `NOTICE`）：**
   - 試題文字（含英語聽力題本 PDF 文字）可入倉。
   - **參考答案 PDF 嚴禁入倉**：僅存於本機 `tools/.cache_pdfs/`，SHA-256 登記於 `tools/key_audit_log.csv`。
   - **音檔副檔名與 ZIP 嚴禁入倉**：git `main` 分支不得追蹤 `.mp3`、`.wav`、`.m4a`、`.aac`、`.ogg`、`.wma`、`.flac` 或 `.zip`；轉碼後之 `.m4a` 僅託管於公開 GitHub Releases（詳見 `NOTICE` §5 與 `docs/COLLABORATOR-SOP.md`）。
   - **試題說明 PDF、試題分析、疑義釋覆稿嚴禁入倉**：官方報告非豁免標的，且不得作為 `explanationMd` 複製來源。
2. **官方版本政策（D-06）：** 正試題本一律採用官方**最新公告版**作為轉錄依據（疑義釋覆後重新上傳者），釋覆依據記入 `provenance.note`。補考卷 v1 不收錄。
3. **官方送分題與改題幹題處置（D-30）：**
   - 改題幹題採最新公告版轉錄並於 `errataNote` 記錄依據。
   - 官方公告「一律給分」之送分題**保留原題供練習**（維持 `isDeprecated: false`、`answer` 記官方公告答案、`errataNote` 註明「官方公告一律給分」，並記錄於 `CHANGELOG.md`）。`isDeprecated: true` 僅保留給官方停用／作廢題。

---

## 二、數學公式、國文文言與文字格式規則

1. **LaTeX 定界符規範：**
   - 行內數學公式一律使用 `\(...\)`，獨立展示數學公式可使用 `\[...\]`。
   - **嚴禁在任何欄位（`stemMd`、`options[].textMd`、`explanationMd`、`contextMd`、`summaryMd`、`contentMd`、`payload.rubric.levels[].descriptionMd`、`payload.rubric.axes[].labelMd`）中使用雙美元符號定界符**，驗證腳本與 App 匯入器皆會直接拒絕。
2. **貨幣符號保留：** 貨幣金額（如 `$ 120`）保留純文字 `$`，勿包裹進 LaTeX。
3. **資料表格轉錄規則：** 純文字資料表格、統計表、時刻表一律轉錄為標準 Markdown 表格，僅幾何圖形、函數座標圖、實驗裝置圖、地圖與漫畫等無法無損文字化者裁切為 WebP。
4. **數學科增補（D-25）：** 根號（`\(\sqrt{2}\)`）、分數（`\(\frac{a}{b}\)`）、幾何符號（`\(\triangle ABC\)`、`\(\angle A = 60^\circ\)`、`\(\overline{AB}\)`、`\(\parallel\)`、`\(\perp\)`）統一使用 LaTeX 轉錄；幾何圖與座標圖裁切為 300 DPI WebP。
5. **國文科文言引文增補（D-25）：** 文言文選與題組引文保留原標點與全形引號（「」／『』）；注釋與出處依試題本原樣置於段落末尾或引用區塊，保留原字形不任意簡化或改寫通假字；跨段引文維持原始段落空行。

---

## 三、300 DPI 向量裁圖與 WebP 規格

透過 `tools/crop_figures.py` 以 PyMuPDF 光柵化裁切：

1. **渲染解析度：** 固定 **300 DPI**（`fitz.Matrix(300 / 72, 300 / 72)`）。
2. **白邊留白（Padding）：** 外圍固定保留 **16 px** 白色留白。
3. **純白不透明背景：** 以 Pillow 合成純白 RGB（`#FFFFFF`，無 alpha 通道）。
4. **WebP 編碼參數：** 優先無損 `lossless=True, method=6`；若單張超過 **60 KB**（61,440 bytes），自動降轉為 `quality=88, method=6`。
5. **路徑與命名：** `assets/images/{subject}/{year}/{imageId}.webp`（小寫英數、`-`、`_`、`/`）；JSON 內須填妥 `width`、`height`、`sha256`、`role`（`stem`/`option`/`context`），`role == "option"` 時必帶 `optionKey`（`A`–`D`）。

---

## 四、確定性 ID、跨頁題組縫合與勘誤規則

1. **科目代碼（D-05）：** 五計分科 `chinese`、`english`、`math`、`social`、`nature`（`subjects.json` 仍保留 `tcteCode` 鍵名以相容 `exam-packages` 契約）。
2. **確定性 ID：**
   - 單題：`{subject}-{year}-{questionNumber}`（例：`math-114-12`）
   - 題組情境：`{subject}-{year}-g{firstQuestionNumber}`（例：`chinese-114-g35`）
   - 題組子題：`{subject}-{year}-{questionNumber}-s{subIndex}`（例：`chinese-114-35-s1`）
   - 數學非選：`{subject}-{year}-nc{sectionNumber}-{questionNumber}`（例：`math-114-nc2-1`）
3. **跨頁題組縫合：** 共同情境整併至 `groups[].contextMd`，清除頁碼列、卷首重複標題列與浮水印殘行；續接段落直接合併不加人為標記，跨頁表格合併為單一表格；共同附圖掛 `groups[].images`（`role: "context"`）。
4. **勘誤三規則：** 勘誤不換 ID；答案修正須遞增 `revision`、填寫 `errataNote` 並記錄於 `CHANGELOG.md`；作廢題標記 `isDeprecated: true` 不可刪除（官方送分題依 D-30 例外處理）。

---

## 五、答案鍵人審抽查清單（N = 5）

每屆每科合併前須完成人工抽查並寫入 `tools/key_audit_log.csv`：

1. 表頭欄位：`subject,year,sampled_numbers,result,auditor,date,answer_pdf_sha256`（會考參考答案為單檔跨六科 2 頁 PDF，同屆共用同一 `answer_pdf_sha256`）。
2. 隨機抽查 **N = 5** 題（避免固定取頭尾），三方比對題幹、選項與官方參考答案 PDF；任一題不符即整卷不合格，重新核對後重抽。
3. 抽查者不得與同一 session 產製鍵檔的直接執行者相同。
4. 發現官方疑義修正時新增稽核紀錄（`result` 填 `fail→fixed`）並同步更新 `CHANGELOG.md`。

---

## 六、英語聽力題格式（D-16 / D-26）

1. **型別與編號：** 統一使用 `single_choice`，與閱讀共用 `subject: "english"`；閱讀使用 `questionNumber: 1..43`（`sectionNumber: 1`），聽力使用 **`questionNumber: 101..121`**（`sectionNumber: 2`），防止答案鍵與題目 ID 撞號。
2. **聽打文本標記：** `stemMd` 內以 `【播放內容】` 區段標記二次核對之聽打逐字稿（對話者分行標示、問題句以 `Question:` 區隔），後方銜接題本印刷說明或問句。
3. **圖片選項：** 聽力圖片選項走既有 `images`（`role: "option"`＋`optionKey`）。
4. **Phase 2 不填 `audios`：** 因音檔切檔屬 Phase 6，本階段聽力題省略 `audios` 欄位（亦不建 `audio` manifest 條目）；詳細聽打稽核程序見 `docs/LISTENING-TRANSCRIPT-SOP.md`。

---

## 七、數學非選題 Rubric 格式（D-26）

1. **型別與 Schema：** 僅限 `questions` `schemaVersion: 2`，`type: "free_response"`、`options: []`、`sectionNumber: 2`（對應試題本非選擇題部分）。
2. **評分結構：**
   - `payload.scoringMode` 固定為 `"rubricLevels"`。
   - `payload.rubric` 含 `maxLevel: 3`、`levels` 恰好覆蓋 `0..3`（每筆 `descriptionMd <= 1000` 字）及兩軸 `axes`（例如 `strategy` 擬定策略、`expression` 表達過程，每筆 `labelMd <= 1000` 字）。
   - `payload.referenceAnswer` 為選用參考解法，長度**不超過 500 字**。
   - `answer` 欄位填寫非空字串（例：`"rubric_self_assessed"`）。

---

## 八、寫作測驗 Topics 格式（D-18 / D-26）

1. **檔案位置：** 固定存放於 `data/writing/chinese.json`，與計分選擇題庫分離。
2. **收錄範圍：** 僅收錄 111–115 寫作測驗**題目與引導說明文字**（`kind: "guided"`、`id` 格式 `^chinese-writing-\d{3}$`、`payload.promptMd` 必填）。
3. **不收樣卷與選用評分向度：** 六級分樣卷（`exemplars`）列為 v2 deferred 不收錄；`scoringGuide` 為選用欄位，若填寫其向度採會考四向度（`立意取材`、`結構組織`、`遣詞造句`、`錯別字格式與標點`）。

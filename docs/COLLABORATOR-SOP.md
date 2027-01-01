# 國中教育會考題庫建檔協作者操作手冊（COLLABORATOR-SOP）

本文件為 `CAP-exam`（國中教育會考公開題庫資料倉庫）的協作者統籌入口冊，整併現行版權紅線、環境與驗證指令、會考轉錄契約差異、`data/manual/` 考生手冊規範、四份既有稽核紀錄（Audit Log）慣例與勘誤發布清單。

- **著作權聲明、音檔託管邊界與下架管道：** [`../NOTICE`](../NOTICE)（§5 為現行音檔託管單一事實來源）
- **轉錄、裁圖、非選 rubric 與驗證機械規格附件：** [`../tools/RULES.md`](../tools/RULES.md)
- **英語聽力逐字稿聽打與二次核對 SOP：** [`LISTENING-TRANSCRIPT-SOP.md`](LISTENING-TRANSCRIPT-SOP.md)
- **英語聽力 TTS 合成備援產線 SOP：** [`LISTENING-TTS-SOP.md`](LISTENING-TTS-SOP.md)
- **版本發布與勘誤歷史：** [`../CHANGELOG.md`](../CHANGELOG.md)
- **權威 JSON Schema 目錄：** [`../tools/schemas/`](../tools/schemas/)（本手冊不複製完整 schema 本體）

> **讀者區隔：** 本文件讀者為**建檔與維運協作者**，照實列出內部科目 `slug`、契約欄位與腳本路徑；面向考生與家長之 App 內使用手冊位於 [`../data/manual/index.json`](../data/manual/index.json)，不暴露內部代碼。

---

## 一、版權紅線與下架窗口（以現行 `NOTICE` §5／06-D-01 為準）

所有協作者開工與提交 PR 前必須遵守以下紅線；任何敘述若與舊文件衝突，一律以 [`../NOTICE`](../NOTICE) §5（Phase 6 D-01）為準：

1. **試題本文字與題本 PDF（可入倉）：**
   - 歷屆正試題本與英語聽力題本 PDF（`data/papers/`）及其轉錄之結構化試題文字，依中華民國《著作權法》第 9 條第 1 項第 5 款「依法令舉行之各類考試試題及其備用試題」豁免，可納入本倉庫。
   - 原始來源統一為國立臺灣師範大學心理與教育測驗研究發展中心（`https://cap.rcpet.edu.tw/examination.html`），並於各檔 `provenance` 欄位記錄來源 URL 與擷取日期。
2. **參考答案 PDF／試題說明／試題分析／疑義釋覆稿（嚴禁入倉）：**
   - 以上官方文件均**不在**著作權法試題豁免範圍內，**嚴禁提交進本公開倉庫或 `manifest.json`**；試題說明 PDF 亦絕不作為詳解（`explanationMd`）複製來源。
   - 參考答案 PDF 僅暫存於本機 gitignored 目錄 `tools/.cache_pdfs/`，並將其 SHA-256 雜湊值登記至 [`../tools/key_audit_log.csv`](../tools/key_audit_log.csv)。**會考參考答案為單檔跨六科 2 頁 PDF**，同屆各科共用同一 `answer_pdf_sha256`。
   - `.gitignore`、CI `git ls-files` 不分大小寫黑名單掃描與 `tools/validate_qbank.py --strict` 三層防線會機械化阻擋 `*-standard.pdf`、`*-answer.pdf`、`*-explanation.pdf`、`*-analysis.pdf`、`*-doubt.pdf`、`*-cutoffs.pdf`。
3. **英語聽力音檔三界線紅線（Phase 6 D-01）：**
   - 英語聽力官方音檔屬**錄音著作**，不在試題文字豁免範圍內。
   - **git `main` 分支、APK 與 bundled seed 維持零音檔**：嚴禁將任何音檔副檔名（`.mp3`、`.wav`、`.m4a`、`.aac`、`.ogg`、`.wma`、`.flac`）或原始音檔壓縮檔（`.zip`）提交至 `main` 分支、打進 App APK 或寫入 `CAPExam` `assets/qbank_seed/`（CONT-02 紅線閘維持零改動）。
   - **公開 GitHub Releases 資產託管（僅供個人備考離線下載）**：轉碼後之輕量 `.m4a` 音檔**僅**託管於公開 GitHub Releases，tag 固定分為兩軌並嚴格分離檔名前綴：
     - 官方歷屆音檔：Release tag `cap-audio-<bundleVersion>`，檔名前綴 `audio-official-`（格式 `audio-official-english-{year}-{qnum}.m4a`），須附官方來源聲明並於 `data/listening/availability.json` 與 `tools/audio_audit_log.csv` 留存稽核紀錄。
     - 合成備援語音：Release tag `cap-audio-synthetic-<bundleVersion>`，檔名前綴 `audio-synthetic-`（格式 `audio-synthetic-english-{year}-{qnum}.m4a`），須明確標示為「非官方合成語音」，僅供缺檔時自由練習使用，考場還原與模考一律拒收。
   - `manifest.json` 僅收錄音檔中繼資料（`kind`、`source`、`subject`、`year`、`sha256`、`bytes`），不含任何音檔二進位。
4. **金鑰與本機暫存安全：**
   - 嚴禁將任何 API Key（如 `GOOGLE_TTS_API_KEY`、`AZURE_SPEECH_KEY`）或 Service Account JSON 寫入程式碼、設定檔、Commit、PR、Issue 或 GitHub Actions Secrets。
5. **侵權通報與下架窗口：**
   - 任何權利人認為資料、圖片、整理內容或 GitHub Releases 音檔資產涉侵害著作權、標示不當或應予撤下，請至 **GitHub Issue（<https://github.com/gigahunter/cap-exam/issues>）** 標題註明 **`[Takedown / 下架通知]`** 與受影響檔案路徑或 Release 資產名稱。
   - 維運者確認後須儘速移除受影響檔案或對應 Release 資產（含歷史參照更新），並重建 `manifest.json` 與 SHA-256 清單。

---

## 二、倉庫地圖與既有規範鏈接

| 規範／資源 | 相對連結 | 職責分工 |
|---|---|---|
| 版權聲明與下架窗口 | [`../NOTICE`](../NOTICE) | 豁免範圍、答案與報告禁入倉、§5 音檔 Releases 託管邊界、下架窗口 |
| 轉錄與裁圖機械規格 | [`../tools/RULES.md`](../tools/RULES.md) | 數學／文言格式、300 DPI WebP 裁圖、確定性 ID、rubric 與寫作規格 |
| 聽力逐字稿核對規範 | [`LISTENING-TRANSCRIPT-SOP.md`](LISTENING-TRANSCRIPT-SOP.md) | 英語聽力二次獨立聽打、AI 輔助誠實標註與 `【播放內容】` 格式 |
| 聽力 TTS 備援規範 | [`LISTENING-TTS-SOP.md`](LISTENING-TTS-SOP.md) | 啟用條件、BYOK 金鑰治理、三層 `synthetic` 隔離閘與人審抽聽 |
| 版本與勘誤歷史 | [`../CHANGELOG.md`](../CHANGELOG.md) | 勘誤三原則、D-30 送分題區分原則與歷次 `bundleVersion` 明細 |
| 權威 JSON Schema | [`../tools/schemas/`](../tools/schemas/) | 8 份 Draft-07 Schema（questions、answer-key、curriculum、curriculum-index、grade-cutoffs、manifest、reference、writing） |

### 內容倉庫目錄地圖

```text
CAP-exam/
├── .gitattributes                         # 強制 LF 行尾，避免跨平台 SHA-256 漂移
├── .gitignore                             # 三層 negation 與版權四紅線阻擋
├── .github/workflows/validate.yml         # CI 驗證閘門與紅線掃描
├── CHANGELOG.md                           # 勘誤與版本歷史
├── NOTICE                                 # 五段式版權聲明（§5 為音檔託管準據）
├── README.md                              # 倉庫總覽與快速驗證指令
├── manifest.json                          # 增量下載與 SHA-256 清單（含官方音檔 metadata）
├── data/
│   ├── subjects.json                      # 五計分科權威清單（由 build_subjects.py 衍生）
│   ├── answer-keys/{subject}/             # 答案鍵 JSON（不含參考答案 PDF）
│   ├── blueprints/{subject}/              # 各科各屆藍圖 JSON（含 curriculumEra: "108"）
│   ├── curriculum-index/                  # 課綱索引（CI-only，不進 manifest）
│   ├── curriculum/                        # 課綱學習重點（進 manifest）
│   ├── grade-cutoffs/                     # 歷屆會考等級對照參考表
│   ├── listening/availability.json        # 英語聽力官方音檔年度可用性盤點
│   ├── manual/                            # 考生使用手冊 index.json 與 10 章繁中 .md
│   ├── papers/{subject}/{year}/           # 官方試題本 PDF（嚴禁放答案／報告 PDF）
│   ├── questions/{subject}/               # 歷屆試題 {year}.json
│   └── writing/chinese.json               # 寫作測驗題目與引導說明（不另佔科目 slug）
├── docs/
│   ├── COLLABORATOR-SOP.md                # 本文件（建檔協作者統籌入口冊）
│   ├── LISTENING-TRANSCRIPT-SOP.md        # 聽力逐字稿二次核對 SOP
│   └── LISTENING-TTS-SOP.md               # 聽力 TTS 合成備援產線 SOP
└── tools/
    ├── RULES.md                           # 技術規格附件
    ├── requirements.txt                   # Python 依賴清單
    ├── contract_snapshot.json             # 自 exam-packages 擷取之契約快照
    ├── cap_sources.json                   # 111–115 心測中心檔案來源映射表
    ├── schemas/                           # 8 份 Draft-07 JSON Schema
    ├── tests/                             # Python 品質閘測試套件（pytest）
    ├── extract_cap.py                     # 試題下載、confirm 處理與答案 PDF 切欄解析
    ├── crop_figures.py                    # 300 DPI 純白底 WebP 向量裁圖
    ├── build_blueprints.py                # 藍圖建置工具
    ├── build_subjects.py                  # subjects.json 同源活算工具
    ├── build_manifest.py                  # manifest.json 建置工具
    ├── generate_contract_snapshot.py      # 契約快照生成與 --check 對帳
    ├── transcode_listening.py             # 聽力音檔轉碼與稽核輔助工具
    ├── tts_listening.py                   # 聽力 TTS 合成備援 CLI
    ├── validate_qbank.py                  # 嚴格驗證閘門（--strict）
    ├── key_audit_log.csv                  # 參考答案 SHA-256 與 N=5 人工抽查紀錄
    ├── transcript_audit_log.csv           # 聽力聽打二次核對紀錄
    ├── audio_audit_log.csv                # 官方聽力轉碼與抽聽稽核紀錄
    └── tts_audit_log.csv                  # TTS 合成備援全聽／抽聽品管紀錄
```

---

## 三、環境建置與本地驗證指令

所有檔案一律維持 **UTF-8、LF 行尾**（依 `.gitattributes` 規範，避免 SHA-256 跨平台漂移）。

```bash
# 1. 安裝 Python 驗證與處理依賴（建議先建立並啟用 venv）
pip install -r tools/requirements.txt

# 2. 契約快照對帳（確認與 exam-packages 契約一致）
python tools/generate_contract_snapshot.py --check

# 3. 科目衍生清單對帳
python tools/build_subjects.py --check

# 4. 重建 manifest.json
python tools/build_manifest.py
# 若 HEAD manifest.json 已收錄 GitHub Releases 官方音檔條目，重建時請務必帶入
# --audio-manifest <既有音檔條目 json>，避免覆寫清空既有線上音檔索引。

# 5. 嚴格模式品質閘全檢（含紅線、schema、listening availability、manual 安全閘）
python tools/validate_qbank.py --strict

# 6. 執行 Python 自動化測試套件
pytest tools/tests -q
```

> **提示：** 若需在本地執行聽力轉碼或 TTS 合成，另需安裝 `ffmpeg` 與 `ffprobe`，詳細步驟見 [`LISTENING-TTS-SOP.md`](LISTENING-TTS-SOP.md)。若使用 AI 工具輔助開發或維護，切勿於本倉庫提交未追蹤暫存檔（如 `tools/.cache_pdfs/`、`tools/.staging_tts/`）。

---

## 四、會考轉錄與契約差異（與統測之不同）

國中教育會考（CAP）沿用共用引擎 `exam-packages`，但資料契約與轉錄規則有以下關鍵差異，協作者切勿套用統測（TCTE）舊習慣：

| 項目 | 國中教育會考（`CAP-exam`） | 與統測（`unified-exam`）之差異重點 |
|---|---|---|
| 數學科配分與非選 | **85:15 加權**（選擇題 `1..25`＋非選題 `free_response`、`sectionNumber: 2`）；非選採 **`rubricLevels`** 兩軸（如 `strategy`、`expression`）**0–3 級分**（`maxLevel: 3`） | 統測無 85:15 兩軸級分非選題；數學非選僅允許 `questions` `schemaVersion: 2`，詳見 [`../tools/RULES.md`](../tools/RULES.md) 第七節 |
| 英語科配分、題號與子等級 | **80:20 加權**；閱讀 `questionNumber: 1..43`（`sectionNumber: 1`）、聽力 **`questionNumber: 101..121`**（`sectionNumber: 2`）防撞號；**聽力子等級僅兩級**（基礎／待加強，無精熟拆分） | 統測英語含填充／重組／翻譯三型非選，無獨立聽力 `101..121` 分段與兩級子等級 |
| 聽力可用性盤點 | 維護 `data/listening/availability.json` 記錄歷屆官方音檔狀態；**109 年因 COVID-19 防疫停考聽力，`hasOfficialAudio` 誠實標記為 `null`（fail-closed 例外）** | 統測無 `availability.json` 聽力可用性索引 |
| 課綱世代隔離 | 111–115 年試題與藍圖統一標記 **`curriculumEra: "108"`**，確保與舊課綱世代隔離 | 欄位與世代範圍依會考契約規範，不套用統測群類與 `curriculumGeneration` 命名 |
| 寫作測驗落點 | 掛載於 **`data/writing/chinese.json`**，**不另佔獨立科目 slug**（全庫僅五計分科：`chinese`、`english`、`math`、`social`、`nature`） | 雖同採分離檔案存放，但會考 v1 僅收錄題目與引導文字，不收六級分樣卷（`exemplars` 列 v2） |
| 參考答案 PDF 形態 | 心測中心公布之參考答案為**單檔跨六科 2 頁 PDF**，同屆各科共用同一 `answer_pdf_sha256` | 統測為各科獨立 `*-standard.pdf`；會考須透過 `extract_cap.py` 依 PyMuPDF x 座標切欄解析 |
| `manual` 部署順序 | **`CAPExam` 引擎已內建 `manual` 支援，無舊版 App 拒載風險**，可直接驗證並提交 `data/manual/` 與 `manifest.json` | 統測 `unified-exam` 因歷史 v10 App 曾受限於 D-25-01「App 先行、manifest 後推」部署序 |

---

## 五、考生手冊 `data/manual/` 建檔與驗證規則

面向考生與家長之 App 內使用手冊存放於 `data/manual/`，採「索引＋純文字繁中 Markdown」雙層結構，並由 `validate_qbank.py --strict` 把關：

1. **`data/manual/index.json` Schema 規則：**
   - 頂層 `schemaVersion` 須為嚴格整數 **`1`**。
   - `chapters` 為非空陣列，每筆包含：
     - `id`：唯一 kebab-case（`^[a-z0-9\-]+$`）
     - `titleZh`：繁體中文顯示標題
     - `file`：唯一純檔名（`^[a-z0-9\-]+\.md$`，嚴禁子目錄或路徑穿越）
     - `order`：唯一正整數（建議連續遞增）
     - `targetRoute`：對應 App 內路由字串或 `null`（CAP 無群類設定頁，故 `getting-started` 使用 `"/settings"` 而非 `"/settings/group"`）
   - 現行 10 章依序為：`getting-started`（快速開始）、`daily-loop`（每日學習閉環與連續紀錄）、`practice-review`（練題、錯題本與閃卡）、`listening`（英語聽力練習與離線音檔）、`mock-exam`（模擬考與會考等級推估）、`writing`（寫作測驗與多稿進步）、`stats-review`（統計與弱點診斷）、`parents-guide`（家長須知）、`faq`（常見問題）、`data-privacy`（資料與隱私）。
2. **內容安全與格式禁令（CI 機械攔截）：**
   - **禁用雙美元符號定界符**（數學公式請用 `\(...\)` 或純文字）。
   - **禁用外部圖片連結**（避免離線失效與隱私追蹤）。
   - **禁用 `route://` 自訂協定連結**（導覽跳轉統一由 `index.json` 之 `targetRoute` 控制）。
   - 編碼必須為 UTF-8、LF 行尾。
3. **誠實口徑與禁詞原則：**
   - 手冊內嚴禁出現「PR 值」、「名次」、「全國百分比」、「贏過 X%」、「保證等級」、「落點分析」、「志願推薦」等誇大或排名語意，亦不得殘留統測相關字詞。
   - 涉及英語備援音檔時須誠實說明「合成語音非官方錄音」；涉及統計指標須保留「練習正確率 ≠ 考試成績」；家長須知須以白話說明會考標準參照、等級參考推估與 BYOK 預算治理。
4. **與 `CAPExam` seed 同步管線連動：**
   - 透過 `CAPExam` 倉庫之 **`tool/sync_qbank_seed.py`** 將 `data/manual/`（連同重建後之 `manifest.json`）同步至 `assets/qbank_seed/data/manual/`，並列入 `CAPExam/pubspec.yaml` 的 `flutter.assets`。
   - App 端 `ManualRepository` 採「本地更新快取優先＋bundled seed 離線降級」策略；整包 seed 仍受 5 MB 容量上限守護。

---

## 六、既有稽核紀錄（Audit Log）慣例

所有關鍵建檔、答案核對、聽打與音檔處理步驟皆須於對應 CSV 留存可追溯紀錄；**表頭欄位名稱與順序不可任意更改**：

| 檔案路徑 | 實際表頭欄位（逐字對照） | 用途與抽查原則 |
|---|---|---|
| [`../tools/key_audit_log.csv`](../tools/key_audit_log.csv) | `subject,year,sampled_numbers,result,auditor,date,answer_pdf_sha256` | 記錄本機參考答案 PDF 之 SHA-256 與 N=5 獨立人工抽查結果；未經獨立抽查前須誠實標記待審狀態；官方答案更正時新增紀錄（`result` 填 `fail→fixed`） |
| [`../tools/transcript_audit_log.csv`](../tools/transcript_audit_log.csv) | `subject,year,sampled_numbers,transcriber,reviewer,ai_assisted,result,date,audio_source_url,note` | 記錄英語聽力 `101..121` 二次獨立聽打核對；若初稿使用 AI/ASR 輔助，`ai_assisted` 必須如實填寫並經人工覆聽後才可標記 `pass` |
| [`../tools/audio_audit_log.csv`](../tools/audio_audit_log.csv) | `subject,year,question_id,source_file,output_file,status,duration_sec,bytes,sha256,spot_listen_verified,note` | 記錄官方聽力音檔轉碼為 `.m4a` 之時長、位元組數、SHA-256 與抽聽驗證狀態（`output_file` 使用 `audio-official-` 前綴） |
| [`../tools/tts_audit_log.csv`](../tools/tts_audit_log.csv) | `question_id,provider,voice_male,voice_female,voice_narrator,speaking_rate,duration_sec,bytes,sha256,release_tag,reviewer,pronunciation_ok,pacing_ok,no_missing_sentence,status,reviewed_at,notes` | 記錄 TTS 備援合成語音之音色、語速、`cap-audio-synthetic-*` Release tag 與發音／節奏／漏句品管核對（試做全聽、量產至少抽聽 20% 且 ≥ 5 題） |

---

## 七、勘誤流程與發布對帳清單

### 勘誤三原則＋送分題處理（詳見 [`../CHANGELOG.md`](../CHANGELOG.md)）

1. **勘誤不換 ID：** 錯字、排版、解析補充或圖片重裁一律保留原確定性 ID，絕不刪除、改名或重用舊 ID。
2. **遞增 `revision` 並填寫 `errataNote`：** 若涉及答案更正或題幹修訂，於原物件保持同 ID 更新、遞增 `revision`、在 `errataNote` 寫明修正內容與官方依據，並同步記錄於 `CHANGELOG.md` 與 `tools/key_audit_log.csv`（`fail→fixed`）。
3. **作廢題與送分題區分（D-30）：** 官方停用／作廢題維持原 ID 標記 `isDeprecated: true`（不可刪除）；官方公告「一律給分」之送分題則**保留原題供練習**（`isDeprecated: false`、`errataNote` 註明「官方公告一律給分」）。
4. **重建與對帳：** 所有內容或手冊異動後，重新執行 `build_manifest.py`（若需保留線上音檔條目請帶入 `--audio-manifest`）與 `validate_qbank.py --strict`。

### 發布前對帳清單

- [ ] **版權四紅線零誤犯：** 確認 `git ls-files` 無任何參考答案／試題說明／分析／疑義釋覆稿 PDF，且無任何 `.mp3/.wav/.m4a/.aac/.ogg/.wma/.flac/.zip` 音檔或金鑰檔。
- [ ] **音檔 Release 邊界一致：** 確認官方與合成音檔分別位於 `cap-audio-<bundleVersion>` 與 `cap-audio-synthetic-<bundleVersion>`，檔名前綴嚴格區分 `audio-official-` 與 `audio-synthetic-`，且 `manifest.json` 僅含中繼資料不含二進位。
- [ ] **會考契約與官方核實：** 確認數學 85:15／`rubricLevels` 兩軸 0–3 級分、英語 80:20／聽力 `101..121` 兩級子等級、`data/listening/availability.json`（含 109 年 `null` 例外）、`curriculumEra: "108"` 與 `data/writing/chinese.json` 均正確無誤。
- [ ] **稽核紀錄齊備：** 依本次變更範圍更新對應之 `key_audit_log.csv`、`transcript_audit_log.csv`、`audio_audit_log.csv` 或 `tts_audit_log.csv`（表頭欄位未變動）。
- [ ] **自動驗證全綠：** `generate_contract_snapshot.py --check`、`build_subjects.py --check`、`validate_qbank.py --strict`、`pytest tools/tests -q` 皆 exit code `0`。
- [ ] **手冊安全與文案核對：** 若修改 `data/manual/`，確認 `index.json` 為 `schemaVersion: 1`、無雙美元符號定界符／外連圖片／`route://`、禁詞清零，且內容與 App 實際規則一致。
- [ ] **`manifest.json` 與 `CHANGELOG.md` 同步：** 重建 `manifest.json`（保留既有音檔條目不遺失）並更新 `CHANGELOG.md` 版本與異動明細。
- [ ] **下游 seed 同步確認：** 視需要於 `CAPExam` 倉庫執行 `tool/sync_qbank_seed.py`，確認 bundled seed 零音檔且總容量 `<= 5 MB`。

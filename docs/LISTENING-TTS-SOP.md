# 英語聽力 TTS 合成備援產線作業手冊（LISTENING-TTS-SOP）

本手冊定義 `CAP-exam` 英語聽力測驗之 TTS（Text-to-Speech）備援合成產線（`tools/tts_listening.py`）的啟用條件、額度與供應商治理、金鑰安全、執行步驟、三層隔離閘與人審抽聽規範。

## 一、啟用條件

1. **僅於備援情境啟用**：
   - 新年度尚未取得官方英語聽力音檔。
   - 官方公開音檔損壞或特定題號缺檔。
   - v1 試做驗證：合成 113 屆 2 題代表題（對話型 `english-113-112`、獨白型 `english-113-117`）發布至獨立 `cap-audio-synthetic-<ver>` Release，供 App 實機驗證 `合成語音（非官方錄音）` 徽章與考場還原拒收鐵律（LIST-05）。
2. **不覆蓋既有官方音檔**：111–115 屆已有官方音檔發布於 `cap-audio-2026.12.30.1`，無需也不得以 TTS 量產覆蓋。

## 二、供應商與免費額度（誠實校正）

| 供應商 | 預設模型 / 音色 | 免費層額度 | 超額參考單價 | 備註 |
|---|---|---|---|---|
| **Google Cloud TTS（主）** | `en-US-Chirp3-HD-Charon`（男）、`en-US-Chirp3-HD-Kore`（女）、`en-US-Chirp3-HD-Leda`（旁白／Question） | **Chirp 3: HD 獨立免費層 1,000,000 字元／月** | `$30 / 1M` 字元 | 更正：先前 4M 字元／月僅適用 Standard／WaveNet，Chirp 3: HD 為獨立 1M／月 |
| **Google Cloud TTS（退路）** | `en-US-Neural2-D`（男）、`en-US-Neural2-F`（女） | 1,000,000 字元／月（Neural2） | `$16 / 1M` 字元 | 語氣或停頓異常時切換 |
| **Azure AI Speech（後備）** | `en-US-GuyNeural`（男）、`en-US-JennyNeural`（女）、`en-US-AriaNeural`（旁白／Question） | **F0 500,000 字元／月** | `$15 / 1M` 字元（Neural） | 支援完整 W3C SSML |

### 額度試算（單次合成策略）

- 單屆英語聽力 21 題播音原文約 **3,500 字元**。
- `tools/tts_listening.py` 採**逐輪單次合成＋`ffmpeg` 精準拼接靜音與兩次重複**（第二遍播音由 `ffmpeg` `asplit`＋`concat` 完成，不重複呼叫 TTS API），可節省 50% 字元額度並規避 Chirp 3: HD 對長 `<break>` 軟性飄移。
- 以 Google Chirp 3: HD 免費層 `1,000,000` 字元／月計，每屆僅需約 `3,500` 字元（單次合成），免費額度每月可生成 **280 屆以上**。

## 三、BYOK 金鑰治理與安全紅線

1. **僅從本地環境變數讀取**：
   - Google Cloud TTS：`GOOGLE_TTS_API_KEY`（透過 `X-Goog-Api-Key` HTTP header 傳送，不放入 URL query string）。
   - Azure AI Speech：`AZURE_SPEECH_KEY` 與 `AZURE_SPEECH_REGION`（例如 `eastasia`）。
2. **CI 零 secrets**：嚴禁將任何 API Key 或 Service Account JSON 寫入版本控制、程式碼常數、Issue、PR 或 GitHub Actions Secrets。
3. **錯誤遮蔽**：缺少環境變數時 CLI 立即以非零狀態退出並僅顯示變數名稱；HTTP／連線錯誤訊息皆經遮蔽處理，不輸出金鑰本體。
4. **文本清洗與 SSML 跳脫**：只萃取 `stemMd` 之 `【播放內容】` 段（剝除標題、中文提示句與說話者標籤），正規化捲曲引號與破折號後強制執行 `xml.sax.saxutils.escape()`，防止 `<`、`>`、`&` 造成 SSML 注入。

## 四、D-06 三層 `synthetic` 隔離防護

1. **路徑與 Release tag 前綴隔離**：輸出檔名固定為 `audio-synthetic-{question_id}.m4a`（例如 `audio-synthetic-english-113-112.m4a`，無重複前綴）；Release tag 強制為 `cap-audio-synthetic-<ver>`，與 official Release 分離發布。
2. **manifest `source` 權威欄位**：metadata 強制寫入 `"source": "synthetic"`，App 端據 `QuestionAudio.source` 顯示「合成語音（非官方錄音）」徽章，考場還原與模考一律拒收。
3. **內容倉 CI 交叉一致性閘**：`tts_listening.py` 內部呼叫 `validate_qbank.parse_audio_path()` 自我檢查，拒收 `--source official`、拒收含 `official` 之 `bundleVersion`、拒收 `cap-audio-synthetic-*` 夾帶 `audio-official-`；`validate_qbank.py --strict` 同步執行路徑↔`source` 交叉驗證。

## 五、標準執行步驟

### 1. 事前檢查與環境準備

確認本機已安裝 `ffmpeg` 與 `ffprobe`，並於**當前終端會話**設定金鑰（PowerShell 範例）：

```powershell
$env:GOOGLE_TTS_API_KEY = "<你的 Google Cloud TTS API Key>"
# 或後備使用 Azure：
# $env:AZURE_SPEECH_KEY = "<你的 Azure Speech Key>"
# $env:AZURE_SPEECH_REGION = "eastasia"
```

### 2. `--dry-run` 檢視清洗輪次與 SSML（免金鑰、免呼叫 API）

```powershell
python tools/tts_listening.py `
  --year 113 `
  --question-ids english-113-112,english-113-117 `
  --provider google `
  --bundle-version 2026.12.30.1 `
  --dry-run
```

逐輪核對角色映射、文字無缺漏且無多餘中文提示句或說話者前綴標籤。

### 3. 合成與節奏校準（對照 113 官方檔）

預設起始節奏參數（皆可透過 CLI 微調以貼近 113 官方檔整體節奏）：

| 參數 | 預設值 | 說明 |
|---|---|---|
| `--speaking-rate` | `0.95` | 語速倍率 |
| `--turn-gap-sec` | `0.4` | 對話輪替間隔（秒） |
| `--question-gap-sec` | `1.0` | 正文至 `Question` 間隔（秒） |
| `--repeat-gap-sec` | `2.0` | 兩次播音間停頓（秒） |
| `--tail-silence-p12-sec` | `5.0` | 第一／二部分（101–111）尾端作答靜音（秒） |
| `--tail-silence-p3-sec` | `6.0` | 第三部分（112–121）尾端作答靜音（秒） |

執行合成（輸出 AAC-LC mono 64kbps `.m4a` + `-movflags +faststart`，自動檢查 `0 < bytes <= 2097152`）：

```powershell
python tools/tts_listening.py `
  --year 113 `
  --question-ids english-113-112,english-113-117 `
  --provider google `
  --bundle-version <synthetic-ver> `
  --output-dir tools/.staging_tts `
  --manifest-out tools/.staging_tts/synthetic_manifest.json
```

### 4. 嚴格驗閘

若欲先整合驗證 manifest 結構與 SHA-256（**注意：試做驗證時切勿覆蓋 `113.json` 官方條目或提交含音檔的變更**），可將產出之 `synthetic_manifest.json` 搭配臨時副本或 `build_manifest.py --audio-manifest` 後執行：

```powershell
python tools/validate_qbank.py --strict --audio-staging-dir tools/.staging_tts
```

確認 `git ls-files` 不包含任何 `.m4a`/`.mp3`/`.wav`/`.zip` 或金鑰檔。

### 5. 獨立發布至 GitHub Release

建立獨立 tag `cap-audio-synthetic-<ver>` 並上傳 `.m4a` 資產（**嚴禁上傳至 official Release tag**）：

```powershell
gh release create cap-audio-synthetic-<ver> `
  tools/.staging_tts/audio-synthetic-english-113-112.m4a `
  tools/.staging_tts/audio-synthetic-english-113-117.m4a `
  --title "CAP Audio Synthetic Trial (<ver>)" `
  --notes "非官方合成語音試做檔，僅供 LIST-05 synthetic 徽章與考場還原拒收驗證使用。"
```

上傳後匿名驗證 HTTP 200（須含 `302 -> 200` 且 `Content-Length` 與 `bytes` 相符）。

## 六、品管人審規範（`tools/tts_audit_log.csv`）

1. **v1 試做檔**：執行者須**全聽**每一支試做檔，並對照 `113.json` 題幹原文逐句核校以下項目：
   - `pronunciation_ok`：發音與專有名詞（如人名 `Ping-Ping`、數字、否定詞）清晰正確。
   - `pacing_ok`：整體語速、對話輪替、兩次播音間隔與尾端停頓接近 113 官方檔節奏。
   - `no_missing_sentence`：兩遍播放均無漏句、截斷或誤念說話者標籤。
2. **未來量產抽聽**：若日後因缺檔需合成整屆（21 題），至少**抽聽 20%（≥ 5 題）**，範圍須同時涵蓋第一部分（101–103）、第二部分（104–111）與第三部分（112–121，含對話與獨白）。
3. **稽核登錄**：每支核對完成之檔案須登記於 `tools/tts_audit_log.csv`，通過者標記 `status=approved`，不通過者調校參數或切換音色後重產再審。

## 七、安全退路

1. **Chirp 3: HD 語氣／停頓異常**：顯式指定 `--google-voice-male en-US-Neural2-D --google-voice-female en-US-Neural2-F --google-voice-narrator en-US-Neural2-F` 重產單題。
2. **Google 配額不足或區域異常**：改用 `--provider azure`（需設定 `AZURE_SPEECH_KEY` 與 `AZURE_SPEECH_REGION`），預設使用 `en-US-GuyNeural`、`en-US-JennyNeural`、`en-US-AriaNeural`。
3. **單題超過 2 MiB**：調高 `--speaking-rate` 或縮短 `--tail-silence-p3-sec`，確保符合 `maxAudioBytes = 2,097,152 bytes` 上限。

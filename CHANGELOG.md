# 題庫變更與勘誤紀錄（CHANGELOG）

本檔案記錄 `CAP-exam` 題庫版本（`bundleVersion`）發布與歷屆試題勘誤明細。

## 勘誤與版本管理規範

為確保 App 端歷史作答紀錄（`attempts`）與錯題本（`wrong_answers`）之題目引用永不失效，本倉庫嚴格遵守以下原則：

1. **勘誤不換 ID：** 題幹錯字、排版修正、解析補充或圖片重裁，一律維持原本的確定性題目 ID（`{subject}-{year}-{num}` 或 `{subject}-{year}-{num}-s{n}`），不得更改或刪除舊 ID，亦絕不將已用過的 ID 重複指派給其他題目。
2. **答案修正須註記：** 若因心測中心官方公告疑義釋覆或人工校對發現標準答案更正，須於原題目 JSON 保持同 ID 修正 `answer`、遞增 `revision`、填寫 `errataNote`，並於本 `CHANGELOG.md` 明確註記異動題目 ID、修正前後答案與依據來源。
3. **作廢題標記：** 若官方公告某題停用或作廢，維持原 ID 並視情況標記 `isDeprecated: true` 與 `errataNote`，不可從陣列直接移除造成歷史紀錄斷鏈。

> **送分題區分原則（D-30）：** 官方公告「一律給分」之送分題（例如 112 英語閱讀第 1 題）**保留原題供練習**，維持 `isDeprecated: false`、`answer` 記錄官方公告答案、`errataNote` 註明「官方公告一律給分」，並同步記錄於本 `CHANGELOG.md`；`isDeprecated: true` 僅保留給官方停用／作廢題。

---

## [v2026.12.28.1] - 2026-12-28

### Added

- 建立 `data/subjects.json` 五計分科登錄（`chinese`、`english`、`math`、`social`、`nature`，保留必填鍵 `tcteCode`；寫作測驗掛 `chinese` 下不佔 slug）。
- 建立五科 `data/curriculum-index/{subject}.json`（108 課綱第四學習階段學習表現與學習內容原文，來自國教院正式發布版 PDF，共 1,957 筆條目，含英語附錄五表一基本 1,200 字詞表共 1,210 筆 unique 條目；CI-only 不進 manifest）。
- 建立五科 `data/curriculum/{subject}.json` 三層章節要點（自寫精要重點並掛接合法課綱條目，通過 Gate 1 參照完整性檢查）。
- 建立 `data/listening/availability.json`（`reference`/`index` 包裝，盤點 111–115 `hasOfficialAudio: true` 與 109 `null` fail-closed 例外；音檔不入倉）。
- 建立 `data/writing/chinese.json`（111–115 五屆寫作測驗題目與說明文字，不含六級分樣卷）。
- 建立 25 份 `data/grade-cutoffs/{subject}/{111..115}.json`（忠實轉錄心測中心官方等級對照表；國/社/自與英聽 `subLevels` 採整數題數，英/數主表採 `×100` 整數 basis points 0..10000 並標註 `unit=weighted_score_x100`；原 PDF 不入倉）。
- 建置初始 `manifest.json`（`schemaVersion: 1`、`minAppSchemaVersion: 11`、`bundleVersion: "2026.12.28.1"`）。

---

## [Unreleased]

### Added

- 初始化 `CAP-exam` 倉庫骨架、`.gitattributes`（強制 LF）、`.gitignore` 三層防禦、五段式 `NOTICE`、`README.md`、`CHANGELOG.md`、`docs/LISTENING-TRANSCRIPT-SOP.md` 與 `tools/RULES.md`。
- 建立最小權限 CI workflow（`.github/workflows/validate.yml`），包含不分大小寫 `git ls-files` 紅線掃描、`contract_snapshot.py --check`、`build_subjects.py --check`、`validate_qbank.py --strict` 與 `publish-bundles`（僅打包 `qbank-content.zip` 與 `qbank-images.zip`）。
- 建立對齊 `exam-packages` v1.1.1 之 `tools/contract_snapshot.json`、8 份 Draft-07 JSON Schema、Python 工具鏈與 Wave 0 自動化測試套件。

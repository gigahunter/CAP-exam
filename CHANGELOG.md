# 題庫變更與勘誤紀錄（CHANGELOG）

本檔案記錄 `CAP-exam` 題庫版本（`bundleVersion`）發布與歷屆試題勘誤明細。

## 勘誤與版本管理規範

為確保 App 端歷史作答紀錄（`attempts`）與錯題本（`wrong_answers`）之題目引用永不失效，本倉庫嚴格遵守以下原則：

1. **勘誤不換 ID：** 題幹錯字、排版修正、解析補充或圖片重裁，一律維持原本的確定性題目 ID（`{subject}-{year}-{num}` 或 `{subject}-{year}-{num}-s{n}`），不得更改或刪除舊 ID，亦絕不將已用過的 ID 重複指派給其他題目。
2. **答案修正須註記：** 若因心測中心官方公告疑義釋覆或人工校對發現標準答案更正，須於原題目 JSON 保持同 ID 修正 `answer`、遞增 `revision`、填寫 `errataNote`，並於本 `CHANGELOG.md` 明確註記異動題目 ID、修正前後答案與依據來源。
3. **作廢題標記：** 若官方公告某題停用或作廢，維持原 ID 並視情況標記 `isDeprecated: true` 與 `errataNote`，不可從陣列直接移除造成歷史紀錄斷鏈。

> **送分題區分原則（D-30）：** 官方公告「一律給分」之送分題（例如 112 英語閱讀第 1 題）**保留原題供練習**，維持 `isDeprecated: false`、`answer` 記錄官方公告答案、`errataNote` 註明「官方公告一律給分」，並同步記錄於本 `CHANGELOG.md`；`isDeprecated: true` 僅保留給官方停用／作廢題。

---

## [Unreleased]

### Added

- 初始化 `CAP-exam` 倉庫骨架、`.gitattributes`（強制 LF）、`.gitignore` 三層防禦、五段式 `NOTICE`、`README.md`、`CHANGELOG.md`、`docs/LISTENING-TRANSCRIPT-SOP.md` 與 `tools/RULES.md`。
- 建立最小權限 CI workflow（`.github/workflows/validate.yml`），包含不分大小寫 `git ls-files` 紅線掃描、`contract_snapshot.py --check`、`build_subjects.py --check`、`validate_qbank.py --strict` 與 `publish-bundles`（僅打包 `qbank-content.zip` 與 `qbank-images.zip`）。
- 建立對齊 `exam-packages` v1.1.1 之 `tools/contract_snapshot.json`、8 份 Draft-07 JSON Schema、Python 工具鏈與 Wave 0 自動化測試套件。

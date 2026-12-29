# 題庫變更與勘誤紀錄（CHANGELOG）

本檔案記錄 `CAP-exam` 題庫版本（`bundleVersion`）發布與歷屆試題勘誤明細。

## 勘誤與版本管理規範

為確保 App 端歷史作答紀錄（`attempts`）與錯題本（`wrong_answers`）之題目引用永不失效，本倉庫嚴格遵守以下原則：

1. **勘誤不換 ID：** 題幹錯字、排版修正、解析補充或圖片重裁，一律維持原本的確定性題目 ID（`{subject}-{year}-{num}` 或 `{subject}-{year}-{num}-s{n}`），不得更改或刪除舊 ID，亦絕不將已用過的 ID 重複指派給其他題目。
2. **答案修正須註記：** 若因心測中心官方公告疑義釋覆或人工校對發現標準答案更正，須於原題目 JSON 保持同 ID 修正 `answer`、遞增 `revision`、填寫 `errataNote`，並於本 `CHANGELOG.md` 明確註記異動題目 ID、修正前後答案與依據來源。
3. **作廢題標記：** 若官方公告某題停用或作廢，維持原 ID 並視情況標記 `isDeprecated: true` 與 `errataNote`，不可從陣列直接移除造成歷史紀錄斷鏈。

> **送分題區分原則（D-30）：** 官方公告「一律給分」之送分題（例如 112 英語閱讀第 1 題）**保留原題供練習**，維持 `isDeprecated: false`、`answer` 記錄官方公告答案、`errataNote` 註明「官方公告一律給分」，並同步記錄於本 `CHANGELOG.md`；`isDeprecated: true` 僅保留給官方停用／作廢題。

---

## [v2026.12.29.5] - 2026-12-29

### Added

- 完成 111 屆國中教育會考五計分科正試建檔（共 237 題、25 個題組、115 張零缺陷視覺核驗之 300 DPI 純白底 WebP 附圖，含補裁之 `chinese/111/q36_cave.webp` 與 `english/111/q01_cake.webp`；不含音檔、紅線文件與 `111S.zip` 補考卷，依 D-06）：
  - `chinese`：42 題、8 題組、6 張 WebP。
  - `english`：64 題（閱讀 `1..43` `sectionNumber: 1` 四選一＋聽力 `101..121` `sectionNumber: 2` 三選一 A/B/C，附 `【播放內容】` 聽打稿且不含題側 `audios` 欄位）、8 題組、22 張 WebP。
  - `math`：27 題（選擇 `1..25`＋非選 `math-111-nc2-1`/`math-111-nc2-2` 採 `rubricLevels` 兩軸 `0..3` 評分規準）、1 題組、13 張 WebP。
  - `social`：54 題、4 題組、36 張 WebP。
  - `nature`：50 題、4 題組、38 張 WebP。
- 納入 6 份 111 官方白名單正試試題本 PDF（含自 `111P_Listening.zip` 單獨解出之 `english-111-listening-paper.pdf`）與 5 份 CI-only `data/answer-keys/{subject}/111.json`（共用 `answer_pdf_sha256: 37cc7270caaa0173522933c36217a24ed59cc389563d7f27bd360dbad0b62bee`）。
- 核實 `111doubt.html` 官方疑義釋覆結果：共 26 題疑義（國 8、英閱 2［另 1 則題數疑義為一般說明］、數 2、社 5、自 9；英聽無疑義）皆維持原公布答案，無送分題與異動；依 D-06 未收錄 `111S` 補考卷。
- 寫入 111 稽核紀錄於 `tools/key_audit_log.csv`（五科隨機抽樣 N=5，`seed=1112026`，25/25 與首末邊界對照 `answer_p1.png`/`answer_p2.png` 零差異）與 `tools/transcript_audit_log.csv`（使用者授權 AI 二次核對，`auditor=ai-second-pass(user-delegated)`、`ai_assisted=true`，待後續人工可選抽查；`111P_Listening.zip` 音檔未入倉，未收錄 111S 補考卷）。
- **里程碑：111–115 五屆正試五計分科共 1,185 題全數齊備**（`chinese=210`、`english=320`、`math=135`、`social=270`、`nature=250`）。

### Verified

- **Phase 2 終局收口驗證（2026-12-29）：**
  - 本地閘門全綠：`build_subjects.py --check`、`generate_contract_snapshot.py --check`（含 `--exam-packages-root R:/exam-packages`，HEAD `88f3943` on top of `v1.1.1`）、`validate_qbank.py --strict --coverage-report`（D-30 保留練習送分題數 `1`：`english-112-1`）、`pytest tools/tests -q`（`30 passed`）。
  - 資料與稽核完整度：25 份題庫共 1,185 題（每屆 237 題，含數學非選 `free_response` 10 題、英語聽力 105 題且無題側 `audios`）、25 份 `grade_cutoffs`、5 份 `curriculum`、5 份 `curriculum-index`、5 屆 `writing`、`listening/availability.json`（111–115 `true`、109 `null` fail-closed）；`tools/key_audit_log.csv` 25 筆 `pass`（皆含 64 碼 SHA-256）、`tools/transcript_audit_log.csv` 覆蓋 111–115 五屆（皆如實標記 `ai_assisted=true`、`transcriber=ai-gemini`、`reviewer=ai-second-pass(user-delegated)`）。
  - 紅線掃描：`manifest.json` 共 636 筆（0 筆 `audio`、0 筆 CI-only），`git ls-files` 共 729 檔（0 違規）。
  - 雙通道遠端驗證：免認證 GET `https://raw.githubusercontent.com/gigahunter/cap-exam/main/manifest.json` 與本地 `bundleVersion: "2026.12.29.5"`、`minAppSchemaVersion: 11` 一致；GitHub Release `bundle-2026.12.29.5` 資產集合為 `['qbank-content.zip', 'qbank-images.zip']`（HTTP 200，不含音檔 bundle）。

### Changed

- 更新 `data/subjects.json`（五科 `availableYears` 納入完整 `[111, 112, 113, 114, 115]`）與 `manifest.json`（`bundleVersion: "2026.12.29.5"`、`minAppSchemaVersion: 11`）。

---

## [v2026.12.29.4] - 2026-12-29

### Added

- 完成 112 屆國中教育會考五計分科建檔（共 237 題、25 個題組、111 張經自動純白內緣檢查 `meta_bad=0, pad<=16=0` 與全部 10 張紅框 contact sheet 視覺核驗之 300 DPI 純白底 WebP 附圖，不含音檔與紅線文件）：
  - `chinese`：42 題、8 題組、9 張 WebP。
  - `english`：64 題（閱讀 `1..43` `sectionNumber: 1` 四選一＋聽力 `101..121` `sectionNumber: 2` 三選一 A/B/C，附 `【播放內容】` 聽打稿且不含題側 `audios` 欄位）、8 題組、20 張 WebP。
  - `math`：27 題（選擇 `1..25`＋非選 `math-112-nc2-1`/`math-112-nc2-2` 採 `rubricLevels` 兩軸 `0..3` 評分規準）、1 題組、16 張 WebP。
  - `social`：54 題、4 題組、20 張 WebP。
  - `nature`：50 題、4 題組、46 張 WebP。
- 納入 6 份 112 官方白名單試題本 PDF（含自 `112P_Listening.zip` 單獨解出之 `english-112-listening-paper.pdf`）與 5 份 CI-only `data/answer-keys/{subject}/112.json`（共用 `answer_pdf_sha256: afd9c0ec0c727b941422e79ef31d371f4000bfd87e315e97d89f8f4bb154d8e9`）。
- 依 D-30 處置 `english-112-1`（112 英語閱讀第 1 題）：依官方公告原話「1.英語閱讀第1題正確答案為B，惟該題與108年公告的參考試題本第1題內容相同，故一律給分。」，維持 `isDeprecated: false` 保留供練習、`answer: "B"`，`errataNote` 明確註記「官方公告一律給分」。
- 核實 112 社會科官方疑義 PDF（`doubt-social.pdf`）：Q4、Q15、Q35、Q41 均維持原公布答案，**無 Q6 疑義條目**，且官方 `social-112-paper.pdf` 第 6 題已載明「2019年政府公告撤銷原本的有罪判決」，故不捏造額外 `errataNote`。
- 寫入 112 稽核紀錄於 `tools/key_audit_log.csv`（五科隨機抽樣 N=5，`seed=1122026`，25/25 與首末邊界對照 `answer_p1.png`/`answer_p2.png` 零差異）與 `tools/transcript_audit_log.csv`（使用者授權 AI 二次核對，`auditor=ai-second-pass(user-delegated)`、`ai_assisted=true`，待後續人工可選抽查；`112P_Listening.zip` 音檔未入倉）。

### Changed

- 更新 `data/subjects.json`（五科 `availableYears` 納入 `[112, 113, 114, 115]`）與 `manifest.json`（`bundleVersion: "2026.12.29.4"`、`minAppSchemaVersion: 11`）。

---

## [v2026.12.29.3] - 2026-12-29

### Added

- 完成 115 屆國中教育會考五計分科建檔（共 237 題、25 個題組、116 張經自動純白內緣檢查與逐張紅框 contact sheet 視覺核驗之 300 DPI 純白底 WebP 附圖，不含音檔與紅線文件）：
  - `chinese`：42 題、8 題組、8 張 WebP。
  - `english`：64 題（閱讀 `1..43` `sectionNumber: 1` 四選一＋聽力 `101..121` `sectionNumber: 2` 三選一 A/B/C，全數直接聆聽 `115P_Listening.zip` 音檔產製 `【播放內容】` 聽打稿且不含題側 `audios` 欄位）、8 題組、15 張 WebP。
  - `math`：27 題（選擇 `1..25`＋非選 `math-115-nc2-1`/`math-115-nc2-2` 採 `rubricLevels` 兩軸 `0..3` 評分規準）、1 題組、14 張 WebP。
  - `social`：54 題、4 題組、28 張 WebP。
  - `nature`：50 題、4 題組、51 張 WebP。
- 納入 6 份 115 官方白名單試題本 PDF（含自 `115P_Listening.zip` 驗證兩份相同副本唯一性後單獨解出之 `english-115-listening-paper.pdf`）與 5 份 CI-only `data/answer-keys/{subject}/115.json`。
- 核實 `115doubt.html` 疑義釋覆結果（24 題提出疑義，決議所有疑義選擇題均維持原公布答案，無異動、無送分題；英語聽力與寫作測驗無疑義）。
- 寫入 115 稽核紀錄於 `tools/key_audit_log.csv` 與 `tools/transcript_audit_log.csv`（使用者授權 AI 二次核對，`auditor=ai-second-pass(user-delegated)`、`ai_assisted=true`，待後續人工可選抽查；備註 `english-115-114` 網址 `www.nec.nch.gov`）。

### Fixed

- 同步發布 113／114 屆零死角清查精修之 **46 張 WebP**（含 `math/114/q11_cards.webp`、`social/113/g49_fig23.webp`、`nature/114/g49_moon.webp`、`nature/114/q31_circuits.webp`、`nature/113/q01_fig1.webp` 等）與對應題庫 JSON（`chinese/113`、`english/113`、`math/113`、`math/114`、`nature/113`、`nature/114`、`social/113`、`social/114`）之 `sha256`、`width`、`height`。

### Changed

- 更新 `data/subjects.json`（五科 `availableYears` 納入 `[113, 114, 115]`）與 `manifest.json`（`bundleVersion: "2026.12.29.3"`、`minAppSchemaVersion: 11`）。

---

## [v2026.12.29.2] - 2026-12-29

### Added

- 完成 113 屆國中教育會考五計分科建檔（共 237 題、25 個題組、117 張 300 DPI 純白底 WebP 附圖，不含音檔與紅線文件）：
  - `chinese`：42 題、8 題組、13 張 WebP。
  - `english`：64 題（閱讀 `1..43` `sectionNumber: 1` 四選一＋聽力 `101..121` `sectionNumber: 2` 三選一 A/B/C，附 `【播放內容】` 聽打稿且不含題側 `audios` 欄位）、8 題組、16 張 WebP。
  - `math`：27 題（選擇 `1..25`＋非選 `math-113-nc2-1`/`math-113-nc2-2` 採 `rubricLevels` 兩軸 `0..3` 評分規準）、1 題組、20 張 WebP。
  - `social`：54 題、4 題組、27 張 WebP。
  - `nature`：50 題、4 題組、41 張 WebP。
- 納入 6 份 113 官方白名單試題本 PDF（含自 `113_Listening.zip` 單獨解出之 `english-113-listening-paper.pdf`）與 5 份 CI-only `data/answer-keys/{subject}/113.json`。
- 核實 `113doubt.html` 疑義釋覆結果（22 題提出疑義，全數維持原公布答案，無一律給分或更正）。
- 實測核實 `113_Listening.zip`（26,847,918 bytes，有效 `PK\x03\x04`，經 Drive `confirm=t` 下載，含 `113P_Listening.pdf` 與 27 個官方 MP3 音檔，音檔絕不入倉），並更新 `data/listening/availability.json` 之 113 條目（移除「待確認」）。
- 寫入 113 稽核紀錄於 `tools/key_audit_log.csv` 與 `tools/transcript_audit_log.csv`（使用者授權 AI 二次核對，`auditor=ai-second-pass(user-delegated)`、`ai_assisted=true`，待後續人工可選抽查）。

### Fixed

- 修正 `english-113-29-s2`：經視覺核對原卷 `english-113-paper_page_07.png`，將 `english-113-g28` 底線移回前句 `"without <u>it</u>?"`（指代 `the horse`）並修正詳解結論為 `(B)`。
- 修正 `math/113.json` 兩非選題 `rubric.axes[].key` 欄位誤植為契約規定之 `rubric.axes[].id`。
- 全面視覺盤點並依精確 PDF 座標格線／向量外框重裁 **89 張 WebP**（114 屆 58 張，含 `chinese/114/q38_opt_a~d`、`nature/114/q06_opt_a~d`；113 屆 31 張，含 `chinese/113/q20_table`、`math/113/q04_opt_a~d`、`nature/113/q36_opt_a~d`、`social/113/q28_fig15`），同步更新對應題庫 JSON 之 `sha256`、`width`、`height`。

### Changed

- 更新 `data/subjects.json`（五科 `availableYears` 納入 `[113, 114]`）與 `manifest.json`（`bundleVersion: "2026.12.29.2"`、`minAppSchemaVersion: 11`）。

---

## [v2026.12.29.1] - 2026-12-29

### Added

- 完成 114 屆國中教育會考五科橫切試產（共 237 題、25 個題組、119 張 300 DPI 純白底 WebP 附圖，不含音檔與紅線文件）：
  - `chinese`：42 題、8 題組、16 張 WebP。
  - `english`：64 題（閱讀 `1..43` `sectionNumber: 1` 四選一＋聽力 `101..121` `sectionNumber: 2` 三選一 A/B/C，附 `【播放內容】` 聽打稿且不含題側 `audios` 欄位）、8 題組、15 張 WebP。
  - `math`：27 題（選擇 `1..25`＋非選 `math-114-nc2-1`/`math-114-nc2-2` 採 `rubricLevels` 兩軸 `0..3` 評分規準）、1 題組、17 張 WebP。
  - `social`：54 題、4 題組、27 張 WebP。
  - `nature`：50 題、4 題組、44 張 WebP。
- 納入 6 份 114 官方白名單試題本 PDF（含自 `114P_Listening.zip` 單獨解出之 `english-114-listening-paper.pdf`）與 5 份 CI-only `data/answer-keys/{subject}/114.json`。
- 記錄 114 官方疑義釋覆核實結果（`114doubt.html`：22 題提出疑義，決議選擇題所有疑義試題均維持原公布答案）。
- 寫入 114 稽核紀錄於 `tools/key_audit_log.csv` 與 `tools/transcript_audit_log.csv`（使用者授權 AI 二次核對，`auditor=ai-second-pass(user-delegated)`、`ai_assisted=true`，待後續人工可選抽查）。

### Changed

- 對齊英聽三選一（A/B/C）官方格式：調整 `tools/schemas/questions.schema.json`、`tools/validate_qbank.py` 與對應契約測試，允許 `single_choice` 具 3 選項（`A/B/C`）或 4 選項（`A/B/C/D`），並強制 `answer` 必為該題實際存在之選項鍵。
- 修正 `tools/extract_cap.py` `parse_cap_answer_pdf`，支援心測中心雙列科目表頭與共用最左側題號欄排版並補齊回歸測試。
- 更新 `data/subjects.json`（五科 `availableYears` 納入 `114`）與 `manifest.json`（`bundleVersion: "2026.12.29.1"`、`minAppSchemaVersion: 11`）。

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

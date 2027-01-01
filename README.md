# CAP-exam 國中教育會考公開題庫資料倉庫

本倉庫存放國中教育會考（CAP）離線／增量更新題庫資料（JSON 結構化試題、課綱章節要點、等級對照表、寫作題目、聽力可用性盤點與 300 DPI WebP 附圖），提供雙通道更新機制：

- **倉庫首頁：** `https://github.com/gigahunter/cap-exam`
- **App 預設 Raw 基底網址（逐檔增量通道）：** `https://raw.githubusercontent.com/gigahunter/cap-exam/main/`
- **Release Bundle 通道（單次全量下載）：** `bundle-{bundleVersion}` tag 發布 `qbank-content.zip` 與 `qbank-images.zip`（**不發布音檔 bundle**）
- **官方來源（心測中心）：** `https://cap.rcpet.edu.tw/examination.html`

## 版權四紅線摘要

詳見 [`NOTICE`](NOTICE) 與 [`tools/RULES.md`](tools/RULES.md)：

1. **試題文字可入倉：** 正試題本與英語聽力題本 PDF 文字依《著作權法》第 9 條第 1 項第 5 款豁免。
2. **參考答案 PDF 不入倉：** 僅於本機 `tools/.cache_pdfs/` 暫存解析，SHA-256 記於 `tools/key_audit_log.csv`。
3. **音檔副檔名與 ZIP 不入倉：** 英語聽力音檔屬錄音著作，git `main` 分支嚴禁追蹤任何 `.mp3/.wav/.m4a/.aac/.ogg/.wma/.flac/.zip`；轉碼後之 `.m4a` 僅託管於公開 GitHub Releases（見 [`NOTICE`](NOTICE) §5 與 [`docs/COLLABORATOR-SOP.md`](docs/COLLABORATOR-SOP.md)）。
4. **試題說明／分析／疑義釋覆稿不入倉：** 官方報告非豁免標的，亦不得作為詳解複製來源。

## 已登錄科目代碼（五計分科）

寫作測驗不另佔科目 slug，資料掛載於 `data/writing/chinese.json`。

| Slug | 科目名稱 | 簡稱 | 備註 |
|---|---|---|---|
| `chinese` | 國文 | 國文 | 含 `data/writing/chinese.json` 寫作測驗題目與說明 |
| `english` | 英語 | 英語 | 閱讀 `1..43`（`sectionNumber: 1`）、聽力 `101..121`（`sectionNumber: 2`） |
| `math` | 數學 | 數學 | 選擇題 `1..25`＋非選題 `free_response`（`rubricLevels` 兩軸 0–3 級分） |
| `social` | 社會 | 社會 | 54 題單選（含題組） |
| `nature` | 自然 | 自然 | 50 題單選（含題組） |

## 目錄結構

```text
.
├── .gitattributes                         # 強制 LF 行尾避免 SHA-256 漂移
├── .gitignore                             # 三層 negation 與版權四紅線阻擋
├── .github/workflows/validate.yml         # validate（最小權限＋紅線掃描）與 publish-bundles
├── CHANGELOG.md                           # 勘誤三規則與版本發布紀錄
├── NOTICE                                 # 五段式版權與下架聲明
├── README.md                              # 本說明檔
├── docs/
│   └── LISTENING-TRANSCRIPT-SOP.md        # 聽力逐字稿二次獨立聽打核對 SOP
└── tools/
    ├── RULES.md                           # 轉錄、裁圖、聽力、非選 rubric、寫作與紅線規範
    ├── requirements.txt                   # Python 依賴（雙版本 marker）
    ├── contract_snapshot.json             # 自 exam-packages v1.1.1 擷取之契約快照
    ├── cap_sources.json                   # 111–115 心測中心 Google Drive file ID 映射表
    ├── key_audit_log.csv                  # 參考答案抽查稽核紀錄（含 SHA-256）
    ├── transcript_audit_log.csv           # 聽力聽打核對稽核紀錄
    ├── generate_contract_snapshot.py      # 契約快照生成與 --check 對帳
    ├── extract_cap.py                     # Drive 下載、confirm 處理與 PyMuPDF x 座標切欄答案解析
    ├── crop_figures.py                    # 300 DPI 純白底 WebP 向量裁圖
    ├── build_subjects.py                  # subjects.json 衍生欄位同源活算
    ├── build_manifest.py                  # manifest.json 與雙 zip bundle 建置（minAppSchemaVersion=11）
    ├── validate_qbank.py                  # 嚴格驗證閘門（三閘門＋紅線＋cutoffs＋availability＋rubric）
    ├── schemas/                           # 8 份 Draft-07 JSON Schema
    └── tests/                             # Wave 0 自動化測試套件
```

## 本地驗證指令

```bash
pip install -r tools/requirements.txt
python tools/generate_contract_snapshot.py --check
python tools/build_subjects.py --check
python tools/validate_qbank.py --strict
python tools/validate_qbank.py --strict --coverage-report
pytest tools/tests -q
```

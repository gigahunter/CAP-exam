from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

import jsonschema

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
TOOLS_DIR = REPO_ROOT / "tools"
SCHEMAS_DIR = TOOLS_DIR / "schemas"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import build_manifest
import generate_contract_snapshot
import validate_qbank


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def _load_schema(name: str) -> dict[str, Any]:
    return json.loads((SCHEMAS_DIR / name).read_text(encoding="utf-8"))


def _make_base_subjects() -> dict[str, Any]:
    return {
        "schemaVersion": 1,
        "subjects": [
            {
                "slug": "math",
                "nameZh": "數學",
                "shortNameZh": "數學",
                "tcteCode": "cap-math",
                "sortOrder": 1,
                "availableYears": [114],
                "questionCount": 1,
            },
            {
                "slug": "english",
                "nameZh": "英語",
                "shortNameZh": "英語",
                "tcteCode": "cap-english",
                "sortOrder": 2,
                "availableYears": [114],
                "questionCount": 1,
            },
        ],
    }


def _make_free_response_question(
    *,
    options: list[Any] | None = None,
    levels: list[dict[str, Any]] | None = None,
    reference_answer: str = "參考解答步驟",
    curriculum_era: str = "108",
    stem_md: str = "請證明 \\(\\triangle ABC\\) 全等。",
) -> dict[str, Any]:
    default_levels = [
        {"level": 0, "descriptionMd": "未作答或無合理策略"},
        {"level": 1, "descriptionMd": "有初步策略"},
        {"level": 2, "descriptionMd": "策略正確但表達略缺"},
        {"level": 3, "descriptionMd": "策略正確且表達完整"},
    ]
    return {
        "id": "math-114-nc2-1",
        "subject": "math",
        "year": 114,
        "questionNumber": 1,
        "sectionNumber": 2,
        "type": "free_response",
        "chapterId": "math:geo",
        "topicTags": ["math:geo:tri"],
        "curriculumEra": curriculum_era,
        "stemMd": stem_md,
        "options": [] if options is None else options,
        "answer": "rubric_self_assessed",
        "explanationMd": "依級分規準評量。",
        "payload": {
            "scoringMode": "rubricLevels",
            "referenceAnswer": reference_answer,
            "rubric": {
                "maxLevel": 3,
                "axes": [
                    {"id": "strategy", "labelMd": "擬定策略"},
                    {"id": "expression", "labelMd": "表達過程"},
                ],
                "levels": default_levels if levels is None else levels,
            },
        },
    }


def _setup_minimal_repo(root: Path, math_q: dict[str, Any], *, english_q: dict[str, Any] | None = None) -> None:
    subjects = _make_base_subjects()
    if english_q is None:
        subjects["subjects"][1]["availableYears"] = []
        subjects["subjects"][1]["questionCount"] = 0
    _write_json(root / "data" / "subjects.json", subjects)
    _write_json(
        root / "data" / "curriculum" / "math.json",
        {
            "schemaVersion": 1,
            "subject": "math",
            "provenance": {"sourceUrl": "https://cap.rcpet.edu.tw/exam/114/114exam.html", "retrievedAt": "2026-12-28"},
            "chapters": [
                {
                    "id": "math:geo",
                    "subSubject": "幾何",
                    "title": "幾何",
                    "sortOrder": 1,
                    "summaryMd": "摘要",
                    "knowledgePoints": [{"id": "math:geo:tri", "title": "三角形", "sortOrder": 1, "contentMd": "內容"}],
                }
            ],
        },
    )
    _write_json(
        root / "data" / "questions" / "math" / "114.json",
        {
            "schemaVersion": 2,
            "subject": "math",
            "year": 114,
            "provenance": {"sourceUrl": "https://cap.rcpet.edu.tw/exam/114/114exam.html", "retrievedAt": "2026-12-28"},
            "questions": [math_q],
        },
    )
    if english_q is not None:
        _write_json(
            root / "data" / "curriculum" / "english.json",
            {
                "schemaVersion": 1,
                "subject": "english",
                "provenance": {"sourceUrl": "https://cap.rcpet.edu.tw/exam/114/114exam.html", "retrievedAt": "2026-12-28"},
                "chapters": [
                    {
                        "id": "english:read",
                        "subSubject": "閱讀",
                        "title": "閱讀",
                        "sortOrder": 1,
                        "summaryMd": "摘要",
                        "knowledgePoints": [{"id": "english:read:main", "title": "主旨", "sortOrder": 1, "contentMd": "內容"}],
                    }
                ],
            },
        )
        _write_json(
            root / "data" / "questions" / "english" / "114.json",
            {
                "schemaVersion": 1,
                "subject": "english",
                "year": 114,
                "provenance": {"sourceUrl": "https://cap.rcpet.edu.tw/exam/114/114exam.html", "retrievedAt": "2026-12-28"},
                "questions": [english_q],
            },
        )
    manifest = build_manifest.build_manifest(root, bundle_version="2026.12.28.1")
    _write_json(root / "manifest.json", manifest)


class QbankContractsTest(unittest.TestCase):
    def test_free_response_rubric_valid_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _setup_minimal_repo(root, _make_free_response_question())
            errors = validate_qbank.run_validation(root, strict=True, schemas_dir=SCHEMAS_DIR)
            self.assertEqual(errors, [])

    def test_free_response_rubric_negative_cases_rejected(self) -> None:
        cases = [
            ("missing_level", _make_free_response_question(levels=[{"level": 0, "descriptionMd": "a"}, {"level": 1, "descriptionMd": "b"}])),
            ("duplicate_level", _make_free_response_question(levels=[
                {"level": 0, "descriptionMd": "a"},
                {"level": 1, "descriptionMd": "b"},
                {"level": 1, "descriptionMd": "c"},
                {"level": 3, "descriptionMd": "d"},
            ])),
            ("desc_too_long", _make_free_response_question(levels=[
                {"level": 0, "descriptionMd": "x" * 1001},
                {"level": 1, "descriptionMd": "b"},
                {"level": 2, "descriptionMd": "c"},
                {"level": 3, "descriptionMd": "d"},
            ])),
            ("non_empty_options", _make_free_response_question(options=[{"key": "A", "textMd": "bad"}])),
            ("ref_answer_too_long", _make_free_response_question(reference_answer="x" * 501)),
            ("invalid_era", _make_free_response_question(curriculum_era="999")),
            ("double_dollar", _make_free_response_question(stem_md="公式 $$x^2$$ 禁止")),
        ]
        for label, bad_q in cases:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                _setup_minimal_repo(root, bad_q)
                errors = validate_qbank.run_validation(root, strict=True, schemas_dir=SCHEMAS_DIR)
                self.assertTrue(errors, f"Expected errors for case {label}")

    def test_audio_manifest_entry_valid_and_invalid(self) -> None:
        schema = _load_schema("manifest.schema.json")
        valid_manifest = {
            "schemaVersion": 1,
            "bundleVersion": "2026.12.28.1",
            "generatedAt": "2026-12-28T00:00:00Z",
            "minAppSchemaVersion": 11,
            "subjects": [{"slug": "english", "nameZh": "英語", "shortNameZh": "英語", "tcteCode": "cap-english"}],
            "files": {
                "data/subjects.json": {"kind": "subjects", "sha256": "a" * 64, "bytes": 100},
                "assets/audio/english/114/q101.m4a": {
                    "kind": "audio",
                    "subject": "english",
                    "year": 114,
                    "source": "official",
                    "sha256": "b" * 64,
                    "bytes": 1024,
                },
            },
        }
        jsonschema.Draft7Validator(schema).validate(valid_manifest)

        bad_ext = json.loads(json.dumps(valid_manifest))
        bad_ext["files"]["assets/audio/english/114/q101.mp3"] = bad_ext["files"].pop("assets/audio/english/114/q101.m4a")
        self.assertTrue(list(jsonschema.Draft7Validator(schema).iter_errors(bad_ext)))

        bad_size = json.loads(json.dumps(valid_manifest))
        bad_size["files"]["assets/audio/english/114/q101.m4a"]["bytes"] = 2097153
        self.assertTrue(list(jsonschema.Draft7Validator(schema).iter_errors(bad_size)))

        bad_source = json.loads(json.dumps(valid_manifest))
        bad_source["files"]["assets/audio/english/114/q101.m4a"]["source"] = "unknown"
        self.assertTrue(list(jsonschema.Draft7Validator(schema).iter_errors(bad_source)))

    def test_build_bundles_excludes_audio_entries(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subjects = {"schemaVersion": 1, "subjects": [{"slug": "english", "nameZh": "英語", "shortNameZh": "英語", "tcteCode": "cap-english"}]}
            _write_json(root / "data" / "subjects.json", subjects)
            audio_path = root / "assets" / "audio" / "english" / "114" / "q101.m4a"
            audio_path.parent.mkdir(parents=True, exist_ok=True)
            audio_path.write_bytes(b"fake-m4a")
            manifest = build_manifest.build_manifest(root, bundle_version="2026.12.28.1")
            manifest["files"]["assets/audio/english/114/q101.m4a"]["source"] = "official"
            self.assertEqual(manifest["minAppSchemaVersion"], 11)
            bundle_dir = root / "bundles"
            summary = build_manifest.build_bundles(root, manifest=manifest, out_dir=bundle_dir)
            self.assertEqual(summary["content"]["count"], 1)
            self.assertEqual(summary["images"]["count"], 0)

    def test_provenance_rejects_bad_schemes_and_invalid_calendar_dates(self) -> None:
        for bad_url in ["javascript:alert(1)", "file:///etc/passwd", "data:text/html,hi"]:
            errs: list[str] = []
            validate_qbank.validate_provenance(
                {"provenance": {"sourceUrl": bad_url, "retrievedAt": "2026-12-28"}},
                "test.json",
                errs,
            )
            self.assertTrue(errs, bad_url)
        errs = []
        validate_qbank.validate_provenance(
            {"provenance": {"sourceUrl": "https://cap.rcpet.edu.tw/exam/114/114exam.html", "retrievedAt": "2026-02-30"}},
            "test.json",
            errs,
        )
        self.assertTrue(errs)

    def test_free_credit_question_allowed_without_deprecated(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            eng_q = {
                "id": "english-114-1",
                "subject": "english",
                "year": 114,
                "questionNumber": 1,
                "type": "single_choice",
                "chapterId": "english:read",
                "topicTags": ["english:read:main"],
                "stemMd": "Sample?",
                "options": [
                    {"key": "A", "textMd": "A"},
                    {"key": "B", "textMd": "B"},
                    {"key": "C", "textMd": "C"},
                    {"key": "D", "textMd": "D"},
                ],
                "answer": "A",
                "explanationMd": "說明",
                "isDeprecated": False,
                "errataNote": "官方公告一律給分，保留原題供練習。",
            }
            _setup_minimal_repo(root, _make_free_response_question(), english_q=eng_q)
            _write_json(
                root / "data" / "answer-keys" / "english" / "114.json",
                {
                    "schemaVersion": 1,
                    "subject": "english",
                    "year": 114,
                    "tctePaperCode": None,
                    "provenance": {"sourceUrl": "https://cap.rcpet.edu.tw/exam/114/114exam.html", "retrievedAt": "2026-12-28"},
                    "answers": {"1": "B"},
                },
            )
            ctx = validate_qbank.run_validation_with_context(root, strict=True, schemas_dir=SCHEMAS_DIR)
            self.assertEqual(ctx["errors"], [])
            self.assertEqual(ctx["free_credit_count"], 1)

    def test_contract_snapshot_check_passes_and_fails_when_tampered(self) -> None:
        snap_path = TOOLS_DIR / "contract_snapshot.json"
        self.assertEqual(generate_contract_snapshot.check_snapshot(REPO_ROOT, snap_path), [])

        tampered = json.loads(snap_path.read_text(encoding="utf-8"))
        tampered["maxAudioBytes"] = 999
        with tempfile.TemporaryDirectory() as tmp:
            t_path = Path(tmp) / "contract_snapshot.json"
            _write_json(t_path, tampered)
            errors = generate_contract_snapshot.check_snapshot(REPO_ROOT, t_path)
            self.assertTrue(errors)

    def test_single_choice_supports_three_or_four_options(self) -> None:
        def make_eng(keys: list[str], answer: str) -> dict[str, Any]:
            return {
                "id": "english-114-101",
                "subject": "english",
                "year": 114,
                "questionNumber": 101,
                "sectionNumber": 2,
                "type": "single_choice",
                "chapterId": "english:read",
                "topicTags": ["english:read:main"],
                "curriculumEra": "108",
                "stemMd": "Listening stem",
                "options": [{"key": k, "textMd": f"opt {k}"} for k in keys],
                "answer": answer,
                "explanationMd": "解析",
            }

        def check_case(keys: list[str], answer: str) -> list[str]:
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                _setup_minimal_repo(
                    root,
                    _make_free_response_question(),
                    english_q=make_eng(keys, answer),
                )
                _write_json(
                    root / "data" / "answer-keys" / "english" / "114.json",
                    {
                        "schemaVersion": 1,
                        "subject": "english",
                        "year": 114,
                        "tctePaperCode": None,
                        "provenance": {"sourceUrl": "https://cap.rcpet.edu.tw/exam/114/114exam.html", "retrievedAt": "2026-12-29"},
                        "answers": {"101": answer},
                    },
                )
                return validate_qbank.run_validation(root, strict=True, schemas_dir=SCHEMAS_DIR)

        self.assertEqual(check_case(["A", "B", "C"], "C"), [])
        self.assertEqual(check_case(["A", "B", "C", "D"], "D"), [])
        self.assertTrue(check_case(["A", "B", "C"], "D"))
        self.assertTrue(check_case(["A", "B"], "A"))
        self.assertTrue(check_case(["A", "C", "D"], "A"))


if __name__ == "__main__":
    unittest.main()

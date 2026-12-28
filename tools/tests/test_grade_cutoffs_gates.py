from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
TOOLS_DIR = REPO_ROOT / "tools"
SCHEMAS_DIR = TOOLS_DIR / "schemas"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import validate_qbank


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def _load_cutoffs_schema() -> dict[str, Any]:
    return json.loads((SCHEMAS_DIR / "grade-cutoffs.schema.json").read_text(encoding="utf-8"))


def _make_english_cutoffs(bands: list[dict[str, Any]], sub_levels: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    doc: dict[str, Any] = {
        "schemaVersion": 1,
        "subject": "english",
        "year": 114,
        "revision": 1,
        "bands": bands,
        "provenance": {
            "sourceUrl": "https://cap.rcpet.edu.tw/exam/114/114exam.html",
            "retrievedAt": "2026-12-28",
            "note": "unit=weighted_score_x100",
        },
    }
    if sub_levels is not None:
        doc["subLevels"] = sub_levels
    return doc


def _valid_english_bands() -> list[dict[str, Any]]:
    return [
        {"mark": "精熟 A++", "minCorrect": 9814, "maxCorrect": 10000},
        {"mark": "精熟 A+", "minCorrect": 9533, "maxCorrect": 9813},
        {"mark": "精熟 A", "minCorrect": 9070, "maxCorrect": 9532},
        {"mark": "基礎 B++", "minCorrect": 8321, "maxCorrect": 9069},
        {"mark": "基礎 B+", "minCorrect": 7105, "maxCorrect": 8320},
        {"mark": "基礎 B", "minCorrect": 3843, "maxCorrect": 7104},
        {"mark": "待加強 C", "minCorrect": 0, "maxCorrect": 3842},
    ]


def _valid_sub_levels() -> list[dict[str, Any]]:
    return [
        {"mark": "基礎", "minCorrect": 13, "maxCorrect": 21},
        {"mark": "待加強", "minCorrect": 0, "maxCorrect": 12},
    ]


class GradeCutoffsGatesTest(unittest.TestCase):
    def _validate_doc(self, doc: dict[str, Any]) -> list[str]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_json(root / "data" / "grade-cutoffs" / "english" / "114.json", doc)
            errors: list[str] = []
            validate_qbank.validate_grade_cutoffs(root, _load_cutoffs_schema(), {"english"}, {}, errors)
            return errors

    def test_valid_english_basis_points_and_sub_levels_pass(self) -> None:
        doc = _make_english_cutoffs(_valid_english_bands(), _valid_sub_levels())
        self.assertEqual(self._validate_doc(doc), [])

    def test_rejects_gap_overlap_unordered_and_nonzero_floor(self) -> None:
        gap = _valid_english_bands()
        gap[3]["maxCorrect"] = 9068
        self.assertTrue(self._validate_doc(_make_english_cutoffs(gap)))

        overlap = _valid_english_bands()
        overlap[3]["maxCorrect"] = 9070
        self.assertTrue(self._validate_doc(_make_english_cutoffs(overlap)))

        unordered = list(reversed(_valid_english_bands()))
        self.assertTrue(self._validate_doc(_make_english_cutoffs(unordered)))

        nonzero_floor = _valid_english_bands()
        nonzero_floor[-1]["minCorrect"] = 1
        self.assertTrue(self._validate_doc(_make_english_cutoffs(nonzero_floor)))

    def test_rejects_bool_values_as_integers(self) -> None:
        bad_bool = _valid_sub_levels()
        bad_bool[-1]["minCorrect"] = False
        self.assertTrue(self._validate_doc(_make_english_cutoffs(_valid_english_bands(), bad_bool)))


if __name__ == "__main__":
    unittest.main()

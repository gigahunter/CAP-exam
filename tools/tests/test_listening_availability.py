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


def _load_reference_schema() -> dict[str, Any]:
    return json.loads((SCHEMAS_DIR / "reference.schema.json").read_text(encoding="utf-8"))


def _make_valid_availability_doc() -> dict[str, Any]:
    entries = []
    for yr in (111, 112, 113, 114, 115):
        entries.append(
            {
                "year": yr,
                "hasOfficialAudio": True,
                "officialSourceUrl": f"https://cap.rcpet.edu.tw/exam/{yr}/{yr}exam.html",
                "retrievedAt": "2026-12-28",
                "note": f"{yr} 官方提供英語聽力壓縮檔（音檔不入倉）",
            }
        )
    entries.append(
        {
            "year": 109,
            "hasOfficialAudio": None,
            "officialSourceUrl": "https://cap.rcpet.edu.tw/exam/109/109exam.html",
            "retrievedAt": "2026-12-28",
            "note": "COVID-19 停考英聽（fail-closed）",
        }
    )
    return {
        "schemaVersion": 1,
        "docType": "index",
        "subject": "english",
        "noticeText": "本檔記錄歷屆英語聽力官方音檔可用性盤點結果。",
        "years": [109, 111, 112, 113, 114, 115],
        "provenance": {
            "sourceUrl": "https://cap.rcpet.edu.tw/examination.html",
            "retrievedAt": "2026-12-28",
        },
        "availability": entries,
    }


class ListeningAvailabilityTest(unittest.TestCase):
    def _validate(self, doc: dict[str, Any]) -> list[str]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_json(root / "data" / "listening" / "availability.json", doc)
            errors: list[str] = []
            validate_qbank.validate_listening_availability(root, _load_reference_schema(), errors)
            return errors

    def test_valid_availability_doc_passes(self) -> None:
        self.assertEqual(self._validate(_make_valid_availability_doc()), [])

    def test_rejects_missing_year(self) -> None:
        doc = _make_valid_availability_doc()
        doc["availability"] = [e for e in doc["availability"] if e["year"] != 113]
        self.assertTrue(self._validate(doc))

    def test_rejects_year_109_non_null(self) -> None:
        doc = _make_valid_availability_doc()
        for e in doc["availability"]:
            if e["year"] == 109:
                e["hasOfficialAudio"] = False
        self.assertTrue(self._validate(doc))

    def test_rejects_string_has_official_audio(self) -> None:
        doc = _make_valid_availability_doc()
        doc["availability"][0]["hasOfficialAudio"] = "true"
        self.assertTrue(self._validate(doc))

    def test_rejects_malicious_url_scheme_and_invalid_date(self) -> None:
        doc_bad_url = _make_valid_availability_doc()
        doc_bad_url["availability"][0]["officialSourceUrl"] = "javascript:alert(1)"
        self.assertTrue(self._validate(doc_bad_url))

        doc_bad_date = _make_valid_availability_doc()
        doc_bad_date["availability"][0]["retrievedAt"] = "2026-02-30"
        self.assertTrue(self._validate(doc_bad_date))


if __name__ == "__main__":
    unittest.main()

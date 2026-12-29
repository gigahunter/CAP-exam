from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
TOOLS_DIR = REPO_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import build_blueprints
import validate_qbank


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def _make_choice_q(subject: str, year: int, q_num: int, sec_num: int = 1, era: str = "108") -> dict[str, Any]:
    return {
        "id": f"{subject}-{year}-{q_num}",
        "subject": subject,
        "year": year,
        "questionNumber": q_num,
        "sectionNumber": sec_num,
        "type": "single_choice",
        "curriculumEra": era,
    }


def _make_math_questions(year: int = 113, era: str = "108") -> dict[str, Any]:
    questions = [_make_choice_q("math", year, i, sec_num=1, era=era) for i in range(1, 26)]
    for i in (1, 2):
        questions.append(
            {
                "id": f"math-{year}-nc2-{i}",
                "subject": "math",
                "year": year,
                "questionNumber": i,
                "sectionNumber": 2,
                "type": "free_response",
                "curriculumEra": era,
            }
        )
    return {"schemaVersion": 2, "subject": "math", "year": year, "questions": questions}


def _make_english_questions(year: int = 113, era: str = "108") -> dict[str, Any]:
    reading = [_make_choice_q("english", year, i, sec_num=1, era=era) for i in range(1, 44)]
    listening = [_make_choice_q("english", year, i, sec_num=2, era=era) for i in range(101, 122)]
    return {"schemaVersion": 2, "subject": "english", "year": year, "questions": reading + listening}


def _make_chinese_questions(year: int = 113, era: str = "108") -> dict[str, Any]:
    questions = [_make_choice_q("chinese", year, i, sec_num=1, era=era) for i in range(1, 43)]
    return {"schemaVersion": 2, "subject": "chinese", "year": year, "questions": questions}


class BlueprintsGatesTest(unittest.TestCase):
    def _validate_fixture(
        self,
        subject: str,
        year: int,
        qdoc: dict[str, Any],
        bp_doc: dict[str, Any],
    ) -> list[str]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            q_rel = f"data/questions/{subject}/{year}.json"
            _write_json(root / q_rel, qdoc)
            _write_json(root / "data" / "blueprints" / subject / f"{year}.json", bp_doc)
            errors: list[str] = []
            validate_qbank.validate_blueprints(
                root,
                {"chinese", "english", "math", "social", "nature"},
                {q_rel: qdoc},
                errors,
            )
            return errors

    def test_valid_single_and_multi_section_blueprints_pass(self) -> None:
        chinese_q = _make_chinese_questions()
        chinese_bp = build_blueprints.build_blueprint_doc("chinese", 113, chinese_q)
        self.assertEqual(self._validate_fixture("chinese", 113, chinese_q, chinese_bp), [])

        math_q = _make_math_questions()
        math_bp = build_blueprints.build_blueprint_doc("math", 113, math_q)
        self.assertEqual(self._validate_fixture("math", 113, math_q, math_bp), [])

        english_q = _make_english_questions()
        english_bp = build_blueprints.build_blueprint_doc("english", 113, english_q)
        self.assertEqual(self._validate_fixture("english", 113, english_q, english_bp), [])

    def test_rejects_orphan_question_id(self) -> None:
        qdoc = _make_math_questions()
        bp = build_blueprints.build_blueprint_doc("math", 113, qdoc)
        bp["sections"][0]["slots"][0]["questionId"] = "math-113-999"
        errors = self._validate_fixture("math", 113, qdoc, bp)
        self.assertTrue(any("math-113-999" in e for e in errors), errors)

    def test_rejects_duplicate_slot_key(self) -> None:
        qdoc = _make_math_questions()
        bp = build_blueprints.build_blueprint_doc("math", 113, qdoc)
        bp["sections"][0]["slots"][1]["slotKey"] = bp["sections"][0]["slots"][0]["slotKey"]
        errors = self._validate_fixture("math", 113, qdoc, bp)
        self.assertTrue(any("slotKey 重複" in e for e in errors), errors)

    def test_rejects_points_sum_mismatch_beyond_tolerance(self) -> None:
        qdoc = _make_math_questions()
        bp = build_blueprints.build_blueprint_doc("math", 113, qdoc)
        bp["sections"][0]["slots"][0]["points"] = 3.40001
        errors = self._validate_fixture("math", 113, qdoc, bp)
        self.assertTrue(any("配分總和" in e for e in errors), errors)

    def test_rejects_invalid_or_mismatched_curriculum_era(self) -> None:
        qdoc = _make_math_questions()
        bp_wrong_era = build_blueprints.build_blueprint_doc("math", 113, qdoc)
        bp_wrong_era["curriculumEra"] = "99"
        errors = self._validate_fixture("math", 113, qdoc, bp_wrong_era)
        self.assertTrue(any("curriculumEra" in e for e in errors), errors)

        qdoc_mixed = _make_math_questions()
        qdoc_mixed["questions"][0]["curriculumEra"] = "99"
        bp_ok = build_blueprints.build_blueprint_doc("math", 113, qdoc)
        errors_mixed = self._validate_fixture("math", 113, qdoc_mixed, bp_ok)
        self.assertTrue(any("不一致" in e for e in errors_mixed), errors_mixed)

    def test_rejects_missing_active_question_reverse_check(self) -> None:
        qdoc = _make_math_questions()
        bp = build_blueprints.build_blueprint_doc("math", 113, qdoc)
        extra_q = _make_choice_q("math", 113, 99, sec_num=1)
        qdoc_with_extra = copy.deepcopy(qdoc)
        qdoc_with_extra["questions"].append(extra_q)
        errors = self._validate_fixture("math", 113, qdoc_with_extra, bp)
        self.assertTrue(any("遺漏當屆 active questions" in e for e in errors), errors)

    def test_rejects_bool_as_duration_total_points_or_slot_points(self) -> None:
        qdoc = _make_math_questions()
        base_bp = build_blueprints.build_blueprint_doc("math", 113, qdoc)

        bad_duration = copy.deepcopy(base_bp)
        bad_duration["durationMinutes"] = True
        self.assertTrue(
            any("durationMinutes" in e for e in self._validate_fixture("math", 113, qdoc, bad_duration))
        )

        bad_total = copy.deepcopy(base_bp)
        bad_total["totalPoints"] = True
        self.assertTrue(
            any("totalPoints" in e for e in self._validate_fixture("math", 113, qdoc, bad_total))
        )

        bad_slot_pts = copy.deepcopy(base_bp)
        bad_slot_pts["sections"][0]["slots"][0]["points"] = False
        self.assertTrue(
            any("points 必須為非負數" in e for e in self._validate_fixture("math", 113, qdoc, bad_slot_pts))
        )

    def test_rejects_writing_slot_in_chinese_blueprint(self) -> None:
        qdoc = _make_chinese_questions()
        bp = build_blueprints.build_blueprint_doc("chinese", 113, qdoc)
        bp["sections"][0]["slots"][0]["questionType"] = "writing"
        bp["sections"][0]["slots"][0]["questionRefTable"] = "qbank_writing_topics"
        bp["sections"][0]["slots"][0]["maxChars"] = 1000
        errors = self._validate_fixture("chinese", 113, qdoc, bp)
        self.assertTrue(any("寫作測驗" in e for e in errors), errors)

    def test_rejects_duration_or_total_question_count_mismatch(self) -> None:
        qdoc = _make_english_questions()
        bp = build_blueprints.build_blueprint_doc("english", 113, qdoc)

        bad_duration = copy.deepcopy(bp)
        bad_duration["durationMinutes"] = 60
        errors_dur = self._validate_fixture("english", 113, qdoc, bad_duration)
        self.assertTrue(any("durationMinutes" in e and "卷型常數" in e for e in errors_dur), errors_dur)

        bad_count = copy.deepcopy(bp)
        bad_count["sections"][1]["slots"].pop()
        bad_count["totalPoints"] = 63
        errors_cnt = self._validate_fixture("english", 113, qdoc, bad_count)
        self.assertTrue(any("總題數" in e and "卷型常數" in e for e in errors_cnt), errors_cnt)


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

BLUEPRINT_YEARS: tuple[int, ...] = (111, 112, 113, 114, 115)
EXPECTED_CURRICULUM_ERA = "108"
PROVENANCE_SOURCE_URL = "https://cap.rcpet.edu.tw/exam/115/115exam.html"
PROVENANCE_RETRIEVED_AT = "2026-12-29"


@dataclass(frozen=True)
class SubjectBlueprintSpec:
    slug: str
    name_zh: str
    duration_minutes: int
    total_points: int | float
    expected_total_questions: int
    provenance_note: str


BLUEPRINT_SPECS: dict[str, SubjectBlueprintSpec] = {
    "chinese": SubjectBlueprintSpec(
        slug="chinese",
        name_zh="國文",
        duration_minutes=70,
        total_points=42,
        expected_total_questions=42,
        provenance_note=(
            "依 115 年國中教育會考簡章與心測中心公告：國文測驗 70 分鐘、選擇題 38–46 題"
            "（111–115 皆 42 題），不含獨立 50 分鐘寫作測驗；採 raw count 每題 1 分。"
        ),
    ),
    "english": SubjectBlueprintSpec(
        slug="english",
        name_zh="英語",
        duration_minutes=85,
        total_points=64,
        expected_total_questions=64,
        provenance_note=(
            "依 115 年國中教育會考簡章與心測中心公告：閱讀 60 分鐘＋聽力 25 分鐘（不含中場休息 30 分鐘，"
            "分卷分時計時語意留 Phase 7 EXAM-02）；一檔兩節 raw count（閱讀 43＋聽力 21，每題 1 分，"
            "totalPoints=64），避免循環小數破壞 1e-6 驗證容差；80:20 加權留成績單公式。"
        ),
    ),
    "math": SubjectBlueprintSpec(
        slug="math",
        name_zh="數學",
        duration_minutes=80,
        total_points=100,
        expected_total_questions=27,
        provenance_note=(
            "依 115 年國中教育會考簡章與心測中心官方計分規則：數學測驗 80 分鐘，"
            "選擇題 25 題 × 3.4 = 85.0 分、非選擇題 2 題 × 7.5 = 15.0 分（每級分 2.5 分），totalPoints=100。"
        ),
    ),
    "social": SubjectBlueprintSpec(
        slug="social",
        name_zh="社會",
        duration_minutes=70,
        total_points=54,
        expected_total_questions=54,
        provenance_note=(
            "依 115 年國中教育會考簡章與心測中心公告：社會測驗 70 分鐘、選擇題 50–60 題"
            "（111–115 皆 54 題）；採 raw count 每題 1 分。"
        ),
    ),
    "nature": SubjectBlueprintSpec(
        slug="nature",
        name_zh="自然",
        duration_minutes=70,
        total_points=50,
        expected_total_questions=50,
        provenance_note=(
            "依 115 年國中教育會考簡章與心測中心公告：自然測驗 70 分鐘、選擇題 45–55 題"
            "（111–115 皆 50 題）；採 raw count 每題 1 分。"
        ),
    ),
}


def _section_metadata(
    subject: str,
    section_numbers: list[int],
    sec_num: int,
) -> dict[str, Any]:
    if subject == "english":
        if sec_num == 1:
            return {
                "id": "sec-1",
                "title": "第一部分：閱讀測驗",
                "isSubjective": False,
                "pointsPerItem": 1,
            }
        if sec_num == 2:
            return {
                "id": "sec-2",
                "title": "第二部分：聽力測驗",
                "isSubjective": False,
                "pointsPerItem": 1,
            }
        raise ValueError(f"Unexpected english sectionNumber: {sec_num}")

    if subject == "math":
        if sec_num == 1:
            return {
                "id": "sec-1",
                "title": "第一部分：選擇題",
                "isSubjective": False,
                "pointsPerItem": 3.4,
            }
        if sec_num == 2:
            return {
                "id": "sec-2",
                "title": "第二部分：非選擇題",
                "isSubjective": True,
                "pointsPerItem": 7.5,
                "subjectiveRubric": "rubricLevels",
            }
        raise ValueError(f"Unexpected math sectionNumber: {sec_num}")

    if len(section_numbers) == 1 and sec_num == 1:
        title = "選擇題"
    elif sec_num == 1:
        title = "第一部分：單題"
    elif sec_num == 2:
        title = "第二部分：題組"
    else:
        title = f"第 {sec_num} 部分"
    return {
        "id": f"sec-{sec_num}",
        "title": title,
        "isSubjective": False,
        "pointsPerItem": 1,
    }


def _derive_curriculum_era(active_questions: list[dict[str, Any]], context: str) -> str:
    eras = {q.get("curriculumEra") for q in active_questions}
    if not eras or any(not isinstance(e, str) or not e.strip() for e in eras):
        raise ValueError(f"[{context}] active questions 缺少合法 curriculumEra：{sorted(map(str, eras))}")
    if len(eras) != 1:
        raise ValueError(f"[{context}] active questions 存在不一致的 curriculumEra：{sorted(eras)}")
    return next(iter(eras))


def build_blueprint_doc(
    subject: str,
    year: int,
    qdoc: dict[str, Any],
) -> dict[str, Any]:
    if subject not in BLUEPRINT_SPECS:
        raise ValueError(f"Unsupported blueprint subject: {subject}")
    if qdoc.get("source") == "ai_generated":
        raise ValueError(f"Cannot derive past blueprint from ai_generated questions: {subject}/{year}")

    spec = BLUEPRINT_SPECS[subject]
    context = f"{subject}/{year}"
    active_questions = [
        q
        for q in qdoc.get("questions", [])
        if isinstance(q, dict) and not q.get("isDeprecated", False)
    ]
    if len(active_questions) != spec.expected_total_questions:
        raise ValueError(
            f"[{context}] active 題數不符：expected={spec.expected_total_questions}, actual={len(active_questions)}"
        )

    curriculum_era = _derive_curriculum_era(active_questions, context)

    by_section: dict[int, list[dict[str, Any]]] = {}
    for q in active_questions:
        sec_num = q.get("sectionNumber")
        if not isinstance(sec_num, int) or isinstance(sec_num, bool) or sec_num < 1:
            raise ValueError(f"[{context}] 題目 {q.get('id')} 缺少合法 sectionNumber：{sec_num!r}")
        by_section.setdefault(sec_num, []).append(q)

    section_numbers = sorted(by_section.keys())
    if subject in ("english", "math") and section_numbers != [1, 2]:
        raise ValueError(f"[{context}] 科目 {subject} 必須具備 sectionNumber [1, 2]，實際為 {section_numbers}")

    sections: list[dict[str, Any]] = []
    for sec_num in section_numbers:
        sec_meta = _section_metadata(subject, section_numbers, sec_num)
        points = sec_meta["pointsPerItem"]
        items = sorted(by_section[sec_num], key=lambda item: int(item["questionNumber"]))
        slots: list[dict[str, Any]] = []
        for q in items:
            q_num = q.get("questionNumber")
            if not isinstance(q_num, int) or isinstance(q_num, bool) or q_num < 1:
                raise ValueError(f"[{context}] 題目 {q.get('id')} 缺少合法 questionNumber：{q_num!r}")
            q_id = q.get("id")
            if not isinstance(q_id, str) or not q_id.strip():
                raise ValueError(f"[{context}] 題目缺少合法 id")
            q_type = q.get("type")
            if not isinstance(q_type, str) or not q_type.strip():
                raise ValueError(f"[{context}] 題目 {q_id} 缺少合法 type")
            if subject == "chinese" and q_type == "writing":
                raise ValueError(f"[{context}] 國文藍圖不可混入 writing 題目：{q_id}")

            is_non_choice = q_type == "free_response"
            slot: dict[str, Any] = {
                "slotKey": f"nc{sec_num}-{q_num}" if is_non_choice else f"q-{q_num}",
                "displayNumber": f"非選{q_num}" if is_non_choice else str(q_num),
                "questionType": q_type,
                "questionId": q_id,
                "questionRefTable": "qbank_questions",
                "points": points,
            }
            group_id = q.get("groupId")
            if isinstance(group_id, str) and group_id.strip():
                slot["groupId"] = group_id
            slots.append(slot)

        section_doc = dict(sec_meta)
        section_doc["slots"] = slots
        sections.append(section_doc)

    return {
        "schemaVersion": 1,
        "id": f"{subject}-{year}",
        "subject": subject,
        "year": year,
        "curriculumEra": curriculum_era,
        "paperSource": "past",
        "title": f"{year} 年國中教育會考 {spec.name_zh}",
        "durationMinutes": spec.duration_minutes,
        "totalPoints": spec.total_points,
        "sections": sections,
        "aiGeneration": None,
        "provenance": {
            "sourceUrl": PROVENANCE_SOURCE_URL,
            "retrievedAt": PROVENANCE_RETRIEVED_AT,
            "note": spec.provenance_note,
        },
    }


def render_blueprint(doc: dict[str, Any]) -> str:
    return json.dumps(doc, ensure_ascii=False, indent=2) + "\n"


def build_all_blueprints(repo_root: Path) -> dict[Path, str]:
    root = repo_root.resolve()
    outputs: dict[Path, str] = {}
    for subject in BLUEPRINT_SPECS:
        for year in BLUEPRINT_YEARS:
            q_path = root / "data" / "questions" / subject / f"{year}.json"
            if not q_path.is_file():
                raise FileNotFoundError(f"Missing required questions file: {q_path}")
            qdoc = json.loads(q_path.read_text(encoding="utf-8"))
            bp_doc = build_blueprint_doc(subject, year, qdoc)
            bp_path = root / "data" / "blueprints" / subject / f"{year}.json"
            outputs[bp_path] = render_blueprint(bp_doc)
    return outputs


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError):
            pass
    parser = argparse.ArgumentParser(
        description="從當屆 active questions JSON 確定性派生 111–115 五科藍圖 JSON。"
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="題庫倉庫根目錄",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="僅比對不寫入：磁碟藍圖與派生結果不一致或缺失時 exit 1",
    )
    args = parser.parse_args(argv)

    root = args.root.resolve()
    outputs = build_all_blueprints(root)

    if args.check:
        drift: list[str] = []
        for bp_path, rendered in sorted(outputs.items()):
            rel = bp_path.relative_to(root).as_posix()
            if not bp_path.is_file():
                drift.append(f"{rel} (missing)")
                continue
            current = bp_path.read_text(encoding="utf-8")
            if current != rendered:
                drift.append(f"{rel} (drift)")
        bp_root = root / "data" / "blueprints"
        if bp_root.exists():
            expected_paths = {p.resolve() for p in outputs}
            for existing in sorted(bp_root.rglob("*.json")):
                if existing.resolve() not in expected_paths:
                    drift.append(f"{existing.relative_to(root).as_posix()} (unexpected)")
        if drift:
            print(
                "blueprints DRIFT：請執行 python tools/build_blueprints.py 重生成。",
                file=sys.stderr,
            )
            print(json.dumps({"drift": drift}, ensure_ascii=False, indent=2), file=sys.stderr)
            return 1
        print(f"blueprints OK：{len(outputs)} 份藍圖與題庫派生結果完全一致。")
        return 0

    for bp_path, rendered in sorted(outputs.items()):
        bp_path.parent.mkdir(parents=True, exist_ok=True)
        with bp_path.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(rendered)

    print(
        json.dumps(
            {
                "count": len(outputs),
                "years": list(BLUEPRINT_YEARS),
                "subjects": list(BLUEPRINT_SPECS.keys()),
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

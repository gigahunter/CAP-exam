from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from build_manifest import build_manifest


def load_subjects_doc(repo_root: Path) -> dict[str, Any]:
    subjects_path = repo_root / "data" / "subjects.json"
    if not subjects_path.exists():
        raise FileNotFoundError(f"Missing required index: {subjects_path}")
    return json.loads(subjects_path.read_text(encoding="utf-8"))


def compute_subjects_summary(repo_root: Path) -> dict[str, dict[str, Any]]:
    manifest = build_manifest(
        repo_root.resolve(),
        bundle_version="subjects-derivation",
        min_app_schema_version=11,
    )
    return {
        subj["slug"]: {
            "availableYears": subj["availableYears"],
            "questionCount": subj["questionCount"],
        }
        for subj in manifest["subjects"]
    }


def build_subjects_doc(repo_root: Path) -> dict[str, Any]:
    doc = load_subjects_doc(repo_root)
    derived = compute_subjects_summary(repo_root)
    subjects: list[dict[str, Any]] = []
    for subj in doc.get("subjects", []):
        actual = derived.get(subj["slug"], {"availableYears": [], "questionCount": 0})
        new_subj = dict(subj)
        if new_subj.get("kind") == "reference":
            new_subj["availableYears"] = []
            new_subj["questionCount"] = 0
        else:
            new_subj["availableYears"] = actual["availableYears"]
            new_subj["questionCount"] = actual["questionCount"]
        subjects.append(new_subj)
    return {"schemaVersion": doc.get("schemaVersion", 1), "subjects": subjects}


def render_subjects(doc: dict[str, Any]) -> str:
    return json.dumps(doc, ensure_ascii=False, indent=2) + "\n"


def _subjects_map(doc: dict[str, Any]) -> dict[str, tuple[Any, Any]]:
    return {
        s.get("slug"): (s.get("availableYears"), s.get("questionCount"))
        for s in doc.get("subjects", [])
    }


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError):
            pass
    parser = argparse.ArgumentParser(
        description=(
            "以 data/subjects.json 為身份模板，掃描 data/questions/*/*.json 重算各科 "
            "availableYears／questionCount（活算口徑與 build_manifest.py 同源）。"
        )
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
        help="僅比對不寫入：subjects.json 與活算值不一致時 exit 1",
    )
    args = parser.parse_args(argv)

    root = args.root.resolve()
    subjects_path = root / "data" / "subjects.json"
    if not subjects_path.exists():
        if args.check:
            print("subjects.json 尚未建立，略過檢查。")
            return 0
        raise FileNotFoundError(f"Missing required index: {subjects_path}")

    doc = build_subjects_doc(root)
    rendered = render_subjects(doc)
    current = subjects_path.read_text(encoding="utf-8")

    if args.check:
        if rendered == current:
            print("subjects.json OK：宣告值與題庫活算值逐科一致。")
            return 0
        drift = {
            slug: {"declared": _subjects_map(json.loads(current)).get(slug), "expected": expected}
            for slug, expected in _subjects_map(doc).items()
            if _subjects_map(json.loads(current)).get(slug) != expected
        }
        print(
            "subjects.json DRIFT：宣告值與題庫活算值不一致——請執行 python tools/build_subjects.py 重生成。",
            file=sys.stderr,
        )
        print(json.dumps({"drift": drift}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1

    with subjects_path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(rendered)
    print(
        json.dumps(
            {
                "output": str(subjects_path),
                "subjects": {
                    s["slug"]: {
                        "questionCount": s["questionCount"],
                        "availableYears": s["availableYears"],
                    }
                    for s in doc["subjects"]
                },
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

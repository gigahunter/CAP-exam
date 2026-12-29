from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

DEFAULT_EXAM_PACKAGES_ROOT = Path("R:/exam-packages")
DEFAULT_SNAPSHOT_PATH = Path(__file__).resolve().parent / "contract_snapshot.json"
DEFAULT_REPO_ROOT = Path(__file__).resolve().parent.parent
CONSTANTS_REL_PATH = Path("packages/exam_core/lib/src/content/qbank_constants.dart")
MIN_APP_SCHEMA_VERSION = 11
SOURCE_TAG = "v1.1.1"


def _eval_int_expr(expr: str) -> int:
    cleaned = expr.strip()
    if not re.fullmatch(r"[\d\s*+]+", cleaned):
        raise ValueError(f"Unsupported integer expression: {expr!r}")
    return int(eval(cleaned, {"__builtins__": {}}, {}))


def _extract_int_const(src: str, name: str) -> int:
    m = re.search(rf"static\s+const\s+int\s+{re.escape(name)}\s*=\s*([^;]+);", src)
    if not m:
        raise ValueError(f"Missing int constant: {name}")
    return _eval_int_expr(m.group(1))


def _extract_string_const(src: str, name: str) -> str:
    m = re.search(rf"static\s+const\s+String\s+{re.escape(name)}\s*=\s*'([^']*)';", src)
    if not m:
        raise ValueError(f"Missing string constant: {name}")
    return m.group(1)


def _extract_set_const(src: str, name: str, string_consts: Dict[str, str]) -> List[str]:
    m = re.search(
        rf"static\s+const\s+Set<String>\s+{re.escape(name)}\s*=\s*\{{(.*?)\}};",
        src,
        re.S,
    )
    if not m:
        raise ValueError(f"Missing Set<String> constant: {name}")
    body = m.group(1)
    items: List[str] = []
    for token in body.split(","):
        cleaned = token.strip()
        if not cleaned or cleaned.startswith("//"):
            continue
        lines = [ln.strip() for ln in cleaned.splitlines() if ln.strip() and not ln.strip().startswith("//")]
        if not lines:
            continue
        tok = lines[-1]
        if len(tok) >= 2 and tok[0] in ("'", '"') and tok[-1] == tok[0]:
            items.append(tok[1:-1])
        elif tok in string_consts:
            items.append(string_consts[tok])
        else:
            raise ValueError(f"Unresolved set element {tok!r} in {name}")
    return sorted(items)


def _extract_int_set_const(src: str, name: str) -> List[int]:
    m = re.search(
        rf"static\s+const\s+Set<int>\s+{re.escape(name)}\s*=\s*\{{(.*?)\}};",
        src,
        re.S,
    )
    if not m:
        raise ValueError(f"Missing Set<int> constant: {name}")
    return sorted(int(tok.strip()) for tok in m.group(1).split(",") if tok.strip())


def _extract_regex_const(src: str, name: str) -> str:
    m = re.search(
        rf"static\s+final\s+RegExp\s+{re.escape(name)}\s*=\s*RegExp\(\s*r'([^']*)'\s*,?\s*\);",
        src,
        re.S,
    )
    if not m:
        raise ValueError(f"Missing RegExp constant: {name}")
    return m.group(1)


def generate_snapshot(exam_packages_root: Path) -> Dict[str, Any]:
    constants_path = exam_packages_root / CONSTANTS_REL_PATH
    if not constants_path.is_file():
        raise FileNotFoundError(f"Missing qbank_constants.dart: {constants_path}")
    src = constants_path.read_text(encoding="utf-8")

    string_consts = {
        "scoringModeExactMatch": _extract_string_const(src, "scoringModeExactMatch"),
        "scoringModeRubricLevels": _extract_string_const(src, "scoringModeRubricLevels"),
    }

    snapshot: Dict[str, Any] = {
        "allowedAudioSources": _extract_set_const(src, "allowedAudioSources", string_consts),
        "allowedCurriculumGenerations": _extract_set_const(src, "allowedCurriculumGenerations", string_consts),
        "allowedFileKinds": _extract_set_const(src, "allowedFileKinds", string_consts),
        "allowedQuestionTypes": _extract_set_const(src, "allowedQuestionTypes", string_consts),
        "allowedReferenceDocTypes": _extract_set_const(src, "allowedReferenceDocTypes", string_consts),
        "allowedScoringModes": _extract_set_const(src, "allowedScoringModes", string_consts),
        "audioPathRegex": _extract_regex_const(src, "audioPathRegex"),
        "expectedGradeCutoffsSchemaVersion": _extract_int_const(src, "expectedGradeCutoffsSchemaVersion"),
        "expectedQuestionsSchemaVersions": _extract_int_set_const(src, "expectedQuestionsSchemaVersions"),
        "expectedSchemaVersion": _extract_int_const(src, "expectedSchemaVersion"),
        "groupIdRegex": _extract_regex_const(src, "groupIdRegex"),
        "maxAudioBytes": _extract_int_const(src, "maxAudioBytes"),
        "maxImageBytes": _extract_int_const(src, "maxImageBytes"),
        "maxJsonBytes": _extract_int_const(src, "maxJsonBytes"),
        "maxPayloadItemLength": _extract_int_const(src, "maxPayloadItemLength"),
        "maxReferenceImageBytes": _extract_int_const(src, "maxReferenceImageBytes"),
        "maxRubricDescriptionLength": _extract_int_const(src, "maxRubricDescriptionLength"),
        "minAppSchemaVersion": MIN_APP_SCHEMA_VERSION,
        "nonChoiceQuestionTypes": _extract_set_const(src, "nonChoiceQuestionTypes", string_consts),
        "questionIdRegex": _extract_regex_const(src, "questionIdRegex"),
        "releaseAudioPathRegex": _extract_regex_const(src, "releaseAudioPathRegex"),
        "safeRelativePathRegex": _extract_regex_const(src, "safeRelativePathRegex"),
        "sha256HexRegex": _extract_regex_const(src, "sha256HexRegex"),
        "sourceTag": SOURCE_TAG,
        "syntheticAudioPathRegex": _extract_regex_const(src, "syntheticAudioPathRegex"),
    }
    return snapshot


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _find_all_of_branch(schema_all_of: List[Dict[str, Any]], prop_name: str, const_val: str) -> Dict[str, Any]:
    for branch in schema_all_of:
        cond = branch.get("if", {}).get("properties", {}).get(prop_name, {})
        if cond.get("const") == const_val:
            return branch.get("then", {})
    return {}


def _resolve_ref(doc: Dict[str, Any], node: Dict[str, Any]) -> Dict[str, Any]:
    ref = node.get("$ref")
    if isinstance(ref, str) and ref.startswith("#/"):
        cur: Any = doc
        for part in ref[2:].split("/"):
            if isinstance(cur, dict) and part in cur:
                cur = cur[part]
            else:
                return node
        if isinstance(cur, dict):
            return cur
    return node


def check_snapshot(repo_root: Path, snapshot_path: Path) -> List[str]:
    errors: List[str] = []
    if not snapshot_path.is_file():
        return [f"contract_snapshot.json not found: {snapshot_path}"]

    snap = _load_json(snapshot_path)
    schemas_dir = repo_root / "tools" / "schemas"

    manifest_schema_path = schemas_dir / "manifest.schema.json"
    if not manifest_schema_path.is_file():
        errors.append(f"Missing schema: {manifest_schema_path}")
    else:
        ms = _load_json(manifest_schema_path)
        file_entry = ms.get("definitions", {}).get("fileEntry", {})
        kind_enum = sorted(file_entry.get("properties", {}).get("kind", {}).get("enum", []))
        if kind_enum != sorted(snap["allowedFileKinds"]):
            errors.append(
                f"manifest.schema.json definitions.fileEntry.properties.kind.enum mismatch: "
                f"got {kind_enum}, expected {sorted(snap['allowedFileKinds'])}"
            )
        bytes_max = file_entry.get("properties", {}).get("bytes", {}).get("maximum")
        if bytes_max != snap["maxJsonBytes"]:
            errors.append(
                f"manifest.schema.json definitions.fileEntry.properties.bytes.maximum mismatch: "
                f"got {bytes_max}, expected {snap['maxJsonBytes']}"
            )
        prop_pattern = ms.get("properties", {}).get("files", {}).get("propertyNames", {}).get("pattern")
        if prop_pattern != snap["safeRelativePathRegex"]:
            errors.append(
                f"manifest.schema.json properties.files.propertyNames.pattern mismatch: "
                f"got {prop_pattern!r}, expected {snap['safeRelativePathRegex']!r}"
            )
        subj_req = ms.get("definitions", {}).get("subjectSummary", {}).get("required", [])
        if "tcteCode" not in subj_req:
            errors.append("manifest.schema.json definitions.subjectSummary.required must retain 'tcteCode'")
        fe_all_of = file_entry.get("allOf", [])
        img_then = _find_all_of_branch(fe_all_of, "kind", "image")
        if img_then.get("properties", {}).get("bytes", {}).get("maximum") != snap["maxImageBytes"]:
            errors.append(
                f"manifest.schema.json image bytes.maximum mismatch: "
                f"expected {snap['maxImageBytes']}"
            )
        audio_then = _find_all_of_branch(fe_all_of, "kind", "audio")
        audio_bytes = audio_then.get("properties", {}).get("bytes", {}).get("maximum")
        if audio_bytes != snap["maxAudioBytes"]:
            errors.append(
                f"manifest.schema.json audio bytes.maximum mismatch: "
                f"got {audio_bytes}, expected {snap['maxAudioBytes']}"
            )
        audio_sources = sorted(audio_then.get("properties", {}).get("source", {}).get("enum", []))
        if audio_sources != sorted(snap["allowedAudioSources"]):
            errors.append(
                f"manifest.schema.json audio source.enum mismatch: "
                f"got {audio_sources}, expected {sorted(snap['allowedAudioSources'])}"
            )

    questions_schema_path = schemas_dir / "questions.schema.json"
    if not questions_schema_path.is_file():
        errors.append(f"Missing schema: {questions_schema_path}")
    else:
        qs = _load_json(questions_schema_path)
        sv_enum = sorted(qs.get("properties", {}).get("schemaVersion", {}).get("enum", []))
        if sv_enum != sorted(snap["expectedQuestionsSchemaVersions"]):
            errors.append(
                f"questions.schema.json properties.schemaVersion.enum mismatch: "
                f"got {sv_enum}, expected {sorted(snap['expectedQuestionsSchemaVersions'])}"
            )
        q_props = qs.get("definitions", {}).get("question", {}).get("properties", {})
        q_types = sorted(q_props.get("type", {}).get("enum", []))
        if q_types != sorted(snap["allowedQuestionTypes"]):
            errors.append(
                f"questions.schema.json definitions.question.properties.type.enum mismatch: "
                f"got {q_types}, expected {sorted(snap['allowedQuestionTypes'])}"
            )
        era_enum = sorted(q_props.get("curriculumEra", {}).get("enum", []))
        if era_enum != sorted(snap["allowedCurriculumGenerations"]):
            errors.append(
                f"questions.schema.json definitions.question.properties.curriculumEra.enum mismatch: "
                f"got {era_enum}, expected {sorted(snap['allowedCurriculumGenerations'])}"
            )
        payload_props = qs.get("definitions", {}).get("payload", {}).get("properties", {})
        scoring_modes = sorted(payload_props.get("scoringMode", {}).get("enum", []))
        if scoring_modes != sorted(snap["allowedScoringModes"]):
            errors.append(
                f"questions.schema.json definitions.payload.properties.scoringMode.enum mismatch: "
                f"got {scoring_modes}, expected {sorted(snap['allowedScoringModes'])}"
            )
        ref_ans_max = payload_props.get("referenceAnswer", {}).get("maxLength")
        if ref_ans_max != snap["maxPayloadItemLength"]:
            errors.append(
                f"questions.schema.json definitions.payload.properties.referenceAnswer.maxLength mismatch: "
                f"got {ref_ans_max}, expected {snap['maxPayloadItemLength']}"
            )
        rubric_node = _resolve_ref(qs, payload_props.get("rubric", {}))
        rubric_props = rubric_node.get("properties", {})
        level_item = _resolve_ref(qs, rubric_props.get("levels", {}).get("items", {}))
        lvl_desc_max = level_item.get("properties", {}).get("descriptionMd", {}).get("maxLength")
        if lvl_desc_max != snap["maxRubricDescriptionLength"]:
            errors.append(
                f"questions.schema.json rubric.levels[].descriptionMd.maxLength mismatch: "
                f"got {lvl_desc_max}, expected {snap['maxRubricDescriptionLength']}"
            )
        axis_item = _resolve_ref(qs, rubric_props.get("axes", {}).get("items", {}))
        axis_label_max = axis_item.get("properties", {}).get("labelMd", {}).get("maxLength")
        if axis_label_max != snap["maxRubricDescriptionLength"]:
            errors.append(
                f"questions.schema.json rubric.axes[].labelMd.maxLength mismatch: "
                f"got {axis_label_max}, expected {snap['maxRubricDescriptionLength']}"
            )

    reference_schema_path = schemas_dir / "reference.schema.json"
    if not reference_schema_path.is_file():
        errors.append(f"Missing schema: {reference_schema_path}")
    else:
        rs = _load_json(reference_schema_path)
        defs = rs.get("definitions", {})
        doc_types: List[str] = []
        for branch in rs.get("oneOf", []):
            ref = branch.get("$ref", "")
            if ref.startswith("#/definitions/"):
                def_name = ref.split("/")[-1]
                dt = defs.get(def_name, {}).get("properties", {}).get("docType", {}).get("const")
                if dt:
                    doc_types.append(dt)
        if sorted(doc_types) != sorted(snap["allowedReferenceDocTypes"]):
            errors.append(
                f"reference.schema.json docType set mismatch: "
                f"got {sorted(doc_types)}, expected {sorted(snap['allowedReferenceDocTypes'])}"
            )

    cutoffs_schema_path = schemas_dir / "grade-cutoffs.schema.json"
    if not cutoffs_schema_path.is_file():
        errors.append(f"Missing schema: {cutoffs_schema_path}")
    else:
        cs = _load_json(cutoffs_schema_path)
        sv_const = cs.get("properties", {}).get("schemaVersion", {}).get("const")
        if sv_const != snap["expectedGradeCutoffsSchemaVersion"]:
            errors.append(
                f"grade-cutoffs.schema.json properties.schemaVersion.const mismatch: "
                f"got {sv_const}, expected {snap['expectedGradeCutoffsSchemaVersion']}"
            )

    manifest_path = repo_root / "manifest.json"
    if manifest_path.is_file():
        manifest = _load_json(manifest_path)
        min_ver = manifest.get("minAppSchemaVersion")
        if not isinstance(min_ver, int) or isinstance(min_ver, bool) or min_ver < snap["minAppSchemaVersion"]:
            errors.append(
                f"manifest.json minAppSchemaVersion={min_ver!r} must be >= {snap['minAppSchemaVersion']}"
            )

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="生成或檢查 CAP-exam 跨倉庫契約快照。")
    parser.add_argument(
        "--exam-packages-root",
        type=Path,
        default=DEFAULT_EXAM_PACKAGES_ROOT,
        help="R:/exam-packages 根目錄（僅生成模式使用）",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=DEFAULT_SNAPSHOT_PATH,
        help="contract_snapshot.json 輸出或讀取路徑",
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=DEFAULT_REPO_ROOT,
        help="CAP-exam 倉庫根目錄（--check 模式使用）",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="以既有 contract_snapshot.json 檢查 schemas 與 manifest.json 是否零漂移",
    )
    args = parser.parse_args()

    if args.check:
        errors = check_snapshot(args.root.resolve(), args.out.resolve())
        if errors:
            for err in errors:
                print(f"CONTRACT DRIFT: {err}", file=sys.stderr)
            return 1
        print("CONTRACT_SNAPSHOT_OK")
        return 0

    snapshot = generate_snapshot(args.exam_packages_root.resolve())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8", newline="\n") as f:
        json.dump(snapshot, f, ensure_ascii=False, indent=2, sort_keys=True)
        f.write("\n")
    print(f"Generated contract snapshot: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

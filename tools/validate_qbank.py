from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import jsonschema
from PIL import Image

from build_blueprints import BLUEPRINT_SPECS, EXPECTED_CURRICULUM_ERA
from build_subjects import compute_subjects_summary
from extract_cap import parse_cap_answer_pdf

SUBJECT_SLUG_RE = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$")
EXPECTED_OPTION_ORDER = ["A", "B", "C", "D"]
MAX_JSON_BYTES = 10 * 1024 * 1024
MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_REFERENCE_IMAGE_BYTES = 512000
MAX_AUDIO_BYTES = 2 * 1024 * 1024
MAX_PAYLOAD_ITEM_LENGTH = 500
MAX_RUBRIC_DESCRIPTION_LENGTH = 1000
MIN_APP_SCHEMA_VERSION = 11

CI_ONLY_DIRS = {"data/curriculum-index", "data/answer-keys", "data/papers", "data/ai-batches"}
ALLOWED_SUBJECT_KINDS = {"question_bank", "reference"}
ALLOWED_CURRICULUM_GENERATIONS = {"99", "108", "116"}
ALLOWED_AUDIO_SOURCES = {"official", "synthetic"}
ALLOWED_SCORING_MODES = {"exactMatch", "rubricLevels"}
ALLOWED_QUESTION_SOURCES = {"official", "ai_generated"}
MAX_SUSPICIOUS_RATE = 0.25

SAFE_REL_PATH_RE = re.compile(
    r"^(?:(data|assets)/[a-z0-9\-_/]+\.(json|webp|md|m4a)|cap-audio-[a-z0-9.\-_]+/audio-(?:official|synthetic)-[a-z0-9\-_]+\.m4a)$"
)
AUDIO_PATH_RE = re.compile(
    r"^assets/audio/([a-z][a-z0-9]*(?:-[a-z0-9]+)*)/(\d{3})/([a-z0-9\-_]+)\.m4a$"
)
SYNTHETIC_AUDIO_PATH_RE = re.compile(
    r"^assets/audio-synthetic/([a-z][a-z0-9]*(?:-[a-z0-9]+)*)/(\d{3})/([a-z0-9\-_]+)\.m4a$"
)
RELEASE_AUDIO_PATH_RE = re.compile(
    r"^(cap-audio-([a-z0-9.\-_]+))/audio-(official|synthetic)-([a-z][a-z0-9]*(?:-[a-z0-9]+)*?)-(\d{3})-([a-z0-9\-_]+)\.m4a$"
)
ALLOWED_PAPER_PDF_RE = re.compile(
    r"^data/papers/[a-z0-9\-]+/\d{3}/[a-z0-9\-]+-(?:paper|listening-paper)\.pdf$"
)
FORBIDDEN_AUDIO_OR_ZIP_RE = re.compile(
    r"\.(mp3|wav|m4a|aac|ogg|wma|flac|zip)$", re.I
)
GRADE_CUTOFFS_FILE_RE = re.compile(r"^data/grade-cutoffs/([a-z0-9\-]+)/(\d{3})\.json$")
LISTENING_AVAILABILITY_PATH = "data/listening/availability.json"
REQUIRED_AVAILABILITY_YEARS = {109, 111, 112, 113, 114, 115}

MANUAL_INDEX_PATH = "data/manual/index.json"
MANUAL_CHAPTER_RE = re.compile(r"^data/manual/[a-z0-9\-]+\.md$")
MANUAL_FILENAME_RE = re.compile(r"^[a-z0-9\-]+\.md$")
MANUAL_ID_RE = re.compile(r"^[a-z0-9\-]+$")
ROUTE_SCHEME_RE = re.compile(r"route://", re.IGNORECASE)
SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
QUESTION_ID_RE = re.compile(
    r"^(?!ai-)([a-z][a-z0-9]*(?:-[a-z0-9]+)*)-(\d{3})-(\d+)(?:-s(\d+))?$"
)
QUESTION_ID_V2_RE = re.compile(
    r"^(?!ai-)([a-z][a-z0-9]*(?:-[a-z0-9]+)*)-(\d{3})-(nc(\d+)-)?(\d+)(?:-s(\d+))?$"
)
AI_QUESTION_ID_RE = re.compile(
    r"^ai-([a-z][a-z0-9]*(?:-[a-z0-9]+)*)-([a-z0-9]+)-(\d+)$"
)
GROUP_ID_RE = re.compile(r"^([a-z][a-z0-9]*(?:-[a-z0-9]+)*)-(\d{3})-g(\d+)$")

OFFICIAL_SOURCE_URL_RE = re.compile(
    r"^https?://([a-z0-9-]+\.)*(cap\.rcpet\.edu\.tw|rcpet\.edu\.tw|naer\.edu\.tw|k12ea\.gov\.tw|www\.edu\.tw)(/|$)",
    re.I,
)
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
EXTERNAL_IMAGE_LINK_RE = re.compile(
    r"!\[[^\]]*\]\(\s*https?://|<img\b[^>]*src\s*=\s*['\"]?https?://",
    re.IGNORECASE,
)
BLUEPRINT_FILE_RE = re.compile(r"^data/blueprints/([a-z0-9\-]+)/(\d{3})\.json$")
BLUEPRINT_QUESTION_TYPES = {
    "single_choice",
    "multiple_choice",
    "fill_blank",
    "reorder",
    "translate",
    "writing",
    "free_response",
}
WRITING_ESSAY_HARD_MAX_CHARS = 2000
WRITING_TOPIC_KINDS = {"guided", "info_integration"}
WRITING_ALLOWED_SOURCES = {"official"}
WRITING_COPYRIGHT_NOTE = "版權歸原作者／心測中心，僅供個人備考參考"
CAP_FREE_CREDIT_KEYWORD = "一律給分"


def _is_strict_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def parse_audio_path(rel_path: str) -> dict[str, Any] | None:
    if (
        not rel_path
        or rel_path.startswith("/")
        or "\\" in rel_path
        or ".." in rel_path
    ):
        return None
    m_off = AUDIO_PATH_RE.match(rel_path)
    if m_off:
        return {
            "subject": m_off.group(1),
            "year": int(m_off.group(2)),
            "fileId": m_off.group(3),
            "source": "official",
            "releaseTag": None,
        }
    m_syn = SYNTHETIC_AUDIO_PATH_RE.match(rel_path)
    if m_syn:
        return {
            "subject": m_syn.group(1),
            "year": int(m_syn.group(2)),
            "fileId": m_syn.group(3),
            "source": "synthetic",
            "releaseTag": None,
        }
    m_rel = RELEASE_AUDIO_PATH_RE.match(rel_path)
    if m_rel:
        release_tag = m_rel.group(1)
        tag_suffix = m_rel.group(2)
        source = m_rel.group(3)
        if (tag_suffix == "synthetic" or tag_suffix.startswith("synthetic-")) and source != "synthetic":
            return None
        return {
            "subject": m_rel.group(4),
            "year": int(m_rel.group(5)),
            "fileId": m_rel.group(6),
            "source": source,
            "releaseTag": release_tag,
        }
    return None


def validate_safe_path(rel_path: str, errors: list[str], context: str) -> None:
    if (
        not rel_path
        or rel_path.startswith("/")
        or "\\" in rel_path
        or ".." in rel_path
        or not SAFE_REL_PATH_RE.match(rel_path)
    ):
        errors.append(f"[{context}] 非法相對路徑：{rel_path}")


def validate_redline_paths(rel_paths: list[str]) -> list[str]:
    violations: list[str] = []
    for rel in rel_paths:
        if FORBIDDEN_AUDIO_OR_ZIP_RE.search(rel):
            violations.append(f"[redline] 禁止入倉音檔或壓縮檔：{rel}")
        elif rel.lower().endswith(".pdf") and not ALLOWED_PAPER_PDF_RE.match(rel):
            violations.append(f"[redline] 禁止入倉非白名單 PDF：{rel}")
    return violations


def check_no_double_dollar(value: Any, field_path: str, errors: list[str]) -> None:
    if isinstance(value, str):
        if "$$" in value:
            errors.append(f"[{field_path}] 不可包含 $$ 定界符，請改用 \\(...\\)")
    elif isinstance(value, list):
        for idx, item in enumerate(value):
            check_no_double_dollar(item, f"{field_path}[{idx}]", errors)
    elif isinstance(value, dict):
        for k, v in value.items():
            check_no_double_dollar(v, f"{field_path}.{k}", errors)


def _validate_http_url(url: Any, context: str, errors: list[str], *, require_official: bool = True) -> None:
    if not isinstance(url, str) or not url.strip():
        errors.append(f"[{context}] sourceUrl 缺失或空白")
        return
    parsed = urlparse(url)
    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
        errors.append(f"[{context}] sourceUrl 必須為合法 http/https URL：{url}")
        return
    if require_official and not OFFICIAL_SOURCE_URL_RE.match(url):
        errors.append(
            f"[{context}] sourceUrl 非官方來源網域：{url}"
        )


def _validate_iso_calendar_date(date_str: Any, context: str, errors: list[str]) -> None:
    if not isinstance(date_str, str) or not ISO_DATE_RE.match(date_str):
        errors.append(f"[{context}] retrievedAt 須為 ISO 日期（YYYY-MM-DD）：{date_str}")
        return
    try:
        datetime.date.fromisoformat(date_str)
    except ValueError:
        errors.append(f"[{context}] retrievedAt 非合法曆法日期：{date_str}")


def validate_image_ref(
    img: dict[str, Any],
    repo_root: Path,
    context: str,
    errors: list[str],
    *,
    max_bytes: int | None = None,
    require_webp_format: bool = False,
) -> None:
    rel_path = img.get("path", "")
    validate_safe_path(rel_path, errors, context)
    if not rel_path.endswith(".webp"):
        errors.append(f"[{context}] 圖片路徑必須為 .webp：{rel_path}")
        return

    role = img.get("role")
    if role == "option" and img.get("optionKey") not in EXPECTED_OPTION_ORDER:
        errors.append(f"[{context}] role=option 必須指定合法 optionKey (A/B/C/D)")

    disk_path = (repo_root / rel_path).resolve()
    if repo_root.resolve() not in disk_path.parents or not disk_path.is_file():
        errors.append(f"[{context}] 圖片檔案不存在：{rel_path}")
        return

    raw = disk_path.read_bytes()
    if max_bytes is not None and len(raw) > max_bytes:
        errors.append(
            f"[{context}] 圖片檔案超過上限 {max_bytes} bytes：{rel_path} ({len(raw)} bytes)"
        )
    if "bytes" in img and img.get("bytes") != len(raw):
        errors.append(
            f"[{context}] 圖片 bytes 不符：{rel_path} (declared={img.get('bytes')}, actual={len(raw)})"
        )
    actual_sha = hashlib.sha256(raw).hexdigest()
    expected_sha = img.get("sha256", "")
    if not SHA256_RE.match(expected_sha) or actual_sha != expected_sha:
        errors.append(
            f"[{context}] 圖片 SHA-256 不符：{rel_path} (expected={expected_sha}, actual={actual_sha})"
        )

    try:
        with Image.open(disk_path) as im:
            actual_w, actual_h = im.size
            actual_format = im.format
    except Exception as exc:
        errors.append(f"[{context}] 無法開啟圖片 {rel_path}：{exc}")
        return

    if require_webp_format and actual_format != "WEBP":
        errors.append(
            f"[{context}] 圖片實際格式非 WEBP：{rel_path} (actual={actual_format})"
        )
    if actual_w != img.get("width") or actual_h != img.get("height"):
        errors.append(
            f"[{context}] 圖片尺寸不符：{rel_path} "
            f"(declared={img.get('width')}x{img.get('height')}, actual={actual_w}x{actual_h})"
        )


def validate_manifest_and_files(
    repo_root: Path,
    manifest_schema: dict[str, Any],
    known_subjects: set[str],
    *,
    strict: bool,
    errors: list[str],
    audio_staging_dir: Path | None = None,
) -> dict[str, Any] | None:
    manifest_path = repo_root / "manifest.json"
    if not manifest_path.exists():
        if strict:
            errors.append("[manifest.json] 缺少根目錄 manifest.json")
        return None

    manifest = load_json(manifest_path)
    validator = jsonschema.Draft7Validator(manifest_schema)
    for err in sorted(validator.iter_errors(manifest), key=lambda e: list(e.path)):
        errors.append(f"[manifest.json] Schema 錯誤 ({'/'.join(map(str, err.path))}): {err.message}")

    min_app_ver = manifest.get("minAppSchemaVersion")
    if not _is_strict_int(min_app_ver) or min_app_ver < MIN_APP_SCHEMA_VERSION:
        errors.append(
            f"[manifest.json] minAppSchemaVersion 必須為 >= {MIN_APP_SCHEMA_VERSION} 之整數（目前：{min_app_ver!r}）"
        )

    seen_slugs: set[str] = set()
    for subj in manifest.get("subjects", []):
        slug = subj.get("slug")
        if known_subjects and slug not in known_subjects:
            errors.append(f"[manifest.json] 科目 {slug} 未登錄於 data/subjects.json")
        if slug in seen_slugs:
            errors.append(f"[manifest.json] 重複科目代碼：{slug}")
        seen_slugs.add(slug)

    files_map: dict[str, Any] = manifest.get("files", {})
    if "data/subjects.json" not in files_map:
        errors.append("[manifest.json] files 缺少必要項目 data/subjects.json")

    for rel_path, entry in files_map.items():
        validate_safe_path(rel_path, errors, f"manifest.files[{rel_path}]")
        if any(rel_path == d or rel_path.startswith(d + "/") for d in CI_ONLY_DIRS):
            errors.append(
                f"[manifest.files[{rel_path}]] CI-only 目錄不可收錄於 manifest.json"
            )
        if rel_path.lower().endswith(".zip") or rel_path.lower().endswith(".pdf"):
            errors.append(f"[manifest.files[{rel_path}]] 紅線禁止收錄 .zip 或 .pdf")
        kind = entry.get("kind")
        if kind != "audio" and FORBIDDEN_AUDIO_OR_ZIP_RE.search(rel_path):
            errors.append(f"[manifest.files[{rel_path}]] 非 audio 類型不可使用音檔副檔名")

        entry_subject = entry.get("subject")
        if entry_subject is not None and known_subjects and entry_subject not in known_subjects:
            errors.append(
                f"[manifest.files[{rel_path}]] 科目 {entry_subject} 未登錄於 data/subjects.json"
            )

        if kind == "image":
            if not rel_path.endswith(".webp"):
                errors.append(f"[manifest.files[{rel_path}]] image 類型必須為 .webp")
        elif kind == "audio":
            parsed_audio = parse_audio_path(rel_path)
            if parsed_audio is None:
                errors.append(
                    f"[manifest.files[{rel_path}]] audio 路徑格式不合法（須符合 legacy/synthetic 或平坦兩段 Release 規則）"
                )
            else:
                if entry.get("subject") != parsed_audio["subject"]:
                    errors.append(
                        f"[manifest.files[{rel_path}]] audio subject ({entry.get('subject')}) 與路徑 ({parsed_audio['subject']}) 不符"
                    )
                if entry.get("year") != parsed_audio["year"]:
                    errors.append(
                        f"[manifest.files[{rel_path}]] audio year ({entry.get('year')}) 與路徑 ({parsed_audio['year']}) 不符"
                    )
            entry_source = entry.get("source")
            if entry_source not in ALLOWED_AUDIO_SOURCES:
                errors.append(
                    f"[manifest.files[{rel_path}]] audio source 必須為 official/synthetic（目前：{entry_source!r}）"
                )
            elif parsed_audio is not None and parsed_audio["source"] != entry_source:
                errors.append(
                    f"[manifest.files[{rel_path}]] audio source ({entry_source}) 與路徑前綴 ({parsed_audio['source']}) 不一致"
                )
            entry_bytes = entry.get("bytes")
            if not _is_strict_int(entry_bytes) or entry_bytes <= 0 or entry_bytes > MAX_AUDIO_BYTES:
                errors.append(
                    f"[manifest.files[{rel_path}]] audio bytes 須介於 1..{MAX_AUDIO_BYTES}"
                )
            if not isinstance(entry.get("sha256"), str) or not SHA256_RE.match(entry["sha256"]):
                errors.append(
                    f"[manifest.files[{rel_path}]] audio sha256 格式不合法"
                )
            if audio_staging_dir is not None:
                staging_root = audio_staging_dir.resolve()
                cand_rel = (staging_root / rel_path).resolve()
                cand_flat = (staging_root / Path(rel_path).name).resolve()
                staging_file: Path | None = None
                if staging_root in cand_rel.parents and cand_rel.is_file():
                    staging_file = cand_rel
                elif staging_root in cand_flat.parents and cand_flat.is_file():
                    staging_file = cand_flat
                if staging_file is None:
                    errors.append(
                        f"[manifest.files[{rel_path}]] staging 目錄缺少實體音檔"
                    )
                else:
                    raw = staging_file.read_bytes()
                    if len(raw) <= 0 or len(raw) > MAX_AUDIO_BYTES:
                        errors.append(
                            f"[manifest.files[{rel_path}]] staging 音檔大小超出限制：{len(raw)} bytes"
                        )
                    if len(raw) != entry_bytes:
                        errors.append(
                            f"[manifest.files[{rel_path}]] staging 音檔 bytes 不符 (manifest={entry_bytes}, actual={len(raw)})"
                        )
                    actual_sha = hashlib.sha256(raw).hexdigest()
                    if actual_sha != entry.get("sha256"):
                        errors.append(
                            f"[manifest.files[{rel_path}]] staging 音檔 sha256 不符 (manifest={entry.get('sha256')}, actual={actual_sha})"
                        )
            continue
        elif kind == "grade_cutoffs":
            m_co = GRADE_CUTOFFS_FILE_RE.match(rel_path)
            if not m_co:
                errors.append(
                    f"[manifest.files[{rel_path}]] grade_cutoffs 路徑必須符合 data/grade-cutoffs/{{subject}}/{{year}}.json"
                )
            elif entry.get("subject") != m_co.group(1) or entry.get("year") != int(m_co.group(2)):
                errors.append(
                    f"[manifest.files[{rel_path}]] grade_cutoffs subject/year 與路徑不符"
                )
        elif kind == "manual":
            if rel_path != MANUAL_INDEX_PATH and not MANUAL_CHAPTER_RE.match(rel_path):
                errors.append(
                    f"[manifest.files[{rel_path}]] manual 類型僅允許 {MANUAL_INDEX_PATH} 或 data/manual/[a-z0-9\\-]+.md"
                )
        elif rel_path.endswith(".md"):
            errors.append(
                f"[manifest.files[{rel_path}]] .md 檔案僅允許位於 data/manual/ 且 kind 為 manual"
            )
        elif not rel_path.endswith(".json"):
            errors.append(f"[manifest.files[{rel_path}]] {kind} 類型必須為 .json")

        if kind == "blueprint":
            if not BLUEPRINT_FILE_RE.match(rel_path):
                errors.append(
                    f"[manifest.files[{rel_path}]] blueprint 路徑必須符合 data/blueprints/{{subject}}/{{year}}.json"
                )
            if not entry.get("subject") or not _is_strict_int(entry.get("year")):
                errors.append(
                    f"[manifest.files[{rel_path}]] blueprint 項目必須包含 subject 與整數 year"
                )

        disk_path = (repo_root / rel_path).resolve()
        if repo_root.resolve() not in disk_path.parents or not disk_path.is_file():
            errors.append(f"[manifest.files[{rel_path}]] 宣告檔案不存在於磁碟")
            continue

        raw = disk_path.read_bytes()
        if kind == "image":
            max_bytes = MAX_IMAGE_BYTES
        elif kind == "audio":
            max_bytes = MAX_AUDIO_BYTES
        else:
            max_bytes = MAX_JSON_BYTES
        if len(raw) <= 0 or len(raw) > max_bytes:
            errors.append(f"[manifest.files[{rel_path}]] 檔案大小超出限制：{len(raw)} bytes")
        if len(raw) != entry.get("bytes"):
            errors.append(
                f"[manifest.files[{rel_path}]] bytes 不符 (manifest={entry.get('bytes')}, actual={len(raw)})"
            )
        actual_sha = hashlib.sha256(raw).hexdigest()
        if actual_sha != entry.get("sha256"):
            errors.append(
                f"[manifest.files[{rel_path}]] sha256 不符 (manifest={entry.get('sha256')}, actual={actual_sha})"
            )

    if strict:
        has_manual_in_manifest = any(
            isinstance(v, dict) and v.get("kind") == "manual"
            for v in files_map.values()
        )
        all_disk_rels: list[str] = []
        disk_files: set[str] = set()
        for folder in ("data", "assets"):
            base = repo_root / folder
            if base.exists():
                for p in base.rglob("*"):
                    if p.is_file():
                        rel = p.relative_to(repo_root).as_posix()
                        all_disk_rels.append(rel)
                        if any(rel == d or rel.startswith(d + "/") for d in CI_ONLY_DIRS):
                            continue
                        if not has_manual_in_manifest and rel.startswith("data/manual/"):
                            continue
                        disk_files.add(rel)
        errors.extend(validate_redline_paths(sorted(all_disk_rels)))
        unlisted = sorted(disk_files - set(files_map.keys()))
        for rel in unlisted:
            errors.append(f"[manifest.json] 磁碟存在未收錄於 manifest.files 之檔案：{rel}")

    return manifest


def validate_manual_index(
    repo_root: Path,
    manifest_files: dict[str, Any],
    errors: list[str],
) -> None:
    has_manual_in_manifest = any(
        isinstance(v, dict) and v.get("kind") == "manual"
        for v in manifest_files.values()
    )
    index_path = repo_root / MANUAL_INDEX_PATH
    if not index_path.exists():
        if has_manual_in_manifest:
            errors.append(f"[{MANUAL_INDEX_PATH}] manifest 已收錄 manual 條目但缺少索引檔")
        return
    if has_manual_in_manifest and MANUAL_INDEX_PATH not in manifest_files:
        errors.append(f"[{MANUAL_INDEX_PATH}] manifest.files 缺少 {MANUAL_INDEX_PATH}")

    try:
        doc = load_json(index_path)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        errors.append(f"[{MANUAL_INDEX_PATH}] 無法解析 JSON：{exc}")
        return

    if not isinstance(doc, dict) or not _is_strict_int(doc.get("schemaVersion")) or doc.get("schemaVersion") != 1:
        errors.append(f"[{MANUAL_INDEX_PATH}] 不支援的 schemaVersion")
        return

    chapters = doc.get("chapters")
    if not isinstance(chapters, list) or len(chapters) == 0:
        errors.append(f"[{MANUAL_INDEX_PATH}] chapters 必須為非空陣列")
        return

    resolved_root = repo_root.resolve()
    seen_ids: set[str] = set()
    seen_orders: set[int] = set()
    seen_files: set[str] = set()

    for idx, chapter in enumerate(chapters):
        ctx = f"{MANUAL_INDEX_PATH}.chapters[{idx}]"
        if not isinstance(chapter, dict):
            errors.append(f"[{ctx}] 章節項目必須為物件")
            continue
        chapter_id = chapter.get("id")
        if not isinstance(chapter_id, str) or not MANUAL_ID_RE.match(chapter_id) or chapter_id in seen_ids:
            errors.append(f"[{ctx}] 不合法或重複的 id：{chapter_id!r}")
        else:
            seen_ids.add(chapter_id)
        if not isinstance(chapter.get("titleZh"), str) or not chapter["titleZh"].strip():
            errors.append(f"[{ctx}] 缺少非空字串欄位 titleZh")
        order = chapter.get("order")
        if not _is_strict_int(order) or order < 1 or order in seen_orders:
            errors.append(f"[{ctx}] order 必須為不重複正整數：{order!r}")
        else:
            seen_orders.add(order)
        file_name = chapter.get("file")
        if (
            not isinstance(file_name, str)
            or "/" in file_name
            or "\\" in file_name
            or ".." in file_name
            or not MANUAL_FILENAME_RE.match(file_name)
            or file_name in seen_files
        ):
            errors.append(f"[{ctx}] file 必須為不重複純檔名：{file_name!r}")
            continue
        seen_files.add(file_name)
        rel_file = f"data/manual/{file_name}"
        disk_path = (repo_root / rel_file).resolve()
        if resolved_root not in disk_path.parents or not disk_path.is_file():
            errors.append(f"[{ctx}] 章節檔不存在於磁碟：{rel_file}")
            continue
        content = disk_path.read_text(encoding="utf-8")
        if "$$" in content:
            errors.append(f"[{ctx}] {rel_file} 不可包含 $$ 定界符")
        if EXTERNAL_IMAGE_LINK_RE.search(content):
            errors.append(f"[{ctx}] {rel_file} 不可包含外部圖片連結")
        if ROUTE_SCHEME_RE.search(content):
            errors.append(f"[{ctx}] {rel_file} 不可包含 route:// 連結")


def validate_subjects_file(
    repo_root: Path, *, strict: bool, errors: list[str]
) -> set[str]:
    subjects_path = repo_root / "data" / "subjects.json"
    if not subjects_path.exists():
        if strict:
            errors.append("[data/subjects.json] 缺少必要索引 data/subjects.json")
        return set()

    doc = load_json(subjects_path)
    if doc.get("schemaVersion") != 1:
        errors.append(f"[data/subjects.json] 不支援的 schemaVersion：{doc.get('schemaVersion')}")
    subjects = doc.get("subjects")
    if not isinstance(subjects, list) or len(subjects) == 0:
        errors.append("[data/subjects.json] subjects 不可為空")
        return set()

    seen: set[str] = set()
    for idx, subj in enumerate(subjects):
        slug = subj.get("slug")
        if not isinstance(slug, str) or not SUBJECT_SLUG_RE.match(slug):
            errors.append(f"[data/subjects.json] subjects[{idx}] 不合法科目代碼：{slug}")
        elif slug in seen:
            errors.append(f"[data/subjects.json] 重複科目代碼：{slug}")
        else:
            seen.add(slug)
        for req_key in ("nameZh", "shortNameZh", "tcteCode"):
            val = subj.get(req_key, "")
            if not isinstance(val, str) or not val.strip():
                errors.append(f"[data/subjects.json] {slug} 缺少非空欄位 {req_key}")
        if "kind" in subj:
            kind = subj.get("kind")
            if not isinstance(kind, str) or kind not in ALLOWED_SUBJECT_KINDS:
                errors.append(
                    f"[data/subjects.json] {slug} 不合法的 kind：{kind!r}"
                )
    return seen


def load_subjects_by_slug(repo_root: Path) -> dict[str, dict[str, Any]]:
    subjects_path = repo_root / "data" / "subjects.json"
    if not subjects_path.exists():
        return {}
    doc = load_json(subjects_path)
    result: dict[str, dict[str, Any]] = {}
    for subj in doc.get("subjects", []):
        slug = subj.get("slug")
        if isinstance(slug, str) and slug:
            result[slug] = subj
    return result


def validate_subjects_vs_questions(repo_root: Path, errors: list[str]) -> None:
    subjects_path = repo_root / "data" / "subjects.json"
    if not subjects_path.exists():
        return
    q_root = repo_root / "data" / "questions"
    if not q_root.exists() or not any(q_root.rglob("*.json")):
        return

    doc = load_json(subjects_path)
    actual = compute_subjects_summary(repo_root)
    for subj in doc.get("subjects", []):
        slug = subj.get("slug")
        derived = actual.get(slug, {"availableYears": [], "questionCount": 0})
        declared_years = sorted(subj.get("availableYears", []) or [])
        if declared_years != derived["availableYears"]:
            errors.append(
                f"[data/subjects.json] {slug} availableYears 宣告 {declared_years} 與實際 {derived['availableYears']} 不符"
            )
        declared_count = subj.get("questionCount")
        if declared_count != derived["questionCount"]:
            errors.append(
                f"[data/subjects.json] {slug} questionCount 宣告 {declared_count} 與實際 {derived['questionCount']} 不符"
            )


def _validate_band_sequence(bands: Any, context: str, errors: list[str]) -> None:
    if not isinstance(bands, list) or len(bands) == 0:
        errors.append(f"[{context}] 區間陣列不可為空")
        return
    prev_min: int | None = None
    for idx, band in enumerate(bands):
        b_ctx = f"{context}[{idx}]"
        if not isinstance(band, dict):
            errors.append(f"[{b_ctx}] 區間項目必須為物件")
            continue
        mark = band.get("mark")
        if not isinstance(mark, str) or not mark.strip():
            errors.append(f"[{b_ctx}] mark 必須為非空字串")
        lo = band.get("minCorrect")
        hi = band.get("maxCorrect")
        if not _is_strict_int(lo) or lo < 0:
            errors.append(f"[{b_ctx}] minCorrect 必須為非負整數（不可為 bool）：{lo!r}")
            continue
        if not _is_strict_int(hi) or hi < 0:
            errors.append(f"[{b_ctx}] maxCorrect 必須為非負整數（不可為 bool）：{hi!r}")
            continue
        if lo > hi:
            errors.append(f"[{b_ctx}] minCorrect ({lo}) 不可大於 maxCorrect ({hi})")
        if prev_min is not None and hi + 1 != prev_min:
            errors.append(
                f"[{b_ctx}] 區間必須遞減且連續無縫隙／無重疊：前段 min={prev_min}，本段 max={hi}"
            )
        prev_min = lo
    if prev_min is not None and prev_min != 0:
        errors.append(f"[{context}] 最末段 minCorrect 必須為 0（目前：{prev_min}）")


def validate_grade_cutoffs(
    repo_root: Path,
    cutoffs_schema: dict[str, Any],
    known_subjects: set[str],
    manifest_files: dict[str, Any],
    errors: list[str],
) -> None:
    cutoffs_root = repo_root / "data" / "grade-cutoffs"
    if not cutoffs_root.exists():
        return
    validator = jsonschema.Draft7Validator(cutoffs_schema)
    for path in sorted(cutoffs_root.rglob("*.json")):
        rel = path.relative_to(repo_root).as_posix()
        m = GRADE_CUTOFFS_FILE_RE.match(rel)
        if not m:
            errors.append(f"[{rel}] 路徑必須符合 data/grade-cutoffs/{{subject}}/{{year}}.json")
            continue
        path_subject = m.group(1)
        path_year = int(m.group(2))
        doc = load_json(path)
        for err in sorted(validator.iter_errors(doc), key=lambda e: list(e.path)):
            errors.append(f"[{rel}] Schema 錯誤 ({'/'.join(map(str, err.path))}): {err.message}")
        if not isinstance(doc, dict):
            continue
        if doc.get("subject") != path_subject:
            errors.append(f"[{rel}] subject ({doc.get('subject')}) 與路徑 ({path_subject}) 不符")
        if known_subjects and path_subject not in known_subjects:
            errors.append(f"[{rel}] 科目 {path_subject} 未登錄於 data/subjects.json")
        if not _is_strict_int(doc.get("year")) or doc.get("year") != path_year:
            errors.append(f"[{rel}] year ({doc.get('year')}) 與路徑 ({path_year}) 不符")
        if rel in manifest_files:
            mf = manifest_files[rel]
            if mf.get("subject") != path_subject or mf.get("year") != path_year:
                errors.append(f"[{rel}] manifest 條目 subject/year 與檔案不符")
        _validate_band_sequence(doc.get("bands"), f"{rel}#bands", errors)
        if "subLevels" in doc and doc.get("subLevels") is not None:
            _validate_band_sequence(doc.get("subLevels"), f"{rel}#subLevels", errors)
        validate_provenance(doc, rel, errors)


def validate_listening_availability(
    repo_root: Path,
    reference_schema: dict[str, Any],
    errors: list[str],
) -> None:
    avail_path = repo_root / LISTENING_AVAILABILITY_PATH
    if not avail_path.exists():
        return
    rel = LISTENING_AVAILABILITY_PATH
    doc = load_json(avail_path)
    validator = jsonschema.Draft7Validator(reference_schema)
    for err in sorted(validator.iter_errors(doc), key=lambda e: list(e.path)):
        errors.append(f"[{rel}] Schema 錯誤 ({'/'.join(map(str, err.path))}): {err.message}")
    if not isinstance(doc, dict):
        return
    if doc.get("docType") != "index":
        errors.append(f"[{rel}] docType 必須為 'index'")
    if doc.get("subject") != "english":
        errors.append(f"[{rel}] subject 必須為 'english'")
    validate_provenance(doc, rel, errors)

    entries = doc.get("availability")
    if not isinstance(entries, list):
        errors.append(f"[{rel}] 缺少 availability 陣列")
        return

    seen_years: set[int] = set()
    for idx, entry in enumerate(entries):
        ctx = f"{rel}#availability[{idx}]"
        if not isinstance(entry, dict):
            errors.append(f"[{ctx}] 項目必須為物件")
            continue
        year = entry.get("year")
        if not _is_strict_int(year):
            errors.append(f"[{ctx}] year 必須為整數（不可為 bool）：{year!r}")
            continue
        if year in seen_years:
            errors.append(f"[{ctx}] 年度重複：{year}")
        seen_years.add(year)
        has_audio = entry.get("hasOfficialAudio")
        if has_audio is not None and not isinstance(has_audio, bool):
            errors.append(f"[{ctx}] hasOfficialAudio 必須為 bool 或 null：{has_audio!r}")
        if year == 109 and has_audio is not None:
            errors.append(f"[{ctx}] 109 年因停考英聽，hasOfficialAudio 必須為 null（fail-closed）")
        _validate_http_url(entry.get("officialSourceUrl"), ctx, errors, require_official=True)
        _validate_iso_calendar_date(entry.get("retrievedAt"), ctx, errors)

    missing_years = sorted(REQUIRED_AVAILABILITY_YEARS - seen_years)
    if missing_years:
        errors.append(f"[{rel}] availability 缺少必要年度：{missing_years}")


def validate_reference(
    repo_root: Path,
    subjects_by_slug: dict[str, dict[str, Any]],
    errors: list[str],
    *,
    reference_schema: dict[str, Any] | None = None,
) -> None:
    ref_root = repo_root / "data" / "reference"
    if not ref_root.exists():
        return
    if reference_schema is None:
        reference_schema = load_json(Path(__file__).resolve().parent / "schemas" / "reference.schema.json")

    validator = jsonschema.Draft7Validator(reference_schema)
    for subj_dir in sorted(p for p in ref_root.iterdir() if p.is_dir()):
        subject = subj_dir.name
        subj_entry = subjects_by_slug.get(subject)
        if subj_entry is None:
            errors.append(f"[data/reference/{subject}] 科目 {subject} 未登錄於 data/subjects.json")
        for path in sorted(subj_dir.rglob("*.json")):
            rel = path.relative_to(repo_root).as_posix()
            doc = load_json(path)
            for err in sorted(validator.iter_errors(doc), key=lambda e: list(e.path)):
                errors.append(f"[{rel}] Schema 錯誤 ({'/'.join(map(str, err.path))}): {err.message}")
            if not isinstance(doc, dict):
                continue
            check_no_double_dollar(doc, rel, errors)
            validate_provenance(doc, rel, errors, kinds=frozenset({"reference"}))
            if doc.get("subject") != subject:
                errors.append(f"[{rel}] 目錄科目 {subject} 與內容 subject ({doc.get('subject')}) 不符")


def validate_curriculums(
    repo_root: Path,
    curriculum_schema: dict[str, Any],
    known_subjects: set[str],
    errors: list[str],
) -> tuple[
    dict[str, set[str]],
    dict[str, set[str]],
    dict[str, set[str]],
    dict[str, dict[str, Any]],
]:
    chapters_by_subject: dict[str, set[str]] = {}
    kps_by_subject: dict[str, set[str]] = {}
    tcte_codes_by_rel: dict[str, set[str]] = {}
    curriculum_docs: dict[str, dict[str, Any]] = {}
    curr_dir = repo_root / "data" / "curriculum"
    if not curr_dir.exists():
        return chapters_by_subject, kps_by_subject, tcte_codes_by_rel, curriculum_docs

    validator = jsonschema.Draft7Validator(curriculum_schema)
    for path in sorted(curr_dir.glob("*.json")):
        rel = path.relative_to(repo_root).as_posix()
        doc = load_json(path)
        for err in sorted(validator.iter_errors(doc), key=lambda e: list(e.path)):
            errors.append(f"[{rel}] Schema 錯誤 ({'/'.join(map(str, err.path))}): {err.message}")
        check_no_double_dollar(doc, rel, errors)

        subject = doc.get("subject", "")
        if known_subjects and subject not in known_subjects:
            errors.append(f"[{rel}] 科目 {subject} 未登錄於 data/subjects.json")
        if path.stem != subject:
            errors.append(f"[{rel}] 檔名 {path.stem} 與內容 subject ({subject}) 不符")

        ch_ids: set[str] = set()
        kp_ids: set[str] = set()
        curr_codes: set[str] = set()
        for ch in doc.get("chapters", []):
            ch_id = ch.get("id", "")
            if ch_id in ch_ids:
                errors.append(f"[{rel}] 章節 ID 重複：{ch_id}")
            ch_ids.add(ch_id)
            if ch.get("subject", subject) != subject:
                errors.append(f"[{rel}] 章節 {ch_id} 的 subject 與檔案不符")
            for kp in ch.get("knowledgePoints", []):
                kp_id = kp.get("id", "")
                if kp_id in kp_ids:
                    errors.append(f"[{rel}] 知識點 ID 重複：{kp_id}")
                kp_ids.add(kp_id)
                if kp.get("chapterId", ch_id) != ch_id:
                    errors.append(f"[{rel}] 知識點 {kp_id} 的 chapterId 與所屬章節 {ch_id} 不符")
                if kp.get("subject", subject) != subject:
                    errors.append(f"[{rel}] 知識點 {kp_id} 的 subject 與檔案不符")
                curr_codes.update(kp.get("tcteCodes", []) or [])

        chapters_by_subject[subject] = ch_ids
        kps_by_subject[subject] = kp_ids
        tcte_codes_by_rel[rel] = curr_codes
        curriculum_docs[subject] = doc

    return chapters_by_subject, kps_by_subject, tcte_codes_by_rel, curriculum_docs


def _validate_free_response_rubric(q: dict[str, Any], ctx: str, errors: list[str]) -> None:
    if q.get("options"):
        errors.append(f"[{ctx}] free_response 的 options 必須為空陣列")
    sec_num = q.get("sectionNumber")
    if not _is_strict_int(sec_num) or sec_num < 1:
        errors.append(f"[{ctx}] free_response 必須提供 sectionNumber >= 1")
    ans = q.get("answer")
    if not isinstance(ans, str) or not ans.strip():
        errors.append(f"[{ctx}] free_response 必須提供非空 answer")

    payload = q.get("payload")
    if not isinstance(payload, dict):
        errors.append(f"[{ctx}] free_response 缺少 payload 物件")
        return
    if payload.get("scoringMode") != "rubricLevels":
        errors.append(f"[{ctx}] free_response payload.scoringMode 必須為 'rubricLevels'")
    ref_ans = payload.get("referenceAnswer")
    if ref_ans is not None:
        if not isinstance(ref_ans, str) or not ref_ans.strip():
            errors.append(f"[{ctx}] payload.referenceAnswer 必須為非空字串")
        elif len(ref_ans) > MAX_PAYLOAD_ITEM_LENGTH:
            errors.append(
                f"[{ctx}] payload.referenceAnswer 超過 {MAX_PAYLOAD_ITEM_LENGTH} 字元上限"
            )

    rubric = payload.get("rubric")
    if not isinstance(rubric, dict):
        errors.append(f"[{ctx}] free_response payload 缺少 rubric 物件")
        return
    max_level = rubric.get("maxLevel")
    if not _is_strict_int(max_level) or max_level < 1:
        errors.append(f"[{ctx}] rubric.maxLevel 必須為 >= 1 之整數")
        return
    levels = rubric.get("levels")
    if not isinstance(levels, list):
        errors.append(f"[{ctx}] rubric.levels 必須為陣列")
        return
    expected_levels = set(range(max_level + 1))
    seen_levels: set[int] = set()
    for idx, lvl in enumerate(levels):
        l_ctx = f"{ctx}.rubric.levels[{idx}]"
        if not isinstance(lvl, dict):
            errors.append(f"[{l_ctx}] 必須為物件")
            continue
        level_val = lvl.get("level")
        if not _is_strict_int(level_val) or level_val < 0 or level_val > max_level:
            errors.append(f"[{l_ctx}] level 必須為 0..{max_level} 之整數：{level_val!r}")
        elif level_val in seen_levels:
            errors.append(f"[{l_ctx}] rubric.levels 含重複級分：{level_val}")
        else:
            seen_levels.add(level_val)
        desc = lvl.get("descriptionMd")
        if not isinstance(desc, str) or not desc.strip():
            errors.append(f"[{l_ctx}] descriptionMd 必須為非空字串")
        elif len(desc) > MAX_RUBRIC_DESCRIPTION_LENGTH:
            errors.append(f"[{l_ctx}] descriptionMd 超過 {MAX_RUBRIC_DESCRIPTION_LENGTH} 字元上限")
    if seen_levels != expected_levels:
        errors.append(
            f"[{ctx}] rubric.levels 必須恰好覆蓋 0..{max_level}（目前：{sorted(seen_levels)}）"
        )

    axes = rubric.get("axes")
    if axes is not None:
        if not isinstance(axes, list):
            errors.append(f"[{ctx}] rubric.axes 必須為陣列")
        else:
            for idx, axis in enumerate(axes):
                a_ctx = f"{ctx}.rubric.axes[{idx}]"
                if not isinstance(axis, dict):
                    errors.append(f"[{a_ctx}] 必須為物件")
                    continue
                if not isinstance(axis.get("id"), str) or not axis["id"].strip():
                    errors.append(f"[{a_ctx}] id 必須為非空字串")
                label = axis.get("labelMd")
                if not isinstance(label, str) or not label.strip():
                    errors.append(f"[{a_ctx}] labelMd 必須為非空字串")
                elif len(label) > MAX_RUBRIC_DESCRIPTION_LENGTH:
                    errors.append(f"[{a_ctx}] labelMd 超過 {MAX_RUBRIC_DESCRIPTION_LENGTH} 字元上限")


def verify_cap_answers(
    doc: dict[str, Any],
    rel: str,
    pdf_cache: Path,
    *,
    require_cap: bool,
    errors: list[str],
) -> None:
    year = doc.get("year")
    subject = doc.get("subject")
    answer_pdf = pdf_cache / str(year) / f"cap-{year}-answer.pdf"
    if not answer_pdf.exists():
        if require_cap:
            errors.append(f"[{rel}] 找不到 CAP 參考答案 PDF：{answer_pdf}")
        return

    parsed = parse_cap_answer_pdf(answer_pdf, year=year)
    expected_answers = parsed.get(subject, {})
    for q in doc.get("questions", []):
        if q.get("isDeprecated", False):
            continue
        if q.get("type", "single_choice") != "single_choice":
            continue
        q_num = q.get("questionNumber")
        q_id = q.get("id")
        if q_num not in expected_answers:
            errors.append(f"[{rel}] {q_id} 題號 {q_num} 在參考答案 PDF 無對應紀錄")
            continue
        allowed = expected_answers[q_num]
        if q.get("answer") not in allowed:
            errors.append(
                f"[{rel}] {q_id} 答案與 CAP 參考答案不符：JSON={q.get('answer')}, CAP={allowed}"
            )


def validate_questions(
    repo_root: Path,
    questions_schema: dict[str, Any],
    known_subjects: set[str],
    chapters_by_subject: dict[str, set[str]],
    kps_by_subject: dict[str, set[str]],
    pdf_cache: Path,
    *,
    strict: bool,
    require_cap: bool,
    errors: list[str],
) -> tuple[dict[str, set[str]], dict[str, dict[str, Any]]]:
    q_root = repo_root / "data" / "questions"
    tcte_codes_by_rel: dict[str, set[str]] = {}
    questions_by_path: dict[str, dict[str, Any]] = {}
    if not q_root.exists():
        return tcte_codes_by_rel, questions_by_path

    validator = jsonschema.Draft7Validator(questions_schema)
    seen_subject_years: dict[tuple[str, int], str] = {}
    for path in sorted(q_root.rglob("*.json")):
        rel = path.relative_to(repo_root).as_posix()
        doc = load_json(path)
        questions_by_path[rel] = doc
        q_codes: set[str] = set()
        for err in sorted(validator.iter_errors(doc), key=lambda e: list(e.path)):
            errors.append(f"[{rel}] Schema 錯誤 ({'/'.join(map(str, err.path))}): {err.message}")
        check_no_double_dollar(doc, rel, errors)

        subject = doc.get("subject", "")
        if Path(rel).parent.name != subject:
            errors.append(
                f"[{rel}] 檔案目錄 {Path(rel).parent.name} 與內容 subject ({subject}) 不符"
            )
        if known_subjects and subject not in known_subjects:
            errors.append(f"[{rel}] 科目 {subject} 未登錄於 data/subjects.json")
        year = doc.get("year")
        known_chapters = chapters_by_subject.get(subject)
        known_kps = kps_by_subject.get(subject)
        if known_chapters is None:
            errors.append(f"[{rel}] 找不到對應科目課綱 data/curriculum/{subject}.json")

        is_ai = doc.get("source") == "ai_generated"
        file_name = Path(rel).name
        if is_ai and not file_name.startswith("ai-"):
            errors.append(f"[{rel}] source == 'ai_generated' 之檔案名稱必須以 ai- 開頭")
        elif not is_ai and file_name.startswith("ai-"):
            errors.append(f"[{rel}] ai-*.json 檔案之 source 必須為 'ai_generated'")

        if is_ai:
            if not _is_strict_int(year) or year < 900 or year > 999:
                errors.append(f"[{rel}] AI 補充題 year 必須介於 900..999（目前：{year}）")
            if doc.get("groups"):
                errors.append(f"[{rel}] AI 補充題不可包含 groups")
        else:
            if not _is_strict_int(year) or year < 100 or year > 899:
                errors.append(f"[{rel}] 官方試題 year 必須介於 100..899（目前：{year}）")

        if subject and _is_strict_int(year):
            sy_key = (subject, year)
            if sy_key in seen_subject_years:
                errors.append(
                    f"[{rel}] 重複的 (subject, year) 組合 ({subject}, {year})"
                )
            else:
                seen_subject_years[sy_key] = rel

        group_ids: set[str] = set()
        for grp in doc.get("groups", []):
            gid = grp.get("id", "")
            g_match = GROUP_ID_RE.match(gid)
            if not g_match:
                errors.append(f"[{rel}] 題組 ID 格式不合法：{gid}")
            elif g_match.group(1) != subject or int(g_match.group(2)) != year:
                errors.append(f"[{rel}] 題組 {gid} 與檔案 subject/year 不符")
            if gid in group_ids:
                errors.append(f"[{rel}] 題組 ID 重複：{gid}")
            group_ids.add(gid)
            for img in grp.get("images", []):
                validate_image_ref(img, repo_root, f"{rel}#{gid}", errors)

        schema_version = doc.get("schemaVersion", 1)
        id_re = QUESTION_ID_RE if schema_version == 1 else QUESTION_ID_V2_RE
        seen_qids: set[str] = set()
        seen_ai_qnums: set[int] = set()
        nc_numbers_by_section: dict[int, list[int]] = {}

        for q in doc.get("questions", []):
            qid = q.get("id", "")
            if qid in seen_qids:
                errors.append(f"[{rel}] 題目 ID 重複：{qid}")
            seen_qids.add(qid)

            q_subj = q.get("subject", subject)
            q_yr = q.get("year", year)
            q_num = q.get("questionNumber")
            if is_ai:
                q_match = AI_QUESTION_ID_RE.match(qid)
                if not q_match:
                    errors.append(f"[{rel}] AI 題目 ID 格式不合法：{qid}")
                else:
                    if q_subj != subject or q_yr != year:
                        errors.append(f"[{rel}] 題目 {qid} subject/year 與檔案不符")
                    if q_match.group(1) != q_subj:
                        errors.append(f"[{rel}] AI 題目 ID {qid} 科目與 {q_subj} 不符")
                    if int(q_match.group(3)) < 1:
                        errors.append(f"[{rel}] AI 題目 ID {qid} 序號必須 >= 1")
                if _is_strict_int(q_num):
                    if q_num in seen_ai_qnums:
                        errors.append(f"[{rel}] AI 題檔 questionNumber 重複：{q_num}")
                    seen_ai_qnums.add(q_num)
                if q.get("groupId") is not None or q.get("groupOrder") is not None:
                    errors.append(f"[{rel}] AI 題目 {qid} 禁止包含 groupId/groupOrder")
                if q.get("type", "single_choice") != "single_choice":
                    errors.append(f"[{rel}] AI 題目 {qid} 僅允許 single_choice 題型")
                if q.get("images"):
                    errors.append(f"[{rel}] AI 題目 {qid} 禁止包含 images")
            else:
                q_match = id_re.match(qid)
                if not q_match:
                    errors.append(f"[{rel}] 題目 ID 格式不合法：{qid}")
                else:
                    if schema_version == 1:
                        id_number_ok = int(q_match.group(3)) == q_num
                        sub_suffix = q_match.group(4)
                    else:
                        nc_form = q_match.group(3)
                        nc_section = int(q_match.group(4)) if nc_form else None
                        id_number_ok = int(q_match.group(5)) == q_num
                        sub_suffix = q_match.group(6)
                        if nc_form:
                            section_number = q.get("sectionNumber")
                            if section_number is None or nc_section != section_number:
                                errors.append(f"[{rel}] 題目 {qid} nc 大題號與 sectionNumber 不一致")
                            else:
                                nc_numbers_by_section.setdefault(nc_section, []).append(q_num)

                    if q_match.group(1) != q_subj or int(q_match.group(2)) != q_yr or not id_number_ok:
                        errors.append(f"[{rel}] 題目 ID {qid} 與 subject/year/questionNumber 不一致")

                    gid = q.get("groupId")
                    g_order = q.get("groupOrder")
                    if gid is not None:
                        if gid not in group_ids:
                            errors.append(f"[{rel}] 題目 {qid} 引用不存在題組 {gid}")
                        if sub_suffix is None or g_order is None or g_order < 1:
                            errors.append(f"[{rel}] 題組子題 {qid} 必須具備 -s{{n}} 後綴與 groupOrder >= 1")
                    elif sub_suffix is not None:
                        errors.append(f"[{rel}] 非題組單題 {qid} 不可含 -s{{n}} 後綴")

            era = q.get("curriculumEra")
            if era is not None and era not in ALLOWED_CURRICULUM_GENERATIONS:
                errors.append(f"[{rel}] 題目 {qid} curriculumEra 非白名單值：{era!r}")

            ch_id = q.get("chapterId", "")
            if known_chapters is not None and ch_id not in known_chapters:
                errors.append(f"[{rel}] 題目 {qid} 引用孤兒 chapterId：{ch_id}")
            if known_kps is not None:
                for tag in q.get("topicTags", []):
                    if tag not in known_kps:
                        errors.append(f"[{rel}] 題目 {qid} 引用孤兒 topicTag：{tag}")
            q_codes.update(q.get("tcteLearningCodes", []) or [])

            for aud in q.get("audios", []) or []:
                aud_path = aud.get("path", "")
                aud_source = aud.get("source")
                parsed_aud = parse_audio_path(aud_path)
                if parsed_aud is None:
                    errors.append(f"[{rel}] 題目 {qid} audio 路徑格式不合法：{aud_path}")
                else:
                    if parsed_aud["subject"] != q_subj or parsed_aud["year"] != q_yr:
                        errors.append(
                            f"[{rel}] 題目 {qid} audio 路徑科年 ({parsed_aud['subject']}/{parsed_aud['year']}) 與題目 ({q_subj}/{q_yr}) 不符"
                        )
                    if aud_source not in ALLOWED_AUDIO_SOURCES:
                        errors.append(
                            f"[{rel}] 題目 {qid} audio source 無效：{aud_source!r}"
                        )
                    elif parsed_aud["source"] != aud_source:
                        errors.append(
                            f"[{rel}] 題目 {qid} audio source ({aud_source}) 與路徑前綴 ({parsed_aud['source']}) 不一致"
                        )

            q_type = q.get("type", "single_choice")
            options = q.get("options", [])
            if q_type == "single_choice":
                keys = [opt.get("key") for opt in options]
                expected_keys = EXPECTED_OPTION_ORDER[: len(options)]
                if len(options) not in (3, 4):
                    errors.append(
                        f"[{rel}] 題目 {qid} 選項必須為 3 或 4 筆（目前 {len(options)} 筆）"
                    )
                elif keys != expected_keys:
                    errors.append(
                        f"[{rel}] 題目 {qid} 選項順序必須為 {expected_keys}，目前為 {keys}"
                    )
                elif q.get("answer") not in keys:
                    errors.append(
                        f"[{rel}] 題目 {qid} 的 answer ({q.get('answer')}) 不在選項 {keys} 內"
                    )
            elif q_type == "free_response":
                _validate_free_response_rubric(q, f"{rel}#{qid}", errors)
            else:
                payload = q.get("payload")
                if isinstance(payload, dict) and payload.get("scoringMode") == "rubricLevels":
                    errors.append(f"[{rel}] 題型 {q_type} 不允許使用 scoringMode=rubricLevels")

            for opt in options:
                if is_ai and opt.get("images"):
                    errors.append(f"[{rel}] AI 題目 {qid} 選項 {opt.get('key')} 禁止包含 images")
                for img in opt.get("images", []):
                    validate_image_ref(img, repo_root, f"{rel}#{qid}.option({opt.get('key')})", errors)
            for img in q.get("images", []):
                validate_image_ref(img, repo_root, f"{rel}#{qid}", errors)

        for sec_num, nums in sorted(nc_numbers_by_section.items()):
            if sorted(nums) != list(range(1, len(nums) + 1)):
                errors.append(
                    f"[{rel}] 非選題大題 {sec_num} 子號不連續（須 1-based 連續）：{sorted(nums)}"
                )

        tcte_codes_by_rel[rel] = q_codes

        if strict and not is_ai:
            verify_cap_answers(doc, rel, pdf_cache, require_cap=require_cap, errors=errors)

    return tcte_codes_by_rel, questions_by_path


def validate_curriculum_index(
    repo_root: Path,
    index_schema: dict[str, Any],
    known_subjects: set[str],
    errors: list[str],
) -> dict[str, set[str]]:
    codes_by_subject: dict[str, set[str]] = {}
    index_dir = repo_root / "data" / "curriculum-index"
    if not index_dir.exists():
        return codes_by_subject

    validator = jsonschema.Draft7Validator(index_schema)
    for path in sorted(index_dir.glob("*.json")):
        rel = path.relative_to(repo_root).as_posix()
        doc = load_json(path)
        for err in sorted(validator.iter_errors(doc), key=lambda e: list(e.path)):
            errors.append(f"[{rel}] Schema 錯誤 ({'/'.join(map(str, err.path))}): {err.message}")
        subject = doc.get("subject", "")
        if known_subjects and subject not in known_subjects:
            errors.append(f"[{rel}] 科目 {subject} 未登錄於 data/subjects.json")
        if path.stem != subject:
            errors.append(f"[{rel}] 檔名 {path.stem} 與內容 subject ({subject}) 不符")
        codes: set[str] = set()
        for entry in doc.get("entries", []):
            code = entry.get("code", "")
            if code in codes:
                errors.append(f"[{rel}] 課綱 index code 重複：{code}")
                continue
            codes.add(code)
        codes_by_subject[subject] = codes
    return codes_by_subject


def check_index_referential_integrity(
    codes_by_subject: dict[str, set[str]],
    curriculum_codes_by_rel: dict[str, set[str]],
    question_codes_by_rel: dict[str, set[str]],
    errors: list[str],
) -> None:
    subject_by_rel: dict[str, str] = {}
    for rel in sorted(curriculum_codes_by_rel):
        subject_by_rel[rel] = Path(rel).stem
    for rel in sorted(question_codes_by_rel):
        subject_by_rel[rel] = Path(rel).parent.name

    for rel, codes in sorted({**curriculum_codes_by_rel, **question_codes_by_rel}.items()):
        if not codes:
            continue
        subject = subject_by_rel.get(rel, "")
        known = codes_by_subject.get(subject)
        if known is None:
            errors.append(
                f"[{rel}] 缺少課綱 index 檔 data/curriculum-index/{subject}.json，無法驗證課綱 code 參照"
            )
            continue
        for code in sorted(codes - known):
            errors.append(f"[{rel}] 未知課綱 code：{code}")


def validate_provenance(
    doc: dict[str, Any],
    rel: str,
    errors: list[str],
    *,
    kinds: frozenset[str] = frozenset(),
) -> None:
    provenance = doc.get("provenance")
    if not isinstance(provenance, dict):
        errors.append(f"[{rel}] 缺少 provenance")
        return
    if "questions" in kinds:
        source = doc.get("source")
        if source is not None and source not in ALLOWED_QUESTION_SOURCES:
            errors.append(
                f"[{rel}] paper 級 source 非白名單值（{'/'.join(sorted(ALLOWED_QUESTION_SOURCES))}）：{source}"
            )
        if source == "ai_generated":
            _validate_http_url(provenance.get("sourceUrl"), f"{rel}#provenance", errors, require_official=False)
            _validate_iso_calendar_date(provenance.get("retrievedAt"), f"{rel}#provenance", errors)
            for field in (
                "model",
                "specVersion",
                "pipelineVersion",
                "curriculumIndexVersion",
            ):
                val = provenance.get(field)
                if not isinstance(val, str) or not val.strip():
                    errors.append(f"[{rel}] AI provenance.{field} 缺失或空白")
            return
    _validate_http_url(provenance.get("sourceUrl"), f"{rel}#provenance", errors, require_official=True)
    _validate_iso_calendar_date(provenance.get("retrievedAt"), f"{rel}#provenance", errors)


def load_writing_docs(repo_root: Path) -> dict[str, dict[str, Any]]:
    docs: dict[str, dict[str, Any]] = {}
    writing_root = repo_root / "data" / "writing"
    if not writing_root.exists():
        return docs
    for path in sorted(writing_root.glob("*.json")):
        rel = path.relative_to(repo_root).as_posix()
        docs[rel] = load_json(path)
    return docs


def validate_writing_topics(
    repo_root: Path,
    writing_schema: dict[str, Any],
    codes_by_subject: dict[str, set[str]],
    errors: list[str],
) -> None:
    for rel, doc in sorted(load_writing_docs(repo_root).items()):
        validator = jsonschema.Draft7Validator(writing_schema)
        for err in sorted(validator.iter_errors(doc), key=lambda e: list(e.path)):
            errors.append(f"[{rel}] Schema 錯誤 ({'/'.join(map(str, err.path))}): {err.message}")
        check_no_double_dollar(doc, rel, errors)
        validate_provenance(doc, rel, errors)

        subject = doc.get("subject", "")
        stem = Path(rel).stem
        if stem != subject:
            errors.append(f"[{rel}] 檔名 {stem} 與內容 subject ({subject}) 不符")
        known_codes = codes_by_subject.get(subject)

        for idx, topic in enumerate(doc.get("topics", [])):
            ctx = f"{rel}#topics[{idx}]"
            if topic.get("kind") not in WRITING_TOPIC_KINDS:
                errors.append(f"[{ctx}] writing topic kind 不合法：{topic.get('kind')}")
            source = topic.get("source")
            if source is not None and source not in WRITING_ALLOWED_SOURCES:
                errors.append(f"[{ctx}] writing topic source 非官方白名單值：{source}")
            codes = topic.get("tcteCodes", []) or []
            if codes:
                if known_codes is None:
                    errors.append(f"[{ctx}] 缺少課綱 index 檔 data/curriculum-index/{subject}.json")
                else:
                    for code in sorted(set(codes) - known_codes):
                        errors.append(f"[{ctx}] 未知課綱 code：{code}")
            payload = topic.get("payload")
            if not isinstance(payload, dict):
                continue
            prompt_md = payload.get("promptMd")
            if not isinstance(prompt_md, str) or not prompt_md.strip():
                errors.append(f"[{ctx}] writing topic 缺少非空 payload.promptMd")
            for ex_idx, exemplar in enumerate(payload.get("exemplars", []) or []):
                ex_ctx = f"{ctx}.exemplars[{ex_idx}]"
                full_text = exemplar.get("fullTextMd")
                if not isinstance(full_text, str) or not full_text.strip():
                    errors.append(f"[{ex_ctx}] exemplar fullTextMd 不可為空")
                prov = exemplar.get("provenance")
                note = prov.get("copyrightNote") if isinstance(prov, dict) else None
                if note != WRITING_COPYRIGHT_NOTE:
                    errors.append(
                        f"[{ex_ctx}] exemplar copyrightNote 須為逐字官方聲明：「{WRITING_COPYRIGHT_NOTE}」"
                    )


def load_answer_key_docs(repo_root: Path) -> dict[str, dict[str, Any]]:
    docs: dict[str, dict[str, Any]] = {}
    keys_root = repo_root / "data" / "answer-keys"
    if not keys_root.exists():
        return docs
    for path in sorted(keys_root.rglob("*.json")):
        rel = path.relative_to(repo_root).as_posix()
        try:
            docs[rel] = load_json(path)
        except (OSError, json.JSONDecodeError) as exc:
            docs[rel] = {"__load_error__": f"[{rel}] 無法解析答案鍵檔：{exc}"}
    return docs


def validate_answer_keys(
    repo_root: Path,
    key_schema: dict[str, Any],
    questions_by_path: dict[str, dict[str, Any]],
    errors: list[str],
) -> int:
    free_credit_count = 0
    key_docs = load_answer_key_docs(repo_root)
    validator = jsonschema.Draft7Validator(key_schema)
    keyed_paper_rels: set[str] = set()

    for rel, doc in sorted(key_docs.items()):
        if "__load_error__" in doc:
            errors.append(doc["__load_error__"])
            continue
        keyed_paper_rels.add(rel)
        for err in sorted(validator.iter_errors(doc), key=lambda e: list(e.path)):
            errors.append(f"[{rel}] Schema 錯誤 ({'/'.join(map(str, err.path))}): {err.message}")

        subject = doc.get("subject", "")
        year = doc.get("year")
        expected_rel = f"data/questions/{subject}/{year}.json"
        qdoc = questions_by_path.get(expected_rel)
        if qdoc is None:
            errors.append(f"[{rel}] 找不到對應試題檔 {expected_rel}")
            continue
        if rel != f"data/answer-keys/{subject}/{year}.json":
            errors.append(f"[{rel}] 檔案路徑與內容 subject/year ({subject}/{year}) 不符")

        answers: dict[str, Any] = doc.get("answers", {})
        key_numbers: set[int] = set()
        for k in answers:
            try:
                key_numbers.add(int(k))
            except (TypeError, ValueError):
                continue

        sc_questions = [
            q
            for q in qdoc.get("questions", [])
            if q.get("type", "single_choice") == "single_choice" and not q.get("isDeprecated", False)
        ]
        sc_numbers: set[int] = set()
        for q in sc_questions:
            qn = q.get("questionNumber")
            if qn is None:
                continue
            if qn in sc_numbers:
                errors.append(f"[{rel}] 試題檔含重複 single_choice 題號：{qn}")
            sc_numbers.add(qn)
            errata = q.get("errataNote") or ""
            if isinstance(errata, str) and CAP_FREE_CREDIT_KEYWORD in errata:
                free_credit_count += 1

        missing = sorted(sc_numbers - key_numbers)
        if missing:
            errors.append(f"[{rel}] 題號在鍵檔無對應（鍵數不符）：{missing}")
        orphans = sorted(key_numbers - sc_numbers)
        if orphans:
            errors.append(f"[{rel}] 鍵檔含孤兒題號（試題無此題）：{orphans}")

        q_by_num = {q.get("questionNumber"): q for q in sc_questions}
        for num in sorted(key_numbers & sc_numbers):
            q = q_by_num[num]
            expected = q.get("answer")
            allowed = answers.get(str(num))
            allowed_list = [allowed] if isinstance(allowed, str) else (allowed if isinstance(allowed, list) else [])
            errata = q.get("errataNote") or ""
            if expected not in allowed_list:
                if isinstance(errata, str) and CAP_FREE_CREDIT_KEYWORD in errata:
                    continue
                errors.append(
                    f"[{rel}] 題號 {num} 答案與鍵檔不符：questions={expected}, key={allowed_list}"
                )

    for q_rel, qdoc in sorted(questions_by_path.items()):
        if qdoc.get("source") == "ai_generated":
            continue
        subject = qdoc.get("subject", "")
        year = qdoc.get("year")
        key_rel = f"data/answer-keys/{subject}/{year}.json"
        if key_rel in keyed_paper_rels:
            continue
        has_choice = any(
            q.get("type", "single_choice") == "single_choice" and not q.get("isDeprecated", False)
            for q in qdoc.get("questions", [])
        )
        if has_choice:
            errors.append(f"[{q_rel}] 試題檔含 single_choice 題但缺少答案鍵檔 {key_rel}")

    return free_credit_count


def validate_ai_batches(
    repo_root: Path,
    questions_by_path: dict[str, dict[str, Any]],
    errors: list[str],
) -> None:
    reported_by_id: dict[str, tuple[str, dict[str, Any]]] = {}
    batches_dir = repo_root / "data" / "ai-batches"
    if batches_dir.exists():
        for report_path in sorted(batches_dir.rglob("report.json")):
            rel_report = report_path.relative_to(repo_root).as_posix()
            try:
                report_doc = load_json(report_path)
            except (OSError, json.JSONDecodeError) as exc:
                errors.append(f"[{rel_report}] 無法解析 AI 批次報告：{exc}")
                continue
            if not isinstance(report_doc, dict):
                errors.append(f"[{rel_report}] AI 批次報告根節點必須為 JSON 物件")
                continue

            report_questions = report_doc.get("questions") or []
            passed_cnt = 0
            flagged = 0
            error_cnt = 0
            for entry in report_questions:
                if not isinstance(entry, dict):
                    continue
                status = str(entry.get("status", "")).strip()
                if status == "passed":
                    passed_cnt += 1
                elif status == "flagged":
                    flagged += 1
                elif status == "error":
                    error_cnt += 1
                qid = str(entry.get("id", "")).strip()
                if qid:
                    if qid in reported_by_id:
                        prev_rel, _ = reported_by_id[qid]
                        errors.append(
                            f"[{rel_report}] 批次報告重複發布題目 ID {qid}（已存在於 {prev_rel}）"
                        )
                    else:
                        reported_by_id[qid] = (rel_report, entry)

            evaluated = passed_cnt + flagged + error_cnt
            rate = (flagged + error_cnt) / evaluated if evaluated > 0 else 0.0
            exceeded = rate > MAX_SUSPICIOUS_RATE
            if exceeded:
                errors.append(
                    f"[{rel_report}] AI 批次可疑率 {rate:.2%} ({flagged} flagged + {error_cnt} error / {evaluated} evaluated) "
                    f"超過紅線 {MAX_SUSPICIOUS_RATE:.2%}"
                )

            summary = report_doc.get("summary")
            if isinstance(summary, dict):
                s_passed = summary.get("passed")
                s_flagged = summary.get("flagged", 0) or 0
                s_error = summary.get("error", 0) or 0
                if _is_strict_int(s_passed):
                    s_evaluated = s_passed + s_flagged + s_error
                elif _is_strict_int(summary.get("evaluated")):
                    s_evaluated = summary["evaluated"]
                else:
                    s_evaluated = 0

                if s_evaluated > 0:
                    s_rate = (s_flagged + s_error) / s_evaluated
                elif summary.get("suspiciousRate") is not None:
                    try:
                        s_rate = float(summary["suspiciousRate"])
                    except (TypeError, ValueError):
                        s_rate = 0.0
                else:
                    s_rate = 0.0

                if not exceeded and s_rate > MAX_SUSPICIOUS_RATE:
                    errors.append(
                        f"[{rel_report}] AI 批次 summary 可疑率 {s_rate:.2%} "
                        f"超過紅線 {MAX_SUSPICIOUS_RATE:.2%}"
                    )

                raw_declared_rate = summary.get("suspiciousRate")
                if raw_declared_rate is not None:
                    try:
                        declared_rate = float(raw_declared_rate)
                    except (TypeError, ValueError):
                        errors.append(
                            f"[{rel_report}] AI 批次 summary.suspiciousRate 格式錯誤：{raw_declared_rate}"
                        )
                    else:
                        if not exceeded and declared_rate > MAX_SUSPICIOUS_RATE:
                            errors.append(
                                f"[{rel_report}] AI 批次 summary.suspiciousRate {declared_rate:.2%} "
                                f"超過紅線 {MAX_SUSPICIOUS_RATE:.2%}"
                            )
                        expected_rate = rate if evaluated > 0 else s_rate
                        if (evaluated > 0 or s_evaluated > 0) and abs(
                            declared_rate - expected_rate
                        ) > 1e-6:
                            errors.append(
                                f"[{rel_report}] AI 批次 summary.suspiciousRate ({declared_rate}) "
                                f"與重算可疑率 ({expected_rate}) 不一致"
                            )

    for rel, doc in sorted(questions_by_path.items()):
        if doc.get("source") != "ai_generated":
            continue
        for q in doc.get("questions", []):
            qid = q.get("id", "")
            text_fields = [
                q.get("stemMd", ""),
                q.get("explanationMd", ""),
                *[opt.get("textMd", "") for opt in q.get("options", [])],
            ]
            for text in text_fields:
                if isinstance(text, str) and EXTERNAL_IMAGE_LINK_RE.search(text):
                    errors.append(
                        f"[{rel}] AI 題目 {qid} 不可包含外部 HTTP/HTTPS 圖片連結"
                    )
                    break

            report_hit = reported_by_id.get(qid)
            if report_hit is None:
                errors.append(
                    f"[{rel}] AI 題目 {qid} 在 data/ai-batches/*/report.json 找不到對應驗證記錄"
                )
                continue
            rel_report, r_entry = report_hit
            if r_entry.get("status") != "passed":
                errors.append(
                    f"[{rel}] AI 題目 {qid} 在 {rel_report} 狀態為 {r_entry.get('status')}，不可發布"
                )
            verdict = r_entry.get("verdict")
            if not isinstance(verdict, dict):
                errors.append(f"[{rel}] AI 題目 {qid} 在 {rel_report} 缺少 verdict 物件")
                continue
            if verdict.get("agreed") is not True:
                errors.append(
                    f"[{rel}] AI 題目 {qid} 在 {rel_report} verdict.agreed 非 true"
                )
            sg = verdict.get("structuralGate")
            if not isinstance(sg, dict) or sg.get("passed") is not True:
                errors.append(
                    f"[{rel}] AI 題目 {qid} 在 {rel_report} structuralGate.passed 非 true"
                )
            pub_ans = str(q.get("answer") or "").strip()
            rep_ans = str(r_entry.get("answer") or "").strip()
            p1_ans = str(verdict.get("pass1Answer") or "").strip()
            p2_ans = str(verdict.get("pass2Answer") or "").strip()
            if not rep_ans or not (pub_ans == rep_ans == p1_ans == p2_ans):
                errors.append(
                    f"[{rel}] AI 題目 {qid} 答案 {pub_ans} 與 {rel_report}／雙趟結論不符"
                    f"（rep={rep_ans}, p1={p1_ans}, p2={p2_ans}）"
                )
            rep_stem = r_entry.get("stemMd")
            if not isinstance(rep_stem, str) or q.get("stemMd") != rep_stem:
                errors.append(
                    f"[{rel}] AI 題目 {qid} stemMd 與 {rel_report} 記錄不符"
                )
            rep_opts = r_entry.get("options")
            pub_opts = [
                {"key": o.get("key"), "textMd": o.get("textMd")}
                for o in (q.get("options") or [])
                if isinstance(o, dict)
            ]
            norm_rep_opts = (
                [
                    {"key": o.get("key"), "textMd": o.get("textMd")}
                    for o in rep_opts
                    if isinstance(o, dict)
                ]
                if isinstance(rep_opts, list)
                else None
            )
            if (
                norm_rep_opts is None
                or len(norm_rep_opts) != len(rep_opts)
                or pub_opts != norm_rep_opts
            ):
                errors.append(
                    f"[{rel}] AI 題目 {qid} options 與 {rel_report} 記錄不符"
                )


def load_index_docs(repo_root: Path) -> dict[str, dict[str, Any]]:
    docs: dict[str, dict[str, Any]] = {}
    index_dir = repo_root / "data" / "curriculum-index"
    if not index_dir.exists():
        return docs
    for path in sorted(index_dir.glob("*.json")):
        try:
            docs[path.stem] = load_json(path)
        except (OSError, json.JSONDecodeError):
            continue
    return docs


def build_coverage_report(
    codes_by_subject: dict[str, set[str]],
    kps_by_subject: dict[str, set[str]],
    questions_by_path: dict[str, dict[str, Any]],
    curriculum_docs: dict[str, dict[str, Any]],
    index_docs: dict[str, dict[str, Any]],
    *,
    subjects_by_slug: dict[str, dict[str, Any]] | None = None,
    free_credit_count: int = 0,
) -> str:
    entry_text: dict[tuple[str, str], str] = {}
    entry_path: dict[tuple[str, str], list[str]] = {}
    for subject, doc in index_docs.items():
        for entry in doc.get("entries", []):
            key = (subject, entry.get("code", ""))
            entry_text[key] = entry.get("officialText", "")
            entry_path[key] = entry.get("hierarchyPath", [])

    kp_refs: dict[tuple[str, str], int] = {}
    for subject, doc in curriculum_docs.items():
        for ch in doc.get("chapters", []):
            for kp in ch.get("knowledgePoints", []):
                for code in kp.get("tcteCodes", []) or []:
                    key = (subject, code)
                    kp_refs[key] = kp_refs.get(key, 0) + 1

    q_counts: dict[tuple[str, str, str], int] = {}
    for doc in questions_by_path.values():
        subject = doc.get("subject", "")
        generation = str(doc.get("curriculumGeneration") or "108")
        for q in doc.get("questions", []):
            if q.get("isDeprecated", False):
                continue
            for code in q.get("tcteLearningCodes", []) or []:
                key = (subject, generation, code)
                q_counts[key] = q_counts.get(key, 0) + 1

    lines: list[str] = [
        "# CAP-exam 題庫覆蓋率報告（Coverage Report）",
        "",
        f"> 官方「一律給分」保留練習送分題數：{free_credit_count}",
        "",
    ]
    subjects = sorted(set(codes_by_subject) | set(curriculum_docs) | set(subjects_by_slug or {}))
    for subject in subjects:
        subject_codes = codes_by_subject.get(subject, set())
        lines.append(f"## {subject}")
        lines.append("")
        if not subject_codes:
            lines.append(f"- 課綱 index 檔 `data/curriculum-index/{subject}.json` 尚未建立。")
            lines.append("")
            continue
        lines.append("| Code | 官方條目 | 有無筆記 | 題數（108） |")
        lines.append("|---|---|---|---|")
        covered = 0
        for code in sorted(subject_codes):
            label = " / ".join(entry_path.get((subject, code), [])) or entry_text.get((subject, code), "")
            refs = kp_refs.get((subject, code), 0)
            notes = f"✅ {refs}" if refs else "❌ 無筆記"
            cnt = q_counts.get((subject, "108", code), 0)
            if refs and cnt:
                covered += 1
            lines.append(f"| `{code}` | {label} | {notes} | {cnt} |")
        lines.append("")
        lines.append(f"覆蓋摘要：{covered}/{len(subject_codes)}")
        lines.append("")
    return "\n".join(lines)


def validate_blueprints(
    repo_root: Path,
    known_subjects: set[str],
    questions_by_path: dict[str, dict[str, Any]],
    errors: list[str],
) -> None:
    bp_root = repo_root / "data" / "blueprints"
    if not bp_root.exists():
        return

    question_ids_by_sy: dict[tuple[str, int], set[str]] = {}
    question_eras_by_sy: dict[tuple[str, int], set[str]] = {}
    for qdoc in questions_by_path.values():
        if qdoc.get("source") == "ai_generated":
            continue
        subj = qdoc.get("subject")
        yr = qdoc.get("year")
        if isinstance(subj, str) and _is_strict_int(yr):
            qids = question_ids_by_sy.setdefault((subj, yr), set())
            eras = question_eras_by_sy.setdefault((subj, yr), set())
            for q in qdoc.get("questions", []):
                if not q.get("isDeprecated", False) and q.get("id"):
                    qids.add(q["id"])
                    era = q.get("curriculumEra")
                    if isinstance(era, str) and era.strip():
                        eras.add(era)

    writing_ids_by_subject: dict[str, set[str]] = {}
    for wdoc in load_writing_docs(repo_root).values():
        subj = wdoc.get("subject")
        if isinstance(subj, str):
            tids = writing_ids_by_subject.setdefault(subj, set())
            for t in wdoc.get("topics", []):
                if t.get("id"):
                    tids.add(t["id"])

    seen_sy: dict[tuple[str, int], str] = {}
    for path in sorted(bp_root.rglob("*.json")):
        rel = path.relative_to(repo_root).as_posix()
        m = BLUEPRINT_FILE_RE.match(rel)
        if not m:
            errors.append(f"[{rel}] 藍圖路徑必須符合 data/blueprints/{{subject}}/{{year}}.json")
            continue
        path_subject = m.group(1)
        path_year = int(m.group(2))
        doc = load_json(path)
        if not isinstance(doc, dict):
            errors.append(f"[{rel}] 藍圖根節點必須為 JSON 物件")
            continue
        if doc.get("schemaVersion") != 1:
            errors.append(f"[{rel}] 不支援的 schemaVersion：{doc.get('schemaVersion')}")
        subject = doc.get("subject")
        year = doc.get("year")
        if not isinstance(subject, str) or not SUBJECT_SLUG_RE.match(subject):
            errors.append(f"[{rel}] 缺少合法 subject：{subject}")
        elif subject != path_subject:
            errors.append(f"[{rel}] subject ({subject}) 與路徑 ({path_subject}) 不符")
        elif known_subjects and subject not in known_subjects:
            errors.append(f"[{rel}] 科目 {subject} 未登錄於 data/subjects.json")
        if not _is_strict_int(year) or year < 100 or year > 999:
            errors.append(f"[{rel}] 缺少合法整數 year：{year}")
        elif year != path_year:
            errors.append(f"[{rel}] year ({year}) 與路徑 ({path_year}) 不符")

        valid_sy = isinstance(subject, str) and _is_strict_int(year)
        if valid_sy:
            sy = (subject, year)
            if sy in seen_sy:
                errors.append(f"[{rel}] 重複藍圖 (subject, year) {sy}（已存在於 {seen_sy[sy]}）")
            else:
                seen_sy[sy] = rel

        for req_str in ("id", "title"):
            val = doc.get(req_str)
            if not isinstance(val, str) or not val.strip():
                errors.append(f"[{rel}] 缺少非空欄位 {req_str}")

        curriculum_era = doc.get("curriculumEra")
        if curriculum_era != EXPECTED_CURRICULUM_ERA:
            errors.append(
                f"[{rel}] curriculumEra 必須為 {EXPECTED_CURRICULUM_ERA!r}：{curriculum_era!r}"
            )
        if valid_sy:
            q_eras = question_eras_by_sy.get((subject, year), set())
            if q_eras and (len(q_eras) != 1 or curriculum_era not in q_eras):
                errors.append(
                    f"[{rel}] curriculumEra ({curriculum_era!r}) 與當屆 active questions era ({sorted(q_eras)}) 不一致"
                )

        duration = doc.get("durationMinutes")
        if not _is_strict_int(duration) or duration <= 0:
            errors.append(f"[{rel}] durationMinutes 必須為正整數：{duration}")
            duration = None
        total_points = doc.get("totalPoints")
        if not isinstance(total_points, (int, float)) or isinstance(total_points, bool) or total_points <= 0:
            errors.append(f"[{rel}] totalPoints 必須為正數：{total_points}")
            total_points = None

        spec = BLUEPRINT_SPECS.get(subject) if isinstance(subject, str) else None
        if spec is not None and duration is not None and duration != spec.duration_minutes:
            errors.append(
                f"[{rel}] durationMinutes ({duration}) 與卷型常數 ({spec.duration_minutes}) 不符"
            )

        sections = doc.get("sections")
        if not isinstance(sections, list) or len(sections) == 0:
            errors.append(f"[{rel}] sections 不可為空")
            continue

        seen_slot_keys: set[str] = set()
        referenced_qids: set[str] = set()
        points_sum = 0.0
        total_slots = 0
        for sec_idx, sec in enumerate(sections):
            sec_ctx = f"{rel}#sections[{sec_idx}]"
            if not isinstance(sec, dict):
                errors.append(f"[{sec_ctx}] section 必須為物件")
                continue
            slots = sec.get("slots")
            if not isinstance(slots, list) or len(slots) == 0:
                errors.append(f"[{sec_ctx}] slots 不可為空")
                continue
            for slot_idx, slot in enumerate(slots):
                slot_ctx = f"{sec_ctx}.slots[{slot_idx}]"
                if not isinstance(slot, dict):
                    errors.append(f"[{slot_ctx}] slot 必須為物件")
                    continue
                total_slots += 1
                slot_key = slot.get("slotKey")
                if not isinstance(slot_key, str) or not slot_key.strip():
                    errors.append(f"[{slot_ctx}] 缺少非空 slotKey")
                elif slot_key in seen_slot_keys:
                    errors.append(f"[{slot_ctx}] slotKey 重複：{slot_key}")
                else:
                    seen_slot_keys.add(slot_key)
                q_type = slot.get("questionType")
                if q_type not in BLUEPRINT_QUESTION_TYPES:
                    errors.append(f"[{slot_ctx}] 未知 questionType：{q_type}")
                pts = slot.get("points")
                if not isinstance(pts, (int, float)) or isinstance(pts, bool) or pts < 0:
                    errors.append(f"[{slot_ctx}] points 必須為非負數：{pts}")
                else:
                    points_sum += float(pts)
                q_id = slot.get("questionId")
                ref_table = slot.get("questionRefTable", "qbank_questions")
                if subject == "chinese" and (
                    q_type == "writing" or ref_table == "qbank_writing_topics"
                ):
                    errors.append(
                        f"[{slot_ctx}] 國文 70 分鐘藍圖不可混入獨立 50 分鐘寫作測驗"
                    )
                if not isinstance(q_id, str) or not q_id.strip():
                    errors.append(f"[{slot_ctx}] 缺少非空 questionId")
                elif valid_sy:
                    if ref_table == "qbank_writing_topics":
                        valid_ids = writing_ids_by_subject.get(subject, set())
                        if q_id not in valid_ids:
                            errors.append(
                                f"[{slot_ctx}] questionId {q_id} 不存在於 data/writing/{subject}.json"
                            )
                    elif ref_table == "qbank_questions":
                        valid_ids = question_ids_by_sy.get((subject, year), set())
                        if q_id not in valid_ids:
                            errors.append(
                                f"[{slot_ctx}] questionId {q_id} 不存在於 data/questions/{subject}/{year}.json"
                            )
                        else:
                            referenced_qids.add(q_id)
                    else:
                        errors.append(f"[{slot_ctx}] 不支援的 questionRefTable：{ref_table}")
                if q_type == "writing":
                    max_chars = slot.get("maxChars")
                    if (
                        not _is_strict_int(max_chars)
                        or max_chars <= 0
                        or max_chars > WRITING_ESSAY_HARD_MAX_CHARS
                    ):
                        errors.append(
                            f"[{slot_ctx}] writing slot maxChars 必須為 1..{WRITING_ESSAY_HARD_MAX_CHARS}：{max_chars}"
                        )

        if spec is not None and total_slots != spec.expected_total_questions:
            errors.append(
                f"[{rel}] 總題數 ({total_slots}) 與卷型常數 ({spec.expected_total_questions}) 不符"
            )
        if valid_sy:
            active_qids = question_ids_by_sy.get((subject, year), set())
            missing_qids = sorted(active_qids - referenced_qids)
            if missing_qids:
                errors.append(
                    f"[{rel}] 藍圖遺漏當屆 active questions：{missing_qids[:10]}"
                    + (f"（共 {len(missing_qids)} 題）" if len(missing_qids) > 10 else "")
                )
        if total_points is not None and abs(points_sum - float(total_points)) > 1e-6:
            errors.append(
                f"[{rel}] slot 配分總和 ({points_sum}) 與 totalPoints ({total_points}) 不符"
            )


def run_validation_with_context(
    repo_root: Path,
    *,
    strict: bool = False,
    require_cap: bool = False,
    pdf_cache: Path | None = None,
    schemas_dir: Path | None = None,
    audio_staging_dir: Path | None = None,
) -> dict[str, Any]:
    root = repo_root.resolve()
    schemas = Path(schemas_dir) if schemas_dir else root / "tools" / "schemas"
    manifest_schema = load_json(schemas / "manifest.schema.json")
    curriculum_schema = load_json(schemas / "curriculum.schema.json")
    questions_schema = load_json(schemas / "questions.schema.json")
    index_schema = load_json(schemas / "curriculum-index.schema.json")
    answer_key_schema = load_json(schemas / "answer-key.schema.json")
    writing_schema = load_json(schemas / "writing.schema.json")
    reference_schema = load_json(schemas / "reference.schema.json")
    cutoffs_schema = load_json(schemas / "grade-cutoffs.schema.json")

    errors: list[str] = []
    known_subjects = validate_subjects_file(root, strict=strict, errors=errors)
    subjects_by_slug = load_subjects_by_slug(root)
    validate_subjects_vs_questions(root, errors)
    manifest = validate_manifest_and_files(
        root,
        manifest_schema,
        known_subjects,
        strict=strict,
        errors=errors,
        audio_staging_dir=audio_staging_dir,
    )
    manifest_files = manifest.get("files", {}) if isinstance(manifest, dict) else {}

    chapters_by_subject, kps_by_subject, curr_codes_by_rel, curriculum_docs = (
        validate_curriculums(root, curriculum_schema, known_subjects, errors)
    )
    q_codes_by_rel, questions_by_path = validate_questions(
        root,
        questions_schema,
        known_subjects,
        chapters_by_subject,
        kps_by_subject,
        pdf_cache or (root / "tools" / ".cache_pdfs"),
        strict=strict,
        require_cap=require_cap,
        errors=errors,
    )
    codes_by_subject = validate_curriculum_index(root, index_schema, known_subjects, errors)
    check_index_referential_integrity(codes_by_subject, curr_codes_by_rel, q_codes_by_rel, errors)
    free_credit_count = validate_answer_keys(root, answer_key_schema, questions_by_path, errors)

    index_docs_loaded = load_index_docs(root)
    for rel in sorted(questions_by_path):
        validate_provenance(questions_by_path[rel], rel, errors, kinds=frozenset({"questions"}))
    for rel in sorted(curr_codes_by_rel):
        doc = curriculum_docs.get(Path(rel).stem)
        if doc is not None:
            validate_provenance(doc, rel, errors)
    for stem, doc in sorted(index_docs_loaded.items()):
        validate_provenance(doc, f"data/curriculum-index/{stem}.json", errors)
    for rel, doc in sorted(load_answer_key_docs(root).items()):
        if "__load_error__" not in doc:
            validate_provenance(doc, rel, errors)

    validate_writing_topics(root, writing_schema, codes_by_subject, errors)
    validate_reference(root, subjects_by_slug, errors, reference_schema=reference_schema)
    validate_grade_cutoffs(root, cutoffs_schema, known_subjects, manifest_files, errors)
    validate_listening_availability(root, reference_schema, errors)
    validate_blueprints(root, known_subjects, questions_by_path, errors)
    validate_ai_batches(root, questions_by_path, errors)

    if (root / MANUAL_INDEX_PATH).exists() or any(
        isinstance(v, dict) and v.get("kind") == "manual" for v in manifest_files.values()
    ):
        validate_manual_index(root, manifest_files, errors)

    return {
        "errors": errors,
        "codes_by_subject": codes_by_subject,
        "kps_by_subject": kps_by_subject,
        "questions_by_path": questions_by_path,
        "curriculum_docs": curriculum_docs,
        "index_docs": index_docs_loaded,
        "subjects_by_slug": subjects_by_slug,
        "free_credit_count": free_credit_count,
    }


def run_validation(
    repo_root: Path,
    *,
    strict: bool = False,
    require_cap: bool = False,
    require_tcte: bool = False,
    pdf_cache: Path | None = None,
    schemas_dir: Path | None = None,
    audio_staging_dir: Path | None = None,
) -> list[str]:
    ctx = run_validation_with_context(
        repo_root,
        strict=strict,
        require_cap=require_cap or require_tcte,
        pdf_cache=pdf_cache,
        schemas_dir=schemas_dir,
        audio_staging_dir=audio_staging_dir,
    )
    return ctx["errors"]


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError):
            pass
    parser = argparse.ArgumentParser(
        description="驗證 CAP-exam 題庫 Schema、紅線、三閘門、grade_cutoffs、listening availability 與 rubric。"
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="題庫倉庫根目錄",
    )
    parser.add_argument("--strict", action="store_true", help="嚴格驗證模式")
    parser.add_argument("--require-cap", action="store_true", help="缺少參考答案 PDF 時視為失敗")
    parser.add_argument("--require-tcte", action="store_true", help="--require-cap 相容別名")
    parser.add_argument("--pdf-cache", type=Path, default=None, help="PDF 快取目錄")
    parser.add_argument("--audio-staging-dir", type=Path, default=None, help="音檔 staging 目錄（驗證實體 .m4a SHA-256 與 bytes）")
    parser.add_argument("--validate-fixture", type=Path, default=None, metavar="PATH")
    parser.add_argument("--coverage-report", action="store_true", help="輸出課綱覆蓋率報告")
    args = parser.parse_args(argv)

    strict = args.strict
    root = args.root
    schemas_dir = None
    if args.validate_fixture is not None:
        root = args.validate_fixture
        strict = True
        schemas_dir = Path(__file__).resolve().parent / "schemas"

    if strict and not (root / "manifest.json").exists() and not (root / "data").exists():
        print("BOOTSTRAP SKELETON: data/ 與 manifest.json 尚未建立，略過資料級 strict 驗證。")
        return 0

    context = run_validation_with_context(
        root,
        strict=strict,
        require_cap=args.require_cap or args.require_tcte,
        pdf_cache=args.pdf_cache,
        schemas_dir=schemas_dir,
        audio_staging_dir=args.audio_staging_dir,
    )
    errors = context["errors"]
    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        print(f"VALIDATION FAILED: {len(errors)} error(s).", file=sys.stderr)
        return 1

    print("VALIDATION PASSED: all checks succeeded.")
    if args.coverage_report:
        report = build_coverage_report(
            context["codes_by_subject"],
            context["kps_by_subject"],
            context["questions_by_path"],
            context["curriculum_docs"],
            context["index_docs"],
            subjects_by_slug=context.get("subjects_by_slug"),
            free_credit_count=context.get("free_credit_count", 0),
        )
        print(report)
        summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary_path:
            with open(summary_path, "a", encoding="utf-8") as fh:
                fh.write(report)
                fh.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from typing import Any, Callable

import fitz
from pypdf import PdfReader

DEFAULT_SOURCES_PATH = Path(__file__).resolve().parent / "cap_sources.json"
DEFAULT_CACHE_DIR = Path(__file__).resolve().parent / ".cache_pdfs"

DRIVE_UC_URL_TEMPLATE = "https://drive.google.com/uc?export=download&id={file_id}"
DRIVE_CONFIRM_URL_TEMPLATE = (
    "https://drive.usercontent.google.com/download?id={file_id}&export=download&confirm=t"
)

SAFE_FILENAME_RE = re.compile(r"^[A-Za-z0-9._-]+\.pdf$")
AUDIO_EXT_RE = re.compile(r"\.(mp3|wav|m4a|aac|ogg|wma|flac)$", re.I)

EXPECTED_QUESTION_COUNTS: dict[str, int] = {
    "chinese": 42,
    "english_reading": 43,
    "english_listening": 21,
    "math": 25,
    "social": 54,
    "nature": 50,
}

CAP_SUBJECT_SLUGS = ("chinese", "english", "math", "social", "nature")
LISTENING_NUMBER_OFFSET = 100

FULLWIDTH_TABLE = str.maketrans(
    "ＡＢＣＤＥＦ０１２３４５６７８９",
    "ABCDEF0123456789",
)

HEADER_KEYWORDS: list[tuple[str, str]] = [
    ("english_listening", "聽力"),
    ("english_reading", "閱讀"),
    ("chinese", "國文"),
    ("math", "數學"),
    ("social", "社會"),
    ("nature", "自然"),
]


def validate_safe_pdf_filename(filename: str) -> str:
    if not filename or ".." in filename or "/" in filename or "\\" in filename:
        raise ValueError(f"Unsafe PDF filename: {filename}")
    if not SAFE_FILENAME_RE.match(filename):
        raise ValueError(f"Filename does not match CAP PDF whitelist: {filename}")
    return filename


def resolve_cache_path(cache_root: Path, year: int, filename: str) -> Path:
    validate_safe_pdf_filename(filename)
    root_resolved = cache_root.resolve()
    target = (root_resolved / str(year) / filename).resolve()
    if root_resolved not in target.parents:
        raise ValueError(f"Resolved path escapes cache directory: {target}")
    return target


def resolve_cache_file_path(cache_root: Path, year: int, filename: str) -> Path:
    if not filename or ".." in filename or "/" in filename or "\\" in filename:
        raise ValueError(f"Unsafe filename: {filename}")
    if not re.match(r"^[A-Za-z0-9._-]+\.(pdf|zip)$", filename):
        raise ValueError(f"Disallowed cache filename: {filename}")
    root_resolved = cache_root.resolve()
    target = (root_resolved / str(year) / filename).resolve()
    if root_resolved not in target.parents:
        raise ValueError(f"Resolved path escapes cache directory: {target}")
    return target


def load_cap_sources(sources_path: Path = DEFAULT_SOURCES_PATH) -> dict[str, Any]:
    return json.loads(sources_path.read_text(encoding="utf-8"))


def _is_html_payload(data: bytes) -> bool:
    head = data[:512].lstrip().lower()
    return head.startswith(b"<html") or head.startswith(b"<!doctype")


def _has_valid_magic(data: bytes, expected_kind: str) -> bool:
    if expected_kind == "pdf":
        return data.startswith(b"%PDF")
    if expected_kind == "zip":
        return data.startswith(b"PK\x03\x04")
    raise ValueError(f"Unsupported expected_kind: {expected_kind}")


def _default_fetch(url: str, timeout: int) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "CAP-exam-Tools/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def download_drive_file(
    file_id: str,
    target_path: Path,
    *,
    expected_kind: str = "pdf",
    fetcher: Callable[[str, int], bytes] | None = None,
    timeout: int = 60,
) -> dict[str, Any]:
    if not re.match(r"^[A-Za-z0-9_-]{10,}$", file_id):
        raise ValueError(f"Invalid Google Drive file ID: {file_id}")

    if target_path.exists() and target_path.stat().st_size > 0:
        existing = target_path.read_bytes()
        if _has_valid_magic(existing, expected_kind):
            return {
                "path": target_path,
                "sha256": hashlib.sha256(existing).hexdigest(),
                "bytes": len(existing),
                "cached": True,
                "usedConfirm": False,
            }

    fetch = fetcher or _default_fetch
    primary_url = DRIVE_UC_URL_TEMPLATE.format(file_id=file_id)
    used_confirm = False

    try:
        data = fetch(primary_url, timeout)
    except (urllib.error.HTTPError, urllib.error.URLError) as exc:
        raise RuntimeError(
            f"Failed downloading Drive file {file_id} from {primary_url}: {exc}. "
            f"Please download manually and place at {target_path}."
        ) from exc

    if _is_html_payload(data):
        used_confirm = True
        confirm_url = DRIVE_CONFIRM_URL_TEMPLATE.format(file_id=file_id)
        try:
            data = fetch(confirm_url, timeout)
        except (urllib.error.HTTPError, urllib.error.URLError) as exc:
            raise RuntimeError(
                f"Failed confirm=t download for Drive file {file_id}: {exc}. "
                f"Please download manually and place at {target_path}."
            ) from exc

    if not _has_valid_magic(data, expected_kind):
        raise RuntimeError(
            f"Downloaded payload for Drive file {file_id} failed {expected_kind} magic check "
            f"({len(data)} bytes). Please download manually and place at {target_path}."
        )

    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_bytes(data)
    return {
        "path": target_path,
        "sha256": hashlib.sha256(data).hexdigest(),
        "bytes": len(data),
        "cached": False,
        "usedConfirm": used_confirm,
    }


def extract_listening_paper_from_zip(
    zip_path: Path,
    out_path: Path,
    *,
    allowed_root: Path | None = None,
) -> Path:
    validate_safe_pdf_filename(out_path.name)
    resolved_out = out_path.resolve()
    if allowed_root is not None:
        root_resolved = allowed_root.resolve()
        if root_resolved not in resolved_out.parents:
            raise ValueError(f"Output path escapes allowed root: {resolved_out}")

    with zipfile.ZipFile(zip_path, "r") as zf:
        pdf_members: list[zipfile.ZipInfo] = []
        for info in zf.infolist():
            if info.is_dir():
                continue
            member_name = info.filename.replace("\\", "/")
            if member_name.startswith("/") or ".." in member_name.split("/"):
                raise ValueError(f"Unsafe zip entry path: {info.filename}")
            if AUDIO_EXT_RE.search(member_name):
                continue
            if member_name.lower().endswith(".pdf"):
                pdf_members.append(info)

        if len(pdf_members) != 1:
            raise ValueError(
                f"Expected exactly 1 PDF inside {zip_path.name}, found {len(pdf_members)}"
            )

        data = zf.read(pdf_members[0])
        if not data.startswith(b"%PDF"):
            raise ValueError(f"Zip member {pdf_members[0].filename} is not a valid PDF")

    resolved_out.parent.mkdir(parents=True, exist_ok=True)
    resolved_out.write_bytes(data)
    return resolved_out


def _detect_header_key(text: str) -> str | None:
    cleaned = text.replace(" ", "").replace("　", "")
    for key, kw in HEADER_KEYWORDS:
        if kw in cleaned:
            return key
    return None


def _build_column_bounds(headers: list[tuple[float, str]]) -> list[tuple[float, float, str]]:
    ordered = sorted(headers, key=lambda item: item[0])
    bounds: list[tuple[float, float, str]] = []
    for idx, (cx, key) in enumerate(ordered):
        left = float("-inf") if idx == 0 else (ordered[idx - 1][0] + cx) / 2.0
        right = float("inf") if idx == len(ordered) - 1 else (cx + ordered[idx + 1][0]) / 2.0
        bounds.append((left, right, key))
    return bounds


def _assign_column(cx: float, bounds: list[tuple[float, float, str]]) -> str | None:
    for left, right, key in bounds:
        if left <= cx < right:
            return key
    return None


def _group_words_into_rows(
    words: list[tuple[float, float, float, float, str]],
    y_tolerance: float = 6.0,
) -> list[list[tuple[float, float, float, float, str]]]:
    sorted_words = sorted(words, key=lambda w: ((w[1] + w[3]) / 2.0, w[0]))
    rows: list[list[tuple[float, float, float, float, str]]] = []
    row_centers: list[float] = []
    for w in sorted_words:
        cy = (w[1] + w[3]) / 2.0
        if rows and abs(cy - row_centers[-1]) <= y_tolerance:
            rows[-1].append(w)
            n = len(rows[-1])
            row_centers[-1] = ((row_centers[-1] * (n - 1)) + cy) / n
        else:
            rows.append([w])
            row_centers.append(cy)
    for row in rows:
        row.sort(key=lambda w: w[0])
    return rows


def _parse_column_row_tokens(tokens: list[str]) -> tuple[int, list[str]] | None:
    if not tokens:
        return None
    joined = " ".join(tokens).translate(FULLWIDTH_TABLE).strip()
    m = re.match(r"^(\d{1,2})\s*([A-D]{1,4}(?:\s*[,、或/]\s*[A-D])*)$", joined)
    if not m:
        return None
    q_num = int(m.group(1))
    if q_num < 1 or q_num > 60:
        return None
    opts = re.findall(r"[A-D]", m.group(2))
    if not opts:
        return None
    return q_num, opts


def _parse_answer_only_tokens(tokens: list[str]) -> list[str] | None:
    if not tokens:
        return None
    joined = " ".join(tokens).translate(FULLWIDTH_TABLE).strip()
    if "一律給分" in joined or "送分" in joined:
        return ["A", "B", "C", "D"]
    m = re.match(r"^([A-D]{1,4}(?:\s*[,、或/]\s*[A-D])*)$", joined)
    if not m:
        return None
    opts = re.findall(r"[A-D]", m.group(1))
    return opts if opts else None


def _detect_header_block(
    rows: list[list[tuple[float, float, float, float, str]]],
) -> tuple[int | None, dict[str, float]]:
    for idx, row in enumerate(rows):
        found: dict[str, float] = {}
        for w in row:
            key = _detect_header_key(w[4].translate(FULLWIDTH_TABLE))
            if key is not None and key not in found:
                found[key] = (w[0] + w[2]) / 2.0
        if len(found) < 2:
            continue
        base_y = sum((w[1] + w[3]) / 2.0 for w in row) / len(row)
        last_idx = idx
        for scan_idx in range(idx + 1, min(idx + 5, len(rows))):
            scan_row = rows[scan_idx]
            scan_y = sum((w[1] + w[3]) / 2.0 for w in scan_row) / len(scan_row)
            if scan_y - base_y > 35.0:
                break
            has_data_qnum = any(
                re.fullmatch(r"\d{1,2}", w[4].translate(FULLWIDTH_TABLE).strip())
                for w in scan_row
            )
            if has_data_qnum:
                break
            for w in scan_row:
                key = _detect_header_key(w[4].translate(FULLWIDTH_TABLE))
                if key is not None and key not in found:
                    found[key] = (w[0] + w[2]) / 2.0
                    last_idx = scan_idx
        return last_idx, found
    return None, {}


def _find_shared_qnum(
    row: list[tuple[float, float, float, float, str]],
    left_bound: float,
) -> int | None:
    for w in row:
        cx = (w[0] + w[2]) / 2.0
        if cx >= left_bound:
            continue
        txt = w[4].translate(FULLWIDTH_TABLE).strip()
        if re.fullmatch(r"\d{1,2}", txt):
            q_num = int(txt)
            if 1 <= q_num <= 60:
                return q_num
    return None


def parse_cap_answer_pdf(
    pdf_path: Path,
    year: int | None = None,
    *,
    expected_counts: dict[str, int] | None = None,
) -> dict[str, dict[int, list[str]]]:
    counts = expected_counts or EXPECTED_QUESTION_COUNTS
    per_subject: dict[str, dict[int, list[str]]] = {k: {} for k in counts}

    doc = fitz.open(str(pdf_path))
    try:
        current_bounds: list[tuple[float, float, str]] = []
        subject_left_edge: float = 0.0
        for page in doc:
            raw_words = page.get_text("words")
            words = [(float(w[0]), float(w[1]), float(w[2]), float(w[3]), str(w[4])) for w in raw_words]
            if not words:
                continue
            rows = _group_words_into_rows(words)

            header_row_idx, header_candidates = _detect_header_block(rows)
            if header_candidates:
                ordered_xs = sorted(cx for cx in header_candidates.values())
                current_bounds = _build_column_bounds(
                    [(cx, key) for key, cx in header_candidates.items()]
                )
                if len(ordered_xs) >= 2:
                    col_gap = min(
                        ordered_xs[i + 1] - ordered_xs[i]
                        for i in range(len(ordered_xs) - 1)
                    )
                    subject_left_edge = ordered_xs[0] - (col_gap / 2.0)
                else:
                    subject_left_edge = ordered_xs[0] - 20.0
            if not current_bounds:
                raise ValueError(f"Unable to detect subject column headers in {pdf_path}")

            data_rows = rows[header_row_idx + 1 :] if header_row_idx is not None else rows
            for row in data_rows:
                shared_qnum = _find_shared_qnum(row, subject_left_edge)
                col_tokens: dict[str, list[str]] = {}
                for w in row:
                    cx = (w[0] + w[2]) / 2.0
                    if shared_qnum is not None and cx < subject_left_edge:
                        continue
                    col_key = _assign_column(cx, current_bounds)
                    if col_key is not None:
                        col_tokens.setdefault(col_key, []).append(w[4])
                for col_key, tokens in col_tokens.items():
                    if col_key not in per_subject:
                        continue
                    parsed = _parse_column_row_tokens(tokens)
                    if parsed is None and shared_qnum is not None:
                        ans_only = _parse_answer_only_tokens(tokens)
                        if ans_only is not None:
                            parsed = (shared_qnum, ans_only)
                    if parsed is None:
                        continue
                    q_num, opts = parsed
                    if q_num in per_subject[col_key]:
                        raise ValueError(
                            f"Duplicate question number {q_num} for {col_key}"
                            + (f" ({year})" if year is not None else "")
                        )
                    per_subject[col_key][q_num] = opts
    finally:
        doc.close()

    mismatches: list[str] = []
    for key, expected in counts.items():
        actual = len(per_subject.get(key, {}))
        if actual != expected:
            mismatches.append(f"{key}: expected {expected}, got {actual}")
    if mismatches:
        raise ValueError(
            "CAP answer PDF question count mismatch"
            + (f" ({year})" if year is not None else "")
            + ": "
            + ", ".join(mismatches)
        )

    result: dict[str, dict[int, list[str]]] = {
        k: dict(sorted(v.items())) for k, v in per_subject.items()
    }
    if "english_reading" in result and "english_listening" in result:
        merged_english: dict[int, list[str]] = {}
        for q_num, opts in result["english_reading"].items():
            merged_english[q_num] = opts
        for q_num, opts in result["english_listening"].items():
            merged_english[q_num + LISTENING_NUMBER_OFFSET] = opts
        result["english"] = dict(sorted(merged_english.items()))

    return result


def parse_paper_pages(pdf_path: Path) -> list[dict[str, Any]]:
    reader = PdfReader(str(pdf_path))
    pages: list[dict[str, Any]] = []
    for idx, page in enumerate(reader.pages, start=1):
        pages.append({"page": idx, "text": (page.extract_text() or "").strip()})
    return pages


def _format_answer_key_doc(
    subject: str,
    year: int,
    answers: dict[int, list[str]],
    source_url: str,
    retrieved_at: str,
    note: str | None = None,
) -> dict[str, Any]:
    formatted: dict[str, Any] = {
        str(k): (v[0] if len(v) == 1 else v) for k, v in sorted(answers.items())
    }
    prov: dict[str, Any] = {"sourceUrl": source_url, "retrievedAt": retrieved_at}
    if note:
        prov["note"] = note
    return {
        "schemaVersion": 1,
        "subject": subject,
        "year": year,
        "tctePaperCode": None,
        "provenance": prov,
        "answers": formatted,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="下載並解析心測中心國中教育會考歷屆試題與 2 頁跨六科參考答案 PDF。"
    )
    parser.add_argument(
        "--subject",
        choices=sorted(CAP_SUBJECT_SLUGS),
        default=None,
        help="科目代碼 slug（解析試題本時必填）",
    )
    parser.add_argument("--year", required=True, type=int, help="民國學年度（例如 114）")
    parser.add_argument(
        "--sources",
        type=Path,
        default=DEFAULT_SOURCES_PATH,
        help="cap_sources.json 映射表路徑",
    )
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=DEFAULT_CACHE_DIR,
        help="暫存原始 PDF/ZIP 快取目錄（預設 tools/.cache_pdfs）",
    )
    parser.add_argument(
        "--no-download",
        action="store_true",
        help="僅讀取快取目錄檔案，不進行網路下載",
    )
    parser.add_argument(
        "--parse-answers",
        action="store_true",
        help="解析該年度 2 頁跨六科參考答案 PDF 並輸出 SHA-256",
    )
    parser.add_argument("--out", type=Path, default=None, help="輸出 JSON 路徑")
    args = parser.parse_args(argv)

    sources = load_cap_sources(args.sources)
    year_key = str(args.year)
    if year_key not in sources:
        raise ValueError(f"Year {args.year} not found in {args.sources}")
    year_entry = sources[year_key]
    files_map = year_entry["files"]

    if args.parse_answers:
        ans_path = resolve_cache_path(args.cache_dir, args.year, f"cap-{args.year}-answer.pdf")
        if not args.no_download:
            info = download_drive_file(
                files_map["answer"]["driveId"],
                ans_path,
                expected_kind="pdf",
            )
            ans_sha = info["sha256"]
        else:
            if not ans_path.is_file():
                raise FileNotFoundError(f"Missing cached answer PDF: {ans_path}")
            ans_sha = hashlib.sha256(ans_path.read_bytes()).hexdigest()

        parsed = parse_cap_answer_pdf(
            ans_path,
            year=args.year,
            expected_counts={
                k: v
                for k, v in year_entry.get("expectedCounts", EXPECTED_QUESTION_COUNTS).items()
                if k in EXPECTED_QUESTION_COUNTS
            },
        )
        payload = {
            "year": args.year,
            "answerPdfSha256": ans_sha,
            "counts": {k: len(v) for k, v in parsed.items()},
            "answers": {k: {str(qn): opts for qn, opts in v.items()} for k, v in parsed.items()},
        }
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            with args.out.open("w", encoding="utf-8", newline="\n") as fh:
                json.dump(payload, fh, ensure_ascii=False, indent=2)
                fh.write("\n")
        print(json.dumps({"year": args.year, "answerPdfSha256": ans_sha, "counts": payload["counts"]}, ensure_ascii=False))
        return 0

    if not args.subject:
        parser.error("--subject is required unless --parse-answers is given")

    source_key = "english_reading" if args.subject == "english" else args.subject
    paper_path = resolve_cache_path(args.cache_dir, args.year, f"{args.subject}-{args.year}-paper.pdf")
    if not args.no_download:
        download_drive_file(files_map[source_key]["driveId"], paper_path, expected_kind="pdf")
    elif not paper_path.is_file():
        raise FileNotFoundError(f"Missing cached paper PDF: {paper_path}")

    pages = parse_paper_pages(paper_path)
    out_path = args.out or paper_path.with_suffix(".extracted.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="\n") as fh:
        json.dump(
            {"subject": args.subject, "year": args.year, "pageCount": len(pages), "paperPages": pages},
            fh,
            ensure_ascii=False,
            indent=2,
        )
        fh.write("\n")
    print(json.dumps({"output": str(out_path), "subject": args.subject, "year": args.year, "pageCount": len(pages)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

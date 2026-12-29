from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable

DEFAULT_CACHE_DIR = Path(__file__).resolve().parent / ".cache_audio"
DEFAULT_OUTPUT_DIR = Path(__file__).resolve().parent / ".staging_audio"
DEFAULT_AUDIT_LOG = Path(__file__).resolve().parent / "audio_audit_log.csv"
DEFAULT_YEARS = (111, 112, 113, 114, 115)

MAX_AUDIO_BYTES = 2 * 1024 * 1024
EXPECTED_QUESTION_COUNT = 21
QUESTION_NUMBER_OFFSET = 100
DISCARDED_PREFIXES = frozenset({"01", "02", "03", "07", "16", "27"})
CLEAN_DIR_YEARS = frozenset({111, 112})

BUNDLE_VERSION_RE = re.compile(r"^[a-z0-9.\-_]+$")
OUTPUT_FILENAME_RE = re.compile(r"^[a-z0-9.\-_]+\.m4a$")
LEADING_PREFIX_RE = re.compile(r"^(\d{2})(?:\D|$)")

AUDIT_FIELDNAMES = (
    "subject",
    "year",
    "question_id",
    "source_file",
    "output_file",
    "status",
    "duration_sec",
    "bytes",
    "sha256",
    "spot_listen_verified",
    "note",
)


def validate_bundle_version(bundle_version: str) -> str:
    if (
        not bundle_version
        or ".." in bundle_version
        or "/" in bundle_version
        or "\\" in bundle_version
    ):
        raise ValueError(f"不安全的 bundleVersion：{bundle_version!r}")
    if not BUNDLE_VERSION_RE.match(bundle_version):
        raise ValueError(f"bundleVersion 格式不符：{bundle_version!r}")
    if bundle_version == "synthetic" or bundle_version.startswith("synthetic-"):
        raise ValueError(f"official 轉碼禁止使用 synthetic tag 前綴：{bundle_version!r}")
    return bundle_version


def resolve_safe_output_path(output_dir: Path, filename: str) -> Path:
    if not filename or ".." in filename or "/" in filename or "\\" in filename:
        raise ValueError(f"不安全的輸出檔名：{filename!r}")
    if not OUTPUT_FILENAME_RE.match(filename):
        raise ValueError(f"輸出檔名須為小寫 ASCII 並以 .m4a 結尾：{filename!r}")
    root_resolved = output_dir.resolve()
    target = (root_resolved / filename).resolve()
    if root_resolved not in target.parents:
        raise ValueError(f"輸出路徑逃逸 staging 目錄：{target}")
    return target


def validate_audio_size(size_bytes: int, path: Path) -> None:
    if isinstance(size_bytes, bool) or not isinstance(size_bytes, int):
        raise ValueError(f"檔案大小型別錯誤：{path} ({size_bytes!r})")
    if size_bytes <= 0 or size_bytes > MAX_AUDIO_BYTES:
        raise ValueError(
            f"音檔大小超出限制（須為 1..{MAX_AUDIO_BYTES} bytes）：{path} ({size_bytes} bytes)"
        )


def _extract_prefix(filename: str) -> str | None:
    match = LEADING_PREFIX_RE.match(filename)
    return match.group(1) if match else None


def _rel_posix(path: Path, base: Path) -> str:
    return path.resolve().relative_to(base.resolve()).as_posix()


def _sort_key_by_prefix(path: Path) -> tuple[int, str]:
    prefix = _extract_prefix(path.name)
    if prefix is not None:
        return (int(prefix), path.name)
    return (9999, path.name)


def build_transcode_plan(
    *,
    cache_dir: Path,
    output_dir: Path,
    years: list[int] | tuple[int, ...],
    bundle_version: str,
) -> list[dict[str, Any]]:
    validate_bundle_version(bundle_version)
    cache_root = cache_dir.resolve()
    plan: list[dict[str, Any]] = []

    for year in years:
        year_dir = cache_root / str(year)
        if not year_dir.is_dir():
            raise FileNotFoundError(f"找不到 {year} 年音檔快取目錄：{year_dir}")

        if year in CLEAN_DIR_YEARS:
            clean_dir = year_dir / "clean"
            if not clean_dir.is_dir():
                raise FileNotFoundError(f"找不到 {year} 年 clean/ 目錄：{clean_dir}")

            root_mp3s = sorted(
                (p for p in year_dir.iterdir() if p.is_file() and p.suffix.lower() == ".mp3"),
                key=_sort_key_by_prefix,
            )
            for root_file in root_mp3s:
                prefix = _extract_prefix(root_file.name)
                if prefix in DISCARDED_PREFIXES:
                    plan.append(
                        {
                            "subject": "english",
                            "year": year,
                            "question_id": "",
                            "audio_id": "",
                            "source": "official",
                            "source_path": root_file,
                            "source_file": _rel_posix(root_file, cache_root),
                            "output_path": None,
                            "output_file": "",
                            "manifest_path": "",
                            "status": "discarded_intro_transition",
                            "note": f"捨棄官方說明／轉場檔（前綴 {prefix}，D-07）",
                        }
                    )

            question_files: list[Path] = []
            for idx in range(1, EXPECTED_QUESTION_COUNT + 1):
                candidate = clean_dir / f"q{idx:02d}.mp3"
                if not candidate.is_file():
                    raise FileNotFoundError(f"缺少 {year} 年聽力音檔：{candidate}")
                question_files.append(candidate)
        else:
            all_mp3s = sorted(
                (p for p in year_dir.iterdir() if p.is_file() and p.suffix.lower() == ".mp3"),
                key=_sort_key_by_prefix,
            )
            question_files = []
            for mp3_file in all_mp3s:
                prefix = _extract_prefix(mp3_file.name)
                if prefix in DISCARDED_PREFIXES:
                    plan.append(
                        {
                            "subject": "english",
                            "year": year,
                            "question_id": "",
                            "audio_id": "",
                            "source": "official",
                            "source_path": mp3_file,
                            "source_file": _rel_posix(mp3_file, cache_root),
                            "output_path": None,
                            "output_file": "",
                            "manifest_path": "",
                            "status": "discarded_intro_transition",
                            "note": f"捨棄官方說明／轉場檔（前綴 {prefix}，D-07）",
                        }
                    )
                else:
                    question_files.append(mp3_file)

            if len(question_files) != EXPECTED_QUESTION_COUNT:
                raise ValueError(
                    f"{year} 年試題音檔數量異常：預期 {EXPECTED_QUESTION_COUNT} 題，實際 {len(question_files)} 題"
                )

        for idx, src_path in enumerate(question_files, start=1):
            qnum = QUESTION_NUMBER_OFFSET + idx
            question_id = f"english-{year}-{qnum}"
            audio_id = f"audio-official-{question_id}"
            output_file = f"{audio_id}.m4a"
            output_path = resolve_safe_output_path(output_dir, output_file)
            manifest_path = f"cap-audio-{bundle_version}/{output_file}"
            plan.append(
                {
                    "subject": "english",
                    "year": year,
                    "question_id": question_id,
                    "audio_id": audio_id,
                    "source": "official",
                    "source_path": src_path,
                    "source_file": _rel_posix(src_path, cache_root),
                    "output_path": output_path,
                    "output_file": output_file,
                    "manifest_path": manifest_path,
                    "status": "included",
                    "note": "",
                }
            )

    return plan


def verify_ffmpeg_available() -> tuple[str, str]:
    ffmpeg_bin = shutil.which("ffmpeg")
    ffprobe_bin = shutil.which("ffprobe")
    if not ffmpeg_bin or not ffprobe_bin:
        missing = []
        if not ffmpeg_bin:
            missing.append("ffmpeg")
        if not ffprobe_bin:
            missing.append("ffprobe")
        raise RuntimeError(
            f"找不到必要工具：{', '.join(missing)}。請先執行 winget install Gyan.FFmpeg 並重開終端機。"
        )
    ffmpeg_ver = subprocess.run(
        [ffmpeg_bin, "-version"], check=True, capture_output=True, text=True, encoding="utf-8", errors="replace"
    ).stdout.splitlines()[0]
    ffprobe_ver = subprocess.run(
        [ffprobe_bin, "-version"], check=True, capture_output=True, text=True, encoding="utf-8", errors="replace"
    ).stdout.splitlines()[0]
    return ffmpeg_ver, ffprobe_ver


def ffprobe_duration_sec(audio_path: Path) -> float:
    proc = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(audio_path),
        ],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    raw = proc.stdout.strip()
    if not raw:
        raise ValueError(f"ffprobe 未回傳時長：{audio_path}")
    return float(raw)


def ffmpeg_transcode_file(src_path: Path, dst_path: Path) -> float:
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(src_path),
            "-ac",
            "1",
            "-ar",
            "44100",
            "-c:a",
            "aac",
            "-b:a",
            "64k",
            "-movflags",
            "+faststart",
            str(dst_path),
        ],
        check=True,
        capture_output=True,
    )
    return ffprobe_duration_sec(dst_path)


def write_audit_log(audit_log_path: Path, rows: list[dict[str, Any]]) -> None:
    audit_log_path.parent.mkdir(parents=True, exist_ok=True)
    with audit_log_path.open("w", encoding="utf-8", newline="\n") as fh:
        writer = csv.DictWriter(fh, fieldnames=AUDIT_FIELDNAMES, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in AUDIT_FIELDNAMES})


def sha256_bytes_and_digest(path: Path) -> tuple[str, int]:
    raw = path.read_bytes()
    return hashlib.sha256(raw).hexdigest(), len(raw)


def run_transcode(
    *,
    cache_dir: Path,
    output_dir: Path,
    years: list[int] | tuple[int, ...],
    bundle_version: str,
    audio_manifest_out: Path | None = None,
    audit_log_path: Path = DEFAULT_AUDIT_LOG,
    transcoder: Callable[[Path, Path], float] = ffmpeg_transcode_file,
) -> dict[str, dict[str, Any]]:
    plan = build_transcode_plan(
        cache_dir=cache_dir,
        output_dir=output_dir,
        years=years,
        bundle_version=bundle_version,
    )
    output_dir.mkdir(parents=True, exist_ok=True)

    manifest_entries: dict[str, dict[str, Any]] = {}
    audit_rows: list[dict[str, Any]] = []

    for item in plan:
        if item["status"] != "included":
            audit_rows.append(
                {
                    "subject": item["subject"],
                    "year": item["year"],
                    "question_id": "",
                    "source_file": item["source_file"],
                    "output_file": "",
                    "status": item["status"],
                    "duration_sec": "",
                    "bytes": "",
                    "sha256": "",
                    "spot_listen_verified": "n/a",
                    "note": item["note"],
                }
            )
            continue

        src_path: Path = item["source_path"]
        dst_path: Path = item["output_path"]
        duration_sec = transcoder(src_path, dst_path)
        sha256_hex, size_bytes = sha256_bytes_and_digest(dst_path)
        try:
            validate_audio_size(size_bytes, dst_path)
        except ValueError:
            if dst_path.exists():
                dst_path.unlink()
            raise

        manifest_entries[item["manifest_path"]] = {
            "id": item["audio_id"],
            "ownerType": "question",
            "ownerId": item["question_id"],
            "kind": "audio",
            "source": "official",
            "subject": item["subject"],
            "year": item["year"],
            "sha256": sha256_hex,
            "bytes": size_bytes,
        }
        audit_rows.append(
            {
                "subject": item["subject"],
                "year": item["year"],
                "question_id": item["question_id"],
                "source_file": item["source_file"],
                "output_file": item["output_file"],
                "status": "included",
                "duration_sec": f"{duration_sec:.2f}",
                "bytes": size_bytes,
                "sha256": sha256_hex,
                "spot_listen_verified": "pending",
                "note": item["note"],
            }
        )

    write_audit_log(audit_log_path, audit_rows)

    if audio_manifest_out is not None:
        audio_manifest_out.parent.mkdir(parents=True, exist_ok=True)
        with audio_manifest_out.open("w", encoding="utf-8", newline="\n") as fh:
            json.dump(manifest_entries, fh, ensure_ascii=False, indent=2, sort_keys=True)
            fh.write("\n")

    return manifest_entries


def _parse_years(raw: str) -> list[int]:
    years: list[int] = []
    for token in raw.split(","):
        stripped = token.strip()
        if not stripped:
            continue
        years.append(int(stripped))
    if not years:
        raise ValueError("--years 不可為空")
    return years


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="將 111–115 會考官方英語聽力 MP3 轉碼為 AAC-LC mono 64kbps .m4a 並產出稽核紀錄"
    )
    parser.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--years", default=",".join(str(y) for y in DEFAULT_YEARS))
    parser.add_argument("--bundle-version", default="")
    parser.add_argument("--audio-manifest-out", type=Path, default=None)
    parser.add_argument("--audit-log", type=Path, default=DEFAULT_AUDIT_LOG)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--verify-ffmpeg", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.verify_ffmpeg:
        try:
            ffmpeg_ver, ffprobe_ver = verify_ffmpeg_available()
        except Exception as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
        print(f"ffmpeg: {ffmpeg_ver}")
        print(f"ffprobe: {ffprobe_ver}")
        if not args.bundle_version and not args.dry_run:
            return 0

    if not args.bundle_version:
        print("ERROR: 請提供 --bundle-version（例如 2026.12.30.1）", file=sys.stderr)
        return 2

    years = _parse_years(args.years)

    if args.dry_run:
        plan = build_transcode_plan(
            cache_dir=args.cache_dir,
            output_dir=args.output_dir,
            years=years,
            bundle_version=args.bundle_version,
        )
        included = [item for item in plan if item["status"] == "included"]
        discarded = [item for item in plan if item["status"] == "discarded_intro_transition"]
        print(f"DRY RUN: included={len(included)}, discarded={len(discarded)}")
        for item in plan:
            if item["status"] == "included":
                print(f"[INCLUDE] {item['source_file']} -> {item['manifest_path']}")
            else:
                print(f"[DISCARD] {item['source_file']} ({item['note']})")
        return 0

    try:
        verify_ffmpeg_available()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    entries = run_transcode(
        cache_dir=args.cache_dir,
        output_dir=args.output_dir,
        years=years,
        bundle_version=args.bundle_version,
        audio_manifest_out=args.audio_manifest_out,
        audit_log_path=args.audit_log,
    )
    print(f"TRANSCODE COMPLETE: {len(entries)} files written to {args.output_dir}")
    if args.audio_manifest_out is not None:
        print(f"AUDIO MANIFEST: {args.audio_manifest_out}")
    print(f"AUDIT LOG: {args.audit_log}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

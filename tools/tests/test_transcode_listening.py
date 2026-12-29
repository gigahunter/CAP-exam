from __future__ import annotations

import csv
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
import transcode_listening


def _touch_mp3(path: Path, payload: bytes = b"fake-mp3") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)


def _create_mock_cache(root: Path) -> None:
    for idx in range(1, 22):
        _touch_mp3(root / "111" / "clean" / f"q{idx:02d}.mp3")

    for prefix in ("01", "02", "03", "07", "16", "27"):
        _touch_mp3(root / "112" / f"{prefix} ╜╨└╦¼d╕╒├DÑ╗.mp3")
    for prefix in ("04", "05", "06", "08", "09", "10", "11", "12", "13", "14", "15",
                   "17", "18", "19", "20", "21", "22", "23", "24", "25", "26"):
        _touch_mp3(root / "112" / f"{prefix} ▓─├D.mp3")
    for idx in range(1, 22):
        _touch_mp3(root / "112" / "clean" / f"q{idx:02d}.mp3")

    q_prefixes = (
        "04", "05", "06", "08", "09", "10", "11", "12", "13", "14", "15",
        "17", "18", "19", "20", "21", "22", "23", "24", "25", "26",
    )
    for prefix in ("01", "02", "03", "07", "16", "27"):
        _touch_mp3(root / "113" / f"{prefix} 說明.mp3")
        _touch_mp3(root / "114" / f"{prefix} 說明.mp3")
        _touch_mp3(root / "115" / f"{prefix}.mp3")
    for i, prefix in enumerate(q_prefixes, start=1):
        _touch_mp3(root / "113" / f"{prefix} 第{i}題.mp3")
        _touch_mp3(root / "114" / f"{prefix} 第{i}題.mp3")
        _touch_mp3(root / "115" / f"{prefix}_q{i:02d}.mp3")


class TranscodeListeningTest(unittest.TestCase):
    def test_dry_run_maps_105_included_and_24_discarded(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cache_dir = Path(tmp) / "cache"
            out_dir = Path(tmp) / "staging"
            audit_path = Path(tmp) / "audio_audit_log.csv"
            _create_mock_cache(cache_dir)

            plan = transcode_listening.build_transcode_plan(
                cache_dir=cache_dir,
                output_dir=out_dir,
                years=[111, 112, 113, 114, 115],
                bundle_version="2026.12.30.1",
            )
            included = [item for item in plan if item["status"] == "included"]
            discarded = [item for item in plan if item["status"] == "discarded_intro_transition"]

            self.assertEqual(len(included), 105)
            self.assertEqual(len(discarded), 24)

            expected_sample = "cap-audio-2026.12.30.1/audio-official-english-113-101.m4a"
            manifest_paths = {item["manifest_path"] for item in included}
            self.assertIn(expected_sample, manifest_paths)
            self.assertIn(
                "cap-audio-2026.12.30.1/audio-official-english-111-121.m4a",
                manifest_paths,
            )
            self.assertIn(
                "cap-audio-2026.12.30.1/audio-official-english-112-101.m4a",
                manifest_paths,
            )
            for item in included:
                self.assertEqual(item["source"], "official")
                self.assertRegex(
                    item["output_file"],
                    r"^audio-official-english-11[1-5]-1(0[1-9]|1[0-9]|2[01])\.m4a$",
                )
            for item in included:
                if item["year"] in (111, 112):
                    self.assertIn("clean", Path(item["source_file"]).parts)

            rc = transcode_listening.main(
                [
                    "--cache-dir",
                    str(cache_dir),
                    "--output-dir",
                    str(out_dir),
                    "--years",
                    "111,112,113,114,115",
                    "--bundle-version",
                    "2026.12.30.1",
                    "--audit-log",
                    str(audit_path),
                    "--dry-run",
                ]
            )
            self.assertEqual(rc, 0)
            self.assertFalse(out_dir.exists())

    def test_resolve_safe_output_path_blocks_escape(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "staging"
            safe = transcode_listening.resolve_safe_output_path(
                out_dir, "audio-official-english-113-101.m4a"
            )
            self.assertEqual(safe, (out_dir.resolve() / "audio-official-english-113-101.m4a"))

            for bad in (
                "../escape.m4a",
                "sub/dir.m4a",
                "..\\escape.m4a",
                "audio-official-english-113-101.mp3",
                "",
            ):
                with self.assertRaises(ValueError, msg=bad):
                    transcode_listening.resolve_safe_output_path(out_dir, bad)

            with self.assertRaises(ValueError):
                transcode_listening.validate_bundle_version("../bad")
            with self.assertRaises(ValueError):
                transcode_listening.validate_bundle_version("2026/12/30")
            with self.assertRaises(ValueError):
                transcode_listening.validate_bundle_version("synthetic-2026.12.30.1")

    def test_validate_audio_size_rejects_empty_and_over_2mib(self) -> None:
        transcode_listening.validate_audio_size(1, Path("ok.m4a"))
        transcode_listening.validate_audio_size(2097152, Path("limit.m4a"))

        with self.assertRaises(ValueError):
            transcode_listening.validate_audio_size(0, Path("empty.m4a"))
        with self.assertRaises(ValueError):
            transcode_listening.validate_audio_size(2097153, Path("too_big.m4a"))

    def test_build_manifest_with_official_manifest_output_validates_schema(self) -> None:
        manifest_schema = json.loads(
            (SCHEMAS_DIR / "manifest.schema.json").read_text(encoding="utf-8")
        )
        with tempfile.TemporaryDirectory() as tmp:
            cache_dir = Path(tmp) / "cache"
            out_dir = Path(tmp) / "staging"
            repo_dir = Path(tmp) / "repo"
            audit_path = Path(tmp) / "audio_audit_log.csv"
            audio_manifest_path = out_dir / "official_manifest.json"
            _create_mock_cache(cache_dir)

            subjects_path = repo_dir / "data" / "subjects.json"
            subjects_path.parent.mkdir(parents=True, exist_ok=True)
            subjects_path.write_text(
                json.dumps(
                    {
                        "schemaVersion": 1,
                        "subjects": [
                            {
                                "slug": "english",
                                "nameZh": "英語",
                                "shortNameZh": "英",
                                "tcteCode": "ENG",
                            }
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            def fake_transcoder(src: Path, dst: Path) -> float:
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(b"m4a-" + src.name.encode("utf-8", errors="replace"))
                return 18.5

            entries = transcode_listening.run_transcode(
                cache_dir=cache_dir,
                output_dir=out_dir,
                years=[111, 112, 113, 114, 115],
                bundle_version="2026.12.30.1",
                audio_manifest_out=audio_manifest_path,
                audit_log_path=audit_path,
                transcoder=fake_transcoder,
            )
            self.assertEqual(len(entries), 105)
            self.assertTrue(audio_manifest_path.is_file())
            self.assertTrue(audit_path.is_file())

            with audit_path.open("r", encoding="utf-8", newline="") as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(len(rows), 129)
            inc_rows = [r for r in rows if r["status"] == "included"]
            disc_rows = [r for r in rows if r["status"] == "discarded_intro_transition"]
            self.assertEqual(len(inc_rows), 105)
            self.assertEqual(len(disc_rows), 24)
            self.assertTrue(all(r["spot_listen_verified"] == "pending" for r in inc_rows))
            self.assertTrue(all(r["duration_sec"] == "18.50" for r in inc_rows))

            raw_manifest: dict[str, Any] = json.loads(
                audio_manifest_path.read_text(encoding="utf-8")
            )
            sample_key = "cap-audio-2026.12.30.1/audio-official-english-113-101.m4a"
            self.assertEqual(
                set(raw_manifest[sample_key].keys()),
                {
                    "id",
                    "ownerType",
                    "ownerId",
                    "kind",
                    "source",
                    "subject",
                    "year",
                    "sha256",
                    "bytes",
                },
            )

            built = build_manifest.build_manifest(
                repo_dir,
                bundle_version="2026.12.30.1",
                audio_manifest_paths=[audio_manifest_path],
            )
            validator = jsonschema.Draft7Validator(manifest_schema)
            self.assertEqual(list(validator.iter_errors(built)), [])
            for key in raw_manifest:
                entry = built["files"][key]
                self.assertEqual(
                    set(entry.keys()),
                    {"kind", "source", "subject", "year", "sha256", "bytes"},
                )
                self.assertNotIn("id", entry)
                self.assertNotIn("ownerType", entry)
                self.assertNotIn("ownerId", entry)


if __name__ == "__main__":
    unittest.main()

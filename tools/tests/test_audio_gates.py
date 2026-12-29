from __future__ import annotations

import hashlib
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
import validate_qbank

SHA_A = "a" * 64


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def _load_schema(name: str) -> dict[str, Any]:
    return json.loads((SCHEMAS_DIR / name).read_text(encoding="utf-8"))


def _make_manifest(files_extra: dict[str, dict[str, Any]] | None = None) -> tuple[dict[str, Any], bytes]:
    subjects_bytes = json.dumps(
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
    ).encode("utf-8")
    files: dict[str, dict[str, Any]] = {
        "data/subjects.json": {
            "kind": "subjects",
            "sha256": hashlib.sha256(subjects_bytes).hexdigest(),
            "bytes": len(subjects_bytes),
        }
    }
    if files_extra:
        files.update(files_extra)
    manifest = {
        "schemaVersion": 1,
        "bundleVersion": "2026.12.30.1",
        "generatedAt": "2026-12-30T00:00:00Z",
        "minAppSchemaVersion": 11,
        "subjects": [
            {
                "slug": "english",
                "nameZh": "英語",
                "shortNameZh": "英",
                "tcteCode": "ENG",
                "availableYears": [113],
                "questionCount": 21,
            }
        ],
        "files": files,
    }
    return manifest, subjects_bytes


class AudioGatesTest(unittest.TestCase):
    def test_parse_audio_path_accepts_legacy_synthetic_and_flat_release(self) -> None:
        legacy = validate_qbank.parse_audio_path("assets/audio/english/113/english-113-101.m4a")
        self.assertEqual(
            legacy,
            {
                "subject": "english",
                "year": 113,
                "fileId": "english-113-101",
                "source": "official",
                "releaseTag": None,
            },
        )
        synthetic = validate_qbank.parse_audio_path(
            "assets/audio-synthetic/english/113/english-113-112.m4a"
        )
        self.assertEqual(
            synthetic,
            {
                "subject": "english",
                "year": 113,
                "fileId": "english-113-112",
                "source": "synthetic",
                "releaseTag": None,
            },
        )
        rel_off = validate_qbank.parse_audio_path(
            "cap-audio-2026.12.30.1/audio-official-english-113-101.m4a"
        )
        self.assertEqual(
            rel_off,
            {
                "subject": "english",
                "year": 113,
                "fileId": "101",
                "source": "official",
                "releaseTag": "cap-audio-2026.12.30.1",
            },
        )
        rel_syn_tag = validate_qbank.parse_audio_path(
            "cap-audio-synthetic-2026.12.30.1/audio-synthetic-english-113-112.m4a"
        )
        self.assertEqual(rel_syn_tag["source"], "synthetic")
        self.assertEqual(rel_syn_tag["releaseTag"], "cap-audio-synthetic-2026.12.30.1")

        rel_hyphen = validate_qbank.parse_audio_path(
            "cap-audio-2026.12.30.1/audio-official-math-a-113-101-114.m4a"
        )
        self.assertEqual(rel_hyphen["subject"], "math-a")
        self.assertEqual(rel_hyphen["year"], 113)
        self.assertEqual(rel_hyphen["fileId"], "101-114")

        self.assertEqual(
            build_manifest.parse_audio_path(
                "cap-audio-2026.12.30.1/audio-official-english-113-101.m4a"
            ),
            rel_off,
        )

    def test_parse_audio_path_rejects_nested_traversal_and_tag_mismatch(self) -> None:
        bad_paths = [
            "cap-audio-2026.12.30.1/113/english-113-101.m4a",
            "cap-audio-2026.12.30.1/../audio-official-english-113-101.m4a",
            "cap-audio-2026.12.30.1\\audio-official-english-113-101.m4a",
            "cap-audio-2026.12.30.1/audio-official-english-113-101.mp3",
            "cap-audio-synthetic-2026.12.30.1/audio-official-english-113-101.m4a",
            "cap-audio-synthetic/audio-official-english-113-101.m4a",
        ]
        for path in bad_paths:
            self.assertIsNone(validate_qbank.parse_audio_path(path), msg=path)
            self.assertIsNone(build_manifest.parse_audio_path(path), msg=path)

    def test_questions_schema_audio_ref_fields_and_bounds(self) -> None:
        qs = _load_schema("questions.schema.json")
        audio_ref = qs["definitions"]["audioRef"]
        validator = jsonschema.Draft7Validator(
            {"$ref": "#/definitions/audioRef", "definitions": qs["definitions"]}
        )
        valid_obj = {
            "id": "aud-113-101",
            "path": "cap-audio-2026.12.30.1/audio-official-english-113-101.m4a",
            "sha256": SHA_A,
            "bytes": 1024,
            "source": "official",
            "ownerType": "question",
            "ownerId": "english-113-101",
        }
        self.assertEqual(list(validator.iter_errors(valid_obj)), [])

        valid_syn = {
            "id": "aud-113-112",
            "path": "assets/audio-synthetic/english/113/english-113-112.m4a",
            "sha256": SHA_A,
            "bytes": 2097152,
            "source": "synthetic",
        }
        self.assertEqual(list(validator.iter_errors(valid_syn)), [])

        for missing_key in ("id", "bytes", "source"):
            bad = dict(valid_obj)
            bad.pop(missing_key)
            self.assertTrue(list(validator.iter_errors(bad)), msg=missing_key)

        too_big = dict(valid_obj, bytes=2097153)
        self.assertTrue(list(validator.iter_errors(too_big)))

        extra_field = dict(valid_obj, unexpected="x")
        self.assertTrue(list(validator.iter_errors(extra_field)))

        nested_rel = dict(
            valid_obj, path="cap-audio-2026.12.30.1/113/english-113-101.m4a"
        )
        self.assertTrue(list(validator.iter_errors(nested_rel)))

        self.assertEqual(audio_ref["additionalProperties"], False)

    def test_manifest_skips_audio_disk_check_and_enforces_d06(self) -> None:
        manifest_schema = _load_schema("manifest.schema.json")
        rel_off = "cap-audio-2026.12.30.1/audio-official-english-113-101.m4a"
        rel_syn = "cap-audio-2026.12.30.1/audio-synthetic-english-113-112.m4a"
        rel_bad_tag = "cap-audio-synthetic-2026.12.30.1/audio-official-english-113-101.m4a"

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest, subjects_bytes = _make_manifest(
                {
                    rel_off: {
                        "kind": "audio",
                        "source": "official",
                        "subject": "english",
                        "year": 113,
                        "sha256": SHA_A,
                        "bytes": 1024,
                    },
                    rel_syn: {
                        "kind": "audio",
                        "source": "synthetic",
                        "subject": "english",
                        "year": 113,
                        "sha256": SHA_A,
                        "bytes": 1024,
                    },
                }
            )
            (root / "data").mkdir(parents=True, exist_ok=True)
            (root / "data" / "subjects.json").write_bytes(subjects_bytes)
            _write_json(root / "manifest.json", manifest)
            errors: list[str] = []
            validate_qbank.validate_manifest_and_files(
                root, manifest_schema, {"english"}, strict=True, errors=errors
            )
            self.assertEqual(errors, [])

            mismatch_manifest, _ = _make_manifest(
                {
                    rel_syn: {
                        "kind": "audio",
                        "source": "official",
                        "subject": "english",
                        "year": 113,
                        "sha256": SHA_A,
                        "bytes": 1024,
                    }
                }
            )
            _write_json(root / "manifest.json", mismatch_manifest)
            errors_mismatch: list[str] = []
            validate_qbank.validate_manifest_and_files(
                root, manifest_schema, {"english"}, strict=True, errors=errors_mismatch
            )
            self.assertTrue(any("不一致" in e for e in errors_mismatch), errors_mismatch)

            bad_tag_manifest, _ = _make_manifest(
                {
                    rel_bad_tag: {
                        "kind": "audio",
                        "source": "official",
                        "subject": "english",
                        "year": 113,
                        "sha256": SHA_A,
                        "bytes": 1024,
                    }
                }
            )
            _write_json(root / "manifest.json", bad_tag_manifest)
            errors_bad_tag: list[str] = []
            validate_qbank.validate_manifest_and_files(
                root, manifest_schema, {"english"}, strict=True, errors=errors_bad_tag
            )
            self.assertTrue(errors_bad_tag)

    def test_audio_staging_dir_verifies_sha_and_bytes(self) -> None:
        manifest_schema = _load_schema("manifest.schema.json")
        payload = b"fake-m4a-content-for-hash-check"
        digest = hashlib.sha256(payload).hexdigest()
        rel_off = "cap-audio-2026.12.30.1/audio-official-english-113-101.m4a"

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            staging = Path(tmp) / "staging"
            staging.mkdir(parents=True, exist_ok=True)
            (staging / "audio-official-english-113-101.m4a").write_bytes(payload)

            manifest, subjects_bytes = _make_manifest(
                {
                    rel_off: {
                        "kind": "audio",
                        "source": "official",
                        "subject": "english",
                        "year": 113,
                        "sha256": digest,
                        "bytes": len(payload),
                    }
                }
            )
            (root / "data").mkdir(parents=True, exist_ok=True)
            (root / "data" / "subjects.json").write_bytes(subjects_bytes)
            _write_json(root / "manifest.json", manifest)

            errors_ok: list[str] = []
            validate_qbank.validate_manifest_and_files(
                root,
                manifest_schema,
                {"english"},
                strict=True,
                errors=errors_ok,
                audio_staging_dir=staging,
            )
            self.assertEqual(errors_ok, [])

            (staging / "audio-official-english-113-101.m4a").write_bytes(b"corrupted" * 3)
            errors_bad: list[str] = []
            validate_qbank.validate_manifest_and_files(
                root,
                manifest_schema,
                {"english"},
                strict=True,
                errors=errors_bad,
                audio_staging_dir=staging,
            )
            self.assertTrue(any("sha256 不符" in e for e in errors_bad), errors_bad)

    def test_build_manifest_audio_manifest_projects_file_entry_keys(self) -> None:
        manifest_schema = _load_schema("manifest.schema.json")
        rel_off = "cap-audio-2026.12.30.1/audio-official-english-113-101.m4a"

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            _write_json(
                root / "data" / "subjects.json",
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
            )
            audio_manifest = Path(tmp) / "audio_manifest.json"
            _write_json(
                audio_manifest,
                {
                    rel_off: {
                        "id": "aud-113-101",
                        "ownerType": "question",
                        "ownerId": "english-113-101",
                        "kind": "audio",
                        "source": "official",
                        "subject": "english",
                        "year": 113,
                        "sha256": SHA_A,
                        "bytes": 4096,
                    }
                },
            )
            manifest = build_manifest.build_manifest(
                root,
                bundle_version="2026.12.30.1",
                audio_manifest_paths=[audio_manifest],
            )
            self.assertEqual(
                set(manifest["files"][rel_off].keys()),
                {"kind", "source", "subject", "year", "sha256", "bytes"},
            )
            validator = jsonschema.Draft7Validator(manifest_schema)
            self.assertEqual(list(validator.iter_errors(manifest)), [])

            bad_audio_manifest = Path(tmp) / "bad_audio_manifest.json"
            _write_json(
                bad_audio_manifest,
                {
                    "cap-audio-synthetic-2026.12.30.1/audio-official-english-113-101.m4a": {
                        "kind": "audio",
                        "source": "official",
                        "subject": "english",
                        "year": 113,
                        "sha256": SHA_A,
                        "bytes": 4096,
                    }
                },
            )
            with self.assertRaises(ValueError):
                build_manifest.build_manifest(
                    root,
                    bundle_version="2026.12.30.1",
                    audio_manifest_paths=[bad_audio_manifest],
                )


if __name__ == "__main__":
    unittest.main()

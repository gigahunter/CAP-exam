from __future__ import annotations

import base64
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
TOOLS_DIR = REPO_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import build_manifest
import tts_listening
import validate_qbank


def _load_113_question(question_id: str) -> dict:
    doc = json.loads(
        (REPO_ROOT / "data" / "questions" / "english" / "113.json").read_text(
            encoding="utf-8"
        )
    )
    for q in doc["questions"]:
        if q["id"] == question_id:
            return q
    raise AssertionError(f"找不到題目：{question_id}")


class _FakeHttpResponse:
    def __init__(self, body: bytes) -> None:
        self._body = body

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> _FakeHttpResponse:
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        return None


class TtsListeningTest(unittest.TestCase):
    def test_extract_listening_script_113_112_dialogue(self) -> None:
        q = _load_113_question("english-113-112")
        turns = tts_listening.extract_listening_script(q["stemMd"])
        self.assertEqual(len(turns), 9)
        self.assertEqual(turns[0]["speaker"], "Man")
        self.assertEqual(turns[0]["role"], "male")
        self.assertTrue(turns[0]["text"].startswith("Why isn't the coffee machine working?"))
        self.assertEqual(turns[1]["speaker"], "Woman")
        self.assertEqual(turns[1]["role"], "female")
        self.assertEqual(turns[-1]["speaker"], "Question")
        self.assertEqual(turns[-1]["role"], "question")
        self.assertEqual(turns[-1]["text"], "Why is the coffee machine not working?")
        for turn in turns:
            self.assertNotIn("【播放內容】", turn["text"])
            self.assertNotIn("請依據", turn["text"])
            self.assertFalse(turn["text"].startswith("Man:"))
            self.assertFalse(turn["text"].startswith("Woman:"))
            self.assertFalse(turn["text"].startswith("Question:"))

    def test_extract_listening_script_113_117_monologue(self) -> None:
        q = _load_113_question("english-113-117")
        turns = tts_listening.extract_listening_script(q["stemMd"])
        self.assertEqual(len(turns), 2)
        self.assertEqual(turns[0]["speaker"], "Woman")
        self.assertEqual(turns[0]["role"], "female")
        self.assertIn("Ping-Ping invited me", turns[0]["text"])
        self.assertIn("Chinese New Year's dinner", turns[0]["text"])
        self.assertEqual(turns[1]["speaker"], "Question")
        self.assertEqual(turns[1]["role"], "question")
        self.assertEqual(turns[1]["text"], "What is the woman mainly talking about?")

    def test_extract_listening_script_all_111_to_115_clean(self) -> None:
        for year in (111, 112, 113, 114, 115):
            doc = json.loads(
                (REPO_ROOT / "data" / "questions" / "english" / f"{year}.json").read_text(
                    encoding="utf-8"
                )
            )
            listening = [q for q in doc["questions"] if q.get("sectionNumber") == 2]
            self.assertEqual(len(listening), 21, msg=f"year={year}")
            for q in listening:
                turns = tts_listening.extract_listening_script(q["stemMd"])
                self.assertGreaterEqual(len(turns), 1, msg=q["id"])
                for turn in turns:
                    self.assertNotIn("【播放內容】", turn["text"], msg=q["id"])
                    self.assertNotIn("請選出", turn["text"], msg=q["id"])
                    self.assertNotIn("請依據", turn["text"], msg=q["id"])
                    self.assertTrue(turn["text"].strip(), msg=q["id"])

    def test_extract_listening_script_supports_all_speaker_labels(self) -> None:
        stem = (
            "【播放內容】\n"
            "Boy: Hi.\n"
            "Girl: Hello.\n"
            "Host: Welcome.\n"
            "Man 1: First.\n"
            "Man 2: Second.\n"
            "Man: Third.\n"
            "Woman: Fourth.\n"
            "Question: Who spoke?\n\n"
            "（請依據所聽到的對話內容，選出一個最適合的答案。）"
        )
        turns = tts_listening.extract_listening_script(stem)
        self.assertEqual(
            [(t["speaker"], t["role"]) for t in turns],
            [
                ("Boy", "male"),
                ("Girl", "female"),
                ("Host", "male"),
                ("Man 1", "male"),
                ("Man 2", "narrator"),
                ("Man", "male"),
                ("Woman", "female"),
                ("Question", "question"),
            ],
        )

    def test_escape_ssml_text_prevents_injection_and_normalizes_quotes(self) -> None:
        raw = "He said “<b>&test</b>” — it’s <break time='99s'/>."
        escaped = tts_listening.escape_ssml_text(raw)
        self.assertEqual(
            escaped,
            'He said "&lt;b&gt;&amp;test&lt;/b&gt;" - it\'s &lt;break time=\'99s\'/&gt;.',
        )
        ssml_google = tts_listening.build_turn_ssml(
            raw,
            provider="google",
            voice="en-US-Chirp3-HD-Charon",
            speaking_rate=0.95,
        )
        self.assertIn("&lt;b&gt;&amp;test&lt;/b&gt;", ssml_google)
        self.assertNotIn("<b>", ssml_google)
        self.assertNotIn("<break", ssml_google)

        ssml_azure = tts_listening.build_turn_ssml(
            raw,
            provider="azure",
            voice="en-US-GuyNeural",
            speaking_rate=0.95,
        )
        self.assertIn("<prosody rate='-5%'>", ssml_azure)
        self.assertIn("&lt;b&gt;&amp;test&lt;/b&gt;", ssml_azure)
        self.assertNotIn("<b>", ssml_azure)

    def test_google_request_uses_header_and_chirp3_defaults(self) -> None:
        captured: dict = {}
        fake_wav = b"RIFF-fake-google-wav"

        def fake_opener(req, timeout=60):
            captured["url"] = req.full_url
            captured["headers"] = {k.lower(): v for k, v in req.header_items()}
            captured["body"] = json.loads(req.data.decode("utf-8"))
            return _FakeHttpResponse(
                json.dumps(
                    {"audioContent": base64.b64encode(fake_wav).decode("ascii")}
                ).encode("utf-8")
            )

        audio = tts_listening.synthesize_turn_google(
            "<speak>Hello</speak>",
            voice="en-US-Chirp3-HD-Charon",
            speaking_rate=0.95,
            api_key="secret-google-key-xyz",
            opener=fake_opener,
        )
        self.assertEqual(audio, fake_wav)
        self.assertEqual(
            captured["url"],
            "https://texttospeech.googleapis.com/v1/text:synthesize",
        )
        self.assertNotIn("secret-google-key-xyz", captured["url"])
        self.assertEqual(captured["headers"]["x-goog-api-key"], "secret-google-key-xyz")
        self.assertEqual(captured["body"]["voice"]["name"], "en-US-Chirp3-HD-Charon")
        self.assertEqual(captured["body"]["audioConfig"]["speakingRate"], 0.95)
        self.assertEqual(captured["body"]["audioConfig"]["audioEncoding"], "LINEAR16")

    def test_azure_request_structure(self) -> None:
        captured: dict = {}
        fake_wav = b"RIFF-fake-azure-wav"

        def fake_opener(req, timeout=60):
            captured["url"] = req.full_url
            captured["headers"] = {k.lower(): v for k, v in req.header_items()}
            captured["body"] = req.data.decode("utf-8")
            return _FakeHttpResponse(fake_wav)

        audio = tts_listening.synthesize_turn_azure(
            "<speak version='1.0' xml:lang='en-US'><voice name='en-US-JennyNeural'>Hi</voice></speak>",
            speech_key="secret-azure-key-abc",
            region="eastasia",
            opener=fake_opener,
        )
        self.assertEqual(audio, fake_wav)
        self.assertEqual(
            captured["url"],
            "https://eastasia.tts.speech.microsoft.com/cognitiveservices/v1",
        )
        self.assertEqual(
            captured["headers"]["ocp-apim-subscription-key"],
            "secret-azure-key-abc",
        )
        self.assertEqual(captured["headers"]["content-type"], "application/ssml+xml")
        self.assertIn("en-US-JennyNeural", captured["body"])

    def test_missing_api_key_fails_cleanly_without_leaking_secrets(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {}, clear=True):
                rc_g = tts_listening.main(
                    [
                        "--year",
                        "113",
                        "--question-ids",
                        "english-113-112",
                        "--provider",
                        "google",
                        "--bundle-version",
                        "2026.12.30.1",
                        "--output-dir",
                        tmp,
                    ]
                )
                self.assertNotEqual(rc_g, 0)

                rc_a = tts_listening.main(
                    [
                        "--year",
                        "113",
                        "--question-ids",
                        "english-113-112",
                        "--provider",
                        "azure",
                        "--bundle-version",
                        "2026.12.30.1",
                        "--output-dir",
                        tmp,
                    ]
                )
                self.assertNotEqual(rc_a, 0)

        def failing_opener(req, timeout=60):
            raise HTTPError(
                req.full_url,
                403,
                "Forbidden secret-google-key-xyz",
                None,
                None,
            )

        with self.assertRaises(RuntimeError) as ctx:
            tts_listening.synthesize_turn_google(
                "<speak>Hi</speak>",
                voice="en-US-Chirp3-HD-Charon",
                speaking_rate=0.95,
                api_key="secret-google-key-xyz",
                opener=failing_opener,
            )
        self.assertNotIn("secret-google-key-xyz", str(ctx.exception))

        def failing_azure_opener(req, timeout=60):
            raise HTTPError(
                req.full_url,
                401,
                "Unauthorized secret-azure-key-abc",
                None,
                None,
            )

        with self.assertRaises(RuntimeError) as ctx_a:
            tts_listening.synthesize_turn_azure(
                "<speak>Hi</speak>",
                speech_key="secret-azure-key-abc",
                region="eastasia",
                opener=failing_azure_opener,
            )
        self.assertNotIn("secret-azure-key-abc", str(ctx_a.exception))

    def test_synthetic_isolation_and_no_double_prefix(self) -> None:
        self.assertEqual(
            tts_listening.build_output_filename("english-113-112"),
            "audio-synthetic-english-113-112.m4a",
        )
        self.assertEqual(
            tts_listening.build_output_filename("english-113-117"),
            "audio-synthetic-english-113-117.m4a",
        )
        manifest_path = tts_listening.build_manifest_path(
            "2026.12.30.1", "english-113-112"
        )
        self.assertEqual(
            manifest_path,
            "cap-audio-synthetic-2026.12.30.1/audio-synthetic-english-113-112.m4a",
        )
        parsed = validate_qbank.parse_audio_path(manifest_path)
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed["source"], "synthetic")
        self.assertEqual(parsed["releaseTag"], "cap-audio-synthetic-2026.12.30.1")

        self.assertIsNone(
            validate_qbank.parse_audio_path(
                "cap-audio-synthetic-2026.12.30.1/audio-official-english-113-112.m4a"
            )
        )
        with self.assertRaises(ValueError):
            tts_listening.validate_synthetic_output_guard(
                "cap-audio-synthetic-2026.12.30.1/audio-official-english-113-112.m4a",
                {"source": "synthetic", "subject": "english", "year": 113},
            )
        with self.assertRaises(ValueError):
            tts_listening.validate_synthetic_output_guard(
                "cap-audio-2026.12.30.1/audio-synthetic-english-113-112.m4a",
                {"source": "synthetic", "subject": "english", "year": 113},
            )
        with self.assertRaises(ValueError):
            tts_listening.validate_synthetic_output_guard(
                manifest_path,
                {"source": "official", "subject": "english", "year": 113},
            )
        with self.assertRaises(ValueError):
            tts_listening.validate_bundle_version("official-2026.12.30.1")
        with self.assertRaises(ValueError):
            tts_listening.validate_source("official")

        rc = tts_listening.main(
            [
                "--year",
                "113",
                "--question-ids",
                "english-113-112",
                "--provider",
                "google",
                "--bundle-version",
                "2026.12.30.1",
                "--source",
                "official",
                "--dry-run",
            ]
        )
        self.assertNotEqual(rc, 0)

    def test_single_synthesis_per_turn_and_manifest_compatible_with_build_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "staging_tts"
            manifest_out = out_dir / "synthetic_manifest.json"
            synth_calls: list[str] = []
            stitch_calls: list[list] = []

            def fake_synth(text: str, role: str, voice: str) -> bytes:
                synth_calls.append(f"{role}:{voice}:{text}")
                return b"RIFF-wav-" + text.encode("utf-8")

            def fake_stitch(sequence, dst_path: Path) -> float:
                stitch_calls.append(list(sequence))
                dst_path.parent.mkdir(parents=True, exist_ok=True)
                dst_path.write_bytes(b"fake-m4a-content")
                return 76.5

            result = tts_listening.synthesize_questions(
                year=113,
                question_ids=["english-113-112", "english-113-117"],
                provider="google",
                bundle_version="2026.12.30.1",
                output_dir=out_dir,
                manifest_out=manifest_out,
                turn_synthesizer=fake_synth,
                stitcher=fake_stitch,
            )

            self.assertEqual(len(synth_calls), 11)
            self.assertEqual(len(stitch_calls), 2)
            self.assertTrue(
                (out_dir / "audio-synthetic-english-113-112.m4a").is_file()
            )
            self.assertTrue(
                (out_dir / "audio-synthetic-english-113-117.m4a").is_file()
            )
            self.assertEqual(set(result.keys()), {
                "cap-audio-synthetic-2026.12.30.1/audio-synthetic-english-113-112.m4a",
                "cap-audio-synthetic-2026.12.30.1/audio-synthetic-english-113-117.m4a",
            })
            for rel_path, entry in result.items():
                self.assertEqual(entry["source"], "synthetic")
                self.assertEqual(entry["path"], rel_path)
                self.assertEqual(entry["kind"], "audio")
                self.assertEqual(entry["subject"], "english")
                self.assertEqual(entry["year"], 113)

            loaded = build_manifest.load_audio_manifest_entries(manifest_out)
            self.assertEqual(set(loaded.keys()), set(result.keys()))
            for entry in loaded.values():
                self.assertEqual(entry["source"], "synthetic")
                self.assertEqual(
                    set(entry.keys()),
                    {"kind", "source", "subject", "year", "sha256", "bytes"},
                )

    def test_dry_run_skips_api_and_ffmpeg(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "staging_tts"
            with mock.patch.dict(os.environ, {}, clear=True):
                rc = tts_listening.main(
                    [
                        "--year",
                        "113",
                        "--question-ids",
                        "english-113-112,english-113-117",
                        "--provider",
                        "google",
                        "--bundle-version",
                        "2026.12.30.1",
                        "--output-dir",
                        str(out_dir),
                        "--dry-run",
                    ]
                )
            self.assertEqual(rc, 0)
            self.assertFalse(out_dir.exists())

    def test_concat_sequence_and_filtergraph_use_asplit(self) -> None:
        t0 = Path("turn_00.wav")
        t1 = Path("turn_01.wav")
        seq = tts_listening.build_concat_sequence(
            [t0, t1],
            ["female", "question"],
            turn_gap_sec=0.4,
            question_gap_sec=1.0,
            repeat_gap_sec=2.0,
            tail_silence_sec=6.0,
        )
        self.assertEqual(
            seq,
            [
                ("turn", t0),
                ("silence", 1.0),
                ("turn", t1),
                ("silence", 2.0),
                ("turn", t0),
                ("silence", 1.0),
                ("turn", t1),
                ("silence", 6.0),
            ],
        )
        unique_files, filter_complex = tts_listening.build_ffmpeg_filtergraph(seq)
        self.assertEqual(unique_files, [t0, t1])
        self.assertIn("asplit=2[t0_0][t0_1]", filter_complex)
        self.assertIn("asplit=2[t1_0][t1_1]", filter_complex)
        self.assertIn("duration=6.000", filter_complex)
        self.assertIn("concat=n=8:v=0:a=1[out]", filter_complex)


if __name__ == "__main__":
    unittest.main()

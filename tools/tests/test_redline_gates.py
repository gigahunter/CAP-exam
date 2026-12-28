from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
TOOLS_DIR = REPO_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import validate_qbank


class RedlineGatesTest(unittest.TestCase):
    def test_gitignore_blocks_audio_zip_and_redline_pdfs(self) -> None:
        forbidden = [
            "sample.mp3",
            "sample.MP3",
            "assets/audio/english/114/q1.m4a",
            "assets/audio/english/114/q1.M4A",
            "clip.wav",
            "clip.WAV",
            "clip.aac",
            "clip.AAC",
            "clip.ogg",
            "clip.OGG",
            "clip.wma",
            "clip.WMA",
            "clip.flac",
            "clip.FLAC",
            "data/papers/english/114/114P_Listening.zip",
            "archive.ZIP",
            "tools/.cache_pdfs/114/cap-114-answer.pdf",
            "tools/.cache_audio/114/q1.mp3",
            "data/papers/math/114/math-114-standard.pdf",
            "data/papers/math/114/math-114-answer.pdf",
            "data/papers/math/114/math-114-explanation.pdf",
            "data/papers/math/114/math-114-analysis.pdf",
            "data/papers/math/114/math-114-doubt.pdf",
            "data/papers/math/114/math-114-cutoffs.pdf",
        ]
        for rel in forbidden:
            proc = subprocess.run(
                ["git", "-c", "core.ignorecase=false", "check-ignore", "-q", rel],
                cwd=REPO_ROOT,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, f"Expected .gitignore to block {rel}")

    def test_gitignore_allows_official_exam_paper_pdfs(self) -> None:
        allowed = [
            "data/papers/math/114/math-114-paper.pdf",
            "data/papers/english/114/english-114-listening-paper.pdf",
        ]
        for rel in allowed:
            proc = subprocess.run(
                ["git", "-c", "core.ignorecase=false", "check-ignore", "-q", rel],
                cwd=REPO_ROOT,
                check=False,
            )
            self.assertNotEqual(proc.returncode, 0, f"Expected .gitignore to allow {rel}")

    def test_validator_redline_paths_rejects_audio_zip_and_bad_pdfs(self) -> None:
        bad_paths = [
            "assets/audio/english/114/q1.MP3",
            "assets/audio/english/114/q1.M4A",
            "assets/audio/english/114/q1.WAV",
            "assets/audio/english/114/q1.AAC",
            "assets/audio/english/114/q1.OGG",
            "assets/audio/english/114/q1.WMA",
            "assets/audio/english/114/q1.FLAC",
            "data/papers/english/114/114P_Listening.zip",
            "data/papers/math/114/math-114-answer.pdf",
            "data/papers/math/114/math-114-explanation.pdf",
            "data/papers/math/114/math-114-analysis.pdf",
            "data/papers/math/114/math-114-doubt.pdf",
            "data/papers/math/114/math-114-cutoffs.pdf",
            "other/random.pdf",
        ]
        violations = validate_qbank.validate_redline_paths(bad_paths)
        self.assertEqual(len(violations), len(bad_paths))

    def test_validator_redline_paths_allows_exam_papers(self) -> None:
        allowed = [
            "data/papers/math/114/math-114-paper.pdf",
            "data/papers/english/114/english-114-listening-paper.pdf",
            "data/subjects.json",
            "assets/images/math/114/fig1.webp",
        ]
        self.assertEqual(validate_qbank.validate_redline_paths(allowed), [])

    def test_sop_and_transcript_audit_log_complete(self) -> None:
        sop_path = REPO_ROOT / "docs" / "LISTENING-TRANSCRIPT-SOP.md"
        self.assertTrue(sop_path.is_file())
        sop_text = sop_path.read_text(encoding="utf-8")
        self.assertIn("二次獨立聽打核對", sop_text)
        self.assertIn("ai_assisted", sop_text)
        self.assertIn("provenance", sop_text)
        self.assertIn("【播放內容】", sop_text)

        csv_path = REPO_ROOT / "tools" / "transcript_audit_log.csv"
        self.assertTrue(csv_path.is_file())
        header = csv_path.read_text(encoding="utf-8").splitlines()[0]
        self.assertEqual(
            header,
            "subject,year,sampled_numbers,transcriber,reviewer,ai_assisted,result,date,audio_source_url,note",
        )


if __name__ == "__main__":
    unittest.main()

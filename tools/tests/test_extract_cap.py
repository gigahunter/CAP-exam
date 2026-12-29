from __future__ import annotations

import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import fitz

TOOLS_DIR = Path(__file__).resolve().parent.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import crop_figures
import extract_cap


def _build_synthetic_cap_answer_pdf(
    out_path: Path,
    *,
    counts: dict[str, int] | None = None,
) -> Path:
    effective_counts = counts or extract_cap.EXPECTED_QUESTION_COUNTS
    columns = [
        ("chinese", "國文", 50.0),
        ("english_reading", "閱讀", 140.0),
        ("english_listening", "聽力", 230.0),
        ("math", "數學", 320.0),
        ("social", "社會", 410.0),
        ("nature", "自然", 500.0),
    ]
    opts = ["A", "B", "C", "D"]
    doc = fitz.open()
    for page_idx, (q_start, q_end) in enumerate([(1, 30), (31, 54)]):
        page = doc.new_page(width=600, height=840)
        for _key, label, x in columns:
            page.insert_text((x, 40), label, fontname="china-t", fontsize=11)
        for row_idx, q_num in enumerate(range(q_start, q_end + 1)):
            y = 70 + row_idx * 22
            for key, _label, x in columns:
                limit = effective_counts.get(key, 0)
                if q_num <= limit:
                    ans = opts[(q_num + page_idx) % 4]
                    page.insert_text((x, y), f"{q_num} {ans}", fontsize=10)
    doc.save(str(out_path))
    doc.close()
    return out_path


class ExtractCapTest(unittest.TestCase):
    def test_validate_safe_pdf_filename_rejects_traversal_and_absolute(self) -> None:
        for bad in ["../secret.pdf", "a/b.pdf", "a\\b.pdf", "/etc/passwd.pdf", "C:/a.pdf", "bad.txt", ""]:
            with self.assertRaises(ValueError, msg=bad):
                extract_cap.validate_safe_pdf_filename(bad)
        self.assertEqual(
            extract_cap.validate_safe_pdf_filename("math-114-paper.pdf"),
            "math-114-paper.pdf",
        )

    def test_resolve_cache_path_prevents_escape(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cache_root = Path(tmp)
            safe = extract_cap.resolve_cache_path(cache_root, 114, "cap-114-answer.pdf")
            self.assertIn(cache_root.resolve(), safe.parents)
            with self.assertRaises(ValueError):
                extract_cap.resolve_cache_path(cache_root, 114, "../escape.pdf")

    def test_drive_download_handles_html_warning_with_confirm_retry(self) -> None:
        calls: list[str] = []
        warning_html = (b"<!DOCTYPE html><html><body>Virus scan warning</body></html>" + b" " * 2410)
        fake_zip = b"PK\x03\x04fake-zip-bytes"

        def fake_fetcher(url: str, _timeout: int) -> bytes:
            calls.append(url)
            if "confirm=t" in url:
                return fake_zip
            return warning_html

        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "113_Listening.zip"
            result = extract_cap.download_drive_file(
                "1iAZySLpGHqKdwyIlriM58ve8vW9aMV0Q",
                target,
                expected_kind="zip",
                fetcher=fake_fetcher,
            )
            self.assertTrue(result["usedConfirm"])
            self.assertEqual(len(calls), 2)
            self.assertIn("confirm=t", calls[1])
            self.assertEqual(target.read_bytes(), fake_zip)

    def test_drive_download_rejects_bad_magic_after_confirm(self) -> None:
        def always_html(_url: str, _timeout: int) -> bytes:
            return b"<html>still blocked</html>"

        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "bad.zip"
            with self.assertRaises(RuntimeError):
                extract_cap.download_drive_file(
                    "1iAZySLpGHqKdwyIlriM58ve8vW9aMV0Q",
                    target,
                    expected_kind="zip",
                    fetcher=always_html,
                )

    def test_parse_cap_answer_pdf_two_pages_six_subjects_exact_counts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pdf_path = _build_synthetic_cap_answer_pdf(Path(tmp) / "cap-114-answer.pdf")
            parsed = extract_cap.parse_cap_answer_pdf(pdf_path, year=114)
            self.assertEqual(len(parsed["chinese"]), 42)
            self.assertEqual(len(parsed["english_reading"]), 43)
            self.assertEqual(len(parsed["english_listening"]), 21)
            self.assertEqual(len(parsed["math"]), 25)
            self.assertEqual(len(parsed["social"]), 54)
            self.assertEqual(len(parsed["nature"]), 50)
            self.assertEqual(len(parsed["english"]), 64)
            self.assertEqual(max(parsed["english_reading"].keys()), 43)
            self.assertEqual(min(k for k in parsed["english"] if k >= 100), 101)
            self.assertEqual(max(parsed["english"].keys()), 121)

    def test_parse_cap_answer_pdf_shared_qnum_two_row_header(self) -> None:
        effective_counts = extract_cap.EXPECTED_QUESTION_COUNTS
        opts = ["A", "B", "C", "D"]
        columns = [
            ("chinese", "國文", 164.0, 135.0),
            ("english_reading", "閱讀", 231.0, 155.0),
            ("english_listening", "聽力", 297.0, 155.0),
            ("math", "數學", 364.0, 135.0),
            ("social", "社會", 430.0, 135.0),
            ("nature", "自然", 496.0, 135.0),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            out_path = Path(tmp) / "real-layout.pdf"
            doc = fitz.open()
            for page_idx, (q_start, q_end) in enumerate([(1, 30), (31, 54)]):
                page = doc.new_page(width=595, height=842)
                for _key, label, x, hy in columns:
                    page.insert_text((x - 15, hy), label, fontname="china-t", fontsize=11)
                for row_idx, q_num in enumerate(range(q_start, q_end + 1)):
                    y = 180 + row_idx * 19
                    page.insert_text((95, y), str(q_num), fontsize=10)
                    for col_idx, (key, _label, x, _hy) in enumerate(columns):
                        if q_num <= effective_counts[key]:
                            ans = opts[(q_num + col_idx + page_idx) % 4]
                            page.insert_text((x, y), ans, fontsize=10)
            doc.save(str(out_path))
            doc.close()

            parsed = extract_cap.parse_cap_answer_pdf(out_path, year=114)
            self.assertEqual(len(parsed["chinese"]), 42)
            self.assertEqual(len(parsed["english_reading"]), 43)
            self.assertEqual(len(parsed["english_listening"]), 21)
            self.assertEqual(len(parsed["math"]), 25)
            self.assertEqual(len(parsed["social"]), 54)
            self.assertEqual(len(parsed["nature"]), 50)
            self.assertEqual(len(parsed["english"]), 64)
            self.assertEqual(parsed["chinese"][1], ["B"])
            self.assertEqual(parsed["english"][101], ["D"])

    def test_parse_cap_answer_pdf_fails_closed_on_missing_question(self) -> None:
        short_counts = dict(extract_cap.EXPECTED_QUESTION_COUNTS)
        short_counts["math"] = 24
        with tempfile.TemporaryDirectory() as tmp:
            pdf_path = _build_synthetic_cap_answer_pdf(
                Path(tmp) / "short.pdf",
                counts=short_counts,
            )
            with self.assertRaises(ValueError):
                extract_cap.parse_cap_answer_pdf(pdf_path, year=114)

    def test_extract_listening_paper_from_zip_ignores_audio_and_extracts_pdf(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            zpath = root / "114P_Listening.zip"
            with zipfile.ZipFile(zpath, "w") as zf:
                zf.writestr("114P_Listening.mp3", b"fake-audio")
                zf.writestr("114P_Listening.pdf", b"%PDF-1.4\nfake\n")
            out_pdf = root / "out" / "english-114-listening-paper.pdf"
            extracted = extract_cap.extract_listening_paper_from_zip(
                zpath, out_pdf, allowed_root=root
            )
            self.assertTrue(extracted.is_file())
            self.assertTrue(extracted.read_bytes().startswith(b"%PDF"))

    def test_crop_figures_constants_and_path_escape_guard(self) -> None:
        self.assertEqual(crop_figures.DEFAULT_DPI, 300)
        self.assertEqual(crop_figures.DEFAULT_PADDING_PX, 16)
        self.assertEqual(crop_figures.LOSSLESS_SIZE_LIMIT_BYTES, 60 * 1024)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(ValueError):
                crop_figures.validate_output_path(root, Path("../outside.webp"))
            with self.assertRaises(ValueError):
                crop_figures.validate_output_path(root, Path("data/bad.webp"))


if __name__ == "__main__":
    unittest.main()

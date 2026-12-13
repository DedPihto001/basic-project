from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from utils.ai_processor import get_demo_report
from utils.errors import PDFGenerationError
from utils.pdf_generator import PROJECT_ROOT, generate_pdf, render_report_html


class PDFGeneratorTests(unittest.TestCase):
    def test_html_contains_data_and_local_image_uri(self):
        image = PROJECT_ROOT / "assets" / "ai_design_concept.png"
        html = render_report_html(get_demo_report("design"), report_type="design", image_path=image)
        self.assertIn("Кофейня «Северный свет»", html)
        self.assertIn(image.resolve().as_uri(), html)
        self.assertIn("Следующие шаги", html)

    def test_html_escapes_untrusted_text(self):
        data = get_demo_report()
        data["client_name"] = "<script>alert('x')</script>"
        html = render_report_html(data)
        self.assertNotIn("<script>alert", html)
        self.assertIn("&lt;script&gt;", html)

    def test_missing_image_has_clear_error(self):
        with self.assertRaisesRegex(PDFGenerationError, "не найден"):
            render_report_html(get_demo_report(), image_path="missing.png")

    def test_real_weasyprint_pdf_is_created(self):
        image = PROJECT_ROOT / "assets" / "ai_design_concept.png"
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as directory:
            output = Path(directory) / "test_report.pdf"
            result = generate_pdf(
                get_demo_report("design"),
                report_type="design",
                image_path=image,
                output_path=output,
            )
            self.assertTrue(result.is_file())
            self.assertGreater(result.stat().st_size, 10_000)
            self.assertEqual(result.read_bytes()[:4], b"%PDF")


if __name__ == "__main__":
    unittest.main()

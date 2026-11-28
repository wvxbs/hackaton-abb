import unittest
from unittest.mock import patch

from backend.html_report import load_theme, render_report


class HTMLReportTests(unittest.TestCase):
    def test_client_palette_overrides_default_colors(self):
        with patch("backend.html_report.load_branding", return_value={"palette": {"accent": "#123456"}}):
            self.assertEqual(load_theme("Test Plant")["accent"], "#123456")

    def test_escapes_client_and_keeps_source(self):
        kpis = {"total_kpis": 1, "source_file": "run.xlsx", "by_category": {"Performance": {"Error": 1}},
                "kpis": [{"name": "Disk", "category": "Performance", "result": "Error", "device_results": {"Error": 2},
                          "source": {"file": "run.xlsx", "sheet": "Table of content", "row": 21}}]}
        details = [{"kpi": "Disk", "result": "Error", "finding": "Full", "recommendation": "Free space",
                    "source": {"file": "details.docx", "paragraph": 42}}]
        overview = {"source_file": "details.docx", "reported_nodes": {"value": 3, "source_paragraph": 2},
                    "analyzed_nodes": {"value": 2, "source_paragraph": 4}}
        html = render_report("executive", "Plant <script>", kpis, details, overview, load_theme())
        self.assertIn("Plant &lt;script&gt;", html)
        self.assertNotIn("Plant <script>", html)
        self.assertIn("run.xlsx, linha 21", html)
        self.assertIn("details.docx, parágrafo 42", html)
        commercial = render_report("commercial", "Plant", kpis, details, overview, load_theme(), 20, 250, 3, 1000)
        self.assertIn("Horas escolhidas pelo vendedor", commercial)
        self.assertIn("R$ 5000.00", commercial)
        self.assertIn("R$ 3000.00", commercial)


if __name__ == "__main__":
    unittest.main()

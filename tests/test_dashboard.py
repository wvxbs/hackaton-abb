import unittest

from backend.dashboard import render_dashboard, visual_objects
from backend.html_report import load_theme


class DashboardTests(unittest.TestCase):
    def test_sample_brands_are_distinct_and_labeled(self):
        from backend.branding import load_branding

        briefs = [load_branding(client) for client in ("Halliday", "Laplace", "Resnick")]
        self.assertEqual({brief["identity"]["status"] for brief in briefs}, {"fictional_demo"})
        self.assertEqual(len({brief["palette"]["brand"] for brief in briefs}), 3)
        self.assertEqual(load_branding("ABB")["identity"]["status"], "product")

    def test_dashboard_filters_technology_and_escapes_source(self):
        kpis = {"source_file": "source.xlsx", "kpis": [
            {"name": "800xA Disk <script>", "category": "Performance", "result": "Error",
             "device_results": {"Error": 2}, "source": {"file": "source.xlsx", "sheet": "Table of content", "row": 21}},
            {"name": "Windows Service", "category": "Security", "result": "Warning",
             "device_results": {"Warning": 1}, "source": {"file": "source.xlsx", "sheet": "Table of content", "row": 22}},
        ]}
        html = render_dashboard("Halliday", kpis, load_theme("Halliday"), "800xA")
        self.assertIn("800xA Disk &lt;script&gt;", html)
        self.assertNotIn("Windows Service", html)
        self.assertIn("linha 21", html)
        self.assertIn("#102a43", html)
        self.assertIn("data-filter=", html)
        self.assertEqual(len(visual_objects()["objects"]), 5)
        with self.assertRaises(ValueError):
            render_dashboard("Halliday", kpis, load_theme(), "x" * 101)


if __name__ == "__main__":
    unittest.main()

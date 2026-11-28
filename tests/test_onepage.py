import tempfile
import unittest
from pathlib import Path

from backend.onepage import build_onepage
from backend.report import load_policy


class OnePageTests(unittest.TestCase):
    def test_writes_pdf_with_source_linked_action(self):
        kpi = {
            "name": "Disk Usage", "category": "Performance", "device_results": {"Error": 2},
            "source": {"file": "source.xlsx", "sheet": "Table of content", "row": 21},
        }
        data = {"total_kpis": 1, "source_file": "source.xlsx", "by_category": {"Performance": {"Error": 1}}, "kpis": [kpi]}
        detail = {"kpi": "Disk Usage", "result": "Error", "finding": "Disk full", "recommendation": "Review free space", "source": {"file": "source.docx", "paragraph": 42}}
        overview = {"reported_nodes": {"value": 75}}
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "onepage.pdf"
            build_onepage("Test", data, [detail], overview, load_policy(), output)
            self.assertTrue(output.read_bytes().startswith(b"%PDF-"))
            self.assertGreater(output.stat().st_size, 1000)


if __name__ == "__main__":
    unittest.main()

import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from backend.detailed import read_details, read_overview
from backend.report import build_report, load_policy


class DetailedReportTests(unittest.TestCase):
    def test_reads_reported_node_counts_without_summing_them(self):
        text = ["Number of nodes", "75", "Analyzed nodes", "71", "Devices partially collected", "14", "Devices not collected", "4"]
        paragraphs = "".join(f"<w:p><w:r><w:t>{item}</w:t></w:r></w:p>" for item in text)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.docx"
            with ZipFile(path, "w") as archive:
                archive.writestr("word/document.xml", f'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>{paragraphs}</w:body></w:document>')
            overview = read_overview(path)
        self.assertEqual(overview["reported_nodes"], {"value": 75, "source_paragraph": 2})
        self.assertEqual(overview["not_collected"]["value"], 4)

    def test_extracts_two_statuses_for_one_kpi_with_source(self):
        text = [
            "  Disk Usage",
            "|Error",
            "Nodes", "Node A",
            "Finding", "Disk full",
            "Recommendation", "Free space",
            ".",
            "|Warning",
            "Nodes", "Node B",
            "Finding", "Disk filling",
            "Recommendation", "Monitor space",
        ]
        paragraphs = "".join(f"<w:p><w:r><w:t>{item}</w:t></w:r></w:p>" for item in text)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.docx"
            with ZipFile(path, "w") as archive:
                archive.writestr("word/document.xml", f'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>{paragraphs}</w:body></w:document>')
            records = read_details(path)

        self.assertEqual([item["result"] for item in records], ["Error", "Warning"])
        self.assertEqual(records[0]["recommendation"], "Free space")
        self.assertEqual(records[1]["source"]["paragraph"], 10)

    def test_report_keeps_policy_order_and_source_rows(self):
        data = {
            "source_file": "kpis.xlsx",
            "total_kpis": 1,
            "by_category": {"Performance": {"Warning": 1, "Error": 1}},
            "kpis": [
                {"category": "Performance", "name": "Disk Usage", "device_results": {"Error": 1, "Warning": 1}, "source": {"file": "kpis.xlsx", "sheet": "Table of content", "row": 42}}
            ],
        }
        details = [
            {"kpi": "Disk Usage", "result": status, "finding": status, "nodes": "Node A", "recommendation": "Free space", "source": {"file": "report.docx", "paragraph": number}}
            for status, number in [("Warning", 9), ("Error", 2)]
        ]
        overview = {"source_file": "report.docx", **{name: {"value": value, "source_paragraph": position} for name, value, position in (("reported_nodes", 75, 2), ("analyzed_nodes", 71, 4), ("partially_collected", 14, 6), ("not_collected", 4, 8))}}
        report = build_report("Test", data, details, overview, load_policy())
        self.assertLess(report.index("1. Disk Usage — Error"), report.index("2. Disk Usage — Warning"))
        self.assertIn("kpis.xlsx, aba Table of content, linha 42", report)
        self.assertIn("report.docx, parágrafo XML 2", report)
        self.assertIn("Nós reportados no relatório de Performance: 75", report)


if __name__ == "__main__":
    unittest.main()

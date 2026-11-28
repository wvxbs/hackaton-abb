import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook

from backend.ingest import read_kpis


class IngestTest(unittest.TestCase):
    def test_kpi_count_is_distinct_from_device_results(self):
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Table of content"
        sheet.append([None] * 17)
        sheet.append([None, "Level 1", "Level 2", "Level 3", "Level 4", "Level 5", "Level 6", "KPI", "R", "KPI Result", "Error", "Warning", "Uncertain", "Passed", "Info", "ToBeDone", "Skipped"])
        sheet.append([None, "Root", "Performance", "Computer", None, None, None, "Disk Utilization", None, "Error", 1, None, None, 99])
        sheet.append([None, "Root", "Performance", "Computer", None, None, None, "No Collection"])

        with tempfile.TemporaryDirectory() as directory:
            original = Path(directory) / "sample.xlsx"
            workbook.save(original)
            path = original.rename(Path(directory) / "file-id__upload")
            result = read_kpis(path)

        self.assertEqual(result["total_kpis"], 2)
        self.assertEqual(result["by_category"]["Performance"], {"Error": 1, "NotReported": 1})
        self.assertEqual(result["kpis"][0]["device_results"], {"Error": 1, "Passed": 99})
        self.assertEqual(result["kpis"][0]["source"]["row"], 3)


if __name__ == "__main__":
    unittest.main()

import unittest

from backend.scenarios import commercial_strategy, dashboard_data, load_setup, technical_analysis


class ScenarioTests(unittest.TestCase):
    def test_analysis_keeps_kpi_and_device_counts_separate(self):
        data = {
            "source_file": "kpis.xlsx",
            "total_kpis": 2,
            "by_category": {"Performance": {"Error": 1, "Warning": 1}},
            "kpis": [
                {"category": "Performance", "name": "Warning KPI", "result": "Warning", "device_results": {"Warning": 20}, "source": {"row": 10}},
                {"category": "Performance", "name": "Error KPI", "result": "Error", "device_results": {"Error": 1}, "source": {"row": 11}},
            ],
        }
        result = technical_analysis("Test", data, load_setup("analysis"))
        self.assertEqual(result["total_kpis"], 2)
        self.assertEqual([item["kpi"] for item in result["findings"]], ["Error KPI", "Warning KPI"])
        self.assertEqual(result["findings"][0]["affected_devices"], 1)

    def test_commercial_case_requires_pricing_inputs(self):
        data = {
            "kpis": [{"category": "Performance", "name": "System Disk Utilization, xA", "result": "Error", "device_results": {"Error": 1}, "source": {"file": "kpis.xlsx", "sheet": "Table of content", "row": 21}}]
        }
        details = [{"kpi": "System Disk Utilization, xA", "result": "Error", "finding": "Disk full", "recommendation": "Free space", "source": {"file": "report.docx", "paragraph": 42}}]
        overview = {"source_file": "report.docx", "reported_nodes": {"value": 75, "source_paragraph": 2}}
        result = commercial_strategy("Test", data, details, overview, load_setup("commercial"))
        self.assertEqual(result["opportunities_to_qualify"][0]["kpi"], "System Disk Utilization, xA")
        self.assertEqual(result["opportunities_to_qualify"][0]["triage_points"], 5)
        self.assertEqual(result["business_case"]["status"], "not_calculable_from_sample")
        self.assertNotIn("price", result["opportunities_to_qualify"][0])
        self.assertIsNone(result["commercial_terms"]["offer_value_brl"])
        offered = commercial_strategy("Test", data, details, overview, load_setup("commercial"), 20, 250, 3, 1000)
        self.assertEqual(offered["commercial_terms"]["offer_value_brl"], "5000.00")
        self.assertEqual(offered["commercial_terms"]["hypothetical_downtime_cost_brl"], "3000.00")
        with self.assertRaises(ValueError):
            commercial_strategy("Test", data, details, overview, load_setup("commercial"), -10, 250)

    def test_dashboard_returns_chart_counts_from_kpis(self):
        data = {"source_file": "run.xlsx", "total_kpis": 2,
                "by_category": {"Performance": {"Error": 1, "Passed": 1}},
                "kpis": [{"category": "Performance", "name": "Disk", "result": "Error",
                          "device_results": {"Error": 5}, "source": {"row": 21}}]}
        result = dashboard_data("Plant", data)
        self.assertEqual(result["status_by_category"][0]["Error"], 1)
        self.assertEqual(result["top_error_kpis"][0]["affected_devices"], 5)


if __name__ == "__main__":
    unittest.main()

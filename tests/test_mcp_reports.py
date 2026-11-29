import unittest
from unittest.mock import patch

from backend.mcp_server import get_executive_report


class MCPReportTests(unittest.TestCase):
    def test_legacy_executive_tool_uses_html_renderer(self):
        expected = {"html": "<!doctype html><html></html>"}
        with patch("backend.mcp_server.get_html_report", return_value=expected) as render:
            self.assertEqual(get_executive_report("Laplace"), expected)
            render.assert_called_once_with("Laplace", kind="executive")

"""Read-only Fingerprint tools for LibreChat."""

import os
from functools import lru_cache
from pathlib import Path

from mcp.server import MCPServer

from backend.detailed import read_details, read_overview
from backend.ingest import read_kpis
from backend.report import build_report, load_policy
from backend.scenarios import commercial_strategy, load_setup, technical_analysis


DATA_DIR = Path(os.environ.get("FINGERPRINT_DIR", "/data/fingerprint"))
mcp = MCPServer("Fingerprint")


@lru_cache(maxsize=1)
def catalog() -> dict[str, dict]:
    files = sorted(DATA_DIR.glob("Cliente * - todos os KPIs.xlsx"))
    if not files:
        raise FileNotFoundError(f"No KPI workbooks found in {DATA_DIR}")
    return {path.name.split(" - ", 1)[0].removeprefix("Cliente "): read_kpis(path) for path in files}


@lru_cache(maxsize=1)
def detailed_catalog() -> dict[str, list[dict]]:
    files = sorted(DATA_DIR.glob("Cliente *_Performance_Detailed_AllResults_English.docx"))
    return {
        path.name.split("_", 1)[0].removeprefix("Cliente "): read_details(path)
        for path in files
    }


@lru_cache(maxsize=1)
def overview_catalog() -> dict[str, dict]:
    files = sorted(DATA_DIR.glob("Cliente *_Performance_Detailed_AllResults_English.docx"))
    return {
        path.name.split("_", 1)[0].removeprefix("Cliente "): read_overview(path)
        for path in files
    }


@mcp.tool()
def list_clients() -> list[dict]:
    """List clients with Fingerprint KPI workbooks and their source files."""
    return [
        {"client": client, "source_file": data["source_file"], "total_kpis": data["total_kpis"]}
        for client, data in catalog().items()
    ]


@mcp.tool()
def get_findings(client: str, category: str = "Performance", result: str = "Error", limit: int = 30) -> dict:
    """Get KPI findings for one client, category and result, with source row and device counts.

    Results are KPI-level statuses. Device counts are separate and must not be added to KPI totals.
    Valid categories: Performance, Software, Security.
    Valid results: Error, Warning, Uncertain, Passed, Info, ToBeDone, Skipped, NotReported.
    """
    if client not in catalog():
        return {"error": "Unknown client", "available_clients": sorted(catalog())}
    if category not in {"Performance", "Software", "Security"}:
        return {"error": "Unknown category"}
    if result not in {"Error", "Warning", "Uncertain", "Passed", "Info", "ToBeDone", "Skipped", "NotReported"}:
        return {"error": "Unknown result"}
    if not 1 <= limit <= 50:
        return {"error": "limit must be between 1 and 50"}

    data = catalog()[client]
    matches = [item for item in data["kpis"] if item["category"] == category and item["result"] == result]
    return {
        "client": client,
        "category": category,
        "result": result,
        "total_matching_kpis": len(matches),
        "returned_kpis": matches[:limit],
        "truncated": len(matches) > limit,
    }


@mcp.tool()
def get_detailed_findings(client: str, result: str = "Error", limit: int = 20) -> dict:
    """Return exact Fingerprint Performance findings and recommendations with source paragraphs."""
    if client not in catalog():
        return {"error": "Unknown client", "available_clients": sorted(catalog())}
    if client not in detailed_catalog():
        return {"error": "Detailed Performance report not found for client"}
    if result not in {"Error", "Warning", "Uncertain", "Passed", "Info", "ToBeDone", "Skipped"}:
        return {"error": "Unknown result"}
    if not 1 <= limit <= 30:
        return {"error": "limit must be between 1 and 30"}
    matches = [item for item in detailed_catalog()[client] if item["result"] == result]
    return {"client": client, "result": result, "total_matching_findings": len(matches), "returned_findings": matches[:limit], "truncated": len(matches) > limit}


@mcp.tool()
def get_executive_report(client: str) -> dict:
    """Generate a source-linked Performance executive report using the explicit report policy."""
    if client not in catalog():
        return {"error": "Unknown client", "available_clients": sorted(catalog())}
    if client not in detailed_catalog() or client not in overview_catalog():
        return {"error": "Detailed Performance report not found for client"}
    return {"client": client, "report_markdown": build_report(client, catalog()[client], detailed_catalog()[client], overview_catalog()[client], load_policy())}


@mcp.tool()
def get_technical_analysis(client: str) -> dict:
    """Scenario 1: compact KPI counts and source rows for technical triage."""
    if client not in catalog():
        return {"error": "Unknown client", "available_clients": sorted(catalog())}
    return technical_analysis(client, catalog()[client], load_setup("analysis"))


@mcp.tool()
def get_commercial_strategy(client: str) -> dict:
    """Scenario 3: internal commercial hypotheses grounded in Fingerprint evidence; no invented business case."""
    if client not in catalog():
        return {"error": "Unknown client", "available_clients": sorted(catalog())}
    if client not in detailed_catalog() or client not in overview_catalog():
        return {"error": "Detailed Performance report not found for client"}
    return commercial_strategy(client, catalog()[client], detailed_catalog()[client], overview_catalog()[client], load_setup("commercial"))


if __name__ == "__main__":
    catalog()  # Fail on startup if the source mount is missing or invalid.
    load_policy()
    for scenario in ("analysis", "executive", "commercial"):
        load_setup(scenario)
    mcp.run(transport="streamable-http", host="0.0.0.0", port=8000)

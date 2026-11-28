"""Read-only Fingerprint tools for LibreChat."""

import os
from functools import lru_cache
from pathlib import Path

from mcp.server import MCPServer

from backend.ingest import read_kpis


DATA_DIR = Path(os.environ.get("FINGERPRINT_DIR", "/data/fingerprint"))
mcp = MCPServer("Fingerprint")


@lru_cache(maxsize=1)
def catalog() -> dict[str, dict]:
    files = sorted(DATA_DIR.glob("Cliente * - todos os KPIs.xlsx"))
    if not files:
        raise FileNotFoundError(f"No KPI workbooks found in {DATA_DIR}")
    return {path.name.split(" - ", 1)[0].removeprefix("Cliente "): read_kpis(path) for path in files}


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


if __name__ == "__main__":
    catalog()  # Fail on startup if the source mount is missing or invalid.
    mcp.run(transport="streamable-http", host="0.0.0.0", port=8000)

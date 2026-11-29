"""Read-only Fingerprint tools for LibreChat."""

import os
from hmac import compare_digest
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from zipfile import BadZipFile

from mcp.server import MCPServer
from mcp.server.mcpserver import Context, Image
from pymongo import MongoClient
from pymongo.errors import PyMongoError

from backend.branding import load_branding, reference_path
from backend.dashboard import render_dashboard, visual_objects
from backend.detailed import read_details, read_overview
from backend.html_report import load_theme, render_report
from backend.ingest import read_kpis
from backend.proposal_rules import DeviceCharge, PlanningInputs, proposal_charges
from backend.report import load_policy
from backend.scenarios import commercial_strategy, dashboard_data, load_pricing_reference, load_setup, price_tasks, technical_analysis
from backend.uploads import compare_to_reference, read_attached


DATA_DIR = Path(os.environ.get("FINGERPRINT_DIR", "/data/fingerprint"))
UPLOAD_DIR = Path(os.environ.get("LIBRECHAT_UPLOAD_DIR", "/data/uploads"))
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
    """List installed clients with their XLSX, optional Performance DOCX and KPI totals."""
    documents = {path.name for path in DATA_DIR.glob("Cliente *_Performance_Detailed_AllResults_English.docx") if path.is_file()}
    return [
        {"client": client, "source_file": data["source_file"], "total_kpis": data["total_kpis"],
         "performance_file": filename if (filename := f"Cliente {client}_Performance_Detailed_AllResults_English.docx") in documents else None}
        for client, data in catalog().items()
    ]


@mcp.tool()
def get_guided_actions(client: str = "") -> dict:
    """Suggest plain-Portuguese next actions available in this Fingerprint workspace."""
    available = sorted(catalog())
    if client and client not in catalog():
        return {"error": "Unknown client", "available_clients": available}
    target = client or (available[0] if available else "")
    return {"available_clients": available, "selected_client": client,
            "actions": [
                {"label": "Explorar desvios", "example": f"Quais são os principais desvios de {target}?", "tool": "get_technical_analysis"},
                {"label": "Ver uma tecnologia", "example": f"Mostre a situação de Performance em {target} como dashboard.", "tool": "get_dashboard_html"},
                {"label": "One Page Executivo", "example": f"Prepare um diagnóstico executivo em português para {target}.", "tool": "get_html_report"},
                {"label": "Abrir pauta comercial interativa", "example": f"Pauta comercial interna de {target}", "tool": "get_html_report"},
                {"label": "Analisar anexo", "example": "Anexei um Fingerprint XLSX; analise os desvios e explique os próximos passos.", "tool": "analyze_attached_fingerprint"},
            ]}


@mcp.tool()
def get_findings(client: str, category: str = "Performance", result: str = "Error", limit: int = 30, search: str = "", offset: int = 0) -> dict:
    """Get KPI findings for one client, category and result, with source row and device counts.

    Results are KPI-level statuses. Device counts are separate and must not be added to KPI totals.
    Use All for any category or result, search for a KPI substring and offset for pagination. Text and cross-category/status searches rank by devices with the matching status.
    Valid categories: Performance, Software, Security.
    Valid results: Error, Warning, Uncertain, Passed, Info, ToBeDone, Skipped, NotReported.
    """
    if client not in catalog():
        return {"error": "Unknown client", "available_clients": sorted(catalog())}
    if category not in {"All", "Performance", "Software", "Security"}:
        return {"error": "Unknown category"}
    if result not in {"All", "Error", "Warning", "Uncertain", "Passed", "Info", "ToBeDone", "Skipped", "NotReported"}:
        return {"error": "Unknown result"}
    if not 1 <= limit <= 50:
        return {"error": "limit must be between 1 and 50"}

    data = catalog()[client]
    if offset < 0:
        return {"error": "offset must be non-negative"}
    matches = [item for item in data["kpis"] if (category == "All" or item["category"] == category)
               and (result == "All" or item["result"] == result) and search.casefold() in item["name"].casefold()]
    if search or category == "All" or result == "All":
        matches.sort(key=lambda item: -item["device_results"].get(item["result"], 0))
    return {
        "client": client,
        "category": category,
        "result": result,
        "total_matching_kpis": len(matches),
        "returned_kpis": matches[offset:offset + limit],
        "truncated": len(matches) > offset + limit,
    }


@mcp.tool()
def estimate_finding_work(client: str, rows: list[int], ctx: Context = None, temporary_charges: list[DeviceCharge] | None = None, planning: PlanningInputs | None = None) -> dict:
    """Estimate labor for the exact installed XLSX source rows previously shown by get_findings.
    Pass only client and rows, for example rows=[62,49]. Returns suggested staffing and BRL costs for chat.
    """
    if client not in catalog():
        return {"error": "Cliente desconhecido", "available_clients": sorted(catalog())}
    data = catalog()[client]
    indexed = {item["source"]["row"]: item for item in data["kpis"]}
    rows = list(dict.fromkeys(rows))
    policy = load_pricing_reference()
    if planning:
        planning.apply(policy)
    invalid = [row for row in rows if row not in indexed or indexed[row]["result"] not in policy["hours_by_status"]]
    if not rows or invalid:
        return {"error": "Selecione linhas de desvios com regra de preço na planilha do cliente.", "invalid_rows": invalid}
    tasks = []
    for row in rows:
        item = indexed[row]
        role = policy["suggested_roles"].get(item["category"], "Especialista da planta")
        tasks.append({"kpi": item["name"], "source": item["source"], "result": item["result"],
                      "affected_devices": item["device_results"].get(item["result"], 0), "suggested_role": role})
    selected = {task["kpi"] for task in tasks}
    charges = [c for c in proposal_charges(data, saved_charges(client, ctx), temporary_charges or []) if c["kpi"] in selected]
    preparation, rate, total = price_tasks(tasks, policy, charges)
    extra = sum(Decimal(c["amount_brl"]) for c in charges)
    by_role = {}
    for task in tasks:
        hours = Decimal(task["effort"]["hours"])
        role = task["suggested_role"]
        by_role[role] = by_role.get(role, Decimal(0)) + hours
        task["cost_brl"] = str((hours * rate).quantize(Decimal("0.01")))
    return {"client": client, "tasks": tasks, "hours_by_role": {k: str(v) for k, v in by_role.items()},
            "shared_preparation_hours": str(preparation), "total_person_hours": str(total), "rate_brl": str(rate),
            "device_charges": charges, "total_cost_brl": str((total * rate + extra).quantize(Decimal("0.01"))), "pricing_version": policy["version"],
            "assumptions": policy["pricing_note"]}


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
    """Return the executive HTML report, including for older saved agent configurations."""
    return get_html_report(client, kind="executive")


@mcp.tool()
def get_technical_analysis(client: str) -> dict:
    """Scenario 1: compact KPI counts and source rows for technical triage."""
    if client not in catalog():
        return {"error": "Unknown client", "available_clients": sorted(catalog())}
    return technical_analysis(client, catalog()[client], load_setup("analysis"), detailed_catalog().get(client, []))


@mcp.tool()
def get_pricing_reference() -> dict:
    """Explain the commercial pricing assumptions, sample sources, formulas and limits."""
    return {"source_file": "config/scenarios/pricing_reference.json", **load_pricing_reference()}


@mcp.tool()
def get_commercial_strategy(client: str, offer_hours: float | None = None, hourly_rate: float | None = None,
                            downtime_hours: float | None = None, downtime_cost_per_hour: float | None = None) -> dict:
    """Internal commercial evidence with optional seller-supplied hours and BRL cost scenarios."""
    if client not in catalog():
        return {"error": "Unknown client", "available_clients": sorted(catalog())}
    if client not in detailed_catalog() or client not in overview_catalog():
        return {"error": "Detailed Performance report not found for client"}
    try:
        return commercial_strategy(client, catalog()[client], detailed_catalog()[client], overview_catalog()[client], load_setup("commercial"),
                                   offer_hours, hourly_rate, downtime_hours, downtime_cost_per_hour)
    except ValueError as error:
        return {"error": str(error)}


@mcp.tool()
def get_dashboard_data(client: str) -> dict:
    """Return compact, source-linked chart data for an installed client's KPI dashboard."""
    if client not in catalog():
        return {"error": "Unknown client", "available_clients": sorted(catalog())}
    return dashboard_data(client, catalog()[client])


@mcp.tool()
def get_visual_brief(client: str) -> dict:
    """List the client's file-backed palette and visual references for chat Artifacts."""
    try:
        return load_branding(client)
    except (ValueError, OSError) as error:
        return {"error": str(error)}


@mcp.tool()
def get_visual_reference(client: str, filename: str):
    """Read one declared client reference image as MCP image content for visual guidance."""
    try:
        brief = load_branding(client)
        if filename not in {item["file"] for item in brief["references"]}:
            return {"error": "Visual reference is not declared in the client brand file"}
        return Image(path=reference_path(Path(brief["source_file"]).parent, filename))
    except (ValueError, OSError) as error:
        return {"error": str(error)}


@mcp.tool()
def get_visual_objects() -> dict:
    """List the approved data blocks for source-linked HTML dashboards and reports."""
    return visual_objects()


@mcp.tool()
def get_dashboard_html(client: str, technology: str = "") -> dict:
    """Generate an interactive, branded HTML dashboard for an installed client and optional KPI technology term."""
    if client not in catalog():
        return {"error": "Unknown client", "available_clients": sorted(catalog())}
    try:
        return {"client": client, "technology": technology,
                "html": render_dashboard(client, catalog()[client], load_theme(client), technology)}
    except ValueError as error:
        return {"error": str(error)}


def rule_owner(ctx):
    request = ctx.request_context.request if ctx else None
    token = os.environ.get("FINGERPRINT_BRIDGE_TOKEN")
    if not request or not token or not compare_digest(request.headers.get("x-fingerprint-bridge-token", ""), token):
        raise ValueError("Acesso às regras requer uma sessão autenticada do chat.")
    owner = request.headers.get("x-librechat-user-id")
    if not owner:
        raise ValueError("Usuário da sessão ausente.")
    return owner


def rule_collection():
    return MongoClient(os.environ["MONGO_URI"], serverSelectionTimeoutMS=3000)


def saved_charges(client, ctx):
    if not ctx or not ctx.request_context.request:
        return []
    owner = rule_owner(ctx)
    with rule_collection() as mongo:
        return list(mongo.get_default_database().fingerprint_rules.find(
            {"_id.owner": owner, "_id.client": client}, {"_id": 0, "kpi": 1, "brl_per_device": 1, "effort_factor": 1}))


@mcp.tool()
def manage_device_charge(client: str, action: str, ctx: Context, kpi: str = "", brl_per_device: str = "0", effort_factor: str = "") -> dict:
    """List, save or remove a personal client rule. Save/remove ONLY on explicit durable user request."""
    if client not in catalog():
        return {"error": "Cliente desconhecido"}
    if action == "list":
        return {"rules": saved_charges(client, ctx)}
    owner = rule_owner(ctx)
    key = {"owner": owner, "client": client, "kpi": kpi}
    with rule_collection() as mongo:
        collection = mongo.get_default_database().fingerprint_rules
        if action == "remove":
            return {"removed": collection.delete_one({"_id": key}).deleted_count}
        if action != "save":
            raise ValueError("Escolha list, save ou remove.")
        rule = DeviceCharge(kpi=kpi, brl_per_device=brl_per_device, effort_factor=effort_factor or None)
        proposal_charges(catalog()[client], [], [rule])
        collection.replace_one({"_id": key}, {"_id": key, "kpi": kpi, "brl_per_device": str(rule.brl_per_device), "effort_factor": effort_factor or None}, upsert=True)
    return {"saved": kpi, "client": client}


@mcp.tool()
def get_html_report(client: str, kind: str = "executive", offer_hours: float | None = None,
                    hourly_rate: float | None = None, downtime_hours: float | None = None,
                    downtime_cost_per_hour: float | None = None, ctx: Context = None,
                    temporary_charges: list[DeviceCharge] | None = None, planning: PlanningInputs | None = None) -> dict:
    """Return an executive or internal commercial HTML report for a LibreChat Artifact."""
    if client not in catalog() or client not in detailed_catalog() or client not in overview_catalog():
        return {"error": "Unknown client or missing detailed report", "available_clients": sorted(catalog())}
    if kind.casefold() in {"one_page", "one page executivo", "onepage"}:
        kind = "executive"
    if kind not in {"executive", "commercial"}:
        return {"error": "Unknown HTML report kind"}
    try:
        charges = proposal_charges(catalog()[client], saved_charges(client, ctx), temporary_charges or [])
        html = render_report(kind, client, catalog()[client], detailed_catalog()[client], overview_catalog()[client], load_theme(client),
                             offer_hours, hourly_rate, downtime_hours, downtime_cost_per_hour, charges=charges, planning=planning)
    except ValueError as error:
        return {"error": str(error)}
    return {"client": client, "kind": kind, "html": html, "device_charges": charges}


@mcp.tool()
def analyze_attached_fingerprint(scenario: str, ctx: Context, client_label: str = "", reference_client: str = "", technology: str = "",
                                 offer_hours: float | None = None, hourly_rate: float | None = None,
                                 downtime_hours: float | None = None, downtime_cost_per_hour: float | None = None) -> dict:
    """Analyze the latest XLSX and optional DOCX attached in this LibreChat conversation.

    Valid scenarios: sources, analysis, executive, commercial, dashboard, dashboard_html, executive_html, commercial_html.
    client_label is optional display text.
    Set reference_client to an installed client name only when the user requests that comparison.
    technology filters dashboard_html by KPI name or category.
    Uploaded evidence remains separate from the installed reference.
    """
    if scenario not in {"sources", "analysis", "executive", "commercial", "dashboard", "dashboard_html", "executive_html", "commercial_html"}:
        return {"error": "Unknown scenario"}
    request = ctx.request_context.request
    token = os.environ.get("FINGERPRINT_BRIDGE_TOKEN", "")
    if not request or not token or not compare_digest(request.headers.get("x-fingerprint-bridge-token", ""), token):
        return {"error": "Attachment bridge is not authenticated"}
    user_id = request.headers.get("x-librechat-user-id", "")
    conversation_id = request.headers.get("x-librechat-conversation-id", "")
    try:
        with MongoClient(os.environ.get("MONGO_URI", "mongodb://mongodb:27017/LibreChat"), serverSelectionTimeoutMS=3000) as mongo:
            attached = read_attached(mongo.get_database(), user_id, conversation_id, UPLOAD_DIR, client_label)
    except (ValueError, OSError, PyMongoError) as error:
        return {"error": str(error)}
    except (BadZipFile, KeyError, IndexError, TypeError):
        return {"error": "The attached Fingerprint file is invalid or has an unsupported layout"}
    client = attached["client"]
    if reference_client and reference_client not in catalog():
        return {"error": "Unknown reference client", "available_clients": sorted(catalog())}
    comparison = compare_to_reference(attached["kpis"], catalog()[reference_client]) if reference_client else None
    if scenario == "sources":
        result = {"source_file": attached["kpis"]["source_file"], "total_kpis": attached["kpis"]["total_kpis"],
                  "performance_file": attached.get("overview", {}).get("source_file"),
                  "available_deliverables": ["Painel técnico"] + (["Resumo executivo", "Pauta comercial"] if "details" in attached else [])}
    elif scenario == "analysis":
        result = technical_analysis(client, attached["kpis"], load_setup("analysis"), attached.get("details", []))
    elif scenario == "dashboard":
        result = dashboard_data(client, attached["kpis"])
    elif scenario == "dashboard_html":
        try:
            result = {"html": render_dashboard(client, attached["kpis"], load_theme(client), technology)}
        except ValueError as error:
            return {"error": str(error)}
    elif "details" not in attached:
        return {"error": "Attach the matching Performance DOCX for this scenario", "client": client}
    elif scenario in {"executive", "executive_html", "commercial_html"}:
        try:
            result = {"html": render_report(scenario.removesuffix("_html"), client, attached["kpis"], attached["details"], attached["overview"], load_theme(client),
                                            offer_hours, hourly_rate, downtime_hours, downtime_cost_per_hour)}
        except ValueError as error:
            return {"error": str(error)}
    else:
        try:
            result = commercial_strategy(client, attached["kpis"], attached["details"], attached["overview"], load_setup("commercial"),
                                         offer_hours, hourly_rate, downtime_hours, downtime_cost_per_hour)
        except ValueError as error:
            return {"error": str(error)}
    return {"source_kind": attached["source_kind"], "scenario": scenario, "client": client,
            "available_reference_clients": sorted(catalog()),
            "comparison_to_installed_reference": comparison, "result": result}


if __name__ == "__main__":
    catalog()  # Fail on startup if the source mount is missing or invalid.
    load_policy()
    for scenario in ("analysis", "executive", "commercial"):
        load_setup(scenario)
    mcp.run(transport="streamable-http", host="0.0.0.0", port=8000)

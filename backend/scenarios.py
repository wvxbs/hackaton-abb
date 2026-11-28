"""Small, source-linked payloads for the three hackathon scenarios."""

import json
from pathlib import Path


SETUP_DIR = Path(__file__).parents[1] / "config" / "scenarios"


def load_setup(name: str) -> dict:
    if name not in {"analysis", "executive", "commercial"}:
        raise ValueError("Unknown scenario")
    setup = json.loads((SETUP_DIR / f"{name}.json").read_text())
    if setup.get("id") != name or not setup.get("model") or not setup.get("tool") or setup.get("attachment_tool") != "analyze_attached_fingerprint":
        raise ValueError(f"Invalid {name} setup")
    return setup


def technical_analysis(client: str, kpis: dict, setup: dict) -> dict:
    findings = []
    for category in setup["category_order"]:
        matches = [
            item for item in kpis["kpis"]
            if item["category"] == category and item["result"] in setup["status_order"]
        ]
        matches.sort(key=lambda item: (
            setup["status_order"].index(item["result"]),
            -item["device_results"].get(item["result"], 0),
            item["source"]["row"],
        ))
        findings.extend({
            "category": category,
            "kpi": item["name"],
            "result": item["result"],
            "affected_devices": item["device_results"].get(item["result"], 0),
            "source_row": item["source"]["row"],
        } for item in matches[:setup["max_findings_per_category"]])

    return {
        "scenario": "analysis",
        "client": client,
        "total_kpis": kpis["total_kpis"],
        "by_category": kpis["by_category"],
        "source": {"file": kpis["source_file"], "sheet": "Table of content"},
        "triage_method": f"Status order: {', '.join(setup['status_order'])}; then more affected devices; then source row. This is not a validated severity score.",
        "findings": findings,
    }


def commercial_strategy(client: str, kpis: dict, details: list[dict], overview: dict, setup: dict) -> dict:
    errors = {
        item["name"]: item for item in kpis["kpis"]
        if item["category"] == "Performance" and item["result"] == "Error"
    }
    detailed_errors = {
        item["kpi"]: item for item in details if item["result"] == "Error"
    }
    opportunities = []
    for rule in setup["hypotheses"]:
        kpi = errors.get(rule["kpi"])
        detail = detailed_errors.get(rule["kpi"])
        if not kpi or not detail or not detail.get("recommendation"):
            continue
        opportunities.append({
            "theme": rule["theme"],
            "service_hypothesis_to_validate": rule["service_to_qualify"],
            "kpi": rule["kpi"],
            "affected_devices_with_error": kpi["device_results"].get("Error", 0),
            "finding": detail["finding"],
            "fingerprint_recommendation": detail["recommendation"],
            "sources": {"kpi": kpi["source"], "detail": detail["source"]},
        })

    return {
        "scenario": "commercial",
        "client": client,
        "audience": "ABB internal",
        "reported_nodes": overview,
        "opportunities_to_qualify": opportunities[:setup["max_opportunities"]],
        "next_steps": [
            "Confirm the technical finding and affected assets with the customer.",
            "Match the intervention to an actual ABB service and define its scope.",
            "Estimate effort, price and customer impact before preparing a business case.",
        ],
        "business_case": {"status": "not_calculable_from_sample", "missing_inputs": setup["business_case_missing_inputs"]},
        "note": "Service labels are internal hypotheses, not confirmed ABB offerings or customer commitments.",
    }

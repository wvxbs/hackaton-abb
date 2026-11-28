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


def dashboard_data(client: str, kpis: dict) -> dict:
    statuses = ("Error", "Warning", "Uncertain", "Passed", "Info", "ToBeDone", "Skipped", "NotReported")
    categories = sorted(kpis["by_category"])
    return {
        "client": client,
        "total_kpis": kpis["total_kpis"],
        "source": {"file": kpis["source_file"], "sheet": "Table of content"},
        "status_by_category": [
            {"category": category, **{status: kpis["by_category"][category].get(status, 0) for status in statuses}}
            for category in categories
        ],
        "top_error_kpis": [
            {"category": item["category"], "kpi": item["name"],
             "affected_devices": item["device_results"].get("Error", 0), "source_row": item["source"]["row"]}
            for item in sorted(
                (item for item in kpis["kpis"] if item["result"] == "Error"),
                key=lambda item: (-item["device_results"].get("Error", 0), item["source"]["row"]),
            )[:10]
        ],
        "note": "KPI status counts and affected device counts are different measures.",
    }


def commercial_strategy(client: str, kpis: dict, details: list[dict], overview: dict, setup: dict) -> dict:
    errors = [
        item for item in kpis["kpis"]
        if item["category"] == "Performance" and item["result"] == "Error"
    ]
    detailed_errors = {
        item["kpi"]: item for item in details if item["result"] == "Error"
    }
    opportunities = []
    errors.sort(key=lambda item: (-item["device_results"].get("Error", 0), item["source"]["row"]))
    for kpi in errors:
        detail = detailed_errors.get(kpi["name"])
        if not detail or not detail.get("recommendation"):
            continue
        opportunities.append({
            "kpi": kpi["name"],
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
        "note": "The model may propose services as hypotheses to qualify; this payload contains only source evidence.",
    }

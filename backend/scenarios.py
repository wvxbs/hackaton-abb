"""Small, source-linked payloads for the three hackathon scenarios."""

import json
from decimal import Decimal, InvalidOperation
from pathlib import Path


SETUP_DIR = Path(__file__).parents[1] / "config" / "scenarios"


def load_setup(name: str) -> dict:
    if name not in {"analysis", "executive", "commercial"}:
        raise ValueError("Unknown scenario")
    setup = json.loads((SETUP_DIR / f"{name}.json").read_text())
    if setup.get("id") != name or not setup.get("model") or not setup.get("tool") or setup.get("attachment_tool") != "analyze_attached_fingerprint":
        raise ValueError(f"Invalid {name} setup")
    return setup


def recommend(kpi, detail, rules):
    fields = [kpi.get(field) for field in ("name", "group", "section", "category")]
    fields.extend(detail.get(field) for field in ("finding", "recommendation"))
    evidence = " ".join(str(value).casefold() for value in fields if value)
    candidates = [(sum(signal in evidence for signal in rule["signals"]), rule) for rule in rules]
    score = max((count for count, _ in candidates), default=0)
    best = [rule for count, rule in candidates if score and count == score]
    if len(best) == 1:
        rule = best[0]
        result = {key: rule[key] for key in ("action", "risk", "verify")}
        result.update(origin="Prática sugerida para validação",
                      matched_signals=[signal for signal in rule["signals"] if signal in evidence])
    else:
        result = {"origin": "Diagnóstico inicial", "action": "Qualificar o desvio com a equipe da planta",
                  "risk": "O impacto operacional precisa ser confirmado.",
                  "verify": f"Conferir {kpi['name']} nos ativos apontados e registrar causa, abrangência e próximo passo."}
    if detail.get("recommendation"):
        result["fingerprint_guidance"] = {"text": detail["recommendation"], "source": detail["source"]}
        if len(best) != 1:
            result["action"] = "Revisar com a planta a ação indicada no diagnóstico Fingerprint"
    return result


def recommendation_rules():
    return json.loads((SETUP_DIR / "recommendations.json").read_text(encoding="utf-8"))


def technical_analysis(client: str, kpis: dict, setup: dict, details=()) -> dict:
    rules = recommendation_rules()
    detailed = {(d["kpi"], d["result"]): d for d in details}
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
            "recommendation": recommend(item, detailed.get((item["name"], item["result"]), {}) if category == "Performance" else {}, rules),
        } for item in matches[:setup["max_findings_per_category"]])

    leaders = [next(f for f in findings if f["category"] == category)
               for category in dict.fromkeys(f["category"] for f in findings)]
    leaders.sort(key=lambda f: (setup["status_order"].index(f["result"]), -f["affected_devices"], f["source_row"]))
    return {
        "priorities": leaders,
        "priority_basis": "Um desvio por área. Erros antes de avisos, depois maior número de ativos afetados e linha da planilha.",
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


def load_pricing_reference() -> dict:
    return json.loads((SETUP_DIR / "pricing_reference.json").read_text(encoding="utf-8"))


def commercial_terms(setup: dict, offer_hours=None, hourly_rate=None, downtime_hours=None, downtime_cost_per_hour=None) -> dict:
    values = {"offer_hours": offer_hours, "hourly_rate": hourly_rate,
              "downtime_hours": downtime_hours, "downtime_cost_per_hour": downtime_cost_per_hour}
    parsed = {}
    for name, value in values.items():
        if value is None:
            continue
        try:
            number = Decimal(str(value))
        except InvalidOperation as error:
            raise ValueError(f"Invalid commercial input: {name}") from error
        if not number.is_finite() or number <= 0 or number > 1000000:
            raise ValueError(f"Commercial input must be positive and finite: {name}")
        parsed[name] = number
    offer = parsed.get("offer_hours") * parsed.get("hourly_rate") if {"offer_hours", "hourly_rate"} <= parsed.keys() else None
    impact = parsed.get("downtime_hours") * parsed.get("downtime_cost_per_hour") if {"downtime_hours", "downtime_cost_per_hour"} <= parsed.keys() else None
    return {
        "example_service_packages_hours": setup["example_service_packages_hours"],
        "seller_supplied_inputs": {name: str(value) for name, value in parsed.items()},
        "offer_value_brl": str(offer.quantize(Decimal("0.01"))) if offer is not None else None,
        "hypothetical_downtime_cost_brl": str(impact.quantize(Decimal("0.01"))) if impact is not None else None,
        "note": "Package hours are examples, not an automatic recommendation. Values are arithmetic scenarios from seller inputs, not Fingerprint findings or confirmed savings.",
    }


def price_tasks(opportunities, policy, charges=()):
    weights = {c["kpi"]: c["effort_factor"] for c in charges if c["effort_factor"]}
    setup_hours = Decimal(str(policy["setup_hours"])) if opportunities else Decimal(0)
    rate = Decimal(str(policy["planning_rate_brl"]))
    per_device = Decimal(str(policy["hours_per_affected_device"]))
    validation = Decimal(str(policy["validation_hours"]))
    by_status = {name: Decimal(str(value)) for name, value in policy["hours_by_status"].items()}
    if any(not n.is_finite() or n < 0 for n in (setup_hours, rate, per_device, validation, *by_status.values())):
        raise ValueError("A política de esforço exige valores finitos e não negativos.")
    total = setup_hours
    for item in opportunities:
        base = by_status[item["result"]]
        devices = item["affected_devices"]
        family = next((rule for rule in policy["families"]
                       if any(term in item["kpi"].casefold() for term in rule["match"])), policy["fallback"])
        factor = Decimal(str(weights.get(item["kpi"], family["factor"])))
        if not factor.is_finite() or factor <= 0:
            raise ValueError("O fator de esforço deve ser positivo e finito.")
        hours = (base + devices * per_device) * factor + validation
        total += hours
        item["effort"] = {"base_hours": str(base), "hours_per_device": str(per_device),
                          "validation_hours": str(validation), "hours": str(hours),
                          "family": family["label"], "factor": str(factor), "reason": family["reason"]}

    return setup_hours, rate, total


def commercial_strategy(client: str, kpis: dict, details: list[dict], overview: dict, setup: dict,
                        offer_hours=None, hourly_rate=None, downtime_hours=None, downtime_cost_per_hour=None, charges=(), policy=None) -> dict:
    candidates = [
        item for item in kpis["kpis"]
        if item["category"] == "Performance" and item["result"] in setup["triage_weights"]["status"]
    ]
    detailed = {
        (item["kpi"], item["result"]): item for item in details
        if item["result"] in setup["triage_weights"]["status"]
    }
    rules = recommendation_rules()
    opportunities = []
    for kpi in candidates:
        detail = detailed.get((kpi["name"], kpi["result"]))
        if not detail or not detail.get("recommendation"):
            continue
        devices = kpi["device_results"].get(kpi["result"], 0)
        band = max((item["points"] for item in setup["triage_weights"]["affected_device_bands"] if devices >= item["minimum"]), default=0)
        points = setup["triage_weights"]["status"][kpi["result"]] + setup["triage_weights"]["recommendation_present"] + band
        opportunities.append({
            "kpi": kpi["name"],
            "result": kpi["result"],
            "affected_devices": devices,
            "triage_points": points,
            "recommendation": recommend(kpi, detail, rules),
            "point_breakdown": {"status": setup["triage_weights"]["status"][kpi["result"]],
                                "recommendation": setup["triage_weights"]["recommendation_present"], "device_band": band},
            "finding": detail["finding"],
            "fingerprint_recommendation": detail["recommendation"],
            "sources": {"kpi": kpi["source"], "detail": detail["source"]},
        })
    opportunities.sort(key=lambda item: (-item["triage_points"], item["sources"]["kpi"]["row"]))
    opportunities = opportunities[:setup["max_opportunities"]]
    policy = policy or load_pricing_reference()
    setup_hours, rate, total = price_tasks(opportunities, policy, charges)
    return {
        "scenario": "commercial",
        "client": client,
        "audience": "ABB internal",
        "reported_nodes": overview,
        "opportunities_to_qualify": opportunities,
        "suggested_offer": {
            "hours": str(total), "hourly_rate_brl": str(rate),
            "value_brl": str((total * rate).quantize(Decimal("0.01"))),
            "status": "indicativa_para_revisao",
        } if opportunities else None,
        "planning_estimate": {
            "reference_file": "config/scenarios/pricing_reference.json",
            "pricing_note": policy["pricing_note"],
            "version": policy["version"], "setup_hours": str(setup_hours), "total_hours": str(total),
            "planning_rate_brl": str(rate), "estimated_cost_brl": str((total * rate).quantize(Decimal("0.01"))),
            "scope": "Somente desvios selecionados para qualificação. A premissa é trabalho sequencial por desvio; ativos em comum podem exigir revisão do esforço.",
        },
        "triage_method": "Illustrative, configurable points for commercial review; not a validated risk or cost score.",
        "commercial_terms": commercial_terms(setup, offer_hours, hourly_rate, downtime_hours, downtime_cost_per_hour),
        "next_steps": [
            "Confirm the technical finding and affected assets with the customer.",
            "Match the intervention to an actual ABB service and define its scope.",
            "Estimate effort, price and customer impact before preparing a business case.",
        ],
        "business_case": {"status": "not_calculable_from_sample", "missing_inputs": setup["business_case_missing_inputs"]},
        "note": "The model may propose services as hypotheses to qualify; this payload contains only source evidence.",
    }

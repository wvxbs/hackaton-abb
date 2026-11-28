"""Build a reproducible executive brief from source facts and a reviewable policy."""

import json
import os
import re
import sys
from pathlib import Path


POLICY_PATH = Path(__file__).parents[1] / "config" / "scenarios" / "executive.json"


def load_policy() -> dict:
    policy = json.loads(POLICY_PATH.read_text())
    order = policy.get("statuses_for_action")
    if policy.get("version") != 1 or not isinstance(order, list) or not order or len(order) != len(set(order)) or set(order) - {"Error", "Warning"}:
        raise ValueError("Unsupported report policy")
    if not isinstance(policy.get("max_actions"), int) or not 1 <= policy["max_actions"] <= 30:
        raise ValueError("max_actions must be between 1 and 30")
    return policy


def select_actions(kpis: dict, details: list[dict], policy: dict) -> list[tuple[dict, dict]]:
    indexed = {
        item["name"]: item
        for item in kpis["kpis"]
        if item["category"] == "Performance"
    }
    return [
        (detail, indexed[detail["kpi"]])
        for status in policy["statuses_for_action"]
        for detail in details
        if detail["result"] == status
        and detail.get("recommendation")
        and detail["kpi"] in indexed
        and indexed[detail["kpi"]]["device_results"].get(status, 0) > 0
    ]


def build_report(client: str, kpis: dict, details: list[dict], overview: dict, policy: dict) -> str:
    actions = select_actions(kpis, details, policy)

    lines = [
        f"# Diagnóstico executivo — {client}",
        "",
        "## Indicadores do sistema",
        f"- KPIs registrados: {kpis['total_kpis']}",
        *[
            f"- {category}: " + ", ".join(f"{status} {count}" for status, count in counts.items())
            for category, counts in kpis["by_category"].items()
        ],
        f"- Fonte dos indicadores: {kpis['source_file']}, aba Table of content",
        f"- Nós reportados no relatório de Performance: {overview['reported_nodes']['value']}",
        f"- Nós analisados: {overview['analyzed_nodes']['value']}",
        f"- Dispositivos com coleta parcial: {overview['partially_collected']['value']}",
        f"- Dispositivos não coletados: {overview['not_collected']['value']}",
        f"- Fonte da cobertura: {overview['source_file']}, parágrafos XML "
        + ", ".join(str(overview[key]["source_paragraph"]) for key in ("reported_nodes", "analyzed_nodes", "partially_collected", "not_collected")),
        "",
        "## Ações de Performance para triagem",
        f"Ordem definida em config/scenarios/executive.json: {', '.join(policy['statuses_for_action'])}; em cada status, ordem do relatório detalhado. A equipe técnica deve validar a prioridade e a aplicação das recomendações.",
        "",
    ]
    for position, (detail, kpi) in enumerate(actions[:policy["max_actions"]], start=1):
        lines.extend([
            f"### {position}. {detail['kpi']} — {detail['result']}",
            f"- Achado: {detail['finding']}",
            f"- Recomendação do Fingerprint: {detail['recommendation']}",
            f"- Fontes: {kpi['source']['file']}, aba {kpi['source']['sheet']}, linha {kpi['source']['row']}; {detail['source']['file']}, parágrafo XML {detail['source']['paragraph']}",
            "",
        ])
    lines.append(f"Ações exibidas: {min(len(actions), policy['max_actions'])} de {len(actions)}.")
    lines.append("Este resumo não estima economia, risco financeiro ou oportunidade comercial; esses dados não constam das fontes consultadas.")
    return "\n".join(lines)


if __name__ == "__main__":
    if len(sys.argv) != 2 or not re.fullmatch(r"[A-Za-z0-9_-]+", sys.argv[1]):
        raise SystemExit("Usage: python -m backend.report <client>")
    from backend.detailed import read_details, read_overview
    from backend.ingest import read_kpis

    client = sys.argv[1]
    source_dir = Path(os.environ.get("FINGERPRINT_DIR", "/data/fingerprint"))
    output_dir = Path(os.environ.get("REPORT_DIR", "/data/reports"))
    kpis = read_kpis(source_dir / f"Cliente {client} - todos os KPIs.xlsx")
    details = read_details(source_dir / f"Cliente {client}_Performance_Detailed_AllResults_English.docx")
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"{client.lower()}-executive.md"
    output_path.write_text(build_report(client, kpis, details, read_overview(source_dir / f"Cliente {client}_Performance_Detailed_AllResults_English.docx"), load_policy()) + "\n", encoding="utf-8")
    print(output_path)

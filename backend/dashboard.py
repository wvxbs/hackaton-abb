"""Compose source-linked, branded dashboard objects without model-authored numbers."""

import json
from html import escape
from pathlib import Path


OBJECTS_PATH = Path(__file__).parents[1] / "config" / "visual_objects.json"
DASHBOARD_CSS = (Path(__file__).parents[1] / "config" / "dashboard.css").read_text(encoding="utf-8")
DASHBOARD_JS = (Path(__file__).parents[1] / "config" / "dashboard.js").read_text(encoding="utf-8")
STATUSES = ("Error", "Warning", "Uncertain", "Passed", "Info", "ToBeDone", "Skipped", "NotReported")
STATUS_LABELS = {"Error": "Erro", "Warning": "Atenção", "Uncertain": "Inconclusivo", "Passed": "Conforme",
                 "Info": "Informativo", "ToBeDone": "Pendente", "Skipped": "Ignorado", "NotReported": "Não reportado"}


def visual_objects() -> dict:
    return json.loads(OBJECTS_PATH.read_text(encoding="utf-8"))


def render_dashboard(client: str, kpis: dict, theme: dict, technology: str = "") -> str:
    if len(technology) > 100:
        raise ValueError("Technology filter is too long")
    e = lambda value: escape(str(value), quote=True)
    selected = [item for item in kpis["kpis"] if not technology or technology.casefold() in (item["name"] + " " + item["category"]).casefold()]
    counts = {status: sum(item["result"] == status for item in selected) for status in STATUSES}
    total = len(selected)
    bars = "".join(
        f'<div class="bar-row" data-result="{status}"><span>{e(STATUS_LABELS[status])}</span><div class="track" aria-hidden="true"><i style="width:{count * 100 / total:.1f}%"></i></div><strong>{count}</strong></div>'
        for status, count in counts.items() if count
    ) or '<p class="empty">Nenhum KPI corresponde ao recorte solicitado.</p>'
    deviations = sorted(
        (item for item in selected if item["result"] in {"Error", "Warning"}),
        key=lambda item: (item["result"] != "Error", -item["device_results"].get(item["result"], 0), item["source"]["row"]),
    )[:30]
    cards = "".join(
        f'<article class="deviation" data-search="{e(item["name"].casefold())}" data-status="{e(item["result"])}">'
        f'<div class="eyebrow"><span class="badge {e(item["result"].lower())}" title="Status na fonte: {e(item["result"])}">{e(STATUS_LABELS[item["result"]])}</span><span>{e(item["category"])}</span></div>'
        f'<h3>{e(item["name"])}</h3><p><strong>{e(item["device_results"].get(item["result"], 0))}</strong> dispositivos com este status</p>'
        f'<details><summary>Ver fonte</summary><small>{e(item["source"]["file"])}, aba {e(item["source"]["sheet"])}, linha {e(item["source"]["row"])}</small></details></article>'
        for item in deviations
    ) or '<p class="empty">Sem desvios Error ou Warning neste recorte.</p>'
    css = ";".join(f"--{key}:{value}" for key, value in theme.items())
    scope = technology or "Toda a base"
    return f'''<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(scope)} | {e(client)}</title>
<style>:root{{{css};color-scheme:light}}
{DASHBOARD_CSS}</style></head>
<body><header class="hero"><div class="eyebrow">Fingerprint / painel de tecnologia</div><h1>{e(scope)}</h1><p>{e(client)} · Dados extraídos do Fingerprint. Use os desvios como ponto de partida para validação técnica e conversa comercial.</p></header>
<main><div class="grid"><div class="card"><strong>{total}</strong><span>KPIs no recorte</span></div><div class="card" data-result="Error"><strong>{counts["Error"]}</strong><span>KPIs com erro</span></div><div class="card" data-result="Warning"><strong>{counts["Warning"]}</strong><span>KPIs que pedem atenção</span></div><div class="card"><strong>{len(deviations)}</strong><span>Desvios em destaque (até 30)</span></div></div>
<div class="split"><section class="panel"><h2>Distribuição dos resultados</h2>{bars}<small>Contagem de KPIs; dispositivos são apresentados separadamente nos cartões.</small></section><section class="panel"><h2>Da evidência à proposta</h2><p>1. Investigue os desvios e valide os ativos afetados.</p><p>2. Qualifique impacto e prioridade com o cliente.</p><p>3. O vendedor define escopo e horas; custos dependem de entradas declaradas.</p><small>Este painel não calcula economia, risco financeiro nem horas de serviço.</small></section></div>
<section class="panel"><h2>Desvios para explorar</h2><div class="toolbar"><input id="search" type="search" aria-label="Buscar KPI" placeholder="Buscar KPI no painel"><button type="button" data-filter="all" aria-pressed="true">Todos</button><button type="button" data-filter="Error" aria-pressed="false">Erros</button><button type="button" data-filter="Warning" aria-pressed="false">Atenção</button><button type="button" onclick="window.print()">Imprimir</button></div><div class="deviations">{cards}</div><p id="visible-count" role="status"></p></section>
<footer>Fonte: {e(kpis["source_file"])}, aba Table of content. Recorte: {e(scope)}. Cada cartão informa sua linha de origem. Os nomes fictícios usam identidades visuais demonstrativas.</footer></main>
<script>{DASHBOARD_JS}</script></body></html>'''

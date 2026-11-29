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


CHART_CSS = """
.kpi-overview{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,285px),1fr));gap:1rem;margin:1rem 0}
.kpi-overview figure{margin:0;padding:1.1rem;border:1px solid #bdc8d3;border-radius:14px;background:#fff;color:#152b40}
.kpi-overview figcaption{font-size:1.18rem;font-weight:750;margin-bottom:1rem}
.mix{display:flex;gap:1.2rem;align-items:center;flex-wrap:wrap}
.ring{display:grid;place-items:center;width:105px;height:105px;border-radius:50%;print-color-adjust:exact}
.ring b{display:grid;place-items:center;width:72px;height:72px;background:white;border-radius:50%;font-size:1.35rem}
.key-row{display:flex;align-items:center;gap:.45rem}.key-row i{width:.8rem;height:.8rem;border-radius:2px}
.key-row b{margin-left:auto;padding-left:.75rem}.rank{margin:.55rem 0}.rank span{display:flex;justify-content:space-between}
.rank span{gap:.5rem}.rank b{white-space:nowrap}.reach{grid-column:1/-1}.rank meter{width:100%;height:1rem;accent-color:#126698}.kpi-overview a{color:#114e7d;text-decoration:underline}
"""


def visual_summary(items, destination, link_label):
    from collections import Counter
    statuses = Counter(item["result"] for item in items)
    categories = Counter(item["category"] for item in items if item["result"] == "Error")
    total = len(items)
    if not total:
        return ""
    groups = [("Erro", statuses["Error"], "#af302a"), ("Atenção", statuses["Warning"], "#af6800"),
              ("Conforme", statuses["Passed"], "#147659"),
              ("Outros resultados", total - sum(statuses[s] for s in ("Error", "Warning", "Passed")), "#65798c")]
    stops, legend = [], []
    end = 0
    for label, count, color in groups:
        start = end
        end += count * 100 / total
        if count:
            stops.append(f"{color} {start:.4f}% {end:.4f}%")
            legend.append(f'<div class="key-row"><i style="background:{color}"></i>{label}<b>{count}</b></div>')
    bars = []
    for category, count in categories.most_common():
        label = {"Security": "Segurança", "Software": "Software", "Performance": "Desempenho"}.get(category, category)
        bars.append(f'<div class="rank"><span>{escape(label)}<b>{count}</b></span><meter aria-label="{escape(label)}" '
                    f'min="0" max="{max(categories.values())}" value="{count}"></meter></div>')
    breakdown = "".join(bars) or "<p>Nenhum indicador com erro neste recorte.</p>"
    affected = sorted((k for k in items if k["result"] in {"Error", "Warning"}
                       and k["device_results"].get(k["result"], 0) > 0),
                      key=lambda k: (-k["device_results"][k["result"]], k["source"]["row"]))[:5]
    reach = ""
    if affected:
        maximum = affected[0]["device_results"][affected[0]["result"]]
        rows = []
        for k in affected:
            count = k["device_results"][k["result"]]
            name = escape(k["name"])
            rows.append(f'<div class="rank"><span>{name}<b>{count}</b></span>'
                        f'<meter value="{count}" max="{maximum}" aria-label="{name}"></meter>'
                        f'<small>{STATUS_LABELS[k["result"]]} · linha {k["source"]["row"]}</small></div>')
        reach = ('<figure class="reach"><figcaption>Quais desvios atingem mais equipamentos?</figcaption>'
                 + "".join(rows) + '<small>Até cinco desvios. Um equipamento pode aparecer em vários indicadores.</small></figure>')
    return (f'<section class="kpi-overview"><figure><figcaption>Estado dos {total} indicadores</figcaption>'
            f'<div class="mix"><div class="ring" aria-hidden="true" style="background:conic-gradient({",".join(stops)})">'
            f'<b>{total}</b></div><div>{"".join(legend)}</div></div></figure>'
            f'<figure><figcaption>Onde se concentram os erros?</figcaption>{breakdown}'
            f'<a href="#{destination}">{link_label} ↓</a></figure>{reach}</section>')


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
    return f'''<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Ferramenta de Análise · {e(scope)} | {e(client)}</title>
<style>:root{{{css};color-scheme:light}}
{DASHBOARD_CSS}{CHART_CSS}</style></head>
<body><header class="hero"><div class="eyebrow">Fingerprint · {e(scope)}</div><h1>Ferramenta de Análise</h1><p>{e(client)} · Dados extraídos do Fingerprint. Use os desvios como ponto de partida para validação técnica e conversa comercial.</p></header>
<main><div class="grid"><div class="card"><strong>{total}</strong><span>KPIs no recorte</span></div><div class="card" data-result="Error"><strong>{counts["Error"]}</strong><span>KPIs com erro</span></div><div class="card" data-result="Warning"><strong>{counts["Warning"]}</strong><span>KPIs que pedem atenção</span></div><div class="card"><strong>{len(deviations)}</strong><span>Desvios em destaque (até 30)</span></div></div>
{visual_summary(selected, "desvios", "Investigar os desvios")}
<details><summary>Consultar todos os status</summary>{bars}</details>
<section class="panel" id="desvios"><h2>Desvios para explorar</h2><div class="toolbar"><input id="search" type="search" aria-label="Buscar KPI" placeholder="Buscar KPI no painel"><button type="button" data-filter="all" aria-pressed="true">Todos</button><button type="button" data-filter="Error" aria-pressed="false">Erros</button><button type="button" data-filter="Warning" aria-pressed="false">Atenção</button><button type="button" onclick="window.print()">Imprimir</button></div><div class="deviations">{cards}</div><p id="visible-count" role="status"></p></section>
<footer>Fonte: {e(kpis["source_file"])}, aba Table of content. Recorte: {e(scope)}. Cada cartão informa sua linha de origem. Os nomes fictícios usam identidades visuais demonstrativas.</footer></main>
<script>{DASHBOARD_JS}</script></body></html>'''

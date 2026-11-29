"""Source-linked HTML reports with a small, reviewable color theme."""

import json
import os
import re
import sys
from decimal import Decimal
from html import escape
from pathlib import Path

from backend.branding import COLOR, load_branding
from backend.dashboard import CHART_CSS, visual_summary, STATUS_LABELS, render_dashboard
from backend.proposal_rules import charge_panel
from backend.scenarios import commercial_strategy, technical_analysis, load_pricing_reference, load_setup


THEME_PATH = Path(__file__).parents[1] / "config" / "report_theme.json"
def load_theme(client: str = "") -> dict:
    theme = json.loads(THEME_PATH.read_text())
    if set(theme) != {"brand", "accent", "background", "surface", "text"} or any(not isinstance(value, str) or not COLOR.fullmatch(value) for value in theme.values()):
        raise ValueError("Invalid HTML report theme")
    if client:
        theme.update(load_branding(client)["palette"])
    return theme


def render_report(kind: str, client: str, kpis: dict, details: list[dict], overview: dict, theme: dict,
                  offer_hours=None, hourly_rate=None, downtime_hours=None, downtime_cost_per_hour=None, charges=(), planning=None) -> str:
    if kind not in {"executive", "commercial"}:
        raise ValueError("Unknown HTML report kind")
    e = lambda value: escape(str(value), quote=True)
    css = ";".join(f"--{key}:{value}" for key, value in theme.items())
    title = "One Page Executivo (para o cliente)" if kind == "executive" else "Estratégia Comercial (interna ABB)"
    rows = "".join(
        f"<tr><th>{e(category)}</th><td>{e(counts.get('Error', 0))}</td><td>{e(counts.get('Warning', 0))}</td><td>{e(counts.get('Passed', 0))}</td></tr>"
        for category, counts in kpis["by_category"].items()
    )
    policy = load_pricing_reference()
    if planning:
        planning.apply(policy)
    if kind == "executive":
        strategy = commercial_strategy(client, kpis, details, overview, load_setup("commercial"), charges=charges, policy=policy)
        estimate = strategy["planning_estimate"]
        rate = Decimal(estimate["planning_rate_brl"])
        items = strategy["opportunities_to_qualify"]
        def money(amount):
            return "R$ " + format(Decimal(amount), ",.2f").translate(str.maketrans(",.", ".,"))
        cards = ""
        for item in items:
            action = item["recommendation"]["action"]
            hours = Decimal(item["effort"]["hours"])
            source = item["sources"]
            count = item["affected_devices"]
            cards += (f"<article><h3>{e(action)}</h3><p>{count} {'equipamento' if count == 1 else 'equipamentos'} · "
                      f"{format(hours.normalize(), 'f').replace('.', ',')} h · <strong>{money(hours * rate)}</strong></p>"
                      f"<details><summary>Ver diagnóstico e evidência</summary><p>{e(item['kpi'])} · {e(item['finding'])}</p>"
                      f"<p>{e(item['fingerprint_recommendation'])}</p><small>{e(source['kpi']['file'])}, linha {e(source['kpi']['row'])} · "
                      f"{e(source['detail']['file'])}, parágrafo {e(source['detail']['paragraph'])}</small></details></article>")
        errors = sum(group.get("Error", 0) for group in kpis["by_category"].values())
        warnings = sum(group.get("Warning", 0) for group in kpis["by_category"].values())
        note = f"A avaliação identificou {errors} indicadores com erro e {warnings} em atenção."
        terms_section = (f"<section class='panel'><h2>Investimento inicial estimado</h2><strong id='estimate'>{money(estimate['estimated_cost_brl'])}</strong>"
                         f"<p>{estimate['total_hours'].replace('.', ',')} h para as {len(items)} ações de desempenho priorizadas abaixo, "
                         f"incluindo {estimate['setup_hours']} h de preparação. Referência de {money(rate)}/h.</p>"
                         f"<small>Simulação de serviços. Peças, licenças, impostos e parada ficam fora do valor. "
                         f"Os demais desvios precisam de avaliação para precificação.</small></section>") if items else "<p>Sem ações com evidência suficiente para estimar um investimento.</p>"
        analysis = technical_analysis(client, kpis, load_setup("analysis"), details)
        priorities = "".join(
            f"<li><strong>{e(f['recommendation']['action'])}</strong> · {e(f['kpi'])}"
            f"<p>{e(f['recommendation']['risk'])} {f['affected_devices']} equipamento(s) com este resultado.</p>"
            f"<details><summary>Como verificar e onde conferir</summary><small>{e(f['recommendation']['origin'])}</small><p>{e(f['recommendation']['verify'])}</p>"
            f"<small>{e(kpis['source_file'])} · Table of content · linha {f['source_row']}</small></details></li>"
            for f in analysis["priorities"])
        if priorities:
            terms_section = ("<section class='panel' id='prioridades'><h2>Por onde começar</h2><small>"
                             + analysis["priority_basis"] + "</small><ol>" + priorities + "</ol></section>" + terms_section)
    else:
        setup = load_setup("commercial")
        strategy = commercial_strategy(client, kpis, details, overview, setup,
                                       offer_hours, hourly_rate, downtime_hours, downtime_cost_per_hour, charges=charges, policy=policy)
        cards = "".join(
            f"<article data-effort-status='{e(item['result'])}' data-devices='{e(item['affected_devices'])}' data-factor='{e(item['effort']['factor'])}'><h3>{e(item['kpi'])} · {e(STATUS_LABELS.get(item['result'], item['result']))}</h3>"
            f"<p><strong>{e(item['recommendation']['action'])}</strong></p><p>{e(item['recommendation']['verify'])}</p>"
            f"<p>{e(item['affected_devices'])} {'dispositivo afetado' if item['affected_devices'] == 1 else 'dispositivos afetados'} · "
            f"<strong><span data-hours>{e(item['effort']['hours'])}</span> h estimadas</strong></p><p data-package-state></p>"
            f"<details><summary>Conferir cálculo e prioridade</summary>"
            f"<p data-formula>({e(item['effort']['base_hours'])} h pelo status + {e(item['affected_devices'])} dispositivos × "
            f"{e(item['effort']['hours_per_device'])} h) × {e(item['effort']['factor'])} + {e(item['effort']['validation_hours'])} h de validação.</p>"
            f"<p>{e(item['effort']['family'])}. {e(item['effort']['reason'])}</p>"
            f"<p>Pontos de triagem: status {e(item['point_breakdown']['status'])}, recomendação "
            f"{e(item['point_breakdown']['recommendation'])}, faixa de dispositivos {e(item['point_breakdown']['device_band'])}.</p></details>"
            f"<details><summary>Consultar diagnóstico original e fontes</summary><p>{e(item['finding'])}</p>"
            f"<p><strong>Recomendação Fingerprint:</strong> {e(item['fingerprint_recommendation'])}</p>"
            f"<details><summary>Ver percurso do desvio ao serviço</summary><ol>"
            f"<li>Validar a evidência de {e(item['kpi'])} nos ativos afetados.</li>"
            f"<li>Qualificar com o cliente um serviço para executar a recomendação acima.</li>"
            f"<li>Executar e validar a tarefa prevista em <span data-hours>{e(item['effort']['hours'])}</span> h.</li>"
            f"</ol></details>"
            f"<details><summary>Ver fontes</summary><small>Fontes: {e(item['sources']['kpi']['file'])}, linha {e(item['sources']['kpi']['row'])}; "
            f"{e(item['sources']['detail']['file'])}, parágrafo {e(item['sources']['detail']['paragraph'])}</small></details></details></article>"
            for item in strategy["opportunities_to_qualify"]
        )
        terms = strategy["commercial_terms"]
        estimate = strategy["planning_estimate"]
        fields = [
            ("setup", "Preparação (h)", estimate["setup_hours"]),
            ("Error", "Base por erro (h)", policy["hours_by_status"]["Error"]),
            ("Warning", "Base por aviso (h)", policy["hours_by_status"]["Warning"]),
            ("device", "Por dispositivo (h)", policy["hours_per_affected_device"]),
            ("validation", "Validação por desvio (h)", policy["validation_hours"]),
            ("rate", "Tarifa de referência (R$/h)", estimate["planning_rate_brl"]),
        ]
        inputs = "".join(
            f'<label>{e(label)}<br><input name="{key}" type="number" min="0" max="1000000" step="any" required value="{e(value)}"></label>'
            for key, label, value in fields
        )
        planning = (
            f"<section class='panel'><h2>Esforço para atender todos os desvios selecionados</h2>"
            f"<p><strong><output id='estimate'>{e(estimate['total_hours'])} h · R$ {e(estimate['estimated_cost_brl'])}</output></strong></p>"
            f"<details><summary>Ajustar premissas deste cenário</summary><form id='effort-form'>"
            f"<div class='grid'>{inputs}</div><p><button type='reset'>Restaurar parâmetros de referência</button></p></form><details><summary>Levar estes ajustes para o chat</summary><p>Copie as premissas para a mensagem da proposta.</p><textarea id='handoff' readonly rows='5' style='width:100%'></textarea></details></details>"
            f"<details><summary>Arquivos usados nesta pauta</summary><ul><li>{e(kpis['source_file'])} · aba Table of content</li>"
            f"<li>{e(overview['source_file'])} · relatório detalhado de Performance</li></ul>"
            f"<small>Premissas de demonstração · política {e(estimate['version'])}. {e(estimate['scope'])}</small>"
        )
        planning += f"<p><small>{e(estimate['reference_file'])} · {e(estimate['pricing_note'])}</small></p></details></section>"
        labels = {"offer_hours": "Horas da oferta", "hourly_rate": "Tarifa por hora (R$)",
                  "downtime_hours": "Horas de parada hipotética", "downtime_cost_per_hour": "Custo de parada por hora (R$)"}
        offer = f"R$ {e(terms['offer_value_brl'])}" if terms["offer_value_brl"] is not None else "Pendente de horas e valor/hora"
        impact = f"R$ {e(terms['hypothetical_downtime_cost_brl'])}" if terms["hypothetical_downtime_cost_brl"] is not None else "Pendente de horas e custo/hora de parada"
        chosen_hours = e(terms["seller_supplied_inputs"].get("offer_hours", "A definir"))
        defaults = {"offer_hours": estimate["total_hours"], "hourly_rate": estimate["planning_rate_brl"]} if strategy["opportunities_to_qualify"] else {}
        offer_inputs = "".join(
            f'<label>{e(label)}<br><input form="effort-form" name="{name}" type="number" min="0" max="1000000" step="any" value="{e(terms["seller_supplied_inputs"].get(name, defaults.get(name, "")))}"></label>'
            for name, label in labels.items()
        )
        packages = "".join(
            f'<button type="button" data-package="{e(hours)}">{e(hours)} h</button> '
            for hours in terms["example_service_packages_hours"]
        )
        terms_section = (
            f"<section class='panel' id='proposta'><h2>Proposta de serviço</h2>"
            f"<p>Horas escolhidas pelo vendedor: <output id='chosen-hours'>{chosen_hours}</output></p>"
            f"<p>Valor da oferta: <output id='offer-value'>{offer}</output></p>"
            f"<p id='package-scope' role='status'></p><p>Simular pacote · {packages}</p>"
            f"<details><summary>Personalizar oferta e simular parada</summary><div class='grid'>{offer_inputs}</div><p>Cenário de custo de parada: <output id='impact'>{impact}</output></p>"
            f"<small>O pacote reserva a preparação e inclui tarefas inteiras em ordem de prioridade. "
            f"Um desvio que não couber fica pendente e o próximo elegível é avaliado. "
            f"O custo de parada é hipotético e depende das entradas declaradas.</small></details></section>"
        )
        note = "Simulação interna ABB. Confirme o escopo e a tarifa com o cliente antes de apresentar a proposta."
        terms_section = terms_section + planning
        if strategy["opportunities_to_qualify"]:
            first = strategy["opportunities_to_qualify"][0]
            terms_section += (f"<section class='panel'><h2>Plano de ação e business case</h2><ol>"
                              f"<li>Revisar com a manutenção o primeiro serviço proposto: {e(first['recommendation']['action'])}.</li>"
                              "<li>Confirmar equipamentos, responsável e janela de atendimento antes de fechar o pacote.</li>"
                              f"<li>Entregar evidência de conclusão: {e(first['recommendation']['verify'])}</li></ol>"
                              "<p>Investimento indicativo no quadro de oferta. Para justificar o benefício financeiro, "
                              "validar com o cliente a frequência dos incidentes, as horas evitáveis e o custo por hora. "
                              "O cenário de parada representa exposição hipotética; a economia efetiva depende dessa validação.</p></section>")
    tasks = strategy["opportunities_to_qualify"]
    if tasks:
        distribution = []
        total_hours = Decimal(estimate["total_hours"])
        for label, raw_hours in [("Preparação", estimate["setup_hours"])] + [
                (item["kpi"], item["effort"]["hours"]) for item in tasks]:
            hours = Decimal(raw_hours)
            distribution.append(f'<div class="rank" data-allocation><span>{e(label)}'
                                f'<b>{format(hours, "f").replace(".", ",")} h</b></span>'
                                f'<meter aria-label="{e(label)}" max="{max(total_hours, 1)}" value="{hours}"></meter></div>')
        terms_section += ('<section class="kpi-overview" id="allocation"><figure>'
                          '<figcaption>Como se distribuem as horas estimadas?</figcaption>'
                          + "".join(distribution) + '<small>Preparação e serviços do escopo completo.</small></figure></section>')
    if charges:
        extra = sum(Decimal(c["amount_brl"]) for c in charges)
        labor = Decimal(estimate["estimated_cost_brl"])
        initial = format(labor + extra, ",.2f").translate(str.maketrans(",.", ".,"))
        terms_section = (f"<section class='panel' data-extra='{extra}'><h2>Proposta com custos adicionais</h2>"
                         f"<strong>R$ <output id='combined'>{initial}</output></strong>"
                         "<p>Serviço mais os custos declarados para todos os equipamentos listados.</p></section>"
                         + charge_panel(charges) + terms_section)
    if kind == "executive" and analysis["priorities"]:
        terms_section = visual_summary(kpis["kpis"], "prioridades", "Ver ações recomendadas") + terms_section
    script = ESTIMATE_SCRIPT if kind == "commercial" else ""
    html = f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(title)} — {e(client)}</title>
<style>:root{{{css}}}*{{box-sizing:border-box}}body{{margin:0;background:var(--background);color:var(--text);font:16px/1.5 system-ui,sans-serif}}header{{background:linear-gradient(135deg,var(--brand),var(--brand) 70%,var(--accent));color:white;padding:2.5rem max(1.25rem,calc((100vw - 960px)/2));box-shadow:inset 0 -2px 0 #fff4,0 12px 24px #0002}}main{{max-width:960px;margin:auto;padding:1.5rem}}h1{{margin:0;font-size:clamp(2rem,5vw,3.25rem);line-height:1.1}}h2{{color:var(--brand)}}.lead{{border-left:5px solid var(--accent);padding:.6rem 1rem;background:var(--surface);border-radius:0 12px 12px 0}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:1rem}}article,.panel{{background:var(--surface);padding:1.2rem;border:1px solid #0001;border-radius:18px;margin:1rem 0;box-shadow:0 2px 2px #fff9 inset,0 10px 22px #00000013}}article{{border-top:4px solid var(--accent)}}.grid article h2{{font-size:2rem;margin:.1rem 0;color:var(--brand)}}table{{border-collapse:collapse;width:100%}}th,td{{text-align:left;padding:.6rem;border-bottom:1px solid #0002}}small{{color:var(--text);opacity:.72}}details{{margin-top:.7rem}}summary{{cursor:pointer;font-weight:600;color:var(--brand)}}summary:focus-visible{{outline:3px solid var(--accent);outline-offset:3px}}details small{{display:block;overflow-wrap:anywhere;margin-top:.5rem}}footer{{margin:2rem 0}}@media print{{body{{background:white}}header,article,.panel{{box-shadow:none;break-inside:avoid}}}}</style></head>
<body><header><h1>{e(title)}</h1><p>{e(client)}</p></header><main><p class="lead">{e(note)}</p>{terms_section}<details><summary>Consultar cobertura e resultados por categoria</summary><div class="grid"><article><h2>{e(kpis['total_kpis'])}</h2><p>KPIs registrados</p></article><article><h2>{e(overview['reported_nodes']['value'])}</h2><p>Nós reportados</p></article><article><h2>{e(overview['analyzed_nodes']['value'])}</h2><p>Nós analisados</p></article></div><section class="panel"><h2>Resultados por categoria</h2><table><thead><tr><th>Categoria</th><th>Erro</th><th>Atenção</th><th>Conforme</th></tr></thead><tbody>{rows}</tbody></table><small>Fonte: {e(kpis['source_file'])}, aba Table of content. Contagens de KPIs, não de dispositivos.</small></section></details><section><h2>{'Ações de desempenho incluídas na estimativa' if kind == 'executive' else 'Serviços avaliados para o pacote'}</h2><div class="{'grid' if kind == 'executive' else ''}">{cards}</div></section><footer><small>Cobertura: {e(overview['source_file'])}, parágrafos XML {e(overview['reported_nodes']['source_paragraph'])} e {e(overview['analyzed_nodes']['source_paragraph'])}. Gerado a partir de fontes Fingerprint.</small></footer></main></body></html>"""


    html = html.replace("</style>", REPORT_CONTRAST_CSS + CHART_CSS + "</style>", 1)
    return html.removesuffix("</body></html>") + script + "</body></html>"


REPORT_CONTRAST_CSS = """
:root{color-scheme:light}
body{background:#fff;color:#17212b;font-size:17px;line-height:1.55}
header{background:#17212b;border-bottom:6px solid var(--accent)}
h2,summary,.grid article h2{color:#17212b}
article,.panel,.lead{background:#f3f6fa;border-color:#a7b2bf}
article{border-top-color:var(--accent)}
th{background:#e2e9f1}
small{color:#344454;opacity:1;font-size:.9rem}
input,button{font:inherit;max-width:100%;min-height:2.5rem}
input:focus-visible,button:focus-visible{outline:3px solid #174a81;outline-offset:2px}
#offer-value{font-weight:750;font-size:1.6rem;color:#123d68}
#estimate{display:block;font-size:clamp(1.5rem,4vw,2.5rem);color:#123d68}
#package-scope,[data-package-state]{font-weight:700}
"""


ESTIMATE_SCRIPT = """<script>
const form = document.querySelector('#effort-form');
const result = document.querySelector('#estimate');
const hoursFormat = new Intl.NumberFormat('pt-BR', {maximumFractionDigits: 4});
const currency = new Intl.NumberFormat('pt-BR', {style: 'currency', currency: 'BRL'});
function recalculate() {
  const cards = document.querySelectorAll('[data-effort-status]');
  const scope = document.querySelector('#package-scope');
  const allocation = document.querySelector('#allocation');
  if (allocation) allocation.hidden = !form.checkValidity();
  if (!form.checkValidity()) {
    result.textContent = 'Preencha todos os parâmetros com valores válidos.';
    if (document.querySelector('#combined')) document.querySelector('#combined').textContent = '—';
    scope.textContent = '';
    for (const card of cards) card.querySelector('[data-package-state]').textContent = '';
    for (const id of ['chosen-hours', 'offer-value', 'impact']) document.getElementById(id).textContent = '—';
    return;
  }
  const value = name => form.elements.namedItem(name).valueAsNumber;
  let total = cards.length ? value('setup') : 0;
  const packageHours = value('offer_hours');
  const setupHours = total;
  const taskHours = [setupHours];
  let remaining = packageHours - setupHours;
  let included = 0;
  for (const card of cards) {
    const base = value(card.dataset.effortStatus);
    const devices = Number(card.dataset.devices);
    const perDevice = value('device');
    const validation = value('validation');
    const factor = Number(card.dataset.factor);
    const hours = (base + devices * perDevice) * factor + validation;
    taskHours.push(hours);
    total += hours;
    const fits = Number.isFinite(remaining) && hours <= remaining + 1e-9 && remaining >= 0;
    if (fits) {
      included++;
      remaining -= hours;
    }
    card.querySelector('[data-package-state]').textContent = Number.isFinite(packageHours)
      ? (fits ? 'Incluído no pacote' : 'Pendente para outra etapa')
      : '';
    for (const display of card.querySelectorAll('[data-hours]')) display.textContent = hoursFormat.format(hours);
    card.querySelector('[data-formula]').textContent =
      '(' + hoursFormat.format(base) + ' h pelo status + ' + devices + ' dispositivos × ' +
      hoursFormat.format(perDevice) + ' h) × ' + hoursFormat.format(factor) + ' + ' +
      hoursFormat.format(validation) + ' h de validação.';
  }
  document.querySelectorAll('[data-allocation]').forEach((row, index) => {
    const meter = row.querySelector('meter');
    meter.max = Math.max(1, total);
    meter.value = taskHours[index];
    row.querySelector('b').textContent = hoursFormat.format(taskHours[index]) + ' h';
  });
  result.textContent = hoursFormat.format(total) + ' h · ' + currency.format(total * value('rate'));
  const formatProduct = (left, right) => Number.isFinite(left) && Number.isFinite(right)
    ? currency.format(left * right) : 'Preencha as duas premissas';
  document.querySelector('#chosen-hours').textContent = Number.isFinite(packageHours) ? hoursFormat.format(packageHours) + ' h' : 'A definir';
  document.querySelector('#offer-value').textContent = formatProduct(packageHours, value('hourly_rate'));
  document.querySelector('#impact').textContent = formatProduct(value('downtime_hours'), value('downtime_cost_per_hour'));
  const extraPanel = document.querySelector('[data-extra]');
  if (extraPanel) document.querySelector('#combined').textContent = Number.isFinite(packageHours * value('hourly_rate'))
    ? hoursFormat.format(packageHours * value('hourly_rate') + Number(extraPanel.dataset.extra)) : '—';
  const handoff = Array.from(form.elements).filter(el => el.name && el.value !== '').map(el => (el.labels[0]?.textContent.trim() || el.name) + ' = ' + el.value);
  document.querySelector('#handoff').value = 'Somente para esta proposta de ' + document.querySelector('header p').textContent + ': ' + handoff.join(', ');
  scope.textContent = !Number.isFinite(packageHours) ? 'Escolha um pacote para ver o escopo.'
    : packageHours < setupHours ? 'O pacote não cobre a preparação.'
    : included + ' de ' + cards.length + ' tarefas cabem no pacote após reservar ' +
      hoursFormat.format(setupHours) + ' h de preparação. Saldo: ' + hoursFormat.format(Math.max(0, remaining)) + ' h.';
}
document.addEventListener('input', event => {
  if (event.target.form === form) recalculate();
});
for (const button of document.querySelectorAll('[data-package]')) {
  button.addEventListener('click', () => {
    form.elements.namedItem('offer_hours').value = button.dataset.package;
    recalculate();
  });
}
form.addEventListener('reset', () => setTimeout(recalculate, 0));
recalculate();
</script>"""


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("Usage: python -m backend.html_report <dashboard|executive|commercial> <client>")
    from backend.mcp_server import DATA_DIR, catalog, detailed_catalog, overview_catalog

    kind, client = sys.argv[1:]
    if client not in catalog() or (kind != "dashboard" and client not in detailed_catalog()):
        raise SystemExit("Unknown client or missing detailed report")
    output_dir = Path(os.environ.get("REPORT_DIR", "/data/reports"))
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"{re.sub(r'[^a-z0-9_-]', '-', client.lower())}-{kind}.html"
    if kind == "dashboard":
        html = render_dashboard(client, catalog()[client], load_theme(client), "Performance")
    else:
        html = render_report(kind, client, catalog()[client], detailed_catalog()[client], overview_catalog()[client], load_theme(client))
    path.write_text(html, encoding="utf-8")
    print(path)

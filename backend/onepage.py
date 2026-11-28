"""Export the deterministic Fingerprint executive brief as one landscape A4 page."""

import os
import re
import sys
from html import escape
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph

from backend.detailed import read_details, read_overview
from backend.ingest import read_kpis
from backend.report import load_policy, select_actions


INK = colors.HexColor("#193044")
MUTED = colors.HexColor("#526779")
BLUE = colors.HexColor("#17699A")
LINE = colors.HexColor("#DCE5EB")


def paragraph(text: str, width: float, size: float, bold: bool = False) -> tuple[Paragraph, float]:
    style = ParagraphStyle(
        "body", fontName="Helvetica-Bold" if bold else "Helvetica", fontSize=size,
        leading=size * 1.25, textColor=INK if bold else MUTED, alignment=TA_LEFT,
    )
    item = Paragraph(escape(str(text)).replace("\n", " "), style)
    _, height = item.wrap(width, 1000)
    return item, height


def card_lines(detail: dict, kpi: dict, number: int) -> list[tuple[str, bool]]:
    source = kpi["source"]
    detailed_source = detail["source"]
    return [
        (f"{number}. {detail['kpi']}  |  {detail['result']}", True),
        (f"Achado: {detail['finding']}", False),
        (f"Recomendação Fingerprint: {detail['recommendation']}", False),
        (f"Fontes: {source['file']}, {source['sheet']}, linha {source['row']}; "
         f"{detailed_source['file']}, parágrafo XML {detailed_source['paragraph']}", False),
    ]


def build_onepage(client: str, kpis: dict, details: list[dict], overview: dict, policy: dict, output: Path) -> None:
    page_width, page_height = landscape(A4)
    margin, gap = 34, 20
    column_width = (page_width - 2 * margin - gap) / 2
    available_height = page_height - 208
    actions = select_actions(kpis, details, policy)[:policy["max_actions"]]

    for size in (8.8, 8.2, 7.6, 7.0):
        columns = [[], []]
        heights = [0.0, 0.0]
        for number, (detail, kpi) in enumerate(actions, start=1):
            lines = card_lines(detail, kpi, number)
            rendered = [paragraph(text, column_width - 20, size + (1 if bold else 0), bold) for text, bold in lines]
            height = sum(item_height for _, item_height in rendered) + 28
            column = 0 if heights[0] <= heights[1] else 1
            columns[column].append((rendered, height))
            heights[column] += height + 9
        if max(heights) <= available_height:
            break
    else:
        raise ValueError("Executive actions do not fit on one page; reduce max_actions in executive.json")

    output.parent.mkdir(parents=True, exist_ok=True)
    pdf = canvas.Canvas(str(output), pagesize=landscape(A4))
    pdf.setTitle(f"Diagnóstico executivo - {client}")
    pdf.setAuthor("Fingerprint KPIs")
    pdf.setFillColor(INK)
    pdf.setFont("Helvetica-Bold", 20)
    pdf.drawString(margin, page_height - 42, f"Diagnóstico executivo | {client}")
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica", 9)
    pdf.drawString(margin, page_height - 59, "Resumo Fingerprint para validação técnica")

    pdf.setStrokeColor(LINE)
    pdf.line(margin, page_height - 70, page_width - margin, page_height - 70)
    pdf.setFillColor(BLUE)
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawString(margin, page_height - 91, f"{kpis['total_kpis']} KPIs registrados")
    pdf.drawString(margin + 237, page_height - 91, f"{overview['reported_nodes']['value']} nós no relatório de Performance")
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica", 8)
    pdf.drawString(margin, page_height - 107, "Indicadores por categoria (quantidade de KPIs)")
    for index, category in enumerate(("Performance", "Security", "Software")):
        counts = kpis["by_category"].get(category, {})
        label = f"{category}: {counts.get('Error', 0)} Error, {counts.get('Warning', 0)} Warning"
        pdf.drawString(margin + index * 258, page_height - 123, label)
    pdf.setFont("Helvetica", 7.3)
    pdf.drawString(margin, page_height - 138, f"Fonte dos KPIs: {kpis['source_file']}, aba Table of content")

    top = page_height - 158
    for column, cards in enumerate(columns):
        x = margin + column * (column_width + gap)
        y = top
        for rendered, height in cards:
            pdf.setStrokeColor(LINE)
            pdf.roundRect(x, y - height, column_width, height, 7, stroke=1, fill=0)
            text_y = y - 11
            for item, item_height in rendered:
                item.drawOn(pdf, x + 10, text_y - item_height)
                text_y -= item_height + 3
            y -= height + 9

    pdf.setStrokeColor(LINE)
    pdf.line(margin, 37, page_width - margin, 37)
    pdf.setFont("Helvetica", 7.5)
    pdf.setFillColor(MUTED)
    pdf.drawString(margin, 24, "Triagem: Error antes de Warning, na ordem do relatório. Prioridades e recomendações requerem validação técnica.")
    pdf.drawRightString(page_width - margin, 24, f"{len(actions)} ações | 1 página")
    pdf.showPage()
    pdf.save()


if __name__ == "__main__":
    if len(sys.argv) != 2 or not re.fullmatch(r"[A-Za-z0-9_-]+", sys.argv[1]):
        raise SystemExit("Usage: python -m backend.onepage <client>")
    client = sys.argv[1]
    source_dir = Path(os.environ.get("FINGERPRINT_DIR", "/data/fingerprint"))
    output_dir = Path(os.environ.get("REPORT_DIR", "/data/reports"))
    workbook = source_dir / f"Cliente {client} - todos os KPIs.xlsx"
    document = source_dir / f"Cliente {client}_Performance_Detailed_AllResults_English.docx"
    output_path = output_dir / f"{client.lower()}-onepage.pdf"
    build_onepage(client, read_kpis(workbook), read_details(document), read_overview(document), load_policy(), output_path)
    print(output_path)

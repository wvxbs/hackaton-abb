"""Extract evidence from Fingerprint detailed DOCX reports without an LLM."""

from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile


NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
RESULTS = {"Error", "Warning", "Uncertain", "Passed", "Info", "ToBeDone", "Skipped"}
FIELDS = {"Nodes", "Finding", "Explanation", "Recommendation", "Impact", "Reference"}


def read_details(path: Path) -> list[dict]:
    with ZipFile(path) as archive:
        document = ElementTree.fromstring(archive.read("word/document.xml"))

    paragraphs = []
    for number, paragraph in enumerate(document.findall(".//w:p", NS), start=1):
        text = "".join(node.text or "" for node in paragraph.findall(".//w:t", NS)).strip()
        if text:
            paragraphs.append((number, text))

    records = []
    kpi = None
    record = None
    field = None

    def finish():
        if record and record.get("finding"):
            records.append(record)

    for number, text in paragraphs:
        if "\ue000" <= text[0] <= "\uf8ff" and text[1:3] == "  ":
            finish()
            kpi = text[3:].strip()
            record = None
            field = None
        elif text.startswith("|") and text[1:] in RESULTS and kpi:
            finish()
            record = {
                "kpi": kpi,
                "result": text[1:],
                "source": {"file": path.name, "paragraph": number},
            }
            field = None
        elif record and text in FIELDS:
            field = text.lower()
        elif record and text in {".", "—"}:
            field = None
        elif record and field:
            record[field] = f"{record[field]} {text}" if field in record else text

    finish()
    return records

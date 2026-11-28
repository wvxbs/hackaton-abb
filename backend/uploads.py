"""Resolve original LibreChat attachments only for the active user and conversation."""

import re
from pathlib import Path
from urllib.parse import unquote, urlparse

from bson import ObjectId

from backend.detailed import read_details, read_overview
from backend.ingest import read_kpis


USER_ID = re.compile(r"^[0-9a-fA-F]{24}$")
CONVERSATION_ID = re.compile(r"^[A-Za-z0-9_-]{1,80}$")
MAX_FILE_BYTES = 40 * 1024 * 1024


def uploaded_path(record: dict, user_id: str, root: Path) -> Path:
    if record.get("source") != "local" or not isinstance(record.get("file_id"), str):
        raise ValueError("Attachment is not a local original file")
    encoded = urlparse(record.get("filepath", "")).path
    parts = Path(unquote(encoded)).parts
    if len(parts) != 4 or parts[:3] != ("/", "uploads", user_id):
        raise ValueError("Attachment path does not belong to this user")
    if not parts[3].startswith(record["file_id"] + "__"):
        raise ValueError("Attachment path does not match its file ID")
    user_root = (root / user_id).resolve()
    path = (user_root / parts[3]).resolve()
    if not path.is_relative_to(user_root) or not path.is_file():
        raise ValueError("Original attachment is unavailable")
    if path.stat().st_size > MAX_FILE_BYTES:
        raise ValueError("Attachment exceeds 40 MiB")
    return path


def read_attached(db, user_id: str, conversation_id: str, upload_root: Path, client_label: str = "") -> dict:
    if not USER_ID.fullmatch(user_id) or not CONVERSATION_ID.fullmatch(conversation_id):
        raise ValueError("Missing authenticated user or conversation")
    # shortcut: use the latest attachment message; add explicit file selection when histories need multiple runs.
    message = db.messages.find_one(
        {"user": user_id, "conversationId": conversation_id, "isCreatedByUser": True,
         "$or": [{"files.0": {"$exists": True}}, {"attachments.0": {"$exists": True}}]},
        {"files": 1, "attachments": 1}, sort=[("createdAt", -1)],
    )
    if not message:
        raise ValueError("No attached files found in this conversation")
    ids = {item.get("file_id") for item in (*message.get("files", []), *message.get("attachments", [])) if isinstance(item, dict) and item.get("file_id")}
    if not ids:
        raise ValueError("The latest attachment message has no file IDs")
    records = list(db.files.find(
        {"user": ObjectId(user_id), "file_id": {"$in": list(ids)}},
        {"file_id": 1, "filename": 1, "filepath": 1, "source": 1},
    ))
    if len(records) != len(ids):
        raise ValueError("One or more attachments are unavailable to this user")

    workbooks, documents = [], []
    for record in records:
        name = record.get("filename", "").lower()
        if name.endswith(".xlsx"):
            workbooks.append(record)
        elif name.endswith(".docx"):
            documents.append(record)
    if len(workbooks) != 1 or len(documents) > 1:
        raise ValueError("Attach exactly one Fingerprint XLSX and at most one Performance DOCX in one message")
    workbook = workbooks[0]
    if len(client_label) > 100:
        raise ValueError("Client label is too long")
    client = client_label.strip() or Path(workbook["filename"]).stem.replace("_", " ")
    workbook_path = uploaded_path(workbook, user_id, upload_root)
    kpis = read_kpis(workbook_path)
    kpis["source_file"] = workbook["filename"]
    for item in kpis["kpis"]:
        item["source"]["file"] = workbook["filename"]
    result = {"client": client, "kpis": kpis, "source_kind": "LibreChat attachment in this conversation"}
    if documents:
        document = documents[0]
        document_path = uploaded_path(document, user_id, upload_root)
        details = read_details(document_path)
        overview = read_overview(document_path)
        for item in details:
            item["source"]["file"] = document["filename"]
        overview["source_file"] = document["filename"]
        result.update(details=details, overview=overview)
        if not {item["name"] for item in kpis["kpis"]} & {item["kpi"] for item in details}:
            raise ValueError("XLSX and DOCX do not share any KPI names")
    return result


def compare_to_reference(uploaded: dict, reference: dict) -> dict:
    previous = {(item["category"], item["name"]): item for item in reference["kpis"]}
    current = {(item["category"], item["name"]): item for item in uploaded["kpis"]}
    changed = [
        {"category": category, "kpi": name, "previous_result": previous[(category, name)]["result"],
         "uploaded_result": item["result"], "previous_row": previous[(category, name)]["source"]["row"],
         "uploaded_row": item["source"]["row"]}
        for (category, name), item in current.items()
        if (category, name) in previous and item["result"] != previous[(category, name)]["result"]
    ]
    return {
        "reference_file": reference["source_file"], "uploaded_file": uploaded["source_file"],
        "changed_status_count": len(changed), "changed_status_examples": changed[:10],
        "new_kpis": len(current.keys() - previous.keys()),
        "missing_from_upload": len(previous.keys() - current.keys()),
    }

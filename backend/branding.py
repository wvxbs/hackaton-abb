"""Read operator-provided client palettes and existing visual reference files."""

import json
import os
import re
from pathlib import Path


BRANDING_DIR = Path(os.environ.get("BRANDING_DIR", "/data/branding"))
SAMPLE_BRANDING_DIR = Path(__file__).parents[1] / "config" / "brands"
COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")
MAX_REFERENCE_BYTES = 5 * 1024 * 1024
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}


def client_root(client: str, root: Path = BRANDING_DIR) -> Path:
    slug = re.sub(r"[^a-z0-9_-]+", "-", client.lower()).strip("-")
    if not slug or len(slug) > 80:
        raise ValueError("Invalid client name for branding")
    return root / slug


def load_branding(client: str, root: Path = BRANDING_DIR) -> dict:
    folder = client_root(client, root)
    manifest = folder / "brand.json"
    if not manifest.is_file():
        folder = client_root(client, SAMPLE_BRANDING_DIR)
        manifest = folder / "brand.json"
    if not manifest.is_file():
        return {"client": client, "configured": False, "palette": {}, "references": [], "identity": {}}
    data = json.loads(manifest.read_text(encoding="utf-8"))
    identity = data.get("identity", {})
    if not isinstance(identity, dict) or set(identity) - {"label", "status", "direction"} or any(not isinstance(value, str) or len(value) > 300 for value in identity.values()):
        raise ValueError("Invalid client visual identity")
    palette = data.get("palette", {})
    if not isinstance(palette, dict) or set(palette) - {"brand", "accent", "background", "surface", "text"} or any(not isinstance(value, str) or not COLOR.fullmatch(value) for value in palette.values()):
        raise ValueError("Invalid client color palette")
    references = data.get("references", [])
    if not isinstance(references, list) or len(references) > 10:
        raise ValueError("A client may declare at most ten visual references")
    checked = []
    for item in references:
        if not isinstance(item, dict) or set(item) != {"file", "role", "notes"} or any(not isinstance(item[key], str) for key in item):
            raise ValueError("Invalid visual reference entry")
        path = reference_path(folder, item["file"])
        checked.append({"file": item["file"], "role": item["role"][:80], "notes": item["notes"][:500],
                        "bytes": path.stat().st_size})
    return {"client": client, "configured": True, "palette": palette, "references": checked, "identity": identity,
            "source_file": str(manifest)}


def reference_path(folder: Path, filename: str) -> Path:
    if not filename or Path(filename).is_absolute():
        raise ValueError("Invalid visual reference path")
    path = (folder / filename).resolve()
    if not path.is_relative_to(folder.resolve()) or path.suffix.lower() not in IMAGE_SUFFIXES or not path.is_file():
        raise ValueError("Visual reference must be an existing image inside the client brand folder")
    if path.stat().st_size > MAX_REFERENCE_BYTES:
        raise ValueError("Visual reference exceeds 5 MiB")
    return path

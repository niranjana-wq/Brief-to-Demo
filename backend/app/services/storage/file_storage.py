"""File storage interface for attempt attachments.

Currently backed by local disk. Swap the body of save_file() for an
S3-compatible upload (returning the object's URL) once credentials are
available — callers only ever see a (name, url, extracted_text) tuple
either way, so nothing above this module needs to change.
"""

from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import UploadFile

from app.core.config import get_settings

# Mirrors the frontend's original client-side logic (handleFileSelect in
# ClientDemoFlow.jsx): only plain-text-ish files get their content read and
# fed into the pipeline prompt. Other file types are stored but the agents
# infer intent from the filename alone, same as before.
TEXT_EXTENSIONS = {".txt", ".md", ".csv", ".json"}
MAX_EXTRACTED_CHARS = 4000


async def save_file(file: UploadFile) -> tuple[str, str, str | None]:
    """Persist an uploaded file, returning (file_name, file_url, extracted_text)."""
    settings = get_settings()
    storage_dir = Path(settings.file_storage_dir)
    storage_dir.mkdir(parents=True, exist_ok=True)

    original_name = file.filename or "upload"
    suffix = Path(original_name).suffix.lower()
    stored_name = f"{uuid.uuid4()}{suffix}"
    destination = storage_dir / stored_name

    contents = await file.read()
    destination.write_bytes(contents)

    extracted_text = None
    if suffix in TEXT_EXTENSIONS:
        try:
            extracted_text = contents.decode("utf-8", errors="ignore")[:MAX_EXTRACTED_CHARS]
        except Exception:  # noqa: BLE001 — best-effort text extraction only
            extracted_text = None

    file_url = f"/uploads/{stored_name}"  # swap for the real S3 object URL once wired up
    return original_name, file_url, extracted_text

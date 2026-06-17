"""Lightweight text extraction for Phase 1.

Handles .txt and .pdf (digital text via pypdf). Image OCR and scanned-PDF OCR
are intentionally deferred to Phase 2 (reuses the notebook's OCREngine, cell 8),
where they run as async jobs. Returns (status, text).
"""
from __future__ import annotations

import io


def detect_doc_type(filename: str, mime: str) -> str:
    name = filename.lower()
    if mime.startswith("image/") or name.endswith((".png", ".jpg", ".jpeg", ".tiff", ".bmp")):
        return "image"
    if mime == "application/pdf" or name.endswith(".pdf"):
        return "pdf"
    if name.endswith((".txt", ".md")) or mime.startswith("text/"):
        return "text"
    if name.endswith((".doc", ".docx")):
        return "word"
    return "unknown"


def extract_text(data: bytes, doc_type: str) -> tuple[str, str | None]:
    """Return (status, extracted_text_or_None).

    status is one of: ready | needs_ocr | failed
    """
    try:
        if doc_type == "text":
            return "ready", data.decode("utf-8", errors="replace")
        if doc_type == "pdf":
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(data))
            pages = [page.extract_text() or "" for page in reader.pages]
            text = "\n".join(pages).strip()
            # No selectable text => scanned PDF; defer to OCR in Phase 2.
            return ("ready", text) if text else ("needs_ocr", None)
        if doc_type in ("image", "word"):
            # OCR (images) / docx parsing arrive in Phase 2.
            return "needs_ocr", None
        return "needs_ocr", None
    except Exception:  # noqa: BLE001 — record failure, never crash the upload
        return "failed", None

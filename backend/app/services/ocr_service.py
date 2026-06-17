"""Hebrew OCR for images and scanned PDFs (adapted from notebook cell 8).

Heavy deps (opencv, pytesseract, pymupdf) live in the optional [ml] extra and
the system needs tesseract-ocr + tesseract-ocr-heb. If anything is missing the
functions return None and the caller leaves the document as ``needs_ocr`` — the
app never crashes on a missing OCR stack.
"""
from __future__ import annotations

from app.core.config import settings


def ocr_available() -> bool:
    try:
        import cv2  # noqa: F401
        import numpy  # noqa: F401
        import pytesseract  # noqa: F401
    except Exception:  # noqa: BLE001
        return False
    return True


def _preprocess(img_bytes: bytes):
    """Grayscale -> upscale small scans -> denoise -> adaptive threshold."""
    import cv2
    import numpy as np

    arr = np.frombuffer(img_bytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        return None
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape[:2]
    if max(h, w) < 1600:
        scale = 1600 / max(h, w)
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    gray = cv2.fastNlMeansDenoising(gray, h=10)
    return cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 15
    )


def ocr_image(img_bytes: bytes) -> str | None:
    if not ocr_available():
        return None
    try:
        import pytesseract

        processed = _preprocess(img_bytes)
        if processed is None:
            return None
        text = pytesseract.image_to_string(processed, lang=settings.ocr_lang)
        text = text.strip()
        return text or None
    except Exception:  # noqa: BLE001
        return None


def ocr_pdf(pdf_bytes: bytes) -> str | None:
    """Rasterize each PDF page (PyMuPDF) and OCR it."""
    if not ocr_available():
        return None
    try:
        import fitz  # PyMuPDF
    except Exception:  # noqa: BLE001
        return None
    try:
        pages_text: list[str] = []
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        for page in doc:
            pix = page.get_pixmap(dpi=200)
            png = pix.tobytes("png")
            page_text = ocr_image(png)
            if page_text:
                pages_text.append(page_text)
        doc.close()
        joined = "\n".join(pages_text).strip()
        return joined or None
    except Exception:  # noqa: BLE001
        return None

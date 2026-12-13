from io import BytesIO
from pathlib import Path
from typing import Any, Dict

from PIL import Image
from pypdf import PdfReader


def extract_content(filename: str, content_bytes: bytes) -> Dict[str, Any]:
    """Extract text and basic metadata from uploaded PDF, image, or text bytes."""
    ext = Path(filename or "").suffix.lower()
    text = ""
    meta: Dict[str, Any] = {
        "filename": filename or "uploaded_file",
        "extension": ext,
        "byte_size": len(content_bytes),
    }

    if not content_bytes:
        meta["extraction_status"] = "empty_file"
        return {"text": "", "metadata": meta}

    if ext == ".pdf":
        try:
            reader = PdfReader(BytesIO(content_bytes))
            pages = []
            for idx, page in enumerate(reader.pages):
                page_text = (page.extract_text() or "").strip()
                if page_text:
                    pages.append(f"[Page {idx + 1}] {page_text}")
            text = "\n".join(pages).strip()
            meta["page_count"] = len(reader.pages)
            meta["extraction_status"] = "ok" if text else "no_text_layer"
        except Exception as exc:
            meta["extraction_status"] = "pdf_error"
            meta["error"] = str(exc)
    elif ext in {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff"}:
        try:
            with Image.open(BytesIO(content_bytes)) as img:
                meta["image_format"] = img.format
                meta["image_size"] = img.size
                meta["image_mode"] = img.mode
            meta["extraction_status"] = "image_metadata_only"
        except Exception as exc:
            meta["extraction_status"] = "image_error"
            meta["error"] = str(exc)
    else:
        try:
            text = content_bytes.decode("utf-8", errors="ignore").strip()
            meta["extraction_status"] = "ok" if text else "empty_text"
        except Exception as exc:
            meta["extraction_status"] = "decode_error"
            meta["error"] = str(exc)

    return {"text": text, "metadata": meta}

import os
from datetime import datetime
from typing import Any, Dict, List, Optional


def analyze_document_tampering(
    file_path: Optional[str] = None,
    extracted_text: Optional[str] = None,
    doc_type: Optional[str] = None,
) -> Dict[str, Any]:
    findings: List[Dict[str, Any]] = []
    metadata_history: List[Dict[str, str]] = []

    if file_path and os.path.exists(file_path):
        stat = os.stat(file_path)
        created_ts = datetime.fromtimestamp(getattr(stat, "st_birthtime", stat.st_ctime)).isoformat()
        modified_ts = datetime.fromtimestamp(stat.st_mtime).isoformat()
        metadata_history.append({
            "event": "File Metadata",
            "created_at": created_ts,
            "modified_at": modified_ts,
            "size_bytes": str(stat.st_size),
        })

        try:
            with open(file_path, "rb") as f:
                raw = f.read(262144)
            lower_raw = raw.lower()
            for tool_sig in (b"photoshop", b"illustrator", b"gimp", b"pixlr", b"canva"):
                if tool_sig in lower_raw:
                    findings.append({
                        "id": f"meta-{tool_sig.decode('utf-8', errors='ignore')}",
                        "type": "Metadata / Editor Signature",
                        "severity": "medium",
                        "reason": f"Editor signature '{tool_sig.decode('utf-8', errors='ignore')}' found in file header/metadata",
                        "box": {"x": 0.12, "y": 0.18, "width": 0.45, "height": 0.12},
                    })
        except OSError:
            pass

        try:
            from PIL import Image
            with Image.open(file_path) as img:
                exif = img.getexif() if hasattr(img, "getexif") else {}
                software = exif.get(305) if exif else None
                dt_orig = exif.get(36867) if exif else None
                dt_dig = exif.get(36868) if exif else None
                if software or dt_orig or dt_dig:
                    metadata_history.append({
                        "event": "EXIF Tags",
                        "software": str(software or "N/A"),
                        "date_original": str(dt_orig or "N/A"),
                        "date_digitized": str(dt_dig or "N/A"),
                    })
                if software and any(k in str(software).lower() for k in ("photoshop", "gimp", "editor", "paint")):
                    findings.append({
                        "id": "exif-software",
                        "type": "EXIF Software Modification",
                        "severity": "high",
                        "reason": f"Image EXIF Software tag indicates editing tool: {software}",
                        "box": {"x": 0.15, "y": 0.35, "width": 0.55, "height": 0.14},
                    })
        except Exception:
            pass

    text_val = (extracted_text or "").strip()
    if text_val and any(marker in text_val.lower() for marker in ("edited", "modified", "altered", "mismatch")):
        findings.append({
            "id": "text-anomaly",
            "type": "Font / Text Consistency Flag",
            "severity": "low",
            "reason": "Extracted text contains anomaly/mismatch notes requiring visual check",
            "box": {"x": 0.10, "y": 0.58, "width": 0.65, "height": 0.12},
        })

    return {
        "doc_type": doc_type or "Unknown",
        "tamper_detected": len(findings) > 0,
        "findings": findings,
        "metadata_history": metadata_history,
    }

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List

STANDARD_REUPLOAD_REASONS: List[str] = [
    "Blurry Passport",
    "Cut-off Transcript",
    "Missing Pages / Unreadable Text",
    "Metadata / Details Mismatch",
    "Certified Translation Required",
]


def build_reupload_request(doc_id: str, reason: str, reviewer_note: str = "") -> Dict[str, Any]:
    chosen_reason = reason if reason in STANDARD_REUPLOAD_REASONS else (reason or "Document Re-upload Requested")
    token = uuid.uuid4().hex[:12]
    reupload_url = f"http://localhost:3000/?reupload_token={token}&doc_id={doc_id}"
    timestamp = datetime.now(timezone.utc).isoformat()

    email_subject = f"Action Required: Please Re-upload Document ({chosen_reason})"
    email_body = (
        f"Hello,\n\n"
        f"Your document (ID: {doc_id}) requires a new upload due to: {chosen_reason}.\n"
        f"{f'Reviewer note: {reviewer_note}' if reviewer_note else ''}\n\n"
        f"Upload a clear replacement here: {reupload_url}\n"
    ).strip()

    return {
        "status": "reupload_requested",
        "reason": chosen_reason,
        "token": token,
        "reupload_url": reupload_url,
        "requested_at": timestamp,
        "email_preview": {
            "subject": email_subject,
            "body": email_body,
            "delivery_mode": "queued_local_preview",
        },
    }

from datetime import datetime
from typing import Any, Dict, List, Optional


def _parse_date(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    for fmt in ("%Y-%m-%dT%H:%M:%S.%fZ", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(value[:26], fmt)
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError:
        return None


def compute_triage_assessment(submission: Dict[str, Any]) -> Dict[str, Any]:
    score = 0.15
    reasons: List[str] = []

    ai_result = submission.get("ai_verification") or {}
    ai_status = (ai_result.get("status") or "").strip().lower()
    extracted_text = (submission.get("extracted_text") or submission.get("notes") or "").strip()
    tamper_report = submission.get("tamper_report") or {}
    tamper_findings = tamper_report.get("findings") or []

    if ai_status == "rejected":
        score += 0.45
        reasons.append("AI verification marked submission Rejected")
    elif ai_status in ("needs review", "flagged"):
        score += 0.25
        reasons.append("AI verification requires human review")
    elif not ai_result:
        score += 0.15
        reasons.append("AI verification not yet run")

    if not extracted_text:
        score += 0.20
        reasons.append("No extracted text or reviewer notes present")

    if tamper_findings:
        score += min(0.35, 0.15 * len(tamper_findings))
        reasons.append(f"{len(tamper_findings)} visual/metadata anomaly flag(s) detected")

    if submission.get("status") == "flagged":
        score += 0.20
        reasons.append("Submission manually flagged by reviewer")

    fraud_score = round(min(1.0, max(0.0, score)), 2)

    if fraud_score >= 0.65:
        risk_level = "High Risk"
    elif fraud_score >= 0.35:
        risk_level = "Needs Review"
    else:
        risk_level = "Low Risk"

    if not reasons:
        reasons.append("Standard metadata and legible text with no high-risk flags")

    return {
        "fraud_score": fraud_score,
        "risk_level": risk_level,
        "triage_reasons": reasons,
    }


def filter_and_sort_submissions(
    submissions: List[Dict[str, Any]],
    risk_level: Optional[str] = None,
    doc_type: Optional[str] = None,
    submitted_after: Optional[str] = None,
    sort_by: str = "fraud_score",
) -> List[Dict[str, Any]]:
    enriched: List[Dict[str, Any]] = []
    cutoff_dt = _parse_date(submitted_after)

    for item in submissions:
        copy_item = dict(item)
        triage = compute_triage_assessment(copy_item)
        copy_item.update(triage)

        if risk_level and risk_level.lower() != "all":
            if copy_item["risk_level"].lower() != risk_level.lower():
                continue

        if doc_type and doc_type.lower() != "all":
            item_doc_type = (copy_item.get("doc_type") or copy_item.get("document_type") or "").lower()
            if doc_type.lower() not in item_doc_type:
                continue

        if cutoff_dt:
            sub_dt = _parse_date(
                copy_item.get("submitted_at") or copy_item.get("created_at") or copy_item.get("date")
            )
            if sub_dt and sub_dt < cutoff_dt:
                continue

        enriched.append(copy_item)

    if sort_by == "fraud_score":
        enriched.sort(key=lambda x: x.get("fraud_score", 0.0), reverse=True)
    elif sort_by == "date_desc":
        enriched.sort(
            key=lambda x: _parse_date(x.get("submitted_at") or x.get("created_at") or "") or datetime.min,
            reverse=True,
        )

    return enriched

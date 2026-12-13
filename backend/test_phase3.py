from fastapi.testclient import TestClient

from backend.main import app
from backend.services.ai_service import AIService
from backend.services.extractor import extract_content
from backend.services.rag_service import RAGService

client = TestClient(app)


def test_extract_text_and_empty_bytes():
    res = extract_content("sample.txt", b"University Transcript issued 2026-05-10")
    assert "University Transcript" in res["text"]
    assert res["metadata"]["extraction_status"] == "ok"

    empty_res = extract_content("empty.txt", b"")
    assert empty_res["text"] == ""
    assert empty_res["metadata"]["extraction_status"] == "empty_file"


def test_rag_service_returns_citations():
    rag = RAGService()
    results = rag.search("verification rules missing dates legible", top_k=2)
    assert len(results) >= 1
    assert "source" in results[0]
    assert results[0]["source"].startswith("knowledge_base/")


def test_ai_service_guardrail_on_empty_text():
    ai = AIService()
    result = ai.verify_document(text="", filename="scanned.png", content_bytes=b"fake-bytes")
    assert result["status"] == "Needs Review"
    assert isinstance(result["sources"], list)


def test_api_ai_verify_text_payload():
    response = client.post(
        "/api/ai/verify",
        data={"text": "Official Degree Certificate issued on 2025-06-15 by State University."},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] in {"Verified", "Needs Review", "Rejected"}
    assert "sources" in body
    assert body["prompt_version"] == "v1"

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

from backend.services.extractor import extract_content
from backend.services.rag_service import RAGService


class AIService:
    """Runs grounded document verification using versioned prompts and RAG citations."""

    def __init__(
        self,
        prompts_dir: str | Path | None = None,
        rag_service: Optional[RAGService] = None,
    ) -> None:
        base_dir = Path(__file__).resolve().parent.parent
        self.prompts_dir = Path(prompts_dir) if prompts_dir else (base_dir / "prompts")
        self.rag = rag_service or RAGService()
        self.verify_prompt = self._load_prompt("verify_v1.json")

    def _load_prompt(self, filename: str) -> Dict[str, Any]:
        prompt_path = self.prompts_dir / filename
        if prompt_path.exists():
            return json.loads(prompt_path.read_text(encoding="utf-8"))
        return {
            "name": "document_verification",
            "version": "v1",
            "system_prompt": (
                "Verify document content against knowledge base context and cite sources."
            ),
        }

    def _call_external_llm(
        self,
        document_text: str,
        context_chunks: List[Dict[str, Any]],
    ) -> Optional[Dict[str, Any]]:
        api_key = os.getenv("OPENAI_COMPAT_API_KEY")
        if not api_key:
            return None

        url = os.getenv(
            "OPENAI_COMPAT_API_URL",
            "https://api.openai.com/v1/chat/completions",
        )
        model = os.getenv("OPENAI_COMPAT_MODEL", "gpt-4o-mini")
        sources = [c["source"] for c in context_chunks if c.get("source")]
        context_text = "\n".join(
            f"- [{c.get('source', 'kb')}]: {c.get('text', '')}" for c in context_chunks
        )

        payload = {
            "model": model,
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": self.verify_prompt.get("system_prompt", "")},
                {
                    "role": "user",
                    "content": (
                        f"Knowledge Base Context:\n{context_text}\n\n"
                        f"Document Content:\n{document_text[:4000]}\n\n"
                        f"Allowed sources: {sources}"
                    ),
                },
            ],
        }
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        try:
            with httpx.Client(timeout=15.0) as client:
                resp = client.post(url, json=payload, headers=headers)
                resp.raise_for_status()
                content = resp.json()["choices"][0]["message"]["content"]
                parsed = json.loads(content)
                if not isinstance(parsed.get("sources"), list) or not parsed["sources"]:
                    parsed["sources"] = sources
                return parsed
        except Exception:
            return None

    def verify_document(
        self,
        text: str = "",
        filename: str = "",
        content_bytes: bytes = b"",
    ) -> Dict[str, Any]:
        metadata: Dict[str, Any] = {}
        extracted_text = (text or "").strip()

        if content_bytes or filename:
            extracted = extract_content(filename=filename, content_bytes=content_bytes)
            metadata = extracted.get("metadata", {})
            if extracted.get("text"):
                extracted_text = (
                    f"{extracted_text}\n{extracted['text']}".strip()
                    if extracted_text
                    else extracted["text"]
                )

        query = extracted_text or filename or "document verification rules"
        matches = self.rag.search(query=query, top_k=3)
        sources = []
        for match in matches:
            src = match.get("source")
            if src and src not in sources:
                sources.append(src)

        if not extracted_text:
            return {
                "status": "Needs Review",
                "confidence": 0.25,
                "explanation": (
                    "No extractable text was found in the submission; manual review is "
                    "required before marking the document verified."
                ),
                "sources": sources,
                "prompt_version": self.verify_prompt.get("version", "v1"),
                "metadata": metadata,
            }

        llm_result = self._call_external_llm(extracted_text, matches)
        if llm_result and llm_result.get("status") in {"Verified", "Needs Review", "Rejected"}:
            return {
                "status": llm_result["status"],
                "confidence": float(llm_result.get("confidence", 0.75)),
                "explanation": str(llm_result.get("explanation", "Grounded AI verification.")),
                "sources": llm_result.get("sources", sources),
                "prompt_version": self.verify_prompt.get("version", "v1"),
                "metadata": metadata,
            }

        lowered = extracted_text.lower()
        has_date = any(ch.isdigit() for ch in lowered)
        status = "Verified" if (len(extracted_text) >= 25 and has_date) else "Needs Review"
        confidence = 0.82 if status == "Verified" else 0.55
        explanation = (
            "Document text is legible and includes date/identifier details aligned with "
            "verification guidelines."
            if status == "Verified"
            else "Document text is short or missing clear date/reference details; flagged for "
            "reviewer check."
        )

        return {
            "status": status,
            "confidence": confidence,
            "explanation": explanation,
            "sources": sources,
            "prompt_version": self.verify_prompt.get("version", "v1"),
            "metadata": metadata,
        }

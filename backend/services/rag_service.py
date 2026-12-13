import hashlib
import math
import os
import re
from pathlib import Path
from typing import Any, Dict, List

try:
    from qdrant_client import QdrantClient
    from qdrant_client.models import Distance, PointStruct, VectorParams
except Exception:  # pragma: no cover
    QdrantClient = None  # type: ignore
    Distance = None  # type: ignore
    PointStruct = None  # type: ignore
    VectorParams = None  # type: ignore

VECTOR_DIM = 64
COLLECTION_NAME = "docverify_knowledge_base"


def _embed_text(text: str, dim: int = VECTOR_DIM) -> List[float]:
    """Deterministic lightweight bag-of-tokens embedding for local & CI testing."""
    vec = [0.0] * dim
    tokens = re.findall(r"[a-z0-9_]+", (text or "").lower())
    if not tokens:
        return vec
    for token in tokens:
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        idx = int.from_bytes(digest[:2], "big") % dim
        sign = 1.0 if (digest[2] % 2 == 0) else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        vec = [v / norm for v in vec]
    return vec


def _cosine_similarity(a: List[float], b: List[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


class RAGService:
    """Retrieves relevant knowledge base snippets with source citations."""

    def __init__(self, kb_dir: str | Path | None = None) -> None:
        base_dir = Path(__file__).resolve().parent.parent
        self.kb_dir = Path(kb_dir) if kb_dir else (base_dir / "knowledge_base")
        self.chunks: List[Dict[str, Any]] = []
        self._qdrant = None
        self._use_qdrant = False

        self._load_knowledge_base()
        self._init_qdrant()

    def _load_knowledge_base(self) -> None:
        chunks: List[Dict[str, Any]] = []
        if self.kb_dir.exists():
            for md_path in sorted(self.kb_dir.glob("*.md")):
                raw = md_path.read_text(encoding="utf-8")
                paragraphs = [p.strip() for p in re.split(r"\n\s*\n", raw) if p.strip()]
                for idx, para in enumerate(paragraphs):
                    chunks.append(
                        {
                            "id": f"{md_path.stem}_{idx}",
                            "source": f"knowledge_base/{md_path.name}",
                            "text": para,
                            "vector": _embed_text(para),
                        }
                    )
        self.chunks = chunks

    def _init_qdrant(self) -> None:
        qdrant_url = os.getenv("QDRANT_URL")
        if not qdrant_url or QdrantClient is None:
            return
        try:
            client = QdrantClient(url=qdrant_url)
            client.recreate_collection(
                collection_name=COLLECTION_NAME,
                vectors_config=VectorParams(size=VECTOR_DIM, distance=Distance.COSINE),
            )
            points = [
                PointStruct(
                    id=i + 1,
                    vector=chunk["vector"],
                    payload={"source": chunk["source"], "text": chunk["text"]},
                )
                for i, chunk in enumerate(self.chunks)
            ]
            if points:
                client.upsert(collection_name=COLLECTION_NAME, points=points)
            self._qdrant = client
            self._use_qdrant = True
        except Exception:
            self._qdrant = None
            self._use_qdrant = False

    def search(self, query: str, top_k: int = 3) -> List[Dict[str, Any]]:
        if not query or not query.strip() or not self.chunks:
            return []

        query_vec = _embed_text(query)

        if self._use_qdrant and self._qdrant is not None:
            try:
                hits = self._qdrant.search(
                    collection_name=COLLECTION_NAME,
                    query_vector=query_vec,
                    limit=top_k,
                )
                results = []
                for hit in hits:
                    payload = hit.payload or {}
                    results.append(
                        {
                            "source": payload.get("source", "knowledge_base"),
                            "text": payload.get("text", ""),
                            "score": round(float(hit.score), 4),
                        }
                    )
                if results:
                    return results
            except Exception:
                pass

        scored = []
        for chunk in self.chunks:
            score = _cosine_similarity(query_vec, chunk["vector"])
            scored.append(
                {
                    "source": chunk["source"],
                    "text": chunk["text"],
                    "score": round(float(score), 4),
                }
            )
        scored.sort(key=lambda item: item["score"], reverse=True)
        return scored[:top_k]

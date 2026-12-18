"""
Scope-Isolated Unified Retrieval Service:
Retains the shared PersistentClient singleton and E5-small query embedder,
while delegating retrieval to HybridRetriever (FTS5 + standardized Cosine Chroma v2 + RRF + Entity Graph).
"""
from __future__ import annotations

import threading
from typing import Literal, Optional

import chromadb
from pydantic import BaseModel

from backend.config import settings
from backend.services.catalog import canonical_subject_id_for_api
from backend.services.knowledge.hybrid_retriever import get_hybrid_retriever


class RetrievalEvidence(BaseModel):
    chunk_id: str
    subject_id: str
    chapter_id: str
    chapter_number: int
    chapter_title: str
    source_document: str
    pdf_page: Optional[int] = None
    book_page: Optional[int] = None
    chapter_pdf_page: Optional[int] = None
    content: str
    distance: float
    verification_status: str = "verified"


class RetrievalResult(BaseModel):
    subject_id: str
    chat_scope: Literal["subject", "chapter"]
    chapter_id: Optional[str] = None
    query: str
    status: Literal["success", "no_evidence", "insufficient_evidence", "error"]
    message: Optional[str] = None
    evidences: list[RetrievalEvidence] = []


_chroma_lock = threading.Lock()
_chroma_client: Optional[chromadb.ClientAPI] = None


def get_chroma_client() -> chromadb.ClientAPI:
    """Shared ChromaDB PersistentClient singleton preventing SQLite lock or HNSW handle contention."""
    global _chroma_client
    with _chroma_lock:
        if _chroma_client is None:
            settings.vectorstore_path.mkdir(parents=True, exist_ok=True)
            _chroma_client = chromadb.PersistentClient(path=str(settings.vectorstore_path))
        return _chroma_client


def normalize_subject_id(subject_id: str) -> str:
    return canonical_subject_id_for_api(subject_id)


def parse_chapter_number(chapter_id: str) -> Optional[int]:
    digits = "".join(c for c in (chapter_id or "") if c.isdigit())
    return int(digits) if digits else None


def embed_query_e5(query: str) -> list[float]:
    from backend.services.indexing import embed_passages  # shared SentenceTransformer singleton

    model = __import__("backend.services.indexing", fromlist=["get_embedding_model"]).get_embedding_model()
    vec = model.encode([f"query: {query}"], normalize_embeddings=True, show_progress_bar=False)[0]
    return vec.tolist()


class RetrievalService:
    def get_collection_name(self, subject_id: str) -> str:
        return "vidyaverse_v2_cosine"

    def _parse_chunk_evidence(
        self, subject_id: str, chunk_id: str, text: str, meta: dict, distance: float
    ) -> RetrievalEvidence:
        chap_id = str(meta.get("chapter_id") or "")
        ch_num = int(meta.get("chapter_number") or parse_chapter_number(chap_id) or 0)
        phys_p = meta.get("physical_page") or meta.get("page_number")
        prn_p = meta.get("printed_page")
        try:
            book_p_int = int(prn_p) if prn_p else None
        except Exception:
            book_p_int = None

        return RetrievalEvidence(
            chunk_id=chunk_id,
            subject_id=subject_id,
            chapter_id=chap_id,
            chapter_number=ch_num,
            chapter_title=str(meta.get("chapter_title") or meta.get("chapter_name") or chap_id),
            source_document=str(meta.get("source_id") or meta.get("source_pdf") or "textbook"),
            pdf_page=int(phys_p) if phys_p is not None else None,
            book_page=book_p_int,
            chapter_pdf_page=int(phys_p) if phys_p is not None else None,
            content=text,
            distance=round(max(0.0, 1.0 - float(meta.get("cosine_sim", 1.0 - distance))), 4),
            verification_status=str(meta.get("source_type") or "verified"),
        )

    def retrieve(
        self,
        subject_id: str,
        query: str,
        chat_scope: Literal["subject", "chapter"] = "chapter",
        chapter_id: Optional[str] = None,
        top_k: int = 5,
        similarity_threshold: Optional[float] = None,
        board_id: Optional[str] = None,
        standard: Optional[int] = None,
        classroom_id: Optional[str] = None,
        persona_id: Optional[str] = None,
    ) -> RetrievalResult:
        api_sub = canonical_subject_id_for_api(subject_id)
        if chat_scope == "chapter" and not chapter_id:
            return RetrievalResult(
                subject_id=api_sub,
                chat_scope=chat_scope,
                chapter_id=None,
                query=query,
                status="error",
                message="chapter_id is required when chat_scope is 'chapter'.",
            )

        exact_chap = chapter_id if chat_scope == "chapter" else None
        res = get_hybrid_retriever().retrieve(
            query=query,
            subject_id=api_sub,
            chapter_id=exact_chap,
            board_id=board_id,
            standard=standard,
            classroom_id=classroom_id,
            persona_id=persona_id,
            top_k=top_k,
        )
        evidences: list[RetrievalEvidence] = []
        for item in res["chunks"]:
            md = dict(item.get("metadata") or {})
            cos_sim = float(item.get("cosine_sim") or 0.0)
            md["cosine_sim"] = cos_sim
            evidences.append(
                self._parse_chunk_evidence(
                    subject_id=api_sub,
                    chunk_id=item["chunk_id"],
                    text=item["content"],
                    meta=md,
                    distance=max(0.0, 1.0 - cos_sim),
                )
            )

        status: Literal["success", "no_evidence", "insufficient_evidence", "error"] = (
            "success" if evidences else "no_evidence"
        )
        return RetrievalResult(
            subject_id=api_sub,
            chat_scope=chat_scope,
            chapter_id=exact_chap,
            query=query,
            status=status,
            message=None if evidences else "No strong curriculum passages matched this query.",
            evidences=evidences,
        )


_retrieval_svc: Optional[RetrievalService] = None


def get_retrieval_service() -> RetrievalService:
    global _retrieval_svc
    if _retrieval_svc is None:
        _retrieval_svc = RetrievalService()
    return _retrieval_svc

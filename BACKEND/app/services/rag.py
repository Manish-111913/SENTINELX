"""Threat-intel RAG (supports C2): retrieval-grounded ATT&CK context for the
narrative generator (THREAT_INTEL.md §3, AI_MODELS.md §3.5, AI_CONTRACTS.md
§5). Retrieval is exact technique-ID match FIRST, then semantic top-3
neighbors — never open-ended semantic search alone, so grounding stays
traceable to real `threat_techniques` rows, not the LLM's own memory.
"""
from __future__ import annotations

from pathlib import Path

import chromadb
from chromadb.utils import embedding_functions
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models import ThreatTechnique

CHROMA_DIR = Path(__file__).resolve().parent.parent.parent / "chroma"
COLLECTION_NAME = "threat_techniques"
EMBEDDING_MODEL = "all-MiniLM-L6-v2"
DEFAULT_K_NEIGHBORS = 3

_client = None
_collection = None
_embedding_fn = None


def _get_embedding_fn():
    global _embedding_fn
    if _embedding_fn is None:
        _embedding_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
            model_name=EMBEDDING_MODEL
        )
    return _embedding_fn


def _get_client():
    global _client
    if _client is None:
        CHROMA_DIR.mkdir(parents=True, exist_ok=True)
        _client = chromadb.PersistentClient(
            path=str(CHROMA_DIR),
            settings=chromadb.Settings(anonymized_telemetry=False),
        )
    return _client


def _get_collection():
    global _collection
    if _collection is None:
        _collection = _get_client().get_or_create_collection(
            name=COLLECTION_NAME, embedding_function=_get_embedding_fn()
        )
    return _collection


def _document_text(technique: ThreatTechnique) -> str:
    return f"{technique.name}. {technique.description} Mitigation: {technique.mitigation}"


def _metadata_to_doc(metadata: dict) -> dict:
    """AI_CONTRACTS.md §5 TechniqueDoc shape."""
    return {
        "technique_id": metadata["technique_id"],
        "name": metadata["name"],
        "tactic": metadata["tactic"],
        "severity": float(metadata["severity"]),
        "description": metadata["description"],
        "mitigation": metadata["mitigation"],
    }


def ensure_index(db: Session | None = None) -> None:
    """One-time index build if the collection is empty (AI_ENV_SETUP.md §5:
    "skip rebuild if the collection is non-empty"). Safe to call on every
    startup and before every retrieve() — self-heals if threat_techniques
    wasn't seeded yet the first time this ran."""
    collection = _get_collection()
    if collection.count() > 0:
        return

    owns_session = db is None
    db = db or SessionLocal()
    try:
        techniques = db.query(ThreatTechnique).all()
        if not techniques:
            return
        collection.add(
            ids=[t.technique_id for t in techniques],
            documents=[_document_text(t) for t in techniques],
            metadatas=[
                {
                    "technique_id": t.technique_id,
                    "name": t.name,
                    "tactic": t.tactic,
                    "severity": t.severity,
                    "description": t.description,
                    "mitigation": t.mitigation,
                }
                for t in techniques
            ],
        )
    finally:
        if owns_session:
            db.close()


def retrieve(
    technique_id: str,
    predicted_class: str,
    k_neighbors: int = DEFAULT_K_NEIGHBORS,
    db: Session | None = None,
) -> list[dict]:
    """rag.retrieve(technique_id, predicted_class) -> list[TechniqueDoc]
    (AI_CONTRACTS.md §5). Exact technique-ID match first (if it exists), then
    up to k_neighbors semantic neighbors of that technique's own text — never
    duplicated, and gracefully returns fewer than k_neighbors if the corpus is
    smaller than requested."""
    ensure_index(db)
    collection = _get_collection()

    exact = collection.get(ids=[technique_id], include=["metadatas", "documents"])
    exact_doc = _metadata_to_doc(exact["metadatas"][0]) if exact["ids"] else None
    query_text = exact["documents"][0] if exact["ids"] else predicted_class

    neighbors: list[dict] = []
    if collection.count() > 0:
        results = collection.query(query_texts=[query_text], n_results=k_neighbors + 1)
        result_ids = results["ids"][0] if results["ids"] else []
        result_metas = results["metadatas"][0] if results["metadatas"] else []
        for neighbor_id, metadata in zip(result_ids, result_metas):
            if neighbor_id == technique_id:
                continue
            neighbors.append(_metadata_to_doc(metadata))
            if len(neighbors) == k_neighbors:
                break

    return ([exact_doc] if exact_doc else []) + neighbors

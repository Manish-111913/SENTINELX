"""Tests for RAG retrieval (THREAT_INTEL.md §3, AI_MODELS.md §3.5,
AI_CONTRACTS.md §5)."""
import json
from pathlib import Path

import pytest

from app.db import SessionLocal
from app.models import ThreatTechnique
from app.services import rag
from app.services.threat_map import CLASS_TECHNIQUE_MAP

ATTACK_SUBSET_PATH = Path(__file__).parent.parent / "app" / "data" / "attack_subset.json"


@pytest.fixture(scope="module", autouse=True)
def _isolated_index(tmp_path_factory):
    # Own Chroma dir so this test doesn't depend on (or pollute) the dev
    # chroma/ directory, and seeds the real 3 techniques so it doesn't depend
    # on seed.py having run in this test session.
    rag.CHROMA_DIR = tmp_path_factory.mktemp("chroma")
    rag._client = None
    rag._collection = None

    db = SessionLocal()
    try:
        techniques = json.loads(ATTACK_SUBSET_PATH.read_text(encoding="utf-8"))
        for t in techniques:
            exists = (
                db.query(ThreatTechnique)
                .filter(ThreatTechnique.technique_id == t["technique_id"])
                .first()
            )
            if not exists:
                db.add(ThreatTechnique(**t))
        db.commit()
    finally:
        db.close()

    yield

    rag._client = None
    rag._collection = None


def test_ensure_index_builds_collection_from_threat_techniques():
    rag.ensure_index()
    assert rag._get_collection().count() >= 3


def test_ensure_index_is_a_no_op_once_populated():
    rag.ensure_index()
    count_before = rag._get_collection().count()
    rag.ensure_index()
    assert rag._get_collection().count() == count_before


@pytest.mark.parametrize(
    "predicted_class,expected_technique_id", sorted(CLASS_TECHNIQUE_MAP.items())
)
def test_retrieve_returns_mapped_technique_for_each_class(predicted_class, expected_technique_id):
    docs = rag.retrieve(expected_technique_id, predicted_class)
    assert docs
    assert docs[0]["technique_id"] == expected_technique_id
    for doc in docs:
        assert set(doc.keys()) == {
            "technique_id",
            "name",
            "tactic",
            "severity",
            "description",
            "mitigation",
        }


def test_retrieve_includes_semantic_neighbors_without_duplicates():
    docs = rag.retrieve("T1498", "DoS-Hulk", k_neighbors=3)
    # Only 3 techniques are seeded total; excluding the exact match, at most 2
    # neighbors can exist — retrieve() must not error or pad with duplicates.
    technique_ids = [d["technique_id"] for d in docs]
    assert technique_ids[0] == "T1498"
    assert len(technique_ids) == len(set(technique_ids))
    assert len(technique_ids) <= 3


def test_retrieve_falls_back_to_class_query_when_technique_unmapped():
    docs = rag.retrieve("T9999", "SomeUnmappedClass", k_neighbors=2)
    assert isinstance(docs, list)
    assert all(d["technique_id"] != "T9999" for d in docs)

"""W6 dataset status + baseline comparison (W6_CROSS_DATASET.md §4/§5,
V2_AI_CONTRACTS.md W6). The Gaspar 2024 reference numbers are never
hardcoded/guessed in code — this repo has no citation or reported metrics
for that paper anywhere, so the comparison honestly reports them as missing
until a real reference file is supplied (see GASPAR_REFERENCE_PATH below).
"""
from __future__ import annotations

import json
from pathlib import Path

from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split
from sklearn.neural_network import MLPClassifier

from app.v2.data import registry
from app.v2.data.loaders import adfa

# Documented, currently-absent-by-design: drop a JSON file here shaped like
# {"accuracy":.., "precision":.., "recall":.., "specificity":.., "f1":..}
# (the paper's own reported ADFA-LD numbers, with a citation in a sibling
# README) to populate the Gaspar 2024 column for real.
GASPAR_REFERENCE_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "gaspar_2024_reference.json"

SENTINELX_ADDS = [
    "Explainable Prevention Engine (C1) — every action ships a Justification Object with rollback",
    "Grounded natural-language explanation (C2) — RAG-grounded, audience-tailored narrative",
    "Explanation Faithfulness Metric (C3) — certifies whether the narrative matches the model's real drivers",
]


def dataset_status() -> list[dict]:
    return registry.status()


def _gaspar_reference() -> dict | None:
    if not GASPAR_REFERENCE_PATH.exists():
        return None
    try:
        return json.loads(GASPAR_REFERENCE_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None


def _compute_sentinelx_adfa_metrics() -> dict:
    """Reproduces the base paper's exact representation (TF-IDF bigram +
    chi2->150) and trains a binary MLP — real numbers, only reachable once
    real ADFA-LD data exists locally."""
    sequences, labels = adfa.load_raw_traces()
    x, y, _ = adfa.build_features(sequences, labels)
    x_train, x_test, y_train, y_test = train_test_split(x, y, test_size=0.2, random_state=42, stratify=y)

    clf = MLPClassifier(hidden_layer_sizes=(64,), max_iter=300, random_state=42)
    clf.fit(x_train, y_train)
    y_pred = clf.predict(x_test)

    tn, fp, fn, tp = confusion_matrix(y_test, y_pred).ravel()
    specificity = tn / (tn + fp) if (tn + fp) > 0 else 0.0

    return {
        "accuracy": float(accuracy_score(y_test, y_pred)),
        "precision": float(precision_score(y_test, y_pred, zero_division=0)),
        "recall": float(recall_score(y_test, y_pred, zero_division=0)),
        "specificity": float(specificity),
        "f1": float(f1_score(y_test, y_pred, zero_division=0)),
    }


def baseline_comparison() -> dict:
    adfa_available = registry.is_available("adfa")
    gaspar = _gaspar_reference()

    sentinelx_metrics = _compute_sentinelx_adfa_metrics() if adfa_available else None

    note_parts = []
    if not adfa_available:
        note_parts.append(f"ADFA-LD not loaded locally (expected at {registry.expected_path('adfa')}).")
    if gaspar is None:
        note_parts.append(
            "No Gaspar 2024 reference metrics have been supplied — this repo has no citation or "
            "reported numbers for that paper. Add a real, cited reference file at "
            f"{GASPAR_REFERENCE_PATH} to populate this column."
        )
    note = " ".join(note_parts) or "Both SENTINELX and the Gaspar 2024 reference are available."

    return {
        "dataset": "adfa",
        "available": adfa_available and gaspar is not None,
        "sentinelx": sentinelx_metrics,
        "gaspar_2024": gaspar,
        "sentinelx_adds": SENTINELX_ADDS,
        "note": note,
    }

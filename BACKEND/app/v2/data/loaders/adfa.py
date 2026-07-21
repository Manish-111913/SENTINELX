"""ADFA-LD loader (W6_CROSS_DATASET.md §2/§4): reproduces the base paper's
exact pipeline — TF-IDF bigrams over raw system-call-id sequences, chi²
feature selection down to ~150 features, for a binary (normal/attack)
classifier — so the SENTINELX-vs-Gaspar-2024 comparison uses the same
representation the baseline paper used (v1 AI_ENV_SETUP.md §8).
"""
from __future__ import annotations

from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.feature_selection import SelectKBest, chi2

from app.v2.data.registry import DATASETS_ROOT, is_available

N_CHI2_FEATURES = 150


class DatasetNotAvailableError(FileNotFoundError):
    pass


def _read_traces(directory: Path) -> list[str]:
    return [f.read_text(encoding="utf-8", errors="ignore").strip() for f in sorted(directory.glob("*")) if f.is_file()]


def load_raw_traces() -> tuple[list[str], list[int]]:
    """Returns (sequences, labels) — labels: 0=normal, 1=attack. Combines
    Training_Data_Master + Validation_Data_Master as "normal" and every
    subfolder of Attack_Data_Master as "attack", matching ADFA-LD's own
    release structure and the base paper's binary framing."""
    if not is_available("adfa"):
        raise DatasetNotAvailableError(
            f"ADFA-LD not found. Place its Training_Data_Master/Validation_Data_Master/"
            f"Attack_Data_Master folders under {DATASETS_ROOT / 'ADFA'} to enable this dataset."
        )
    root = DATASETS_ROOT / "ADFA"
    sequences: list[str] = []
    labels: list[int] = []
    for name in ("Training_Data_Master", "Validation_Data_Master"):
        d = root / name
        if d.is_dir():
            traces = _read_traces(d)
            sequences.extend(traces)
            labels.extend([0] * len(traces))
    attack_dir = root / "Attack_Data_Master"
    if attack_dir.is_dir():
        for sub in sorted(attack_dir.iterdir()):
            if sub.is_dir():
                traces = _read_traces(sub)
                sequences.extend(traces)
                labels.extend([1] * len(traces))
    return sequences, labels


def build_features(sequences: list[str], labels: list[int], k: int = N_CHI2_FEATURES):
    """TF-IDF bigrams -> chi2 top-k. Returns (X, y, selected_feature_names)."""
    vectorizer = TfidfVectorizer(ngram_range=(2, 2), token_pattern=r"(?u)\b\w+\b")
    x_tfidf = vectorizer.fit_transform(sequences)
    k = min(k, x_tfidf.shape[1])
    selector = SelectKBest(chi2, k=k)
    x_selected = selector.fit_transform(x_tfidf, labels)
    feature_names = [vectorizer.get_feature_names_out()[i] for i in selector.get_support(indices=True)]
    return x_selected, labels, feature_names


def feature_count(k: int = N_CHI2_FEATURES) -> int:
    sequences, labels = load_raw_traces()
    _, _, feature_names = build_features(sequences, labels, k=k)
    return len(feature_names)

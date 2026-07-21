"""Explanation-stability probing (Ghorbani et al. idea, cited in
W1_ADVERSARIAL_XAI.md §4.3): SHAP's TreeExplainer is exact and deterministic
for a fixed input, so "instability under probing" only shows up once the
INPUT is jittered by a tiny, semantically-irrelevant amount and the
explanation is recomputed. A faithful explanation's top-k feature set should
stay roughly stable under such noise; a fragile/manipulated one tends to
reorder more.
"""
from __future__ import annotations

import numpy as np

from app.services import detection, explain

DEFAULT_K = explain.DEFAULT_K
DEFAULT_N_PROBES = 5
DEFAULT_NOISE_STD_FRACTION = 0.01
DEFAULT_SEED = 7


def stability(
    flow_features: dict,
    predicted_class: str,
    model_version_id: str,
    k: int = DEFAULT_K,
    n_probes: int = DEFAULT_N_PROBES,
    seed: int = DEFAULT_SEED,
) -> float:
    """Returns a 0..1 score: average Jaccard overlap between the baseline
    top-k feature set and the top-k set recomputed under `n_probes` small
    Gaussian perturbations of the input (proportional to each feature's own
    magnitude, so features on very different scales are probed comparably).
    """
    feature_names = detection.get_feature_names()
    rng = np.random.default_rng(seed)
    base_vector = np.array([float(flow_features.get(n, 0.0)) for n in feature_names], dtype=float)

    baseline = explain.attribute_shap(flow_features, predicted_class, model_version_id, k=k)
    baseline_set = {f["feature"] for f in baseline["top_features"]}

    overlaps: list[float] = []
    for _ in range(n_probes):
        noise = rng.normal(0.0, np.abs(base_vector) * DEFAULT_NOISE_STD_FRACTION + 1e-6)
        probed_vector = base_vector + noise
        probed_flow = dict(zip(feature_names, probed_vector.tolist()))
        probe_result = detection.predict(probed_flow, model="xgboost")
        probe_attribution = explain.attribute_shap(
            probed_flow, probe_result["predicted_class"], model_version_id, k=k
        )
        probe_set = {f["feature"] for f in probe_attribution["top_features"]}
        union = baseline_set | probe_set
        overlaps.append(len(baseline_set & probe_set) / len(union) if union else 1.0)

    return float(np.mean(overlaps)) if overlaps else 1.0

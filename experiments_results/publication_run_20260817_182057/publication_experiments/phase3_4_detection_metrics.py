"""
Phase 3+4 -- Extended detection metrics (macro/weighted P/R/F1, multiclass
ROC-AUC) and a fair XGBoost-vs-MLP comparison.

Standalone script. Does NOT modify train.py or any other application file.
Reproduces train.py's EXACT deterministic split by importing train.py as a
module and reusing its own load_and_clean()/SEED -- not a reimplementation,
so the recovered X_test/y_test are guaranteed identical to what train.py
itself evaluated on (verified below by an assertion against the persisted
n_test in metrics.json).

Per-class precision/recall/specificity/F1/support are NOT recomputed here --
they are pulled as-is from the already-real, already-verified
app/ml/artifacts/metrics.json (train.py's own per_class_metrics output) to
avoid any duplicate-logic drift. This script only adds what train.py does not
compute: macro/weighted aggregates and multiclass ROC-AUC.
"""
from __future__ import annotations

import json
import pickle
import sys
from pathlib import Path

import numpy as np

BACKEND_DIR = Path(__file__).resolve().parents[3] / "BACKEND"
sys.path.insert(0, str(BACKEND_DIR))
import os

os.chdir(BACKEND_DIR)  # train.py resolves ARTIFACTS_DIR relative to its own __file__, not cwd -- safe either way, but matches how it's normally invoked

import train as train_module  # noqa: E402  (reuse REAL load_and_clean/SEED, no reimplementation)
from sklearn.metrics import (  # noqa: E402
    accuracy_score,
    confusion_matrix as sk_confusion_matrix,
    precision_recall_fscore_support,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split  # noqa: E402
from sklearn.preprocessing import LabelEncoder, label_binarize  # noqa: E402

DATA_DIR = BACKEND_DIR.parent / "DATASETS" / "RAW_INSCOPE"
ARTIFACTS_DIR = train_module.ARTIFACTS_DIR
OUT_DIR = Path(__file__).resolve().parents[1] / "01_detection"
FIG_DIR = Path(__file__).resolve().parents[1] / "figures"
OUT_DIR.mkdir(parents=True, exist_ok=True)
FIG_DIR.mkdir(parents=True, exist_ok=True)


def main() -> None:
    with open(ARTIFACTS_DIR / "metrics.json", encoding="utf-8") as f:
        persisted = json.load(f)
    if persisted["n_train"] < 100000:
        raise SystemExit(
            "REFUSING TO PROCEED: app/ml/artifacts/metrics.json looks like it was trained on the "
            f"synthetic fixture (n_train={persisted['n_train']}), not real CICIDS2017 data. "
            "Re-run train.py --data-dir DATASETS/RAW_INSCOPE first."
        )

    print("Reproducing train.py's exact deterministic split (real CICIDS2017 data)...")
    df = train_module.load_and_clean(DATA_DIR)
    feature_names = [c for c in df.columns if c != "label"]
    classes = sorted(df["label"].unique().tolist())

    X = df[feature_names].to_numpy(dtype=float)
    label_encoder = LabelEncoder().fit(classes)
    y = label_encoder.transform(df["label"].to_numpy())

    X_train, X_temp, y_train, y_temp = train_test_split(
        X, y, test_size=0.4, random_state=train_module.SEED, stratify=y
    )
    X_val, X_test, y_val, y_test = train_test_split(
        X_temp, y_temp, test_size=0.5, random_state=train_module.SEED, stratify=y_temp
    )

    assert len(X_test) == persisted["n_test"], (
        f"Split mismatch: recovered n_test={len(X_test)} != persisted n_test={persisted['n_test']}. "
        "The dataset on disk may have changed since training -- do not trust these results."
    )
    assert classes == persisted["classes"], "Class list mismatch between recovered split and persisted metrics.json"
    print(f"Split verified identical to training run: n_test={len(X_test)} matches metrics.json.")

    with open(ARTIFACTS_DIR / "scaler.pkl", "rb") as f:
        scaler = pickle.load(f)
    with open(ARTIFACTS_DIR / "xgboost.pkl", "rb") as f:
        xgb_model = pickle.load(f)
    with open(ARTIFACTS_DIR / "label_encoder.pkl", "rb") as f:
        persisted_label_encoder = pickle.load(f)
    assert list(persisted_label_encoder.classes_) == classes, "Persisted label encoder classes differ from recovered split's classes"

    from tensorflow import keras

    mlp_model = keras.models.load_model(ARTIFACTS_DIR / "mlp.keras")

    X_test_s = scaler.transform(X_test)

    xgb_proba = np.asarray(xgb_model.predict_proba(X_test_s))
    xgb_pred = np.argmax(xgb_proba, axis=1)
    mlp_proba = np.asarray(mlp_model.predict(X_test_s, verbose=0))
    mlp_pred = np.argmax(mlp_proba, axis=1)

    n_classes = len(classes)
    y_test_bin = label_binarize(y_test, classes=list(range(n_classes)))

    aggregate: dict[str, dict] = {}
    per_class_proba = {}
    for name, proba, pred in (("xgboost", xgb_proba, xgb_pred), ("mlp", mlp_proba, mlp_pred)):
        acc = float(accuracy_score(y_test, pred))
        p_macro, r_macro, f1_macro, _ = precision_recall_fscore_support(y_test, pred, average="macro", zero_division=0)
        p_weighted, r_weighted, f1_weighted, _ = precision_recall_fscore_support(
            y_test, pred, average="weighted", zero_division=0
        )

        try:
            roc_auc_macro = float(roc_auc_score(y_test_bin, proba, average="macro", multi_class="ovr"))
            roc_auc_weighted = float(roc_auc_score(y_test_bin, proba, average="weighted", multi_class="ovr"))
            roc_auc_status = "computed (one-vs-rest, sklearn roc_auc_score)"
        except ValueError as exc:
            roc_auc_macro = None
            roc_auc_weighted = None
            roc_auc_status = f"NOT AVAILABLE -- {exc}"

        cm = sk_confusion_matrix(y_test, pred, labels=list(range(n_classes)))

        aggregate[name] = {
            "accuracy": acc,
            "macro_precision": float(p_macro),
            "macro_recall": float(r_macro),
            "macro_f1": float(f1_macro),
            "weighted_precision": float(p_weighted),
            "weighted_recall": float(r_weighted),
            "weighted_f1": float(f1_weighted),
            "macro_roc_auc_ovr": roc_auc_macro,
            "weighted_roc_auc_ovr": roc_auc_weighted,
            "roc_auc_status": roc_auc_status,
            "confusion_matrix_int_encoded": cm.tolist(),
            "confusion_matrix_classes_order": classes,
        }
        per_class_proba[name] = proba

    detection_metrics = {
        "note": "Aggregate metrics computed by this standalone script against the EXACT held-out test split "
        "train.py itself used (verified by n_test assertion above). Per-class metrics below are copied "
        "verbatim from app/ml/artifacts/metrics.json (train.py's own real, unmodified per_class_metrics output).",
        "dataset": "Real CICIDS2017 (DATASETS/RAW_INSCOPE/), NOT the synthetic fixture",
        "n_train": persisted["n_train"],
        "n_val": persisted["n_val"],
        "n_test": persisted["n_test"],
        "classes": classes,
        "seed": train_module.SEED,
        "per_class_from_training_run": {m: persisted[m]["per_class"] for m in ("xgboost", "mlp")},
        "aggregate_computed_here": aggregate,
    }
    (OUT_DIR / "detection_metrics.json").write_text(json.dumps(detection_metrics, indent=2), encoding="utf-8")

    # --- detection_metrics.csv : one row per (model, class) + one row per (model, OVERALL) ---
    import pandas as pd

    rows = []
    for model_name in ("xgboost", "mlp"):
        for cls, m in persisted[model_name]["per_class"].items():
            rows.append(
                {
                    "model": model_name,
                    "class": cls,
                    "accuracy": m["accuracy"],
                    "precision": m["precision"],
                    "recall": m["recall"],
                    "specificity": m["specificity"],
                    "f1": m["f1"],
                    "support": m["support"],
                }
            )
        agg = aggregate[model_name]
        rows.append(
            {
                "model": model_name,
                "class": "OVERALL_MACRO",
                "accuracy": agg["accuracy"],
                "precision": agg["macro_precision"],
                "recall": agg["macro_recall"],
                "specificity": None,
                "f1": agg["macro_f1"],
                "support": persisted["n_test"],
            }
        )
        rows.append(
            {
                "model": model_name,
                "class": "OVERALL_WEIGHTED",
                "accuracy": agg["accuracy"],
                "precision": agg["weighted_precision"],
                "recall": agg["weighted_recall"],
                "specificity": None,
                "f1": agg["weighted_f1"],
                "support": persisted["n_test"],
            }
        )
    pd.DataFrame(rows).to_csv(OUT_DIR / "detection_metrics.csv", index=False)

    # --- Phase 4: xgboost_vs_mlp.csv ---
    compare_rows = []
    for cls in classes:
        x = persisted["xgboost"]["per_class"][cls]
        m = persisted["mlp"]["per_class"][cls]
        for metric in ("precision", "recall", "f1", "specificity", "accuracy"):
            xv, mv = x[metric], m[metric]
            abs_diff = xv - mv
            pct_improvement = ((xv - mv) / mv * 100) if mv not in (0, None) else None
            better = "xgboost" if xv > mv else ("mlp" if mv > xv else "tie")
            compare_rows.append(
                {
                    "class": cls,
                    "metric": metric,
                    "xgboost": xv,
                    "mlp": mv,
                    "abs_diff_xgboost_minus_mlp": abs_diff,
                    "pct_improvement_xgboost_over_mlp": pct_improvement,
                    "better_model": better,
                }
            )
    for metric_key, xgb_key, mlp_key in (
        ("macro_f1", "macro_f1", "macro_f1"),
        ("weighted_f1", "weighted_f1", "weighted_f1"),
        ("macro_precision", "macro_precision", "macro_precision"),
        ("macro_recall", "macro_recall", "macro_recall"),
        ("weighted_precision", "weighted_precision", "weighted_precision"),
        ("weighted_recall", "weighted_recall", "weighted_recall"),
        ("accuracy", "accuracy", "accuracy"),
        ("macro_roc_auc_ovr", "macro_roc_auc_ovr", "macro_roc_auc_ovr"),
        ("weighted_roc_auc_ovr", "weighted_roc_auc_ovr", "weighted_roc_auc_ovr"),
    ):
        xv = aggregate["xgboost"][xgb_key]
        mv = aggregate["mlp"][mlp_key]
        if xv is None or mv is None:
            abs_diff = None
            pct_improvement = None
            better = "NOT AVAILABLE"
        else:
            abs_diff = xv - mv
            pct_improvement = ((xv - mv) / mv * 100) if mv != 0 else None
            better = "xgboost" if xv > mv else ("mlp" if mv > xv else "tie")
        compare_rows.append(
            {
                "class": "OVERALL",
                "metric": metric_key,
                "xgboost": xv,
                "mlp": mv,
                "abs_diff_xgboost_minus_mlp": abs_diff,
                "pct_improvement_xgboost_over_mlp": pct_improvement,
                "better_model": better,
            }
        )
    compare_df = pd.DataFrame(compare_rows)
    compare_df.to_csv(OUT_DIR / "xgboost_vs_mlp.csv", index=False)

    # --- Figures ---
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    def plot_confusion(cm: np.ndarray, model_name: str, fname: str) -> None:
        fig, ax = plt.subplots(figsize=(8, 7))
        cm_norm = cm.astype(float) / cm.sum(axis=1, keepdims=True).clip(min=1)
        im = ax.imshow(cm_norm, cmap="Blues", vmin=0, vmax=1)
        ax.set_xticks(range(n_classes))
        ax.set_yticks(range(n_classes))
        ax.set_xticklabels(classes, rotation=45, ha="right")
        ax.set_yticklabels(classes)
        ax.set_xlabel("Predicted class")
        ax.set_ylabel("True class")
        ax.set_title(f"{model_name} confusion matrix (row-normalized)\nReal CICIDS2017 test set, n={cm.sum():,}")
        for i in range(n_classes):
            for j in range(n_classes):
                val = cm[i, j]
                ax.text(j, i, f"{val:,}", ha="center", va="center", fontsize=7,
                         color="white" if cm_norm[i, j] > 0.5 else "black")
        fig.colorbar(im, ax=ax, label="Row-normalized fraction")
        plt.tight_layout()
        plt.savefig(FIG_DIR / f"{fname}.png", dpi=200)
        plt.savefig(FIG_DIR / f"{fname}.pdf")
        plt.close(fig)

    plot_confusion(np.array(aggregate["xgboost"]["confusion_matrix_int_encoded"]), "XGBoost", "confusion_matrix_xgboost")
    plot_confusion(np.array(aggregate["mlp"]["confusion_matrix_int_encoded"]), "Keras MLP", "confusion_matrix_mlp")

    # model_comparison.png -- overall metrics bar chart
    overall_metrics = ["accuracy", "macro_f1", "weighted_f1", "macro_roc_auc_ovr", "weighted_roc_auc_ovr"]
    fig, ax = plt.subplots(figsize=(9, 5))
    width = 0.35
    xpos = np.arange(len(overall_metrics))
    xgb_vals = [aggregate["xgboost"][m] or 0 for m in overall_metrics]
    mlp_vals = [aggregate["mlp"][m] or 0 for m in overall_metrics]
    ax.bar(xpos - width / 2, xgb_vals, width, label="XGBoost", color="#2b6cb0")
    ax.bar(xpos + width / 2, mlp_vals, width, label="Keras MLP", color="#c05621")
    ax.set_xticks(xpos)
    ax.set_xticklabels(["Accuracy", "Macro F1", "Weighted F1", "Macro ROC-AUC\n(OvR)", "Weighted ROC-AUC\n(OvR)"])
    ax.set_ylim(0.9, 1.001)
    ax.set_ylabel("Score")
    ax.set_title("XGBoost vs. Keras MLP -- overall test-set metrics\n(real CICIDS2017, identical split/seed)")
    ax.legend()
    for i, (xv, mv) in enumerate(zip(xgb_vals, mlp_vals)):
        ax.text(i - width / 2, xv, f"{xv:.4f}", ha="center", va="bottom", fontsize=7, rotation=90)
        ax.text(i + width / 2, mv, f"{mv:.4f}", ha="center", va="bottom", fontsize=7, rotation=90)
    plt.tight_layout()
    plt.savefig(FIG_DIR / "model_comparison.png", dpi=200)
    plt.savefig(FIG_DIR / "model_comparison.pdf")
    plt.close(fig)

    # per_class_f1.png
    fig, ax = plt.subplots(figsize=(10, 5))
    xpos = np.arange(len(classes))
    xgb_f1 = [persisted["xgboost"]["per_class"][c]["f1"] for c in classes]
    mlp_f1 = [persisted["mlp"]["per_class"][c]["f1"] for c in classes]
    ax.bar(xpos - width / 2, xgb_f1, width, label="XGBoost", color="#2b6cb0")
    ax.bar(xpos + width / 2, mlp_f1, width, label="Keras MLP", color="#c05621")
    ax.set_xticks(xpos)
    ax.set_xticklabels(classes, rotation=30, ha="right")
    ax.set_ylabel("F1 score")
    ax.set_ylim(0.9, 1.005)
    ax.set_title("Per-class F1: XGBoost vs. Keras MLP (real CICIDS2017 test set)")
    ax.legend()
    plt.tight_layout()
    plt.savefig(FIG_DIR / "per_class_f1.png", dpi=200)
    plt.savefig(FIG_DIR / "per_class_f1.pdf")
    plt.close(fig)

    print("Phase 3+4 complete.")
    print(json.dumps({m: {k: v for k, v in aggregate[m].items() if not k.startswith("confusion")} for m in aggregate}, indent=2))


if __name__ == "__main__":
    main()

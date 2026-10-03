"""
Phase 1 -- Real CICIDS2017 dataset audit (standalone, read-only).

Does NOT modify any repository file. Imports the REAL preprocessing module
(app.services.preprocess) from the SENTINELX backend so the class-retention
logic matches exactly what train.py itself uses -- this script does not
reimplement or approximate RAW_LABEL_MAP.

Run from BACKEND/ with the project's own venv:
    .venv\\Scripts\\python.exe ..\\experiments_results\\publication_run_<ts>\\publication_experiments\\phase1_dataset_audit.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

BACKEND_DIR = Path(__file__).resolve().parents[3] / "BACKEND"
sys.path.insert(0, str(BACKEND_DIR))

from app.services.preprocess import (  # noqa: E402
    IDENTIFIER_COLUMNS,
    RAW_LABEL_MAP,
    clean_dataframe,
    normalize_columns,
)

DATA_DIR = Path(__file__).resolve().parents[3] / "DATASETS" / "RAW_INSCOPE"
OUT_DIR = Path(__file__).resolve().parents[1] / "01_detection"
FIG_DIR = Path(__file__).resolve().parents[1] / "figures"
OUT_DIR.mkdir(parents=True, exist_ok=True)
FIG_DIR.mkdir(parents=True, exist_ok=True)


def audit_file(path: Path) -> dict:
    raw = pd.read_parquet(path)
    raw = normalize_columns(raw)
    label_col = "Label" if "Label" in raw.columns else ("label" if "label" in raw.columns else None)

    n_rows_raw = len(raw)
    n_cols_raw = raw.shape[1]

    label_counts_raw = raw[label_col].astype(str).value_counts().to_dict() if label_col else {}

    # Missing / infinite values, computed over the would-be feature columns
    # (same identifier-column exclusion clean_dataframe uses), BEFORE any drop.
    feature_cols = sorted(c for c in raw.columns if c not in IDENTIFIER_COLUMNS and c not in (label_col, "label"))
    numeric_view = raw[feature_cols].apply(pd.to_numeric, errors="coerce")
    n_missing_after_coercion = int(numeric_view.isna().sum().sum())
    n_inf = int(np.isinf(numeric_view.to_numpy(dtype=float, na_value=0.0)).sum())

    n_duplicate_rows = int(raw.duplicated().sum())

    cleaned = clean_dataframe(raw)
    n_rows_retained = len(cleaned)
    n_rows_dropped = n_rows_raw - n_rows_retained
    retained_label_counts = cleaned["label"].value_counts().to_dict()

    return {
        "file": path.name,
        "size_bytes": path.stat().st_size,
        "n_rows_raw": n_rows_raw,
        "n_cols_raw": n_cols_raw,
        "label_column_found": label_col,
        "raw_label_distribution": label_counts_raw,
        "n_missing_values_in_feature_cols_after_numeric_coercion": n_missing_after_coercion,
        "n_infinite_values_in_feature_cols": n_inf,
        "n_duplicate_rows_raw": n_duplicate_rows,
        "n_rows_after_clean_dataframe": n_rows_retained,
        "n_rows_dropped_by_clean_dataframe": n_rows_dropped,
        "retained_label_distribution": retained_label_counts,
        "n_feature_columns": len(feature_cols),
        "feature_columns": feature_cols,
    }


def main() -> None:
    files = sorted(DATA_DIR.glob("*.parquet"))
    if not files:
        raise SystemExit(f"No parquet files found in {DATA_DIR}")

    per_file = [audit_file(f) for f in files]

    total_raw = sum(f["n_rows_raw"] for f in per_file)
    total_retained = sum(f["n_rows_after_clean_dataframe"] for f in per_file)
    total_dropped = total_raw - total_retained

    class_totals: dict[str, int] = {}
    for f in per_file:
        for cls, n in f["retained_label_distribution"].items():
            class_totals[cls] = class_totals.get(cls, 0) + n

    all_raw_labels: set[str] = set()
    for f in per_file:
        all_raw_labels.update(f["raw_label_distribution"].keys())
    normalized_keys = {k.strip().lower() for k in all_raw_labels}
    retained_raw_label_keys = {
        raw_label
        for raw_label in all_raw_labels
        if " ".join(str(raw_label).strip().split()).lower() in RAW_LABEL_MAP
    }
    dropped_raw_labels = sorted(all_raw_labels - retained_raw_label_keys)

    summary = {
        "dataset": "CICIDS2017 (RAW_INSCOPE subset, real data, not synthetic)",
        "source_directory": str(DATA_DIR),
        "files_used": [f["file"] for f in per_file],
        "feature_columns_count": per_file[0]["n_feature_columns"],
        "target_classes_in_scope": sorted(set(RAW_LABEL_MAP.values())),
        "raw_label_to_canonical_map": RAW_LABEL_MAP,
        "total_rows_raw": total_raw,
        "total_rows_retained_after_clean_dataframe": total_retained,
        "total_rows_dropped_after_clean_dataframe": total_dropped,
        "retained_class_distribution": class_totals,
        "raw_labels_seen_across_all_files": sorted(all_raw_labels),
        "raw_labels_dropped_out_of_scope": dropped_raw_labels,
        "per_file": per_file,
    }

    (OUT_DIR / "dataset_summary.json").write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")

    # dataset_summary.csv -- one row per file
    csv_rows = []
    for f in per_file:
        csv_rows.append(
            {
                "file": f["file"],
                "size_bytes": f["size_bytes"],
                "n_rows_raw": f["n_rows_raw"],
                "n_cols_raw": f["n_cols_raw"],
                "n_rows_after_clean": f["n_rows_after_clean_dataframe"],
                "n_rows_dropped": f["n_rows_dropped_by_clean_dataframe"],
                "n_missing_after_coercion": f["n_missing_values_in_feature_cols_after_numeric_coercion"],
                "n_infinite": f["n_infinite_values_in_feature_cols"],
                "n_duplicate_rows_raw": f["n_duplicate_rows_raw"],
            }
        )
    pd.DataFrame(csv_rows).to_csv(OUT_DIR / "dataset_summary.csv", index=False)

    # class_distribution.csv -- retained class totals across all 4 files
    class_df = pd.DataFrame(sorted(class_totals.items()), columns=["class", "retained_rows"])
    class_df["fraction_of_retained_total"] = class_df["retained_rows"] / total_retained
    class_df.to_csv(OUT_DIR / "class_distribution.csv", index=False)

    # Figure
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(9, 5))
    order = class_df.sort_values("retained_rows", ascending=False)
    ax.bar(order["class"], order["retained_rows"], color="#2b6cb0")
    ax.set_yscale("log")
    ax.set_ylabel("Retained rows (log scale)")
    ax.set_xlabel("Canonical class")
    ax.set_title("SENTILEX training data: retained class distribution\n(real CICIDS2017, DATASETS/RAW_INSCOPE/, after clean_dataframe())")
    plt.xticks(rotation=30, ha="right")
    for i, v in enumerate(order["retained_rows"]):
        ax.text(i, v, f"{v:,}", ha="center", va="bottom", fontsize=8)
    plt.tight_layout()
    plt.savefig(FIG_DIR / "dataset_class_distribution.png", dpi=200)
    plt.savefig(FIG_DIR / "dataset_class_distribution.pdf")
    plt.close(fig)

    print("Phase 1 complete.")
    print(f"Total raw rows: {total_raw:,}")
    print(f"Total retained rows: {total_retained:,}")
    print(f"Total dropped rows: {total_dropped:,}")
    print(f"Dropped (out-of-scope) raw labels: {dropped_raw_labels}")
    print(f"Feature columns: {per_file[0]['n_feature_columns']}")
    print("Saved: dataset_summary.json, dataset_summary.csv, class_distribution.csv, figures/dataset_class_distribution.png")


if __name__ == "__main__":
    main()

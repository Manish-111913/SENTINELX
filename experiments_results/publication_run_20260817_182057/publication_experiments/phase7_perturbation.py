"""Phase 7 -- E2 perturbation/explanation validation, over whatever real
alerts exist in the DB so far (no new LLM calls -- this is pure SHAP +
re-inference on the real trained model)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common_api import get  # noqa: E402

OUT_DIR = Path(__file__).resolve().parents[1] / "02_explanation"
FIG_DIR = Path(__file__).resolve().parents[1] / "figures"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def main() -> None:
    resp = get("/experiments/metrics", exp="E2")
    if resp.status_code != 200:
        (OUT_DIR / "perturbation_results.json").write_text(
            json.dumps({"status": "NOT AVAILABLE", "reason": f"HTTP {resp.status_code}: {resp.text}"}, indent=2),
            encoding="utf-8",
        )
        print("E2 NOT AVAILABLE:", resp.status_code, resp.text)
        return

    data = resp.json()
    (OUT_DIR / "perturbation_results.json").write_text(json.dumps(data, indent=2), encoding="utf-8")

    import pandas as pd

    table = data.get("table", [])
    df = pd.DataFrame(table)
    df.to_csv(OUT_DIR / "perturbation_results.csv", index=False)

    if not df.empty:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        fig, ax1 = plt.subplots(figsize=(9, 5))
        x = range(len(df))
        ax1.bar(x, df["flip_rate"], color="#2b6cb0", label="Flip rate")
        ax1.set_ylabel("Flip rate (fraction of alerts whose class changed)", color="#2b6cb0")
        ax1.set_xticks(list(x))
        ax1.set_xticklabels(df["class"], rotation=30, ha="right")
        ax1.set_ylim(0, 1.05)
        for i, v in enumerate(df["flip_rate"]):
            ax1.text(i, v, f"{v:.2f}", ha="center", va="bottom", fontsize=8)

        ax2 = ax1.twinx()
        ax2.plot(x, df["avg_confidence_drop"], color="#c05621", marker="o", label="Avg confidence drop")
        ax2.set_ylabel("Avg confidence drop", color="#c05621")

        ax1.set_title(
            f"E2 perturbation validation: removing top-{data.get('k','?')} SHAP features per class\n"
            f"(real alerts from held-out-test replay, model={data.get('model','?')})"
        )
        plt.tight_layout()
        plt.savefig(FIG_DIR / "perturbation_by_class.png", dpi=200)
        plt.savefig(FIG_DIR / "perturbation_by_class.pdf")
        plt.close(fig)

    print("Phase 7 complete.")
    print(json.dumps(data, indent=2))


if __name__ == "__main__":
    main()

"""Phase 10 (E4 justification/rollback integrity) + Phase 11 (E6 pipeline
latency). Both read-only against the real API / real in-process latency
samples accumulated during the actual replay run -- no new LLM calls."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common_api import get  # noqa: E402

RUN_DIR = Path(__file__).resolve().parents[1]
J_DIR = RUN_DIR / "04_justification"
FIG_DIR = RUN_DIR / "figures"
J_DIR.mkdir(parents=True, exist_ok=True)


def phase10() -> dict:
    resp = get("/experiments/metrics", exp="E4")
    if resp.status_code != 200:
        data = {"status": "NOT AVAILABLE", "reason": f"HTTP {resp.status_code}: {resp.text}"}
    else:
        data = resp.json()
    (J_DIR / "justification_results.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    import pandas as pd

    pd.DataFrame([data]).to_csv(J_DIR / "justification_results.csv", index=False)
    print("Phase 10 (E4) result:", json.dumps(data, indent=2))
    return data


def phase11() -> dict:
    resp = get("/experiments/metrics", exp="E6")
    if resp.status_code != 200:
        data = {"status": "NOT AVAILABLE", "reason": f"HTTP {resp.status_code}: {resp.text}"}
        (J_DIR / "latency_results.csv").write_text("status\nNOT AVAILABLE\n", encoding="utf-8")
        print("Phase 11 (E6) NOT AVAILABLE:", resp.text)
        return data

    data = resp.json()
    (J_DIR / "latency_results_raw.json").write_text(json.dumps(data, indent=2), encoding="utf-8")

    import pandas as pd

    stages = data.get("stages", {})
    rows = [{"stage": stage, **stats} for stage, stats in stages.items()]
    df = pd.DataFrame(rows)
    df.to_csv(J_DIR / "latency_results.csv", index=False)

    if not df.empty and "avg_ms" in df.columns:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        order = df.sort_values("avg_ms")
        fig, ax = plt.subplots(figsize=(9, 5))
        ax.barh(order["stage"], order["avg_ms"], color="#2b6cb0")
        ax.set_xscale("log")
        ax.set_xlabel("Mean latency (ms) -- in-process timing, per app/services/latency.py")
        ax.set_title(
            "SENTILEX pipeline stage latency (E6)\n"
            "NOTE: 'narrate_efm' stage includes real synchronous LLM inference time (Ollama, CPU)."
        )
        for i, (v, n) in enumerate(zip(order["avg_ms"], order["count"])):
            ax.text(v, i, f"  n={n}", va="center", fontsize=8)
        plt.tight_layout()
        plt.savefig(FIG_DIR / "pipeline_latency.png", dpi=200)
        plt.savefig(FIG_DIR / "pipeline_latency.pdf")
        plt.close(fig)

    print("Phase 11 (E6) result:", json.dumps(data, indent=2))
    return data


if __name__ == "__main__":
    j = phase10()
    lat = phase11()
    print("Phases 10+11 complete.")

"""Phase 13 -- E8 single-agent vs multi-agent (W2). Real, unmodified
GET /v2/narratives/e8-metrics (compute_e8_metrics) via the API, sample_size
kept within the router's own cap given measured real LLM latency. Also
fetches per-alert agent traces for a subset via GET /v2/narratives/{id}/trace
after generating one multiagent narrative per sampled alert."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common_api import get, post  # noqa: E402

RUN_DIR = Path(__file__).resolve().parents[1]
OUT_DIR = RUN_DIR / "06_multiagent"
FIG_DIR = RUN_DIR / "figures"
OUT_DIR.mkdir(parents=True, exist_ok=True)

SAMPLE_SIZE = 5


def main() -> None:
    resp = get("/v2/narratives/e8-metrics", sample_size=SAMPLE_SIZE)
    if resp.status_code != 200:
        result = {"status": "NOT AVAILABLE", "reason": f"HTTP {resp.status_code}: {resp.text}"}
        (OUT_DIR / "multiagent_results.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
        print("Phase 13 NOT AVAILABLE:", resp.text)
        return

    e8 = resp.json()
    (OUT_DIR / "multiagent_results.json").write_text(json.dumps(e8, indent=2), encoding="utf-8")

    # Per-alert traces: generate one real multiagent narrative per non-BENIGN
    # alert (separate Narrative row, explainer_mode="multiagent") and pull its trace.
    alerts_resp = get("/alerts", limit=200)
    alerts = (
        [a for a in alerts_resp.json().get("items", []) if a.get("predicted_class") != "BENIGN"]
        if alerts_resp.status_code == 200
        else []
    )

    per_alert_rows = []
    for alert in alerts[:SAMPLE_SIZE]:
        alert_id = alert["id"]
        gen_resp = post(f"/v2/narratives/{alert_id}/multiagent", {"audience": "analyst"})
        if gen_resp.status_code != 200:
            per_alert_rows.append({"alert_id": alert_id, "status": "NOT AVAILABLE", "reason": gen_resp.text[:300]})
            continue
        narrative = gen_resp.json()
        trace_resp = get(f"/v2/narratives/{alert_id}/trace")
        trace = trace_resp.json() if trace_resp.status_code == 200 else None
        per_alert_rows.append(
            {
                "alert_id": alert_id,
                "predicted_class": alert.get("predicted_class"),
                "multiagent_efm": narrative.get("efm"),
                "multiagent_efm_ana": narrative.get("efm_ana"),
                "multiagent_efm_pc": narrative.get("efm_pc"),
                "flagged": narrative.get("flagged"),
                "has_agent_trace": trace is not None,
            }
        )
        print(f"  alert={alert_id} multiagent_efm={narrative.get('efm')}")

    import pandas as pd

    per_alert_df = pd.DataFrame(per_alert_rows)
    per_alert_df.to_csv(OUT_DIR / "multiagent_per_alert.csv", index=False)

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(7, 5))
    metrics_names = ["mean_efm_single", "mean_efm_multiagent"]
    vals = [e8.get(m, 0) for m in metrics_names]
    ax.bar(["Single-agent", "Multi-agent\n(Evidence→Reasoning→Coordinator)"], vals, color=["#2b6cb0", "#805ad5"])
    ax.set_ylabel("Mean EFM")
    ax.set_ylim(0, 1.05)
    ax.set_title(f"E8: single- vs multi-agent narration (n={e8.get('n', 0)} real, paired alerts)")
    for i, v in enumerate(vals):
        ax.text(i, v, f"{v:.3f}", ha="center", va="bottom")
    plt.tight_layout()
    plt.savefig(FIG_DIR / "single_vs_multiagent.png", dpi=200)
    plt.savefig(FIG_DIR / "single_vs_multiagent.pdf")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 5))
    lat_names = ["mean_latency_seconds_single", "mean_latency_seconds_multiagent"]
    lat_vals = [e8.get(m, 0) for m in lat_names]
    ax.bar(["Single-agent\n(1 LLM call)", "Multi-agent\n(3 LLM calls)"], lat_vals, color=["#2b6cb0", "#805ad5"])
    ax.set_ylabel("Mean wall-clock latency (seconds)")
    ax.set_title(f"E8: narration latency, real Ollama inference (n={e8.get('n', 0)})")
    for i, v in enumerate(lat_vals):
        ax.text(i, v, f"{v:.1f}s", ha="center", va="bottom")
    plt.tight_layout()
    plt.savefig(FIG_DIR / "multiagent_latency.png", dpi=200)
    plt.savefig(FIG_DIR / "multiagent_latency.pdf")
    plt.close(fig)

    print("Phase 13 complete.")
    print(json.dumps(e8, indent=2))


if __name__ == "__main__":
    main()

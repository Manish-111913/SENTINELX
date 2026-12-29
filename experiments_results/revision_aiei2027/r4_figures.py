"""R4 -- regenerate the paper's confusion-matrix figure without an embedded
title (IEEE style: the caption carries the title), with a single-hue
sequential ramp that survives grayscale printing. Data: the saved confusion
matrix of the publication run (01_detection/detection_metrics.json), i.e. the
same numbers as the submitted Fig. 2.
"""
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

from _common import FIG, RUN  # noqa: E402

d = json.loads((RUN / "01_detection" / "detection_metrics.json").read_text())
xgb = d["aggregate_computed_here"]["xgboost"]
cm = np.array(xgb["confusion_matrix_int_encoded"], dtype=float)
classes = xgb["confusion_matrix_classes_order"]
assert cm.sum() == 309564
short = {"BENIGN": "BENIGN", "DoS-GoldenEye": "GoldenEye", "DoS-Hulk": "Hulk", "DoS-slowloris": "slowloris",
         "FTP-Patator": "FTP-Patator", "PortScan": "PortScan", "SSH-Patator": "SSH-Patator"}
labels = [short[c] for c in classes]
norm = cm / cm.sum(axis=1, keepdims=True)

# Sequential single hue (reference blue ramp), surface -> step 700.
ramp = ["#fcfcfb", "#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]
cmap = LinearSegmentedColormap.from_list("seq_blue", ramp)

plt.rcParams.update({"font.size": 7, "font.family": "DejaVu Sans", "axes.linewidth": 0.6,
                     "xtick.major.width": 0.6, "ytick.major.width": 0.6, "pdf.fonttype": 42})
fig, ax = plt.subplots(figsize=(3.45, 2.95))
im = ax.imshow(norm, cmap=cmap, vmin=0, vmax=1)
for i in range(len(classes)):
    for j in range(len(classes)):
        v = int(cm[i, j])
        if v == 0:
            continue
        txt = f"{v:,}"
        ax.text(j, i, txt, ha="center", va="center", fontsize=6 if len(txt) <= 6 else 4.8,
                color="#ffffff" if norm[i, j] > 0.55 else "#0b0b0b")
ax.set_xticks(range(len(labels)), labels, rotation=40, ha="right", rotation_mode="anchor")
ax.set_yticks(range(len(labels)), labels)
ax.set_xlabel("Predicted class")
ax.set_ylabel("True class")
ax.tick_params(length=2)
for s in ax.spines.values():
    s.set_color("#8a8984")
cb = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.03)
cb.set_label("Fraction of true-class row", fontsize=6.5)
cb.ax.tick_params(labelsize=6, length=2, width=0.5)
cb.outline.set_linewidth(0.5)
fig.tight_layout(pad=0.3)
fig.savefig(FIG / "confusion_matrix_xgboost.pdf")
fig.savefig(FIG / "confusion_matrix_xgboost.png", dpi=300)
print("saved", FIG / "confusion_matrix_xgboost.pdf")

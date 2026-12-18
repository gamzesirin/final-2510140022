"""Rapor sekilleri: karisiklik matrisi ve tepki suresi dagilimi (deney/ verilerinden)."""
import csv, os
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
B = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(B, "..", "deney"); S = os.path.join(B, "sekiller")
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8, "axes.edgecolor": "#666666",
                     "axes.labelcolor": "#191919", "xtick.color": "#666666", "ytick.color": "#666666"})
# 1) karisiklik matrisi (18 Aralik test kayitlari)
siniflar = ["daire", "durgun", "sallama", "yukari_asagi"]
cm = np.array([[58, 1, 0, 0], [0, 59, 0, 0], [1, 0, 57, 1], [0, 1, 0, 58]])
from matplotlib.colors import LinearSegmentedColormap
ramp = LinearSegmentedColormap.from_list("mavi", ["#ffffff", "#cce3fd", "#84b9f3", "#338ced", "#1757ac", "#0e3d7e"])
fig, ax = plt.subplots(figsize=(3.3, 2.7), dpi=300)
ax.imshow(cm, cmap=ramp, vmin=0, vmax=59)
ax.set_xticks(range(4), siniflar, rotation=25, ha="right"); ax.set_yticks(range(4), siniflar)
ax.set_xlabel("Tahmin"); ax.set_ylabel("Gerçek")
for i in range(4):
    for j in range(4):
        ax.text(j, i, cm[i, j], ha="center", va="center", fontsize=8, color="white" if cm[i, j] > 30 else "#191919")
for s in ax.spines.values(): s.set_visible(False)
ax.tick_params(length=0)
fig.tight_layout(); fig.savefig(os.path.join(S, "karisiklik.png")); plt.close(fig)
# 2) tepki suresi dagilimi
rows = list(csv.DictReader(open(os.path.join(D, "tepki_suresi.csv"))))
val = {p: np.array([(int(r["kare_led"]) - int(r["kare_hareket"])) * 1000 / float(r["fps"]) for r in rows if r["pencere"] == p]) for p in ("50", "25")}
fig, ax = plt.subplots(figsize=(3.3, 1.7), dpi=300)
renk = {"50": "#257de0", "25": "#f47230"}; ad = {"50": "1 s pencere", "25": "0,5 s pencere"}
rng = np.random.default_rng(0)
for k, p in enumerate(("50", "25")):
    v = val[p]; y = k + rng.uniform(-0.12, 0.12, len(v))
    ax.scatter(v, y, s=16, color=renk[p], edgecolor="white", linewidth=0.8, zorder=3)
    m = np.median(v); ax.plot([m, m], [k - 0.28, k + 0.28], color="#191919", lw=1.5, zorder=4)
    ax.text(m, k + 0.36, f"medyan {m:.0f} ms (N={len(v)})", ha="center", va="bottom", fontsize=7, color="#191919")
ax.set_yticks([0, 1], [ad["50"], ad["25"]]); ax.set_ylim(-0.5, 1.75)
ax.set_xlabel("Uçtan uca tepki süresi (ms)"); ax.set_xlim(600, 2500)
ax.grid(axis="x", color="#e6e6e6", lw=0.6); ax.set_axisbelow(True)
for s in ("top", "right", "left"): ax.spines[s].set_visible(False)
ax.tick_params(axis="y", length=0)
fig.tight_layout(); fig.savefig(os.path.join(S, "tepki.png")); plt.close(fig)
for p in val: print(p, np.median(val[p]).round(), val[p].min().round(), val[p].max().round())

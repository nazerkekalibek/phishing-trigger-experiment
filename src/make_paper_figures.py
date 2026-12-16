"""Rebuild the two figures used in the paper from data/processed/clean_trials.csv.

Usage:  python src/make_paper_figures.py
Writes reports/figures/paper_fig_results.pdf|png and paper_fig_pipeline.pdf|png
(run `python src/main.py --config configs/config.yaml` first).
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

OUT = Path("reports/figures")
COL = {"neutral": "#2a6f8e", "urgent": "#c0562f"}


def wilson(k, n, z=1.96):
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return c - h, c + h


def results_figure(df):
    rng = np.random.default_rng(42)
    fig, ax = plt.subplots(1, 2, figsize=(3.45, 2.35), gridspec_kw={"width_ratios": [1.5, 1]})
    groups = ["neutral", "urgent"]
    for i, g in enumerate(groups):
        d = df[df.group == g]
        ax[0].scatter(i + rng.uniform(-.17, .17, len(d)), d.decision_time_sec, s=11, c=COL[g], alpha=.75, edgecolor="none")
        ax[0].hlines(d.decision_time_sec.median(), i - .32, i + .32, color="k", lw=1.6)
    n = df.groupby("group").size()
    ax[0].set_xticks([0, 1])
    ax[0].set_xticklabels([f"Neutral\n(n={n['neutral']})", f"Urgent\n(n={n['urgent']})"], fontsize=7)
    ax[0].set_ylabel("Decision time (s)", fontsize=7.5)
    ax[0].set_ylim(0, 32)
    ax[0].tick_params(labelsize=7)
    ax[0].set_title("(a) Time; bars = medians", fontsize=7.5)
    for i, g in enumerate(groups):
        d = df[df.group == g]
        k, m = int(d.clicked.sum()), len(d)
        p = k / m
        lo, hi = wilson(k, m)
        ax[1].errorbar(i, p * 100, yerr=[[(p - lo) * 100], [(hi - p) * 100]], fmt="o", color=COL[g], capsize=3, ms=5)
    ax[1].set_xlim(-.6, 1.6)
    ax[1].set_ylim(0, 80)
    ax[1].set_xticks([0, 1])
    ax[1].set_xticklabels(["Neutral", "Urgent"], fontsize=7)
    ax[1].set_ylabel("Click intention (%)", fontsize=7.5)
    ax[1].tick_params(labelsize=7)
    ax[1].set_title("(b) Clicks, 95% CI", fontsize=7.5)
    for a in ax:
        a.spines[["top", "right"]].set_visible(False)
    plt.tight_layout()
    for ext in ("pdf", "png"):
        plt.savefig(OUT / f"paper_fig_results.{ext}", dpi=200)
    plt.close(fig)


def pipeline_figure():
    fig, ax = plt.subplots(figsize=(3.45, 1.75))
    ax.axis("off")
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 5)
    boxes = [(0.1, 3.2, "Web page\nrandom assignment\nlive timer"), (3.6, 3.2, "Result code\n(sent by\nparticipant)"),
             (7.1, 3.2, "import\nscript\n+ schema check"), (7.1, 0.3, "Remove practice;\nexclude\nT<1 s, T>120 s"),
             (3.6, 0.3, "Tests, CIs,\neffect sizes,\nMonte Carlo"), (0.1, 0.3, "Tables and\nfigures\n(seed 42)")]
    for x, y, s in boxes:
        ax.add_patch(FancyBboxPatch((x, y), 2.8, 1.6, boxstyle="round,pad=0.05", fc="#e6eff3", ec="#2a6f8e", lw=1))
        ax.text(x + 1.4, y + 0.8, s, ha="center", va="center", fontsize=6.2)
    for x1, y1, x2, y2 in [(2.95, 4, 3.55, 4), (6.45, 4, 7.05, 4), (8.5, 3.15, 8.5, 1.95), (7.05, 1.1, 6.45, 1.1), (3.55, 1.1, 2.95, 1.1)]:
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="->", color="#444", lw=0.9))
    for ext in ("pdf", "png"):
        plt.savefig(OUT / f"paper_fig_pipeline.{ext}", bbox_inches="tight", pad_inches=0.02, dpi=200)
    plt.close(fig)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    results_figure(pd.read_csv("data/processed/clean_trials.csv"))
    pipeline_figure()
    print("Saved paper figures to", OUT)

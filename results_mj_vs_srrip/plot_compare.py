#!/usr/bin/env python3
"""SRRIP vs Mockingjay: relation between metadata hit count and utility.

For every metadata entry that was hit at least once, the prefetcher logs
(hit_count, utility_count) on eviction. This pools those entries, buckets them
by hit count (powers of two) and draws, for each policy:
  - P(entry produced >= 1 useful prefetch | hit-count bucket)
  - mean useful prefetches per entry in the bucket
One panel per trace (pooled panel first), plus a summary.csv.
Usage: plot_compare.py [joint_dist_dir] [out_dir]
"""
import sys
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

SURFACE, INK, INK2, MUTED, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9"
COLORS = {"srrip": "#898781", "mockingjay": "#2a78d6"}
LABELS = {"srrip": "SRRIP", "mockingjay": "Mockingjay"}

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("joint_dist")
out = Path(sys.argv[2]) if len(sys.argv) > 2 else root / "plots"
out.mkdir(parents=True, exist_ok=True)

def load(policy):
    d = {}
    for p in sorted((root / policy).glob("*.csv")):
        df = pd.read_csv(p)
        d[p.stem] = df[df["hit_count"] > 0]
    return d

data = {p: load(p) for p in COLORS}
traces = sorted(data["srrip"])
pooled = {p: pd.concat(data[p].values(), ignore_index=True) for p in COLORS}

def curves(df):
    b = np.floor(np.log2(df["hit_count"])).astype(int)
    g = df.assign(b=b).groupby("b")
    return (2.0 ** g.size().index.values, g["utility_count"].apply(lambda s: (s > 0).mean()).values * 100,
            g["utility_count"].mean().values, g.size().values)

def draw(ax, frames, title, col):
    ax.set_facecolor(SURFACE)
    for p, df in frames.items():
        if len(df) == 0:
            continue
        x, frac, mean, n = curves(df)
        y = frac if col == 0 else mean
        ax.plot(x, y, marker="o", ms=4, lw=1.8, color=COLORS[p], label=f"{LABELS[p]} (n={len(df):,})")
    ax.set_xscale("log", base=2)
    ax.set_title(title, fontsize=9, color=INK, loc="left")
    ax.grid(color=GRID, lw=0.6); ax.tick_params(colors=MUTED, labelsize=7)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.legend(fontsize=7, frameon=False)

rows = []
for p in COLORS:
    for t, df in list(data[p].items()) + [("POOLED", pooled[p])]:
        rows.append(dict(policy=p, trace=t, entries=len(df), total_hits=int(df["hit_count"].sum()),
                         total_useful=int(df["utility_count"].sum()),
                         pct_entries_useful=100 * (df["utility_count"] > 0).mean() if len(df) else np.nan,
                         useful_per_hit_pct=100 * df["utility_count"].sum() / df["hit_count"].sum() if len(df) else np.nan,
                         spearman=df["hit_count"].rank().corr(df["utility_count"].rank()) if df["utility_count"].std() > 0 and df["hit_count"].std() > 0 else np.nan))
pd.DataFrame(rows).to_csv(out / "summary.csv", index=False)

for col, name, ylab in ((0, "prob_useful_vs_hits", "% of entries with >=1 useful prefetch"),
                        (1, "mean_utility_vs_hits", "mean useful prefetches per entry")):
    fig, axes = plt.subplots(3, 4, figsize=(17, 11), facecolor=SURFACE)
    panels = [("Pooled (all traces)", {p: pooled[p] for p in COLORS})] + \
             [(t, {p: data[p][t] for p in COLORS}) for t in traces]
    for ax, (title, frames) in zip(axes.flat, panels):
        draw(ax, frames, title, col)
        ax.set_xlabel("metadata hit count (log2 bucket)", fontsize=7, color=INK2)
        ax.set_ylabel(ylab, fontsize=7, color=INK2)
    for ax in list(axes.flat)[len(panels):]:
        ax.axis("off")
    fig.suptitle(f"Metadata hits vs utility: SRRIP vs Mockingjay -- {ylab}", color=INK, fontsize=12, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    fig.savefig(out / f"{name}.png", dpi=150, facecolor=SURFACE)
    plt.close(fig)

# per-trace bars: useful prefetches per metadata hit
fig, ax = plt.subplots(figsize=(12, 5), facecolor=SURFACE); ax.set_facecolor(SURFACE)
s = pd.DataFrame(rows); s = s[s.trace != "POOLED"]
w = 0.38; xs = np.arange(len(traces))
for i, p in enumerate(COLORS):
    v = [s[(s.policy == p) & (s.trace == t)]["useful_per_hit_pct"].values[0] for t in traces]
    ax.bar(xs + (i - 0.5) * w, np.nan_to_num(v), w, color=COLORS[p], label=LABELS[p])
ax.set_xticks(xs); ax.set_xticklabels([t.split("-")[0] for t in traces], rotation=30, ha="right", fontsize=8)
ax.set_ylabel("useful prefetches per metadata hit (%)", color=INK2); ax.legend(frameon=False)
ax.grid(axis="y", color=GRID, lw=0.6); ax.set_axisbelow(True)
for sp in ("top", "right"): ax.spines[sp].set_visible(False)
fig.savefig(out / "utility_per_hit_by_trace.png", dpi=150, facecolor=SURFACE, bbox_inches="tight")
print(pd.DataFrame(rows).round(2).to_string(index=False))

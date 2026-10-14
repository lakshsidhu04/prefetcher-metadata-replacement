#!/usr/bin/env python3
"""SRRIP vs Mockingjay metadata replacement on the memory-intensive traces.

Reads runs/<policy>/skip<N>/<trace>.{txt,csv} (5 trace windows per trace) and writes
to out/:
  per_window.csv        every (policy, trace, window) with utility metrics
  per_trace_mean.csv    mean / min / max over windows per (policy, trace)
  summary.csv           mean over traces per policy
  hit_vs_utility_entries.csv   bucketed per-entry curve data (hit count vs utility)
  prob_useful_vs_hits.png / mean_utility_vs_hits.png   the curves (windows pooled)
  utility_per_hit_by_trace.png                          mean over windows, min-max bars
Utility = useful prefetches per metadata hit (the project's metric).
"""
import re
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
RUNS = ROOT / "runs"
OUT = ROOT / "out"
OUT.mkdir(exist_ok=True)
POLICIES = ["srrip", "mockingjay"]
LABEL = {"srrip": "SRRIP", "mockingjay": "Mockingjay"}
COLOR = {"srrip": "#898781", "mockingjay": "#2a78d6"}
SURFACE, INK, INK2, MUTED, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9"


def stat(text, key):
    m = re.search(key + r": (\d+)", text)
    return int(m.group(1)) if m else 0


rows, entries = [], []
for p in POLICIES:
    for skip_dir in sorted((RUNS / p).glob("skip*"), key=lambda d: int(d.name[4:])):
        skip = int(skip_dir.name[4:])
        for txt in sorted(skip_dir.glob("*.txt")):
            s = txt.read_text()
            if "METADATA_LOOKUPS" not in s:
                print("incomplete:", txt)
                continue
            L, H, I, U = (stat(s, k) for k in ("METADATA_LOOKUPS", "METADATA_HITS", "PREFETCHES_ISSUED", "USEFUL_PREFETCHES"))
            rows.append(dict(policy=p, trace=txt.stem, window_skip_M=skip // 1_000_000, lookups=L, metadata_hits=H,
                             hit_rate_pct=100 * H / L if L else 0, prefetches_issued=I, useful_prefetches=U,
                             utility_per_hit_pct=100 * U / H if H else 0, useful_per_issue_pct=100 * U / I if I else 0,
                             bypasses=stat(s, "METADATA_BYPASSES")))
            csv = skip_dir / (txt.stem + ".csv")
            if csv.exists():
                df = pd.read_csv(csv)
                df = df[df["hit_count"] > 0].assign(policy=p, trace=txt.stem, window=skip)
                entries.append(df)

pw = pd.DataFrame(rows).sort_values(["trace", "window_skip_M", "policy"])
pw.round(3).to_csv(OUT / "per_window.csv", index=False)

g = pw.groupby(["trace", "policy"])
pt = g.agg(windows=("window_skip_M", "count"),
           useful_mean=("useful_prefetches", "mean"), useful_min=("useful_prefetches", "min"), useful_max=("useful_prefetches", "max"),
           hits_mean=("metadata_hits", "mean"),
           utility_pct_mean=("utility_per_hit_pct", "mean"), utility_pct_min=("utility_per_hit_pct", "min"),
           utility_pct_max=("utility_per_hit_pct", "max"),
           hit_rate_pct_mean=("hit_rate_pct", "mean")).reset_index()
pt.round(3).to_csv(OUT / "per_trace_mean.csv", index=False)

# pooled-over-windows utility per hit (sum useful / sum hits), then mean across traces
tot = pw.groupby(["policy", "trace"])[["useful_prefetches", "metadata_hits"]].sum().reset_index()
tot["utility_pct"] = 100 * tot["useful_prefetches"] / tot["metadata_hits"].replace(0, np.nan)
summ = tot.groupby("policy").agg(total_useful=("useful_prefetches", "sum"), total_hits=("metadata_hits", "sum"),
                                 mean_trace_utility_pct=("utility_pct", "mean")).reset_index()
summ["pooled_utility_pct"] = 100 * summ["total_useful"] / summ["total_hits"]
summ.round(3).to_csv(OUT / "summary.csv", index=False)

# ---- hit count vs utility curves (entries pooled over all windows) -------------------------------
E = pd.concat(entries, ignore_index=True)
E["bucket"] = np.floor(np.log2(E["hit_count"])).astype(int)
curve = (E.groupby(["policy", "trace", "bucket"])
           .agg(entries=("hit_count", "size"), pct_entries_useful=("utility_count", lambda s: 100 * (s > 0).mean()),
                mean_useful=("utility_count", "mean")).reset_index())
curve["hit_count_bucket_start"] = 2 ** curve["bucket"]
curve.round(3).to_csv(OUT / "hit_vs_utility_entries.csv", index=False)

traces = sorted(pw["trace"].unique())


def curve_of(df):
    g = df.groupby("bucket")
    return (2.0 ** g.size().index.values, g["utility_count"].apply(lambda s: 100 * (s > 0).mean()).values,
            g["utility_count"].mean().values)


for col, name, ylab in ((0, "prob_useful_vs_hits", "% of entries with >=1 useful prefetch"),
                        (1, "mean_utility_vs_hits", "mean useful prefetches per entry")):
    fig, axes = plt.subplots(3, 3, figsize=(15, 11), facecolor=SURFACE)
    panels = [("Pooled (all memory-intensive traces)", E)] + [(t, E[E["trace"] == t]) for t in traces]
    for ax, (title, df) in zip(axes.flat, panels):
        ax.set_facecolor(SURFACE)
        for p in POLICIES:
            d = df[df["policy"] == p]
            if len(d) == 0:
                continue
            x, frac, mean = curve_of(d)
            ax.plot(x, frac if col == 0 else mean, marker="o", ms=4, lw=1.8, color=COLOR[p],
                    label=f"{LABEL[p]} (n={len(d):,})")
        ax.set_xscale("log", base=2)
        ax.set_title(title, fontsize=9, color=INK, loc="left")
        ax.set_xlabel("metadata hit count (log2 bucket)", fontsize=7, color=INK2)
        ax.set_ylabel(ylab, fontsize=7, color=INK2)
        ax.grid(color=GRID, lw=0.6)
        ax.tick_params(colors=MUTED, labelsize=7)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        if ax.get_legend_handles_labels()[0]:
            ax.legend(fontsize=7, frameon=False)
        else:
            ax.text(0.5, 0.5, "no metadata hits", transform=ax.transAxes, ha="center", color=MUTED, fontsize=8)
    for ax in list(axes.flat)[len(panels):]:
        ax.axis("off")
    fig.suptitle(f"Metadata hits vs utility, SRRIP vs Mockingjay (5 trace windows pooled): {ylab}",
                 color=INK, fontsize=12, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    fig.savefig(OUT / f"{name}.png", dpi=150, facecolor=SURFACE)
    plt.close(fig)

# ---- utility per metadata hit by trace (mean over windows, min-max whiskers) ----------------------
fig, ax = plt.subplots(figsize=(11, 5), facecolor=SURFACE)
ax.set_facecolor(SURFACE)
w, xs = 0.38, np.arange(len(traces))
for i, p in enumerate(POLICIES):
    d = pt[pt["policy"] == p].set_index("trace").reindex(traces)
    mean = d["utility_pct_mean"].values
    err = np.vstack([mean - d["utility_pct_min"].values, d["utility_pct_max"].values - mean])
    ax.bar(xs + (i - 0.5) * w, mean, w, yerr=err, capsize=3, color=COLOR[p], label=LABEL[p], ecolor=INK2)
ax.set_xticks(xs)
ax.set_xticklabels([t.split("-")[0] for t in traces], rotation=30, ha="right", fontsize=8)
ax.set_ylabel("useful prefetches per metadata hit (%)", color=INK2)
ax.set_title("Utility per metadata hit: mean over 5 windows (whiskers = min..max)", fontsize=10, color=INK, loc="left")
ax.grid(axis="y", color=GRID, lw=0.6)
ax.set_axisbelow(True)
for sp in ("top", "right"):
    ax.spines[sp].set_visible(False)
ax.legend(frameon=False)
fig.savefig(OUT / "utility_per_hit_by_trace.png", dpi=150, facecolor=SURFACE, bbox_inches="tight")

pd.set_option("display.width", 200)
print(pt.round(2).to_string(index=False))
print(summ.round(2).to_string(index=False))

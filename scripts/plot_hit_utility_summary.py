#!/usr/bin/env python3
"""Easy-to-read summary charts for the Triangel hit-vs-utility mismatch.

Where plot_hit_utility.py shows the raw per-entry joint distribution (a
scatter/hexbin, faithful but dense), this script aggregates it into two plain
bar charts anyone can read at a glance:

  1. does_more_hits_help.png -- pooled across all traces: for entries bucketed
     by how many times they were hit, what fraction ever produced a single
     useful prefetch. If hit count predicted utility this would climb
     left-to-right; the point is that it doesn't.
  2. zero_utility_by_trace.png -- per trace, what fraction of metadata hits
     produced zero downstream benefit. The headline number.

Usage: python3 scripts/plot_hit_utility_summary.py [csv_dir] [out_dir]
Defaults: csv_dir=results_10M/joint_dist  out_dir=results_10M/joint_dist/plots
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

SURFACE = "#fcfcfb"
INK_PRIMARY = "#0b0b0b"
INK_SECONDARY = "#52514e"
INK_MUTED = "#898781"
GRIDLINE = "#e1e0d9"
BASELINE = "#c3c2b7"
BAR_BLUE = "#2a78d6"

TRACE_LABELS = {
    "450.soplex-92B": "soplex",
    "605.mcf_s-1644B": "mcf",
    "619.lbm_s-3766B": "lbm",
    "620.omnetpp_s-874B": "omnetpp",
    "623.xalancbmk_s-700B": "xalancbmk",
}

BUCKET_EDGES = [1, 2, 4, 8, 16, 32, float("inf")]
BUCKET_LABELS = ["1", "2-3", "4-7", "8-15", "16-31", "32+"]


def style_axes(ax):
    ax.set_facecolor(SURFACE)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.spines["left"].set_visible(True)
    ax.spines["bottom"].set_visible(True)
    ax.spines["left"].set_color(BASELINE)
    ax.spines["bottom"].set_color(BASELINE)
    ax.grid(axis="y", color=GRIDLINE, linewidth=0.8, zorder=0)
    ax.set_axisbelow(True)
    ax.tick_params(colors=INK_MUTED, labelsize=10)


def chart_does_more_hits_help(all_entries: pd.DataFrame, out_dir: Path):
    df = all_entries[all_entries["hit_count"] > 0].copy()
    df["bucket"] = pd.cut(df["hit_count"], bins=BUCKET_EDGES, labels=BUCKET_LABELS, right=False)

    grouped = df.groupby("bucket", observed=True).agg(
        n=("utility_count", "size"),
        pct_useful=("utility_count", lambda s: 100.0 * (s > 0).mean()),
    ).reindex(BUCKET_LABELS)

    fig, ax = plt.subplots(figsize=(8, 5.5), facecolor=SURFACE)
    style_axes(ax)
    x = range(len(grouped))
    bars = ax.bar(x, grouped["pct_useful"].fillna(0), color=BAR_BLUE, width=0.6, zorder=3)

    for i, (pct, n) in enumerate(zip(grouped["pct_useful"], grouped["n"])):
        label = f"{pct:.1f}%" if pct == pct else "n/a"
        ax.text(i, (pct if pct == pct else 0) + 1.5, label, ha="center", va="bottom",
                 fontsize=10, color=INK_PRIMARY, fontweight="bold")

    ax.set_xticks(list(x))
    ax.set_xticklabels([f"{lbl}\n(n={int(n):,})" for lbl, n in zip(BUCKET_LABELS, grouped["n"])])
    ax.tick_params(axis="x", pad=10)
    ax.set_ylim(0, max(15, grouped["pct_useful"].max(skipna=True) * 1.6 if grouped["pct_useful"].notna().any() else 15))
    ax.set_xlabel("how many times the metadata entry was hit (lifetime)", color=INK_SECONDARY, fontsize=10)
    ax.set_ylabel("% of entries that ever produced a useful prefetch", color=INK_SECONDARY, fontsize=10)
    ax.set_title(
        "Does getting hit more often make a metadata entry more useful?",
        color=INK_PRIMARY, fontsize=13, loc="left", pad=22, fontweight="bold",
    )
    ax.text(
        0.0, 1.035,
        "Pooled across 4 traces with repeat hits, n=%s entries. If hit count predicted usefulness, bars would climb left to right."
        % f"{len(df):,}",
        transform=ax.transAxes, ha="left", va="bottom", fontsize=9, color=INK_SECONDARY,
    )
    fig.tight_layout()
    fig.savefig(out_dir / "does_more_hits_help.png", dpi=150, facecolor=SURFACE, bbox_inches="tight")
    plt.close(fig)
    return grouped


def chart_zero_utility_by_trace(csv_dir: Path, out_dir: Path):
    rows = []
    for csv_path in sorted(csv_dir.glob("*.csv")):
        trace = csv_path.stem
        df = pd.read_csv(csv_path)
        df = df[df["hit_count"] > 0]
        if len(df) == 0:
            rows.append({"trace": trace, "pct_zero": None, "n": 0})
            continue
        pct_zero = 100.0 * (df["utility_count"] == 0).mean()
        rows.append({"trace": trace, "pct_zero": pct_zero, "n": len(df)})

    summary = pd.DataFrame(rows)
    summary["label"] = summary["trace"].map(TRACE_LABELS).fillna(summary["trace"])
    plotted = summary[summary["pct_zero"].notna()].sort_values("pct_zero", ascending=False).reset_index(drop=True)
    skipped = summary[summary["pct_zero"].isna()]

    fig, ax = plt.subplots(figsize=(7.5, 5.5), facecolor=SURFACE)
    style_axes(ax)
    x = range(len(plotted))
    ax.bar(x, plotted["pct_zero"], color=BAR_BLUE, width=0.55, zorder=3)
    for i, pct in enumerate(plotted["pct_zero"]):
        ax.text(i, pct + 1.5, f"{pct:.1f}%", ha="center", va="bottom",
                 fontsize=11, color=INK_PRIMARY, fontweight="bold")

    ax.set_xticks(list(x))
    ax.set_xticklabels([f"{label}\n(n={n:,})" for label, n in zip(plotted["label"], plotted["n"])])
    ax.tick_params(axis="x", pad=10)
    ax.set_ylim(0, 112)
    ax.set_ylabel("% of metadata hits with zero downstream benefit", color=INK_SECONDARY, fontsize=10)
    ax.set_title(
        "How often does a metadata “hit” deliver nothing?",
        color=INK_PRIMARY, fontsize=13, loc="left", pad=22, fontweight="bold",
    )
    if len(skipped):
        note = ", ".join(TRACE_LABELS.get(t, t) for t in skipped["trace"])
        ax.text(
            0.0, 1.035,
            f"({note}: no metadata entry was ever hit twice, so this metric is undefined there)",
            transform=ax.transAxes, ha="left", va="bottom", fontsize=9, color=INK_SECONDARY,
        )
    fig.tight_layout()
    fig.savefig(out_dir / "zero_utility_by_trace.png", dpi=150, facecolor=SURFACE, bbox_inches="tight")
    plt.close(fig)
    return summary


def main():
    csv_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("results_10M/joint_dist")
    out_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else csv_dir / "plots"
    out_dir.mkdir(parents=True, exist_ok=True)

    csv_files = sorted(csv_dir.glob("*.csv"))
    if not csv_files:
        print(f"No CSVs found in {csv_dir}")
        return

    all_entries = pd.concat(
        (pd.read_csv(p).assign(trace=p.stem) for p in csv_files), ignore_index=True
    )

    bucket_summary = chart_does_more_hits_help(all_entries, out_dir)
    trace_summary = chart_zero_utility_by_trace(csv_dir, out_dir)

    print("Utility rate by hit-count bucket (pooled):")
    print(bucket_summary.to_string())
    print("\nZero-utility rate by trace:")
    print(trace_summary.to_string(index=False))
    print(f"\nPlots written to {out_dir}/does_more_hits_help.png and zero_utility_by_trace.png")


if __name__ == "__main__":
    main()

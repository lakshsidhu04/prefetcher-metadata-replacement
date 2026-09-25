#!/usr/bin/env python3
"""Plot the per-metadata-entry hit-count vs downstream-utility joint
distribution logged by prefetcher/triangel.llc_pref, one CSV per trace
(entry_id,hit_count,utility_count), and report how weakly the two are
correlated -- the Stage 1 "quantify the mismatch" measurement.

Usage: python3 scripts/plot_hit_utility.py [csv_dir] [out_dir]
Defaults: csv_dir=results_10M/joint_dist  out_dir=results_10M/joint_dist/plots
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# Palette (light mode), per the dataviz skill's reference instance.
SURFACE = "#fcfcfb"
INK_PRIMARY = "#0b0b0b"
INK_SECONDARY = "#52514e"
INK_MUTED = "#898781"
GRIDLINE = "#e1e0d9"
BASELINE = "#c3c2b7"
BLUE_SEQ = ["#cde2fb", "#9ec5f4", "#5598e7", "#2a78d6", "#184f95"]  # steps 100/200/350/450/600
BLUE_CMAP = matplotlib.colors.LinearSegmentedColormap.from_list("blue_seq", BLUE_SEQ)


def load(csv_path: Path) -> pd.DataFrame:
    df = pd.read_csv(csv_path)
    return df[df["hit_count"] > 0].reset_index(drop=True)  # entries never re-hit carry no signal


def correlations(df: pd.DataFrame):
    if len(df) < 2 or df["hit_count"].std() == 0 or df["utility_count"].std() == 0:
        return float("nan"), float("nan")
    pearson = df["hit_count"].corr(df["utility_count"], method="pearson")
    spearman = df["hit_count"].rank().corr(df["utility_count"].rank(), method="pearson")
    return pearson, spearman


def plot_trace(ax, df: pd.DataFrame, title: str):
    pearson, spearman = correlations(df)
    zero_util_frac = 100.0 * (df["utility_count"] == 0).mean() if len(df) else float("nan")

    ax.set_facecolor(SURFACE)
    if len(df) >= 20:
        hb = ax.hexbin(
            df["hit_count"], df["utility_count"],
            gridsize=30, bins="log", cmap=BLUE_CMAP, mincnt=1,
            xscale="log" if df["hit_count"].max() > 50 else "linear",
        )
        cb = plt.colorbar(hb, ax=ax, pad=0.02)
        cb.set_label("metadata entries (log)", color=INK_SECONDARY, fontsize=8)
        cb.ax.tick_params(colors=INK_MUTED, labelsize=7)
        cb.outline.set_visible(False)
    else:
        ax.scatter(df["hit_count"], df["utility_count"], s=24, color=BLUE_SEQ[3], alpha=0.8, edgecolors="none")

    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.spines["left"].set_visible(True)
    ax.spines["bottom"].set_visible(True)
    ax.spines["left"].set_color(BASELINE)
    ax.spines["bottom"].set_color(BASELINE)
    ax.grid(True, color=GRIDLINE, linewidth=0.8, zorder=0)
    ax.set_axisbelow(True)
    ax.tick_params(colors=INK_MUTED, labelsize=8)

    ax.set_title(title, color=INK_PRIMARY, fontsize=11, loc="left", pad=8)
    ax.set_xlabel("metadata entry hit count (lifetime)", color=INK_SECONDARY, fontsize=9)
    ax.set_ylabel("useful prefetches produced", color=INK_SECONDARY, fontsize=9)

    r_label = f"r={pearson:.3f}" if pearson == pearson else "r=n/a"
    rho_label = f"ρ={spearman:.3f}" if spearman == spearman else "ρ=n/a"
    ax.text(
        0.98, 0.95,
        f"n={len(df):,}  {r_label}  {rho_label}\n{zero_util_frac:.1f}% of hits: zero utility",
        transform=ax.transAxes, ha="right", va="top", fontsize=8, color=INK_PRIMARY,
    )
    return pearson, spearman, zero_util_frac


def main():
    csv_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("results_10M/joint_dist")
    out_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else csv_dir / "plots"
    out_dir.mkdir(parents=True, exist_ok=True)

    csv_files = sorted(csv_dir.glob("*.csv"))
    if not csv_files:
        print(f"No CSVs found in {csv_dir}")
        return

    summary_rows = []
    n_traces = len(csv_files)
    ncols = min(3, n_traces)
    nrows = (n_traces + ncols - 1) // ncols
    fig, axes = plt.subplots(nrows, ncols, figsize=(5.2 * ncols, 4.4 * nrows), facecolor=SURFACE)
    axes = np.atleast_1d(axes).flatten()

    for ax, csv_path in zip(axes, csv_files):
        trace_name = csv_path.stem
        df = load(csv_path)
        pearson, spearman, zero_util_frac = plot_trace(ax, df, trace_name)
        summary_rows.append({
            "trace": trace_name,
            "entries_with_hits": len(df),
            "pearson_r": pearson,
            "spearman_rho": spearman,
            "pct_hits_zero_utility": zero_util_frac,
        })

        single_fig, single_ax = plt.subplots(figsize=(6, 5), facecolor=SURFACE)
        plot_trace(single_ax, df, trace_name)
        single_fig.tight_layout()
        single_fig.savefig(out_dir / f"{trace_name}.png", dpi=150, facecolor=SURFACE)
        plt.close(single_fig)

    for ax in axes[len(csv_files):]:
        ax.axis("off")

    fig.suptitle(
        "Metadata hit count vs. downstream prefetch utility (Triangel-style LLC prefetcher, SRRIP metadata)",
        color=INK_PRIMARY, fontsize=13, y=1.02,
    )
    fig.tight_layout()
    fig.savefig(out_dir / "combined.png", dpi=150, facecolor=SURFACE, bbox_inches="tight")
    plt.close(fig)

    summary = pd.DataFrame(summary_rows)
    summary.to_csv(out_dir / "summary.csv", index=False)
    print(summary.to_string(index=False))
    print(f"\nPlots written to {out_dir}/")


if __name__ == "__main__":
    main()

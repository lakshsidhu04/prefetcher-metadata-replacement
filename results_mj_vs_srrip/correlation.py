#!/usr/bin/env python3
"""Hit-count vs utility statistics for metadata entries, per trace and pooled.

Input: the per-entry CSVs written by the prefetcher (triangel_joint_dist.csv, one row per
metadata entry: entry_id,hit_count,utility_count), stored as
    joint_dist/<policy>/<trace>.csv

For every policy and trace this prints:
  entries     entries with hit_count >= --min-hits (default 1)
  %useful     share of those entries that produced at least one useful prefetch
  hits        total metadata hits of those entries
  useful      total useful prefetches of those entries
  useful/hit  useful prefetches per metadata hit, in percent
  %hits-dead  share of hits that landed on entries with zero useful prefetches
  rho         Spearman rank correlation between hit_count and utility_count

Spearman's rho = Pearson correlation of the rank-transformed values; tied values receive the
average of the ranks they span. rho is None when it is undefined (fewer than 3 entries, or one
of the two variables is constant).

Usage (from this directory):
    python3 correlation.py                          # both policies, memory-intensive traces
    python3 correlation.py --policy mockingjay      # one policy
    python3 correlation.py --traces classify/memory_intensive.txt --csv out.csv
    python3 correlation.py --all-traces             # every CSV found instead of the list
Standard library only.
"""
import argparse
import csv
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def average_ranks(values):
    """1-based ranks with ties replaced by the average rank of the tied block."""
    order = sorted(range(len(values)), key=values.__getitem__)
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        avg = (i + j) / 2 + 1
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    return ranks


def pearson(x, y):
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    sxx = sum((a - mx) ** 2 for a in x)
    syy = sum((b - my) ** 2 for b in y)
    if sxx == 0 or syy == 0:
        return None
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / math.sqrt(sxx * syy)


def spearman(hits, useful):
    if len(hits) < 3:
        return None
    return pearson(average_ranks(hits), average_ranks(useful))


def load_entries(path, min_hits):
    hits, useful = [], []
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            h = int(row["hit_count"])
            if h >= min_hits:
                hits.append(h)
                useful.append(int(row["utility_count"]))
    return hits, useful


def summarize(hits, useful):
    entries = len(hits)
    total_hits, total_useful = sum(hits), sum(useful)
    useful_entries = sum(1 for u in useful if u > 0)
    dead_hits = sum(h for h, u in zip(hits, useful) if u == 0)
    return {
        "entries": entries,
        "useful_entries": useful_entries,
        "pct_useful": 100 * useful_entries / entries if entries else 0.0,
        "hits": total_hits,
        "useful": total_useful,
        "useful_per_hit": 100 * total_useful / total_hits if total_hits else 0.0,
        "pct_hits_dead": 100 * dead_hits / total_hits if total_hits else 0.0,
        "rho": spearman(hits, useful),
    }


def fmt_rho(r):
    return "-" if r is None else f"{r:.2f}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--policy", choices=["srrip", "mockingjay", "both"], default="both")
    ap.add_argument("--dir", type=Path, default=ROOT / "joint_dist", help="folder holding <policy>/<trace>.csv")
    ap.add_argument("--traces", type=Path, default=ROOT / "classify" / "memory_intensive.txt",
                    help="file listing trace names, one per line (.champsimtrace.xz suffix optional)")
    ap.add_argument("--all-traces", action="store_true", help="ignore --traces and use every CSV found")
    ap.add_argument("--min-hits", type=int, default=1, help="only count entries with at least this many hits")
    ap.add_argument("--csv", type=Path, help="also write the table to this CSV file")
    args = ap.parse_args()

    policies = ["srrip", "mockingjay"] if args.policy == "both" else [args.policy]
    out_rows = []

    for policy in policies:
        folder = args.dir / policy
        if args.all_traces:
            traces = sorted(p.stem for p in folder.glob("*.csv"))
        else:
            traces = [l.strip().replace(".champsimtrace.xz", "") for l in args.traces.read_text().splitlines() if l.strip()]

        print(f"\n=== {policy}  (entries with hit_count >= {args.min_hits}) ===")
        print(f"{'trace':24}{'entries':>9}{'%useful':>9}{'hits':>10}{'useful':>9}{'useful/hit':>12}{'%hits-dead':>12}{'rho':>7}")
        pooled_h, pooled_u = [], []
        for trace in traces:
            path = folder / f"{trace}.csv"
            if not path.exists():
                print(f"{trace[:23]:24} missing: {path}", file=sys.stderr)
                continue
            h, u = load_entries(path, args.min_hits)
            pooled_h += h
            pooled_u += u
            s = summarize(h, u)
            out_rows.append({"policy": policy, "trace": trace, **s})
            print(f"{trace[:23]:24}{s['entries']:9}{s['pct_useful']:8.1f}%{s['hits']:10}{s['useful']:9}"
                  f"{s['useful_per_hit']:11.1f}%{s['pct_hits_dead']:11.1f}%{fmt_rho(s['rho']):>7}")
        s = summarize(pooled_h, pooled_u)
        out_rows.append({"policy": policy, "trace": "POOLED", **s})
        print(f"{'POOLED':24}{s['entries']:9}{s['pct_useful']:8.1f}%{s['hits']:10}{s['useful']:9}"
              f"{s['useful_per_hit']:11.1f}%{s['pct_hits_dead']:11.1f}%{fmt_rho(s['rho']):>7}")

    if args.csv:
        with open(args.csv, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))
            w.writeheader()
            for r in out_rows:
                w.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()})
        print(f"\nwrote {args.csv}")


if __name__ == "__main__":
    main()

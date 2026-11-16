#!/usr/bin/env python3
"""Summarise the 4-core runs in results_mc/.

Weighted speedup WS = sum_i IPC_shared_i / IPC_alone_i, with IPC_alone from single-core no-prefetch runs of the
same window (results_mc/alone). Reports each config's WS gain over no prefetching and over SRRIP per mix,
geomeans, per-core IPC changes against SRRIP, and the prefetcher's per-core useful-prefetch counts.
Usage: python3 summarize.py [--md]   (--md prints markdown tables)
"""
import math
import os
import re
import sys

R = os.path.dirname(os.path.abspath(__file__))
CONFIGS = ["nopf", "srrip", "mj", "util", "odmr", "mj_util"]
LABEL = {"nopf": "no prefetch", "srrip": "SRRIP", "mj": "Mockingjay", "util": "util_sampled",
         "odmr": "ODMR", "mj_util": "mj_util"}
SHORT = lambda t: t.split("-")[0].split(".")[1].replace("_s", "")


def mixes():
    out = []
    for line in open(os.path.join(R, "mixes.txt")):
        if line.strip() and not line.startswith("#"):
            f = line.split()
            out.append((f[0], f[1:5]))
    return out


def roi_ipcs(path):
    if not os.path.exists(path):
        return None
    s = open(path).read()
    if "BRANCH_OTHER" not in s:
        return None
    roi = s.split("Region of Interest Statistics", 1)[1]
    ipc = {int(c): float(v) for c, v in re.findall(r"CPU (\d+) cumulative IPC: ([\d.]+)", roi)}
    return [ipc[c] for c in sorted(ipc)]


def pf_cores(path):
    if not path or not os.path.exists(path):
        return None
    s = open(path).read()
    rows = re.findall(r"CORE (\d+) METADATA_LOOKUPS: (\d+) METADATA_HITS: (\d+) PREFETCHES_ISSUED: (\d+) "
                      r"USEFUL_PREFETCHES: (\d+) BYPASSES: (\d+) REDUNDANT: (\d+) WASTED: (\d+)", s)
    return {int(r[0]): dict(lookups=int(r[1]), hits=int(r[2]), issued=int(r[3]), useful=int(r[4]),
                            bypass=int(r[5]), redundant=int(r[6]), wasted=int(r[7])) for r in rows}


def alone(trace):
    p = os.path.join(R, "alone", trace + ".txt")
    v = roi_ipcs(p)
    return v[0] if v else None


def gmean(xs):
    xs = [x for x in xs if x is not None]
    return math.exp(sum(math.log(x) for x in xs) / len(xs)) if xs else None


def pct(x):
    return "   n/a" if x is None else f"{100 * (x - 1):+6.2f}%"


def main():
    md = "--md" in sys.argv
    ms = mixes()
    ws = {}      # (mix, cfg) -> WS
    ipcs = {}    # (mix, cfg) -> [ipc]
    for m, tr in ms:
        al = [alone(t) for t in tr]
        for c in CONFIGS:
            v = roi_ipcs(os.path.join(R, c, m + ".txt"))
            if v and len(v) == 4:
                ipcs[(m, c)] = v
                if all(al):
                    ws[(m, c)] = sum(v[i] / al[i] for i in range(4))

    sep = " | " if md else "  "
    print("Weighted speedup (sum IPC_shared/IPC_alone) and gain over no prefetching")
    hdr = ["mix", "traces"] + [LABEL[c] for c in CONFIGS]
    if md:
        print("| " + " | ".join(hdr) + " |\n|" + "---|" * len(hdr))
    else:
        print(f"{'mix':5} {'traces':36} " + " ".join(f"{LABEL[c]:>13}" for c in CONFIGS))
    for m, tr in ms:
        base = ws.get((m, "nopf"))
        cells = []
        for c in CONFIGS:
            w = ws.get((m, c))
            if w is None:
                cells.append("pending")
            elif c == "nopf":
                cells.append(f"{w:.3f}")
            else:
                cells.append(pct(w / base) if base else f"{w:.3f}")
        names = "/".join(SHORT(t) for t in tr)
        if md:
            print("| " + " | ".join([m, names] + cells) + " |")
        else:
            print(f"{m:5} {names:36} " + " ".join(f"{x:>13}" for x in cells))

    def geo_row(ref):
        out = []
        for c in CONFIGS:
            rs = [ws[(m, c)] / ws[(m, ref)] for m, _ in ms if (m, c) in ws and (m, ref) in ws]
            out.append((c, gmean(rs), len(rs)))
        return out

    for ref in ("nopf", "srrip"):
        print(f"\nGeomean WS gain over {LABEL[ref]} (mixes complete):")
        for c, g, n in geo_row(ref):
            if c != ref and g is not None:
                print(f"  {LABEL[c]:13} {pct(g)}  ({n} mixes)")

    print("\nPer-core IPC change vs SRRIP (same mix), and useful prefetches per core")
    for m, tr in ms:
        if (m, "srrip") not in ipcs:
            continue
        print(f"{m}:")
        for i, t in enumerate(tr):
            row = [f"    core{i} {SHORT(t):10} srrip IPC {ipcs[(m, 'srrip')][i]:.4f}"]
            for c in ("mj", "util", "odmr", "mj_util"):
                if (m, c) in ipcs:
                    row.append(f"{LABEL[c]} {pct(ipcs[(m, c)][i] / ipcs[(m, 'srrip')][i])}")
            pfc = pf_cores(os.path.join(R, "srrip", m + ".txt")) or {}
            pfu = pf_cores(os.path.join(R, "util", m + ".txt")) or {}
            if i in pfc:
                row.append(f"useful srrip {pfc[i]['useful']}")
            if i in pfu:
                row.append(f"util {pfu[i]['useful']}")
            print("  ".join(row))


if __name__ == "__main__":
    main()

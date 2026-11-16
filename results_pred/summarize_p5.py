"""All-window results for the final predictor (BRRIP insertion, 16 shadow ways), the size sweep and degree 4.

usage: python3 -I summarize_p5.py
Reads results_pred/p5/<tag>/skip<K>/<trace>.txt (from run_p5.sh, queue p5_jobs.txt) and results_win for the
4,096-entry SRRIP / Mockingjay / oracle baselines. Prints whatever has finished; missing runs are skipped.
"""
import glob
import math
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P5 = f"{B}/results_pred/p5"
W = f"{B}/results_win"


def ipc(path):
    try:
        t = open(path).read()
    except OSError:
        return None
    if "LLC Triangel metadata utility" not in t:
        return None
    return float(re.findall(r"CPU 0 cumulative IPC: ([\d.]+)", t)[-1])


def geo(vals):
    return 100 * (math.exp(sum(math.log(v) for v in vals) / len(vals)) - 1) if vals else float("nan")


points = [l.split() for l in open(f"{W}/jobs.txt") if l.strip()]
short = lambda t: t.split(".")[1].split("_")[0].split("-")[0] if "mcf" not in t else "mcf-" + t.split("-")[-1].split(".")[0]
name = lambda t: t.split(".champsimtrace")[0]


def at(pol, size, t, k):
    n = name(t)
    if size == 256:
        return {"srrip": ipc(f"{W}/srrip/skip{k}/{n}.txt"), "mj": ipc(f"{W}/mockingjay/skip{k}/{n}.txt"),
                "oracle": ipc(f"{W}/oracle/skip{k}/{n}.txt"), "util": ipc(f"{P5}/util_s256/skip{k}/{n}.txt")}[pol]
    return ipc(f"{P5}/{pol}_s{size}/skip{k}/{n}.txt")


# 1. final predictor over every window at 4,096 entries
rows = [(t, k) for t, k in points if all(at(p, 256, t, k) for p in ("srrip", "mj", "oracle", "util"))]
print(f"1. Final predictor (BRRIP, 16 shadow ways) at 4,096 entries: {len(rows)} of {len(points)} points finished")
if rows:
    for pol in ("mj", "util", "oracle"):
        print(f"   {pol:7s} geomean {geo([at(pol, 256, t, k) / at('srrip', 256, t, k) for t, k in rows]):+.3f}%")
    for tr in sorted({name(t) for t, _ in rows}):
        rr = [(t, k) for t, k in rows if name(t) == tr]
        print(f"   {tr:24s} n={len(rr)} " + "  ".join(
            f"{pol} {geo([at(pol, 256, t, k) / at('srrip', 256, t, k) for t, k in rr]):+.2f}%" for pol in ("mj", "util", "oracle")))

# 2. size sweep on all windows of sphinx3, soplex, mcf-1644B
print("\n2. Size sweep (geomean IPC gain over SRRIP at the same size, over finished windows)")
SW = [t for t in dict.fromkeys(t for t, _ in points) if any(x in t for x in ("sphinx3", "soplex", "mcf_s-1644B"))]
for t in SW:
    ks = [k for tt, k in points if tt == t]
    print(f"  {name(t)}")
    for size, ent in ((128, 2048), (256, 4096), (512, 8192)):
        ok = [k for k in ks if all(at(p, size, t, k) for p in ("srrip", "mj", "oracle", "util"))]
        if ok:
            print(f"    {ent:5d} entries, {len(ok)} windows: " + "  ".join(
                f"{p} {geo([at(p, size, t, k) / at('srrip', size, t, k) for k in ok]):+.2f}%" for p in ("mj", "util", "oracle")))
    # half-size test: does a policy at 2,048 entries reach Mockingjay's IPC at 4,096 entries?
    ok = [k for k in ks if at("mj", 256, t, k) and all(at(p, 128, t, k) for p in ("util", "oracle"))]
    if ok:
        print(f"    half-size test ({len(ok)} windows): policy at 2,048 entries >= Mockingjay at 4,096 entries: " + ", ".join(
            f"{p} in {sum(at(p, 128, t, k) >= at('mj', 256, t, k) for k in ok)}" for p in ("util", "oracle")))

# 3. degree 4 over all windows of the six key traces
print("\n3. Degree 4 (chained), 4,096 entries: geomean IPC gain over degree-4 SRRIP, finished windows")
key = ("sphinx3", "soplex", "mcf_s-1644B", "omnetpp", "leslie3d", "mcf_s-665B")
for t in dict.fromkeys(t for t, _ in points):
    if not any(x in t for x in key):
        continue
    ok = [k for tt, k in points if tt == t and all(ipc(f"{P5}/deg4_{p}/skip{k}/{name(t)}.txt") for p in ("srrip", "mj", "util"))]
    if ok:
        g = lambda p: geo([ipc(f"{P5}/deg4_{p}/skip{k}/{name(t)}.txt") / ipc(f"{P5}/deg4_srrip/skip{k}/{name(t)}.txt") for k in ok])
        print(f"  {name(t):24s} {len(ok)} windows  mj {g('mj'):+.2f}%  util {g('util'):+.2f}%")

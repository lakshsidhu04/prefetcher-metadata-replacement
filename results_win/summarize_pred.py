"""util_sampled against SRRIP, Mockingjay and the oracle over all trace windows (4,096 entries).

usage: python3 -I summarize_pred.py
Reads results_win/{srrip,mockingjay,oracle,util_sampled_w16,util_sampled_w64}/skip<K>/<trace>.txt.
Gains are IPC over SRRIP at the same window; geomeans are over windows with all runs present.
"""
import glob
import math
import os
import re

R = os.path.dirname(os.path.abspath(__file__))
POL = ["mockingjay", "util_sampled_w16", "util_sampled_w64", "oracle"]


def ipc(path):
    try:
        t = open(path).read()
    except OSError:
        return None
    if "LLC Triangel metadata utility" not in t:
        return None
    return float(re.findall(r"CPU 0 cumulative IPC: ([\d.]+)", t)[-1])


rows = {}
for f in sorted(glob.glob(f"{R}/srrip/skip*/*.txt")):
    k = int(f.split("/")[-2][4:])
    n = os.path.basename(f)[:-4]
    base = ipc(f)
    if not base:
        continue
    rows[(n, k)] = {"srrip": base, **{p: ipc(f"{R}/{p}/skip{k}/{n}.txt") for p in POL}}


def geo(vals):
    return 100 * (math.exp(sum(math.log(v) for v in vals) / len(vals)) - 1) if vals else float("nan")


def report(title, pols, keys):
    print(title)
    g = {p: [rows[x][p] / rows[x]["srrip"] for x in keys] for p in pols}
    print(f"  points {len(keys)}: " + "  ".join(f"{p} {geo(g[p]):+.3f}%" for p in pols))
    return g


done16 = [x for x in rows if all(rows[x][p] for p in ("mockingjay", "util_sampled_w16", "oracle"))]
report("All points with util_sampled_w16:", ["mockingjay", "util_sampled_w16", "oracle"], done16)
active = [x for x in done16 if rows[x]["oracle"] / rows[x]["srrip"] > 1.001]
report("Points where the oracle gains more than 0.1%:", ["mockingjay", "util_sampled_w16", "oracle"], active)
mcf = [x for x in rows if "mcf" in x[0] and all(rows[x][p] for p in ("mockingjay", "util_sampled_w16", "util_sampled_w64", "oracle"))]
if mcf:
    report("mcf windows, 16 vs 64 shadow ways:", ["mockingjay", "util_sampled_w16", "util_sampled_w64", "oracle"], mcf)

print("\nPer trace (average IPC gain over SRRIP across windows; util_w16 share of oracle gain)")
print(f"{'trace':24s}{'win':>4s}{'MJ':>9s}{'util16':>9s}{'util64':>9s}{'oracle':>9s}{'util16/orc':>12s}")
for n in sorted({x[0] for x in done16}):
    ks = [x for x in done16 if x[0] == n]
    avg = lambda p: 100 * sum(rows[x][p] / rows[x]["srrip"] - 1 for x in ks) / len(ks) if all(rows[x][p] for x in ks) else float("nan")
    o, u = avg("oracle"), avg("util_sampled_w16")
    print(f"{n:24s}{len(ks):4d}{avg('mockingjay'):+9.2f}{u:+9.2f}{avg('util_sampled_w64'):+9.2f}{o:+9.2f}{(100 * u / o if o > 0.01 else float('nan')):11.0f}%")

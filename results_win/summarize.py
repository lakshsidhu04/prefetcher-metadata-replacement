"""Per trace window: no-prefetch, SRRIP, Mockingjay and oracle IPC (4,096 entries).

usage: python3 -I summarize.py
Reads results_win/{nopf,srrip,mockingjay,oracle}/skip<K>/<trace>.txt and
results_win/replay/skip<K>/<trace>.{srrip,oracle}.txt.
"""
import glob
import math
import os
import re

R = os.path.dirname(os.path.abspath(__file__))


def ipc(path):
    try:
        m = re.search(r"CPU 0 cumulative IPC: ([\d.]+)", open(path).read())
        return float(m.group(1)) if m else None
    except OSError:
        return None


def stats(path):
    try:
        t = open(path).read()
    except OSError:
        return None
    if "LLC Triangel metadata utility" not in t:
        return None
    g = lambda p: int(re.search(p, t).group(1))
    return {
        "ipc": float(re.search(r"CPU 0 cumulative IPC: ([\d.]+)", t).group(1)),
        "hits": g(r"METADATA_HITS: (\d+)"),
        "useful": g(r"USEFUL_PREFETCHES: (\d+)"),
    }


def replay_useful(path):
    try:
        m = re.search(r"USEFUL (\d+)", open(path).read())
        return int(m.group(1)) if m else None
    except OSError:
        return None


units = []
for f in sorted(glob.glob(f"{R}/nopf/skip*/*.txt")):
    k = int(f.split("/")[-2][4:])
    n = os.path.basename(f)[:-4]
    units.append((n, k))
units.sort(key=lambda u: (u[0], u[1]))

rows = []
for n, k in units:
    base = ipc(f"{R}/nopf/skip{k}/{n}.txt")
    s = stats(f"{R}/srrip/skip{k}/{n}.txt")
    m = stats(f"{R}/mockingjay/skip{k}/{n}.txt")
    o = stats(f"{R}/oracle/skip{k}/{n}.txt")
    if base is None or not (s and m and o):
        continue
    rows.append((n, k, base, s, m, o))

print(f"{'trace':22s} {'window':>6s} {'noPF':>7s} {'SRRIP':>7s} {'MJ':>7s} {'oracle':>7s} | {'MJ/SRRIP':>8s} {'orc/SRRIP':>9s} | {'useful MJ':>9s} {'useful orc':>10s} {'replay orc':>10s}")
gm = {"mj": [], "orc": [], "s": []}
for n, k, base, s, m, o in rows:
    ru = replay_useful(f"{R}/replay/skip{k}/{n}.oracle.txt")
    mj = 100 * (m["ipc"] / s["ipc"] - 1)
    orc = 100 * (o["ipc"] / s["ipc"] - 1)
    print(f"{n:22s} {k // 1000000:5d}M {base:7.4f} {s['ipc']:7.4f} {m['ipc']:7.4f} {o['ipc']:7.4f} | {mj:+7.2f}% {orc:+8.2f}% | {m['useful']:9d} {o['useful']:10d} {ru if ru is not None else '-':>10}")
    gm["mj"].append(m["ipc"] / s["ipc"])
    gm["orc"].append(o["ipc"] / s["ipc"])
    gm["s"].append(s["ipc"] / base)


def geo(v):
    return 100 * (math.exp(sum(math.log(x) for x in v) / len(v)) - 1) if v else float("nan")


print()
print(f"{len(rows)} (trace, window) points.")
print(f"geomean IPC gain over SRRIP:  Mockingjay {geo(gm['mj']):+.3f}%   oracle {geo(gm['orc']):+.3f}%")
print(f"geomean SRRIP gain over no prefetching: {geo(gm['s']):+.3f}%")
active = [(n, k, s, m, o) for n, k, b, s, m, o in rows if o["hits"] > 0 and o["useful"] > 1000]
print(f"{len(active)} points where the oracle makes >1000 useful prefetches:")
print(f"  geomean over those: Mockingjay {geo([m['ipc'] / s['ipc'] for _, _, s, m, o in active]):+.3f}%   oracle {geo([o['ipc'] / s['ipc'] for _, _, s, m, o in active]):+.3f}%")

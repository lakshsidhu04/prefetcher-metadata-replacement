"""IPC and useful prefetches for SRRIP vs the in-simulator oracle, by table size.

usage: python3 -I summarize.py
Reads results_inst/{srrip,oracle}/sets<N>/<trace>.txt (16 ways, so entries = 16 * N).
Also reports, per trace, the smallest oracle table that matches SRRIP's IPC at
the current 4,096 entries and at 8,192 entries.
"""
import glob
import os
import re

B = os.path.dirname(os.path.abspath(__file__))
SETS = (16, 32, 64, 128, 256, 512)


def parse(path):
    t = open(path).read()
    if "LLC Triangel metadata utility" not in t:
        return None
    g = lambda pat, cast=float: cast(re.search(pat, t).group(1))
    return {
        "ipc": g(r"CPU 0 cumulative IPC: ([\d.]+)"),
        "useful": g(r"USEFUL_PREFETCHES: (\d+)", int),
        "hits": g(r"METADATA_HITS: (\d+)", int),
        "ld_miss": g(r"LLC LOAD\s+ACCESS:\s+\d+\s+HIT:\s+\d+\s+MISS:\s+(\d+)", int),
    }


data = {}
for f in glob.glob(f"{B}/*/sets*/*.txt"):
    p = f.split("/")[-3]
    s = int(f.split("/")[-2][4:])
    t = os.path.basename(f)[:-4]
    r = parse(f)
    if r:
        data.setdefault(t, {})[(p, s)] = r

for t in sorted(data):
    d = data[t]
    print(t)
    print("  entries |   SRRIP IPC  useful   LLC load misses |  oracle IPC  useful   LLC load misses | IPC gain")
    for s in SETS:
        a, o = d.get(("srrip", s)), d.get(("oracle", s))
        if not a and not o:
            continue
        cell = lambda r: f"{r['ipc']:11.4f} {r['useful']:8d} {r['ld_miss']:10d}" if r else " " * 31
        gain = f"{100.0 * (o['ipc'] / a['ipc'] - 1):+7.2f}%" if a and o else ""
        print(f"  {s * 16:7d} | {cell(a)} | {cell(o)} | {gain}")
    base = d.get(("srrip", 256))
    big = d.get(("srrip", 512))
    for label, ref in (("4096-entry SRRIP", base), ("8192-entry SRRIP", big)):
        if not ref:
            continue
        ok = [s for s in SETS if ("oracle", s) in d and d[("oracle", s)]["ipc"] >= ref["ipc"]]
        if ok:
            m = min(ok)
            print(f"  smallest oracle table with IPC >= {label}: {m * 16} entries ({ref['ipc']:.4f})")
        else:
            print(f"  no oracle table size reaches the IPC of {label} ({ref['ipc']:.4f})")
    print()

"""Mockingjay with and without bypass, by table size and across windows.

usage: python3 -I summarize.py
Size sweep (skip 0): SRRIP and oracle from results_inst, Mockingjay variants from results_mj
(256 sets with bypass from results_win). All-window comparison at 4,096 entries from
results_win and results_mj/mj_nobypass/sets256.
"""
import glob
import math
import os
import re

M = os.path.dirname(os.path.abspath(__file__))
W = os.path.join(os.path.dirname(M), "results_win")
I = os.path.join(os.path.dirname(M), "results_inst")


def get(path):
    try:
        t = open(path).read()
    except OSError:
        return None
    if "LLC Triangel metadata utility" not in t:
        return None
    return {
        "ipc": float(re.search(r"CPU 0 cumulative IPC: ([\d.]+)", t).group(1)),
        "useful": int(re.search(r"USEFUL_PREFETCHES: (\d+)", t).group(1)),
        "bypass": int(re.search(r"METADATA_BYPASSES: (\d+)", t).group(1)),
    }


print("IPC by table size, skip 0 (gain over SRRIP at the same size)")
for n in ("482.sphinx3-1522B", "450.soplex-92B", "605.mcf_s-1644B"):
    print(n)
    print("  entries |   SRRIP |      MJ  (gain) |  MJ-nobypass (gain) |  oracle (gain)")
    for s in (16, 32, 64, 128, 256, 512):
        sr = get(f"{I}/srrip/sets{s}/{n}.txt")
        mj = get(f"{W}/mockingjay/skip0/{n}.txt") if s == 256 else get(f"{M}/mj/sets{s}/skip0/{n}.txt")
        nb = get(f"{M}/mj_nobypass/sets{s}/skip0/{n}.txt")
        orc = get(f"{I}/oracle/sets{s}/{n}.txt")
        if not sr:
            continue
        cell = lambda r: f"{r['ipc']:.4f} ({100 * (r['ipc'] / sr['ipc'] - 1):+5.2f}%)" if r else "        -        "
        print(f"  {s * 16:7d} | {sr['ipc']:.4f} | {cell(mj):>16s} | {cell(nb):>19s} | {cell(orc):>15s}")

print()
print("4,096 entries, all windows: IPC gain over SRRIP")
print(f"{'trace':22s} {'window':>6s} {'MJ':>8s} {'MJ-nobyp':>9s} {'oracle':>8s}  {'bypasses (MJ)':>13s}")
rows = []
for f in sorted(glob.glob(f"{W}/nopf/skip*/*.txt")):
    k = int(f.split("/")[-2][4:])
    n = os.path.basename(f)[:-4]
    sr = get(f"{W}/srrip/skip{k}/{n}.txt")
    mj = get(f"{W}/mockingjay/skip{k}/{n}.txt")
    nb = get(f"{M}/mj_nobypass/sets256/skip{k}/{n}.txt")
    orc = get(f"{W}/oracle/skip{k}/{n}.txt")
    if not (sr and mj and nb and orc):
        continue
    g = lambda r: 100 * (r["ipc"] / sr["ipc"] - 1)
    print(f"{n:22s} {k // 1000000:5d}M {g(mj):+7.2f}% {g(nb):+8.2f}% {g(orc):+7.2f}%  {mj['bypass']:13d}")
    rows.append((mj["ipc"] / sr["ipc"], nb["ipc"] / sr["ipc"], orc["ipc"] / sr["ipc"]))


def geo(v):
    return 100 * (math.exp(sum(math.log(x) for x in v) / len(v)) - 1) if v else float("nan")


print()
print(f"{len(rows)} points; geomean gain over SRRIP: MJ {geo([r[0] for r in rows]):+.3f}%  "
      f"MJ-nobypass {geo([r[1] for r in rows]):+.3f}%  oracle {geo([r[2] for r in rows]):+.3f}%")

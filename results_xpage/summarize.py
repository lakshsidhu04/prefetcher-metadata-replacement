"""Summarise SRRIP vs Mockingjay, same-page (old) vs cross-page (new) prefetching.

usage: python3 -I summarize.py
Reads results_mj_vs_srrip/{triangel_srrip,triangel} (old, same-page) and
results_xpage/{srrip,mockingjay} (new, cross-page); both are 20M warmup + 100M
simulated, ten traces.
"""
import glob
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OLD = {"srrip": f"{B}/results_mj_vs_srrip/triangel_srrip", "mockingjay": f"{B}/results_mj_vs_srrip/triangel"}
NEW = {p: f"{B}/results_xpage/{p}" for p in ("srrip", "mockingjay")}


def parse(path):
    t = open(path).read()
    g = lambda pat, cast=float: cast(re.search(pat, t).group(1))
    return {
        "ipc": g(r"CPU 0 cumulative IPC: ([\d.]+)"),
        "lookups": g(r"METADATA_LOOKUPS: (\d+)", int),
        "hits": g(r"METADATA_HITS: (\d+)", int),
        "issued": g(r"PREFETCHES_ISSUED: (\d+)", int),
        "useful": g(r"USEFUL_PREFETCHES: (\d+)", int),
        "pf_hit": g(r"LLC PREFETCH\s+ACCESS:\s+\d+\s+HIT:\s+(\d+)", int),
        "pf_miss": g(r"LLC PREFETCH\s+ACCESS:\s+\d+\s+HIT:\s+\d+\s+MISS:\s+(\d+)", int),
        "ld_miss": g(r"LLC LOAD\s+ACCESS:\s+\d+\s+HIT:\s+\d+\s+MISS:\s+(\d+)", int),
    }


def load(dirs):
    out = {}
    for p, d in dirs.items():
        for f in sorted(glob.glob(f"{d}/*.txt")):
            n = os.path.basename(f)[:-4].replace(".champsimtrace.xz", "")
            try:
                out.setdefault(n, {})[p] = parse(f)
            except AttributeError:
                pass
    return out


old, new = load(OLD), load(NEW)
traces = sorted(set(old) & set(new))
print(f"{'trace':22s} {'cfg':10s} {'issued':>9s} {'pfFetch':>8s} {'useful':>8s} {'useful/hit':>10s} {'IPC old':>8s} {'IPC new':>8s}")
pool = {p: dict(hits=0, issued=0, fetch=0, useful=0) for p in ("srrip", "mockingjay")}
speed = {}
for t in traces:
    for p in ("srrip", "mockingjay"):
        if p not in new[t] or p not in old[t]:
            continue
        n, o = new[t][p], old[t][p]
        upm = 100.0 * n["useful"] / n["hits"] if n["hits"] else 0.0
        print(f"{t:22s} {p:10s} {n['issued']:9d} {n['pf_miss']:8d} {n['useful']:8d} {upm:9.2f}% {o['ipc']:8.4f} {n['ipc']:8.4f}")
        for k, v in (("hits", n["hits"]), ("issued", n["issued"]), ("fetch", n["pf_miss"]), ("useful", n["useful"])):
            pool[p][k] += v
    if "srrip" in new[t] and "mockingjay" in new[t]:
        s, m = new[t]["srrip"]["ipc"], new[t]["mockingjay"]["ipc"]
        speed[t] = 100.0 * (m / s - 1)
print()
for p, v in pool.items():
    print(f"pooled {p:10s} hits {v['hits']:9d} issued {v['issued']:9d} fetches {v['fetch']:8d} useful {v['useful']:8d} "
          f"useful/hit {100.0 * v['useful'] / max(v['hits'], 1):.2f}%  useful/fetch {100.0 * v['useful'] / max(v['fetch'], 1):.1f}%")
print()
print("Mockingjay IPC vs SRRIP (cross-page build):")
for t, s in speed.items():
    print(f"  {t:22s} {s:+.3f}%")

"""How well the shadow's labels match the oracle's, and what the predictor's scores look like.

usage: python3 -I summarize_diag.py
Reads results_pred/diag/w<ways>/<trace>.txt (util_sampled, 4,096 entries, skip 0, TRIANGEL_DIAG=1)
and results_win/{srrip,oracle}/skip0 for the IPC reference.
"""
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRACES = ["437.leslie3d-273B", "620.omnetpp_s-874B", "605.mcf_s-1644B", "482.sphinx3-1522B", "450.soplex-92B"]


def ipc(path):
    try:
        t = open(path).read()
    except OSError:
        return None
    if "LLC Triangel metadata utility" not in t:
        return None
    return float(re.findall(r"CPU 0 cumulative IPC: ([\d.]+)", t)[-1])


for tr in TRACES:
    base = ipc(f"{B}/results_win/srrip/skip0/{tr}.txt")
    orc = ipc(f"{B}/results_win/oracle/skip0/{tr}.txt")
    print(f"{tr}   (oracle gain {100 * (orc / base - 1):+.2f}%)" if base and orc else tr)
    for w in (16, 64, 256):
        p = f"{B}/results_pred/diag/w{w}/{tr}.txt"
        i = ipc(p)
        if not i:
            print(f"  {w:3d} ways: missing")
            continue
        t = open(p).read()
        c = [int(x) for x in re.search(r"shadow_useful&oracle_useful (\d+) shadow_useful&oracle_not (\d+) shadow_not&oracle_useful (\d+) shadow_not&oracle_not (\d+)", t).groups()]
        tp, fp, fn, tn = c
        n = sum(c) or 1
        sig = re.search(r"PRED_SIGNATURES_TRAINED: (\d+) bands:(.*)", t)
        hits = int(re.search(r"METADATA_HITS: (\d+)", t).group(1))
        useful = int(re.search(r"USEFUL_PREFETCHES: (\d+)", t).group(1))
        print(f"  {w:3d} ways: gain {100 * (i / base - 1):+6.2f}%  hits {hits:8d} useful {useful:7d} | shadow resolved {n:8d}: "
              f"shadow-useful {100 * (tp + fp) / n:4.1f}%  oracle-useful {100 * (tp + fn) / n:4.1f}%  agree {100 * (tp + tn) / n:4.1f}% | "
              f"sigs {sig.group(1)} bands{sig.group(2)}")

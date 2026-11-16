"""IPC gain over SRRIP for the shadow/insertion variants (util_sampled, 4,096 entries, skip 0).

usage: python3 -I summarize_exp.py
Reads results_pred/exp/<tag>/<trace>.txt, plus the baseline util_sampled runs in
results_pred/diag (16/64/256 ways, stride 8) and results_win/{srrip,mockingjay,oracle}/skip0.
Shadow cost is entries in the shadow as a share of the 4,096-entry table.
"""
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRACES = ["437.leslie3d-273B", "620.omnetpp_s-874B", "605.mcf_s-1644B", "482.sphinx3-1522B", "450.soplex-92B"]
# (label, path template, shadow entries)
CONFIGS = [
    ("MJ", "{B}/results_win/mockingjay/skip0/{t}.txt", None),
    ("w16", "{B}/results_pred/diag/w16/{t}.txt", 32 * 16),
    ("w64", "{B}/results_pred/diag/w64/{t}.txt", 32 * 64),
    ("w256", "{B}/results_pred/diag/w256/{t}.txt", 32 * 256),
    ("brrip w16", "{B}/results_pred/exp/brrip_w16/{t}.txt", 32 * 16),
    ("brrip w64", "{B}/results_pred/exp/brrip_w64/{t}.txt", 32 * 64),
    ("w256 s32", "{B}/results_pred/exp/w256_s32/{t}.txt", 8 * 256),
    ("w256 s64", "{B}/results_pred/exp/w256_s64/{t}.txt", 4 * 256),
    ("dual", "{B}/results_pred/exp/dual/{t}.txt", 32 * 16 + 4 * 256),
    ("oracle", "{B}/results_win/oracle/skip0/{t}.txt", None),
]


def ipc(path):
    try:
        t = open(path).read()
    except OSError:
        return None
    if "LLC Triangel metadata utility" not in t:
        return None
    return float(re.findall(r"CPU 0 cumulative IPC: ([\d.]+)", t)[-1])


print(f"{'config':11s}{'cost':>6s}" + "".join(f"{t.split('-')[0][-12:]:>14s}" for t in TRACES))
base = {t: ipc(f"{B}/results_win/srrip/skip0/{t}.txt") for t in TRACES}
for label, tpl, ents in CONFIGS:
    cost = f"{100 * ents / 4096:.0f}%" if ents else ""
    cells = []
    for t in TRACES:
        i = ipc(tpl.format(B=B, t=t))
        cells.append(f"{100 * (i / base[t] - 1):+13.2f}%" if i and base[t] else f"{'n/a':>14s}")
    print(f"{label:11s}{cost:>6s}" + "".join(cells))

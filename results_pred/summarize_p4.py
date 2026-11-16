"""Phase 4: table-size sweep and the degree-4 (Triage-style chained) prefetcher.

usage: python3 -I summarize_p4.py
Sweep: entries 256..8,192 (1/16x..2x of 4,096), skip 0, SRRIP / Mockingjay / util_sampled (BRRIP insertion,
16 shadow ways) / oracle. "Matches" = smallest size at which a policy's IPC reaches Mockingjay's IPC at
4,096 entries, linearly interpolated in log2(entries) between the two sizes that bracket it.
Degree 4: SRRIP, Mockingjay and util_sampled at 4,096 entries with TRIANGEL_DEGREE=4.
"""
import math
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SETS = [16, 32, 64, 128, 256, 512]
SWEEP_TRACES = ["482.sphinx3-1522B", "450.soplex-92B", "605.mcf_s-1644B"]
ALL = ["482.sphinx3-1522B", "450.soplex-92B", "605.mcf_s-1644B", "620.omnetpp_s-874B", "437.leslie3d-273B", "605.mcf_s-665B"]


def ipc(path):
    try:
        t = open(path).read()
    except OSError:
        return None
    if "LLC Triangel metadata utility" not in t:
        return None
    return float(re.findall(r"CPU 0 cumulative IPC: ([\d.]+)", t)[-1])


def get(pol, s, t):
    if pol == "srrip":
        return ipc(f"{B}/results_inst/srrip/sets{s}/{t}.txt")
    if pol == "oracle":
        return ipc(f"{B}/results_inst/oracle/sets{s}/{t}.txt")
    if pol == "mj":
        return ipc(f"{B}/results_mj/mj/sets{s}/skip0/{t}.txt") or (ipc(f"{B}/results_win/mockingjay/skip0/{t}.txt") if s == 256 else None)
    if pol == "util":
        return ipc(f"{B}/results_pred/exp/brrip_w16/{t}.txt") if s == 256 else ipc(f"{B}/results_pred/p4/util_s{s}/{t}.txt")


def matches(curve, target):
    """Smallest entries (interpolated) at which curve {sets: ipc} reaches target; None if never."""
    pts = [(s * 16, curve[s]) for s in SETS if curve.get(s)]
    for (e0, i0), (e1, i1) in zip(pts, pts[1:]):
        if i0 >= target:
            return float(e0)
        if i1 >= target:
            f = (target - i0) / (i1 - i0)
            return 2 ** (math.log2(e0) + f * (math.log2(e1) - math.log2(e0)))
    return float(pts[0][0]) if pts and pts[0][1] >= target else None


for t in SWEEP_TRACES:
    print(t)
    print("  entries |  SRRIP IPC | MJ gain  util gain  oracle gain  (over SRRIP at the same size)")
    curves = {p: {s: get(p, s, t) for s in SETS} for p in ("srrip", "mj", "util", "oracle")}
    for s in SETS:
        base = curves["srrip"][s]
        g = lambda p: f"{100 * (curves[p][s] / base - 1):+8.2f}%" if curves[p][s] and base else "     n/a "
        print(f"  {s * 16:7d} | {base or 0:10.4f} | {g('mj')} {g('util')}  {g('oracle')}")
    ref = curves["mj"][256]
    if ref:
        m = {p: matches(curves[p], ref) for p in ("util", "oracle")}
        fmt = lambda v: f"{v:,.0f} entries ({v / 4096:.2f}x)" if v else "not reached in 256..8,192"
        print(f"  to match Mockingjay at 4,096 (IPC {ref:.4f}): util_sampled {fmt(m['util'])}; oracle {fmt(m['oracle'])}")

print("\nDegree 4 (chained), 4,096 entries, skip 0: IPC gain over SRRIP with the same degree")
print(f"{'trace':22s}{'deg4 vs deg1 SRRIP':>20s}{'MJ':>9s}{'util':>9s}")
reg = ipc(f"{B}/results_pred/p4/reg_deg1_srrip/482.sphinx3-1522B.txt")
ref = ipc(f"{B}/results_win/srrip/skip0/482.sphinx3-1522B.txt")
if reg and ref:
    print(f"(regression: degree-1 SRRIP sphinx3 {reg} vs saved {ref}: {'identical' if abs(reg - ref) < 1e-9 else 'DIFFERENT'})")
for t in ALL:
    s4 = ipc(f"{B}/results_pred/p4/deg4_srrip/{t}.txt")
    s1 = ipc(f"{B}/results_win/srrip/skip0/{t}.txt") if t != "482.sphinx3-1522B" else ref
    row = lambda p: ipc(f"{B}/results_pred/p4/deg4_{p}/{t}.txt")
    cell = lambda x: f"{100 * (x / s4 - 1):+9.2f}%"[1:] if x and s4 else f"{'n/a':>9s}"
    print(f"{t:22s}{(f'{100 * (s4 / s1 - 1):+.2f}%' if s4 and s1 else 'n/a'):>20s}{cell(row('mj')):>9s}{cell(row('util')):>9s}")

"""Shadow-size and table-size sweeps for util_sampled (skip 0).

usage: python3 -I summarize_sweep.py
Shadow sweep: 4,096 entries, shadow ways per sampled set 8/16/32 (this sweep) and 64 (results_pred/util_sampled).
Table sweep: entries 1,024/2,048/4,096/8,192 at 16 shadow ways, against SRRIP and the oracle
(results_inst) and Mockingjay (results_mj). Shadow storage is entries in the shadow as a share of
the table: (sets/8 * ways) / (16 * sets) = ways / 128.
"""
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRACES = ["482.sphinx3-1522B", "450.soplex-92B", "605.mcf_s-1644B"]


def ipc(path):
    try:
        t = open(path).read()
    except OSError:
        return None
    if "LLC Triangel metadata utility" not in t:
        return None
    return float(re.findall(r"CPU 0 cumulative IPC: ([\d.]+)", t)[-1])


def path(kind, sets, tr, ways=None):
    return {
        "srrip": f"{B}/results_inst/srrip/sets{sets}/{tr}.txt",
        "oracle": f"{B}/results_inst/oracle/sets{sets}/{tr}.txt",
        "mj": f"{B}/results_mj/mj/sets{sets}/skip0/{tr}.txt",
        "us": (f"{B}/results_pred/util_sampled/sets{sets}/skip0/{tr}.txt" if ways == 64
               else f"{B}/results_pred/sweep/util_sampled/w{ways}/sets{sets}/skip0/{tr}.txt"),
    }[kind]


def gain(x, base):
    return f"{100 * (x / base - 1):+6.2f}%" if x and base else "   n/a "


print("Shadow size sweep, 4,096 entries: IPC gain over SRRIP (shadow ways / share of table)")
print(f"{'trace':20s}" + "".join(f"{w:>3d}w/{w / 128:>4.0%}   " for w in (8, 16, 32, 64)) + "   MJ     oracle")
for tr in TRACES:
    base = ipc(path("srrip", 256, tr))
    cells = "".join(f"{gain(ipc(path('us', 256, tr, w)), base)}      " for w in (8, 16, 32, 64))
    print(f"{tr:20s}{cells}{gain(ipc(path('mj', 256, tr)), base)} {gain(ipc(path('oracle', 256, tr)), base)}")

print("\nTable size sweep, 16 shadow ways: IPC gain over SRRIP at the same table size")
for tr in TRACES:
    print(tr)
    print("  entries | util_sampled  Mockingjay  oracle | util_sampled IPC")
    for sets in (64, 128, 256, 512):
        base = ipc(path("srrip", sets, tr))
        us = ipc(path("us", sets, tr, 16))
        print(f"  {sets * 16:7d} | {gain(us, base):>12s}  {gain(ipc(path('mj', sets, tr)), base):>10s}  {gain(ipc(path('oracle', sets, tr)), base):>7s} | {us if us else 'n/a'}")

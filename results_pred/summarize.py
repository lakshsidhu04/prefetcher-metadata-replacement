"""IPC gain over SRRIP for the utility predictor, Mockingjay and the oracle (skip 0).

usage: python3 -I summarize.py
Reads results_pred/<policy>/sets<N>/skip0/<trace>.txt plus the earlier srrip/oracle runs
in results_inst/ and Mockingjay in results_mj/. Gate C reference: share of the oracle gain recovered.
"""
import os
import re

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRACES = ["482.sphinx3-1522B", "450.soplex-92B", "605.mcf_s-1644B"]
SETS = 256
SRC = {
    "srrip": f"{B}/results_inst/srrip/sets{SETS}/{{t}}.txt",
    "mj": f"{B}/results_mj/mj/sets{SETS}/skip0/{{t}}.txt",
    "oracle": f"{B}/results_inst/oracle/sets{SETS}/{{t}}.txt",
    "util": f"{B}/results_pred/util/sets{SETS}/skip0/{{t}}.txt",
    "util_nobypass": f"{B}/results_pred/util_nobypass/sets{SETS}/skip0/{{t}}.txt",
    "util_sampled": f"{B}/results_pred/util_sampled/sets{SETS}/skip0/{{t}}.txt",
    "util_sampled_nobypass": f"{B}/results_pred/util_sampled_nobypass/sets{SETS}/skip0/{{t}}.txt",
    "util_oracle": f"{B}/results_pred/util_oracle/sets{SETS}/skip0/{{t}}.txt",
    "srrip_rerun": f"{B}/results_pred/srrip/sets{SETS}/skip0/{{t}}.txt",
}


def parse(path):
    if not os.path.exists(path):
        return None
    t = open(path).read()
    if "LLC Triangel metadata utility" not in t:
        return None
    g = lambda pat: re.findall(pat, t)
    ipc = float(g(r"CPU 0 cumulative IPC: ([\d.]+)")[-1])
    num = lambda k: int(re.search(k + r": (\d+)", t).group(1))
    return {"ipc": ipc, "useful": num("USEFUL_PREFETCHES"), "issued": num("PREFETCHES_ISSUED"),
            "redundant": num("PREFETCH_REDUNDANT") if "PREFETCH_REDUNDANT" in t else -1,
            "bypass": num("METADATA_BYPASSES")}


for tr in TRACES:
    r = {k: parse(v.format(t=tr)) for k, v in SRC.items()}
    base = r["srrip"]
    print(tr)
    if r["srrip_rerun"] and base:
        same = abs(r["srrip_rerun"]["ipc"] - base["ipc"]) < 1e-9
        print(f"  regression: rebuilt srrip IPC {r['srrip_rerun']['ipc']} vs saved {base['ipc']} -> {'identical' if same else 'DIFFERENT'}")
    if not base:
        continue
    og = r["oracle"]["ipc"] / base["ipc"] - 1 if r["oracle"] else None
    for k in ("srrip", "mj", "util", "util_nobypass", "util_sampled", "util_sampled_nobypass", "util_oracle", "oracle"):
        x = r[k]
        if not x:
            print(f"  {k:21s} missing")
            continue
        g = 100 * (x["ipc"] / base["ipc"] - 1)
        share = f"{(x['ipc'] / base['ipc'] - 1) / og * 100:5.0f}% of oracle gain" if og else ""
        print(f"  {k:21s} IPC {x['ipc']:.4f} {g:+6.2f}%  useful {x['useful']:7d} issued {x['issued']:8d} redundant {x['redundant']:8d} bypass {x['bypass']:7d} {share}")

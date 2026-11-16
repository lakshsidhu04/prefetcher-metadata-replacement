"""Writes results_prof/jobs_final.txt: the queue that was actually run (the larger plan in gen_jobs.py was cut).

usage: python3 -I gen_jobs_final.py
Why: the machine (an M1 laptop) sustained only about 0.5 simulations per minute with 7 in parallel, so the 206 jobs of
gen_jobs.py would have taken 6-8 hours. Only its first 14 jobs ran (the skip-0 profiling runs plus a few skip-300M ones).
This queue keeps what answers the open questions, in priority order:
  P1  table sizes above the earlier sweep (16K and 64K entries) on the three traces where a large table helps most
  P2  the Prophet-style policy (profile of the same window) at 4,096 entries on five traces and at 16K / 64K on three
  P3  a minimal staleness check: window 300M of sphinx3 and soplex, own-window profile versus the window-0 profile
Dropped from the original plan: all-window prof runs, window-0-profile runs on all later windows, ELACC sensitivity,
the size sweep on omnetpp and mcf-1644B, and the remaining profiling runs.
Fields: <outdir> <policy> <sets> <degree> <shadow_ways> <insert> <profile> <elacc> <trace> <skip>
"""
import os

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = {"sphinx3": "482.sphinx3-1522B.champsimtrace.xz", "soplex": "450.soplex-92B.champsimtrace.xz",
     "leslie3d": "437.leslie3d-273B.champsimtrace.xz", "mcf": "605.mcf_s-1644B.champsimtrace.xz",
     "omnetpp": "620.omnetpp_s-874B.champsimtrace.xz"}
jobs = []
for sets in (1024, 4096):
    for tr in ("sphinx3", "soplex", "leslie3d"):
        for tag, pol, ins in (("srrip", "srrip", "srrip"), ("mj", "mj", "srrip"), ("util", "util_sampled", "brrip"), ("oracle", "oracle", "srrip")):
            jobs.append(f"sweep_{tag}_s{sets} {pol} {sets} 1 16 {ins} none - {T[tr]} 0")
for tr in ("sphinx3", "soplex", "leslie3d", "mcf", "omnetpp"):
    jobs.append(f"self prof 256 1 16 srrip self - {T[tr]} 0")
for sets in (1024, 4096):
    for tr in ("sphinx3", "soplex", "leslie3d"):
        jobs.append(f"sweep_prof_s{sets} prof {sets} 1 16 srrip self - {T[tr]} 0")
for tr in ("sphinx3", "soplex"):
    jobs.append(f"self prof 256 1 16 srrip self - {T[tr]} 300000000")
    jobs.append(f"cross prof 256 1 16 srrip w0 - {T[tr]} 300000000")
open(f"{B}/results_prof/jobs_final.txt", "w").write("\n".join(jobs) + "\n")
print(len(jobs), "jobs")

# P4 (jobs_extra.txt, chained after the queue above): robustness checks added once the first prof results showed that the Prophet-style
# policy wins on mcf-1644B (+1.8% at 4K entries) and leslie3d, where the online predictor does not: the insertion threshold EL_ACC
# (assumed 1%; the paper gives no value) and profile staleness on leslie3d (window 300M, own profile versus the window-0 profile).
# An earlier P4 (an omnetpp 64K-entry point) was replaced by this before it ran.
extra = []
for el in ("0.001", "0.1", "0.25"):
    for tr in ("mcf", "leslie3d"):
        extra.append(f"elacc_{el} prof 256 1 16 srrip self {el} {T[tr]} 0")
extra.append(f"self prof 256 1 16 srrip self - {T['leslie3d']} 300000000")
extra.append(f"cross prof 256 1 16 srrip w0 - {T['leslie3d']} 300000000")
open(f"{B}/results_prof/jobs_extra.txt", "w").write("\n".join(extra) + "\n")
print(len(extra), "extra jobs")

# P5 (jobs_32k.txt, added while the queue was running): sphinx3 at 32K entries, so the cliff between SRRIP's 16K (+0.3% over no
# prefetching) and 64K (+57.9%) can be bracketed and the storage saved by the other policies quantified on the one trace where it resolves.
open(f"{B}/results_prof/jobs_32k.txt", "w").write("".join(
    f"sweep_{tag}_s2048 {pol} 2048 1 16 {ins} none - {T['sphinx3']} 0\n"
    for tag, pol, ins in (("srrip", "srrip", "srrip"), ("mj", "mj", "srrip"), ("util", "util_sampled", "brrip"), ("oracle", "oracle", "srrip"))))

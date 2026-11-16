"""SUPERSEDED PLAN (cut after its first 14 jobs; see gen_jobs_final.py for the queue that ran).

Writes results_prof/jobs.txt, the queue for run.sh (one job per line, in dispatch order).

usage: python3 -I gen_jobs.py
Fields: <outdir> <policy> <sets> <degree> <shadow_ways> <insert> <profile> <elacc> <trace> <skip>
Blocks, in order, so that every profile exists before a prof run needs it:
  1. profile        SRRIP with 16,384 sets x 16 ways (262,144 entries = 1 MB of 4-byte entries) on all 42 trace-window points
  2. sweep          table sizes above the 8,192 entries of results_pred/p5 (1,024 / 2,048 / 4,096 sets = 16K / 32K / 64K entries),
                    five traces, window 0, SRRIP / Mockingjay / predictor / oracle
  3. self           Prophet-style prof policy, profile from the same window, 4,096 entries, all 42 points
  4. cross          prof policy, profile from window 0 of the same trace, windows 1-4 of the traces that have them
  5. elacc          sensitivity of the insertion threshold on three traces, window 0
Queue 2 (jobs2.txt, run after queue 1):
  6. sweep_prof     prof policy (same-window profile) at the larger sizes on the five sweep traces, and at 2K / 8K entries on the
                    three traces swept in results_pred/p5, so prof can be placed on the same size curves as the other policies
"""
import os

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
points = [l.split() for l in open(f"{B}/results_win/jobs.txt") if l.strip()]
jobs = []

for t, k in points:
    jobs.append(f"profile srrip 16384 1 16 srrip out - {t} {k}")

SWEEP = ["482.sphinx3-1522B", "450.soplex-92B", "605.mcf_s-1644B", "437.leslie3d-273B", "620.omnetpp_s-874B"]
SWEEP = [t for t, k in points if k == "0" and t.split(".champsimtrace")[0] in SWEEP]
for sets in (1024, 2048, 4096):
    for t in SWEEP:
        for tag, pol, ins in (("srrip", "srrip", "srrip"), ("mj", "mj", "srrip"), ("util", "util_sampled", "brrip"), ("oracle", "oracle", "srrip")):
            jobs.append(f"sweep_{tag}_s{sets} {pol} {sets} 1 16 {ins} none - {t} 0")

for t, k in points:
    jobs.append(f"self prof 256 1 16 srrip self - {t} {k}")
for t, k in points:
    if k != "0":
        jobs.append(f"cross prof 256 1 16 srrip w0 - {t} {k}")

TRIO = [t for t in SWEEP if any(x in t for x in ("sphinx3", "soplex", "mcf_s-1644B"))]
for el in ("0.001", "0.1", "0.25"):
    for t in TRIO:
        jobs.append(f"elacc_{el} prof 256 1 16 srrip self {el} {t} 0")

with open(f"{B}/results_prof/jobs.txt", "w") as f:
    f.write("\n".join(jobs) + "\n")
print(len(jobs), "jobs in queue 1")

jobs2 = []
for sets in (1024, 2048, 4096):
    for t in SWEEP:
        jobs2.append(f"sweep_prof_s{sets} prof {sets} 1 16 srrip self - {t} 0")
for sets in (128, 512):
    for t in TRIO:
        jobs2.append(f"sweep_prof_s{sets} prof {sets} 1 16 srrip self - {t} 0")
with open(f"{B}/results_prof/jobs2.txt", "w") as f:
    f.write("\n".join(jobs2) + "\n")
print(len(jobs2), "jobs in queue 2")

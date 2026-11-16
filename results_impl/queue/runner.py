#!/usr/bin/env python3
"""File-backed job queue for the 2026-11-13 implementation runs.

jobs.txt     one job per line: PRIORITY<TAB>JOB_ID<TAB>shell command   (lower priority runs first,
             then file order). Append-only: to re-run a job, append it under a NEW id.
cancel.txt   job ids to cancel (a running job is killed, a pending one is skipped).
slots        number of concurrent jobs (re-read every loop; default 7).
STOP         if present: launch nothing new, exit when running jobs finish.
started.txt  "id<TAB>time" per launched job;  finished.txt  "id<TAB>exit<TAB>seconds<TAB>time".
logs/<id>.log  stdout+stderr of each job's command (the simulator output goes where the command says).
"""
import os
import signal
import subprocess
import time

Q = os.path.dirname(os.path.abspath(__file__))
JOBS, CANCEL, SLOTS, STOP = (os.path.join(Q, n) for n in ("jobs.txt", "cancel.txt", "slots", "STOP"))
STARTED, FINISHED, LOGD = (os.path.join(Q, n) for n in ("started.txt", "finished.txt", "logs"))
os.makedirs(LOGD, exist_ok=True)


def lines(path):
    try:
        with open(path) as f:
            return [l.rstrip("\n") for l in f]
    except FileNotFoundError:
        return []


def append(path, text):
    with open(path, "a") as f:
        f.write(text + "\n")


started = {l.split("\t")[0] for l in lines(STARTED) if l.strip()}
running = {}  # id -> (Popen, start time)

while True:
    cancel = {l.strip() for l in lines(CANCEL) if l.strip()}
    for jid, (p, t0) in list(running.items()):
        rc = p.poll()
        if rc is not None:
            append(FINISHED, f"{jid}\t{rc}\t{int(time.time() - t0)}\t{time.strftime('%H:%M:%S')}")
            del running[jid]
        elif jid in cancel:
            try:
                os.killpg(p.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
    if os.path.exists(STOP):
        if not running:
            break
        time.sleep(5)
        continue
    try:
        slots = int(open(SLOTS).read().strip())
    except (OSError, ValueError):
        slots = 7
    pending = []
    for i, l in enumerate(lines(JOBS)):
        if not l.strip() or l.startswith("#"):
            continue
        parts = l.split("\t", 2)
        if len(parts) < 3:
            continue
        prio, jid, cmd = parts
        if jid in started or jid in cancel:
            continue
        try:
            pr = float(prio)
        except ValueError:
            pr = 9.0
        pending.append((pr, i, jid, cmd))
    pending.sort()
    while len(running) < slots and pending:
        _, _, jid, cmd = pending.pop(0)
        lf = open(os.path.join(LOGD, jid + ".log"), "w")
        p = subprocess.Popen(["/bin/bash", "-c", cmd], stdout=lf, stderr=subprocess.STDOUT, start_new_session=True)
        running[jid] = (p, time.time())
        started.add(jid)
        append(STARTED, f"{jid}\t{time.strftime('%H:%M:%S')}")
    time.sleep(5)

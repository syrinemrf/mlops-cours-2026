"""Exécute les lots de jobs2.txt dont la sortie n'existe pas encore, P à la fois, sans en lancer
après T secondes."""

import os
import subprocess
import sys
import time

P, T = int(sys.argv[1]), float(sys.argv[2])
env = dict(os.environ, XP_IBM="C:/XP-Cube/data/WA_Fn-UseC_-HR-Employee-Attrition.csv")


def target(job):
    a = job.split()
    kv = {a[i]: a[i + 1] for i in range(2 if a[0] == "sims.py" else 1, len(a) - 1, 2)}
    if a[0] == "sims.py":
        return (
            f"out/{a[1]}_{kv['--data']}-{kv['--world']}_{int(kv['--start']):05d}_{kv['--reps']}.csv"
        )
    pi, start = float(kv["--pi"]), int(kv["--start"])
    tail = f"_pi{pi:g}_{start:05d}_{kv['--reps']}.csv"
    return f"out/D_{kv['--data']}-{kv['--world']}-{kv['--traj']}" + tail


with open("jobs2.txt") as fh:
    lines = [j.strip() for j in fh if j.strip()]
jobs = [j for j in lines if not os.path.exists(target(j))]
print("restants", len(jobs), flush=True)
t0, run = time.time(), []
while jobs or run:
    run = [p for p in run if p.poll() is None]
    while jobs and len(run) < P and time.time() - t0 < T:
        j = jobs.pop(0)
        run.append(
            subprocess.Popen(
                [sys.executable, "-u"] + j.split(),
                env=env,
                stdout=open("logs/run2.log", "a"),  # noqa: SIM115 (fermé à la fin du processus)
                stderr=subprocess.STDOUT,
            )
        )
    if time.time() - t0 >= T and not run:
        break
    if time.time() - t0 >= T:
        jobs = []
    time.sleep(2)
print("fini en", round(time.time() - t0), "s ; ok", flush=True)

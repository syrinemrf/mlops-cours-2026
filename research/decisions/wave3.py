"""Vagues pour la politique exploratoire P1_ct : P processus à la fois, rien lancé après T s."""

import os
import subprocess
import sys
import time

P, T = int(sys.argv[1]), float(sys.argv[2])
jobs = []
for w in ["lr", "gbm"]:
    for traj in ["D0", "D1", "D2", "D3"]:
        for pi in ["0", "0.2"]:
            for start in [0, 100, 200]:
                out = f"out/Dct_ibm-{w}-{traj}_pi{float(pi):g}_{start:05d}_100.csv"
                if not os.path.exists(out):
                    jobs.append(
                        [
                            "loop.py",
                            "--extra",
                            "--data",
                            "ibm",
                            "--world",
                            w,
                            "--traj",
                            traj,
                            "--pi",
                            pi,
                            "--reps",
                            "100",
                            "--start",
                            str(start),
                            "--out",
                            "out",
                        ]
                    )
print("restants", len(jobs), flush=True)
t0, run = time.time(), []
os.makedirs("logs", exist_ok=True)
with open("logs/run3.log", "a") as log:
    while jobs or run:
        run = [p for p in run if p.poll() is None]
        while jobs and len(run) < P and time.time() - t0 < T:
            run.append(
                subprocess.Popen(
                    [sys.executable, "-u", *jobs.pop(0)], stdout=log, stderr=subprocess.STDOUT
                )
            )
        if not run:
            break
        time.sleep(2)
print("ok", len(jobs), "restants", f"{time.time() - t0:.0f}s", flush=True)

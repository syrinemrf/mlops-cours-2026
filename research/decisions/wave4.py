"""Étape 2 : lance les calculs manquants, P processus à la fois (reprise possible)."""

import os
import subprocess
import sys
import time

P = int(sys.argv[1])
OUT = "out2"
jobs = []
for ds in ["bank", "taiwan", "adult"]:
    for start in [0, 250]:
        jobs.append(
            (
                f"R_{ds}-real_{start:05d}_250.csv",
                ["simsR.py", "--data", ds, "--reps", "250", "--start", str(start)],
            )
        )
for w in ["lr", "gbm"]:
    for start in [0, 500]:
        jobs.append(
            (
                f"A_ibm-{w}_{start:05d}_500.csv",
                [
                    "sims.py",
                    "A",
                    "--data",
                    "ibm",
                    "--world",
                    w,
                    "--reps",
                    "500",
                    "--start",
                    str(start),
                ],
            )
        )
for pi, starts in [("0.2", [0, 100, 200]), ("0", [0])]:
    for w in ["lr", "gbm"]:
        for traj in ["D0", "D1", "D2", "D3"]:
            for start in starts:
                jobs.append(
                    (
                        f"D2_ibm-{w}-{traj}_pi{float(pi):g}_{start:05d}_100.csv",
                        [
                            "loop2.py",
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
                        ],
                    )
                )
for ds in ["bank", "taiwan", "adult"]:
    for traj in ["D0", "D1", "D2", "D3"]:
        jobs.append(
            (
                f"D2_{ds}-gbm-{traj}_pi0.2_00000_100.csv",
                [
                    "loop2.py",
                    "--data",
                    ds,
                    "--world",
                    "gbm",
                    "--traj",
                    traj,
                    "--pi",
                    "0.2",
                    "--reps",
                    "100",
                    "--start",
                    "0",
                ],
            )
        )
jobs = [j for f, j in jobs if not os.path.exists(os.path.join(OUT, f))]
print("restants", len(jobs), flush=True)
t0, run = time.time(), []
os.makedirs("logs", exist_ok=True)
os.makedirs(OUT, exist_ok=True)
with open("logs/run4.log", "a") as log:
    while jobs or run:
        run = [p for p in run if p.poll() is None]
        while jobs and len(run) < P:
            run.append(
                subprocess.Popen(
                    [sys.executable, "-u", *jobs.pop(0), "--out", OUT],
                    stdout=log,
                    stderr=subprocess.STDOUT,
                )
            )
        time.sleep(2)
print("fini", f"{time.time() - t0:.0f}s", flush=True)

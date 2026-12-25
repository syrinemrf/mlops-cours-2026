"""Étape 2, étude C2 (exploratoire) : même plan que abtest.py, avec en plus les coups d'œil
quotidiens qui ne commencent qu'au jour 14 (durée minimale du plan) et la puissance du test à
horizon fixe à la taille planifiée exacte.

  python abtest2.py --out out2
"""

import argparse
import math
import os
from statistics import NormalDist

import numpy as np
import pandas as pd
from abtest import ALPHA, C_A, MDE, MIN_DAYS, sample_size

REPS = 20000


def simulate(c_b, per_day, n_arm, rng):
    days = max(MIN_DAYS, math.ceil(n_arm / per_day))
    za = NormalDist().inv_cdf(1 - ALPHA / 2)
    a = rng.binomial(per_day, C_A, size=(REPS, days)).cumsum(1)
    b = rng.binomial(per_day, c_b, size=(REPS, days)).cumsum(1)
    n = per_day * np.arange(1, days + 1)
    pool = (a + b) / (2 * n)
    var = np.clip(pool * (1 - pool), 1e-9, None)
    z = np.abs((b - a) / n / np.sqrt(2 * var / n))
    return {
        "days": days,
        "n_arm_final": int(n[-1]),
        "fixed": (z[:, -1] > za).mean(),
        "peek_day1": (z > za).any(1).mean(),
        "peek_day14": (z[:, MIN_DAYS - 1 :] > za).any(1).mean(),
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out2")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    n_arm = sample_size(C_A * (1 - C_A))
    rows = []
    for per_day in [10, 50, 200]:
        for label, c_b in [("H0", C_A), ("H1_mde", C_A + MDE)]:
            rng = np.random.default_rng(31 * per_day + (label == "H1_mde"))
            rows.append(
                {
                    "per_day": per_day,
                    "truth": label,
                    "n_arm_plan": n_arm,
                    **simulate(c_b, per_day, n_arm, rng),
                }
            )
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(a.out, "C2_abtest.csv"), index=False)
    print(df.round(3).to_string(index=False))

"""Étude C (exploratoire) : tests A/B sur le coût métier par profil (voir PROTOCOL.md, section 5).

Plan de ab_test/experiment.yaml : alpha 0,05, puissance 0,80, effet minimal 0,03, au moins 14 jours
;
la taille par bras est celle que calcule ab_test/core.sample_size pour le coût observé de v9
(36/294).
Trois analyses : horizon fixe (une analyse à la fin), coups d'œil quotidiens avec le test à horizon
fixe
(arrêt au premier résultat significatif), mSPRT à mélange normal (Johari et al.), valide en continu.
  python abtest.py --out out
"""

import argparse
import math
import os
from statistics import NormalDist

import numpy as np
import pandas as pd

ALPHA, POWER, MDE, MIN_DAYS = 0.05, 0.80, 0.03, 14
C_A = 36 / 294  # coût par profil de v9 sur le jeu de test réel
REPS = 4000


def sample_size(var, effect=MDE, alpha=ALPHA, power=POWER, share_b=0.5):
    """Même formule que ab_test/core.sample_size : unités par bras."""
    z = NormalDist().inv_cdf(1 - alpha / 2) + NormalDist().inv_cdf(power)
    total = z**2 * var * (1 / share_b + 1 / (1 - share_b)) / effect**2
    return math.ceil(total * share_b)


def simulate(c_b, per_day, n_arm, rng, reps=REPS, min_days=MIN_DAYS):
    days = max(min_days, math.ceil(n_arm / per_day))
    za = NormalDist().inv_cdf(1 - ALPHA / 2)
    a = rng.binomial(per_day, C_A, size=(reps, days)).cumsum(1)
    b = rng.binomial(per_day, c_b, size=(reps, days)).cumsum(1)
    n = per_day * np.arange(1, days + 1)
    pa, pb = a / n, b / n
    pool = (a + b) / (2 * n)
    var = np.clip(pool * (1 - pool), 1e-9, None)  # variance par profil sous H0
    z = (pb - pa) / np.sqrt(2 * var / n)
    fixed = np.abs(z[:, -1]) > za
    peek = (np.abs(z) > za).any(1)
    tau2 = MDE**2  # mélange centré sur l'effet minimal
    v = 2 * var  # variance d'une différence par paire d'unités
    lam = np.sqrt(v / (v + n * tau2)) * np.exp(
        n**2 * tau2 * (pb - pa) ** 2 / (2 * v * (v + n * tau2))
    )
    msprt = (lam >= 1 / ALPHA).any(1)
    first = np.where(msprt, (lam >= 1 / ALPHA).argmax(1) + 1, days)
    return {
        "days": days,
        "n_arm_final": int(n[-1]),
        "fixed": fixed.mean(),
        "peek": peek.mean(),
        "msprt": msprt.mean(),
        "msprt_days_median": float(np.median(first)),
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    n_arm = sample_size(C_A * (1 - C_A))
    rows = []
    for per_day in [10, 50, 200]:
        for label, c_b in [("H0", C_A), ("H1_mde", C_A + MDE)]:
            rng = np.random.default_rng(per_day * 7 + (label == "H1_mde"))
            rows.append(
                {
                    "per_day": per_day,
                    "truth": label,
                    "n_arm_plan": n_arm,
                    **simulate(c_b, per_day, n_arm, rng),
                }
            )
    # ce qui était réellement disponible : 147 profils par bras (rejeu du test réel)
    for label, c_b in [("H0", C_A), ("H1_mde", C_A + MDE)]:
        rng = np.random.default_rng(999 + (label == "H1_mde"))
        rows.append(
            {
                "per_day": 147,
                "truth": label,
                "n_arm_plan": 147,
                **simulate(c_b, 147, 147, rng, min_days=1),
            }
        )
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(a.out, "C_abtest.csv"), index=False)
    print(df.round(3).to_string(index=False))

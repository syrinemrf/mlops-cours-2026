"""Étude D : boucle de ré-entraînement continu sur 24 mois (voir PROTOCOL.md, section 6). Usage :

  python loop.py --data ibm --world lr --traj D1 --pi 0.2 --reps 300 --start 0 --out out
Les politiques partagent le même flux de données (nombres aléatoires communs) ; une ligne par (run,
politique).
"""

import argparse
import os
import time

import core as c
import numpy as np
import pandas as pd
from sims import N_TR, seed, train

MONTHS, COHORT, WINDOW = 24, 100, 1470
POLICIES = ["P0_never", "P1_current", "P2_periodic_naive", "P3_proposed", "P4_periodic_noninf"]
# ajoutée après les calculs de confirmation (exploratoire) : la politique réelle du pipeline de
# ré-entraînement continu, R0 puis la porte G5_ct (pipelines/ct_pipeline.py)
EXTRA = ["P1_ct"]


def trajectory(W0, traj):
    """Monde de chaque mois t = 1..24."""
    if traj == "D0":
        return [W0] * MONTHS
    if traj == "D1":
        W1 = c.concept_shift(W0, 1.0)
        return [W1 if t >= 12 else W0 for t in range(1, MONTHS + 1)]
    if traj == "D2":
        return [c.concept_shift(W0, t / MONTHS) for t in range(1, MONTHS + 1)]
    if traj == "D3":
        return [c.covariate_shift(W0, t / MONTHS) for t in range(1, MONTHS + 1)]
    raise ValueError(traj)


class State:
    def __init__(self, model, tr_idx, te_idx, te_y):
        self.model, self.tr_idx, self.te_idx, self.te_y = model, tr_idx, te_idx, te_y


def run_one(d, W0, worlds, truths, bayes, T0, pi, r, tag, policies=POLICIES):
    rng = np.random.default_rng(seed("D", tag, "stream", r))
    idx0, y0 = W0.sample(WINDOW, rng)
    perm = rng.permutation(WINDOW)
    tr, te = perm[:N_TR], perm[N_TR:]
    champ0 = train(d, idx0[tr], y0[tr])
    cohorts = [worlds[t].sample(COHORT, rng) for t in range(MONTHS)]
    pool_idx = [idx0] + [ci for ci, _ in cohorts]
    pool_y = [y0] + [cy for _, cy in cohorts]
    init = T0.metrics(champ0)
    out = []
    for pol in policies:
        st = State(champ0, idx0[tr], idx0[te], y0[te])
        regrets, n_re, n_pro, n_harm = [], 0, 0, 0
        for t in range(MONTHS):
            ci, cy = cohorts[t]
            retrain = False
            if pol in ("P1_current", "P1_ct"):
                retrain = c.drift_rules(c.drift_columns(d, st.tr_idx, ci), len(st.tr_idx), COHORT)[
                    "R0"
                ]
            elif pol == "P3_proposed":
                r1 = c.drift_rules(c.drift_columns(d, st.tr_idx, ci), len(st.tr_idx), COHORT)["R1"]
                pr = c.perf_rules(st.te_y, st.model.s_all[st.te_idx], cy, st.model.s_all[ci])
                retrain = r1 or pr["R3"]
            elif pol in ("P2_periodic_naive", "P4_periodic_noninf"):
                retrain = (t + 1) % 3 == 0
            if retrain:
                n_re += 1
                wi = np.concatenate(pool_idx[: t + 2])[-WINDOW:]
                wy = np.concatenate(pool_y[: t + 2])[-WINDOW:]
                rr = np.random.default_rng(seed("D", tag, "retrain", r, pol, t))
                p = rr.permutation(WINDOW)
                ntr, nte = p[:N_TR], p[N_TR:]
                tri = wi[ntr].copy()
                if rr.random() < pi:  # jointure défectueuse
                    k = int(0.3 * N_TR)
                    sel = rr.choice(N_TR, k, replace=False)
                    tri[sel] = tri[rr.permutation(sel)]
                chal = train(d, tri, wy[ntr])
                yte, ite = wy[nte], wi[nte]
                g, _ = c.gates(yte, st.model.s_all[ite], chal.s_all[ite])
                key = {
                    "P1_current": "G0_abs",
                    "P2_periodic_naive": "G1_naive",
                    "P1_ct": "G5_ct",
                }.get(pol, "G3_noninf")
                if g[key]:
                    n_pro += 1
                    a = truths[t].metrics(st.model)
                    b = truths[t].metrics(chal)
                    if (b["auc"] - a["auc"] < -c.NI_AUC) or (b["cost"] - a["cost"] > c.NI_COST):
                        n_harm += 1
                    st = State(chal, wi[ntr], ite, yte)
            regrets.append(truths[t].metrics(st.model)["cost"] - bayes[t])
        fin = truths[-1].metrics(st.model)
        out.append(
            {
                "tag": tag,
                "rep": r,
                "pi": pi,
                "policy": pol,
                "regret": float(np.mean(regrets)),
                "regret_last6": float(np.mean(regrets[-6:])),
                "retrains": n_re,
                "promotions": n_pro,
                "harmful": n_harm,
                "creep_auc": fin["auc"] - init["auc"],
                "creep_cost": fin["cost"] - init["cost"],
            }
        )
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="ibm")
    ap.add_argument("--world", default="lr")
    ap.add_argument("--traj", default="D0")
    ap.add_argument("--pi", type=float, default=0.2)
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--out", default="out")
    ap.add_argument("--extra", action="store_true", help="politique exploratoire P1_ct seule")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    d = c.Data(a.data)
    W0 = c.base_world(d, a.world)
    worlds = trajectory(W0, a.traj)
    cache = {}
    truths = [cache.setdefault(id(w), c.Truth(w)) for w in worlds]
    bayes = [float(np.mean(np.minimum(T.p, 1 - T.p))) for T in truths]
    T0 = cache.get(id(W0)) or c.Truth(W0)
    tag = f"{a.data}-{a.world}-{a.traj}"
    t0 = time.time()
    rows = []
    for r in range(a.start, a.start + a.reps):
        rows += run_one(
            d, W0, worlds, truths, bayes, T0, a.pi, r, tag, EXTRA if a.extra else POLICIES
        )
    f = os.path.join(
        a.out, f"{'Dct' if a.extra else 'D'}_{tag}_pi{a.pi:g}_{a.start:05d}_{a.reps}.csv"
    )
    pd.DataFrame(rows).to_csv(f, index=False)
    print(f, len(rows), f"{time.time() - t0:.1f}s", flush=True)

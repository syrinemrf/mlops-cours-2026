"""Étape 2, étude D2 : boucle corrigée (voir PROTOCOL.md, section 11). Usage :

  python loop2.py --data ibm --world lr --traj D1 --pi 0.2 --reps 100 --start 0 --out out2
Différences avec loop.py (étape 1) :
- le jeu de test d'une porte ne contient aucune ligne d'entraînement du champion : ce sont les
  294 lignes les plus récentes de la fenêtre que le champion n'a pas vues ; le challenger
  s'entraîne sur le reste de la fenêtre ;
- le coût de Bayes est pondéré par la population du mois ;
- le tirage du bug de jointure est commun à toutes les politiques (même run, même mois) ;
- politique P5 : porte « shadow » séquentielle.
"""

import argparse
import os
import time

import core as c
import numpy as np
import pandas as pd
from loop import COHORT, MONTHS, WINDOW, trajectory
from sims import N_TR, seed, train

N_TE = WINDOW - N_TR
K_SHADOW = 6
POLICIES = [
    "P0_never",
    "P1_current",
    "P1_ct",
    "P2_periodic_naive",
    "P3_proposed",
    "P4_periodic_noninf",
    "P5_shadow",
]
GATE = {
    "P1_current": "G0_abs",
    "P1_ct": "G5_ct",
    "P2_periodic_naive": "G1_naive",
    "P3_proposed": "G3_noninf",
    "P4_periodic_noninf": "G3_noninf",
}


def shadow_ok(y, s_champ, s_chal, alpha, t=0.5):
    """Non-infériorité appariée (AUC et coût, marges de G3) au niveau alpha, et plancher G0."""
    if y.min() == y.max():
        return False
    _, a2, d, se = c.delong_paired(y, s_champ, s_chal)
    dc = np.where(s_chal >= t, 1 - y, y) - np.where(s_champ >= t, 1 - y, y)
    sc = dc.std(ddof=1) / np.sqrt(len(dc)) if dc.std() > 0 else 1e-12
    z = c.norm.ppf(1 - alpha)
    return bool(a2 >= 0.70 and d - z * se > -c.NI_AUC and dc.mean() + z * sc < c.NI_COST)


def harmful(Tr, old, new):
    a, b = Tr.metrics(old), Tr.metrics(new)
    return (b["auc"] - a["auc"] < -c.NI_AUC) or (b["cost"] - a["cost"] > c.NI_COST)


def run_one(d, W0, worlds, truths, bayes, T0, pi, r, tag, policies=POLICIES):
    rng = np.random.default_rng(seed("D2", tag, "stream", r))
    idx0, y0 = W0.sample(WINDOW, rng)
    perm = rng.permutation(WINDOW)
    tr0, te0 = np.sort(perm[:N_TR]), np.sort(perm[N_TR:])
    cohorts = [worlds[t].sample(COHORT, rng) for t in range(MONTHS)]
    X = np.concatenate([idx0] + [ci for ci, _ in cohorts])  # ligne du jeu, par ordre d'arrivée
    Y = np.concatenate([y0] + [cy for _, cy in cohorts])
    champ0 = train(d, X[tr0], Y[tr0])
    init = T0.metrics(champ0)
    # bug de jointure : tirage commun à toutes les politiques pour un run et un mois donnés
    bug = [np.random.default_rng(seed("D2", tag, "bug", r, t)).random() < pi for t in range(MONTHS)]
    out = []
    for pol in policies:
        model, tr_pos, te_pos, pend = champ0, tr0, te0, None
        regrets, n_re, n_pro, n_harm, n_test = [], 0, 0, 0, []
        for t in range(MONTHS):
            end = WINDOW + COHORT * (t + 1)
            new = np.arange(end - COHORT, end)
            win = np.arange(end - WINDOW, end)
            ci, cy = X[new], Y[new]
            retrain = False
            if pol == "P5_shadow":
                if pend is not None:
                    pend["pos"] = np.concatenate([pend["pos"], new])
                    pp = pend["pos"]
                    ok = shadow_ok(
                        Y[pp], model.s_all[X[pp]], pend["m"].s_all[X[pp]], c.ALPHA / K_SHADOW
                    )
                    if ok:
                        n_pro += 1
                        n_test.append(len(pp))
                        n_harm += harmful(truths[t], model, pend["m"])
                        model, tr_pos, te_pos, pend = pend["m"], pend["tr"], pp, None
                    elif len(pp) >= K_SHADOW * COHORT:
                        pend = None
                elif (t + 1) % 3 == 0:
                    n_re += 1
                    xi = X[win].copy()
                    if bug[t]:
                        rr = np.random.default_rng(seed("D2", tag, "join", r, t))
                        sel = rr.choice(WINDOW, int(0.3 * WINDOW), replace=False)
                        xi[sel] = xi[rr.permutation(sel)]
                    pend = {"m": train(d, xi, Y[win]), "tr": win, "pos": np.empty(0, int)}
            elif pol in ("P1_current", "P1_ct"):
                retrain = c.drift_rules(c.drift_columns(d, X[tr_pos], ci), len(tr_pos), COHORT)[
                    "R0"
                ]
            elif pol == "P3_proposed":
                r1 = c.drift_rules(c.drift_columns(d, X[tr_pos], ci), len(tr_pos), COHORT)["R1"]
                pr = c.perf_rules(Y[te_pos], model.s_all[X[te_pos]], cy, model.s_all[ci])
                retrain = r1 or pr["R3"]
            elif pol in ("P2_periodic_naive", "P4_periodic_noninf"):
                retrain = (t + 1) % 3 == 0
            if retrain:
                n_re += 1
                unseen = win[~np.isin(win, tr_pos)]
                te = unseen[-N_TE:]  # les plus récentes que le champion n'a pas vues
                trn = win[~np.isin(win, te)]
                xi = X[trn].copy()
                if bug[t]:
                    rr = np.random.default_rng(seed("D2", tag, "join", r, t))
                    sel = rr.choice(len(trn), int(0.3 * len(trn)), replace=False)
                    xi[sel] = xi[rr.permutation(sel)]
                chal = train(d, xi, Y[trn])
                g, _ = c.gates(Y[te], model.s_all[X[te]], chal.s_all[X[te]])
                if g[GATE[pol]]:
                    n_pro += 1
                    n_test.append(len(te))
                    n_harm += harmful(truths[t], model, chal)
                    model, tr_pos, te_pos = chal, trn, te
            regrets.append(truths[t].metrics(model)["cost"] - bayes[t])
        fin = truths[-1].metrics(model)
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
                "harmful": int(n_harm),
                "bugs": int(sum(bug)),
                "creep_auc": fin["auc"] - init["auc"],
                "creep_cost": fin["cost"] - init["cost"],
            }
        )
    return out


def bayes_cost(T):
    """Coût de Bayes pondéré par la population du monde."""
    return float(np.sum(T.cnt * np.minimum(T.p, 1 - T.p)) / T.M)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="ibm")
    ap.add_argument("--world", default="lr")
    ap.add_argument("--traj", default="D0")
    ap.add_argument("--pi", type=float, default=0.2)
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--out", default="out2")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    d = c.Data(a.data)
    W0 = c.base_world(d, a.world)
    worlds = trajectory(W0, a.traj)
    cache = {}
    truths = [cache.setdefault(id(w), c.Truth(w)) for w in worlds]
    bayes = [bayes_cost(T) for T in truths]
    T0 = cache.get(id(W0)) or c.Truth(W0)
    tag = f"{a.data}-{a.world}-{a.traj}"
    t0 = time.time()
    rows = []
    for r in range(a.start, a.start + a.reps):
        rows += run_one(d, W0, worlds, truths, bayes, T0, a.pi, r, tag)
    f = os.path.join(a.out, f"D2_{tag}_pi{a.pi:g}_{a.start:05d}_{a.reps}.csv")
    pd.DataFrame(rows).to_csv(f, index=False)
    print(f, len(rows), f"{time.time() - t0:.1f}s", flush=True)

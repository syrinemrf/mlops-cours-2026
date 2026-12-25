"""Études A (portes de promotion) et B (alarmes de dérive). Usage :

  python sims.py A --data ibm --world lr --reps 1000 --start 0 --out out
  python sims.py B --data ibm --world lr --reps 500 --start 0 --out out
Une ligne par (réplication, scénario, taille) ; graines dérivées de (étude, jeu, monde, scénario,
réplication).
"""

import argparse
import os
import time
import zlib

import core as c
import numpy as np
import pandas as pd

N_TR = 1176  # 80 % de 1 470, comme le découpage du pipeline
SIZES_A = [150, 294, 600, 1200, 2400]
SIZES_B = [100, 294, 1000]
SCEN_A = {
    "S0_stationary": ("none", 0),
    "S1_concept": ("concept", 0.8),
    "S2_covshift": ("cov", 1.0),
    "S3_faulty_join": ("join", 0.3),
    "S4_label_loss": ("labels", 0.5),
}
SCEN_B = {
    "B0_none": ("none", 0),
    "B1_cov_mild": ("cov", 0.5),
    "B2_cov_strong": ("cov", 1.0),
    "B3_concept_mild": ("concept", 0.5),
    "B4_concept_strong": ("concept", 1.0),
}


def seed(*parts):
    return zlib.crc32("|".join(map(str, parts)).encode())


def shifted(W0, kind, s):
    if kind == "concept":
        return c.concept_shift(W0, s)
    if kind == "cov":
        return c.covariate_shift(W0, s)
    return W0


def train(d, idx, y):
    return c.PipelineLR().fit(d.Xnum[idx], d.Xcat[idx], y).attach(d)


def study_A(d, W0, reps, start, tag):
    rows = []
    T0 = c.Truth(W0)
    truths = {}
    for name, (kind, s) in SCEN_A.items():
        W1 = shifted(W0, kind, s)
        truths[name] = (W1, T0 if W1 is W0 else c.Truth(W1))
    for r in range(start, start + reps):
        rng0 = np.random.default_rng(seed("A", tag, "champ", r))
        i0, y0 = W0.sample(N_TR, rng0)
        champ = train(d, i0, y0)
        for name, (kind, s) in SCEN_A.items():
            W1, T1 = truths[name]
            rng = np.random.default_rng(seed("A", tag, name, r))
            i1, y1 = W1.sample(N_TR, rng)
            if (
                kind == "join"
            ):  # jointure défectueuse : covariables décalées sur une part des lignes
                k = int(s * N_TR)
                sel = rng.choice(N_TR, k, replace=False)
                i1 = i1.copy()
                i1[sel] = i1[rng.permutation(sel)]
            if kind == "labels":  # départs non encore enregistrés : une part des 1 devient 0
                y1 = y1.copy()
                pos = np.flatnonzero(y1 == 1)
                y1[rng.choice(pos, int(s * len(pos)), replace=False)] = 0
            chal = train(d, i1, y1)
            s_ch, s_cl = T1.scores(champ), T1.scores(chal)
            tc, tl = T1.metrics(s=s_ch), T1.metrics(s=s_cl)
            dA, dC = tl["auc"] - tc["auc"], tl["cost"] - tc["cost"]
            harm = (dA < -c.NI_AUC) or (dC > c.NI_COST)
            gain = (not harm) and ((dA > c.MARGIN) or (dC < -c.NI_COST))
            for n in SIZES_A:
                it, yt = W1.sample(n, np.random.default_rng(seed("A", tag, name, r, "test", n)))
                g, info = c.gates(yt, champ.s_all[it], chal.s_all[it])
                rows.append(
                    {
                        "study": "A",
                        "tag": tag,
                        "rep": r,
                        "scen": name,
                        "n_test": n,
                        "true_dauc": dA,
                        "true_dcost": dC,
                        "true_auc_chal": tl["auc"],
                        "true_auc_champ": tc["auc"],
                        "harm": harm,
                        "gain": gain,
                        **info,
                        **{k: bool(v) for k, v in g.items()},
                    }
                )
    return rows


def study_B(d, W0, reps, start, tag):
    rows = []
    T0 = c.Truth(W0)
    worlds = {}
    for name, (kind, s) in SCEN_B.items():
        W1 = shifted(W0, kind, s)
        worlds[name] = (W1, T0 if W1 is W0 else c.Truth(W1))
    for r in range(start, start + reps):
        rng0 = np.random.default_rng(seed("B", tag, "ref", r))
        iref, yref = W0.sample(N_TR, rng0)
        champ = train(d, iref, yref)
        # référence hors échantillon pour R2/R3 : un jeu de test de 294 lignes du monde d'origine
        itr, ytr = W0.sample(294, np.random.default_rng(seed("B", tag, "reftest", r)))
        s_rt = champ.s_all[itr]
        base_cost = T0.metrics(champ)["cost"]
        for name in SCEN_B:
            W1, T1 = worlds[name]
            rng = np.random.default_rng(seed("B", tag, name, r))
            cost1 = T1.metrics(champ)["cost"]
            i2, y2 = W1.sample(N_TR, rng)  # ré-entraînement « oracle » de même taille
            cost_re = T1.metrics(train(d, i2, y2))["cost"]
            for n in SIZES_B:
                ib, yb = W1.sample(n, np.random.default_rng(seed("B", tag, name, r, "batch", n)))
                cols = c.drift_columns(d, iref, ib)
                dr = c.drift_rules(cols, N_TR, n)
                pr = c.perf_rules(ytr, s_rt, yb, champ.s_all[ib])
                rows.append(
                    {
                        "study": "B",
                        "tag": tag,
                        "rep": r,
                        "scen": name,
                        "n_batch": n,
                        "true_degr": cost1 - base_cost,
                        "true_regret": cost1 - cost_re,
                        **dr,
                        **pr,
                    }
                )
    return rows


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("study", choices=["A", "B"])
    ap.add_argument("--data", default="ibm")
    ap.add_argument("--world", default="lr")
    ap.add_argument("--reps", type=int, default=10)
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--out", default="out")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    d = c.Data(a.data)
    W0 = c.base_world(d, a.world)
    tag = f"{a.data}-{a.world}"
    t0 = time.time()
    rows = (study_A if a.study == "A" else study_B)(d, W0, a.reps, a.start, tag)
    f = os.path.join(a.out, f"{a.study}_{tag}_{a.start:05d}_{a.reps}.csv")
    pd.DataFrame(rows).to_csv(f, index=False)
    print(f, len(rows), f"{time.time() - t0:.1f}s", flush=True)

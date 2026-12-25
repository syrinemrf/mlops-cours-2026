"""Étape 2, étude R : portes de promotion sur des jeux réels, avec les vraies étiquettes (voir
PROTOCOL.md, section 11). Usage :

  python simsR.py --data bank --reps 500 --start 0 --out out2
Aucune étiquette n'est simulée. À chaque réplication, les lignes du jeu sont permutées : 1 176
lignes entraînent le champion, d'autres le challenger, 2 400 servent de jeux de test emboîtés et
tout le reste (plus de 20 000 lignes) donne les « vraies » métriques.
Scénarios : R0 stationnaire ; R3 jointure défectueuse (30 %) ; R4 perte de 50 % des positifs ;
R5 challenger entraîné sur quatre fois plus de lignes (vraiment meilleur).
"""

import argparse
import os
import time

import core as c
import numpy as np
import pandas as pd
from sims import N_TR, SIZES_A, seed, train

N_BIG = 4 * N_TR
SCEN_R = ["R0_stationary", "R3_faulty_join", "R4_label_loss", "R5_more_data"]


def study_R(d, reps, start, tag):
    rows = []
    for r in range(start, start + reps):
        rng = np.random.default_rng(seed("R", tag, r))
        p = rng.permutation(d.n)
        i0, ibig, it = p[:N_TR], p[N_TR : N_TR + N_BIG], p[N_TR + N_BIG : N_TR + N_BIG + 2400]
        ih = p[N_TR + N_BIG + 2400 :]
        yh, yt = d.y[ih], d.y[it]
        champ = train(d, i0, d.y[i0])
        tc = {"auc": c.auc_fast(yh, champ.s_all[ih])}
        tc["cost"] = float(np.mean(np.where(champ.s_all[ih] >= 0.5, 1 - yh, yh)))
        for name in SCEN_R:
            rs = np.random.default_rng(seed("R", tag, name, r))
            i1 = ibig[:N_TR].copy() if name != "R5_more_data" else ibig.copy()
            y1 = d.y[i1].copy()
            if name == "R3_faulty_join":
                sel = rs.choice(N_TR, int(0.3 * N_TR), replace=False)
                i1[sel] = i1[rs.permutation(sel)]
            if name == "R4_label_loss":
                pos = np.flatnonzero(y1 == 1)
                y1[rs.choice(pos, int(0.5 * len(pos)), replace=False)] = 0
            chal = train(d, i1, y1)
            ta = c.auc_fast(yh, chal.s_all[ih])
            tk = float(np.mean(np.where(chal.s_all[ih] >= 0.5, 1 - yh, yh)))
            dA, dC = ta - tc["auc"], tk - tc["cost"]
            harm = (dA < -c.NI_AUC) or (dC > c.NI_COST)
            gain = (not harm) and ((dA > c.MARGIN) or (dC < -c.NI_COST))
            for n in SIZES_A:
                ii, yy = it[:n], yt[:n]
                g, info = c.gates(yy, champ.s_all[ii], chal.s_all[ii])
                rows.append(
                    {
                        "study": "R",
                        "tag": tag,
                        "rep": r,
                        "scen": name,
                        "n_test": n,
                        "true_dauc": dA,
                        "true_dcost": dC,
                        "true_auc_chal": ta,
                        "true_auc_champ": tc["auc"],
                        "harm": harm,
                        "gain": gain,
                        **info,
                        **{k: bool(v) for k, v in g.items()},
                    }
                )
    return rows


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="bank")
    ap.add_argument("--reps", type=int, default=10)
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--out", default="out2")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    d = c.Data(a.data)
    tag = f"{a.data}-real"
    t0 = time.time()
    rows = study_R(d, a.reps, a.start, tag)
    f = os.path.join(a.out, f"R_{tag}_{a.start:05d}_{a.reps}.csv")
    pd.DataFrame(rows).to_csv(f, index=False)
    print(f, len(rows), f"{time.time() - t0:.1f}s", flush=True)

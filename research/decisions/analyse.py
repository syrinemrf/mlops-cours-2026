"""Analyse confirmatoire (H1 à H6, Holm sur 12 tests) et tableaux exploratoires (PROTOCOL.md,
section 7).

  python analyse.py out
Écrit out/analyse/{hypotheses.csv, A_gates.csv, B_drift.csv, D_loop.csv, resume.json}.
"""

import glob
import json
import os
import sys

import numpy as np
import pandas as pd
from scipy.stats import binomtest, ttest_rel

OUT = sys.argv[1] if len(sys.argv) > 1 else "out"
AN = os.path.join(OUT, "analyse")
os.makedirs(AN, exist_ok=True)


def load(prefix):
    fs = sorted(glob.glob(os.path.join(OUT, f"{prefix}_*.csv*")))
    return pd.concat([pd.read_csv(f) for f in fs], ignore_index=True) if fs else pd.DataFrame()


A, B, D = load("A"), load("B"), load("D")
G = ["G0_abs", "G1_naive", "G2_margin", "G3_noninf", "G4_super", "G5_ct"]
# G5_ct (porte du pipeline CT), ajoutée après les calculs de confirmation (exploratoire) :
# elle se déduit exactement des sorties : G0 et différence de coût observée <= 0.
if "G5_ct" not in A:
    A["G5_ct"] = A.G0_abs & (A.dcost <= 1e-12)


def holm(p):
    p = np.asarray(p, float)
    o = np.argsort(p)
    adj = np.empty_like(p)
    run = 0.0
    for k, i in enumerate(o):
        run = max(run, (len(p) - k) * p[i])
        adj[i] = min(1.0, run)
    return adj


def mcnemar_one_sided(x_better, y_better):
    """Test exact unilatéral : x alarme plus souvent que y (paires discordantes)."""
    b, c = int(x_better), int(y_better)
    return binomtest(b, b + c, 0.5, alternative="greater").pvalue if b + c else 1.0


H = []
for w in ["lr", "gbm"]:
    tag = f"ibm-{w}"
    a = A[(A.tag == tag) & (A.n_test == 294)]
    harm = a[a.scen.isin(["S3_faulty_join", "S4_label_loss"]) & a.harm]
    k0, k3, n = int(harm.G0_abs.sum()), int(harm.G3_noninf.sum()), len(harm)
    H.append(
        dict(
            h="H1",
            world=w,
            stat=k0 / n,
            n=n,
            p=binomtest(k0, n, 0.5, alternative="greater").pvalue,
            desc="P(G0 promotes harmful)",
        )
    )
    H.append(
        dict(
            h="H2",
            world=w,
            stat=k3 / n,
            n=n,
            p=binomtest(k3, n, 0.25, alternative="less").pvalue,
            desc="P(G3 promotes harmful)",
        )
    )
    s1 = a[a.scen == "S1_concept"]
    k = int(s1.G3_noninf.sum())
    H.append(
        dict(
            h="H3",
            world=w,
            stat=k / len(s1),
            n=len(s1),
            p=binomtest(k, len(s1), 0.75, alternative="greater").pvalue,
            desc="P(G3 promotes S1)",
        )
    )
    b = B[(B.tag == tag) & (B.n_batch == 294) & (B.scen != "B0_none") & (B.true_degr >= 0.02)]
    x, y = (b.R3 & ~b.R0).sum(), (b.R0 & ~b.R3).sum()
    H.append(
        dict(
            h="H4",
            world=w,
            stat=float(b.R3.mean() - b.R0.mean()),
            n=len(b),
            p=mcnemar_one_sided(x, y),
            desc=f"sens R3 {b.R3.mean():.3f} vs R0 {b.R0.mean():.3f}",
        )
    )
    dd = D[(D.tag.str.startswith(tag + "-")) & (D.pi == 0.2)]
    piv = dd.pivot_table(index=["tag", "rep"], columns="policy", values="regret")
    t = ttest_rel(piv["P3_proposed"], piv["P1_current"], alternative="less")
    H.append(
        dict(
            h="H5",
            world=w,
            stat=float((piv["P3_proposed"] - piv["P1_current"]).mean()),
            n=len(piv),
            p=t.pvalue,
            desc=f"regret P3 {piv['P3_proposed'].mean():.4f} vs P1 {piv['P1_current'].mean():.4f}",
        )
    )
    ph = dd.pivot_table(index=["tag", "rep"], columns="policy", values="harmful")
    diff = ph["P3_proposed"] - ph["P1_current"]
    neg, pos = int((diff < 0).sum()), int((diff > 0).sum())
    H.append(
        dict(
            h="H6",
            world=w,
            stat=float(diff.mean()),
            n=len(ph),
            p=binomtest(neg, neg + pos, 0.5, alternative="greater").pvalue if neg + pos else 1.0,
            desc=f"harmful/run P3 {ph['P3_proposed'].mean():.3f}"
            f" vs P1 {ph['P1_current'].mean():.3f}",
        )
    )
HH = pd.DataFrame(H)
HH["p_holm"] = holm(HH.p)
HH["confirmed"] = HH.p_holm < 0.05
HH.to_csv(os.path.join(AN, "hypotheses.csv"), index=False)
print(HH.round(4).to_string(index=False))

# ---- exploratoire : portes par scénario et taille
rowsA = []
for (tag, scen, n), g in A.groupby(["tag", "scen", "n_test"]):
    r = {
        "tag": tag,
        "scen": scen,
        "n_test": n,
        "reps": len(g),
        "harm_rate": g.harm.mean(),
        "gain_rate": g.gain.mean(),
        "true_dauc": g.true_dauc.mean(),
        "true_dcost": g.true_dcost.mean(),
    }
    for k in G:
        r[f"{k}_promote"] = g[k].mean()
        r[f"{k}_harmful"] = g.loc[g.harm, k].mean() if g.harm.any() else np.nan
        r[f"{k}_gain"] = g.loc[g.gain, k].mean() if g.gain.any() else np.nan
    rowsA.append(r)
pd.DataFrame(rowsA).to_csv(os.path.join(AN, "A_gates.csv"), index=False)

# ---- exploratoire : alarmes de dérive
rowsB = []
for (tag, scen, n), g in B.groupby(["tag", "scen", "n_batch"]):
    r = {
        "tag": tag,
        "scen": scen,
        "n_batch": n,
        "reps": len(g),
        "true_degr": g.true_degr.mean(),
        "true_regret": g.true_regret.mean(),
        "degr_share": (g.true_degr >= 0.02).mean(),
        "regret_share": (g.true_regret > 0.005).mean(),
    }
    for k in ["R0", "R1", "R2", "R3"]:
        r[k] = g[k].mean()
    rowsB.append(r)
pd.DataFrame(rowsB).to_csv(os.path.join(AN, "B_drift.csv"), index=False)

# ---- exploratoire : boucle (avec la politique P1_ct, lancée après les calculs de confirmation)
D = pd.concat([D, load("Dct")], ignore_index=True)
cols = ["regret", "regret_last6", "retrains", "promotions", "harmful", "creep_auc", "creep_cost"]
Dg = D.groupby(["tag", "pi", "policy"])[cols].mean().reset_index()
Dse = D.groupby(["tag", "pi", "policy"])["regret"].sem().reset_index(name="regret_se")
Dg.merge(Dse).to_csv(os.path.join(AN, "D_loop.csv"), index=False)
with open(os.path.join(AN, "resume.json"), "w") as fh:
    json.dump({"confirmed": int(HH.confirmed.sum()), "tests": len(HH)}, fh)

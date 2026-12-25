"""Étape 2 : analyse (PROTOCOL.md, section 11).

  python analyse2.py out out2
Lit les sorties de l'étape 1 (out) et de l'étape 2 (out2) ; écrit out2/analyse/ :
hypotheses2.csv (H5', H6', H7, H8 ; Holm sur 8 tests), D2_loop.csv, D2_pairs.csv, R_gates.csv,
A_margins.csv, A_check.json, B_regret.csv, intervals.csv.
"""

import glob
import json
import os
import sys

import numpy as np
import pandas as pd
from scipy.stats import beta, binomtest, chi2, norm, ttest_rel

O1, O2 = sys.argv[1], sys.argv[2]
AN = os.path.join(O2, "analyse")
os.makedirs(AN, exist_ok=True)


def load(d, prefix):
    fs = sorted(glob.glob(os.path.join(d, f"{prefix}_*.csv*")))
    return pd.concat([pd.read_csv(f) for f in fs], ignore_index=True) if fs else pd.DataFrame()


def holm(p):
    p = np.asarray(p, float)
    o = np.argsort(p)
    adj = np.empty_like(p)
    run = 0.0
    for k, i in enumerate(o):
        run = max(run, (len(p) - k) * p[i])
        adj[i] = min(1.0, run)
    return adj


def cp(k, n, a=0.05):
    """Intervalle exact de Clopper-Pearson à 95 %."""
    lo = beta.ppf(a / 2, k, n - k + 1) if k > 0 else 0.0
    hi = beta.ppf(1 - a / 2, k + 1, n - k) if k < n else 1.0
    return float(lo), float(hi)


def pois(k, n, a=0.05):
    """Intervalle exact (Poisson) à 95 % d'un taux k / n."""
    lo = chi2.ppf(a / 2, 2 * k) / 2 if k > 0 else 0.0
    hi = chi2.ppf(1 - a / 2, 2 * k + 2) / 2
    return float(lo / n), float(hi / n)


# ------------------------------------------------------------------ boucle corrigée (D2)
D = load(O2, "D2")
D["data"] = D.tag.str.split("-").str[0]
D["world"] = D.tag.str.split("-").str[1]
D["traj"] = D.tag.str.split("-").str[2]
H = []
for w in ["lr", "gbm"]:
    dd = D[(D.data == "ibm") & (D.world == w) & (D.pi == 0.2)]
    reg = dd.pivot_table(index=["tag", "rep"], columns="policy", values="regret")
    har = dd.pivot_table(index=["tag", "rep"], columns="policy", values="harmful")
    for h, x, y in [("H5'", "P3_proposed", "P1_current"), ("H7", "P4_periodic_noninf", "P0_never")]:
        diff = reg[x] - reg[y]
        H.append(
            dict(
                h=h,
                world=w,
                stat=float(diff.mean()),
                se=float(diff.sem()),
                n=len(diff),
                p=ttest_rel(reg[x], reg[y], alternative="less").pvalue,
                desc=f"regret {x[:2]} {reg[x].mean():.4f} vs {y[:2]} {reg[y].mean():.4f}",
            )
        )
    for h, x, y in [
        ("H6'", "P3_proposed", "P1_current"),
        ("H8", "P4_periodic_noninf", "P2_periodic_naive"),
    ]:
        diff = har[x] - har[y]
        neg, pos = int((diff < 0).sum()), int((diff > 0).sum())
        H.append(
            dict(
                h=h,
                world=w,
                stat=float(diff.mean()),
                se=float(diff.sem()),
                n=len(diff),
                p=binomtest(neg, neg + pos, 0.5, alternative="greater").pvalue
                if neg + pos
                else 1.0,
                desc=f"harmful {x[:2]} {int(har[x].sum())} vs {y[:2]} {int(har[y].sum())}"
                f" in {len(diff)} runs",
            )
        )
HH = pd.DataFrame(H).sort_values(["h", "world"], ascending=[True, False])
HH["p_holm"] = holm(HH.p)
HH["confirmed"] = HH.p_holm < 0.05
HH.to_csv(os.path.join(AN, "hypotheses2.csv"), index=False)
print(HH.round(5).to_string(index=False))

rows, pairs = [], []
D["all"] = "all"
for scope in ["traj", "all"]:
    for (data, w, pi, tr), g in D.groupby(["data", "world", "pi", scope]):
        reg = g.pivot_table(index=["tag", "rep"], columns="policy", values="regret")
        for pol, q in g.groupby("policy"):
            n, k = len(q), int(q.harmful.sum())
            lo, hi = pois(k, n)
            d0 = reg[pol] - reg["P0_never"]
            rows.append(
                dict(
                    data=data,
                    world=w,
                    pi=pi,
                    traj=tr,
                    policy=pol,
                    runs=n,
                    regret=q.regret.mean(),
                    regret_se=q.regret.sem(),
                    regret_last6=q.regret_last6.mean(),
                    d_regret_vs_P0=d0.mean(),
                    d_regret_vs_P0_se=d0.sem(),
                    retrains=q.retrains.mean(),
                    promotions=q.promotions.mean(),
                    harmful_total=k,
                    harmful_per_run=k / n,
                    harmful_lo=lo,
                    harmful_hi=hi,
                    runs_with_harm=int((q.harmful > 0).sum()),
                    creep_auc=q.creep_auc.mean(),
                    creep_cost=q.creep_cost.mean(),
                )
            )
        for x, y in [
            ("P3_proposed", "P1_ct"),
            ("P4_periodic_noninf", "P1_ct"),
            ("P4_periodic_noninf", "P2_periodic_naive"),
            ("P5_shadow", "P4_periodic_noninf"),
            ("P1_ct", "P0_never"),
            ("P1_current", "P0_never"),
        ]:
            d = reg[x] - reg[y]
            pairs.append(
                dict(data=data, world=w, pi=pi, traj=tr, x=x, y=y, d_regret=d.mean(), se=d.sem())
            )
pd.DataFrame(rows).to_csv(os.path.join(AN, "D2_loop.csv"), index=False)
pd.DataFrame(pairs).to_csv(os.path.join(AN, "D2_pairs.csv"), index=False)

# ------------------------------------------------------------------ portes : jeux réels (R)
G = ["G0_abs", "G1_naive", "G2_margin", "G3_noninf", "G4_super", "G5_ct"]
Z = norm.ppf(0.95)


def g3(a, m, cost=True):
    ok = a.G0_abs & (a.dauc - Z * a.se > -m)
    return ok & (a.dcost + Z * a.se_cost < m) if cost else ok


def variants(a):
    a = a.copy()
    a["G3_m02"], a["G3_m03"] = g3(a, 0.02), g3(a, 0.03)
    a["G3_auc_only"] = g3(a, 0.01, cost=False)
    return a


GV = G + ["G3_m02", "G3_m03", "G3_auc_only"]


def gate_table(a):
    out = []
    for (tag, scen, n), g in a.groupby(["tag", "scen", "n_test"]):
        r = dict(
            tag=tag,
            scen=scen,
            n_test=n,
            reps=len(g),
            n_harm=int(g.harm.sum()),
            n_gain=int(g.gain.sum()),
            true_dauc=g.true_dauc.mean(),
            true_dcost=g.true_dcost.mean(),
            true_auc_champ=g.true_auc_champ.mean(),
            se_dauc=g.se.median(),
        )
        for k in GV:
            r[f"{k}_promote"] = g[k].mean()
            for what in ["harm", "gain"]:
                s = g[g[what]]
                kk, nn = int(s[k].sum()), len(s)
                lo, hi = cp(kk, nn) if nn else (np.nan, np.nan)
                r[f"{k}_{what}"] = kk / nn if nn else np.nan
                r[f"{k}_{what}_lo"], r[f"{k}_{what}_hi"] = lo, hi
        out.append(r)
    return pd.DataFrame(out)


R = load(O2, "R")
if len(R):
    gate_table(variants(R)).to_csv(os.path.join(AN, "R_gates.csv"), index=False)

# ------------------------------------------------------------------ étude A relancée
A1, A2 = load(O1, "A"), load(O2, "A")
if len(A2):
    key = ["tag", "rep", "scen", "n_test"]
    m = A1[A1.tag.str.startswith("ibm")].merge(A2, on=key, suffixes=("", "_2"))
    same = {
        c: bool(np.allclose(m[c].astype(float), m[c + "_2"].astype(float), atol=1e-12))
        for c in ["true_dauc", "true_dcost", "dauc", "se", "dcost", "G0_abs", "G3_noninf", "harm"]
    }
    with open(os.path.join(AN, "A_check.json"), "w") as fh:
        json.dump({"rows_stage1": int(len(m)), "rows_stage2": int(len(A2)), "identical": same}, fh)
    print("A identique :", same)
    A2v = variants(A2)
    A2v["scen"] = A2v.scen.replace({"S3_faulty_join": "S3S4", "S4_label_loss": "S3S4"})
    gate_table(A2v).to_csv(os.path.join(AN, "A_margins.csv"), index=False)

# ------------------------------------------------------------------ H4 avec le regret réparable
B = load(O1, "B")
rows = []
for tag, b in B[(B.n_batch == 294) & (B.scen != "B0_none")].groupby("tag"):
    for name, sel in [
        ("degradation>=0.02", b.true_degr >= 0.02),
        ("regret>=0.01", b.true_regret >= 0.01),
    ]:
        s = b[sel]
        x, y = int((s.R3 & ~s.R0).sum()), int((s.R0 & ~s.R3).sum())
        rows.append(
            dict(
                tag=tag,
                target=name,
                n=len(s),
                R0=s.R0.mean(),
                R1=s.R1.mean(),
                R2=s.R2.mean(),
                R3=s.R3.mean(),
                R3_only=x,
                R0_only=y,
                p_R3_gt_R0=binomtest(x, x + y, 0.5, alternative="greater").pvalue if x + y else 1.0,
            )
        )
pd.DataFrame(rows).to_csv(os.path.join(AN, "B_regret.csv"), index=False)
print(pd.DataFrame(rows).round(3).to_string(index=False))

# ------------------------------------------------------------------ intervalles (étape 1)
rows = []
A1["G5_ct"] = A1.G0_abs & (A1.dcost <= 1e-12) if "G5_ct" not in A1 else A1.G5_ct
for (tag, n), a in A1.groupby(["tag", "n_test"]):
    for name, s in [
        ("harmful_S3S4", a[a.scen.isin(["S3_faulty_join", "S4_label_loss"]) & a.harm]),
        ("S1_all", a[a.scen == "S1_concept"]),
        ("S0_all", a[a.scen == "S0_stationary"]),
    ]:
        for k in G:
            kk, nn = int(s[k].sum()), len(s)
            lo, hi = cp(kk, nn)
            rows.append(
                dict(
                    study="A",
                    tag=tag,
                    n=n,
                    subset=name,
                    rule=k,
                    k=kk,
                    N=nn,
                    rate=kk / nn,
                    lo=lo,
                    hi=hi,
                )
            )
for (tag, n, scen), b in B.groupby(["tag", "n_batch", "scen"]):
    for k in ["R0", "R1", "R2", "R3"]:
        kk, nn = int(b[k].sum()), len(b)
        lo, hi = cp(kk, nn)
        rows.append(
            dict(
                study="B", tag=tag, n=n, subset=scen, rule=k, k=kk, N=nn, rate=kk / nn, lo=lo, hi=hi
            )
        )
pd.DataFrame(rows).to_csv(os.path.join(AN, "intervals.csv"), index=False)

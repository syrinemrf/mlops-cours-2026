# ruff: noqa: E501  (chaînes TeX recopiées telles quelles)
"""Assemble main.tex : parties rédigées (_head, _rules_old, _abstract, _body1, _body2) et chiffres
lus dans les sorties. Usage : python paper/assemble.py   (depuis research/decisions)"""

import glob
import os

import pandas as pd

P = os.path.dirname(os.path.abspath(__file__))
R = os.path.dirname(P)


def rd(name):
    with open(os.path.join(P, name), encoding="utf-8") as fh:
        return fh.read()


def pct(x, d=1):
    return f"{100 * x:.{d}f}\\,\\%"


head, rules = rd("_head.tex"), rd("_rules_old.tex")
head = head.replace("%%ABSTRACT%%\n", rd("_abstract.tex"))
for a, b in [
    (
        r"\node[b, right=of train] (gate) {\textbf{promotion gate}\\G0: AUC $\ge$ 0.70\\G3: paired non-inferiority};",
        r"\node[b, right=of train] (gate) {\textbf{promotion gate}\\G0, G5: pipeline\\G3: paired non-inferiority};",
    ),
    ("(paired DeLong) exceeds", r"(paired DeLong~\cite{delong1988,sun2014delong}) exceeds"),
    (
        "G1, G2 and G5 are point comparisons; G3 and G4 are tests.",
        "G1, G2 and G5 are point comparisons; G3 and G4 are tests. G3's margins are deliberately"
        " tight; we also report it with margins of 0.02 and 0.03 and without its cost condition.",
    ),
    (
        r"We checked this approximation by simulation: under no drift the scaled PSI has mean 1.00 to 1.10 for batches of 1\,000 to 100 rows. ",
        r"R1 is conservative by construction (Bonferroni, then the 10\,\% rule). ",
    ),
    (
        r"We compare it with daily peeking at the same test and with the mixture SPRT~\cite{johari2017peeking}.",
        r"We compare it with daily peeking at the same test, from the first day or from day 14, and with the mixture SPRT~\cite{johari2017peeking}.",
    ),
    (
        "In Study D, each retraining is, with probability $\\pi$, corrupted by a faulty join (30\\,\\% of rows).",
        "In the loop studies, each retraining is, with probability $\\pi$, corrupted by a faulty join (30\\,\\% of rows).",
    ),
]:
    assert a in rules, a[:50]
    rules = rules.replace(a, b)
# l'ancien protocole de _rules_old.tex est remplacé par celui de _body1.tex
rules = rules.split("\\section{Protocol}")[0]
body = rd("_body1.tex") + rd("_body2.tex")

# ---- étape 1 : H5, H6 (boucle avec le défaut)
D1 = pd.concat(pd.read_csv(f) for f in glob.glob(os.path.join(R, "out", "D_*.csv*")))
for w in ["lr", "gbm"]:
    d = D1[D1.tag.str.startswith(f"ibm-{w}-") & (D1.pi == 0.2)]
    reg = d.pivot_table(index=["tag", "rep"], columns="policy", values="regret")
    har = d.groupby("policy").harmful.sum()
    body = body.replace(
        f"%%H5{w}%%", f"${100 * (reg.P3_proposed - reg.P1_current).mean():.2f}$".replace("-", "-")
    )
    body = body.replace(f"%%H6{w}%%", f"{int(har.P3_proposed)} vs {int(har.P1_current)}")

# ---- étude R à 294 lignes : challengers nuisibles de R3 et R4 réunis
Rr = pd.concat(pd.read_csv(f) for f in glob.glob(os.path.join(R, "out2", "R_*.csv*")))
h = Rr[(Rr.n_test == 294) & Rr.harm & Rr.scen.isin(["R3_faulty_join", "R4_label_loss"])]
m = h.groupby("tag")[["G0_abs", "G1_naive", "G3_noninf", "G4_super", "G5_ct"]].mean()
o = ["bank-real", "taiwan-real", "adult-real"]


def three(col, d=1):
    v = [pct(m.loc[t, col], d) for t in o]
    return f"{v[0]}, {v[1]} and {v[2]}"


body = body.replace("%%RG3%%", three("G3_noninf"))
body = body.replace("%%RG4%%", pct(m.G4_super.max()))
body = body.replace("%%RG5%%", three("G5_ct"))
body = body.replace("%%RG1%%", three("G1_naive", 0))
print(m.round(4), h.groupby("tag").size())

# ---- boucle corrigée
L = pd.read_csv(os.path.join(R, "out2", "analyse", "D2_loop.csv"))
i0 = L[(L.data == "ibm") & (L.pi == 0) & (L.traj == "all") & (L.policy == "P2_periodic_naive")]
print(i0[["world", "runs", "harmful_per_run"]])
body = body.replace("%%P2PI0%%", f"{i0.harmful_per_run.min():.2f}--{i0.harmful_per_run.max():.2f}")
POL = [
    ("P1_current", "P1 (R0 + G0)"),
    ("P1_ct", "P1ct (R0 + G5), deployed"),
    ("P2_periodic_naive", "P2 (quarterly + G1)"),
    ("P3_proposed", "P3 (R1 or R3 + G3)"),
    ("P4_periodic_noninf", "P4 (quarterly + G3)"),
    ("P5_shadow", "P5 (quarterly + shadow)"),
]
rows = []
for w in ["lr", "gbm"]:
    rows.append(f"\\multicolumn{{10}}{{@{{}}l}}{{\\emph{{W-{w}}}}}\\\\")
    for p, lab in POL:
        cells = []
        for t in ["D0", "D1", "D2", "D3"]:
            q = L[(L.data == "ibm") & (L.world == w) & (L.pi == 0.2) & (L.traj == t)]
            q = q[q.policy == p].iloc[0]
            v = 100 * q.d_regret_vs_P0
            cells += [
                f"${v:+.2f}$".replace("+0.00", "0.00").replace("-0.00", "0.00"),
                f"{int(q.harmful_total)}",
            ]
        q = L[(L.data == "ibm") & (L.world == w) & (L.pi == 0.2) & (L.traj == "all")]
        q = q[q.policy == p].iloc[0]
        rows.append(f"{lab} & " + " & ".join(cells) + f" & {q.promotions:.2f} \\\\")
tab = (
    "\\begin{table}[t]\n\\centering\n\\caption{Study D2 by trajectory ($\\pi=0.2$, 300 runs each):"
    " mean regret minus that of never retraining, in points of cost per profile ($\\Delta$;"
    " standard errors 0.00--0.03), and number of harmful promotions in the 300 runs (H)."
    " Last column: promotions per run over all trajectories.}\\label{tab:loop}\n"
    "\\scriptsize\\setlength\\tabcolsep{3.2pt}\n\\begin{tabular}{@{}lrrrrrrrrr@{}}\n\\toprule\n"
    " & \\multicolumn{2}{c}{stationary} & \\multicolumn{2}{c}{abrupt concept} &"
    " \\multicolumn{2}{c}{gradual concept} & \\multicolumn{2}{c}{covariate} & \\\\\n"
    "Policy & $\\Delta$ & H & $\\Delta$ & H & $\\Delta$ & H & $\\Delta$ & H & Prom. \\\\\n\\midrule\n"
    + "\n".join(rows)
    + "\n\\bottomrule\n\\end{tabular}\n\\end{table}"
)
body = body.replace("%%LOOPTAB%%", tab)

# ---- boucle sur les autres jeux (exploratoire), si les calculs sont là
E = L[(L.data != "ibm") & (L.traj == "all") & (L.pi == 0.2)]
ext = ""
if E.data.nunique() == 3 and (E.runs == 400).all():
    e = E.set_index(["data", "policy"])
    names = {"bank": "Bank", "taiwan": "Credit", "adult": "Adult"}

    def lst(pol, col, f):
        return ", ".join(f(e.loc[(d, pol), col]) for d in names)

    ext = (
        "The corrected loop was also run in the W-gbm world of the three other data sets (400 runs"
        " each, exploratory). In the order Bank, Credit, Adult, the deployed policy P1ct makes "
        + lst("P1_ct", "harmful_total", lambda v: f"{int(v)}")
        + " harmful promotions, the naive schedule P2 "
        + lst("P2_periodic_naive", "harmful_total", lambda v: f"{int(v)}")
        + " and the paired schedule P4 "
        + lst("P4_periodic_noninf", "harmful_total", lambda v: f"{int(v)}")
        + "; the regret of P4 relative to never retraining is "
        + lst("P4_periodic_noninf", "d_regret_vs_P0", lambda v: f"${100 * v:+.2f}$")
        + " points, that of P2 "
        + lst("P2_periodic_naive", "d_regret_vs_P0", lambda v: f"${100 * v:+.2f}$")
        + " and that of P1ct "
        + lst("P1_ct", "d_regret_vs_P0", lambda v: f"${100 * v:+.2f}$")
        + "."
    )
    print(
        E[
            [
                "data",
                "policy",
                "runs",
                "d_regret_vs_P0",
                "d_regret_vs_P0_se",
                "harmful_total",
                "promotions",
                "retrains",
            ]
        ]
        .round(4)
        .to_string(index=False)
    )
body = body.replace("%%EXT%%", ext)
assert "%%" not in head + rules + body.replace("\\,\\%%", ""), "champ non rempli"
with open(os.path.join(P, "main.tex"), "w", encoding="utf-8", newline="\n") as fh:
    fh.write(head + rules + body)
print("main.tex écrit")

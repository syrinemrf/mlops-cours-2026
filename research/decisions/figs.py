"""Figures de l'étude (PDF vectoriels), à partir de out/analyse et des sorties brutes. Usage :
python figs.py out figs

Palette vérifiée avec le validateur dataviz (fond blanc, contrôles réussis ; l'ambre, sous 3:1 de
contraste, porte
toujours un marqueur et une étiquette). Couleur fixée par entité dans toutes les figures :
règle actuelle du pipeline = rouge, règle proposée = bleu, comparaison naïve = ambre, autre
variante = vert d'eau.
"""

import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker
import numpy as np
import pandas as pd

OUT, FIG = sys.argv[1], sys.argv[2]
os.makedirs(FIG, exist_ok=True)
RED, BLUE, TEAL, AMBER, GREY, INK = "#B42814", "#2B5CAB", "#00A383", "#E0A100", "#8C8C8C", "#1A1A1A"
plt.rcParams.update(
    {
        "font.family": "serif",
        "font.size": 8,
        "axes.labelsize": 8,
        "axes.titlesize": 8.5,
        "xtick.labelsize": 7,
        "ytick.labelsize": 7,
        "legend.fontsize": 7,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": "#444444",
        "text.color": INK,
        "axes.labelcolor": INK,
        "xtick.color": INK,
        "ytick.color": INK,
        "hatch.linewidth": 0.6,
        "pdf.fonttype": 42,
    }
)
GATE = {
    "G0_abs": ("G0 training gate: AUC ≥ 0.70", RED, "o", "-"),
    "G5_ct": ("G5 CT gate: G0 + cost not higher", RED, "o", "--"),
    "G1_naive": ("G1 naive: AUC higher", AMBER, "^", "--"),
    "G4_super": ("G4 superiority (DeLong)", TEAL, "s", "-."),
    "G3_noninf": ("G3 non-inferiority", BLUE, "D", "-"),
}


HOLLOW = {
    "G5_ct",
    "P1_ct",
}  # règles réelles du pipeline CT : même teinte que la règle actuelle, creuses


def grid(ax):
    ax.grid(axis="y", color="#E6E6E6", lw=0.6)
    ax.set_axisbelow(True)


# ---------------------------------------------------------------- 1. portes : promotion selon la
# taille du test
A = pd.read_csv(os.path.join(OUT, "analyse", "A_gates.csv"))
fig, axes = plt.subplots(2, 2, figsize=(6.6, 4.8), sharex=True, sharey=True)
for i, w in enumerate(["lr", "gbm"]):
    a = A[A.tag == f"ibm-{w}"]
    harm = (
        a[a.scen.isin(["S3_faulty_join", "S4_label_loss"])]
        .groupby("n_test")
        .mean(numeric_only=True)
    )
    gain = a[a.scen == "S1_concept"].groupby("n_test").mean(numeric_only=True)
    for j, (df, col, title) in enumerate(
        [
            (harm, "_harmful", "harmful challenger (S3, S4): lower is better"),
            (gain, "_promote", "better challenger (S1): higher is better"),
        ]
    ):
        ax = axes[i, j]
        for g, (lab, colr, mk, ls) in GATE.items():
            ax.plot(
                df.index,
                df[g + col],
                color=colr,
                marker=mk,
                ms=4,
                lw=1.4,
                ls=ls,
                label=lab,
                mfc="white" if g in HOLLOW else colr,
            )
        ax.axvline(294, color=GREY, lw=0.8, ls=":")
        ax.set_xscale("log")
        ax.xaxis.set_minor_locator(matplotlib.ticker.NullLocator())
        ax.set_xticks([150, 294, 600, 1200, 2400])
        ax.set_xticklabels(["150", "294", "600", "1200", "2400"])
        ax.set_ylim(-0.03, 1.03)
        grid(ax)
        ax.set_title(f"W-{w}: {title}")
        if j == 0:
            ax.set_ylabel("promotion probability")
        if i == 1:
            ax.set_xlabel("test rows (dotted: the pipeline's 294)")
handles, labels = axes[0, 1].get_legend_handles_labels()
fig.legend(handles, labels, loc="lower center", ncol=3, frameon=False, bbox_to_anchor=(0.5, -0.005))
fig.tight_layout(rect=(0, 0.09, 1, 1))
fig.savefig(os.path.join(FIG, "gates_vs_n.pdf"))
plt.close(fig)

# ---------------------------------------------------------------- 2. dérive : taux d'alarme par
# règle et scénario
B = pd.read_csv(os.path.join(OUT, "analyse", "B_drift.csv"))
RULE = {
    "R0": ("R0 current (p<0.05 & PSI≥0.25)", RED, None),
    "R1": ("R1 size-aware PSI", BLUE, None),
    "R2": ("R2 CBPE (no labels)", TEAL, "////"),
    "R3": ("R3 labelled cost test", AMBER, "..."),
}
SC = [
    ("B0_none", "none"),
    ("B1_cov_mild", "covariate\nmild"),
    ("B2_cov_strong", "covariate\nstrong"),
    ("B3_concept_mild", "concept\nmild"),
    ("B4_concept_strong", "concept\nstrong"),
]
fig, axes = plt.subplots(1, 2, figsize=(6.6, 2.85), sharey=True)
for ax, w in zip(axes, ["lr", "gbm"], strict=True):
    b = B[(B.tag == f"ibm-{w}") & (B.n_batch == 294)].set_index("scen")
    x = np.arange(len(SC))
    for k, (r, (lab, colr, h)) in enumerate(RULE.items()):
        ax.bar(
            x + (k - 1.5) * 0.2,
            [b.loc[s, r] for s, _ in SC],
            0.19,
            color=colr,
            hatch=h,
            edgecolor="white",
            linewidth=0.5,
            label=lab,
        )
    for xi, (s, _) in enumerate(SC):
        ax.text(
            xi,
            1.04,
            f"regret\n{100 * b.loc[s, 'true_regret']:+.1f}",
            ha="center",
            va="bottom",
            fontsize=6,
        )
    ax.set_xticks(x)
    ax.set_xticklabels([lab for _, lab in SC])
    ax.set_ylim(0, 1.25)
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1])
    grid(ax)
    ax.set_title(f"W-{w}, batches of 294 rows", pad=16)
axes[0].set_ylabel("alarm rate")
handles, labels = axes[0].get_legend_handles_labels()
fig.legend(
    handles,
    labels,
    loc="lower center",
    ncol=4,
    frameon=False,
    fontsize=6.6,
    bbox_to_anchor=(0.5, -0.01),
)
fig.tight_layout(rect=(0, 0.08, 1, 1))
fig.savefig(os.path.join(FIG, "drift_rules.pdf"))
plt.close(fig)

# ---------------------------------------------------------------- 3. boucle : regret contre
# promotions nuisibles
D = pd.read_csv(os.path.join(OUT, "analyse", "D_loop.csv"))
POL = {
    "P0_never": ("P0 never", GREY, "x"),
    "P1_current": ("P1 R0 + G0", RED, "o"),
    "P1_ct": ("P1ct R0 + G5 (real CT)", RED, "o"),
    "P2_periodic_naive": ("P2 periodic + naive", AMBER, "^"),
    "P3_proposed": ("P3 proposed", BLUE, "D"),
    "P4_periodic_noninf": ("P4 periodic + G3", TEAL, "s"),
}
TR = [
    ("D0", "stationary"),
    ("D1", "abrupt concept"),
    ("D2", "gradual concept"),
    ("D3", "gradual covariate"),
]
fig, axes = plt.subplots(2, 4, figsize=(6.8, 3.6))
for i, w in enumerate(["lr", "gbm"]):
    for j, (t, tl) in enumerate(TR):
        ax = axes[i, j]
        d = D[(D.tag == f"ibm-{w}-{t}") & (D.pi == 0.2)].set_index("policy")
        for p, (lab, colr, mk) in POL.items():
            ax.errorbar(
                d.loc[p, "harmful"],
                100 * d.loc[p, "regret"],
                yerr=196 * d.loc[p, "regret_se"],
                fmt=mk,
                color=colr,
                ms=4.5,
                lw=0.8,
                capsize=1.5,
                label=lab,
                mfc="white" if p in HOLLOW else colr,
            )
        ax.set_title(f"W-{w}, {tl}", fontsize=7.2)
        grid(ax)
        ax.tick_params(labelsize=6)
        if j == 0:
            ax.set_ylabel("regret (points)", fontsize=7)
        if i == 1:
            ax.set_xlabel("harmful promotions / run", fontsize=7)
handles, labels = axes[0, 0].get_legend_handles_labels()
fig.legend(
    handles,
    labels,
    loc="lower center",
    ncol=3,
    frameon=False,
    fontsize=7,
    bbox_to_anchor=(0.5, -0.01),
)
fig.tight_layout(rect=(0, 0.1, 1, 1))
fig.savefig(os.path.join(FIG, "loop_tradeoff.pdf"))
plt.close(fig)

# ---------------------------------------------------------------- 4. A/B : erreur de première
# espèce avec coups d'œil
C = pd.read_csv(os.path.join(OUT, "C_abtest.csv"))
c = C[C.per_day != 147]
fig, axes = plt.subplots(1, 2, figsize=(6.0, 2.2))
for ax, (truth, ttl, yl) in zip(
    axes,
    [
        ("H0", "no true difference: false positives", "type-I error"),
        ("H1_mde", "true difference = MDE 0.03: power", "power"),
    ],
    strict=True,
):
    d = c[c.truth == truth].set_index("per_day")
    x = np.arange(len(d))
    for k, (col, lab, colr, h) in enumerate(
        [
            ("fixed", "fixed horizon (pipeline)", BLUE, None),
            ("peek", "daily peeking", RED, "////"),
            ("msprt", "mSPRT (always valid)", TEAL, "..."),
        ]
    ):
        ax.bar(
            x + (k - 1) * 0.27,
            d[col],
            0.26,
            color=colr,
            hatch=h,
            edgecolor="white",
            linewidth=0.5,
            label=lab,
        )
    if truth == "H0":
        ax.axhline(0.05, color=INK, lw=0.8, ls="--")
        ax.text(-0.45, 0.065, "α = 0.05", fontsize=6.5, ha="left")
    ax.set_xticks(x)
    ax.set_xticklabels([f"{p}/day" for p in d.index])
    grid(ax)
    ax.set_title(ttl)
    ax.set_ylabel(yl)
axes[0].legend(
    loc="upper right",
    frameon=True,
    facecolor="white",
    edgecolor="none",
    framealpha=0.9,
    fontsize=6.3,
)
fig.tight_layout()
fig.savefig(os.path.join(FIG, "abtest.pdf"))
plt.close(fig)
print("figures écrites dans", FIG)

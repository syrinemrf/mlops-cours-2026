"""Figures de l'étape 2 (PDF vectoriels). Usage : python figs2.py out2 figs

Mêmes couleurs par entité que figs.py : règles du pipeline en rouge (porte CT creuse), règle
proposée en bleu, comparaison naïve en ambre, variantes en vert d'eau ; la porte shadow est en
noir, avec son propre marqueur.
"""

import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker
import pandas as pd

OUT, FIG = sys.argv[1], sys.argv[2]
AN = os.path.join(OUT, "analyse")
RED, BLUE, TEAL, AMBER, GREY, INK = "#B42814", "#2B5CAB", "#00A383", "#E0A100", "#8C8C8C", "#1A1A1A"
plt.rcParams.update(
    {
        "font.family": "serif",
        "font.size": 8,
        "axes.labelsize": 8,
        "axes.titlesize": 8,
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
HOLLOW = {"G5_ct", "P1_ct"}


def grid(ax):
    ax.grid(axis="y", color="#E6E6E6", lw=0.6)
    ax.set_axisbelow(True)


# ---------------------------------------------------------------- portes sur jeux réels
R = pd.read_csv(os.path.join(AN, "R_gates.csv"))
SETS = [("bank", "Bank"), ("taiwan", "Credit"), ("adult", "Adult")]
fig, axes = plt.subplots(2, 3, figsize=(6.8, 3.9), sharex=True, sharey=True)
for j, (ds, name) in enumerate(SETS):
    r = R[R.tag == f"{ds}-real"]
    h = r[r.scen.isin(["R3_faulty_join", "R4_label_loss"])]
    # moyenne pondérée par le nombre de challengers nuisibles de chaque scénario
    harm = {
        g: h.groupby("n_test").apply(
            lambda q, g=g: (q[g + "_harm"] * q.n_harm).sum() / q.n_harm.sum(), include_groups=False
        )
        for g in GATE
    }
    more = r[r.scen == "R5_more_data"].set_index("n_test")
    for i in range(2):
        ax = axes[i, j]
        for g, (lab, colr, mk, ls) in GATE.items():
            y = harm[g] if i == 0 else more[g + "_promote"]
            ax.plot(
                y.index,
                y.values,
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
        ttl = (
            f"{name}: harmful" if i == 0 else f"{name}: 4× data ({more.true_dauc.iloc[0]:+.3f} AUC)"
        )
        ax.set_title(ttl, fontsize=7.4)
        if j == 0:
            ax.set_ylabel("promotion probability")
        if i == 1:
            ax.set_xlabel("test rows")
handles, labels = axes[0, 0].get_legend_handles_labels()
fig.legend(handles, labels, loc="lower center", ncol=3, frameon=False, bbox_to_anchor=(0.5, -0.005))
fig.tight_layout(rect=(0, 0.09, 1, 1))
fig.savefig(os.path.join(FIG, "gates_real.pdf"))
plt.close(fig)

# ---------------------------------------------------------------- boucle corrigée
D = pd.read_csv(os.path.join(AN, "D2_loop.csv"))
POL = {
    "P0_never": ("P0 never", GREY, "x"),
    "P1_current": ("P1 R0 + G0", RED, "o"),
    "P1_ct": ("P1ct R0 + G5 (deployed)", RED, "o"),
    "P2_periodic_naive": ("P2 quarterly + G1", AMBER, "^"),
    "P3_proposed": ("P3 R1 or R3 + G3", BLUE, "D"),
    "P4_periodic_noninf": ("P4 quarterly + G3", TEAL, "s"),
    "P5_shadow": ("P5 quarterly + shadow", INK, "v"),
}
TR = [
    ("D0", "stationary"),
    ("D1", "abrupt concept"),
    ("D2", "gradual concept"),
    ("D3", "gradual covariate"),
]


def loop_fig(data, worlds, fname):
    """Par monde, trajectoires réunies : écart de regret avec « jamais ré-entraîner » et
    promotions nuisibles par run (intervalles à 95 %)."""
    order = list(POL)[1:][::-1]
    fig, axes = plt.subplots(len(worlds), 2, figsize=(6.6, 1.55 * len(worlds) + 0.5), squeeze=False)
    for i, w in enumerate(worlds):
        d = D[(D.data == data) & (D.world == w) & (D.traj == "all") & (D.pi == 0.2)]
        d = d.set_index("policy")
        for k, p in enumerate(order):
            lab, colr, mk = POL[p]
            mfc = "white" if p in HOLLOW else colr
            axes[i, 0].errorbar(
                100 * d.loc[p, "d_regret_vs_P0"],
                k,
                xerr=196 * d.loc[p, "d_regret_vs_P0_se"],
                fmt=mk,
                color=colr,
                ms=5,
                lw=1,
                capsize=2,
                mfc=mfc,
            )
            x = d.loc[p, "harmful_per_run"]
            axes[i, 1].errorbar(
                x,
                k,
                xerr=[[x - d.loc[p, "harmful_lo"]], [d.loc[p, "harmful_hi"] - x]],
                fmt=mk,
                color=colr,
                ms=5,
                lw=1,
                capsize=2,
                mfc=mfc,
            )
            axes[i, 1].text(
                d.loc[p, "harmful_hi"] + 0.008,
                k,
                f"{int(d.loc[p, 'harmful_total'])}",
                va="center",
                fontsize=6.5,
            )
        axes[i, 0].axvline(0, color=GREY, lw=0.8, ls=":")
        axes[i, 0].set_yticks(range(len(order)))
        axes[i, 0].set_yticklabels([POL[p][0] for p in order])
        axes[i, 1].set_yticks(range(len(order)))
        axes[i, 1].set_yticklabels([])
        for ax in axes[i]:
            ax.grid(axis="x", color="#E6E6E6", lw=0.6)
            ax.set_axisbelow(True)
            ax.set_ylim(-0.6, len(order) - 0.4)
        axes[i, 1].set_xlim(-0.01, 0.33)
        axes[i, 0].set_title(f"W-{w}: regret vs. never retraining (points)")
        axes[i, 1].set_title(f"W-{w}: harmful promotions per run")
    axes[-1, 0].set_xlabel("lower is better")
    axes[-1, 1].set_xlabel("lower is better")
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, fname))
    plt.close(fig)


loop_fig("ibm", ["lr", "gbm"], "loop2_tradeoff.pdf")
print("figures écrites dans", FIG)

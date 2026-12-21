"""Figures de l'article, tracées uniquement depuis les résultats enregistrés."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib
import matplotlib.ticker

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from common import ROOT

INK, MUTED, GRID, BLUE, ORANGE = "#191919", "#666666", "#e6e6e6", "#257de0", "#f47230"
LABELS = {
    "xgb_smote": "XGBoost + SMOTE (Jia)",
    "xgb": "XGBoost seul",
    "xgb_sigmoid": "XGBoost calibré",
    "plugin": "Logistique calibrée",
    "full": "Logistique calibrée + apprentissage",
}
OUT = ROOT / "docs" / "research" / "figures"
plt.rcParams.update(
    {"font.family": "DejaVu Sans", "font.size": 9, "text.color": INK, "axes.labelcolor": MUTED}
)


def clean(ax):
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, colors=MUTED)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def coverage(result: dict) -> None:
    """Couverture réelle des intervalles à 90 %, par méthode et par jeu."""

    def merged(main: str, ablation: str, scenario: str | None = None) -> dict:
        part = result[main][scenario] if scenario else result[main]
        return part | result[f"{ablation} {scenario}" if scenario else ablation]

    panels = [
        ("IBM HR (9 métiers)", merged("ibm", "ablation_ibm")),
        ("HR_comma_sep (10 départements)", merged("comma", "ablation_comma")),
    ]
    for world, name in (("logistic", "monde logistique"), ("trees", "monde arbres")):
        for scenario in ("sans choc", "avec choc"):
            part = merged(f"simulation_{world}", f"ablation_{world}", scenario)
            panels.append((f"Simulé, {name},\n{scenario}", part))
    fig, axes = plt.subplots(2, 3, figsize=(9.5, 5.4), sharex=True, sharey=True)
    low = min(p[m]["couverture"] for _, p in panels for m in LABELS)
    for ax, (title, part) in zip(axes.flat, panels, strict=False):
        clean(ax)
        ax.axvline(0.9, color=MUTED, linewidth=1, linestyle=(0, (4, 3)))
        for i, method in enumerate(reversed(LABELS)):
            value = part[method]["couverture"]
            ax.plot(value, i, "o", color=BLUE, markersize=8, markeredgecolor="white")
            ax.annotate(
                f"{100 * value:.0f} %",
                (value, i),
                xytext=(0, 7),
                textcoords="offset points",
                ha="center",
                fontsize=8,
                bbox={"facecolor": "white", "edgecolor": "none", "pad": 0.6},
            )
        ax.set_title(title, fontsize=9, loc="left", color=INK)
        ax.set_yticks(range(len(LABELS)), [LABELS[m] for m in reversed(LABELS)], color=INK)
        ax.set_ylim(-0.5, len(LABELS) - 0.3)
        ax.set_xlim(max(0, low - 0.08), 1.03)
        ax.xaxis.set_major_formatter(lambda v, _: f"{100 * v:.0f} %")
    for ax in axes.flat[len(panels) :]:
        ax.set_visible(False)
    fig.supxlabel(
        "Groupes dont le total observé tombe dans l'intervalle (objectif : 90 %)",
        fontsize=9,
        color=MUTED,
    )
    fig.tight_layout()
    fig.savefig(OUT / "couverture.png", dpi=170)


def intervals(run: Path) -> None:
    """Un découpage fixé d'avance (répétition 0, pli 0) : intervalle et observé par métier."""
    frame = pd.read_csv(run / "ibm_r0f0.csv")
    fig, axes = plt.subplots(1, 2, figsize=(9.5, 3.6), sharex=True, sharey=True)
    order = frame[frame["method"] == "full"].sort_values("observed")["group"].tolist()
    for ax, method in zip(axes, ("jia", "full"), strict=True):
        clean(ax)
        part = frame[frame["method"] == method].set_index("group").loc[order]
        rows = range(len(part))
        ax.hlines(
            rows,
            part["low"],
            part["high"],
            color=BLUE,
            linewidth=5,
            alpha=0.35,
            label="intervalle à 90 %",
        )
        ax.plot(
            part["expected"],
            rows,
            "|",
            color=BLUE,
            markersize=11,
            markeredgewidth=2,
            label="attendus",
        )
        ax.plot(
            part["observed"],
            rows,
            "o",
            color=ORANGE,
            markersize=8,
            markeredgecolor="white",
            label="observés",
        )
        ax.set_yticks(rows, [f"{g} ({n})" for g, n in part["n"].items()], color=INK)
        title = "XGBoost + SMOTE (Jia)" if method == "jia" else LABELS[method]
        ax.set_title(title, fontsize=9, loc="left", color=INK)
        ax.set_xlabel("Départs")
        ax.xaxis.set_major_locator(matplotlib.ticker.MultipleLocator(5))
    axes[1].legend(frameon=False, fontsize=8, loc="lower right")
    fig.tight_layout()
    fig.savefig(OUT / "intervalles-par-metier.png", dpi=170)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    coverage(json.loads((ROOT / "reports" / "research" / "intervals.json").read_text()))
    intervals(args.run)
    print("->", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Analyse de preregistration2.md : couverture, score d'intervalle et erreur d'effectif."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd
from analyze import holm, nadeau_bengio
from common import write_json

KEYS = ["repeat", "fold"]


def per_fold(frame: pd.DataFrame) -> pd.DataFrame:
    """Une ligne par pli et par méthode."""
    frame = frame.assign(gap=(frame["expected"] - frame["observed"]).abs())
    grouped = frame.groupby([*KEYS, "method"])
    table = grouped.agg(
        couverture=("covered", "mean"),
        winkler=("winkler", "mean"),
        gap=("gap", "sum"),
        n=("n", "sum"),
    )
    table["erreur_effectif"] = table["gap"] / table["n"]
    table["ecart_couverture"] = (table["couverture"] - 0.90).abs()
    return table.drop(columns=["gap", "n"])


def summary(frame: pd.DataFrame) -> dict:
    frame = frame.assign(width=frame["high"] - frame["low"])
    table = per_fold(frame).groupby("method").mean()
    table["largeur_moyenne"] = frame.groupby("method")["width"].mean()
    table["couverture"] = frame.groupby("method")["covered"].mean()
    return table.round(4).to_dict(orient="index")


def contrast(folds: pd.DataFrame, column: str, a: str, b: str) -> dict:
    wide = folds[column].unstack("method")
    return nadeau_bengio((wide[a] - wide[b]).to_numpy())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", type=Path, required=True)
    args = parser.parse_args()

    def read(pattern: str, expected: int) -> pd.DataFrame | None:
        files = sorted(args.run.glob(pattern))
        if not files:
            return None
        if len(files) != expected:
            raise SystemExit(f"{pattern} : {len(files)}/{expected} fichiers")
        return pd.concat([pd.read_csv(f) for f in files])

    ibm = read("ibm_*.csv", 20)
    folds = per_fold(ibm)
    primary = {
        "H4": contrast(folds, "winkler", "full", "jia"),
        "H5": contrast(folds, "erreur_effectif", "group", "plugin"),
        "H6": contrast(folds, "ecart_couverture", "full", "jia"),
    }
    adjusted = holm({k: v["p"] for k, v in primary.items()})
    for name, entry in primary.items():
        entry["p_holm"] = adjusted[name]
        entry["soutenue"] = bool(entry["p_holm"] < 0.05 and entry["diff"] < 0)
    result = {
        "ibm": summary(ibm),
        "ibm_tau_moyen": float(ibm["tau"].mean()),
        "hypotheses": primary,
        "exploratoire_winkler_full_moins_plugin": contrast(folds, "winkler", "full", "plugin"),
        "ibm_couverture_par_metier": ibm.groupby(["group", "method"])["covered"]
        .mean()
        .unstack()
        .round(2)
        .to_dict(orient="index"),
    }
    comma = read("comma_*.csv", 10)
    if comma is not None:
        result["comma"] = summary(comma)
        result["comma_tau_moyen"] = float(comma["tau"].mean())
    for world in ("logistic", "trees"):
        sims = read(f"sim_{world}_*.csv", 100)
        if sims is not None:
            sims = sims.assign(repeat=0, fold=sims["draw"])
            result[f"simulation_{world}"] = {
                s: summary(part) for s, part in sims.groupby("scenario")
            }
    print("->", write_json("intervals.json", result))
    for key, value in result.items():
        if isinstance(value, dict) and key not in ("hypotheses",):
            print(f"\n## {key}")
            parts = value if key.startswith("simulation") else {"": value}
            for label, part in parts.items():
                print(label)
                print(pd.DataFrame(part).T.to_string())
    for name, entry in primary.items():
        print(name, {k: v for k, v in entry.items()})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

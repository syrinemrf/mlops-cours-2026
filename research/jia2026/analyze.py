"""Analyse de l'expérience préenregistrée (docs/research/preregistration.md)."""

from __future__ import annotations

import argparse
import os
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
from common import encode, load_source, write_json
from scipy.stats import spearmanr, t
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    log_loss,
    roc_auc_score,
)

DRAWS = 2000
GROUPS = ("JobRole", "Department", "Age")


def load_run(folder: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    files = sorted(folder.glob("r*f*.pkl"))
    if len(files) != 20:
        raise SystemExit(f"expérience incomplète : {len(files)}/20 plis")
    parts = [pd.read_pickle(f) for f in files]
    return pd.concat([p for p, _ in parts]), pd.concat([i for _, i in parts])


def to_matrix(preds: pd.DataFrame, n: int) -> dict:
    """variante -> tableau (répétition, salarié) des probabilités hors pli."""
    out = {}
    for key, part in preds.groupby(["model", "treatment", "calibration"]):
        table = part.pivot(index="repeat", columns="row", values="p")
        assert table.shape == (4, n) and not table.isna().any().any()
        out["/".join(key)] = table.to_numpy()
    return out


def headcount_error(p: np.ndarray, y: np.ndarray, member: np.ndarray, w=None) -> float:
    """Somme sur les groupes de |attendus - observés| / N, moyenne des répétitions.

    `member` : matrice indicatrice (groupe, salarié) ; `w` : poids entiers du bootstrap.
    """
    w = np.ones(len(y)) if w is None else w
    gaps = ((p - y) * w) @ member.T
    return float(np.abs(gaps).sum(axis=1).mean() / w.sum())


def membership(values: pd.Series) -> np.ndarray:
    return pd.get_dummies(values, dtype=float).to_numpy().T


def stratified_weights(y: np.ndarray, rng) -> np.ndarray:
    w = np.zeros(len(y))
    for cls in (0, 1):
        idx = np.flatnonzero(y == cls)
        w += np.bincount(rng.choice(idx, len(idx)), minlength=len(y))
    return w


def holm(p_values: dict) -> dict:
    ordered, previous, out = sorted(p_values, key=p_values.get), 0.0, {}
    for rank, name in enumerate(ordered):
        previous = max(previous, min(1.0, p_values[name] * (len(ordered) - rank)))
        out[name] = previous
    return out


def nadeau_bengio(diff: np.ndarray, test_over_train: float = 0.25) -> dict:
    """Test apparié sur des plis qui se recouvrent (variance corrigée)."""
    n = len(diff)
    se = np.sqrt((1 / n + test_over_train) * diff.var(ddof=1))
    stat = diff.mean() / se
    half = t.ppf(0.975, n - 1) * se
    return {
        "diff": diff.mean(),
        "ic95": [diff.mean() - half, diff.mean() + half],
        "p": 2 * t.sf(abs(stat), n - 1),
    }


def rank_tables(imps: pd.DataFrame) -> dict:
    out = {}
    for key, part in imps.groupby(["model", "treatment"]):
        out["/".join(key)] = part.pivot(
            index=["repeat", "fold"], columns="feature", values="importance"
        )
    return out


def leave_one_out_agreement(table: pd.DataFrame) -> np.ndarray:
    """Spearman entre chaque réentraînement et le rang moyen des autres."""
    ranks = table.rank(axis=1).to_numpy()
    total = ranks.sum(axis=0)
    return np.array([spearmanr(r, total - r).statistic for r in ranks])


def stability(table: pd.DataFrame, k: int = 5) -> dict:
    tops = [set(row.nlargest(k).index) for _, row in table.iterrows()]
    pairs = list(combinations(range(len(tops)), 2))
    rho = [spearmanr(table.iloc[a], table.iloc[b]).statistic for a, b in pairs]
    return {
        "spearman_moyen": np.mean(rho),
        f"jaccard_top{k}": np.mean(
            [len(tops[a] & tops[b]) / len(tops[a] | tops[b]) for a, b in pairs]
        ),
        "top5_moyen": table.rank(axis=1, ascending=False).mean().nsmallest(k).index.tolist(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", type=Path, default=os.environ.get("JIA_SOURCE"))
    parser.add_argument("--run", type=Path, required=True)
    args = parser.parse_args()

    source = load_source(args.source)
    y = encode(source)[1].to_numpy()
    preds, imps = load_run(args.run)
    P = to_matrix(preds, len(y))
    groups = {
        "JobRole": source["JobRole"],
        "Department": source["Department"],
        "Age": pd.cut(source["Age"], [0, 30, 40, 50, 100]).astype(str),
    }
    members = {name: membership(values) for name, values in groups.items()}

    table = {}
    for key, p in P.items():
        per_repeat = {
            "roc_auc": [roc_auc_score(y, q) for q in p],
            "average_precision": [average_precision_score(y, q) for q in p],
            "brier": [brier_score_loss(y, q) for q in p],
            "log_loss": [log_loss(y, np.clip(q, 1e-6, 1 - 1e-6)) for q in p],
            "attendus_sur_observes": [q.sum() / y.sum() for q in p],
        }
        table[key] = {m: float(np.mean(v)) for m, v in per_repeat.items()} | {
            f"erreur_effectif_{g}": headcount_error(p, y, members[g]) for g in GROUPS
        }

    # Référence : un modèle qui prédit la prévalence à tout le monde
    flat = np.full((1, len(y)), y.mean())
    table["prevalence"] = {"brier": brier_score_loss(y, flat[0])} | {
        f"erreur_effectif_{g}": headcount_error(flat, y, members[g]) for g in GROUPS
    }

    # Bootstrap apparié : mêmes tirages pour toutes les variantes
    contrasts = {
        f"{model}: {name}": (f"{model}/{a}", f"{model}/{b}")
        for model in ("XGBoost", "LogisticRegression")
        for name, a, b in (
            ("none/raw - smote/raw", "none/raw", "smote/raw"),
            ("smote/sigmoid - smote/raw", "smote/sigmoid", "smote/raw"),
            ("none/sigmoid - none/raw", "none/sigmoid", "none/raw"),
            ("weight/raw - smote/raw", "weight/raw", "smote/raw"),
        )
    }
    contrasts["LR none/raw - XGB none/raw"] = ("LogisticRegression/none/raw", "XGBoost/none/raw")
    rng, member = np.random.default_rng(0), members["JobRole"]
    draws = {name: np.empty(DRAWS) for name in contrasts}
    needed = {k for pair in contrasts.values() for k in pair}
    for i in range(DRAWS):
        w = stratified_weights(y, rng)
        err = {k: headcount_error(P[k], y, member, w) for k in needed}
        for name, (a, b) in contrasts.items():
            draws[name][i] = err[a] - err[b]
    tests = {}
    for name, (a, b) in contrasts.items():
        d = draws[name]
        tail = min((d <= 0).mean(), (d >= 0).mean())
        tests[name] = {
            "diff": table[a]["erreur_effectif_JobRole"] - table[b]["erreur_effectif_JobRole"],
            "ic95": np.percentile(d, [2.5, 97.5]).tolist(),
            "p": min(1.0, 2 * max(tail, 1 / DRAWS)),
        }

    ranks = rank_tables(imps)
    agreement = {k: leave_one_out_agreement(v) for k, v in ranks.items()}
    h3 = nadeau_bengio(agreement["XGBoost/smote"] - agreement["XGBoost/none"])
    primary = {
        "H1": tests["XGBoost: none/raw - smote/raw"],
        "H2": tests["XGBoost: smote/sigmoid - smote/raw"],
        "H3": h3,
    }
    adjusted = holm({k: v["p"] for k, v in primary.items()})
    for name, entry in primary.items():
        entry["p_holm"] = adjusted[name]
        entry["soutenue"] = bool(entry["p_holm"] < 0.05 and entry["diff"] < 0)

    cross = [
        spearmanr(ranks["XGBoost/none"].iloc[i], ranks["LogisticRegression/none"].iloc[i]).statistic
        for i in range(20)
    ]
    result = {
        "variantes": table,
        "hypotheses_principales": primary,
        "contrastes_erreur_effectif_JobRole": tests,
        "stabilite_shap": {k: stability(v) for k, v in ranks.items()},
        "accord_xgboost_logistique_spearman": float(np.mean(cross)),
    }
    print("->", write_json("study.json", result))
    columns = ["roc_auc", "brier", "attendus_sur_observes", "erreur_effectif_JobRole"]
    print(pd.DataFrame(table).T[columns].round(4).to_string())
    for name, entry in primary.items():
        low, high = entry["ic95"]
        verdict = "soutenue" if entry["soutenue"] else "non soutenue"
        print(
            f"{name} : {entry['diff']:+.4f} [{low:+.4f} ; {high:+.4f}] "
            f"p Holm = {entry['p_holm']:.4f} -> {verdict}"
        )
    print(pd.DataFrame(result["stabilite_shap"]).T.to_string())
    print("Accord XGB / LR :", round(result["accord_xgboost_logistique_spearman"], 3))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

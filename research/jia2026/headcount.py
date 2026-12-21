"""Départs attendus par groupe, décomposés exactement par variable.

Pour un groupe G : attendus(G) = somme des p_i = N_G x base + somme des contributions des
variables. Les contributions sont des valeurs de Shapley calculées sur la **probabilité
calibrée** elle-même (et non sur le log-odds), au niveau des 30 variables d'origine. Elles sont
donc additives du salarié au service, puis à l'entreprise.

Estimation par permutations : la somme des contributions est exacte à chaque permutation
(somme télescopique) ; seule leur répartition entre variables a une erreur d'échantillonnage,
publiée avec le résultat.
"""

from __future__ import annotations

import argparse
import os
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from common import SEED, encode, load_source, parent_of, split, write_json
from sklearn.model_selection import GridSearchCV, StratifiedKFold, cross_val_predict
from study import GRID, build, fit_calibrators


def shapley(predict, X: np.ndarray, background: np.ndarray, blocks: list, n_perm: int, seed=SEED):
    """Contributions (permutation, ligne, bloc) et valeur de base de `predict`.

    Chaque permutation sert aussi à l'envers (variables antithétiques).
    """
    rng = np.random.default_rng(seed)
    n, b = len(X), len(background)
    refs = np.tile(background, (n, 1))
    base = float(predict(background).mean())
    phi = np.zeros((n_perm, n, len(blocks)))
    for k in range(n_perm):
        order = rng.permutation(len(blocks))
        for sequence in (order, order[::-1]):
            current = refs.copy()
            previous = np.full(n, base)
            for j in sequence:
                current[:, blocks[j]] = np.repeat(X[:, blocks[j]], b, axis=0)
                value = predict(current).reshape(n, b).mean(axis=1)
                phi[k, :, j] += (value - previous) / 2
                previous = value
    return phi, base


def rollup(phi: np.ndarray, groups: pd.Series, features: list[str]) -> pd.DataFrame:
    """Contributions additionnées par groupe (en nombre de départs)."""
    return pd.DataFrame(phi, columns=features).groupby(np.asarray(groups)).sum()


def calibrated_model(name: str, treatment: str, X, y):
    """Modèle réglé sur le train puis calibré (sigmoïde) sur des prédictions hors pli."""
    inner = StratifiedKFold(3, shuffle=True, random_state=SEED)
    cal = StratifiedKFold(5, shuffle=True, random_state=SEED + 1)
    search = GridSearchCV(build(name, treatment, y, SEED), GRID[name], scoring="roc_auc", cv=inner)
    model = search.fit(X, y).best_estimator_
    oof = cross_val_predict(model, X, y, cv=cal, method="predict_proba")[:, 1]
    sigmoid = fit_calibrators(oof, y)["sigmoid"]
    columns = list(X.columns)

    def predict(values: np.ndarray) -> np.ndarray:
        return sigmoid(model.predict_proba(pd.DataFrame(values, columns=columns))[:, 1])

    return predict


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", type=Path, default=os.environ.get("JIA_SOURCE"))
    parser.add_argument("--model", default="LogisticRegression", choices=list(GRID))
    parser.add_argument("--treatment", default="none")
    parser.add_argument("--permutations", type=int, default=20)
    parser.add_argument("--background", type=int, default=50)
    args = parser.parse_args()
    warnings.filterwarnings("ignore")

    source = load_source(args.source)
    X, y = encode(source)
    X_tr, X_te, y_tr, y_te = split(X, y)
    predict = calibrated_model(args.model, args.treatment, X_tr, y_tr)

    features = sorted({parent_of(c) for c in X.columns})
    parents = np.array([parent_of(c) for c in X.columns])
    blocks = [np.flatnonzero(parents == f) for f in features]
    background = X_tr.sample(args.background, random_state=SEED).to_numpy(float)
    phi_k, base = shapley(predict, X_te.to_numpy(float), background, blocks, args.permutations)
    phi = phi_k.mean(axis=0)
    p = predict(X_te.to_numpy(float))
    residual = float(np.abs(base + phi.sum(axis=1) - p).max())

    audit = source.loc[y_te.index]
    result = {
        "modele": args.model,
        "traitement": args.treatment,
        "calibration": "sigmoid",
        "base": base,
        "residu_additivite_max": residual,
        "groupes": {},
    }
    for level in ("Department", "JobRole"):
        table = rollup(phi, audit[level], features)
        se = np.stack([rollup(q, audit[level], features).to_numpy() for q in phi_k])
        se = pd.DataFrame(
            se.std(axis=0, ddof=1) / np.sqrt(len(phi_k)), index=table.index, columns=features
        )
        size = audit[level].value_counts()
        for group, row in table.iterrows():
            mask = (audit[level] == group).to_numpy()
            top = row.reindex(row.abs().sort_values(ascending=False).index)[:5]
            result["groupes"][f"{level}={group}"] = {
                "salaries": int(size[group]),
                "departs_observes": int(y_te[mask].sum()),
                "departs_attendus": float(p[mask].sum()),
                "reference": float(size[group] * base),
                "principales_contributions": {
                    f: {"departs": float(v), "erreur_type": float(se.loc[group, f])}
                    for f, v in top.items()
                },
            }
    total = phi.sum()
    for level in ("Department", "JobRole"):
        assert abs(rollup(phi, audit[level], features).to_numpy().sum() - total) < 1e-8
    print("->", write_json(f"headcount_{args.model}_{args.treatment}.json", result))
    print(f"résidu d'additivité maximal : {residual:.1e}")
    for name, g in result["groupes"].items():
        motifs = ", ".join(
            f"{f} {v['departs']:+.1f}±{v['erreur_type']:.1f}"
            for f, v in list(g["principales_contributions"].items())[:3]
        )
        print(
            f"{name:<38} n={g['salaries']:<4} observés {g['departs_observes']:<3} "
            f"attendus {g['departs_attendus']:5.1f} (référence {g['reference']:5.1f}) : {motifs}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

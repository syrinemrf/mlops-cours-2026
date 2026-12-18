"""Couverture des intervalles quand les vraies probabilités sont connues (preregistration2.md)."""

from __future__ import annotations

import argparse
import os
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from common import AUTHOR_BEST, encode, load_source, pipeline
from intervals import base_model, predict_all, score, to_logit
from scipy.optimize import brentq
from scipy.special import expit
from sklearn.model_selection import StratifiedKFold, cross_val_predict, train_test_split

SHOCK = 0.5


def true_logits(world: str, X, y) -> np.ndarray:
    """Probabilités « vraies » du monde simulé, ramenées à la prévalence observée."""
    if world == "logistic":
        eta = to_logit(base_model(0.1).fit(X, y).predict_proba(X)[:, 1])
    else:
        # Prédictions hors pli : celles du train seraient presque 0 ou 1
        model = pipeline("XGBoost", 0, smote=False, **AUTHOR_BEST["XGBoost"])
        cv = StratifiedKFold(5, shuffle=True, random_state=0)
        eta = to_logit(cross_val_predict(model, X, y, cv=cv, method="predict_proba")[:, 1])
    shift = brentq(lambda s: expit(eta + s).mean() - y.mean(), -5, 5)
    return eta + shift


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", type=Path, default=os.environ.get("JIA_SOURCE"))
    parser.add_argument("--world", choices=["logistic", "trees"], required=True)
    parser.add_argument("--draws", type=int, default=100)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    warnings.filterwarnings("ignore")
    args.out.mkdir(parents=True, exist_ok=True)
    source = load_source(args.source)
    X, y_real = encode(source)
    groups = source["JobRole"].to_numpy(str)
    names = sorted(set(groups))
    eta = true_logits(args.world, X, y_real.to_numpy())
    for draw in range(args.draws):
        path = args.out / f"sim_{args.world}_{draw:03d}.csv"
        if path.exists():
            continue
        rng = np.random.default_rng(5000 + draw)
        y = (rng.random(len(eta)) < expit(eta)).astype(int)
        tr, te = train_test_split(np.arange(len(y)), test_size=0.2, stratify=y, random_state=draw)
        result = predict_all(X.iloc[tr], y[tr], groups[tr], X.iloc[te], groups[te], 9000 + draw)
        shock = dict(zip(names, rng.normal(0, SHOCK, len(names)), strict=True))
        moved = eta[te] + np.array([shock[g] for g in groups[te]])
        rows = []
        for label, logits in (("sans choc", eta[te]), ("avec choc", moved)):
            future = (rng.random(len(te)) < expit(logits)).astype(int)
            rows += [r | {"scenario": label} for r in score(result, future, groups[te])]
        pd.DataFrame(rows).assign(world=args.world, draw=draw).to_csv(path, index=False)
    print(f"{args.world} : terminé")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Ablation exploratoire (non préenregistrée) : d'où vient la sous-couverture de la méthode Jia ?

Mêmes découpages, mêmes tirages et même intervalle de Poisson-binomiale que `intervals.py` et
`simulate.py` ; seul change le calcul des probabilités de XGBoost (SMOTE ou non, sigmoïde ou non).
"""

from __future__ import annotations

import argparse
import os
import warnings
from pathlib import Path

import intervals
import numpy as np
import pandas as pd
from common import AUTHOR_BEST, encode, load_source, pipeline
from intervals import SAMPLES, draw_counts, load_dataset, score, to_logit
from scipy.special import expit
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_predict, train_test_split

from simulate import SHOCK, true_logits

VARIANTS = ("xgb", "xgb_sigmoid", "xgb_smote", "xgb_smote_sigmoid")


def variants(X_tr, y_tr, X_te, g_te, seed: int) -> dict:
    out = {"tau": 0.0}
    for smote in (False, True):
        name = "xgb_smote" if smote else "xgb"

        def build(with_smote=smote):
            return pipeline("XGBoost", seed, smote=with_smote, **AUTHOR_BEST["XGBoost"])

        raw = to_logit(build().fit(X_tr, y_tr).predict_proba(X_te)[:, 1])
        cv = StratifiedKFold(5, shuffle=True, random_state=seed)
        oof = cross_val_predict(build(), X_tr, y_tr, cv=cv, method="predict_proba")[:, 1]
        sigmoid = LogisticRegression(C=1e6).fit(to_logit(oof)[:, None], y_tr)
        for key, eta in (
            (name, raw),
            (f"{name}_sigmoid", sigmoid.decision_function(raw[:, None])),
        ):
            out[key] = draw_counts(eta, g_te, {}, np.random.default_rng(seed), SAMPLES)
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--part", choices=["ibm", "comma", "logistic", "trees"], required=True)
    parser.add_argument("--source", type=Path, default=os.environ.get("JIA_SOURCE"))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    warnings.filterwarnings("ignore")
    intervals.METHODS = VARIANTS  # `score` parcourt cette liste
    rows = []
    if args.part in ("ibm", "comma"):
        X, y, g = load_dataset(args.part, args.source)
        for repeat in range(4 if args.part == "ibm" else 2):
            cv = StratifiedKFold(5, shuffle=True, random_state=10 + repeat)
            for fold, (tr, te) in enumerate(cv.split(X, y)):
                seed = 1000 + 100 * repeat + fold
                result = variants(X.iloc[tr], y[tr], X.iloc[te], g[te], seed)
                rows += [r | {"repeat": repeat, "fold": fold} for r in score(result, y[te], g[te])]
    else:
        source = load_source(args.source)
        X, y_real = encode(source)
        groups = source["JobRole"].to_numpy(str)
        names = sorted(set(groups))
        eta = true_logits(args.part, X, y_real.to_numpy())
        for draw in range(100):  # même suite de tirages que simulate.py
            rng = np.random.default_rng(5000 + draw)
            y = (rng.random(len(eta)) < expit(eta)).astype(int)
            index = np.arange(len(y))
            tr, te = train_test_split(index, test_size=0.2, stratify=y, random_state=draw)
            result = variants(X.iloc[tr], y[tr], X.iloc[te], groups[te], 9000 + draw)
            shock = dict(zip(names, rng.normal(0, SHOCK, len(names)), strict=True))
            moved = eta[te] + np.array([shock[g] for g in groups[te]])
            for label, logits in (("sans choc", eta[te]), ("avec choc", moved)):
                future = (rng.random(len(te)) < expit(logits)).astype(int)
                extra = {"scenario": label, "repeat": 0, "fold": draw}
                rows += [r | extra for r in score(result, future, groups[te])]
    path = args.out / f"ablation_{args.part}.csv"
    pd.DataFrame(rows).to_csv(path, index=False)
    print("->", path, len(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

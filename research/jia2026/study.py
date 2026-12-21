"""Expérience préenregistrée : déséquilibre, calibration et stabilité des explications.

Un pli externe = un fichier de points de reprise ; relancer la commande reprend où elle en était.
"""

from __future__ import annotations

import argparse
import os
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from common import encode, estimator, load_source, parent_of, pipeline
from joblib import Parallel, delayed
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV, StratifiedKFold, cross_val_predict
from xgboost import DMatrix

GRID = {
    "XGBoost": {
        "clf__max_depth": [3, 5],
        "clf__learning_rate": [0.05, 0.1],
        "clf__n_estimators": [200, 400],
    },
    "LogisticRegression": {"clf__C": [0.01, 0.1, 1, 10], "clf__penalty": ["l1", "l2"]},
}
FIXED = {"XGBoost": {"subsample": 0.8, "colsample_bytree": 0.8}, "LogisticRegression": {}}
TREATMENTS = ("none", "smote", "weight")
REPEATS, FOLDS = 4, 5


def build(name: str, treatment: str, y, seed: int):
    model = pipeline(name, seed, smote=treatment == "smote", **FIXED[name])
    if treatment == "weight":
        if name == "XGBoost":
            model.set_params(clf__scale_pos_weight=float((y == 0).sum() / (y == 1).sum()))
        else:
            model.set_params(clf__class_weight="balanced")
    return model


def _logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def fit_calibrators(p, y) -> dict:
    """Calibrateurs appris sur des prédictions hors pli, à prévalence naturelle."""
    sigmoid = LogisticRegression(C=1e6).fit(_logit(p).reshape(-1, 1), y)
    isotonic = IsotonicRegression(out_of_bounds="clip", y_min=0, y_max=1).fit(p, y)
    return {
        "raw": lambda q: q,
        "sigmoid": lambda q: sigmoid.predict_proba(_logit(q).reshape(-1, 1))[:, 1],
        "isotonic": isotonic.predict,
    }


def importances(model, X_train, X_test) -> pd.Series:
    """|SHAP| moyen par variable d'origine (one-hot sommées d'abord), en log-odds."""
    clf = model.named_steps["clf"]
    if "scaler" in model.named_steps:
        # Modèle linéaire : phi = coef x (x - moyenne du train naturel)
        scaler = model.named_steps["scaler"]
        z, base = scaler.transform(X_test), scaler.transform(X_train).mean(axis=0)
        phi = (z - base) * clf.coef_[0]
    else:
        phi = clf.get_booster().predict(DMatrix(X_test), pred_contribs=True)[:, :-1]
    grouped = pd.DataFrame(phi, columns=X_test.columns).T.groupby(parent_of).sum().T
    return grouped.abs().mean()


def run_fold(X, y, repeat: int, fold: int, out: Path) -> None:
    path = out / f"r{repeat}f{fold}.pkl"
    if path.exists():
        return
    start = time.monotonic()
    warnings.filterwarnings("ignore")
    outer = StratifiedKFold(FOLDS, shuffle=True, random_state=repeat)
    tr, te = list(outer.split(X, y))[fold]
    X_tr, y_tr, X_te = X.iloc[tr], y.iloc[tr], X.iloc[te]
    seed = 100 * repeat + fold
    inner = StratifiedKFold(3, shuffle=True, random_state=seed)
    cal = StratifiedKFold(5, shuffle=True, random_state=seed + 1)
    preds, imps = [], []
    for name in GRID:
        for treatment in TREATMENTS:
            search = GridSearchCV(
                build(name, treatment, y_tr, seed), GRID[name], scoring="roc_auc", cv=inner
            ).fit(X_tr, y_tr)
            model = search.best_estimator_
            oof = cross_val_predict(model, X_tr, y_tr, cv=cal, method="predict_proba")[:, 1]
            raw = model.predict_proba(X_te)[:, 1]
            for calibration, apply in fit_calibrators(oof, y_tr).items():
                preds.append(
                    pd.DataFrame(
                        {
                            "row": te,
                            "repeat": repeat,
                            "fold": fold,
                            "model": name,
                            "treatment": treatment,
                            "calibration": calibration,
                            "p": apply(raw),
                        }
                    )
                )
            imps.append(
                importances(model, X_tr, X_te)
                .rename("importance")
                .rename_axis("feature")
                .reset_index()
                .assign(repeat=repeat, fold=fold, model=name, treatment=treatment)
            )
    pd.to_pickle((pd.concat(preds), pd.concat(imps)), path)
    print(f"r{repeat}f{fold} : {time.monotonic() - start:.0f} s", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", type=Path, default=os.environ.get("JIA_SOURCE"))
    parser.add_argument("--out", type=Path, required=True, help="points de reprise (hors Git)")
    parser.add_argument("--jobs", type=int, default=3)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    from study import run_fold as task

    X, y = encode(load_source(args.source))
    assert estimator("XGBoost").n_jobs == 1  # le parallélisme est porté par les plis
    Parallel(n_jobs=args.jobs)(
        delayed(task)(X, y, r, f, args.out) for r in range(REPEATS) for f in range(FOLDS)
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

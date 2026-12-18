"""Reproduction de Jia (2026) et effet mesuré de deux défauts relevés dans son code.

Défaut 1 : les composants du pipeline sont partagés entre les plis, donc le modèle évalué sur
le test est celui du dernier pli (80 % du train), pas le réentraînement complet annoncé.
Défaut 2 : les groupes de l'audit d'équité sont lus sur les 441 premières lignes du fichier et
non sur les 441 lignes du test.
"""

from __future__ import annotations

import argparse
import json
import os
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from common import (
    AUTHOR_BEST,
    AUTHOR_XGB,
    GRIDS,
    OUT,
    SEED,
    encode,
    load_source,
    pipeline,
    sha256,
    split,
    write_json,
)
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    roc_auc_score,
)
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from statsmodels.stats.proportion import proportion_confint

AGE_BINS, AGE_LABELS = [0, 30, 40, 50, 100], ["<=30", "31-40", "41-50", ">50"]


def metrics(y, p) -> dict:
    tn, fp, fn, tp = confusion_matrix(y, p >= 0.5).ravel().tolist()
    return {
        "roc_auc": roc_auc_score(y, p),
        "average_precision": average_precision_score(y, p),
        "brier": brier_score_loss(y, p),
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "tp": tp,
    }


def bootstrap_auc(y, p, n=1000) -> list[float]:
    """IC 95 % percentile, tirage ordinaire comme dans le code d'origine."""
    rng, y, scores = np.random.default_rng(SEED), np.asarray(y), []
    while len(scores) < n:
        idx = rng.integers(0, len(y), len(y))
        if 0 < y[idx].sum() < len(y):
            scores.append(roc_auc_score(y[idx], p[idx]))
    return np.percentile(scores, [2.5, 97.5]).tolist()


def recall_by_group(groups, y, p) -> dict:
    """Rappel au seuil 0,5 et IC de Wilson par groupe."""
    table = {}
    frame = pd.DataFrame({"g": np.asarray(groups), "y": np.asarray(y), "hit": p >= 0.5})
    for name, part in frame[frame["y"] == 1].groupby("g"):
        found, n = int(part["hit"].sum()), len(part)
        low, high = proportion_confint(found, n, method="wilson")
        table[str(name)] = {"departs": n, "rappel": found / n, "ic95": [low, high]}
    return table


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", type=Path, default=os.environ.get("JIA_SOURCE"))
    parser.add_argument("--grids", action="store_true", help="refaire les 98 configurations")
    parser.add_argument("--jobs", type=int, default=3)
    args = parser.parse_args()
    warnings.filterwarnings("ignore")

    source = load_source(args.source)
    X, y = encode(source)
    X_train, X_test, y_train, y_test = split(X, y)
    folds = StratifiedKFold(5, shuffle=True, random_state=SEED)
    last_fold = list(folds.split(X_train, y_train))[-1][0]
    result = {"source_sha256": sha256(args.source), "author_xgboost": AUTHOR_XGB, "models": {}}

    # Sans --grids, la recherche déjà faite est conservée dans le rapport
    done = OUT / "reproduction.json"
    previous = json.loads(done.read_text())["models"] if done.exists() else {}
    kept = ("best_params_refound", "same_params", "cv_roc_auc", "grid_seconds")
    proba = {}
    for name, best in AUTHOR_BEST.items():
        old = previous.get(name, {})
        entry = {"best_params_author": best} | {k: old[k] for k in kept if k in old}
        if args.grids:
            start = time.monotonic()
            grid = {f"clf__{k}": v for k, v in GRIDS[name].items()}
            search = GridSearchCV(
                pipeline(name), grid, scoring="roc_auc", cv=folds, n_jobs=args.jobs, refit=False
            ).fit(X_train, y_train)
            found = {k.removeprefix("clf__"): v for k, v in search.best_params_.items()}
            entry |= {
                "best_params_refound": found,
                "same_params": found == best,
                "cv_roc_auc": search.best_score_,
                "grid_seconds": round(time.monotonic() - start, 1),
            }
        full = pipeline(name, **best).fit(X_train, y_train)
        last = pipeline(name, **best).fit(X_train.iloc[last_fold], y_train.iloc[last_fold])
        for label, model in (("as_released", last), ("corrected", full)):
            p = model.predict_proba(X_test)[:, 1]
            proba[name, label] = p
            entry[label] = metrics(y_test, p) | {"roc_auc_ic95": bootstrap_auc(y_test, p)}
        result["models"][name] = entry
        print(
            f"{name:<19} code distribué {entry['as_released']['roc_auc']:.4f} · "
            f"corrigé {entry['corrected']['roc_auc']:.4f} · {entry.get('same_params', '-')}",
            flush=True,
        )

    xgb = result["models"]["XGBoost"]["as_released"]
    result["exact_match_with_author"] = all(abs(xgb[k] - v) < 1e-9 for k, v in AUTHOR_XGB.items())
    print("XGBoost identique aux valeurs publiées :", result["exact_match_with_author"])

    released, fixed = proba["XGBoost", "as_released"], proba["XGBoost", "corrected"]
    audit = {}
    for column in ("Gender", "Age", "MaritalStatus"):
        values = source[column]
        if column == "Age":
            values = pd.cut(values, AGE_BINS, labels=AGE_LABELS)
        wrong, right = values.iloc[: len(y_test)], values.loc[y_test.index]
        audit[column] = {
            "effectifs_jointure_defectueuse": wrong.value_counts().to_dict(),
            "effectifs_reels": right.value_counts().to_dict(),
            "rappel_jointure_defectueuse": recall_by_group(wrong, y_test, released),
            "rappel_jointure_corrigee_seule": recall_by_group(right, y_test, released),
            "rappel_corrige": recall_by_group(right, y_test, fixed),
        }
    result["fairness"] = audit
    print("->", write_json("reproduction.json", result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

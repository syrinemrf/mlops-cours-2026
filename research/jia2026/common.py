"""Socle commun : données, encodage et modèles de Jia (2026), réimplémentés.

Source : spécification relevée lors de l'audit du paquet Zenodo 20825816
(docs/research/baseline-protocol.md). Le code de l'auteur n'est ni copié ni exécuté.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from imblearn.over_sampling import SMOTE
from imblearn.pipeline import Pipeline
from lightgbm import LGBMClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "research"
TARGET = "Attrition"
ID = "EmployeeNumber"
DROP = [ID, "EmployeeCount", "Over18", "StandardHours"]
BINARY = {"Gender": {"Male": 1, "Female": 0}, "OverTime": {"Yes": 1, "No": 0}}
NOMINAL = ["BusinessTravel", "Department", "EducationField", "JobRole", "MaritalStatus"]
SEED = 42

# Sorties de l'auteur lues dans son archive (protocole, section 2) : des cibles de
# comparaison, jamais nos résultats.
AUTHOR_XGB = {
    "roc_auc": 0.7728587743,
    "average_precision": 0.4794031116,
    "brier": 0.1185923964,
    "tn": 352,
    "fp": 18,
    "fn": 47,
    "tp": 24,
}
AUTHOR_BEST = {
    "XGBoost": {
        "max_depth": 3,
        "n_estimators": 400,
        "learning_rate": 0.1,
        "subsample": 0.8,
        "colsample_bytree": 0.8,
    },
    "RandomForest": {"n_estimators": 500, "max_depth": 10, "min_samples_split": 2},
    "LightGBM": {"n_estimators": 400, "num_leaves": 63, "learning_rate": 0.1, "subsample": 0.8},
    "LogisticRegression": {"C": 0.01, "penalty": "l2"},
}
GRIDS = {
    "XGBoost": {
        "max_depth": [3, 5, 7],
        "learning_rate": [0.05, 0.1],
        "n_estimators": [200, 400],
        "subsample": [0.8, 1.0],
        "colsample_bytree": [0.8, 1.0],
    },
    "RandomForest": {
        "n_estimators": [200, 500],
        "max_depth": [10, 15, None],
        "min_samples_split": [2, 5, 10],
    },
    "LightGBM": {
        "num_leaves": [15, 31, 63],
        "learning_rate": [0.05, 0.1],
        "n_estimators": [200, 400],
        "subsample": [0.8, 1.0],
    },
    "LogisticRegression": {"C": [0.01, 0.1, 1, 10], "penalty": ["l1", "l2"]},
}


def load_source(path: Path) -> pd.DataFrame:
    """CSV Kaggle d'origine (35 colonnes), ordre des lignes conservé."""
    frame = pd.read_csv(path)
    if frame.shape != (1470, 35) or set(frame[TARGET].unique()) != {"Yes", "No"}:
        raise ValueError(f"source inattendue : {frame.shape}")
    return frame


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def encode(frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    """49 colonnes : binaires 0/1, one-hot complet, ordinales laissées en entiers."""
    y = (frame[TARGET] == "Yes").astype(int)
    X = frame.drop(columns=[*DROP, TARGET]).copy()
    for col, mapping in BINARY.items():
        X[col] = X[col].map(mapping)
    X = pd.get_dummies(X, columns=NOMINAL, dtype=int)
    if X.shape[1] != 49 or X.isna().any().any():
        raise ValueError(f"encodage inattendu : {X.shape}")
    return X, y


def parent_of(column: str) -> str:
    """Variable d'origine d'une colonne encodée."""
    return next((p for p in NOMINAL if column.startswith(p + "_")), column)


def split(X, y):
    return train_test_split(X, y, test_size=0.30, stratify=y, random_state=SEED)


def estimator(name: str, seed: int = SEED, **params):
    if name == "XGBoost":
        return XGBClassifier(
            random_state=seed, eval_metric="logloss", tree_method="hist", n_jobs=1, **params
        )
    if name == "RandomForest":
        return RandomForestClassifier(random_state=seed, n_jobs=1, **params)
    if name == "LightGBM":
        return LGBMClassifier(random_state=seed, n_jobs=1, verbose=-1, **params)
    if name == "LogisticRegression":
        return LogisticRegression(random_state=seed, max_iter=2000, solver="liblinear", **params)
    raise ValueError(name)


def pipeline(name: str, seed: int = SEED, smote: bool = True, **params) -> Pipeline:
    steps = [("scaler", StandardScaler())] if name == "LogisticRegression" else []
    if smote:
        steps.append(("smote", SMOTE(random_state=seed, k_neighbors=5)))
    return Pipeline([*steps, ("clf", estimator(name, seed, **params))])


def write_json(name: str, payload: dict) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / name
    path.write_text(
        json.dumps(
            payload,
            indent=2,
            ensure_ascii=False,
            default=lambda o: o.item() if isinstance(o, np.generic) else str(o),
        )
        + "\n",
        encoding="utf-8",
    )
    return path

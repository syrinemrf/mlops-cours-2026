"""Tests de la recherche Optuna : sans MLflow ni cluster, sur des données synthétiques."""

import pytest

from src.optuna_search import (
    FAMILIES,
    best_of,
    to_estimator_params,
    train_command,
    tune,
)
from src.train import MODELS


@pytest.fixture
def train_xy(contract, make_frame, tmp_path):
    path = tmp_path / "train.csv"
    make_frame(contract, n=200).to_csv(path, index=False)
    return contract.read_xy(path)


def test_tune_est_reproductible_et_notifie_chaque_essai(contract, train_xy):
    X, y = train_xy
    vus = []
    familles = ("logistic_regression",)
    etude = tune(contract, X, y, 4, 7, familles, lambda *args: vus.append(args))
    autre = tune(contract, X, y, 4, 7, familles)
    assert len(etude.trials) == len(vus) == 4
    assert [t.value for t in etude.trials] == [t.value for t in autre.trials]
    meilleur = best_of(etude)
    assert meilleur["family"] == "logistic_regression"
    assert 0.0 <= meilleur["cv_roc_auc"] <= 1.0
    assert meilleur["cv_roc_auc"] == max(t.value for t in etude.trials)


def test_hyperparametres_compatibles_avec_la_cli_de_train(contract, train_xy):
    X, y = train_xy
    etude = tune(contract, X, y, 6, 0, FAMILIES)
    for essai in etude.trials:
        famille = essai.user_attrs["family"]
        assert famille in MODELS and famille != "dummy"
        assert set(essai.user_attrs["hyperparams"]) == set(MODELS[famille][1])


def test_none_devient_none_pour_scikit_learn():
    assert to_estimator_params({"C": 1.0, "class_weight": "none"}) == {
        "C": 1.0,
        "class_weight": None,
    }
    assert to_estimator_params({"class_weight": "balanced"}) == {"class_weight": "balanced"}


def test_commande_d_entrainement():
    commande = train_command(
        "random_forest", {"n_estimators": 200, "max_depth": 8, "class_weight": "balanced"}
    )
    assert commande == (
        "uv run python -m src.train --model random_forest "
        "--n_estimators 200 --max_depth 8 --class_weight balanced"
    )

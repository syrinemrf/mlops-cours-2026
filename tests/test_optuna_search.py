"""Tests de la recherche Optuna : sans MLflow ni cluster, sur des données synthétiques."""

import optuna
import pytest

from src import optuna_search
from src.cross_validation import cross_validate_oof
from src.optuna_search import (
    best_of,
    compare_to_baseline,
    load_hpo_params,
    suggest_value,
    to_estimator_params,
    train_command,
    tune,
)
from src.train import MODELS, build_model

SPACE_LR = {
    "logistic_regression": {
        "C": {"low": 0.01, "high": 10.0, "log": True},
        "class_weight": ["none", "balanced"],
    }
}


@pytest.fixture
def train_xy(contract, make_frame, tmp_path):
    path = tmp_path / "train.csv"
    make_frame(contract, n=200).to_csv(path, index=False)
    return contract.read_xy(path)


def test_meme_graine_meme_meilleur_essai(contract, train_xy):
    X, y = train_xy
    vus = []
    etude = tune(contract, X, y, SPACE_LR, 7, 4, callbacks=[lambda s, t: vus.append(t.number)])
    autre = tune(contract, X, y, SPACE_LR, 7, 4)
    assert len(vus) == len(etude.trials) == 4
    assert [t.value for t in etude.trials] == [t.value for t in autre.trials]
    meilleur = best_of(etude)
    assert meilleur["trial"] == best_of(autre)["trial"]
    assert meilleur["cv_roc_auc"] == max(t.value for t in etude.trials)
    assert meilleur["cv_business_cost"] >= 0


def test_budget_en_duree(contract, train_xy):
    X, y = train_xy
    etude = tune(contract, X, y, SPACE_LR, 0, None, timeout=3)
    assert len(etude.trials) >= 1


def test_espace_du_yaml_compatible_avec_la_cli_de_train(contract, train_xy):
    X, y = train_xy
    espace = load_hpo_params()["space"]
    etude = tune(contract, X, y, espace, 0, 6)
    for essai in etude.trials:
        famille = essai.user_attrs["family"]
        assert famille in MODELS and famille != "dummy"
        assert set(essai.user_attrs["hyperparams"]) == set(MODELS[famille][1])


def test_on_fold_est_appele_apres_chaque_pli(contract, train_xy):
    X, y = train_xy
    modele = build_model(contract, "logistic_regression", {"C": 1.0, "class_weight": None}, 0)
    appels = []
    cross_validate_oof(
        modele, X, y, 0, on_fold=lambda fold, scores: appels.append((fold, len(scores)))
    )
    assert appels == [(1, 1), (2, 2), (3, 3), (4, 4), (5, 5)]


def test_suggest_value_selon_le_type_de_la_specification():
    assert suggest_value(optuna.trial.FixedTrial({"a": 3}), "a", {"low": 1, "high": 5}) == 3
    assert suggest_value(optuna.trial.FixedTrial({"b": 0.5}), "b", {"low": 0.1, "high": 1.0}) == 0.5
    assert (
        suggest_value(optuna.trial.FixedTrial({"c": "balanced"}), "c", ["none", "balanced"])
        == "balanced"
    )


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


def test_comparaison_au_socle_sur_le_test(contract, make_frame, train_xy, tmp_path, monkeypatch):
    X, y = train_xy
    test_csv = tmp_path / "test.csv"
    make_frame(contract, n=120).to_csv(test_csv, index=False)
    monkeypatch.setattr(optuna_search, "TEST_CSV", test_csv)
    meilleur = {
        "family": "logistic_regression",
        "hyperparams": {"C": 0.5, "class_weight": "none"},
    }
    res = compare_to_baseline(contract, X, y, meilleur, 0, n_boot=50)
    assert res["gain_ci95_low"] <= res["gain_ci95_high"]
    assert res["test_roc_auc_gain"] == pytest.approx(
        res["test_roc_auc_optuna"] - res["test_roc_auc_baseline"]
    )


def test_etude_persistee_reprise_par_un_second_appel(contract, train_xy, tmp_path):
    X, y = train_xy
    url = f"sqlite:///{tmp_path / 'etude.db'}"
    tune(contract, X, y, SPACE_LR, 3, 2, storage=url)
    etude = tune(contract, X, y, SPACE_LR, 3, 2, storage=url)
    assert len(etude.trials) == 4


def test_etude_persistee_neuve_si_les_donnees_changent(contract, make_frame, train_xy, tmp_path):
    """Nouvelles données (ré-entraînement du CT) : pas de reprise des anciens essais."""
    X, y = train_xy
    url = f"sqlite:///{tmp_path / 'etude.db'}"
    tune(contract, X, y, SPACE_LR, 3, 2, storage=url)
    X2, y2 = X.iloc[:150], y.iloc[:150]
    etude = tune(contract, X2, y2, SPACE_LR, 3, 2, storage=url)
    assert len(etude.trials) == 2
    assert optuna_search.data_fingerprint(X, y) != optuna_search.data_fingerprint(X2, y2)
    assert optuna_search.data_fingerprint(X, y) == optuna_search.data_fingerprint(X.copy(), y)


def test_make_storage(tmp_path):
    from src.optuna_search import make_storage

    assert make_storage(None) is None and make_storage("") is None
    assert isinstance(make_storage(f"sqlite:///{tmp_path / 'x.db'}"), optuna.storages.RDBStorage)
    assert make_storage("postgresql://hote/base") == "postgresql://hote/base"

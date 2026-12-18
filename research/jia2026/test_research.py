"""Contrôles de l'étude. Lancer depuis l'environnement de recherche :

JIA_SOURCE=... python -m pytest -q research/jia2026/test_research.py
"""

import os

import numpy as np
import pandas as pd
import pytest
from analyze import headcount_error, holm, membership, stratified_weights
from common import AUTHOR_BEST, AUTHOR_XGB, encode, load_source, parent_of, pipeline, split
from headcount import rollup, shapley
from reproduce import metrics
from sklearn.model_selection import StratifiedKFold

SOURCE = os.environ.get("JIA_SOURCE", "")
needs_data = pytest.mark.skipif(not os.path.isfile(SOURCE), reason="JIA_SOURCE absent")


@needs_data
def test_encodage_et_split_de_l_article():
    X, y = encode(load_source(SOURCE))
    a, b, c, d = split(X, y)
    assert (a.shape, b.shape, c.sum(), d.sum()) == ((1029, 49), (441, 49), 166, 71)
    assert len({parent_of(col) for col in X}) == 30


@needs_data
def test_valeurs_publiees_reproduites_par_le_modele_du_dernier_pli():
    X, y = encode(load_source(SOURCE))
    X_tr, X_te, y_tr, y_te = split(X, y)
    fold = list(StratifiedKFold(5, shuffle=True, random_state=42).split(X_tr, y_tr))[-1][0]
    best = AUTHOR_BEST["XGBoost"]
    released = pipeline("XGBoost", **best).fit(X_tr.iloc[fold], y_tr.iloc[fold])
    full = pipeline("XGBoost", **best).fit(X_tr, y_tr)
    got = metrics(y_te, released.predict_proba(X_te)[:, 1])
    assert got == pytest.approx(AUTHOR_XGB, abs=1e-9)
    assert metrics(y_te, full.predict_proba(X_te)[:, 1])["roc_auc"] != pytest.approx(
        AUTHOR_XGB["roc_auc"], abs=1e-3
    )


def test_erreur_d_effectif_sur_un_cas_calcule_a_la_main():
    y = np.array([1, 0, 1, 0])
    p = np.array([[0.5, 0.5, 0.5, 0.0]])
    groups = membership(pd.Series(["a", "a", "b", "b"]))
    # groupe a : 1,0 attendu, 1 observé ; groupe b : 0,5 attendu, 1 observé
    assert headcount_error(p, y, groups) == pytest.approx(0.5 / 4)
    assert headcount_error(p, y, groups, np.array([1, 1, 2, 0])) == pytest.approx(1.0 / 4)


def test_bootstrap_stratifie_conserve_les_classes():
    y = np.array([1] * 10 + [0] * 50)
    w = stratified_weights(y, np.random.default_rng(0))
    assert w[y == 1].sum() == 10 and w[y == 0].sum() == 50


def test_correction_de_holm():
    assert holm({"a": 0.01, "b": 0.04, "c": 0.03}) == pytest.approx(
        {"a": 0.03, "c": 0.06, "b": 0.06}
    )


def test_decomposition_additive_et_exacte_sur_un_modele_lineaire():
    rng = np.random.default_rng(1)
    X, background = rng.normal(size=(12, 4)), rng.normal(size=(9, 4))
    coef = np.array([1.0, -2.0, 0.5, 0.0])
    blocks = [np.array([0]), np.array([1, 2]), np.array([3])]
    phi_k, base = shapley(lambda v: v @ coef, X, background, blocks, n_perm=3)
    phi = phi_k.mean(axis=0)
    assert np.allclose(base + phi.sum(axis=1), X @ coef)
    centred = (X - background.mean(axis=0)) * coef
    assert np.allclose(phi[:, 1], centred[:, [1, 2]].sum(axis=1))
    assert np.allclose(phi[:, 2], 0)
    groups = pd.Series(list("aabbbccccccc"))
    table = rollup(phi, groups, ["x", "yz", "w"])
    assert table.to_numpy().sum() == pytest.approx((X @ coef - base).sum())

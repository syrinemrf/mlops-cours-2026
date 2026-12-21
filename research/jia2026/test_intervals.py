"""Contrôles de la méthode d'intervalles."""

import numpy as np
import pytest
from intervals import GRID, draw_counts, group_posterior, score, to_logit
from scipy.special import expit


def simulate(offsets, n=400, seed=0):
    rng = np.random.default_rng(seed)
    groups = np.repeat([f"g{i}" for i in range(len(offsets))], n)
    eta = rng.normal(-1.5, 0.8, len(groups))
    y = (rng.random(len(eta)) < expit(eta + np.repeat(offsets, n))).astype(int)
    return eta, y, groups


def test_groupes_bien_calibres_peu_ou_pas_de_correction():
    eta, y, groups = simulate([0.0] * 6)
    tau, posterior = group_posterior(eta, y, groups)
    assert tau <= 0.15
    assert all(abs(posterior[g] @ GRID) < 0.2 for g in posterior)


def test_ecarts_de_groupe_retrouves():
    offsets = [-0.8, -0.4, 0.0, 0.4, 0.8, 1.0]
    tau, posterior = group_posterior(*simulate(offsets))
    assert tau >= 0.4
    found = [posterior[g] @ GRID for g in sorted(posterior)]
    assert found == pytest.approx(offsets, abs=0.35)


def test_petit_groupe_retreci_davantage():
    eta, y, groups = simulate([0.9, -0.9, 0.9, -0.9], n=500)
    keep = (groups != "g2") | (np.cumsum(groups == "g2") <= 15)
    _, posterior = group_posterior(eta[keep], y[keep], groups[keep])
    spread = {g: np.sqrt(posterior[g] @ GRID**2 - (posterior[g] @ GRID) ** 2) for g in posterior}
    assert spread["g2"] > 2 * spread["g0"]


def test_intervalle_exact_si_les_probabilites_sont_vraies():
    rng = np.random.default_rng(3)
    covered = []
    for _ in range(300):
        p = rng.uniform(0.02, 0.5, 60)
        groups = np.repeat("a", 60)
        result = {"plugin": draw_counts(to_logit(p), groups, {}, rng, 1000), "tau": 0.0}
        row = score(result, (rng.random(60) < p).astype(int), groups)[0]
        covered.append(row["covered"])
        assert row["expected"] == pytest.approx(p.sum())
    # Loi discrète : la couverture dépasse légèrement le niveau nominal
    assert 0.87 <= np.mean(covered) <= 0.98


def test_score_de_winkler_penalise_un_rate():
    groups = np.repeat("a", 4)
    counts = np.array([1] * 50 + [2] * 50)
    result = {"plugin": {"a": (0.4, counts)}, "tau": 0.0}
    inside = score(result, np.array([1, 0, 0, 0]), groups)[0]
    outside = score(result, np.array([1, 1, 1, 1]), groups)[0]
    assert inside["winkler"] == pytest.approx(1 / 2)
    assert outside["winkler"] == pytest.approx((1 + 20 * 2) / 2)

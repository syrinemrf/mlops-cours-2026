"""Affectation, taille d'échantillon et analyse : fonctions pures, sans réseau."""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass
from pathlib import Path
from statistics import NormalDist

import numpy as np
import yaml

CONFIG = Path(__file__).with_name("experiment.yaml")


@dataclass(frozen=True)
class Experiment:
    name: str
    salt: str
    share_b: float
    arms: dict
    decision: dict

    def __post_init__(self):
        if not 0 < self.share_b < 1:
            raise ValueError("share_b doit être strictement entre 0 et 1")
        if set(self.arms) != {"A", "B"}:
            raise ValueError("il faut exactement deux bras : A et B")


def load_experiment(path: Path | str = CONFIG) -> Experiment:
    return Experiment(**yaml.safe_load(Path(path).read_text(encoding="utf-8")))


def _hash(*parts: str) -> str:
    return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()


def assign(exp: Experiment, unit_id: str) -> str:
    """Variante d'une unité : toujours la même pour un identifiant et un sel donnés."""
    bucket = int(_hash(exp.name, exp.salt, "assign", unit_id)[:13], 16) / 16**13
    return "B" if bucket < exp.share_b else "A"


def pseudonym(exp: Experiment, unit_id: str) -> str:
    """Identifiant enregistré à la place du vrai (pseudonymisation, pas anonymisation)."""
    return _hash(exp.name, exp.salt, "log", unit_id)[:24]


def unit_costs(y, decision, cost_fn: float, cost_fp: float) -> np.ndarray:
    """Coût de chaque profil : départ manqué, fausse alerte, ou zéro."""
    y, decision = np.asarray(y, dtype=int), np.asarray(decision, dtype=int)
    return cost_fn * ((y == 1) & (decision == 0)) + cost_fp * ((y == 0) & (decision == 1))


def sample_size(variance: float, effect: float, alpha: float, power: float, share_b: float) -> dict:
    """Unités nécessaires par bras pour détecter `effect` (test bilatéral, approx. normale)."""
    z = NormalDist().inv_cdf(1 - alpha / 2) + NormalDist().inv_cdf(power)
    total = z**2 * variance * (1 / share_b + 1 / (1 - share_b)) / effect**2
    return {"A": math.ceil(total * (1 - share_b)), "B": math.ceil(total * share_b)}


def detectable_effect(variance: float, n_a: int, n_b: int, alpha: float, power: float) -> float:
    """Plus petit écart détectable avec les effectifs réellement obtenus."""
    z = NormalDist().inv_cdf(1 - alpha / 2) + NormalDist().inv_cdf(power)
    return z * math.sqrt(variance * (1 / n_a + 1 / n_b))


def srm_p_value(n_a: int, n_b: int, share_b: float) -> float:
    """Sample ratio mismatch : khi-deux à 1 degré de liberté sur la répartition A/B."""
    n = n_a + n_b
    chi2 = (n_b - n * share_b) ** 2 / (n * share_b) + (n_a - n * (1 - share_b)) ** 2 / (
        n * (1 - share_b)
    )
    return math.erfc(math.sqrt(chi2 / 2))


def bootstrap_difference(cost_a, cost_b, alpha: float, draws: int = 5000, seed: int = 42) -> dict:
    """Écart de coût moyen B - A et intervalle percentile (bras rééchantillonnés séparément)."""
    a, b = np.asarray(cost_a, float), np.asarray(cost_b, float)
    rng = np.random.default_rng(seed)
    # Tirage avec remise = tirage multinomial des valeurs distinctes (exact et rapide)
    means = []
    for x in (a, b):
        values, counts = np.unique(x, return_counts=True)
        means.append(rng.multinomial(len(x), counts / len(x), size=draws) @ values / len(x))
    low, high = np.percentile(means[1] - means[0], [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return {"diff": float(b.mean() - a.mean()), "ci": [float(low), float(high)]}


def conclude(exp: Experiment, cost_a, cost_b, days: float | None = None) -> dict:
    """Applique la règle de décision fixée à l'avance. Un coût plus bas est meilleur.

    days : durée écoulée depuis la première exposition. Avant min_days, aucune
    conclusion définitive, même si l'effectif est atteint (effets jour de semaine,
    nouveauté). None : durée inconnue (rejeu hors ligne), règle non appliquée.
    """
    rule, n_a, n_b = exp.decision, len(cost_a), len(cost_b)
    if min(n_a, n_b) < 2:
        raise ValueError("pas assez d'unités avec vérité terrain")
    result = bootstrap_difference(cost_a, cost_b, rule["alpha"])
    pooled = float(np.concatenate([cost_a, cost_b]).var(ddof=1))
    effect = rule["minimum_detectable_effect"]
    needed = sample_size(pooled, effect, rule["alpha"], rule["power"], exp.share_b)
    srm = srm_p_value(n_a, n_b, exp.share_b)
    enough_units = n_a >= needed["A"] and n_b >= needed["B"]
    enough_days = days is None or days >= rule.get("min_days", 0)
    enough = enough_units and enough_days
    short = "effectif insuffisant" if not enough_units else "durée minimale non atteinte"
    low, high = result["ci"]
    if srm < rule["srm_alpha"]:
        verdict = "test invalide : répartition A/B anormale"
    elif high < 0:
        verdict = "B gagne" if enough else f"signal en faveur de B, {short}"
    elif low > 0:
        verdict = "A gagne" if enough else f"signal en faveur de A, {short}"
    elif enough:
        verdict = "pas de différence détectable"
    else:
        verdict = f"pas de différence détectable, {short} pour conclure"
    return result | {
        "n": {"A": n_a, "B": n_b},
        "cost": {"A": float(np.mean(cost_a)), "B": float(np.mean(cost_b))},
        "needed": needed,
        "detectable_effect": detectable_effect(pooled, n_a, n_b, rule["alpha"], rule["power"]),
        "srm_p_value": srm,
        "enough_units": enough_units,
        "days": None if days is None else round(float(days), 2),
        "enough_days": enough_days,
        "verdict": verdict,
    }

"""Départs attendus par groupe avec intervalle de prédiction (preregistration2.md)."""

from __future__ import annotations

import argparse
import os
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from common import AUTHOR_BEST, encode, load_source, pipeline
from scipy.special import expit
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

LEVEL, SAMPLES, REFITS = 0.90, 2000, 30
METHODS = ("jia", "plugin", "group", "full")
GRID = np.linspace(-3, 3, 241)  # valeurs possibles de l'écart de groupe (logit)
TAUS = np.array([0.0, 0.05, 0.1, 0.15, 0.2, 0.3, 0.4, 0.5, 0.7, 1.0])


def to_logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def group_posterior(logits, y, groups) -> tuple[float, dict]:
    """tau estimé par vraisemblance marginale et loi a posteriori de chaque écart de groupe.

    Calcul exact sur une grille (pas d'approximation de Laplace) : un seul paramètre par groupe.
    """
    names = sorted(set(groups))
    loglik = {}
    for g in names:
        m = groups == g
        eta = logits[m][:, None] + GRID[None, :]
        loglik[g] = (y[m][:, None] * eta - np.logaddexp(0, eta)).sum(axis=0)
    zero = len(GRID) // 2

    def prior(tau):
        if tau == 0:
            w = np.zeros(len(GRID))
            w[zero] = 1.0
            return w
        w = np.exp(-0.5 * (GRID / tau) ** 2)
        return w / w.sum()

    def evidence(tau):
        w = prior(tau)
        return sum(np.log(np.exp(v - v.max()) @ w) + v.max() for v in loglik.values())

    tau = float(TAUS[int(np.argmax([evidence(t) for t in TAUS]))])
    posterior = {}
    for g in names:
        w = np.exp(loglik[g] - loglik[g].max()) * prior(tau)
        posterior[g] = w / w.sum()
    return tau, posterior


def draw_counts(logits, groups, posterior, rng, samples: int) -> dict:
    """Tirages du nombre de départs par groupe ; `posterior` vide = probabilités prises telles."""
    out = {}
    for g in sorted(set(groups)):
        eta = logits[groups == g]
        shift = (
            rng.choice(GRID, size=samples, p=posterior[g])
            if posterior and g in posterior
            else np.zeros(samples)
        )
        p = expit(eta[None, :] + shift[:, None])
        out[g] = (p.mean(), (rng.random(p.shape) < p).sum(axis=1))
    return out


def base_model(c: float):
    return make_pipeline(StandardScaler(), LogisticRegression(C=c, max_iter=2000))


def fit_logistic(X, y, seed: int, c: float = 0.1):
    """Modèle calibré : renvoie (logits hors pli calibrés, fonction de prédiction)."""
    cv = StratifiedKFold(5, shuffle=True, random_state=seed)
    oof = to_logit(cross_val_predict(base_model(c), X, y, cv=cv, method="predict_proba")[:, 1])
    sigmoid = LogisticRegression(C=1e6).fit(oof[:, None], y)
    model = base_model(c).fit(X, y)

    def predict(Z):
        raw = to_logit(model.predict_proba(Z)[:, 1])
        return sigmoid.decision_function(raw[:, None])

    return sigmoid.decision_function(oof[:, None]), predict


def predict_all(X_tr, y_tr, g_tr, X_te, g_te, seed: int, jia: bool = True) -> dict:
    """méthode -> groupe -> (proportion attendue, tirages du total)."""
    rng = np.random.default_rng(seed)
    out = {}
    if jia:
        xgb = pipeline("XGBoost", seed, **AUTHOR_BEST["XGBoost"]).fit(X_tr, y_tr)
        p = to_logit(xgb.predict_proba(X_te)[:, 1])
        out["jia"] = draw_counts(p, g_te, {}, rng, SAMPLES)
    oof, predict = fit_logistic(X_tr, y_tr, seed)
    eta = predict(X_te)
    out["plugin"] = draw_counts(eta, g_te, {}, rng, SAMPLES)
    tau, posterior = group_posterior(oof, y_tr, g_tr)
    out["group"] = draw_counts(eta, g_te, posterior, rng, SAMPLES)
    parts = []
    for b in range(REFITS):
        # Bootstrap stratifié sur la cible : chaque réentraînement refait toute la chaîne.
        # Des copies d'un salarié peuvent tomber dans deux plis internes : la calibration de ces
        # réentraînements est donc un peu optimiste (limite signalée dans l'article).
        idx = np.concatenate(
            [rng.choice(np.flatnonzero(y_tr == k), int((y_tr == k).sum())) for k in (0, 1)]
        )
        b_oof, b_predict = fit_logistic(X_tr.iloc[idx], y_tr[idx], seed + b + 1)
        _, b_post = group_posterior(b_oof, y_tr[idx], g_tr[idx])
        parts.append(draw_counts(b_predict(X_te), g_te, b_post, rng, SAMPLES // REFITS))
    out["full"] = {
        g: (out["group"][g][0], np.concatenate([part[g][1] for part in parts]))
        for g in out["group"]
    }
    out["tau"] = tau
    return out


def score(result: dict, y_te, g_te) -> list[dict]:
    rows, a = [], 1 - LEVEL
    for method in METHODS:
        if method not in result:
            continue
        for g, (rate, counts) in result[method].items():
            mask = g_te == g
            n, observed = int(mask.sum()), int(y_te[mask].sum())
            low, high = np.quantile(counts, [a / 2, 1 - a / 2], method="inverted_cdf")
            winkler = (
                (high - low) + 2 / a * max(0, low - observed) + 2 / a * max(0, observed - high)
            )
            rows.append(
                {
                    "method": method,
                    "group": g,
                    "n": n,
                    "observed": observed,
                    "expected": n * rate,
                    "low": low,
                    "high": high,
                    "covered": bool(low <= observed <= high),
                    "winkler": winkler / np.sqrt(n),
                    "tau": result["tau"],
                }
            )
    return rows


def load_comma(path: Path):
    """HR_comma_sep : second jeu, doublons exacts retirés."""
    frame = pd.read_csv(path).rename(columns=str.strip).drop_duplicates().reset_index(drop=True)
    group = "Department" if "Department" in frame else "sales"
    y = frame["left"].to_numpy(int)
    X = pd.get_dummies(frame.drop(columns="left"), columns=[group, "salary"], dtype=int)
    return X, y, frame[group].to_numpy(str)


def load_dataset(name: str, path: Path):
    if name == "comma":
        return load_comma(path)
    source = load_source(path)
    X, y = encode(source)
    return X, y.to_numpy(), source["JobRole"].to_numpy(str)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dataset", choices=["ibm", "comma"], default="ibm")
    parser.add_argument("--source", type=Path, default=os.environ.get("JIA_SOURCE"))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    warnings.filterwarnings("ignore")
    args.out.mkdir(parents=True, exist_ok=True)
    X, y, g = load_dataset(args.dataset, args.source)
    for repeat in range(4 if args.dataset == "ibm" else 2):
        cv = StratifiedKFold(5, shuffle=True, random_state=10 + repeat)
        for fold, (tr, te) in enumerate(cv.split(X, y)):
            path = args.out / f"{args.dataset}_r{repeat}f{fold}.csv"
            if path.exists():
                continue
            start = time.monotonic()
            seed = 1000 + 100 * repeat + fold
            result = predict_all(X.iloc[tr], y[tr], g[tr], X.iloc[te], g[te], seed)
            frame = pd.DataFrame(score(result, y[te], g[te])).assign(repeat=repeat, fold=fold)
            frame.to_csv(path, index=False)
            print(f"{path.name} : {time.monotonic() - start:.0f} s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

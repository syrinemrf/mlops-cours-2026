"""Optimisation d'hyperparamètres avec Optuna (extension hpo du mini-projet).

Optuna cherche la famille de modèle et ses hyperparamètres qui maximisent la ROC AUC (métrique
principale de dataset.yaml) par validation croisée à 5 plis sur le jeu d'ENTRAÎNEMENT. Le jeu
de test n'est lu qu'une fois, APRÈS la recherche, pour comparer le meilleur essai au modèle du
socle (option --compare-test). L'espace de recherche, le budget et le pruner viennent de la
section `hpo` de params.yaml.

Chaque essai (terminé ou élagué) est un run MLflow enfant d'un run parent, dans l'expérience
« scoring-optuna » : paramètres, ROC AUC, précision moyenne et coût métier au seuil optimal.

    uv run python -m src.optuna_search --n_trials 30 --compare-test
"""

import argparse
import hashlib
import json
import os
from pathlib import Path

import mlflow
import numpy as np
import optuna
import pandas as pd
import yaml
from mlflow import MlflowClient
from sklearn.metrics import roc_auc_score

from src.cross_validation import cross_validate_oof
from src.dataset_config import load_config
from src.train import MODELS, TEST_CSV, TRAIN_CSV, build_model, parse_args

OPTUNA_EXPERIMENT = "scoring-optuna"


def load_hpo_params(path: str = "params.yaml") -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))["hpo"]


def suggest_value(trial, name: str, spec):
    """Une liste = choix catégoriel ; {low, high} entiers = entier ; sinon réel (log possible)."""
    if isinstance(spec, list):
        return trial.suggest_categorical(name, spec)
    low, high = spec["low"], spec["high"]
    if isinstance(low, int) and isinstance(high, int):
        return trial.suggest_int(name, low, high, step=spec.get("step", 1))
    return trial.suggest_float(name, low, high, log=spec.get("log", False))


def suggest_hyperparams(trial, family: str, space: dict) -> dict:
    """Noms préfixés par la famille : un nom d'hyperparamètre = un seul espace."""
    return {
        param: suggest_value(trial, f"{family}__{param}", spec)
        for param, spec in space[family].items()
    }


def to_estimator_params(hyperparams: dict) -> dict:
    """« none » (comme dans la CLI de train.py) devient None pour scikit-learn."""
    return {k: (None if v == "none" else v) for k, v in hyperparams.items()}


def best_business_cost(cfg, y, proba) -> tuple[float, float]:
    """Coût métier minimal (dataset.yaml) sur les prédictions hors-pli, et son seuil."""
    y = np.asarray(y)
    grid = np.linspace(0.05, 0.95, 91)
    costs = [cfg.business_cost(y, (proba >= t).astype(int)) for t in grid]
    best = int(np.argmin(costs))
    return float(costs[best]), float(grid[best])


def data_fingerprint(X, y) -> str:
    """Empreinte courte du jeu d'entraînement (features + cible, ordre des lignes compris).

    Elle entre dans le nom de l'étude persistée : après un ré-entraînement sur des données
    nouvelles (CT du Lab 6), une nouvelle étude démarre au lieu de reprendre des essais
    mesurés sur les anciennes données.
    """
    frame = X.reset_index(drop=True).assign(__target__=np.asarray(y))
    hashed = pd.util.hash_pandas_object(frame, index=False).to_numpy()
    return hashlib.sha256(hashed.tobytes()).hexdigest()[:12]


def make_storage(url):
    """SQLite : attendre jusqu'à 60 s un verrou (essais en parallèle) ; sinon URL telle quelle."""
    if not url:
        return None
    if url.startswith("sqlite"):
        return optuna.storages.RDBStorage(url, engine_kwargs={"connect_args": {"timeout": 60}})
    return url


def tune(
    cfg, X, y, space, seed, n_trials, timeout=None, n_jobs=1, storage=None, pruner=None,
    callbacks=None,
):  # fmt: skip
    """Étude Optuna (TPE, graine fixe, pruner médian) : maximise cv_roc_auc sur le train."""

    def objective(trial):
        family = trial.suggest_categorical("model", list(space))
        hyperparams = suggest_hyperparams(trial, family, space)
        trial.set_user_attr("family", family)
        trial.set_user_attr("hyperparams", hyperparams)
        model = build_model(cfg, family, to_estimator_params(hyperparams), seed)

        def prune(fold, scores):
            trial.report(float(np.mean([s["roc_auc"] for s in scores])), step=fold)
            if trial.should_prune():
                raise optuna.TrialPruned()

        report, proba = cross_validate_oof(model, X, y, seed, on_fold=prune)
        cost, threshold = best_business_cost(cfg, y, proba)
        metrics = {**report["summary"], "cv_business_cost": cost, "cv_threshold": threshold}
        trial.set_user_attr("metrics", metrics)
        return metrics["cv_roc_auc"]

    study = optuna.create_study(
        direction="maximize",
        sampler=optuna.samplers.TPESampler(seed=seed),
        pruner=optuna.pruners.MedianPruner(**(pruner or {})),
        storage=make_storage(storage),
        study_name=f"scoring-seed{seed}-{data_fingerprint(X, y)}",
        load_if_exists=bool(storage),
    )
    study.optimize(
        objective, n_trials=n_trials, timeout=timeout, n_jobs=n_jobs, callbacks=callbacks or []
    )
    return study


def best_of(study) -> dict:
    trial = study.best_trial
    metrics = trial.user_attrs["metrics"]
    return {
        "trial": trial.number,
        "family": trial.user_attrs["family"],
        "hyperparams": trial.user_attrs["hyperparams"],
        "cv_roc_auc": trial.value,
        "cv_roc_auc_std": metrics["cv_roc_auc_std"],
        "cv_business_cost": metrics["cv_business_cost"],
        "cv_threshold": metrics["cv_threshold"],
    }


def train_command(family: str, hyperparams: dict) -> str:
    """Ligne de commande qui entraîne le modèle retenu et l'évalue sur le test (src/train.py)."""
    options = " ".join(f"--{k} {v}" for k, v in hyperparams.items())
    return f"uv run python -m src.train --model {family} {options}"


def compare_to_baseline(cfg, X, y, best: dict, seed: int, n_boot: int = 2000) -> dict:
    """Gain du meilleur essai sur le modèle du socle (params.yaml), sur le jeu de TEST.

    Intervalle à 95 % : bootstrap apparié des lignes de test (même rééchantillon pour les deux
    modèles). À n'utiliser qu'une fois la recherche terminée : le test ne sert pas à choisir.
    """
    X_test, y_test = cfg.read_xy(TEST_CSV)
    y_test = np.asarray(y_test)
    args = parse_args([])
    baseline = (args.model, {k: getattr(args, k) for k in MODELS[args.model][1]})
    candidates = {
        "baseline": baseline,
        "optuna": (best["family"], to_estimator_params(best["hyperparams"])),
    }
    probas = {}
    for label, (family, params) in candidates.items():
        model = build_model(cfg, family, params, seed)
        model.fit(X, y)
        positive = list(model.classes_).index(1)
        probas[label] = model.predict_proba(X_test)[:, positive]
    rng = np.random.default_rng(seed)
    diffs = []
    for _ in range(n_boot):
        rows = rng.integers(0, len(y_test), len(y_test))
        if len(np.unique(y_test[rows])) < 2:
            continue
        diffs.append(
            roc_auc_score(y_test[rows], probas["optuna"][rows])
            - roc_auc_score(y_test[rows], probas["baseline"][rows])
        )
    low, high = np.percentile(diffs, [2.5, 97.5])
    baseline_auc = float(roc_auc_score(y_test, probas["baseline"]))
    optuna_auc = float(roc_auc_score(y_test, probas["optuna"]))
    return {
        "test_roc_auc_baseline": baseline_auc,
        "test_roc_auc_optuna": optuna_auc,
        "test_roc_auc_gain": optuna_auc - baseline_auc,
        "gain_ci95_low": float(low),
        "gain_ci95_high": float(high),
        "baseline_family": baseline[0],
        "bootstrap_resamples": len(diffs),
    }


def test_metrics(comparison) -> dict:
    """Métriques du test à journaliser dans MLflow (vide sans --compare-test)."""
    keys = (k for k in (comparison or {}) if k.startswith(("test", "gain")))
    return {k: comparison[k] for k in keys}


def main(argv=None) -> None:
    hpo = load_hpo_params()
    parser = argparse.ArgumentParser(description="Recherche d'hyperparamètres avec Optuna")
    parser.add_argument("--n_trials", type=int, default=hpo["n_trials"])
    parser.add_argument("--timeout", type=float, default=hpo.get("timeout"))
    parser.add_argument("--n_jobs", type=int, default=hpo.get("n_jobs", 1))
    parser.add_argument("--seed", type=int, default=parse_args([]).random_state)
    parser.add_argument("--storage", default=os.getenv("OPTUNA_STORAGE") or None)
    parser.add_argument("--families", nargs="+", choices=list(hpo["space"]))
    parser.add_argument("--compare-test", action="store_true")
    parser.add_argument("--output", help="écrit le meilleur essai (JSON) à ce chemin")
    args = parser.parse_args(argv)
    if args.n_trials is None and args.timeout is None:
        parser.error("donner --n_trials et/ou --timeout (budget de la recherche)")
    space = {f: hpo["space"][f] for f in (args.families or hpo["space"])}

    optuna.logging.set_verbosity(optuna.logging.WARNING)
    cfg = load_config()
    X, y = cfg.read_xy(TRAIN_CSV)

    mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", "http://localhost:5000"))
    mlflow.set_experiment(OPTUNA_EXPERIMENT)
    client = MlflowClient()
    with mlflow.start_run(run_name=f"optuna-{args.n_trials}-trials-seed{args.seed}") as parent:
        mlflow.set_tags({"protocol": "A", "launched_by": "optuna", "dataset": cfg.name})
        mlflow.log_params(
            {
                "n_trials": args.n_trials,
                "timeout": args.timeout,
                "n_jobs": args.n_jobs,
                "seed": args.seed,
                "sampler": "TPE",
                "pruner": "MedianPruner",
                "families": ",".join(space),
                "cv_folds": 5,
                "objective": "cv_roc_auc",
            }
        )

        def log_trial(study, trial):
            attrs = trial.user_attrs
            if "family" not in attrs:
                return
            run = client.create_run(
                parent.info.experiment_id,
                run_name=f"trial-{trial.number:03d}-{attrs['family']}",
                tags={"mlflow.parentRunId": parent.info.run_id, "optuna_state": trial.state.name},
            )
            for key, value in {"model": attrs["family"], **attrs["hyperparams"]}.items():
                client.log_param(run.info.run_id, key, value)
            for key, value in attrs.get("metrics", {}).items():
                client.log_metric(run.info.run_id, key, value)
            client.set_terminated(run.info.run_id)

        study = tune(
            cfg, X, y, space, args.seed, args.n_trials, args.timeout, args.n_jobs,
            args.storage, hpo.get("pruner"), [log_trial],
        )  # fmt: skip
        best = best_of(study)
        command = train_command(best["family"], best["hyperparams"])
        comparison = compare_to_baseline(cfg, X, y, best, args.seed) if args.compare_test else None
        mlflow.log_metrics(
            {
                "best_cv_roc_auc": best["cv_roc_auc"],
                "best_cv_roc_auc_std": best["cv_roc_auc_std"],
                "best_cv_business_cost": best["cv_business_cost"],
                **test_metrics(comparison),
            }
        )  # fmt: skip
        mlflow.log_dict(
            {**best, "train_command": command, "test_comparison": comparison}, "optuna_best.json"
        )
        try:
            mlflow.log_figure(
                optuna.visualization.plot_param_importances(study), "param_importances.html"
            )
        except Exception as error:  # moins de 2 essais terminés, etc.
            print(f"Importance des hyperparamètres non tracée : {error}")

    if args.output:
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        payload = {**best, "train_command": command, "test_comparison": comparison}
        out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    pruned = sum(t.state == optuna.trial.TrialState.PRUNED for t in study.trials)
    print(
        f"Meilleur essai n°{best['trial']} sur {len(study.trials)} ({pruned} élagués) : "
        f"{best['family']}, cv_roc_auc = {best['cv_roc_auc']:.4f} (± {best['cv_roc_auc_std']:.4f})"
        f", coût métier CV = {best['cv_business_cost']:.0f}"
    )
    print("Pour l'entraîner et l'évaluer sur le jeu de test :")
    print(f"  {command}")
    if comparison:
        print(
            f"Test : ROC AUC {comparison['test_roc_auc_optuna']:.4f} contre "
            f"{comparison['test_roc_auc_baseline']:.4f} pour le socle, gain "
            f"{comparison['test_roc_auc_gain']:+.4f} "
            f"(IC95 % [{comparison['gain_ci95_low']:+.4f} ; {comparison['gain_ci95_high']:+.4f}])"
        )


if __name__ == "__main__":
    main()

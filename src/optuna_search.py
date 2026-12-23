"""Optimisation d'hyperparamètres avec Optuna (extension Optuna du mini-projet).

Optuna cherche la famille de modèle et ses hyperparamètres qui maximisent la ROC AUC (métrique
principale de dataset.yaml) mesurée par validation croisée à 5 plis sur le jeu d'ENTRAÎNEMENT.
Le jeu de test n'est jamais lu ici : il ne sert qu'à src/train.py, une seule fois, avec les
paramètres retenus, comme pour la grille du Lab 1. La ROC AUC ne dépend pas du seuil de décision.

Chaque essai est un run MLflow imbriqué dans un run parent (expérience « scoring-optuna »).

    uv run python -m src.optuna_search --n_trials 30
"""

import argparse
import os

import mlflow
import optuna

from src.cross_validation import cross_validate_oof
from src.dataset_config import load_config
from src.train import TRAIN_CSV, build_model, parse_args

OPTUNA_EXPERIMENT = "scoring-optuna"
FAMILIES = ("logistic_regression", "random_forest", "gradient_boosting")


def suggest_hyperparams(trial, family: str) -> dict:
    """Espace de recherche de chaque famille (noms préfixés : un nom = un espace fixe)."""
    if family == "logistic_regression":
        return {
            "C": trial.suggest_float("lr__C", 1e-3, 1e2, log=True),
            "class_weight": trial.suggest_categorical("lr__class_weight", ["none", "balanced"]),
        }
    if family == "random_forest":
        return {
            "n_estimators": trial.suggest_int("rf__n_estimators", 100, 500, step=50),
            "max_depth": trial.suggest_int("rf__max_depth", 2, 16),
            "class_weight": trial.suggest_categorical("rf__class_weight", ["none", "balanced"]),
        }
    return {
        "n_estimators": trial.suggest_int("gb__n_estimators", 50, 400, step=50),
        "max_depth": trial.suggest_int("gb__max_depth", 2, 5),
        "learning_rate": trial.suggest_float("gb__learning_rate", 0.01, 0.3, log=True),
    }


def to_estimator_params(hyperparams: dict) -> dict:
    """« none » (comme dans la CLI de train.py) devient None pour scikit-learn."""
    return {k: (None if v == "none" else v) for k, v in hyperparams.items()}


def tune(cfg, X, y, n_trials: int, seed: int, families=FAMILIES, on_trial=None):
    """Étude Optuna (TPE, graine fixe) : maximise cv_roc_auc sur le jeu d'entraînement."""

    def objective(trial):
        family = trial.suggest_categorical("model", list(families))
        hyperparams = suggest_hyperparams(trial, family)
        model = build_model(cfg, family, to_estimator_params(hyperparams), seed)
        report, _ = cross_validate_oof(model, X, y, seed)
        summary = report["summary"]
        trial.set_user_attr("family", family)
        trial.set_user_attr("hyperparams", hyperparams)
        trial.set_user_attr("cv_roc_auc_std", summary["cv_roc_auc_std"])
        if on_trial:
            on_trial(trial, family, hyperparams, summary)
        return summary["cv_roc_auc"]

    study = optuna.create_study(
        direction="maximize", sampler=optuna.samplers.TPESampler(seed=seed), study_name="scoring"
    )
    study.optimize(objective, n_trials=n_trials)
    return study


def best_of(study) -> dict:
    trial = study.best_trial
    return {
        "trial": trial.number,
        "family": trial.user_attrs["family"],
        "hyperparams": trial.user_attrs["hyperparams"],
        "cv_roc_auc": trial.value,
        "cv_roc_auc_std": trial.user_attrs["cv_roc_auc_std"],
    }


def train_command(family: str, hyperparams: dict) -> str:
    """Ligne de commande qui entraîne le modèle retenu et l'évalue sur le test (src/train.py)."""
    options = " ".join(f"--{k} {v}" for k, v in hyperparams.items())
    return f"uv run python -m src.train --model {family} {options}"


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="Recherche d'hyperparamètres avec Optuna")
    parser.add_argument("--n_trials", type=int, default=30)
    parser.add_argument("--seed", type=int, default=parse_args([]).random_state)
    parser.add_argument("--families", nargs="+", choices=FAMILIES, default=list(FAMILIES))
    args = parser.parse_args(argv)

    optuna.logging.set_verbosity(optuna.logging.WARNING)
    cfg = load_config()
    X, y = cfg.read_xy(TRAIN_CSV)

    mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", "http://localhost:5000"))
    mlflow.set_experiment(OPTUNA_EXPERIMENT)
    with mlflow.start_run(run_name=f"optuna-{args.n_trials}-trials-seed{args.seed}"):
        mlflow.set_tags({"protocol": "A", "launched_by": "optuna", "dataset": cfg.name})
        mlflow.log_params(
            {
                "n_trials": args.n_trials,
                "seed": args.seed,
                "sampler": "TPE",
                "families": ",".join(args.families),
                "cv_folds": 5,
                "objective": "cv_roc_auc",
            }
        )

        def log_trial(trial, family, hyperparams, summary):
            with mlflow.start_run(run_name=f"trial-{trial.number:03d}-{family}", nested=True):
                mlflow.log_params({"model": family, **hyperparams})
                mlflow.log_metrics(summary)

        study = tune(cfg, X, y, args.n_trials, args.seed, tuple(args.families), log_trial)
        best = best_of(study)
        command = train_command(best["family"], best["hyperparams"])
        mlflow.log_metrics(
            {"best_cv_roc_auc": best["cv_roc_auc"], "best_cv_roc_auc_std": best["cv_roc_auc_std"]}
        )
        mlflow.log_dict({**best, "train_command": command}, "optuna_best.json")

    print(
        f"Meilleur essai n°{best['trial']} sur {args.n_trials} : {best['family']}, "
        f"cv_roc_auc = {best['cv_roc_auc']:.4f} (± {best['cv_roc_auc_std']:.4f})"
    )
    print("Pour l'entraîner et l'évaluer sur le jeu de test :")
    print(f"  {command}")


if __name__ == "__main__":
    main()

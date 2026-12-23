"""Pipeline KFP « scoring-pipeline » (Labs 2 et 3), 8 étapes et 3 gates.

    ingest -> validate_data -> prepare -> detect_drift -> train -> evaluate
                                                               -> validate_model -> register

Gates (Lab 3) : contrat de données (Great Expectations, gx/), drift entre train et test
(KS, chi2, PSI), validation du modèle (Evidently + tests comportementaux IBM HR). Un gate
en échec arrête le run : rien n'est enregistré. Par défaut register_model ne pose que
@challenger (challenger_only=True) : le champion ne change que par décision explicite.

Compilation : python -m pipelines.scoring_pipeline   (écrit scoring_pipeline.yaml)

Les hyper-paramètres par défaut sont lus dans params.yaml AU MOMENT DE LA COMPILATION :
params.yaml reste la seule source des valeurs par défaut, comme pour dvc repro.
"""

import os
from pathlib import Path

import yaml
from kfp import compiler, dsl, kubernetes

from pipelines.components import (
    MLFLOW_URI,
    detect_drift,
    evaluate_model,
    ingest_data,
    prepare_features,
    register_model,
    train_model,
    tune_hyperparams,
    validate_data,
    validate_model,
)

PARAMS = yaml.safe_load(Path("params.yaml").read_text(encoding="utf-8"))
TRAIN, DRIFT, HPO = PARAMS["train"], PARAMS["drift"], PARAMS["hpo"]
# Étude Optuna persistée : PVC « optuna-study » (infra/kfp/optuna-pvc.yaml). Sans OPTUNA_PVC à
# la compilation, l'étude vit en mémoire dans le pod et le pipeline du socle n'a besoin de rien.
HPO_PVC = os.getenv("OPTUNA_PVC", "")
HPO_STORAGE = "sqlite:////optuna/study.db" if HPO_PVC else ""


@dsl.pipeline(
    name="scoring-pipeline",
    description="IBM HR : ingest -> validate_data -> prepare -> detect_drift -> train"
    " -> evaluate/validate_model -> register",
)
def scoring_pipeline(
    model_type: str = TRAIN["model"],
    C: float = TRAIN["C"],
    class_weight: str = str(TRAIN["class_weight"]),  # « none » accepté, comme au Lab 1
    n_estimators: int = TRAIN["n_estimators"],
    max_depth: str = str(TRAIN["max_depth"]),  # « none » accepté, comme au Lab 1
    learning_rate: float = TRAIN["learning_rate"],
    random_state: int = TRAIN["random_state"],
    mlflow_uri: str = MLFLOW_URI,
    ks_alpha: float = DRIFT["ks_alpha"],
    psi_threshold: float = DRIFT["psi_threshold"],
    drift_share: float = DRIFT["drift_share"],
    challenger_only: bool = True,  # False : @champion déplacé si le gate ROC AUC est atteint
    tune: bool = False,  # True : Optuna choisit les hyperparamètres avant l'entraînement
    n_trials: int = HPO["n_trials"],
    tune_timeout: int = HPO["timeout"] or 0,  # secondes ; 0 = pas de limite de durée
    tune_n_jobs: int = HPO["n_jobs"],
):
    # Source externe (réseau) : 3 nouvelles tentatives, et jamais plus de 10 min
    ingest_task = ingest_data()
    ingest_task.set_retry(num_retries=3, backoff_duration="30s")
    ingest_task.set_cpu_limit("500m").set_memory_limit("512Mi")
    kubernetes.set_timeout(ingest_task, 600)

    # Gate 1 : le contrat de données (suite Great Expectations versionnée dans gx/)
    validate_task = validate_data(raw_data=ingest_task.outputs["raw_data"])
    validate_task.set_memory_limit("1Gi")

    prep_task = prepare_features(raw_data=ingest_task.outputs["raw_data"])
    prep_task.after(validate_task)  # gate : pas de préparation sans validation réussie
    prep_task.set_memory_limit("1Gi")

    # Gate 2 : le jeu de test ressemble-t-il au jeu d'entraînement ? (data drift)
    drift_task = detect_drift(
        reference_data=prep_task.outputs["train_data"],
        current_data=prep_task.outputs["test_data"],
        ks_alpha=ks_alpha,
        psi_threshold=psi_threshold,
        drift_share=drift_share,
        fail_on_drift=True,
    )
    drift_task.set_memory_limit("1Gi")

    # Extension hpo : avec tune=True, Optuna choisit la famille et les hyperparamètres ;
    # sinon l'étape renvoie telles quelles les valeurs ci-dessus (pipeline du socle).
    tune_task = tune_hyperparams(
        train_data=prep_task.outputs["train_data"],
        enabled=tune,
        model_type=model_type,
        C=C,
        class_weight=class_weight,
        n_estimators=n_estimators,
        max_depth=max_depth,
        learning_rate=learning_rate,
        random_state=random_state,
        n_trials=n_trials,
        timeout=tune_timeout,
        n_jobs=tune_n_jobs,
        mlflow_uri=mlflow_uri,
        storage=HPO_STORAGE,
    )
    tune_task.after(drift_task)  # gate : on ne cherche pas sur des données qui dérivent
    tune_task.set_cpu_request("500m").set_cpu_limit("2")
    tune_task.set_memory_request("512Mi").set_memory_limit("2Gi")
    kubernetes.set_timeout(tune_task, 3600)
    tune_task.set_caching_options(enable_caching=False)
    if HPO_PVC:
        kubernetes.mount_pvc(tune_task, pvc_name=HPO_PVC, mount_path="/optuna")

    train_task = train_model(
        raw_data=ingest_task.outputs["raw_data"],
        train_data=prep_task.outputs["train_data"],
        test_data=prep_task.outputs["test_data"],
        model_type=tune_task.outputs["model_type"],
        C=tune_task.outputs["C"],
        class_weight=tune_task.outputs["class_weight"],
        n_estimators=tune_task.outputs["n_estimators"],
        max_depth=tune_task.outputs["max_depth"],
        learning_rate=tune_task.outputs["learning_rate"],
        random_state=random_state,
        mlflow_uri=mlflow_uri,
        kfp_run_id=dsl.PIPELINE_JOB_ID_PLACEHOLDER,  # remplacé par l'id du run KFP
    )
    train_task.after(drift_task)  # gate : pas d'entraînement sur des données qui dérivent
    # Une limit seule vaut aussi request : on demande peu, on autorise plus
    train_task.set_cpu_request("500m").set_cpu_limit("2")
    train_task.set_memory_request("512Mi").set_memory_limit("2Gi")
    kubernetes.set_timeout(train_task, 1800)
    # Toujours ré-entraîner : chaque run KFP doit produire un nouveau run MLflow
    train_task.set_caching_options(enable_caching=False)

    eval_task = evaluate_model(
        model=train_task.outputs["model"],
        test_data=prep_task.outputs["test_data"],
        run_id=train_task.outputs["Output"],
        mlflow_uri=mlflow_uri,
    )
    eval_task.set_memory_limit("1Gi")

    # Gate 3 : le modèle lui-même (Evidently + tests comportementaux)
    model_task = validate_model(
        model=train_task.outputs["model"],
        train_data=prep_task.outputs["train_data"],
        test_data=prep_task.outputs["test_data"],
    )
    model_task.set_memory_limit("1Gi")

    register_task = register_model(
        raw_data=ingest_task.outputs["raw_data"],
        run_id=train_task.outputs["Output"],
        mlflow_uri=mlflow_uri,
        challenger_only=challenger_only,
    )
    register_task.after(eval_task, model_task)  # on n'enregistre qu'un modèle validé
    register_task.set_memory_limit("1Gi")


if __name__ == "__main__":
    compiler.Compiler().compile(scoring_pipeline, package_path="scoring_pipeline.yaml")

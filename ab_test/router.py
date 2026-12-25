"""Routeur A/B : affecte chaque unité à un modèle, journalise, reçoit la vérité plus tard.

Lancement local : uv run python -m uvicorn ab_test.router:app --port 8090
Variables : AB_TOKEN (obligatoire pour /outcomes et /result), AB_DB, AB_CONFIG, AB_URL_A/B.
"""

from __future__ import annotations

import hmac
import json
import logging
import os
import sys
import time
from datetime import UTC, datetime
from typing import Annotated, Any

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException, Response
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Histogram,
    generate_latest,
)
from pydantic import BaseModel, Field

from ab_test.core import CONFIG, assign, conclude, load_experiment, pseudonym, unit_costs
from ab_test.store import Store
from src.dataset_config import load_config

exp = load_experiment(os.getenv("AB_CONFIG", CONFIG))
cfg = load_config(os.getenv("DATASET_CONFIG", "dataset.yaml"))
store = Store(os.getenv("AB_DB", "ab_test.sqlite"))
urls = {arm: os.getenv(f"AB_URL_{arm}", spec["url"]) for arm, spec in exp.arms.items()}
client = httpx.Client(timeout=10)

log = logging.getLogger("ab_test")
if not log.handlers:
    log.addHandler(logging.StreamHandler(sys.stdout))
    log.setLevel(logging.INFO)
    log.propagate = False

REGISTRY = CollectorRegistry()
PREDICTIONS = Counter(
    "ab_predictions", "Units exposed, per variant", ["variant", "outcome"], registry=REGISTRY
)
OUTCOMES = Counter(
    "ab_outcomes", "Ground truths received, per variant and result", ["variant", "result"],
    registry=REGISTRY,
)  # fmt: skip
COST = Counter("ab_cost", "Cumulative business cost per variant", ["variant"], registry=REGISTRY)
ERRORS = Counter("ab_errors", "Failed calls to the model", ["variant"], registry=REGISTRY)
LATENCY = Histogram(
    "ab_model_latency_seconds", "Duration of the call to the model", ["variant"],
    buckets=[0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5], registry=REGISTRY,
)  # fmt: skip
for _arm in ("A", "B"):  # séries présentes dès le départ : pas de trou dans les graphiques
    COST.labels(_arm)
    ERRORS.labels(_arm)


def count_outcome(variant: str, label: int, decision: int) -> None:
    result = {(1, 1): "tp", (0, 0): "tn", (1, 0): "fn", (0, 1): "fp"}[label, decision]
    OUTCOMES.labels(variant, result).inc()
    cost = unit_costs([label], [decision], cfg.cost_false_negative, cfg.cost_false_positive)
    COST.labels(variant).inc(float(cost[0]))


# Après un redémarrage, les compteurs reprennent l'état de la base : sans cela, le dashboard
# repartirait de zéro alors que l'expérience continue.
for _variant, _decision in store.exposed(exp.name):
    PREDICTIONS.labels(_variant, str(_decision)).inc()
for _variant, _label, _decision in store.joined(exp.name):
    count_outcome(_variant, _label, _decision)


class Request(BaseModel):
    unit_id: str = Field(
        min_length=1,
        max_length=128,
        description="Stable identifier of the unit: it decides the variant. Stored hashed.",
    )
    instance: dict[str, Any] = Field(description="Profile to score, forwarded to the model.")


class Outcome(BaseModel):
    unit_id: str = Field(
        min_length=1, max_length=128, description="Identifier used when the unit was exposed."
    )
    label: int = Field(ge=0, le=1, description="Ground truth: 1 = positive class, 0 otherwise.")


def require_token(authorization: Annotated[str, Header()] = "") -> None:
    token = os.getenv("AB_TOKEN", "")
    if not token or not hmac.compare_digest(authorization.encode(), f"Bearer {token}".encode()):
        raise HTTPException(401, "jeton absent ou invalide")


app = FastAPI(
    title=f"A/B test: {exp.name}",
    description=(
        "Assigns each unit to one of two models by hashing its identifier, logs the first "
        "exposure, receives the ground truth later and applies the decision rule fixed "
        "before the test."
    ),
    openapi_tags=[
        {"name": "Experiment", "description": "Exposure, ground truth and conclusion."},
        {"name": "Service", "description": "Health of the router."},
    ],
)


@app.get("/health", tags=["Service"], summary="Health check")
def health():
    return {"status": "ok", "experiment": exp.name}


@app.post(
    "/predict",
    tags=["Experiment"],
    summary="Score a unit with its assigned variant",
    description=(
        "A unit always gets the same variant. No fallback to the other model on failure: "
        "it would bias the comparison."
    ),
)
def predict(req: Request):
    unit = pseudonym(exp, req.unit_id)
    # Une unité déjà vue garde sa variante, même si la part de B change en cours de route
    variant = store.variant_of(exp.name, unit) or assign(exp, req.unit_id)
    start = time.perf_counter()
    try:
        reply = client.post(f"{urls[variant]}/predict", json={"instances": [req.instance]})
    except httpx.HTTPError as exc:
        # Pas de repli sur l'autre modèle : il fausserait la comparaison
        ERRORS.labels(variant).inc()
        raise HTTPException(502, "modèle injoignable") from exc
    LATENCY.labels(variant).observe(time.perf_counter() - start)
    if reply.status_code == 422:
        raise HTTPException(422, reply.json().get("detail"))
    if reply.status_code != 200:
        ERRORS.labels(variant).inc()
        raise HTTPException(502, "réponse invalide du modèle")
    body = reply.json()
    prediction = body["predictions"][0]
    first = store.expose(
        exp.name, unit, variant, body["model_version"],
        prediction["probability"], prediction["prediction"],
    )  # fmt: skip
    if first:
        PREDICTIONS.labels(variant, str(prediction["prediction"])).inc()
    log.info(
        json.dumps(
            {
                "event": "ab_exposure",
                "experiment": exp.name,
                "unit": unit,
                "variant": variant,
                "model_version": body["model_version"],
                "prediction": prediction["prediction"],
                "first": first,
            }
        )
    )
    return {"variant": variant, "model_version": body["model_version"], **prediction}


@app.post(
    "/outcomes",
    dependencies=[Depends(require_token)],
    tags=["Experiment"],
    summary="Record the ground truth of a unit",
    description="Bearer token required. A repeated label is ignored.",
)
def outcomes(item: Outcome):
    try:
        known = store.record_outcome(exp.name, pseudonym(exp, item.unit_id), item.label)
    except KeyError:
        raise HTTPException(404, "unité jamais exposée") from None
    if known is None:
        return {"recorded": False}
    variant, decision = known
    count_outcome(variant, item.label, decision)
    return {"recorded": True}


@app.get(
    "/result",
    dependencies=[Depends(require_token)],
    tags=["Experiment"],
    summary="Apply the decision rule",
    description=(
        "Bearer token required. Mean business cost per variant, bootstrap interval of the "
        "difference B - A, required sample size, sample ratio check and verdict."
    ),
)
def result():
    rows = store.joined(exp.name)
    costs = {
        arm: unit_costs(
            [label for v, label, _ in rows if v == arm],
            [decision for v, _, decision in rows if v == arm],
            cfg.cost_false_negative,
            cfg.cost_false_positive,
        )
        for arm in ("A", "B")
    }
    try:
        started = store.started(exp.name)
        days = (datetime.now(UTC) - started).total_seconds() / 86400 if started else None
        return {"experiment": exp.name, **conclude(exp, costs["A"], costs["B"], days)}
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@app.get("/metrics", include_in_schema=False)
def metrics():
    return Response(generate_latest(REGISTRY), media_type=CONTENT_TYPE_LATEST)

"""Comparaison hors ligne appariée : les deux modèles décident sur les MÊMES profils.

uv run python -m ab_test.paired --url-a http://localhost:8001 --url-b http://localhost:8002
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import httpx
import numpy as np
import pandas as pd

from ab_test.core import unit_costs
from src.dataset_config import load_config

ROOT = Path(__file__).resolve().parents[1]


def paired_difference(cost_a, cost_b, draws: int = 5000, seed: int = 42) -> dict:
    """Écart B - A par profil, intervalle bootstrap sur les profils."""
    diff = np.asarray(cost_b, float) - np.asarray(cost_a, float)
    rng = np.random.default_rng(seed)
    means = diff[rng.integers(0, len(diff), (draws, len(diff)))].mean(axis=1)
    low, high = np.percentile(means, [2.5, 97.5])
    return {"diff": float(diff.mean()), "ci": [float(low), float(high)], "n": len(diff)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--url-a", required=True)
    parser.add_argument("--url-b", required=True)
    parser.add_argument("--data", type=Path, default=ROOT / "data" / "processed" / "test.csv")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    cfg = load_config()
    X, y = cfg.split_xy(pd.read_csv(args.data))
    payload = {"instances": json.loads(X.to_json(orient="records"))}
    costs, summary = {}, {}
    for arm, url in (("A", args.url_a), ("B", args.url_b)):
        body = httpx.post(f"{url}/predict", json=payload, timeout=60).raise_for_status().json()
        decision = np.array([p["prediction"] for p in body["predictions"]])
        costs[arm] = unit_costs(y, decision, cfg.cost_false_negative, cfg.cost_false_positive)
        summary[arm] = {
            "model_version": body["model_version"],
            "cost": float(costs[arm].sum()),
            "fn": int(((y == 1) & (decision == 0)).sum()),
            "fp": int(((y == 0) & (decision == 1)).sum()),
        }
    text = json.dumps(
        {"models": summary, **paired_difference(costs["A"], costs["B"])},
        indent=2,
        ensure_ascii=False,
    )
    print(text)
    if args.out:
        args.out.write_text(text + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

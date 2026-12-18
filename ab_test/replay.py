"""Rejoue le jeu de test contre le routeur : prédictions d'abord, étiquettes ensuite.

AB_TOKEN=... uv run python -m ab_test.replay --url http://localhost:8090
"""

from __future__ import annotations

import argparse
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
import pandas as pd

from src.dataset_config import load_config

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--url", default="http://localhost:8090")
    parser.add_argument("--data", type=Path, default=ROOT / "data" / "processed" / "test.csv")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--out", type=Path, help="écrire la conclusion dans ce fichier JSON")
    args = parser.parse_args()

    cfg = load_config()
    frame = pd.read_csv(args.data)
    X, y = cfg.split_xy(frame)
    rows = json.loads(X.to_json(orient="records"))
    units = [f"test-{i}" for i in frame.index]
    token = {"Authorization": f"Bearer {os.environ['AB_TOKEN']}"}
    with httpx.Client(base_url=args.url, timeout=60) as http:

        def expose(item):
            unit, row = item
            reply = http.post("/predict", json={"unit_id": unit, "instance": row})
            reply.raise_for_status()
            return unit, reply.json()["variant"]

        with ThreadPoolExecutor(args.workers) as pool:
            first = dict(pool.map(expose, zip(units, rows, strict=True)))
            again = dict(pool.map(expose, zip(units[:50], rows[:50], strict=True)))
        assert all(first[u] == v for u, v in again.items()), "affectation instable"
        print(f"{len(first)} unités exposées ; 50 rejouées, toutes gardent leur variante")
        for unit, label in zip(units, y, strict=True):
            reply = http.post(
                "/outcomes", json={"unit_id": unit, "label": int(label)}, headers=token
            )
            reply.raise_for_status()
        result = http.get("/result", headers=token).raise_for_status().json()
    text = json.dumps(result, indent=2, ensure_ascii=False)
    print(text)
    if args.out:
        args.out.write_text(text + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

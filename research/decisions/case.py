"""Étude de cas : les portes appliquées à la vraie décision qui a promu v9 contre v7 (PROTOCOL.md,
section 8).

À lancer depuis la racine du dépôt, avec l'environnement du projet (lecture seule) :
  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python research/decisions/case.py research/decisions/out
"""

import json
import sys
from pathlib import Path

import numpy as np
import onnxruntime as ort
import skops.io as sio

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import core as c  # noqa: E402

from src.dataset_config import load_config  # noqa: E402
from src.train import SKOPS_TRUSTED_TYPES  # noqa: E402

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "out")
OUT.mkdir(parents=True, exist_ok=True)
cfg = load_config(ROOT / "dataset.yaml")
v7 = sio.load(ROOT / "models/model/model.skops", trusted=SKOPS_TRUSTED_TYPES)  # champion DVC (v7)
sess = ort.InferenceSession(
    str(ROOT / "packaging/model/model.onnx"), providers=["CPUExecutionProvider"]
)  # v9


def scores(path):
    X, y = cfg.read_xy(path)
    feed = {k: X[[k]].astype(np.float64).to_numpy() for k in cfg.numeric}
    feed |= {k: X[[k]].fillna("").astype(str).to_numpy(dtype=object) for k in cfg.categorical}
    return (
        np.asarray(y).astype(int),
        v7.predict_proba(X)[:, 1],
        sess.run(["probabilities"], feed)[0][:, 1],
    )


res = {}
for name, path in [
    ("test_294", "data/processed/test.csv"),
    ("drifted_batch", "data/drift/current.csv"),
]:
    y, s7, s9 = scores(ROOT / path)
    g, info = c.gates(y, s7, s9)
    a7, a9, d, se = c.delong_paired(y, s7, s9)
    res[name] = {
        "n": int(len(y)),
        "positives": int(y.sum()),
        **{k: float(v) for k, v in info.items()},
        "dauc_ci95": [d - 1.96 * se, d + 1.96 * se],
        "cost_v7": int(np.sum(np.where(s7 >= 0.5, 1 - y, y))),
        "cost_v9": int(np.sum(np.where(s9 >= 0.5, 1 - y, y))),
        "gates": {k: bool(v) for k, v in g.items()},
    }
(OUT / "case_v7_v9.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
print(json.dumps(res, indent=2))

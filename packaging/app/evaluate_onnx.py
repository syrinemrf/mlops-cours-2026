"""Métriques du modèle SERVI (packaging/model/model.onnx) sur le jeu de test -> JSON.

Source des chiffres du README et du rapport (ROC AUC 0,817 de la v9) : c'est le fichier
ONNX embarqué dans l'image, pas un run MLflow. Même calcul que src/evaluate.py.

    uv run python packaging/app/evaluate_onnx.py   # -> reports/metrics-served.json
"""

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import onnxruntime as ort
from sklearn.metrics import confusion_matrix

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.dataset_config import load_config  # noqa: E402
from src.train import compute_metrics  # noqa: E402

MODEL = ROOT / "packaging/model/model.onnx"
OUT = ROOT / "reports/metrics-served.json"


def main() -> None:
    cfg = load_config(ROOT / "dataset.yaml")
    meta = json.loads((ROOT / "packaging/model/metadata.json").read_text(encoding="utf-8"))
    X, y = cfg.read_xy(ROOT / "data/processed/test.csv")
    feed = {c: X[[c]].astype(np.float64).to_numpy() for c in cfg.numeric}
    feed |= {c: X[[c]].fillna("").astype(str).to_numpy(dtype=object) for c in cfg.categorical}
    session = ort.InferenceSession(str(MODEL), providers=["CPUExecutionProvider"])
    (proba,) = session.run(["probabilities"], feed)
    proba = proba[:, 1]  # classe positive, comme packaging/app/serve.py
    threshold = float(meta["threshold"])
    metrics = compute_metrics(cfg, y, proba, threshold)
    tn, fp, fn, tp = confusion_matrix(y, (proba >= threshold).astype(int)).ravel()
    report = {
        "model_version": meta["model_version"],
        "run_id": meta["run_id"],
        "onnx_sha256": hashlib.sha256(MODEL.read_bytes()).hexdigest(),
        **{k: round(float(v), 4) for k, v in metrics.items()},
        "decision_threshold": threshold,
        "confusion": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
        "n_test": int(len(y)),
    }
    OUT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"v{report['model_version']} roc_auc={report['roc_auc']} -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()

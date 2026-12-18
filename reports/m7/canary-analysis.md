# Analyse du canary

- Date : 2026-12-18T22:20:40+00:00 · fenêtre `5m` · ISVC `scoring-model` (namespace `scoring-m7`)
- Trafic canary : 50 %
- **Décision : PROMOTE** → `uv run python -m pipelines.gitops promote`

| Mesure | Stable | Canary |
|---|---|---|
| Révision | `scoring-model-predictor-00001` | `scoring-model-predictor-00002` |
| model_version | 9 | 9 |
| api_version | 2.2.0-m7 | 2.2.0-m7 |
| threshold | 0.5000 | 0.5000 |
| requests | 473 | 306 |
| predictions | 473 | 304 |
| error_rate | 0.000 | 0.000 |
| p95_ms | 16.100 | 8.300 |
| positive_rate | 0.042 | 0.033 |
| mean_score | 0.103 | 0.102 |

| Garde-fou | Statut | Détail |
|---|---|---|
| observabilité | PASS | métriques du canary scrapées (up=1) |
| volume | PASS | stable 473 / canary 306 requêtes /predict (minimum 100) |
| erreurs | PASS | 5xx canary 0.00% (stable 0.00%, max 1.00%) |
| latence | PASS | P95 canary 8.3 ms (stable 16.1 ms, max 41 ms) |
| scores | PASS | PSI des scores canary/stable 0.149 (max 0.25) |
| décisions | PASS | taux de décision positive canary 3.3% vs stable 4.2% (écart -0.9%, max ±10%) |

Requêtes PromQL :

- requests : `sum by (revision) (increase(http_requests_total{namespace="scoring-m7",isvc="scoring-model",handler="/predict"}[5m]))`
- errors : `sum by (revision) (increase(http_requests_total{namespace="scoring-m7",isvc="scoring-model",handler="/predict",code=~"5.."}[5m]))`
- predictions : `sum by (revision) (increase(ml_predictions_total{namespace="scoring-m7",isvc="scoring-model"}[5m]))`
- positives : `sum by (revision) (increase(ml_predictions_total{namespace="scoring-m7",isvc="scoring-model",outcome="1"}[5m]))`
- score_sum : `sum by (revision) (increase(ml_prediction_score_sum{namespace="scoring-m7",isvc="scoring-model"}[5m]))`
- p95_seconds : `histogram_quantile(0.95, sum by (revision, le) (rate(ml_inference_latency_seconds_bucket{namespace="scoring-m7",isvc="scoring-model"}[5m])))`
- score_buckets : `sum by (revision, le) (increase(ml_prediction_score_bucket{namespace="scoring-m7",isvc="scoring-model"}[5m]))`
- model_info : `max by (revision, model_version, api_version, threshold) (ml_model_info{namespace="scoring-m7",isvc="scoring-model"})`
- up : `max by (revision) (up{namespace="scoring-m7",isvc="scoring-model"})`

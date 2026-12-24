# Prédire les départs de salariés — Syrine Maaref & Mohamed Aziz Kouch

Une chaîne MLOps complète qui entraîne, déploie et surveille un modèle de risque de départ, sur des
données RH fictives. Usage pédagogique : aucune décision réelle ne doit s'appuyer sur ce modèle.

## Organisation du binôme

**Option A (dépôt commun)** : [syrinemrf/mlops-cours-2026](https://github.com/syrinemrf/mlops-cours-2026).
Chaque membre a son propre cluster et son propre registre MLflow : les numéros de version diffèrent
d'un poste à l'autre, seul l'identifiant du run est commun.

## Projet en ligne

- **Adresse** : <https://scoring-api-652468440725.europe-west1.run.app/docs>
- **Fournisseur** : Google Cloud Run (Belgique), selon la [procédure](docs/deploiement-cloud.md).
- **État** : en ligne depuis le 2026-12-20. Le premier appel peut être plus lent, le temps du démarrage.

L'image publiée par la CI est autonome et écoute sur le port 8000. La prod Kubernetes sert
`ghcr.io/syrinemrf/mlops-cours-2026/scoring-api:2.1.28` (modèle v9, métriques Prometheus) depuis le
2026-12-24 ; Cloud Run sert encore la 2.1.8, avec le même modèle v9.

## Démarrage rapide

```bash
git clone https://github.com/syrinemrf/mlops-cours-2026.git && cd mlops-cours-2026
cp .env.example .env && make up && make pf
uv sync && uv run dvc repro && uv run dvc push
```

Pipeline, déploiement et surveillance : suivre les énoncés dans `labs/`, puis vérifier avec
`make check-m0` à `make check-m8`. Prévoir 16 Go de RAM.

Essayer l'API seule :

```bash
docker run --rm -p 8000:8000 ghcr.io/syrinemrf/mlops-cours-2026/scoring-api:2.1.28
curl http://localhost:8000/metadata      # puis http://localhost:8000/docs
```

## Cas d'usage

Classer des profils selon leur risque de départ (`Attrition = Yes`). Un départ manqué et une fausse
alerte coûtent chacun 1 : ces coûts sont provisoires
([ADR-0003](docs/adr/0003-metrique-seuil-et-selection-du-modele.md)).

## Données

- IBM HR Analytics (Kaggle, version 1) : 1 470 profils fictifs, 16 % de départs.
- 27 prédicteurs ; séparation 80/20 stratifiée, graine 42.
- Âge, genre et situation familiale sont exclus du modèle et servent à l'audit d'équité.
- Jeu validé par l'enseignant (courriel) à la place du jeu du cours.
- Détails : [dataset card](docs/dataset-card.md) et [`dataset.yaml`](dataset.yaml).

## Architecture

```
données (DVC, S3) → pipeline (Kubeflow) → registre (MLflow) → image (GitHub Actions, GHCR)
        ▲                                                              │
        └── dérive ← surveillance (Prometheus, Grafana, Loki) ← KServe ← Argo CD
```

Décisions : [liste des ADR](docs/adr/README.md).

## Modèle et résultats

Champion **v9**, régression logistique, seuil 0,5, sur 294 profils de test :

| ROC AUC | Coût métier | Départs repérés | Fausses alertes |
|---|---|---|---|
| 0,817 | 36 (47 sans modèle) | 13 sur 47 | 2 |

Source : `reports/metrics-served.json`, recalculé sur le modèle ONNX servi par `uv run python packaging/app/evaluate_onnx.py`.

Limites, équité et sécurité : [model card](model-card/model-card.md).

## Extensions

| Membre | Extension | Lien |
|---|---|---|
| Syrine | Test A/B ★★★ | [PR #12](https://github.com/syrinemrf/mlops-cours-2026/pull/12) |
| Aziz | Optimisation d'hyperparamètres Optuna (`hpo`) ★★ | [PR #17](https://github.com/syrinemrf/mlops-cours-2026/pull/17) |

Travail de recherche : reproduction critique et extension de Jia (2026),
[PR #13](https://github.com/syrinemrf/mlops-cours-2026/pull/13).

## Démo

Vidéo de trois minutes : à enregistrer. En attendant, les démonstrations réalisées sont décrites
avec leurs mesures :

- [du drift à la production en 17 min 59 s](reports/rapport-m6.md) ;
- [une dérive détectée et l'alerte reçue](reports/rapport-m7.md).

## Équipe

Syrine Maaref ([@syrinemrf](https://github.com/syrinemrf)) ·
Mohamed Aziz Kouch ([@MohamedAzizKouch](https://github.com/MohamedAzizKouch))

## Livrables

Brouillons : [rapport](docs/rapport-brouillon.pdf), [poster](docs/poster-brouillon.pdf),
[diapositives](docs/slides-brouillon.pdf) (sources dans `docs/livrables/`). Journal : [docs/journal.md](docs/journal.md). Énoncés du cours :
[labs/README.md](labs/README.md).

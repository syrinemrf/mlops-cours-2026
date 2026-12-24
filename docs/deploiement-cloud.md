# Déploiement cloud — Google Cloud Run

> **État : en ligne depuis le 2026-12-20** (premier essai le 2026-12-19). À supprimer après les notes.
> Adresse : <https://scoring-api-652468440725.europe-west1.run.app/docs> (projet `mlops-attrition-2026`). Cloud Run la construit avec le nom du service,
> le numéro du projet et la région : elle reste donc la même après un nouveau déploiement.

L'image publiée par la CI contient déjà le modèle : elle n'a besoin ni de MLflow ni du cluster.
Cloud Run la lit directement sur GHCR et fournit l'URL HTTPS.

## Coût

Le service s'arrête sans trafic et n'est alors pas facturé. Quota gratuit mensuel, partagé entre tous
les projets du même compte de facturation : 180 000 vCPU-secondes (50 h de calcul), 360 000
Gio-secondes et 2 millions de requêtes.

| Situation | Coût |
|---|---|
| Démonstration, jury, quelques essais par jour | 0 $ attendu, hors trafic sortant (quelques Ko par requête) |
| Pire cas : l'unique instance occupée jour et nuit, quota épuisé | environ 2,2 $ par jour, plus 0,40 $ par million de requêtes |

Le plafond d'une instance limite donc la dépense, même en cas d'abus. Tarifs relevés le 2026-12-19
sur la [page officielle](https://cloud.google.com/run/pricing), région `europe-west1` (Belgique).

## Procédure

1. Créer un projet Google Cloud réservé au cours, relié au compte de facturation qui porte le crédit.
2. Créer une alerte de budget à 5 $. Elle prévient par courriel, mais ne bloque pas la dépense.
3. `gcloud auth login`
4. `PROJECT=<id> ./deploy/gcp/cloud-run.sh deploy` (image de la prod Kubernetes : 2.1.28 depuis le 2026-12-24 ; le service en ligne tourne encore sur la 2.1.8), depuis Git Bash ou Linux.
5. Vérifier :

```bash
URL=$(PROJECT=<id> ./deploy/gcp/cloud-run.sh url)
curl -fsS "$URL/health"
curl -fsS "$URL/metadata" | jq .model      # attendu : model_version "9"
uv run python packaging/sample_request.py > /tmp/request.json
curl -fsS -X POST "$URL/predict" -H "Content-Type: application/json" -d @/tmp/request.json
```

   `sample_request.py` lit `data/processed/test.csv` : lancer `dvc repro` avant, sur un clone neuf.

6. Après la publication des notes : `PROJECT=<id> ./deploy/gcp/cloud-run.sh delete`.

Le jour de la soutenance, appeler `/health` quelques minutes avant : le premier appel attend le
démarrage du conteneur.

## Essai sur Cloud Run

Le 2026-12-19, sur les 294 profils de test envoyés par 8 clients : 0 échec, P50 87 ms, P95 111 ms.
ROC AUC 0,817 et 13 départs repérés sur 47, comme en local. Trois requêtes invalides ont été refusées (422).

## Essai local

Image 2.1.8 limitée à 0,25 CPU et 512 Mio, donc avec quatre fois moins de CPU que prévu : prête en
17 s environ, 112 Mio utilisés. Sur 300 prédictions envoyées par 5 clients : 0 échec, P50 87 ms, P95 99 ms.

## Pourquoi Cloud Run

AWS (ECS Express Mode) a été étudié : son équilibreur de charge est facturé en continu, soit environ
1,47 $ par jour au total, même sans trafic.

## Limites

- Une seule instance : au-delà de 20 requêtes simultanées, les suivantes attendent ou sont refusées.
- L'API est publique et sans authentification : acceptable pour des données fictives seulement.

#!/usr/bin/env bash
# Déploie l'API de scoring sur Google Cloud Run, en HTTPS, au coût le plus bas.
#   PROJECT=<id> ./deploy/gcp/cloud-run.sh deploy [tag]   active l'API et publie le service
#   PROJECT=<id> ./deploy/gcp/cloud-run.sh url            affiche l'adresse
#   PROJECT=<id> ./deploy/gcp/cloud-run.sh delete         supprime le service
# Connexion : gcloud auth login. PROJECT est obligatoire, pour ne jamais viser un autre projet.
set -euo pipefail
: "${PROJECT:?indiquer le projet Google Cloud : PROJECT=<id> $0 ...}"
REGION=${REGION:-europe-west1}
NAME=${NAME:-scoring-api}
IMAGE=ghcr.io/syrinemrf/mlops-cours-2026/scoring-api
export CLOUDSDK_CORE_DISABLE_PROMPTS=1 MSYS_NO_PATHCONV=1
g() { gcloud --project "$PROJECT" "$@"; }

case "${1:-}" in
  deploy)
    g services enable run.googleapis.com
    # Aucune instance sans trafic, une seule au maximum, CPU facturé pendant les requêtes seulement.
    g run deploy "$NAME" --image "${IMAGE}:${2:-2.1.8}" --region "$REGION" --port 8000 \
      --cpu 1 --memory 512Mi --min-instances 0 --max-instances 1 --concurrency 20 \
      --timeout 30 --cpu-throttling --allow-unauthenticated
    ;;
  url) g run services describe "$NAME" --region "$REGION" --format 'value(status.url)' ;;
  delete) g run services delete "$NAME" --region "$REGION" ;;
  *) sed -n '2,6p' "$0"; exit 64 ;;
esac

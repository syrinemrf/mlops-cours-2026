#!/usr/bin/env bash
# Déploie l'API de scoring sur AWS (Amazon ECS Express Mode), en HTTPS.
#   ./deploy/aws/ecs-express.sh deploy [tag]   crée les rôles IAM et le service
#   ./deploy/aws/ecs-express.sh status         état et URL
#   ./deploy/aws/ecs-express.sh delete         supprime le service (arrête la facturation)
# Identifiants : profil AWS local (aws configure), jamais dans Git. Coût : voir docs/deploiement-cloud.md
set -euo pipefail
export AWS_REGION=${AWS_REGION:-eu-west-3} AWS_PAGER="" MSYS_NO_PATHCONV=1
NAME=${NAME:-scoring-api}
IMAGE=ghcr.io/syrinemrf/mlops-cours-2026/scoring-api
EXEC_ROLE=ecsTaskExecutionRole
INFRA_ROLE=ecsInfrastructureRoleForExpressServices
ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
ARN="arn:aws:ecs:${AWS_REGION}:${ACCOUNT}:service/default/${NAME}"

role() { # nom, service autorisé, politique gérée par AWS
  aws iam get-role --role-name "$1" >/dev/null 2>&1 || aws iam create-role --role-name "$1" \
    --assume-role-policy-document "{\"Version\":\"2012-10-17\",\"Statement\":[{\"Effect\":\"Allow\",\"Principal\":{\"Service\":\"$2\"},\"Action\":\"sts:AssumeRole\"}]}" >/dev/null
  aws iam attach-role-policy --role-name "$1" --policy-arn "arn:aws:iam::aws:policy/service-role/$3"
}

case "${1:-}" in
  deploy)
    TAG=${2:-2.1.8}
    role "$EXEC_ROLE" ecs-tasks.amazonaws.com AmazonECSTaskExecutionRolePolicy
    role "$INFRA_ROLE" ecs.amazonaws.com AmazonECSInfrastructureRoleforExpressGatewayServices
    # Si AWS répond « Unable to assume… », les rôles viennent d'être créés : relancer après 1 min.
    aws ecs create-express-gateway-service --service-name "$NAME" \
      --execution-role-arn "arn:aws:iam::${ACCOUNT}:role/${EXEC_ROLE}" \
      --infrastructure-role-arn "arn:aws:iam::${ACCOUNT}:role/${INFRA_ROLE}" \
      --primary-container "{\"image\":\"${IMAGE}:${TAG}\",\"containerPort\":8000}" \
      --cpu 256 --memory 512 --health-check-path /health \
      --scaling-target '{"minTaskCount":1,"maxTaskCount":1}' \
      --query 'service.[serviceArn,status.statusCode]' --output text
    ;;
  status)
    aws ecs describe-express-gateway-service --service-arn "$ARN" \
      --query 'service.[status.statusCode,activeConfigurations[0].ingressPaths[0].endpoint]' --output text
    ;;
  delete)
    aws ecs delete-express-gateway-service --service-arn "$ARN" \
      --query 'service.status.statusCode' --output text
    ;;
  *) sed -n '2,6p' "$0"; exit 64 ;;
esac

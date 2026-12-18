# Déploiement cloud — Amazon ECS Express Mode

> **État au 2026-12-19 : préparé, pas encore déployé.** Le script n'a jamais été exécuté sur un compte AWS.

L'image publiée par la CI contient déjà le modèle : elle n'a besoin ni de MLflow ni du cluster.
AWS fournit l'URL HTTPS et le certificat.

## Coût

Tarifs AWS publics de Paris (`eu-west-3`), relevés le 2026-12-19 :

| Ressource | Par heure |
|---|---|
| Conteneur (0,25 vCPU, 512 Mio) | 0,0148 $ |
| Équilibreur de charge | 0,0265 $ |
| 4 adresses IPv4 publiques (hypothèse : 3 zones et 1 conteneur) | 0,0200 $ |
| **Total** | **0,061 $, soit environ 1,47 $ par jour et 45 $ pour 30 jours** |

Le trafic et les journaux s'ajoutent, pour un montant faible ici. Le budget de 50 $ couvre donc
**34 jours au plus**, et l'URL doit rester en ligne du tag `final` à la publication des notes.
Il faut déployer peu avant le rendu, puis supprimer le service.

## Procédure

1. Dans la console AWS, créer une alerte de budget à 40 $ et un utilisateur dédié au déploiement.
2. Sur le poste : `aws configure` (région `eu-west-3`). Les clés restent hors de Git.
3. `./deploy/aws/ecs-express.sh deploy 2.1.8`, depuis Git Bash ou Linux.
4. `./deploy/aws/ecs-express.sh status` affiche l'état et l'adresse.
5. Vérifier :

```bash
URL=https://adresse-affichee
curl -fsS "$URL/health"
curl -fsS "$URL/metadata" | jq .model      # attendu : model_version "9"
uv run python packaging/sample_request.py > /tmp/request.json
curl -fsS -X POST "$URL/predict" -H "Content-Type: application/json" -d @/tmp/request.json
```

6. Après la publication des notes : `./deploy/aws/ecs-express.sh delete`.

## Essai local à la même taille

Image 2.1.8 limitée à 0,25 CPU et 512 Mio : prête en 17 s environ, 112 Mio utilisés. Sur 300
prédictions envoyées par 5 clients : 0 échec, P50 87 ms, P95 99 ms.

## Limites

- Un seul conteneur, donc une courte coupure est possible en cas de panne.
- L'API est publique et sans authentification : acceptable pour des données fictives seulement.

# Rapport — Lab 6 : CI/CD/CT de bout en bout

Binôme : Syrine Maaref et Aziz (`MohamedAzizKouch`) · Dépôt : `syrinemrf/mlops-cours-2026` ·
Dataset : `ibm-hr-attrition` · Image en prod à la fin du lab :
`ghcr.io/syrinemrf/mlops-cours-2026/scoring-api:2.1.8` · `@champion` : v9

Répartition : Aziz a réalisé la partie CI et GitOps (PR #9) ; Syrine le ré-entraînement
continu et la démonstration complète (PR #10 et ce rapport).

## 1. Architecture

```
 lot dérivé ── src.detect_drift (règle ADR-0005) + rapport Evidently
      │ POST + jeton (pousse)
      ▼
 webhook CT ──(pousse)──► KFP : ingest → validate → prepare → train → evaluate
      │ suit le run              → register_challenger → promotion_gate
      │                                      │ lit/écrit (pousse)
      │                                      ▼
      │                                   MLflow (@challenger, @champion)
      │ si promu : export ONNX + commit (pousse)
      ▼
 Git main ──(déclenche)──► GitHub Actions : tests, image, scans ──(pousse)──► GHCR
      ▲                          │ commit du tag de staging (pousse)            │
      └──────────────────────────┘                                              │
      │ (tire)                                                                  │ (tire)
      ▼                                                                         ▼
   Argo CD ──(applique)──► KServe scoring-staging, scoring (prod) ◄── nœuds du cluster
```

GitHub n'a aucun accès au cluster : c'est Argo CD, dans le cluster, qui tire l'état voulu.

## 2. Temps du cycle

Cycle réel du 2026-12-18, heure locale (UTC+1). Run KFP
`878740ce-afce-4709-8709-45a2516f6f85`, dérive de 4 colonnes sur 31 (12,9 %, seuil 10 %).

| Étape | Début | Fin | Durée |
|---|---|---|---|
| Lancement de la détection → démarrage du run KFP | 21:25:26 | 21:27:01 | 1 min 35 s |
| Pipeline CT (ingest → gate) | 21:27:01 | 21:37:14 | 10 min 13 s |
| Fin du pipeline → commit du modèle (`3218a53`) | 21:37:14 | 21:37:44 | 30 s |
| Commit du modèle → commit du tag de staging par la CI (`2541fb1`) | 21:37:44 | 21:40:13 | 2 min 29 s |
| Tag de staging → staging vérifié et commit du canary (`24b34af`) | 21:40:13 | 21:42:18 | 2 min 05 s |
| Canary 10 % → commit de promotion à 100 % (`d86f0a3`) | 21:42:18 | 21:43:25 | 1 min 07 s |
| **Cycle complet (détection → commit de promotion)** | 21:25:26 | 21:43:25 | **17 min 59 s** |

La prod a ensuite été vérifiée : 8 requêtes sur 8 servies par la 2.1.8 (modèle v9).
L'instant exact de la bascule n'a pas été mesuré. Quelques instants après le commit, Argo CD
affichait encore `OutOfSync` et l'ancienne répartition 90/10 ; un rafraîchissement manuel a
été demandé, donc le délai naturel de synchronisation n'est pas connu pour cette étape.

Le pipeline CT domine (57 % du cycle). Le temps s'y perd surtout dans le démarrage des pods :
chaque étape KFP en lance deux, sur un poste à 4 cœurs saturé. Pour le raccourcir : activer le
cache sur les étapes inchangées, regrouper les petites étapes, disposer de plus de CPU.

## 3. Gates et décisions

**Gate de promotion : promue.** Les deux modèles sont évalués sur le même jeu de test issu du
lot dérivé (294 profils).

| | v9 (challenger) | v7 (champion) |
|---|---|---|
| ROC AUC | 0,8020 | 0,8128 |
| Coût métier (FN = FP = 1) | 36 | 52 |
| Précision | 0,72 | 0,46 |
| Rappel | 0,38 | 0,55 |

Règles : ROC AUC ≥ 0,70 (OK) et coût ≤ 52 (OK).

**Lecture critique.** La v9 gagne sur le coût parce qu'elle signale moins de salariés à tort,
mais elle repère moins de départs et classe légèrement moins bien. Le résultat dépend
entièrement des coûts 1:1, provisoires (ADR-0003) : la v9 a 8 faux négatifs de plus et 24 faux
positifs de moins, donc la décision s'inverse dès qu'un départ manqué coûte plus de 3 fois une
fausse alerte. Fixer ces coûts avec le métier est la première chose à faire avant un usage réel.

**Canary : promu.** 10 % du trafic, 50 requêtes envoyées à la révision candidate, toutes
valides. Cette analyse ne vérifie que la disponibilité et le format, pas la qualité ; l'analyse
sur métriques est l'objet du Lab 7.

**Auto-réparation (selfHeal).** `maxReplicas` modifié à la main en staging : Argo CD a rétabli
la valeur de Git en 5,2 s.

## 4. Points d'attention

- **Incident pendant la démo.** Le webhook a perdu la connexion à KFP (poste saturé) et
  abandonné le suivi, alors que le pipeline continuait. Un modèle promu n'aurait jamais été
  livré. Le suivi se reconnecte désormais (`wait_run`, testé). Le webhook a été relancé et le
  suivi du même run repris à la main ; la dérive n'a pas été renvoyée. La mise en prod a donc
  été lancée par ce suivi repris, avec le même code que le webhook.
- **État en mémoire.** Si le webhook redémarre pendant un run, il ne le reprend pas seul.
- **Webhook.** Jeton obligatoire (401 sans jeton, vérifié), écoute locale uniquement.
- **Gate automatique ou humaine.** Automatique ici. Pour un sujet RH, une validation humaine
  avant la prod est nécessaire : `release --no-auto-promote` s'arrête au canary.
- **Retour arrière.** Trois états à remettre d'accord : trafic, `@champion` (tag
  `previous_champion` = 7) et Git. `gitops.py rollback` traite les trois.
- **Secrets.** Dans `.env` (hors Git) et les Secrets Kubernetes ; la CI n'utilise que le
  `GITHUB_TOKEN` éphémère.
- **Numérotation.** La v9 de ce registre (run `06f69bed`) n'est pas la v9 du registre d'Aziz
  (run `2f05f4ce`) : chaque poste a son MLflow. Seul le `run_id` identifie un modèle.

## 5. Différences avec la prod

- La dérive est **simulée** (`params.yaml`, `drift.simulation` et `drift.ct_scale`) sur un jeu
  synthétique, avec des labels connus tout de suite. En réalité, un départ s'observe des mois après.
- Un seul cluster pour staging et prod ; il faudrait des environnements séparés.
- Le commit va directement sur `main` ; il faudrait une PR ouverte par un bot aux droits limités.
- Le registre MLflow devrait être partagé par l'équipe, pas propre à chaque poste.
- Manquent : secrets managés, sauvegardes testées, journal d'audit, métriques métier.

## 6. Captures

Preuves textuelles relevées pendant la démo :

```
NAME              SYNC STATUS   HEALTH STATUS
scoring-prod      Synced        Healthy
scoring-staging   Synced        Healthy

# kubectl get isvc -n scoring, pendant le canary
NAME            READY   PREV   LATEST   PREVROLLEDOUTREVISION           LATESTREADYREVISION
scoring-model   True    90     10       scoring-model-predictor-00001   scoring-model-predictor-00002

# kubectl get workflows.argoproj.io -n kubeflow
ct-pipeline-c7r2d   Succeeded
```

Run CI du commit du modèle : <https://github.com/syrinemrf/mlops-cours-2026/actions/runs/50383556297>
(succès). Les captures d'interface (Argo CD, KFP) restent à prendre avant la soutenance.

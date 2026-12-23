# ADR-0008 — Rechercher les hyperparamètres avec Optuna, mesurés par validation croisée

- **Statut :** proposé (extension `ext/optuna`)
- **Date :** 2026-12-23
- **Auteur(s) :** @MohamedAzizKouch
- **Relu par :** en attente (@syrinemrf)
- **Périmètre :** extension personnelle, protocole pédagogique A
- **Liens :** `src/optuna_search.py`, `tests/test_optuna_search.py`, expérience MLflow `scoring-optuna`, PR à renseigner

## Contexte

Le Lab 1 choisit le modèle par une grille fixe de 22 runs. Elle ne s'adapte pas : tous les points
sont évalués, y compris ceux qui sont clairement mauvais. Le jeu d'entraînement est petit
(1176 lignes) et le jeu de test contient 47 départs seulement, donc un choix fait sur le test serait
bruité et biaisé. Le poste n'a ni GPU ni beaucoup de RAM, et le cluster kind est déjà chargé.

## Options envisagées

| Option | Avantages | Inconvénients |
|---|---|---|
| Grille du Lab 1 (statu quo) | Simple, déjà en place | Coût fixe, aucune adaptation, 3 familles figées |
| **Optuna (TPE, en Python)** | Concentre les essais là où le score monte ; une dépendance seulement ; chaque essai tracé dans MLflow | Dépendance de plus ; sur un petit jeu le gain peut être nul |
| Katib (Kubeflow) | Natif Kubernetes | CRD et contrôleurs à installer, lourd pour 1176 lignes |

## Décision

1. **Nous utilisons Optuna avec l'échantillonneur TPE et une graine fixe**, dans `src/optuna_search.py`.
   La recherche couvre la famille de modèle (régression logistique, forêt aléatoire, gradient
   boosting) et ses hyperparamètres.
2. **Objectif : ROC AUC en validation croisée à 5 plis sur l'entraînement seul**, la métrique
   principale de `dataset.yaml`. Le jeu de test n'est jamais lu pendant la recherche : il sert une
   seule fois, par `src/train.py`, avec les paramètres retenus.
3. **Traçabilité** : un run parent et un run imbriqué par essai dans `scoring-optuna`, avec la
   commande d'entraînement du meilleur essai (`optuna_best.json`).
4. Résultat mesuré (30 essais, graine 42, parent `0cf748d6…`) : la régression logistique
   (`C = 1,88`) l'emporte, avec 0,854 ± 0,029 en validation croisée. Environ 20 essais sur 30 s'y
   sont concentrés. Sur le test, ce modèle donne ROC AUC 0,835 et coût 36, contre 0,837 et coût 35
   pour le défaut de `params.yaml` (`C = 1,0`).

## Conséquences

- **Positives :** la méthode de choix est reproductible, sans fuite vers le test, et le défaut du
  projet est confirmé : forêt aléatoire et gradient boosting sont moins bons ici.
- **Négatives / dette acceptée :** sur ce jeu, Optuna n'apporte pas de gain : l'écart de 0,002 est
  dans le bruit (écart-type entre plis de 0,03 ; 47 positifs au test). Nous gardons donc le modèle du
  socle. La recherche n'est pas branchée dans le pipeline KFP : elle se lance à la main. On rouvrira
  la décision si les données changent beaucoup (dérive du Lab 6) ou si le jeu grossit.
- **Vérification :** `tests/test_optuna_search.py` (reproductibilité, compatibilité des noms avec la
  ligne de commande de `train.py`, conversion de `none`) ; la CI relit `uv.lock`.

# Préenregistrement — fiabilité des départs attendus (2026-12-18)

Ce document est enregistré dans Git **avant** l'exécution de `research/jia2026/study.py`.

## Ce qui est déjà vu

- La reproduction (split 70/30, graine 42) a été exécutée avant ce document. On y a vu que la
  régression logistique avec SMOTE a un Brier plus élevé (0,170) que XGBoost (0,113) et
  signale beaucoup de faux positifs. L'hypothèse H1 n'est donc pas formulée à l'aveugle.
- Les protocoles A du cours ont déjà utilisé ces 1 470 lignes. Il n'existe pas de jeu vierge.

## Ce qui est déjà connu (et n'est donc pas revendiqué comme nouveau)

- Corriger le déséquilibre (SMOTE compris) dégrade la calibration sans améliorer l'AUC :
  van den Goorbergh et al. (2022), DOI 10.1093/jamia/ocac093 ; Carriero et al. (2024),
  arXiv 2404.19494.
- Le rééchantillonnage peut déstabiliser SHAP : plusieurs travaux récents, dont des prépublications.
- Calibrer un modèle d'attrition IBM a déjà été fait (Frontiers in Big Data, 2025,
  DOI 10.3389/fdata.2025.1699561).

## Contributions visées

1. Mesurer l'effet réel des défauts de code de l'étude d'origine sur ses chiffres publiés.
2. Évaluer la méthode à l'échelle où un service RH s'en sert : le **nombre de départs attendus
   par groupe**, et pas seulement l'AUC individuelle.
3. Décomposer exactement ces départs attendus par variable, sur l'échelle des probabilités
   calibrées, de façon additive (du salarié au service).

Une recherche rapide n'a pas trouvé de travail couvrant 2 et 3 ; ce n'est pas une revue
systématique, donc aucune primauté n'est affirmée.

## Plan

Validation croisée stratifiée 5 plis × 4 répétitions (graines 0 à 3), soit 20 tests externes.
Dans chaque entraînement externe, réglage par validation croisée 3 plis sur l'AUC, même budget
pour chaque traitement : XGBoost 8 configurations (profondeur 3/5, taux 0,05/0,1, arbres
200/400, sous-échantillonnages 0,8) ; régression logistique 8 configurations (grille d'origine).

- Traitements du déséquilibre : `none`, `smote`, `weight`.
- Calibration : `raw`, `sigmoid`, `isotonic`, apprise sur des prédictions hors pli (5 plis) du
  seul entraînement externe, à prévalence naturelle.

## Hypothèses principales (XGBoost, méthode d'origine = `smote/raw`)

Critère principal : **erreur d'effectif** = somme sur les 9 métiers de |attendus − observés|,
divisée par le nombre de salariés, sur les prédictions hors pli de chaque répétition, puis
moyenne des 4 répétitions.

- **H1** : `none/raw` a une erreur d'effectif plus faible que `smote/raw`.
- **H2** : `smote/sigmoid` a une erreur d'effectif plus faible que `smote/raw`.
- **H3** : le Spearman moyen des importances SHAP entre réentraînements est plus faible avec
  `smote` qu'avec `none`.

Décision : bootstrap apparié par salarié (2 000 tirages, stratifié sur la cible) pour H1 et H2 ;
pour H3, comparaison appariée des 20 réentraînements avec correction de Nadeau-Bengio sur la
corrélation de chaque pli au classement moyen des autres plis. Correction de Holm sur les trois.

## Analyses secondaires (exploratoires)

AUC, AP, Brier, log-loss, rapport attendus/observés ; mêmes comparaisons pour la régression
logistique ; XGBoost contre régression logistique ; tranches d'âge et départements ; accord des
deux modèles sur les variables importantes.

## Limites fixées d'avance

Données synthétiques, sans date : « départs attendus » désigne un total d'étiquettes, pas une
prévision. Le bootstrap par salarié ne couvre pas toute la variabilité d'apprentissage. SHAP
décrit le modèle, pas les causes. Tout résultat nul ou contraire sera publié.

# Préenregistrement 2 — intervalles fiables pour les départs attendus (2026-12-18)

Enregistré dans Git **avant** l'exécution de `research/jia2026/intervals.py` et
`research/jia2026/simulate.py`.

## Pourquoi

La première étude donne des totaux ponctuels. Elle a aussi montré un échec visible : 12,7 départs
attendus contre 21 observés chez les chercheurs. Un service RH a besoin de savoir **à quel point
se fier** au total d'un groupe. Jia (2026) ne donne pas d'intervalle à ce niveau.

## Déjà connu

- Si les probabilités sont exactes et les individus indépendants, le total suit une loi de
  Poisson-binomiale. Des prédictions calibrées individuellement ne garantissent pas des totaux
  calibrés.
- La calibration par sous-groupe (multicalibration) améliore peu un modèle tabulaire déjà
  calibré : Hansen et al. (2024), [arXiv 2406.06487](https://arxiv.org/abs/2406.06487).

Nous assemblons des outils connus (bayésien empirique, bootstrap) pour une question que nous
n'avons pas trouvée traitée en attrition. La nouveauté revendiquée est l'assemblage et sa
validation, pas les outils.

## Méthodes comparées (intervalle à 90 %)

| Nom | Probabilités | Intervalle |
|---|---|---|
| `jia` | XGBoost + SMOTE, non calibré (méthode d'origine) | Poisson-binomiale |
| `plugin` | régression logistique calibrée (sigmoïde) | Poisson-binomiale |
| `group` | `plugin` + écart propre à chaque groupe, rétréci vers zéro | ajoute l'incertitude de l'écart |
| `full` | `group` | ajoute l'incertitude d'apprentissage (30 réentraînements bootstrap) |

Écart de groupe : u_g ~ N(0, τ²) sur l'échelle logit, estimé sur des prédictions hors pli du
seul entraînement ; τ² par maximum de vraisemblance marginale (bayésien empirique). Si les
groupes sont déjà bien calibrés, τ² tend vers zéro et la méthode se réduit à `plugin`.

## Données

1. IBM HR : 9 métiers ; validation croisée 5 plis × 4 répétitions, graines 10 à 13 (nouveaux
   découpages, mêmes salariés que l'étude 1).
2. HR_comma_sep (Kaggle `giripujar/hr-analytics`, version 1, CC0, données simulées) : doublons
   exacts retirés, 10 départements ; même validation croisée, 2 répétitions.
3. Semi-synthétique : vraies caractéristiques IBM, départs simulés selon des probabilités
   **connues**, pour mesurer la couverture sur beaucoup de tirages. Deux mondes : `logistic`
   (favorable à notre modèle) et `trees` (favorable à XGBoost). Chacun avec et sans choc de
   groupe au moment du test (écart-type 0,5 sur le logit), imprévisible depuis l'entraînement.
   Métier comme groupe, 100 tirages par scénario.

## Hypothèses principales (IBM HR)

Score d'intervalle (Winkler ; plus bas = mieux, pénalise la largeur et les ratés), moyen sur les
9 métiers, divisé par la racine de l'effectif du groupe.

- **H4** : `full` a un meilleur score d'intervalle que `jia`.
- **H5** : `group` a une erreur d'effectif plus faible que `plugin`.
- **H6** : la couverture empirique de `full` est plus proche de 90 % que celle de `jia`
  (écart absolu moyen sur les plis).

Test apparié sur les 20 plis avec correction de Nadeau-Bengio, puis Holm sur les trois.

## Attentes déclarées

- Avec un choc de groupe imprévisible, **toutes** les méthodes devraient couvrir moins de 90 %.
- Dans le monde `trees`, notre méthode peut faire moins bien que `jia`.

Les autres comparaisons sont exploratoires. Tout résultat nul ou contraire sera publié.

## Écarts au protocole (ajoutés après l'analyse, 2026-12-19)

- H5 n'était pas testable en pratique : le métier est déjà une variable du modèle, donc l'écart de
  groupe estimé est nul partout.
- `ablation.py` a été ajouté après lecture des résultats : c'est une analyse exploratoire.

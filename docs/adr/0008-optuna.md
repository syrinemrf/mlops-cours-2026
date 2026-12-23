# ADR-0008 — Rechercher les hyperparamètres avec Optuna, mesurés par validation croisée

- **Statut :** accepté (extension `ext/optuna`, déclarée `hpo`)
- **Date :** 2026-12-23
- **Auteur(s) :** @MohamedAzizKouch
- **Relu par :** @syrinemrf (2026-12-24)
- **Périmètre :** extension personnelle, protocole pédagogique A
- **Liens :** PR #17, issue du cours #9, `src/optuna_search.py`, `params.yaml` (section `hpo`), expérience MLflow `scoring-optuna`

## Contexte

Le Lab 1 choisit le modèle par une grille fixe de 22 runs, qui évalue tous les points, y compris
les mauvais. Le jeu d'entraînement est petit (1176 lignes) et le test ne contient que 47 départs :
choisir sur le test serait bruité et biaisé. Le poste n'a ni GPU ni beaucoup de RAM, et le cluster
kind est déjà chargé.

## Options envisagées

| Option | Avantages | Inconvénients |
|---|---|---|
| Grille du Lab 1 (statu quo) | Simple, déjà en place | Coût fixe, aucune adaptation, pas d'élagage |
| **Optuna (TPE + pruner)** | Concentre les essais, abandonne les mauvais, une seule dépendance, essais tracés dans MLflow | Dépendance de plus ; sur un petit jeu le gain peut être nul |
| Katib (Kubeflow) | Natif Kubernetes | CRD et contrôleurs à installer, lourd pour 1176 lignes |

## Décision

1. **Nous utilisons Optuna (TPE, graine fixe, `MedianPruner`)** dans `src/optuna_search.py`.
   L'espace de recherche, le budget (`n_trials` ou `timeout`), le nombre de workers et le pruner
   sont versionnés dans la section `hpo` de `params.yaml`.
2. **Objectif : ROC AUC en validation croisée à 5 plis sur l'entraînement seul**, métrique
   principale de `dataset.yaml`. Le coût métier au seuil optimal est enregistré à chaque essai.
3. **Le jeu de test n'est lu qu'après la recherche**, pour comparer le meilleur essai au modèle du
   socle avec un intervalle de confiance (bootstrap apparié, 2000 rééchantillons).
4. **Traçabilité :** un run MLflow enfant par essai (terminé ou élagué), sous un run parent de
   l'expérience `scoring-optuna`, avec le graphique d'importance des hyperparamètres.
5. **Résultat mesuré** (run parent `015d1dfa…`, 30 essais, graine 42) : 9 essais élagués ; la
   régression logistique (`C = 1,88`) l'emporte avec 0,854 ± 0,029 en validation croisée ; au test,
   ROC AUC 0,8350 contre 0,8369 pour le socle, gain −0,0018, IC95 % [−0,0049 ; +0,0012].
   Deux lancements donnent le même meilleur essai (n°26). Durée : 52 s sur le poste.
6. **Étape du pipeline KFP :** `tune_hyperparams` s'exécute avant `train` (paramètre `tune`, faux
   par défaut : le pipeline du socle reste inchangé). L'étude est stockée en SQLite sur un volume
   (`infra/kfp/optuna-pvc.yaml`, compilation avec `OPTUNA_PVC`) et les essais tournent sur 2
   workers. Le meilleur modèle est enregistré `@challenger` par l'étape `register_model` existante
   et ne devient `@champion` que par la gate. Run KFP du 2026-12-23 (parent MLflow `a1b62887…`) :
   30 essais (19 terminés, 11 élagués), meilleur essai n°15 (régression logistique, `C = 0,276`,
   CV 0,856), challenger v12. Au test : gain de +0,0011 sur le socle, IC95 % [−0,0042 ; +0,0065].
   Avec 2 workers l'ordre des essais change : le meilleur essai diffère du lancement local.

## Conséquences

- **Positives :** choix reproductible et sans fuite vers le test ; espace et budget modifiables
  sans toucher au code ; les essais inutiles sont abandonnés tôt.
- **Négatives / dette acceptée :** sur ce jeu, aucun gain démontré (l'intervalle contient 0) : le
  modèle du socle reste le bon choix. Avec plusieurs workers (`n_jobs > 1`) l'ordre des essais n'est
  plus reproductible ; la reproductibilité est garantie pour `n_jobs = 1`. On rouvrira la décision si
  les données changent fortement (dérive du Lab 6) ou si le jeu grossit.
- **Vérification :** `tests/test_optuna_search.py` (même graine → même meilleur essai, budget en
  durée, espace compatible avec `train.py`, comparaison au socle) ; CI qui relit `uv.lock`.

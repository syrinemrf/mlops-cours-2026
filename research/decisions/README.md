# Fiabilité statistique des décisions automatiques du pipeline

Étude de recherche menée sur ce pipeline : à quelle fréquence la porte de promotion, la règle de dérive et le test A/B
se trompent-ils sur de petites données tabulaires, et des règles calibrées font-elles mieux, décision par décision et
sur toute la boucle de ré-entraînement continu ?

Article : `paper/main.pdf` (« Coin Flips in the Loop? Statistical Reliability of Automated Promotion, Drift and A/B
Decisions in MLOps on Small Tabular Data », format LNCS, 12 pages).

## Contenu

| Fichier | Rôle |
|---|---|
| `PROTOCOL.md` | Protocole préenregistré, figé avant tout calcul de confirmation (commits 8a43959 et bd54f5e) |
| `litterature.md` | Revue de littérature et références vérifiées |
| `core.py` | Mondes semi-synthétiques, réplique du modèle du pipeline, portes G0 à G4, règles de dérive R0 à R3 |
| `sims.py` | Étude A (portes de promotion) et étude B (alarmes de dérive) |
| `abtest.py` | Étude C (tests A/B : horizon fixe, coups d'œil, mSPRT) |
| `loop.py` | Étude D (boucle sur 24 mois, avec bugs de pipeline) |
| `case.py` | Étude de cas : les portes appliquées à la vraie promotion de v9 contre v7 |
| `analyse.py` | Tests H1 à H6 (Holm sur 12 tests) et tableaux exploratoires |
| `figs.py` | Figures (palette vérifiée avec le validateur dataviz) |
| `wave.py` | Exécution par vagues des lots de `jobs2.txt` |
| `out/` | Sorties brutes compressées (une ligne par réplication) et `out/analyse/` |
| `data/HR_comma_sep.csv` | Jeu de réplication (Kaggle `giripujar/hr-analytics`, CC0) |

## Reproduire

Environnement des runs publiés : Python 3.11.9 sous Windows, scikit-learn 1.8.0, numpy 2.4.4, scipy 1.17.1, pandas 3.0.1.
Avec ces versions, les sorties sont reproduites au bit près. Avec d'autres versions (par exemple scikit-learn 1.9.1), les
mondes W-lr et les décisions ne changent pas, mais le boosting de W-gbm change légèrement ; les valeurs de vérité de
W-gbm bougent alors au troisième chiffre.

Les simulations utilisent le fichier Kaggle d'origine du jeu IBM (`WA_Fn-UseC_-HR-Employee-Attrition.csv`, 35 colonnes,
SHA-256 `a5c31e38…7659`, vérifiée au chargement). `data/raw/dataset.csv` du pipeline en est une version transformée
(constantes retirées, échelles ordinales en libellés) : il sert à l'étude de cas, pas aux simulations.

```bash
cd research/decisions
export XP_IBM=/chemin/vers/WA_Fn-UseC_-HR-Employee-Attrition.csv
python sims.py A --data ibm --world lr --reps 1000 --start 0 --out out   # idem gbm, comma ; B de même
python loop.py --data ibm --world lr --traj D1 --pi 0.2 --reps 300 --start 0 --out out
python abtest.py --out out
python analyse.py out
python figs.py out figs
# depuis la racine du dépôt, avec l'environnement du projet :
python research/decisions/case.py research/decisions/out
```

## Résultats principaux

- 8 hypothèses préenregistrées sur 12 sont confirmées.
- La porte actuelle (AUC ≥ 0,70) promeut 99 à 100 % des challengers défectueux. La porte appariée de non-infériorité
  en promeut moins de 0,5 %.
- Avec 294 lignes de test, aucune porte n'est à la fois sûre et réactive. La porte sûre n'accepte que 10 à 28 % des
  modèles vraiment meilleurs (H3 rejetée).
- Les règles de dérive sans étiquettes ne voient jamais la dérive de concept. Le seuil fixe du PSI réagit au bruit des
  petits lots.
- Regarder un test A/B chaque jour fait passer le taux de faux positifs de 5 % à 21–41 %.
- Sur la vraie promotion de v9 (AUC 0,817 contre 0,837 pour v7), la porte appariée aurait refusé la promotion.

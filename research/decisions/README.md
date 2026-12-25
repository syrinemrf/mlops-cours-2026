# Fiabilité statistique des décisions automatiques du pipeline

Étude de recherche menée sur ce pipeline : à quelle fréquence la porte de promotion, la règle de dérive et le test A/B
se trompent-ils sur de petites données tabulaires, et des règles calibrées font-elles mieux, décision par décision et
sur toute la boucle de ré-entraînement continu ?

Article : `paper/main.pdf` (« Promote, Alarm, Conclude: How Reliable Are the Automated Decisions of an MLOps Pipeline on
Small Tabular Data? », format LNCS).

L'étude s'est faite en deux étapes, chacune avec un protocole figé avant ses calculs (`PROTOCOL.md`). Un audit de
l'étape 1 a trouvé deux défauts dans la simulation de la boucle ; l'étape 2 les corrige et élargit les preuves à trois
jeux réels. Les sorties de l'étape 1 sont conservées telles quelles.

## Contenu

| Fichier | Rôle |
|---|---|
| `PROTOCOL.md` | Protocole fixé à l'avance en deux étapes (commits 8a43959 et bd54f5e, puis a2af974) |
| `litterature.md` | Revue de littérature et références vérifiées |
| `core.py` | Mondes semi-synthétiques, réplique du modèle du pipeline, portes G0 à G4, règles de dérive R0 à R3 |
| `sims.py` | Étude A (portes de promotion) et étude B (alarmes de dérive) |
| `abtest.py` | Étude C (tests A/B : horizon fixe, coups d'œil, mSPRT) |
| `loop.py` | Étude D (boucle sur 24 mois, avec bugs de pipeline) |
| `case.py` | Étude de cas : les portes appliquées à la vraie promotion de v9 contre v7 |
| `analyse.py` | Tests H1 à H6 (Holm sur 12 tests) et tableaux exploratoires |
| `figs.py` | Figures (palette vérifiée avec le validateur dataviz) |
| `wave.py`, `wave3.py` | Exécution par vagues des lots (`jobs2.txt` ; politique P1_ct) |
| `out/` | Sorties brutes compressées de l'étape 1 (une ligne par réplication) et `out/analyse/` |
| `loop2.py` | Étape 2, étude D2 : boucle corrigée (jeu de test propre, coût de Bayes pondéré, porte shadow P5) |
| `simsR.py` | Étape 2, étude R : portes sur trois jeux réels avec leurs vraies étiquettes |
| `abtest2.py` | Étape 2 : coups d'œil à partir du jour 14 |
| `analyse2.py`, `figs2.py` | Tests H5′, H6′, H7, H8 (Holm sur 8 tests), tableaux et figures de l'étape 2 |
| `fetch_ext.py` | Télécharge Bank Marketing, Default of Credit Card Clients et Adult depuis OpenML (SHA-256 vérifiées) |
| `wave4.py` | Exécution des lots de l'étape 2 |
| `out2/` | Sorties brutes compressées de l'étape 2 et `out2/analyse/` |
| `paper/assemble.py` | Assemble `paper/main.tex` en lisant les chiffres dans les sorties |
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

Étape 2 :

```bash
python fetch_ext.py data_ext            # trois jeux réels (OpenML), non versionnés
python wave4.py 4                       # tous les lots de l'étape 2, 4 processus à la fois
python abtest2.py --out out2
python analyse2.py out out2
python figs2.py out2 figs
python paper/assemble.py
```

## Écart au protocole

Le protocole prend pour règle du pipeline la porte d'entraînement G0 (`src/promote.py` : AUC ≥ 0,70). Le pipeline de
ré-entraînement continu (`pipelines/ct_pipeline.py`) utilise une seconde porte, G5 : G0 et un coût métier du
challenger qui ne dépasse pas celui du champion sur les mêmes lignes. G5 et la politique P1_ct (R0 puis G5) ont été
ajoutées après les calculs de confirmation ; elles sont exploratoires. G5 se calcule exactement à partir des sorties
de l'étude A. P1_ct a tourné sur les mêmes flux et les mêmes graines (`loop.py --extra`, sorties `out/Dct_*`).

## Défauts trouvés dans l'étape 1 et étape 2

Un audit indépendant du code et des sorties de l'étape 1 a confirmé les études A à C et trouvé deux défauts dans
l'étude D (`loop.py`) :

1. À chaque ré-entraînement, la fenêtre de 1 470 lignes était découpée au hasard : le jeu de test de la porte contenait
   des lignes d'entraînement du champion. Le champion y est avantagé (écart d'AUC observé de −0,03 en moyenne au lieu
   de 0 sans changement), ce qui biaise toutes les portes appariées contre le challenger.
2. Le coût de Bayes n'était pas pondéré par la population du mois : le niveau du regret était surestimé sous dérive de
   population (les écarts entre politiques ne changent pas).

L'étape 2 (`PROTOCOL.md`, section 11, commit a2af974, avant ses calculs) corrige la boucle : le jeu de test est fait
des 294 lignes les plus récentes que le champion n'a pas vues. Elle ajoute une porte « shadow » (P5), quatre hypothèses
sur de nouvelles graines, et l'étude R sur données réelles. H5 et H6 de l'étape 1 sont remplacées par H5′ et H6′.

## Résultats principaux

- 16 tests sur 20 fixés à l'avance sont confirmés (8 sur 12 à l'étape 1, 8 sur 8 à l'étape 2) ; H3 et H4 échouent.
- À 294 lignes de test, la porte d'entraînement (AUC ≥ 0,70) promeut 99 à 100 % des challengers défectueux sur IBM HR
  et Adult, et 50 à 58 % sur Bank et Credit, dont l'AUC est proche du plancher : selon le jeu, c'est un tampon
  automatique ou un tirage à pile ou face. La porte CT (même plancher et coût non supérieur) en promeut 4 à 23 %
  (61 % dans un monde simulé), la porte appariée de non-infériorité au plus 1 %.
- Aucune porte n'est à la fois sûre et réactive à 294 lignes : la porte sûre n'accepte que 10 à 28 % des modèles
  vraiment meilleurs (H3 rejetée), 11 à 22 % sur données réelles.
- Boucle corrigée, 24 mois avec bugs, 1 200 runs par monde : ré-entraîner tous les trois mois derrière la porte
  appariée (P4) fait 7 à 8 promotions nuisibles et baisse le regret de 0,08 à 0,13 point par rapport à ne jamais
  ré-entraîner ; la politique CT réelle en fait 48 à 56, la comparaison naïve 210 à 308 (avec le meilleur regret).
  La porte shadow est la plus sûre (0 à 5) mais s'adapte moins vite.
- Les règles de dérive sans étiquettes ne voient jamais la dérive de concept. Le seuil fixe du PSI détecte une dérive
  légère plus souvent sur 100 lignes que sur 1 000.
- Regarder un test A/B chaque jour fait passer le taux de faux positifs de 5 % à 22–41 % (17–31 % si l'on attend le
  jour 14).
- Sur la vraie promotion de v9, réévaluée sur le jeu de test d'origine (AUC 0,817 contre 0,837 pour v7, 36 erreurs contre
  35), toutes les portes comparatives, y compris G5, auraient refusé v9 ; l'écart reste dans le bruit.

## Limites connues (relecture indépendante du 25/12/2026)

- La règle de dérive R0 est appliquée ici aux 30 colonnes de caractéristiques ; la règle déployée teste aussi la
  colonne cible (31 colonnes) et demande donc 4 colonnes en dérive au lieu de 3.
- La porte CT réelle a évalué v9 et v7 sur les lignes mises de côté du lot dérivé, que ni l'un ni l'autre n'avait
  vues : il n'y a pas de fuite dans le pipeline réel. Une version précédente de l'article le laissait entendre à tort.
- La porte shadow (P5) n'évalue qu'un candidat à la fois : un candidat refusé occupe neuf mois, soit environ trois
  candidats par run contre huit pour P4. La comparaison avec P4 n'est donc pas à armes égales.
- Les gains de regret sont petits (0,08 à 0,13 point de coût) et la comparaison naïve (P2) a le meilleur regret.
- Les hypothèses de l'étape 2 ont été écrites après les résultats de l'étape 1 ; H1, H2, H6, H6′ et H8 étaient
  attendues par construction. Les tests informatifs sont H3, H4, H5′ et H7.
- Réutilisation résiduelle dans la boucle corrigée : après une promotion, une politique déclenchée peut tester le
  challenger suivant sur des lignes qui ont servi à choisir le champion (7 à 35 % de ces portes sous dérive de
  covariables).
- Pas de tests unitaires pour `research/decisions` (DeLong, portes) ; à ajouter.

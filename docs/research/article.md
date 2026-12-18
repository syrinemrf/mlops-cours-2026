# Du score individuel aux départs attendus : reproduction critique et extension de Jia (2026)

Syrine Maaref — avec assistance IA pour le code et la rédaction · 2026-12-18
Code : `research/jia2026/` · Protocoles figés : [1](preregistration.md), [2](preregistration2.md)

## Résumé

Jia (2026) prédit l'attrition sur le jeu synthétique IBM HR avec XGBoost, SMOTE et SHAP (ROC AUC
publiée : 0,773).

- **Reproduction.** Nous retrouvons les valeurs publiées à neuf décimales, mais seulement avec le
  modèle du dernier pli de validation croisée, pas avec le modèle final annoncé. Une erreur de
  jointure fausse aussi l'audit d'équité ; la corriger change les conclusions par âge.
- **Question nouvelle.** Un service RH raisonne en effectifs : combien de départs par métier, et
  avec quelle marge ? Nous évaluons les **départs attendus par groupe et leur intervalle à 90 %**.
- **Résultat principal.** La calibration est le premier levier de fiabilité des intervalles. Dans nos
  simulations sans choc, XGBoost + SMOTE couvre 85 à 87 % des totaux au lieu de 90 %, XGBoost seul
  81 à 82 %, XGBoost calibré 91 à 92 %. Sur un second jeu, la méthode d'origine tombe à 64 %.
- **Résultats négatifs.** Nos six hypothèses préenregistrées sur IBM HR ne sont pas confirmées.
  L'ablation et les simulations qui portent le résultat principal sont exploratoires.

## 1. Questions

1. Les résultats publiés correspondent-ils au protocole annoncé ?
2. Les probabilités restent-elles fiables une fois additionnées par groupe ?
3. Peut-on expliquer un effectif attendu, et pas seulement un score individuel ?
4. Quelle marge d'erreur donner à cet effectif, et de quoi dépend sa fiabilité ?

## 2. Reproduction

Même source (Kaggle version 1, SHA-256 contrôlé), mêmes 49 colonnes, même découpage 70/30
(graine 42), mêmes versions de bibliothèques, mêmes 98 configurations. Le code de l'auteur n'a
pas été exécuté : nous avons réimplémenté la spécification relevée lors de l'audit de son
archive publique. La recherche d'hyperparamètres retombe sur **les mêmes réglages que l'auteur
pour les quatre modèles**.

### 2.1 Le modèle évalué n'est pas le modèle annoncé

| XGBoost, test de 441 salariés | ROC AUC | AP | Brier | VN / FP / FN / VP |
|---|---|---|---|---|
| Valeurs de l'auteur | 0,7728587743 | 0,4794031116 | 0,1185923964 | 352 / 18 / 47 / 24 |
| Modèle du **dernier pli** | 0,7728587743 | 0,4794031116 | 0,1185923964 | 352 / 18 / 47 / 24 |
| Modèle réentraîné sur tout le train | 0,7770 | 0,5063 | 0,1127 | 353 / 17 / 46 / 25 |

L'égalité complète indique que le défaut de code (composants partagés entre les plis) a bien
affecté le résultat publié. Son effet sur l'AUC est petit, +0,004 pour XGBoost, très inférieur à
l'incertitude (IC 95 % du modèle corrigé : [0,715 ; 0,839]). La conclusion qualitative de
l'article, pas de supériorité de XGBoost sur la régression logistique, reste vraie : après
correction, 0,777 contre 0,803.

### 2.2 L'audit d'équité portait sur les mauvaises personnes

Le code associe les prédictions aux 441 premières lignes du fichier, et non aux 441 salariés du
test. Les effectifs le confirment : 262 hommes et 179 femmes dans son archive, contre 272 et 169
en réalité. Rappel au seuil 0,5, modèle inchangé, seule la jointure est corrigée :

| Âge | Jointure défectueuse : rappel (départs) | Jointure corrigée : rappel (départs) | IC 95 % corrigé |
|---|---|---|---|
| 30 ans et moins | 0,20 (15) | **0,50** (28) | [0,33 ; 0,67] |
| 31 à 40 ans | 0,37 (41) | 0,26 (23) | [0,13 ; 0,46] |
| 41 à 50 ans | 0,25 (8) | 0,33 (12) | [0,14 ; 0,61] |
| Plus de 50 ans | 0,57 (7) | **0,00** (8) | [0,00 ; 0,32] |

La conclusion s'inverse entre les plus jeunes et les plus âgés. Les groupes comptent peu de
départs : ces rappels situent l'erreur, ils ne mesurent pas précisément l'équité.

## 3. Expérience préenregistrée

Validation croisée 5 plis × 4 répétitions, réglage interne, trois traitements du déséquilibre
(aucun, SMOTE, pondération) et trois calibrations (aucune, sigmoïde, isotonique) apprises sur le
seul entraînement. Critère principal, l'**erreur d'effectif** : somme sur les 9 métiers de
|départs attendus − observés|, rapportée au nombre de salariés.

### 3.1 Hypothèses principales (XGBoost) : aucune n'est confirmée

| Hypothèse | Écart | IC 95 % | p (Holm) | Verdict |
|---|---|---|---|---|
| H1 : sans SMOTE, l'erreur d'effectif est plus faible | +0,011 | [−0,002 ; +0,017] | 0,36 | non confirmée |
| H2 : calibrer après SMOTE la réduit | +0,005 | [−0,005 ; +0,010] | 0,43 | non confirmée |
| H3 : SMOTE rend SHAP moins stable (écart de Spearman) | +0,029 | [−0,013 ; +0,071] | 0,36 | non confirmée |

Les trois écarts vont même dans le sens opposé à celui attendu. Sur ce jeu, la critique habituelle de SMOTE
ne s'applique donc pas à l'XGBoost de Jia, du moins pour les effectifs par métier.

### 3.2 Analyses secondaires (exploratoires, sans correction de multiplicité)

| Variante | ROC AUC | Brier | Attendus / observés | Erreur d'effectif (métier) |
|---|---|---|---|---|
| XGBoost + SMOTE (méthode d'origine) | 0,806 | 0,103 | 1,03 | 0,014 |
| XGBoost sans correction | 0,817 | 0,099 | 0,87 | 0,025 |
| Régression logistique + SMOTE | 0,831 | 0,167 | **2,45** | **0,233** |
| Régression logistique + SMOTE + sigmoïde | 0,831 | 0,097 | 1,00 | 0,008 |
| Régression logistique sans correction + sigmoïde | **0,835** | **0,094** | 0,97 | 0,008 |
| Même prévalence pour tous | — | 0,135 | 1,00 | 0,065 |

- **L'effet de SMOTE dépend du modèle.** Pour la régression logistique, il multiplie les départs
  attendus par 2,45 ; l'écart d'erreur avec la version calibrée est de −0,225
  [−0,228 ; −0,199]. Une AUC quasi identique (0,831 contre 0,835) ne laisse rien voir du problème.
- **Le modèle simple suffit.** La régression logistique calibrée a la meilleure AUC et le meilleur
  Brier moyens des variantes testées ; ces écarts n'ont pas été testés statistiquement.
- **Les explications dépendent du modèle.** Les importances SHAP de XGBoost et de la régression
  logistique, sans correction, ont un Spearman moyen de 0,49 seulement. Le classement publié
  décrit donc en partie le modèle choisi. `OverTime` arrive en tête dans les deux cas.

## 4. Décomposer les départs attendus

Pour un groupe G de N salariés :

> départs attendus(G) = N × référence + somme des contributions de chaque variable

Les contributions sont des valeurs de Shapley calculées directement sur la **probabilité
calibrée**, au niveau des 30 variables d'origine. Le SHAP usuel de XGBoost est additif en
log-odds : ses sommes ne sont pas des nombres de départs. Ici, les contributions s'additionnent
du salarié au métier, au département et à l'entreprise, avec un résidu maximal de 3 × 10⁻¹⁶.

Exemple, régression logistique calibrée sans correction du déséquilibre, 441 salariés de test :

| Groupe | Salariés | Référence | Attendus | Observés | Contributions principales (en départs) |
|---|---|---|---|---|---|
| Ventes | 129 | 19,9 | 26,2 | 24 | métier +6,0 ; statut marital +1,1 ; satisfaction au travail −1,1 |
| Commerciaux juniors (*Sales Representative*) | 31 | 4,8 | 12,7 | 11 | métier +4,7 ; ancienneté totale +0,8 ; âge +0,8 |
| Techniciens de laboratoire | 77 | 11,9 | 16,5 | 14 | métier +5,6 ; heures supplémentaires −2,1 ; statut marital +1,2 |
| Chercheurs (*Research Scientist*) | 97 | 14,9 | 12,7 | **21** | métier −4,1 ; ancienneté totale +1,1 ; implication −1,1 |

La dernière ligne montre l'intérêt du contrôle : le modèle sous-estime nettement les départs des
chercheurs, et sa contribution « métier » y est négative. Une explication ne vaut que si
l'effectif qu'elle explique est juste ; attendus et observés doivent toujours être affichés
ensemble.

**Sensibilité.** Ces chiffres utilisent 200 salariés de comparaison. Avec 50, la contribution du
métier bouge d'au plus 0,6 départ dans ces quatre groupes, mais la référence baisse d'un cinquième
(Ventes : 15,8 au lieu de 19,9). Les deux calculs sont dans `reports/research/`. Il faut donc
publier la référence avec les contributions.

**Point éthique.** L'âge et le statut marital contribuent ici parce que le protocole de Jia les
garde parmi les variables. Le modèle en production dans notre projet les exclut (ADR-0002).

## 5. Quelle marge d'erreur pour un effectif ?

Second protocole, figé avant l'exécution : [preregistration2.md](preregistration2.md). L'intervalle
à 90 % du nombre de départs d'un groupe vient d'abord de la loi de Poisson-binomiale (somme de
tirages indépendants). Nous testons deux ajouts : un écart propre à chaque groupe (bayésien
empirique) et l'incertitude d'apprentissage (30 réentraînements bootstrap).

**Score d'intervalle** (Winkler, divisé par la racine de l'effectif) : il pénalise les intervalles
larges et les ratés ; plus bas = mieux.

### 5.1 Hypothèses sur IBM HR : aucune n'est confirmée

| Hypothèse | Écart | IC 95 % | Verdict |
|---|---|---|---|
| H4 : la méthode complète a un meilleur score d'intervalle que Jia | +0,017 | [−0,411 ; +0,445] | non confirmée |
| H5 : l'écart de groupe réduit l'erreur d'effectif | 0 | — | non confirmée |
| H6 : la couverture est plus proche de 90 % que celle de Jia | +0,010 | [−0,056 ; +0,076] | non confirmée |

**H5 était mal conçue.** Le métier est déjà une variable du modèle : il ne reste rien à corriger, et
l'écart estimé vaut zéro dans les 230 ajustements. Vérification faite sur un pli, la correction
s'active si on retire le métier des variables (τ = 0,4). Elle ne servirait que pour un groupe
absent du modèle.

Sur 20 plis d'un seul jeu, le test a peu de puissance. Toutes les méthodes couvrent d'ailleurs plus
de 90 %, en partie parce que la stratification fixe le total de départs du test.

### 5.2 D'où vient la fiabilité ? Ablation (exploratoire)

![Couverture des intervalles à 90 %](figures/couverture.png)

| Score d'intervalle | IBM HR | HR_comma_sep | Simulé logistique | Simulé arbres |
|---|---|---|---|---|
| XGBoost + SMOTE (Jia) | 1,14 | 2,33 | 1,64 | 1,47 |
| XGBoost seul | 1,50 | **0,45** | 2,06 | 1,82 |
| XGBoost calibré | 1,19 | **0,45** | 1,55 | 1,39 |
| XGBoost + SMOTE, calibré | 1,16 | 0,53 | 1,56 | 1,34 |
| Logistique calibrée | 1,17 | 1,68 | 1,34 | 1,34 |
| Logistique calibrée + apprentissage | 1,16 | 1,57 | **1,31** | **1,29** |

Simulations : départs tirés selon des probabilités connues, 100 tirages par monde, sans choc.

1. **La calibration est le levier principal.** En simulation, elle fait gagner 5 à 14 points de
   couverture à XGBoost, avec ou sans SMOTE. Elle rétablit les 90 % sans choc ; avec un choc, elle
   s'en approche seulement. Sur HR_comma_sep, XGBoost seul n'en avait pas besoin.
2. **SMOTE n'est pas toujours le coupable.** Sur IBM HR et en simulation, XGBoost seul est encore
   moins fiable que XGBoost + SMOTE. Sur HR_comma_sep, c'est l'inverse : SMOTE fait passer la
   couverture de 98 % à 64 %. On ne peut pas le prévoir sans mesurer.
3. **Aucun modèle ne gagne partout.** Sur HR_comma_sep, XGBoost bat nettement la régression
   logistique. Notre méthode complète n'est donc pas une recette universelle.
4. **L'incertitude d'apprentissage aide un peu.** En simulation, le score s'améliore de 0,04 à 0,11
   par rapport à la version sans elle. L'intervalle de cet écart exclut zéro dans trois scénarios
   sur quatre.
5. **Un choc imprévu reste dangereux.** Si un métier change de comportement après l'entraînement,
   la couverture baisse de 4 à 8 points selon la méthode.

Deux de nos attentes déclarées étaient fausses : la méthode complète garde 90 % dans un des mondes
avec choc, et elle bat la méthode de Jia même dans le monde fondé sur des arbres.

### 5.3 Ce que voit un service RH

![Départs attendus et observés par métier](figures/intervalles-par-metier.png)

Un seul découpage, choisi avant l'analyse (répétition 0, pli 0). Pour 73 cadres commerciaux, on
annonce 14 départs, probablement entre 10 et 20. Pour 15 directeurs de recherche, entre 0 et 2 :
un chiffre unique serait trompeur.

**Recommandation.** Calibrer les probabilités, vérifier la couverture sur des groupes réels, et
afficher l'intervalle plutôt que le seul total.

## 6. Ce qui est nouveau, ce qui ne l'est pas

Déjà connu : la dégradation de la calibration par SMOTE
([van den Goorbergh et al., 2022](https://doi.org/10.1093/jamia/ocac093) ;
[Carriero et al., 2024](https://arxiv.org/abs/2404.19494)), et la calibration d'un modèle
d'attrition IBM ([Frontiers in Big Data, 2025](https://doi.org/10.3389/fdata.2025.1699561)).

Notre apport :
1. la preuve numérique que le résultat publié vient du modèle du dernier pli, et la correction de
   l'audit d'équité ;
2. l'évaluation d'un modèle d'attrition sur l'erreur d'effectif par groupe, avec protocole figé
   et résultats négatifs publiés ;
3. la décomposition additive des départs attendus, sur l'échelle des probabilités calibrées ;
4. la mesure de la couverture des intervalles d'effectif par groupe, avec une ablation qui isole le
   rôle de la calibration, de SMOTE et du modèle.

La loi de Poisson-binomiale, le bayésien empirique et le bootstrap sont des outils connus. Pour un
modèle tabulaire déjà calibré, on savait aussi que corriger chaque sous-groupe apporte peu
([Hansen et al., 2024](https://arxiv.org/abs/2406.06487)) ; H5 va dans ce sens.

Une recherche rapide n'a pas trouvé d'équivalent pour les points 2 à 4 en attrition. Ce n'est
pas une revue systématique : nous n'affirmons pas être les premiers.

## 7. Limites

- Jeu **synthétique**, sans date : un « départ attendu » est un total d'étiquettes, pas une
  prévision. Le second jeu, HR_comma_sep, est lui aussi simulé.
- La partie saoudienne de l'article n'est pas reproduite. Ces données réelles sont publiques
  ([CC BY 4.0](https://data.mendeley.com/datasets/6z2hty8php/1)), mais leur téléchargement
  automatique a été refusé : elles restent à récupérer à la main.
- Les hyperparamètres de XGBoost sont ceux de l'auteur pour IBM HR ; ils n'ont pas été réglés pour
  HR_comma_sep.
- Les simulations partent toutes des caractéristiques IBM. L'ablation n'était pas préenregistrée et
  ses nombreuses comparaisons ne sont pas corrigées.
- Le texte intégral n'était pas accessible pendant ce travail. La spécification et les valeurs de
  l'auteur viennent de notre audit d'octobre de l'article et de son archive.
- H1 a été formulée après avoir vu la reproduction (signalé dans le protocole).
- Le bootstrap par salarié ne couvre pas toute la variabilité d'apprentissage.
- La référence de la décomposition dépend de l'échantillon de comparaison.
- SHAP décrit un modèle, jamais une cause : ces chiffres ne disent pas quoi faire pour retenir
  un salarié.

## 8. Suite possible

Prévenir l'auteur des deux défauts avant toute diffusion publique ; tester la méthode sur le
jeu saoudien, puis sur des données RH réelles et datées ; afficher la décomposition dans un cube OLAP (RQ3).

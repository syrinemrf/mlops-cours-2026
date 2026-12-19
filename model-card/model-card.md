# Model Card — `scoring-model` v9 (risque de départ d'un salarié)

Binôme : Syrine Maaref et Mohamed Aziz Kouch · Dataset : `ibm-hr-attrition` · Date : 2026-12-18 ·
Statut : prototype pédagogique, aucune décision réelle

Format : Mitchell et al., *Model Cards for Model Reporting* (FAT* 2019). Tous les chiffres
viennent de `reports/` et portent sur le champion **v9**. Document rédigé avec assistance IA ;
relecture du binôme à faire.

## 1. Détails du modèle

- **Version** : `scoring-model` v9, alias `champion`, run MLflow `06f69bed9bc447d3a257cb6b98a65141`.
- **Type** : pipeline scikit-learn, prétraitement puis régression logistique ; 27 variables.
- **Sortie** : probabilité de départ (`Yes`). Au-dessus de 0,5, le profil est *signalé*.
- **Artefacts** : modèle MLflow, export ONNX (opset 17), images `scoring-api` standard et durcie.
- **Traçabilité** : données par DVC, modèle par MLflow, code et déploiement par Git et Argo CD.
- **Origine** : réentraînement automatique du Lab 6, après une dérive simulée.
- **Licence des données** : DbCL-1.0 ; source IBM / Kaggle (`docs/dataset-card.md`).

## 2. Usage prévu

- **Usage primaire** : démonstration pédagogique d'une chaîne MLOps.
- **Utilisateurs visés** : le binôme, l'enseignant, les étudiants du cours.
- **Usages interdits** : décider d'un licenciement, d'une promotion ou d'une rémunération ;
  surveiller ou classer des salariés ; conclure à une cause de départ ; s'appliquer à une
  entreprise réelle.

## 3. Facteurs

- **Attributs sensibles** : `Age`, `Gender`, `MaritalStatus`.
- **Utilisés par le modèle ?** Non. Ils servent seulement à l'audit.
- **Proxies** (deviner le groupe sans la colonne) : Age : AUC 0.77 (surtout `TotalWorkingYears`) ; Gender : AUC 0.50 (surtout `TotalWorkingYears`) ; MaritalStatus : AUC 0.78 (surtout `StockOptionLevel`). Retirer une colonne ne suffit donc
  pas pour l'âge et la situation familiale.
- **Environnement** : données simulées, une seule entreprise fictive, sans date.

## 4. Métriques

### Performance globale (294 profils de test, seuil 0,5)

| Mesure | Champion v9 | Ne jamais signaler | Toujours signaler |
|---|---|---|---|
| ROC AUC | 0,817 | 0,5 | 0,5 |
| Départs retrouvés (rappel) | 13 / 47 (28 %) | 0 % | 100 % |
| Précision | 13 / 15 (87 %) | — | 16 % |
| Exactitude | 88 % | 84 % | 16 % |
| Profils signalés | 5 % | 0 % | 100 % |
| Coût métier (FN = FP = 1) | 36 | 47 | 247 |

Le modèle est prudent : il manque 34 départs sur 47. Les coûts 1:1 sont provisoires.

### Performance par groupe

**Age**

| Groupe | n | Départs réels | Signalés [IC 95 %] | TPR | FPR | Coût/profil |
|---|---|---|---|---|---|---|
| `30-44` | 173 | 12 % | 4 % [1 % ; 7 %] | 29 % | 1 % | 0.09 |
| `<30` | 68 | 25 % | 10 % [4 % ; 18 %] | 35 % | 2 % | 0.18 |
| `>=45` | 53 | 17 % | 2 % [0 % ; 6 %] | 11 % | 0 % | 0.15 |

**Gender**

| Groupe | n | Départs réels | Signalés [IC 95 %] | TPR | FPR | Coût/profil |
|---|---|---|---|---|---|---|
| `Female` | 116 | 14 % | 5 % [2 % ; 10 %] | 31 % | 1 % | 0.10 |
| `Male` | 178 | 17 % | 5 % [2 % ; 9 %] | 26 % | 1 % | 0.13 |

**MaritalStatus**

| Groupe | n | Départs réels | Signalés [IC 95 %] | TPR | FPR | Coût/profil |
|---|---|---|---|---|---|---|
| `Divorced` | 64 | 6 % | 0 % [0 % ; 0 %] | 0 % | 0 % | 0.06 |
| `Married` | 133 | 14 % | 3 % [1 % ; 6 %] | 22 % | 0 % | 0.11 |
| `Single` | 97 | 26 % | 11 % [5 % ; 18 %] | 36 % | 3 % | 0.19 |

L'intervalle [0 % ; 0 %] de `Divorced` vient du bootstrap, qui ne sait rien tirer d'un zéro. Avec 0
signalement sur 64, la borne haute à 95 % est en réalité d'environ 5 % (règle de trois).

### Indicateurs d'équité

| Attribut | Écart de parité (signalés) | Ratio de non-signalement (4/5) | Écart *equalized odds* |
|---|---|---|---|
| Age | 0.084 | 0.91 | 0.242 |
| Gender | 0.001 | 1.00 | 0.054 |
| MaritalStatus | 0.113 | 0.89 | 0.360 |

La règle des 4/5 est respectée partout, mais c'est peu informatif : presque personne n'est signalé.

## 5. Données d'évaluation

Jeu de test de 294 profils (20 %, tirage stratifié, graine 42), dont 47 départs. Certains groupes
comptent moins de dix départs : 4 chez `Divorced`, 9 chez `>=45`. Leurs taux sont très incertains.

## 6. Données d'entraînement

IBM HR Analytics : 1 470 profils **fictifs**, 16 % de départs, 1 176 pour l'entraînement de base.
La v9 a été réentraînée pendant la démonstration de dérive du Lab 6 (`reports/rapport-m6.md`).
Les données ne représentent aucune population réelle.

## 7. Analyse quantitative

- **Situation familiale** : célibataires signalés à 11 %, mariés à 3 %, divorcés jamais. Les
  célibataires partent aussi plus souvent (26 % contre 14 % et 6 %).
- **Âge** : 35 % des départs retrouvés chez les moins de 30 ans, 11 % chez les 45 ans et plus.
- **Genre** : écarts faibles (TPR 31 % et 26 %), non concluants avec ces effectifs.

| Attribut | Stratégie | Coût | Δ coût | Écart de parité | Écart EO | Attribut requis en production |
|---|---|---|---|---|---|---|
| Age | champion actuel | 36 | +0 % | 0.084 | 0.242 | non |
| Age | réentraîné sans attribut (référence) | 35 | -3 % | 0.105 | 0.254 | non |
| Age | seuils par groupe (exactitude) | 41 | +14 % | 0.046 | 0.159 | oui |
| Age | seuils par groupe (coût) | 41 | +14 % | 0.046 | 0.159 | oui |
| Age | gradient exponentié | 37 | +3 % | 0.046 | 0.254 | non |
| Gender | champion actuel | 36 | +0 % | 0.001 | 0.054 | non |
| Gender | réentraîné sans attribut (référence) | 35 | -3 % | 0.028 | 0.302 | non |
| Gender | seuils par groupe (exactitude) | 41 | +14 % | 0.012 | 0.083 | oui |
| Gender | seuils par groupe (coût) | 41 | +14 % | 0.012 | 0.083 | oui |
| Gender | gradient exponentié | 40 | +11 % | 0.048 | 0.210 | non |
| MaritalStatus | champion actuel | 36 | +0 % | 0.113 | 0.360 | non |
| MaritalStatus | réentraîné sans attribut (référence) | 35 | -3 % | 0.154 | 0.111 | non |
| MaritalStatus | seuils par groupe (exactitude) | 42 | +17 % | 0.035 | 0.470 | oui |
| MaritalStatus | seuils par groupe (coût) | 42 | +17 % | 0.035 | 0.470 | oui |
| MaritalStatus | gradient exponentié | 38 | +6 % | 0.072 | 0.389 | non |

**Décision** : garder le champion. Aucune atténuation ne réduit tous les écarts sans augmenter le
coût, et les seuils par groupe utiliseraient l'attribut sensible en production, donc un traitement
différent selon le groupe. Avec 47 départs de test, ces différences restent fragiles.

**SHAP** : les variables les plus influentes sont `JobLevel`, `StockOptionLevel`, `TotalWorkingYears`.
Les attributs sensibles n'ont pas de rang, car ils sont exclus. Mais `StockOptionLevel` révèle la
situation familiale et `TotalWorkingYears` l'âge : deux des trois premières variables sont des
proxies. Trois cas sont expliqués dans `reports/explanations_local.md`.

## 8. Considérations éthiques

- Un signalement peut devenir autoréalisateur : un salarié jugé « sur le départ » peut être écarté.
- Un départ manqué coûte à l'entreprise ; un faux signalement coûte au salarié. Le coût 1:1
  cache cette différence.
- Les proxies permettent une discrimination indirecte sans utiliser l'attribut.

## 9. Mises en garde et recommandations

- Ne pas lire SHAP comme une cause : il explique le modèle, pas la décision du salarié.
- Ne pas comparer finement des groupes de moins de dix départs.
- Avant tout usage réel : données réelles et consenties, coûts fixés avec les personnes
  concernées, calibration, contrôle humain, audit d'équité régulier.

## 10. Sécurité de la chaîne

- **Trivy** : 296 vulnérabilités au total dans l'image standard du Lab 4 (1.0.0), dont 60 HIGH ou CRITICAL ;
  13 HIGH ou CRITICAL dans l'image durcie (sans shell, non-root).
- **ModelScan** : aucun problème sur l'ONNX ; le pickle piégé de démonstration est détecté.
- **Droits** : compte `scoring-sa` sans jeton monté, lecture d'un seul Secret autorisée.
- **Secrets** : synchronisés par External Secrets, jamais dans Git.

## 11. Cadre réglementaire

Pour un usage RH réel (promotion, rupture, suivi des salariés), le système serait probablement
**à haut risque** : AI Act, annexe III, point 4 b. Échéance : 2 décembre 2027. Le RGPD s'applique
déjà, dont l'article 22 sur les décisions automatisées. Détail : `reports/compliance-ai-act.md`.

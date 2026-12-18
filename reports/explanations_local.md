# Explications individuelles — ibm-hr-attrition, modèle v9

Seuil de signalement : P(Yes) >= 0.500.

## signale_net — profil 1273 : P(Yes) = 0.927 → SIGNALÉ

Ce qui augmente le risque estimé :

- JobInvolvement = 1: Low (+1.43)
- TotalWorkingYears = 1 (+0.88)
- BusinessTravel = Travel_Frequently (+0.83)

Ce qui le diminue :

- JobSatisfaction = 4: Very High (-0.56)
- NumCompaniesWorked = 1 (-0.27)
- WorkLifeBalance = 3: Better (-0.27)

Test contrefactuel (un seul attribut sensible modifié) : sans objet, attributs exclus du modèle.

![waterfall](shap_waterfall_signale_net.png)

## non_signale_net — profil 1804 : P(Yes) = 0.000 → NON SIGNALÉ

Ce qui augmente le risque estimé :

- MonthlyRate = 24442 (+0.13)
- MonthlyIncome = 5762 (+0.07)
- PercentSalaryHike = 14 (+0.03)

Ce qui le diminue :

- BusinessTravel = Non-Travel (-0.96)
- JobLevel = 2: Level 2 (-0.70)
- JobSatisfaction = 4: Very High (-0.56)

Test contrefactuel (un seul attribut sensible modifié) : sans objet, attributs exclus du modèle.

![waterfall](shap_waterfall_non_signale_net.png)

## cas_limite — profil 1157 : P(Yes) = 0.507 → SIGNALÉ

Ce qui augmente le risque estimé :

- EnvironmentSatisfaction = 1: Low (+0.84)
- StockOptionLevel = 0: Level 0 (+0.70)
- OverTime = Yes (+0.61)

Ce qui le diminue :

- JobLevel = 2: Level 2 (-0.70)
- NumCompaniesWorked = 0 (-0.42)
- YearsSinceLastPromotion = 0 (-0.34)

Test contrefactuel (un seul attribut sensible modifié) : sans objet, attributs exclus du modèle.

![waterfall](shap_waterfall_cas_limite.png)


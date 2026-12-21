# Rapport de conformité — AI Act et RGPD — `scoring-model` v9

Binôme : Syrine Maaref et Mohamed Aziz Kouch · Date : 2026-12-18 · Système : API de scoring,
InferenceService `scoring-model`, namespace `scoring`

Auto-évaluation pédagogique rédigée avec assistance IA. Ce n'est pas un avis juridique.

## 1. Classification du risque

- **Usage pédagogique** : données fictives, aucun salarié concerné, rien n'est mis sur le marché.
- **Usage réel** : prédire le départ d'un salarié pour orienter une promotion, une rupture ou un
  suivi relèverait de l'**annexe III, point 4 b** (emploi et gestion des travailleurs), donc du
  **haut risque**. L'exception de l'article 6(3) ne joue pas si le système profile des personnes.
- **Échéance** : 2 décembre 2027 pour l'annexe III, reportée par le règlement (UE) 2026/1744.
- **Déjà applicable** : RGPD, dont les articles 5, 22 et 35.

## 2. Checklist AI Act

| Obligation (haut risque) | Réponse du projet | Preuve | État |
|---|---|---|---|
| Gestion des risques (art. 9) | Gate avant promotion, alertes, retour arrière | `reports/rapport-m6.md`, `monitoring/` | partiel |
| Gouvernance des données (art. 10) | Contrat de données, versions DVC, audit par groupe | `docs/dataset-card.md`, `reports/fairness_baseline.json` | partiel : données fictives |
| Documentation technique (art. 11) | Model Card, ADR, rapports | `model-card/model-card.md`, `docs/adr/` | fait à l'échelle du cours |
| Journalisation (art. 12) | Version, score et décision journalisés | API 2.2.0, Loki | partiel : conservation courte |
| Transparence (art. 13) | Limites et usages interdits écrits, explications SHAP | Model Card, `reports/explanations_local.md` | partiel |
| Contrôle humain (art. 14) | Mise en production validée par une personne ; pas de revue de chaque score | workflow de release | **insuffisant** |
| Exactitude, robustesse, cybersécurité (art. 15) | Tests, image durcie, scans, droits minimaux | `reports/trivy_*.txt`, `reports/modelscan_*.txt` | partiel |

## 3. Preuves produites

- `reports/fairness_baseline.json` et `reports/fairness_mitigated.json` : écarts mesurés et effet de
  quatre stratégies.
- `reports/shap_importance.json` et `reports/explanations_local.md` : influence des variables.
- `reports/trivy_critical.txt` (60) et `reports/trivy_distroless.txt` (13) : vulnérabilités
  HIGH ou CRITICAL avant et après durcissement.
- `k8s/rbac-scoring.yaml`, `k8s/mlflow-creds-source.yaml` : droits et secrets.

## 4. Écarts identifiés

- Aucun humain ne revoit un score avant son usage. C'est le manque principal.
- Le modèle manque 72 % des départs et en retrouve moins chez les 45 ans et plus.
- Deux variables parmi les plus influentes révèlent l'âge ou la situation familiale.
- Les coûts 1:1 n'ont été discutés avec aucune personne concernée.
- La documentation n'est pas conservée dix ans et il n'existe ni système qualité ni marquage CE.

## 5. Recommandations

1. Faire une analyse d'impact (RGPD, art. 35) avant de toucher à des données réelles.
2. Informer les salariés et leurs représentants avant la mise en service (AI Act, art. 26(7)).
3. Interdire toute décision fondée uniquement sur le score (RGPD, art. 22).
4. Préférer des totaux par service à des scores individuels : c'est l'objet de notre étude.
5. Vérifier si l'analyse d'impact sur les droits fondamentaux (art. 27) s'applique ; elle vise
   surtout les organismes publics et les services publics.
6. Enregistrer le système et refaire l'audit d'équité à chaque nouveau champion.

## Sources

- [Règlement (UE) 2024/1689 (AI Act)](https://eur-lex.europa.eu/eli/reg/2024/1689/oj)
- [RGPD, règlement (UE) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj)
- [Report des échéances, White & Case](https://www.whitecase.com/insight-alert/eu-ai-omnibus-enters-force-amending-ai-act)
  (source secondaire ; le Journal officiel n'a pas été relu directement)

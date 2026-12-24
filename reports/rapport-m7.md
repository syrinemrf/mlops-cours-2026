# Rapport — Lab 7 : monitoring du modèle de scoring

Pilote : Syrine, avec assistance IA · 2026-12-18 · branche `lab/m7-monitoring`

**En bref.** Une dérive injectée sur 2 variables a été détectée sur ces 2 variables et aucune des
25 autres. L'alerte est arrivée 11 min 52 s après le début de la dérive. Le trafic normal n'a
déclenché aucune dérive.

**Périmètre.** Le test a eu lieu dans un namespace séparé, `scoring-m7`, avec l'image
`scoring-api:2.2.0-m7` et le modèle v9. La production est restée sur l'image 2.1.8, sans métriques,
jusqu'à la fusion de cette PR ; elle sert la 2.1.28 instrumentée depuis le 2026-12-24
(canary 10 % puis promotion, modèle v9 inchangé).

## 1. Architecture déployée

```
trafic.py → Kourier → API (révisions Knative) ──/metrics──→ Prometheus ──→ Grafana
                         │                                      ↑   │
                         └─ journaux → Alloy → Loki             │   └→ Alertmanager → récepteur
                                                 ↓              │
              référence DVC (S3) ──→ job de dérive ──→ Pushgateway
                                                 └──→ rapport Evidently (S3)
```

Argo CD déploie l'API depuis `main`. Le webhook de réentraînement du Lab 6 peut être appelé par le
job de dérive ; il n'était pas branché pendant ce test.

## 2. Instrumentation et dashboard

| Métrique | Type | Question |
|---|---|---|
| `http_requests_total` | compteur (`handler`, `code`) | Le service répond-il ? |
| `ml_inference_latency_seconds` | histogramme | Répond-il vite ? |
| `ml_predictions_total` | compteur (`version`, `outcome`) | Combien de départs prédits ? |
| `ml_prediction_score` | histogramme | Les scores changent-ils ? |
| `ml_predictions_by_group_total` | compteur (`attribute`, `group`) | Les groupes sont-ils traités pareil ? |
| `ml_model_info` | info | Quelle version est servie ? |

**Trafic normal, puis canary** (aucune variable en dérive) :

![Dashboard en trafic normal](m7/dashboard-normal.png)

**Après la dérive** (2 variables en dérive) :

![Dashboard après la dérive](m7/dashboard-derive.png)

Le panneau « par groupe sensible » est vide, et c'est voulu : l'API ne reçoit ni l'âge, ni le
genre, ni la situation familiale. L'équité se contrôle hors ligne, au Lab 8.

## 3. Alertes

| Alerte | Condition | Durée | Sévérité |
|---|---|---|---|
| `ScoringHighLatency` | P95 > 200 ms | 5 min | warning |
| `ScoringErrorBudgetBurn` | budget d'erreur consommé 14,4× (1 h et 5 min) ou 6× (6 h et 30 min) trop vite | 2 min | critical |
| `ScoringDataDrift` | au moins une variable avec PSI > 0,25 | 5 min | warning |
| `ScoringPositiveRateShift` | taux de départs prédits à plus de 10 points de la moyenne sur 6 h | 5 min | warning |
| `ScoringNoReplicaAvailable` | aucun pod disponible | 2 min | critical |
| `ScoringDriftJobStale` | aucun job de dérive depuis 45 min | 5 min | warning |

Chaque alerte renvoie à sa procédure dans `monitoring/runbooks.md`.

**Pourquoi un *burn rate* ?** Un seuil fixe sonne pour un pic d'une minute sans conséquence et peut
ignorer une petite panne qui dure. Le *burn rate* mesure la vitesse à laquelle on épuise les
erreurs autorisées. La fenêtre longue confirme le problème, la courte vérifie qu'il dure encore.

## 4. Démo drift → alerte → ré-entraînement

Déformation : `MonthlyIncome` × 0,6 et `OverTime` = `Yes` pour tous.

| Heure | Événement |
|---|---|
| 23:12:11 | trafic normal : 745 demandes, 0 erreur, 4,4 % de départs prédits |
| 23:16:41 | job de dérive : 762 demandes lues, **0/27** variable en dérive, PSI maximal 0,113 |
| 23:20:41 | début du trafic dérivé : 2 323 demandes, 0 erreur, 10,2 % de départs prédits |
| 23:26:21 | job de dérive : 3 823 demandes, **2/27** en dérive : `OverTime` 0,742, `MonthlyIncome` 0,540 |
| 23:27:06 | alerte `ScoringDataDrift` en attente (5 min) |
| 23:32:33 | alerte reçue par le récepteur |

- **Délai** : 11 min 52 s, dont 5 min de trafic dérivé et 5 min d'attente volontaire. Le job a été
  lancé à la main ; en régime normal, il tourne toutes les 15 min.
- **Destinataire** : un récepteur local au format Slack. Aucun message n'est parti vers un vrai
  Slack ; il suffit de mettre l'URL du webhook dans le Secret `slack-webhook`.
- **Réentraînement** : non relancé ici. Le cycle complet, de la dérive à la production, a été
  mesuré au Lab 6 : 17 min 59 s (`rapport-m6.md`).
- **Alerte non prévue** : `ScoringNoReplicaAvailable` a sonné au démarrage, quand le pod n'était
  pas prêt. Le routage « critique » est donc vérifié aussi.

## 5. Analyse du canary

Deux révisions à 50 % chacune, **même modèle v9** et même image ; seule une variable
d'environnement changeait. C'est un test du mécanisme, pas une comparaison de modèles.

| Garde-fou | Résultat |
|---|---|
| Volume | 473 requêtes stables, 306 canary (minimum 100) |
| Erreurs 5xx | 0 % et 0 % |
| Latence P95 | 16,1 ms et 8,3 ms |
| PSI des scores | 0,149 (maximum 0,25) |
| Départs prédits | 4,2 % et 3,3 % |

**Décision : PROMOTE.** Elle n'a pas été appliquée, car la production passe par Git
(`python -m pipelines.gitops promote`). Détail : `m7/canary-analysis.md`.

**À retenir** : deux modèles identiques ont un PSI de 0,149. Ce n'est que du hasard
d'échantillonnage. Un seuil de 0,10, souvent cité, aurait alerté à tort avec 300 requêtes.

## 6. Améliorations à prévoir

1. Suivre la vraie performance quand les départs réels sont connus : une dérive des données ne
   prouve pas une baisse de qualité.
2. Adapter le seuil de PSI au volume de demandes.
3. Ne pas analyser toute l'heure : le trafic normal dilue la dérive au début.
4. Brancher le vrai canal Slack et le webhook de réentraînement après la fusion.
5. Stocker Loki et Prometheus sur un volume durable ; ici la conservation est courte.

## 7. Vérification

`NS=scoring-m7 bash labs/m7-monitoring/check.sh` : **14/15** (`m7/check-m7.log`).

Le contrôle restant, « Dashboard chargé par Grafana », échoue à cause du script : il lance `test -f`
dans le conteneur, or l'image `grafana:13.2.3-distroless` ne contient plus cette commande. Le
dashboard est bien chargé : l'API de Grafana le renvoie et les captures ci-dessus le montrent. Le
script du cours n'a pas été modifié.

Avec `NS=scoring` (production), les contrôles sur les métriques ne passeront qu'après la fusion et
le déploiement de l'image 2.2.0.

**Mémoire.** Sur ce poste (14 Go de RAM), toute la pile ne tient pas en même temps. L'API Kubernetes a redémarré
plusieurs fois pendant les essais ; Kubeflow Pipelines puis Argo CD ont été mis en pause.

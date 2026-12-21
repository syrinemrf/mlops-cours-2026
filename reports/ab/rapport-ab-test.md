# Extension A/B testing — la v9 promue automatiquement est-elle meilleure que la v7 ?

Autrice : Syrine Maaref · Branche : `ext/ab-test` · Décision : [ADR-0007](../../docs/adr/0007-ab-test.md)

## Question

Au Lab 6, la gate a promu la v9 (coût 36 contre 52), mais sur un lot dérivé artificiellement.
Le test A/B pose la question sur la population habituelle, avec une règle fixée avant le test.

## Dispositif

```
client ─► ab-router ─ hachage(identifiant, sel) ─┬─► scoring-a (v9)
             │                                    └─► scoring-b (v7)
             ├─ journal SQLite : première exposition, variante, décision
             ├─ /outcomes : vérité terrain, reçue plus tard (jeton obligatoire)
             ├─ /result   : applique la règle de décision
             └─ /metrics  : tableau de bord Grafana par variante
```

Répartition 50/50, métrique : coût métier moyen par profil, risque 5 %, puissance 80 %, plus
petit écart utile 0,03. La production n'est pas touchée (namespace `ab-test`).

## Résultats (2026-12-18, 294 profils de test rejoués)

| | A : v9 | B : v7 | Écart B − A | IC 95 % |
|---|---|---|---|---|
| Test A/B : unités | 147 | 147 | | |
| Test A/B : coût moyen | 0,116 | 0,122 | +0,007 | [−0,068 ; +0,082] |
| Comparaison appariée (294 profils) : coût total | 36 | 35 | −0,003 par profil | [−0,027 ; +0,020] |
| Comparaison appariée : départs repérés sur 47 | 13 | 20 | | |
| Comparaison appariée : fausses alertes | 2 | 8 | | |

**Conclusion du test A/B : pas de différence détectable, effectif insuffisant pour conclure.**
Il faudrait 1 836 profils par bras ; avec 147, seul un écart d'au moins 0,106 était détectable.
Ce test ne montre donc pas que les modèles se valent.

**La comparaison appariée est plus informative** : son intervalle reste entièrement sous l'écart
utile de 0,03 dans les deux sens. Avec des coûts 1:1, les deux modèles sont équivalents en
pratique sur cette population. Ils ne se comportent pourtant pas pareil : la v9 laisse passer
7 départs de plus et évite 6 fausses alertes. Dès qu'un départ manqué coûte nettement plus
qu'une fausse alerte, la v7 redevient préférable.

**Leçon :** la promotion automatique n'a pas dégradé le coût, mais ne l'a pas amélioré non plus
hors du lot dérivé. La gate devrait évaluer aussi le challenger sur un jeu de référence non
dérivé. C'est une recommandation ; la gate n'a pas été modifiée.

## Vérifications

- Une même unité garde sa variante : 50 unités rejouées sur le cluster, et tests automatisés,
  y compris quand la répartition change en cours de test.
- Simulation de 400 expériences : taux de fausses alertes et puissance conformes aux valeurs
  visées (5 % et 80 %, aux tolérances du test près).
- Panne d'un bras : erreur renvoyée, sans bascule vers l'autre modèle.

- Répétition complète sur une base vide : résultat identique à `resultat.json`.
- Redémarrage du routeur : les compteurs sont rechargés depuis la base. La première version les
  remettait à zéro et vidait le dashboard ; le défaut est corrigé et couvert par un test.

![Dashboard du test A/B](dashboard.png)

Capture prise juste après un redémarrage du routeur : les résultats sont conservés. La latence est
vide, car aucune nouvelle requête n'a été envoyée.

## Limites

Profils synthétiques rejoués en une fois, alors que la règle prévoit 14 jours en réel. La vérité
terrain est connue d'avance. L'intervalle bootstrap traite les profils comme indépendants.

## Rejouer

```bash
docker build -f ab_test/Dockerfile -t localhost:5001/ab-router:1.0.1 . && docker push localhost:5001/ab-router:1.0.1
kubectl create namespace ab-test
kubectl -n ab-test create secret generic ab-router --from-literal=token="$AB_TOKEN"
kubectl apply -f k8s/ab-test/ab-test.yaml
kubectl -n ab-test port-forward svc/ab-router 8090:8090 &
uv run python -m ab_test.replay --out reports/ab/resultat.json
```

Le journal garde la première exposition : pour un nouveau test, changer `name` ou `salt` dans
`ab_test/experiment.yaml`.

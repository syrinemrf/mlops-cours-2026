# ADR-0007 — Test A/B pour décider entre deux modèles

- **Statut :** proposé (extension `ext/ab-test`)
- **Date :** 2026-12-18
- **Auteur(s) :** @syrinemrf
- **Relu par :** en attente (@MohamedAzizKouch)
- **Périmètre :** extension personnelle, protocole pédagogique A
- **Liens :** `ab_test/`, `k8s/ab-test/`, `reports/rapport-m6.md` (§3), ADR-0003

## Contexte

Le 18 décembre 2026, la gate du Lab 6 a promu la v9 à la place de la v7 : coût 36 contre 52,
mais sur un lot **dérivé artificiellement**, et avec un rappel plus faible (0,38 contre 0,55).
Rien ne dit que la v9 est meilleure sur la population habituelle. Le canary ne répond pas à la
question : il vérifie que la nouvelle version fonctionne, pas qu'elle décide mieux.

## Options envisagées

| Option | Avantages | Inconvénients |
|---|---|---|
| Canary | Limite les dégâts d'une panne | Trop peu de trafic et de temps pour mesurer un coût |
| **A/B à répartition fixe** | Effet mesuré avec un intervalle ; règle fixée d'avance | Une moitié reçoit le moins bon modèle jusqu'à la fin |
| Bandit | Envoie vite le trafic vers le meilleur | Suppose un retour rapide ; un départ se constate des mois après |
| Comparaison hors ligne appariée | Les deux modèles sur les mêmes profils, bien plus précise | Ne mesure pas l'effet des décisions prises grâce au modèle |

## Décision

1. **A/B à répartition fixe 50/50.** Le bandit est écarté à cause du retour très tardif.
2. **Affectation par hachage** de l'identifiant et d'un sel. Une unité déjà vue garde sa variante,
   même si la répartition change.
3. **Métrique unique fixée d'avance** : coût métier moyen par profil (coûts de `dataset.yaml`).
4. **Règle** : intervalle bootstrap à 95 % de l'écart B − A. On ne déclare un gagnant que si
   l'intervalle exclut zéro **et** que l'effectif calculé est atteint. On ne regarde le résultat
   qu'une fois : des lectures répétées augmentent les fausses alertes.
5. **Contrôle de la répartition** (SRM) : une répartition anormale invalide le test.
6. **Pas de repli** vers l'autre modèle en cas de panne : il mélangerait les deux groupes.
7. **Durée minimale en réel : 14 jours**, pour couvrir deux semaines complètes de travail. Elle
   borne l'exposition ; l'analyse attend ensuite les vérités terrain.

## Risques éthiques

Deux salariés au profil identique peuvent recevoir un signalement différent par simple tirage.
Dans un vrai usage RH :

- le score ne doit déclencher que des actions **favorables** (entretien, proposition de
  mobilité), jamais une sanction, et une personne doit valider chaque action ;
- les salariés et leurs représentants sont informés du test ;
- la répartition est contrôlée par âge, genre et statut marital, hors ligne ;
- le test s'arrête si un groupe est nettement désavantagé.

La comparaison hors ligne appariée doit passer en premier : si elle suffit à trancher, le test
A/B n'a pas lieu d'être.

## Conséquences

- **Positives :** décision reproductible, règle versionnée, pas d'impact sur la production.
- **Négatives :** un composant de plus ; SQLite impose un seul réplica du routeur.
- **Limite :** la démonstration rejoue 294 profils synthétiques. C'est bien moins que l'effectif
  calculé : elle prouve que le dispositif fonctionne, pas qu'un modèle est meilleur.
- **À revoir si :** les coûts 1:1 provisoires changent, car ils déterminent le gagnant.

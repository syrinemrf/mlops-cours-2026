# ADR-0006 — Modèle ONNX versionné dans Git (exception)

- **Statut :** proposé (Lab 6) ; revue du binôme (Syrine) sur la PR #8
- **Date :** 2026-12-01
- **Auteur(s) :** @MohamedAzizKouch
- **Relu par :** @syrinemrf (revue GitHub de la PR #8)
- **Périmètre :** socle Lab M6, protocole pédagogique A
- **Liens :** packaging/model/, packaging/app/export_onnx.py, .github/workflows/ci.yml,
  .gitignore, k8s/overlays/prod/kustomization.yaml, ADR-0005

## Contexte

Jusqu'au Lab 5, `packaging/model/` était **hors de Git** (règle du `.gitignore`, choix du
binôme : pas de binaire dans Git, modèle regénéré par `packaging/app/export_onnx.py`, avec
la mention « à revoir pour la CI du Lab 6 »). Au Lab 6, l'image `scoring-api` est construite
par GitHub Actions. Un runner GitHub ne peut joindre ni le MLflow de nos clusters locaux
(`localhost:5000`), ni nos données DVC : il n'a donc aucun moyen d'exécuter `export_onnx.py`.

## Options envisagées

| Option | Avantages | Inconvénients |
|---|---|---|
| (a) La CI télécharge `@champion` depuis MLflow | Aucun binaire dans Git | Impossible : le runner ne voit pas notre MLflow local |
| (b) Runner auto-hébergé sur un poste | Voit MLflow | Dangereux sur un dépôt public : une PR exécuterait du code sur la machine |
| (c) Modèle chargé au démarrage depuis S3 | Image = code seul | L'image ne dit plus quel modèle elle sert ; changer l'alias en prod sans commit |
| **(d) `packaging/model/` versionné dans Git** | Runners standards ; image immuable (code + modèle) ; un modèle en prod = un commit | Un binaire dans Git ; ne passe pas à l'échelle (Git LFS au-delà de quelques dizaines de Mo) |

## Décision

1. On retire `packaging/model/` du `.gitignore` et on **versionne** `model.onnx` et
   `metadata.json` : **exception assumée** à la règle « pas de modèle binaire dans Git ».
2. Le modèle versionné ici est **le champion v9 du registre MLflow d'Aziz**
   (alias `@champion`, lancé par `airflow`, ROC AUC 0,837). Le registre de
   Syrine contient une autre version du champion (v7) : les numéros de version de nos deux
   registres sont **indépendants**. Seuls `run_id` et `sha256` identifient le modèle de façon
   fiable des deux côtés.
3. Empreintes de référence (recopiées de `metadata.json`, contrôlées par le script d'export) :
   - fichier : `packaging/model/model.onnx`, 12911 octets (12,9 Ko) ;
   - `sha256` : `f790d31c6cac7604ab5bca091f634a6bbc1cf80538cf4b3cb7e405027158c54e` ;
   - `run_id` MLflow : `2f05f4cea27949509c2bb6e60ad47980` ;
   - `model_version` : `9`, exporté le 2026-11-10T18:15:47+00:00.
4. Mettre un nouveau modèle en production = **commiter `packaging/model/`** (export du
   `@champion`), ce qui déclenche la CI, l'image, puis le déploiement par Argo CD.

## Conséquences

- **Positives :** la CI GitHub reste simple (aucun accès à MLflow) ; chaque image dit quel
  modèle elle contient (`mlflow.model_version`, `sha256`) ; l'historique Git garde la trace de
  chaque modèle en production et permet le retour arrière.
- **Négatives :** un binaire dans l'historique ; deux membres qui commitent chacun leur
  modèle créent un conflit : un seul modèle fait foi dans `main`, le dernier fusionné.
- **Limite :** le fichier ne fait que 12,9 Ko. Au-delà de quelques dizaines de Mo, il faudra
  Git LFS ou l'option (c) avec un `storageUri` KServe.
- **À revoir si :** le modèle grossit (autre algorithme, plus de variables), ou si un registre
  d'artefacts partagé (OCI, S3 public) devient disponible pour la CI.

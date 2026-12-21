# Étude : de la reproduction de Jia (2026) à des effectifs attendus fiables

Référence : H. Jia (2026), *Explainable AI for employee turnover prediction: a SHAP-based
intelligent analytics approach*, Scientific Reports 16, 31038, DOI 10.1038/s41598-026-60901-3.

| Fichier | Rôle |
|---|---|
| `common.py` | données, encodage, modèles, valeurs de référence de l'auteur |
| `reproduce.py` | reproduction, effet des défauts de code, audit par groupe |
| `study.py` | expérience préenregistrée (validation croisée répétée) |
| `analyze.py` | tests et intervalles de l'expérience |
| `headcount.py` | décomposition des départs attendus par service |
| `test_research.py` | contrôles (encodage, reproduction exacte, invariants) |

Protocole figé avant l'expérience : `docs/research/preregistration.md`.

Environnement séparé du cours (versions de l'article) :

```bash
uv venv --python 3.12 ~/research-jia/venv
uv pip install --python ~/research-jia/venv/bin/python -r research/jia2026/requirements.txt
# CSV Kaggle d'origine (35 colonnes), empreinte contrôlée par src/download.py
export JIA_SOURCE=~/research-jia/ibm_hr.csv
~/research-jia/venv/bin/python research/jia2026/reproduce.py
```

LightGBM a besoin de `libgomp.so.1` (paquet système `libgomp1`).

## Intervalles d'effectif (second protocole)

| Étape | Commande |
|---|---|
| IBM HR | `python intervals.py --out RUN` |
| HR_comma_sep | `python intervals.py --dataset comma --source HR_comma_sep.csv --out RUN` |
| Simulations | `python simulate.py --world logistic --out RUN`, puis `--world trees` |
| Ablation | `python ablation.py --part ibm --out RUN` (puis `comma`, `logistic`, `trees`) |
| Analyse et figures | `python analyze_intervals.py --run RUN`, puis `python figures.py --run RUN` |

HR_comma_sep : Kaggle `giripujar/hr-analytics` version 1, CC0, archive SHA-256
`f95baec4c4131d903d54fde798a089ccd28139732993cb9a6d0e6c61d84704a6`.

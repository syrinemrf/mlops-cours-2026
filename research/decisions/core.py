"""Fiabilité statistique des décisions automatiques d'un pipeline MLOps (voir PROTOCOL.md).

Ce module contient :
- les jeux de données et les mondes semi-synthétiques (vraie probabilité p* connue) ;
- le modèle du pipeline (régression logistique, one-hot, standardisation, C = 1) ;
- les vraies métriques d'un modèle dans un monde (AUC et coût attendus sur une grande population) ;
- les portes de promotion (actuelle et proposées), les règles de dérive, les tests A/B.
"""

from __future__ import annotations

import hashlib
import os

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import warnings

import numpy as np
import pandas as pd
from scipy.special import expit, logit
from scipy.stats import chi2, chi2_contingency, ks_2samp, norm
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
IBM = os.environ.get(
    "XP_IBM", os.path.join(HERE, "..", "..", "data", "raw", "dataset.csv")
)  # jeu du pipeline (DVC)
COMMA = os.environ.get("XP_COMMA", os.path.join(HERE, "data", "HR_comma_sep.csv"))
EXT_DIR = os.environ.get("XP_EXT", os.path.join(HERE, "data_ext"))
SHA = {
    "ibm": "a5c31e38bd7fafc9bc333884eb181b06b41b8e5e488e8f7ccb27199fb3be7659",
    "german": "38b6dbf6fb4b0311a3ffc005730f42623128591fb36473ab3c22d270c0467632",
    "bank": "2d4130e3009a6550168a83d2c9c55cfed05b1ecedb8f8814e276fe23a8bebbc0",
    "taiwan": "952104664a60b6bb1a5bfc27de44de12c13d55cd9e43ce81d8ea0616bf884be8",
    "adult": "8f970e20c9991979ec0a9ccb65ce97543d678709a2c6f8ef23f7fb32f40adddc",
}
# jeux réels de la réplication externe (OpenML, fetch_ext.py) : cible, modalité positive,
# colonnes numériques, colonnes écartées ; les autres colonnes sont catégorielles
EXT = {
    "german": {
        "target": "class",
        "pos": "bad",
        "num": [
            "duration",
            "credit_amount",
            "installment_commitment",
            "residence_since",
            "age",
            "existing_credits",
            "num_dependents",
        ],
        "drop": [],
    },
    # V12 (durée de l'appel) n'est connue qu'après l'appel : écartée, comme le recommande la
    # notice UCI
    "bank": {
        "target": "Class",
        "pos": "2",
        "num": ["V1", "V6", "V10", "V13", "V14", "V15"],
        "drop": ["V12"],
    },
    "taiwan": {
        "target": "y",
        "pos": "1",
        "num": ["x1"] + [f"x{i}" for i in range(5, 24)],
        "drop": [],
    },
    # fnlwgt est un poids de sondage ; education double education-num
    "adult": {
        "target": "class",
        "pos": ">50K",
        "num": ["age", "education-num", "capital-gain", "capital-loss", "hours-per-week"],
        "drop": ["fnlwgt", "education"],
    },
}

# contrat dataset.yaml du pipeline MLOps (27 prédicteurs ; Age, Gender, MaritalStatus exclus des
# prédicteurs)
IBM_NUM = [
    "DailyRate",
    "DistanceFromHome",
    "HourlyRate",
    "MonthlyIncome",
    "MonthlyRate",
    "NumCompaniesWorked",
    "PercentSalaryHike",
    "TotalWorkingYears",
    "TrainingTimesLastYear",
    "YearsAtCompany",
    "YearsInCurrentRole",
    "YearsSinceLastPromotion",
    "YearsWithCurrManager",
]
IBM_CAT = [
    "BusinessTravel",
    "Department",
    "EducationField",
    "JobRole",
    "OverTime",
    "Education",
    "EnvironmentSatisfaction",
    "JobInvolvement",
    "JobLevel",
    "JobSatisfaction",
    "PerformanceRating",
    "RelationshipSatisfaction",
    "StockOptionLevel",
    "WorkLifeBalance",
]
IBM_SENS_NUM, IBM_SENS_CAT = ["Age"], ["Gender", "MaritalStatus"]
COMMA_NUM = [
    "satisfaction_level",
    "last_evaluation",
    "number_project",
    "average_montly_hours",
    "time_spend_company",
    "Work_accident",
    "promotion_last_5years",
]
COMMA_CAT = ["Department", "salary"]


class Data:
    """Covariables d'un jeu réel, encodées une fois pour toutes (catégories fixées sur tout le
    jeu)."""

    def __init__(self, name):
        self.name = name
        if name == "ibm":
            with open(IBM, "rb") as fh:
                digest = hashlib.sha256(fh.read()).hexdigest()
            if digest != SHA["ibm"]:
                raise ValueError(
                    "jeu IBM inattendu : donner le fichier Kaggle d'origine"
                    " WA_Fn-UseC_-HR-Employee-Attrition.csv dans la variable XP_IBM"
                )
            df = pd.read_csv(IBM)
            self.y = (df.Attrition == "Yes").astype(int).values
            num, cat = IBM_NUM, IBM_CAT
            self.drift_num, self.drift_cat = IBM_NUM + IBM_SENS_NUM, IBM_CAT + IBM_SENS_CAT
        elif name == "comma":
            df = pd.read_csv(COMMA).drop_duplicates().reset_index(drop=True)
            self.y = df["left"].astype(int).values
            num, cat = COMMA_NUM, COMMA_CAT
            self.drift_num, self.drift_cat = COMMA_NUM, COMMA_CAT
        elif name in EXT:
            spec = EXT[name]
            path = os.path.join(EXT_DIR, f"{name}.csv")
            with open(path, "rb") as fh:
                if hashlib.sha256(fh.read()).hexdigest() != SHA[name]:
                    raise ValueError(f"jeu {name} inattendu : relancer fetch_ext.py")
            df = pd.read_csv(path).drop_duplicates().reset_index(drop=True)
            self.y = (df[spec["target"]].astype(str) == spec["pos"]).astype(int).values
            num = spec["num"]
            cat = [c for c in df.columns if c not in num + spec["drop"] + [spec["target"]]]
            df[cat] = df[cat].fillna("missing")
            self.drift_num, self.drift_cat = num, cat
        else:
            raise ValueError(name)
        self.df = df
        self.num, self.cat = num, cat
        self.Xnum = df[num].astype(float).values
        oh = pd.get_dummies(df[cat].astype(str), columns=cat, dtype=float)
        self.Xcat = oh.values
        self.cat_cols = list(oh.columns)
        self.n = len(df)
        # matrice standardisée sur tout le jeu (sert à construire les mondes, pas au pipeline)
        self.Z = np.hstack([(self.Xnum - self.Xnum.mean(0)) / self.Xnum.std(0), self.Xcat])
        # colonnes pour la dérive (encodage brut, comme src/detect_drift.py)
        self.D_num = df[self.drift_num].astype(float).values
        self.D_cat = [pd.Categorical(df[c].astype(str)).codes for c in self.drift_cat]
        self.D_cat_k = [int(c.max()) + 1 for c in self.D_cat]


# ---------------------------------------------------------------- modèle du pipeline
class PipelineLR:
    """Réplique de src/train.py : StandardScaler (numériques) + one-hot +
    LogisticRegression(C=1)."""

    def __init__(self, C=1.0):
        self.C = C

    def _design(self, Xnum, Xcat):
        return np.hstack([(Xnum - self.mu) / self.sd, Xcat])

    def fit(self, Xnum, Xcat, y):
        self.mu, self.sd = Xnum.mean(0), Xnum.std(0)
        self.sd[self.sd == 0] = 1.0
        self.m = LogisticRegression(C=self.C, max_iter=1000).fit(self._design(Xnum, Xcat), y)
        return self

    def attach(self, d):
        """Scores de toutes les lignes du jeu (toute population est faite de ces lignes)."""
        self.s_all = self.proba(d.Xnum, d.Xcat)
        return self

    def proba(self, Xnum, Xcat):
        return self.m.predict_proba(self._design(Xnum, Xcat))[:, 1]


# ---------------------------------------------------------------- mondes semi-synthétiques
def _adjust_intercept(eta, target):
    """Décale le log-odds pour que la prévalence moyenne soit `target`."""
    lo, hi = -10.0, 10.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if expit(eta + mid).mean() > target:
            hi = mid
        else:
            lo = mid
    return eta + (lo + hi) / 2


class World:
    """Vraie probabilité p*(x) sur les lignes du jeu réel, et loi des covariables (poids sur ces
    lignes).

    Un monde est (eta, w) : eta = logit p* pour chacune des n lignes, w = poids d'échantillonnage
    des lignes.
    Une population se tire en rééchantillonnant les lignes selon w, puis y ~ Bernoulli(p*).
    """

    def __init__(self, data: Data, eta, w=None, label=""):
        self.d, self.eta, self.label = data, np.asarray(eta, float), label
        self.w = np.full(data.n, 1.0 / data.n) if w is None else np.asarray(w, float) / np.sum(w)
        self.p = expit(self.eta)

    def sample(self, n, rng):
        idx = rng.choice(self.d.n, size=n, p=self.w)
        y = (rng.random(n) < self.p[idx]).astype(int)
        return idx, y


def base_world(data: Data, kind: str, seed=0):
    """W-lr : p* = régression logistique du pipeline ajustée sur tout le jeu ; W-gbm : p* =
    boosting de gradient."""
    prev = data.y.mean()
    if kind == "lr":
        m = PipelineLR().fit(data.Xnum, data.Xcat, data.y)
        eta = logit(np.clip(m.proba(data.Xnum, data.Xcat), 1e-4, 1 - 1e-4))
    elif kind == "gbm":
        X = np.hstack([data.Xnum, data.Xcat])
        g = HistGradientBoostingClassifier(
            max_iter=200,
            learning_rate=0.05,
            max_leaf_nodes=15,
            l2_regularization=1.0,
            random_state=seed,
        ).fit(X, data.y)
        eta = logit(np.clip(g.predict_proba(X)[:, 1], 0.01, 0.99))
    else:
        raise ValueError(kind)
    return World(data, _adjust_intercept(eta, prev), label=f"W-{kind}")


def _zcol(data, name):
    if name in data.num:
        j = data.num.index(name)
        v = data.Xnum[:, j]
        return (v - v.mean()) / v.std()
    v = (data.df[name].astype(str) == "Yes").astype(float).values if name == "OverTime" else None
    if v is None:
        raise ValueError(name)
    return (v - v.mean()) / v.std()


# direction d'un changement de population ou de concept, par jeu de données
SHIFT_DIR = {
    "ibm": {
        "cov": [("TotalWorkingYears", -1.0), ("MonthlyIncome", -0.7), ("OverTime", 0.6)],
        "concept": [
            ("OverTime", -1.0),
            ("DistanceFromHome", 0.8),
            ("YearsSinceLastPromotion", 0.8),
        ],
    },
    "comma": {
        "cov": [
            ("average_montly_hours", 1.0),
            ("number_project", 0.6),
            ("satisfaction_level", -0.5),
        ],
        "concept": [
            ("satisfaction_level", 1.0),
            ("time_spend_company", -0.8),
            ("last_evaluation", 0.6),
        ],
    },
}


def auto_dirs(data):
    """Directions des changements pour un jeu sans direction choisie à la main (règle fixée
    avant tout calcul sur ces jeux) : on ajuste la régression du pipeline sur tout le jeu et on
    classe les colonnes numériques par |coefficient|. Population : vers plus de risque le long
    des trois colonnes les plus influentes (poids 1 ; 0,7 ; 0,6). Concept : la colonne la plus
    influente perd son effet (poids -1 dans son sens) et les deux moins influentes en gagnent
    (poids 0,8)."""
    m = PipelineLR().fit(data.Xnum, data.Xcat, data.y)
    b = m.m.coef_[0][: len(data.num)]
    o = np.argsort(-np.abs(b), kind="mergesort")
    sg = np.where(b >= 0, 1.0, -1.0)
    top, low = o[:3], o[-2:]
    return {
        "cov": [
            (data.num[j], float(sg[j] * wt)) for j, wt in zip(top, (1.0, 0.7, 0.6), strict=True)
        ],
        "concept": [(data.num[top[0]], float(-sg[top[0]]))] + [(data.num[j], 0.8) for j in low],
    }


def _score(data, which):
    if data.name not in SHIFT_DIR:
        SHIFT_DIR[data.name] = auto_dirs(data)
    s = sum(c * _zcol(data, f) for f, c in SHIFT_DIR[data.name][which])
    return (s - s.mean()) / s.std()


def covariate_shift(world: World, strength: float):
    """Même p*, population déformée : poids ∝ exp(strength · score)."""
    s = _score(world.d, "cov")
    return World(
        world.d, world.eta, world.w * np.exp(strength * s), label=f"{world.label}+cov{strength:g}"
    )


def concept_shift(world: World, strength: float):
    """Même population, p* modifié : log-odds + strength · score, prévalence conservée."""
    s = _score(world.d, "concept")
    eta = world.eta + strength * s
    prev = np.sum(world.w * world.p)
    lo, hi = -10.0, 10.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if np.sum(world.w * expit(eta + mid)) > prev:
            hi = mid
        else:
            lo = mid
    return World(world.d, eta + (lo + hi) / 2, world.w, label=f"{world.label}+concept{strength:g}")


# ---------------------------------------------------------------- vraies métriques
class Truth:
    """Grande population fixe d'un monde : vraies métriques d'un modèle, sans bruit d'étiquettes.

    La population (60 000 lignes rééchantillonnées) n'est faite que de copies des n lignes du jeu :
    on garde
    le nombre de copies de chaque ligne et on calcule les métriques pondérées, ce qui est exact et
    rapide.
    """

    def __init__(self, world: World, M=60000, seed=12345):
        rng = np.random.default_rng(seed)
        idx = rng.choice(world.d.n, size=M, p=world.w)
        self.cnt = np.bincount(idx, minlength=world.d.n).astype(float)
        self.p = world.p
        self.d = world.d
        self.M = M

    def scores(self, model):
        return model.s_all

    def metrics(self, model=None, s=None, t=0.5):
        s = model.s_all if s is None else s
        n, p = self.cnt, self.p
        keep = n > 0
        s, n, p = s[keep], n[keep], p[keep]
        cost = float(np.sum(n * np.where(s >= t, 1 - p, p)) / self.M)  # coût 1:1 attendu par profil
        wp, wn = n * p, n * (1 - p)
        o = np.argsort(s, kind="mergesort")
        ss, wp, wn = s[o], wp[o], wn[o]
        # groupes de scores égaux (copies d'une même ligne, ou lignes de même score) : égalités
        # comptées 1/2
        u, start = np.unique(ss, return_index=True)
        gp, gn = np.add.reduceat(wp, start), np.add.reduceat(wn, start)
        below = np.concatenate([[0.0], np.cumsum(gn)[:-1]])
        num = np.sum(gp * below) + 0.5 * np.sum(gp * gn)
        # paires d'un individu avec lui-même exclues : poids p(1-p) par copie, comptées 1/2 dans
        # les égalités
        selfp = np.sum(n * p * (1 - p))
        auc = float((num - 0.5 * selfp) / (gp.sum() * gn.sum() - selfp))
        return {"auc": auc, "cost": cost}


# ---------------------------------------------------------------- AUC empiriques et DeLong apparié
def _midrank(x):
    o = np.argsort(x, kind="mergesort")
    xs = x[o]
    n = len(x)
    r = np.zeros(n)
    i = 0
    while i < n:
        j = i
        while j < n and xs[j] == xs[i]:
            j += 1
        r[i:j] = 0.5 * (i + j - 1) + 1
        i = j
    out = np.empty(n)
    out[o] = r
    return out


def delong_paired(y, s1, s2):
    """AUC de s1 et s2, différence s2 - s1 et son écart-type (DeLong 1988, algorithme de Sun et Xu
    2014)."""
    y = np.asarray(y).astype(bool)
    m, n = int(y.sum()), int((~y).sum())
    aucs, V10, V01 = [], [], []
    for s in (s1, s2):
        pos, neg = s[y], s[~y]
        tx, ty, tz = _midrank(pos), _midrank(neg), _midrank(np.concatenate([pos, neg]))
        auc = (tz[:m].sum() - m * (m + 1) / 2) / (m * n)
        aucs.append(auc)
        V10.append((tz[:m] - tx) / n)
        V01.append(1.0 - (tz[m:] - ty) / m)
    S10, S01 = np.cov(np.vstack(V10)), np.cov(np.vstack(V01))
    S = S10 / m + S01 / n
    var = S[0, 0] + S[1, 1] - 2 * S[0, 1]
    return aucs[0], aucs[1], aucs[1] - aucs[0], float(np.sqrt(max(var, 1e-12)))


def auc_fast(y, s):
    y = np.asarray(y).astype(bool)
    m, n = int(y.sum()), int((~y).sum())
    r = _midrank(np.asarray(s, float))
    return (r[y].sum() - m * (m + 1) / 2) / (m * n)


# ---------------------------------------------------------------- portes de promotion
GATES = ["G0_abs", "G1_naive", "G2_margin", "G3_noninf", "G4_super"]
NI_AUC, NI_COST, MARGIN = 0.01, 0.01, 0.01
ALPHA = 0.05


def gates(y, s_champ, s_chal, t=0.5, threshold=0.70):
    """Décisions de promotion du challenger, toutes calculées sur le même jeu de test (apparié).

    G0_abs   : règle actuelle du pipeline : AUC(challenger) >= 0,70 (src/promote.py) ;
    G1_naive : AUC(challenger) > AUC(champion) ;
    G2_margin: AUC(challenger) >= AUC(champion) + 0,01 ;
    G3_noninf: proposée : G0 et non-infériorité appariée unilatérale à 5 % sur l'AUC (marge 0,01,
    DeLong)
               et sur le coût métier par profil (marge 0,01, test t apparié) ;
    G4_super : proposée, plus stricte : G0 et supériorité appariée sur l'AUC (DeLong, p < 0,05) ;
    G5_ct    : porte du pipeline de ré-entraînement continu (pipelines/ct_pipeline.py,
               promotion_gate, max_cost_increase = 0) : G0 et coût métier du challenger
               <= celui du champion sur les mêmes lignes (comparaison ponctuelle, sans test).
               Ajoutée après les calculs de confirmation (exploratoire, voir README).
    """
    a1, a2, d, se = delong_paired(y, s_champ, s_chal)
    c1 = np.where(s_champ >= t, 1 - y, y)
    c2 = np.where(s_chal >= t, 1 - y, y)
    dc = c2 - c1  # > 0 : le challenger coûte plus
    sc = dc.std(ddof=1) / np.sqrt(len(dc)) if dc.std() > 0 else 1e-12
    z = norm.ppf(1 - ALPHA)
    ni_auc = d - z * se > -NI_AUC
    ni_cost = dc.mean() + z * sc < NI_COST
    g0 = a2 >= threshold
    return {
        "G0_abs": g0,
        "G1_naive": a2 > a1,
        "G2_margin": a2 >= a1 + MARGIN,
        "G3_noninf": bool(g0 and ni_auc and ni_cost),
        "G4_super": bool(g0 and (d - z * se > 0)),
        "G5_ct": bool(g0 and c2.sum() <= c1.sum()),
    }, {
        "auc_champ": a1,
        "auc_chal": a2,
        "dauc": d,
        "se": se,
        "dcost": float(dc.mean()),
        "se_cost": float(sc),
    }


# ---------------------------------------------------------------- dérive
BINS, EPS = 10, 1e-4
KS_ALPHA, PSI_T, SHARE = 0.05, 0.25, 0.10


def _psi(pr, pc):
    pr, pc = np.clip(pr, EPS, None), np.clip(pc, EPS, None)
    return float(np.sum((pc - pr) * np.log(pc / pr)))


def drift_columns(d: Data, ref_idx, cur_idx):
    """Pour chaque colonne : p-value (KS ou chi2) et PSI, comme src/detect_drift.py ; plus le
    nombre de cases."""
    out = []
    for j in range(d.D_num.shape[1]):
        r, c = d.D_num[ref_idx, j], d.D_num[cur_idx, j]
        edges = np.unique(np.quantile(r, np.linspace(0, 1, BINS + 1)))
        if len(edges) < 3:
            continue
        edges[0], edges[-1] = -np.inf, np.inf
        hr = np.histogram(r, edges)[0] / len(r)
        hc = np.histogram(c, edges)[0] / len(c)
        out.append((ks_2samp(r, c).pvalue, _psi(hr, hc), len(edges) - 1))
    for codes, k in zip(d.D_cat, d.D_cat_k, strict=True):
        r, c = codes[ref_idx], codes[cur_idx]
        cr, cc = np.bincount(r, minlength=k), np.bincount(c, minlength=k)
        keep = (cr + cc) > 0
        tab = np.vstack([cr[keep], cc[keep]])
        p = chi2_contingency(tab)[1] if tab.shape[1] > 1 else 1.0
        out.append((p, _psi(cr / cr.sum(), cc / cc.sum()), int(keep.sum())))
    return np.array(out)


def drift_rules(cols, n_ref, n_cur):
    """R0 : règle actuelle (p < 0,05 et PSI >= 0,25 ; lot en dérive si >= 10 % des colonnes).

    R1 : proposée, PSI calibré sur la taille : sous H0, PSI·n_ref·n_cur/(n_ref+n_cur) suit approx.
    un chi2 à k-1
         degrés de liberté (PSI = divergence de Jeffreys entre histogrammes) ; une colonne dérive
         si son PSI dépasse
         le quantile 1 - 0,05/C de cette loi (Bonferroni sur C colonnes) ET le seuil de magnitude
         0,10 ;
         lot en dérive si >= 10 % des colonnes.
    """
    p, psi, k = cols[:, 0], cols[:, 1], cols[:, 2]
    r0 = np.mean((p < KS_ALPHA) & (psi >= PSI_T)) >= SHARE
    neff = n_ref * n_cur / (n_ref + n_cur)
    q = chi2.ppf(1 - 0.05 / len(psi), k - 1) / neff
    r1 = np.mean((psi > q) & (psi >= 0.10)) >= SHARE
    return {
        "R0": bool(r0),
        "R1": bool(r1),
        "max_psi": float(psi.max()),
        "share_r0": float(np.mean((p < KS_ALPHA) & (psi >= PSI_T))),
    }


def perf_rules(y_ref, s_ref, y_cur, s_cur, s_cur_unlab=None, t=0.5, margin=0.02):
    """R2 : estimation sans étiquettes (CBPE) : coût attendu sous les probabilités du modèle, lot
    contre référence ;
       alarme si l'écart dépasse `margin` (0,02 par profil).
    R3 : étiquettes du lot disponibles (avec délai) : test unilatéral (z, 5 %) que le coût observé
    du lot dépasse
         celui de la référence de plus de 0 ; alarme si significatif ET écart observé >= `margin`.
    """

    def cbpe(s):
        return np.mean(np.where(s >= t, 1 - s, s))

    r2 = cbpe(s_cur if s_cur_unlab is None else s_cur_unlab) - cbpe(s_ref) >= margin
    c_ref = np.where(s_ref >= t, 1 - y_ref, y_ref)
    c_cur = np.where(s_cur >= t, 1 - y_cur, y_cur)
    diff = c_cur.mean() - c_ref.mean()
    se = np.sqrt(c_cur.var(ddof=1) / len(c_cur) + c_ref.var(ddof=1) / len(c_ref)) + 1e-12
    r3 = (diff / se > norm.ppf(0.95)) and diff >= margin
    return {"R2": bool(r2), "R3": bool(r3), "obs_dcost": float(diff)}

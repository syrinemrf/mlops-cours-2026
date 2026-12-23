"""Extension A/B : affectation stable, statistiques correctes, routeur de bout en bout."""

import importlib
from dataclasses import replace

import httpx
import numpy as np
import pytest
from fastapi.testclient import TestClient
from prometheus_client import values

from ab_test.core import (
    assign,
    bootstrap_difference,
    conclude,
    load_experiment,
    pseudonym,
    sample_size,
    srm_p_value,
    unit_costs,
)

EXP = load_experiment()
UNITS = [f"u{i}" for i in range(20_000)]


def test_une_unite_recoit_toujours_la_meme_variante():
    first = [assign(EXP, u) for u in UNITS[:500]]
    assert all([assign(EXP, u) for u in UNITS[:500]] == first for _ in range(5))
    # Valeurs figées : un changement d'algorithme réaffecterait des unités en plein test
    assert "".join(first[:12]) == "AABBBABABABA"


@pytest.mark.parametrize("share", [0.1, 0.5, 0.8])
def test_la_part_de_b_est_respectee(share):
    exp = replace(EXP, share_b=share)
    assert np.mean([assign(exp, u) == "B" for u in UNITS]) == pytest.approx(share, abs=0.015)


def test_augmenter_la_part_de_b_ne_fait_sortir_personne_de_b():
    small, large = replace(EXP, share_b=0.1), replace(EXP, share_b=0.5)
    assert all(assign(large, u) == "B" for u in UNITS if assign(small, u) == "B")


def test_un_nouveau_sel_redistribue_independamment():
    other = replace(EXP, salt="autre")
    same = np.mean([assign(EXP, u) == assign(other, u) for u in UNITS])
    assert same == pytest.approx(0.5, abs=0.015)
    assert pseudonym(EXP, "u1") != pseudonym(other, "u1")


def test_cout_par_profil():
    assert unit_costs([1, 1, 0, 0], [1, 0, 1, 0], 5, 2).tolist() == [0, 5, 2, 0]


def test_taille_d_echantillon_connue():
    # sigma² = 1, effet 0,5, alpha 5 %, puissance 80 % : 63 par bras (formule normale)
    assert sample_size(1.0, 0.5, 0.05, 0.80, 0.5) == {"A": 63, "B": 63}


def test_repartition_anormale_detectee():
    assert srm_p_value(500, 500, 0.5) == pytest.approx(1.0)
    assert srm_p_value(700, 300, 0.5) < 1e-6


def test_verdicts():
    rng = np.random.default_rng(0)
    high, low = rng.binomial(1, 0.30, 5000), rng.binomial(1, 0.10, 5000)
    same_a, same_b = np.tile([0, 0, 0, 1], 1250), np.tile([0, 0, 0, 1], 1250)
    assert conclude(EXP, high, low)["verdict"] == "B gagne"
    assert conclude(EXP, low, high)["verdict"] == "A gagne"
    assert conclude(EXP, same_a, same_b)["verdict"] == "pas de différence détectable"
    assert "insuffisant" in conclude(EXP, same_a[:100], same_b[:100])["verdict"]
    assert "invalide" in conclude(EXP, high, low[:1000])["verdict"]


def test_duree_minimale_appliquee():
    """Effectif atteint mais min_days non écoulé : pas de verdict définitif."""
    rng = np.random.default_rng(0)
    high, low = rng.binomial(1, 0.30, 5000), rng.binomial(1, 0.10, 5000)
    min_days = EXP.decision["min_days"]
    early = conclude(EXP, high, low, days=min_days - 1)
    assert early["verdict"] == "signal en faveur de B, durée minimale non atteinte"
    assert early["enough_units"] and not early["enough_days"]
    assert conclude(EXP, high, low, days=min_days)["verdict"] == "B gagne"
    assert conclude(EXP, high, low)["verdict"] == "B gagne"  # durée inconnue (rejeu)


def test_faux_positifs_et_puissance():
    """Sur 400 expériences simulées : environ 5 % d'alertes sans effet, 80 % avec l'effet visé."""
    rng, base, effect = np.random.default_rng(7), 0.12, 0.03
    n = sample_size(base * (1 - base), effect, 0.05, 0.80, 0.5)["A"]

    def detection_rate(p_b: float) -> float:
        hits = 0
        for i in range(400):
            a, b = rng.binomial(1, base, n), rng.binomial(1, p_b, n)
            low, high = bootstrap_difference(a, b, 0.05, draws=1000, seed=i)["ci"]
            hits += low > 0 or high < 0
        return hits / 400

    assert 0.02 <= detection_rate(base) <= 0.09
    assert 0.72 <= detection_rate(base - effect) <= 0.92


@pytest.fixture
def router(monkeypatch, tmp_path):
    monkeypatch.setenv("AB_DB", str(tmp_path / "ab.sqlite"))
    monkeypatch.setenv("AB_TOKEN", "jeton-de-test")
    # Feast, importé par d'autres tests, active le mode multiprocessus de Prometheus : les compteurs
    # seraient partagés entre deux tests. Le routeur déployé n'utilise pas ce mode.
    monkeypatch.setattr(values, "ValueClass", values.MutexValue)
    import ab_test.router as module

    module = importlib.reload(module)

    def fake_model(request: httpx.Request) -> httpx.Response:
        if request.url.host == "scoring-b" and module.BROKEN_B:
            return httpx.Response(500)
        version = "9" if request.url.host == "scoring-a" else "7"
        body = {"model_version": version, "predictions": [{"probability": 0.9, "prediction": 1}]}
        return httpx.Response(200, json=body)

    module.BROKEN_B = False
    module.client = httpx.Client(transport=httpx.MockTransport(fake_model))
    return module, TestClient(module.app)


AUTH = {"Authorization": "Bearer jeton-de-test"}


def test_routeur_de_bout_en_bout(router):
    module, http = router
    for i in range(60):
        payload = {"unit_id": f"p{i}", "instance": {"x": 1}}
        one, two = (http.post("/predict", json=payload).json() for _ in range(2))
        assert one == two
        assert one["model_version"] == {"A": "9", "B": "7"}[one["variant"]]
        reply = http.post("/outcomes", json={"unit_id": f"p{i}", "label": i % 2}, headers=AUTH)
        assert reply.json() == {"recorded": True}
    # Une étiquette répétée ne compte pas deux fois
    again = http.post("/outcomes", json={"unit_id": "p0", "label": 1}, headers=AUTH)
    assert again.json() == {"recorded": False}
    result = http.get("/result", headers=AUTH).json()
    assert sum(result["n"].values()) == 60
    assert 0 <= result["days"] < 1 and not result["enough_days"]  # min_days appliqué
    text = http.get("/metrics").text
    exposed = [ln for ln in text.splitlines() if ln.startswith("ab_predictions_total{")]
    assert sum(float(ln.split()[-1]) for ln in exposed) == 60  # les répétitions sont ignorées
    assert "p0" not in text


def test_la_variante_survit_a_un_changement_de_part(router):
    module, http = router
    before = {
        f"p{i}": http.post("/predict", json={"unit_id": f"p{i}", "instance": {}}).json()["variant"]
        for i in range(40)
    }
    module.exp = replace(module.exp, share_b=0.01)
    for unit, variant in before.items():
        reply = http.post("/predict", json={"unit_id": unit, "instance": {}})
        assert reply.json()["variant"] == variant


def test_panne_d_un_bras_sans_repli_sur_l_autre(router):
    module, http = router
    module.BROKEN_B = True
    codes = {"A": set(), "B": set()}
    for i in range(40):
        reply = http.post("/predict", json={"unit_id": f"p{i}", "instance": {}})
        codes[assign(module.exp, f"p{i}")].add(reply.status_code)
    assert codes == {"A": {200}, "B": {502}}


def test_jeton_obligatoire_et_unite_inconnue(router, monkeypatch):
    _, http = router
    assert http.get("/result").status_code == 401
    assert http.post("/outcomes", json={"unit_id": "x", "label": 1}).status_code == 401
    unknown = http.post("/outcomes", json={"unit_id": "jamais-vu", "label": 1}, headers=AUTH)
    assert unknown.status_code == 404
    monkeypatch.delenv("AB_TOKEN")
    assert http.get("/result", headers={"Authorization": "Bearer "}).status_code == 401


def test_comparaison_appariee():
    from ab_test.paired import paired_difference

    a = np.array([1.0, 0.0, 1.0, 0.0] * 50)
    assert paired_difference(a, a) == {"diff": 0.0, "ci": [0.0, 0.0], "n": 200}
    worse = paired_difference(a, a + 1)
    assert worse["diff"] == 1.0 and worse["ci"] == [1.0, 1.0]


def test_les_compteurs_survivent_a_un_redemarrage(router):
    module, api = router
    for unit in ("7", "8", "9"):
        api.post("/predict", json={"unit_id": unit, "instance": {}})
    api.post("/outcomes", json={"unit_id": "7", "label": 1}, headers=AUTH)
    api.post("/outcomes", json={"unit_id": "8", "label": 0}, headers=AUTH)

    def counters(text: str) -> list[str]:
        names = ("ab_predictions_total{", "ab_outcomes_total{", "ab_cost_total{")
        return sorted(line for line in text.splitlines() if line.startswith(names))

    before = counters(api.get("/metrics").text)
    assert sum(float(line.split()[-1]) for line in before if "predictions" in line) == 3
    assert sum(float(line.split()[-1]) for line in before if "cost" in line) == 1
    restarted = importlib.reload(module)
    assert counters(TestClient(restarted.app).get("/metrics").text) == before

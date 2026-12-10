"""Le toit frais sur l'année : froid évité, chauffage en plus, net, et « à savoir » quand le net ne tient pas."""

from types import SimpleNamespace

import pytest

pytest.importorskip("honeybee_energy")
from rayflect import protections_solaires as ps  # noqa: E402
from rayflect import resultats  # noqa: E402
from rayflect import toit_frais  # noqa: E402

PIECE = "1 | niveau 1 | S"


def _scenario(nom, elements=(), parois=None):
    return SimpleNamespace(nom=nom, elements=list(elements), parois=parois or {})


def _toiture(hiver, ete):
    mois = [0] * 12
    mois[0], mois[6] = hiver, ete
    return {"postes": [{"poste": "toiture", "cote": None, "kwh": hiver + ete, "par_mois": mois}], "ecart_kwh": 0,
            "ecart_part": 0.0}


def _bilan(chauffages, froids=None, dh=None, energie=None):
    noms = list(chauffages)
    return {"chauffage_kwh": chauffages, "froid_kwh": froids or {},
            "confort_d_ete": {"pieces": {PIECE: {n: {"dh": v, "heures_plus_2": 0} for n, v in dh.items()}}} if dh else {},
            "heures_au_dessus_de_26": {PIECE: {n: 100 - k for k, n in enumerate(noms)}},
            "energie": energie or {},
            "puissance": {n: {"chauffage_au_jour_de_base_kw": 30.0} for n in noms},
            "bilan_de_chaleur": {n: _toiture(-500 + 50 * k, 300 - 100 * k) for k, n in enumerate(noms)}}


SCENARIOS = [_scenario("tel quel"), _scenario("toit clair", [ps.Toit()]), _scenario("casquette", [ps.Casquette()]),
             _scenario("toit peint", parois={"absorption_du_toit": 0.2})]


def test_climatise_le_net_est_le_froid_evite_moins_le_chauffage_en_plus():
    bilan = _bilan({"tel quel": 1000, "toit clair": 1100, "casquette": 990, "toit peint": 1300},
                   {"tel quel": 900, "toit clair": 700, "casquette": 800, "toit peint": 650})
    rendu = toit_frais.resumer(bilan, SCENARIOS)
    assert set(rendu) == {"toit clair", "toit peint"}          # la casquette ne change pas le toit
    clair = rendu["toit clair"]
    assert (clair["froid_evite_kwh"], clair["chauffage_en_plus_kwh"], clair["net_kwh"]) == (200, 100, 100)
    assert clair["a_savoir"] == [] and clair["puissance_inchangee"] is True
    assert clair["toiture_reference"] == {"annee": -200, "hiver": -500, "ete": 300}
    peint = rendu["toit peint"]
    assert peint["net_kwh"] == 250 - 300 and "dépasse le froid évité" in peint["a_savoir"][0]
    texte = "\n".join(toit_frais.dire(rendu))
    assert "froid évité +200 kWh" in texte and "net +100 kWh" in texte and "sans soleil" in texte


def test_chaque_toit_se_lit_face_au_meme_scenario_sans_lui():
    isole = {"isolant_du_toit_cm": 20}
    scenarios = [_scenario("tel quel"), _scenario("isolé", parois=isole),
                 _scenario("isolé, toit clair", [ps.Toit()], parois=isole),
                 _scenario("casquette, toit clair", [ps.Casquette(), ps.Toit()]), _scenario("toit seul", [ps.Toit()])]
    assert toit_frais.reference_de(scenarios[2], scenarios) == "isolé"
    assert toit_frais.reference_de(scenarios[3], scenarios) == "tel quel"     # pas de « casquette » seule : le premier
    noms = [s.nom for s in scenarios]
    bilan = _bilan({n: 1000 + 10 * k for k, n in enumerate(noms)}, {n: 900 - 10 * k for k, n in enumerate(noms)})
    rendu = toit_frais.resumer(bilan, scenarios)
    assert set(rendu) == {"isolé, toit clair", "casquette, toit clair", "toit seul"}
    assert rendu["isolé, toit clair"]["reference"] == "isolé"
    assert rendu["isolé, toit clair"]["chauffage_en_plus_kwh"] == 10
    assert any("face à « isolé »" in ligne for ligne in toit_frais.dire(rendu))


def test_un_net_proche_de_0_se_dit():
    bilan = _bilan({"tel quel": 1000, "toit clair": 1190}, {"tel quel": 900, "toit clair": 700})
    (clair,) = toit_frais.resumer(bilan, SCENARIOS[:2]).values()
    assert clair["net_kwh"] == 10 and "proche de 0" in clair["a_savoir"][0]


def test_sans_climatisation_le_gain_d_ete_est_du_confort_et_pas_de_net():
    bilan = _bilan({"tel quel": 1000, "toit clair": 1100}, dh={"tel quel": 780, "toit clair": 600})
    (clair,) = toit_frais.resumer(bilan, SCENARIOS[:2]).values()
    assert clair["net_kwh"] is None and clair["froid_evite_kwh"] is None
    assert (clair["dh_evites"], clair["heures_chaudes_evitees"], clair["piece"]) == (180, 1, PIECE)
    assert "pas de net en kWh" in "\n".join(toit_frais.dire({"toit clair": clair}))


def test_en_euros_le_net_peut_changer_de_signe():
    energie = {"tel quel": {"euros": 500, "kgco2": 200}, "toit clair": {"euros": 520, "kgco2": 190}}
    bilan = _bilan({"tel quel": 1000, "toit clair": 1100}, {"tel quel": 900, "toit clair": 700}, energie=energie)
    (clair,) = toit_frais.resumer(bilan, SCENARIOS[:2]).values()
    assert (clair["euros_evites"], clair["kgco2_evites"]) == (-20, 10)
    assert any("20 € par an de plus" in d for d in clair["a_savoir"])


def test_le_resume_suit_le_format_des_resultats():
    bilan = _bilan({"tel quel": 1000, "toit clair": 1100}, {"tel quel": 900, "toit clair": 700})
    rendu = toit_frais.resumer(bilan, SCENARIOS[:2])
    schema = resultats.lire_le_schema()
    erreurs = []
    resultats._controler(rendu, schema["properties"]["toit_frais"], schema, "toit_frais", erreurs)
    assert erreurs == []


def test_l_exemple_se_lit_et_chaque_toit_trouve_sa_reference():
    from pathlib import Path

    from rayflect import etude

    lue = etude.lire(Path(__file__).resolve().parents[1] / "exemples" / "toit_frais" / "etude.toml")
    references = {s.nom: toit_frais.reference_de(s, lue.scenarios) for s in lue.scenarios if toit_frais.change_le_toit(s)}
    assert references == {"toit neuf": "tel quel", "toit vieilli": "tel quel", "toit entretenu": "tel quel",
                          "isolé, toit neuf": "isolé 20 cm"}

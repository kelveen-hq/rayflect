"""Le carbone construit, sans calcul : les facteurs, les réglages qui les changent, les mesures, le retour."""

import pytest

from rayflect import carbone, etude
from rayflect.carbone import Mesure


def test_chaque_materiau_dit_sa_source():
    for cle, m in carbone.MATERIAUX.items():
        assert (m.kgco2e_par_kg or m.kgco2e_par_m2_r or 0) > 0 and m.source.startswith(("[S]", "[D]", "[H]")), cle
        assert (m.masse_kg_m2 is None) == (m.masse_source == ""), cle
    # l'isolant par défaut et la fibre de bois : par m² et par m².K/W, lus dans une donnée environnementale par défaut
    # du ministère (INIES, le 10/12/2026), sans masse volumique venue d'une autre fiche
    for cle, facteur, fiche in (("laine_minerale", 1.63, "n° 29165"), ("fibre_de_bois", 3.66, "n° 47649")):
        m = carbone.MATERIAUX[cle]
        assert m.kgco2e_par_m2_r == facteur and m.kgco2e_par_kg is None and m.masse_volumique is None, cle
        assert m.source.startswith("[D]") and "base-inies.fr" in m.source and fiche in m.source, cle


def test_une_casquette_selon_son_materiau():
    mesures = [Mesure("casquette", 10.0, "m² de protection")]
    alu = carbone.chiffrer(mesures, carbone.Reglages())
    bois = carbone.chiffrer(mesures, carbone.Reglages(materiaux={"casquette": "bois"}))
    beton = carbone.chiffrer(mesures, carbone.Reglages(materiaux={"casquette": "beton_arme"}))
    assert alu["kgco2e"] == round(10 * 8.1 * 5.193)
    assert bois["kgco2e"] == round(10 * 13.5 * 0.263) < alu["kgco2e"] < beton["kgco2e"] == round(10 * 360 * 0.155)


def test_les_valeurs_se_changent():
    mesures = [Mesure("casquette", 10.0, "m² de protection")]
    recycle = carbone.chiffrer(mesures, carbone.Reglages(facteurs={"aluminium": 2.0}, masses_kg_m2={"aluminium": 5.0}))
    assert recycle["kgco2e"] == 100
    assert recycle["lignes"][0]["sources"] == ["[U] donné dans l'étude", "[U] donnée dans l'étude"]
    donne = carbone.chiffrer(mesures, carbone.Reglages(), donne_kg=950.0)
    assert donne["kgco2e"] == 950 and donne["lignes"][0]["sources"] == ["[U] carbone_kg du scénario"]


def test_les_reglages_d_un_scenario_s_ajoutent_a_ceux_de_l_etude():
    de_l_etude = carbone.Reglages(facteurs={"aluminium": 2.0}, materiaux={"casquette": "bois"})
    propre = de_l_etude.avec({"materiaux": {"casquette": "beton"}})
    assert propre.materiau("casquette") == "beton" and propre.facteur("aluminium")[0] == 2.0
    assert de_l_etude.materiau("casquette") == "bois"                      # l'étude ne change pas


@pytest.mark.parametrize("table, attendu", [
    ({"facteurs": {"plomb": 1.0}}, "matériau « plomb » inconnu"),
    ({"facteurs": {"aluminium": -1}}, "un nombre positif"),
    ({"materiaux": {"casquette": "carton"}}, "matériau inconnu"),
    ({"prix": 1}, "clés inconnues : prix"),
])
def test_un_reglage_faux_est_refuse(table, attendu):
    with pytest.raises(ValueError, match=attendu):
        carbone.lire_les_reglages(table)


def test_le_reste_des_mesures():
    rendu = carbone.chiffrer([Mesure("bso", 20.0, "m² de baies équipées"), Mesure("isolant", 2.0, "m² × m².K/W"),
                              Mesure("facade", 4.0, "m² de vitrage ajoutés"), Mesure("photovoltaique", 1.0, "toit"),
                              Mesure("arbre", 3.0, "arbres"), Mesure("ouvrants", 1.0, ""),
                              Mesure("casquette", 0.0, "m² de protection")], carbone.Reglages(), production_kwh=1000.0)
    parties = {ligne["element"]: ligne["kgco2e"] for ligne in rendu["lignes"]}
    assert parties["bso"] == round(20 * 5.0 * 5.193)
    assert parties["isolant"] == round(2 * 1.63)
    assert parties["facade, vitrage"] == round(4 * 20 * 1.26) and parties["facade, cadres"] == round(4 * 5 * 5.193)
    assert parties["photovoltaique"] == round(1000 * 30 * 0.0439)
    assert "casquette" not in parties                                       # rien posé, rien compté
    assert rendu["non_chiffres"] == ["arbre : une plantation", "ouvrants : aucun matériau ajouté"]


def test_le_retour_compte_le_photovoltaique():
    carbones = {"sans": carbone.chiffrer([], carbone.Reglages()),
                "pv": carbone.chiffrer([Mesure("photovoltaique", 1.0, "toit")], carbone.Reglages(), production_kwh=1000.0),
                "casquette": carbone.chiffrer([Mesure("casquette", 10.0, "m²")], carbone.Reglages())}
    carbone.evite(carbones, ["sans", "pv", "casquette"], {"sans": 1000.0, "pv": 1000.0, "casquette": 1100.0},
                  {"pv": 1000.0}, 0.064)
    assert carbones["pv"]["co2_evite_kg_par_an"] == 64 and carbones["pv"]["retour_ans"] == pytest.approx(1317 / 64, abs=0.1)
    assert carbones["casquette"]["co2_evite_kg_par_an"] == -100 and carbones["casquette"]["retour_ans"] is None
    texte = "\n".join(carbone.dire(carbones, ["sans", "pv", "casquette"]))
    assert "« pv » : 1317 kg CO2e" in texte and "remboursé en 20.6 ans" in texte and "pas de retour" in texte


def test_sans_carbone_construit_le_texte_ne_nie_pas_le_co2_evite():
    """Des volets déjà là : rien d'ajouté, donc pas de retour, mais 175 kg de CO2 évités par an."""
    noms = ["ouverts", "fermés la nuit", "pire"]
    carbones = {nom: carbone.chiffrer([Mesure("ouvrants", 1.0, "")], carbone.Reglages()) for nom in noms[1:]}
    carbone.evite(carbones, noms, {"ouverts": 1000.0, "fermés la nuit": 825.0, "pire": 1100.0}, {}, None)
    evite, pire = [ligne for ligne in carbone.dire(carbones, noms) if "exploitation" in ligne]
    assert "+175 kg CO2 évités par an ; pas de retour à calculer" in evite and "n'évite pas de CO2" not in evite
    assert "-100 kg CO2 évités par an ; pas de retour : la mesure n'évite pas de CO2" in pire


def test_l_etude_lit_le_carbone(tmp_path):
    fichier = tmp_path / "etude.toml"
    fichier.write_text('''usage = "bureau"
[batiment]
longueur_m = 20.0
largeur_m = 10.0
[carbone]
facteurs = { aluminium = 2.3 }
[[scenario]]
nom = "bois"
[scenario.carbone]
materiaux = { casquette = "bois" }
[[scenario.element]]
type = "casquette"
[[scenario]]
nom = "donné"
carbone_kg = 950
''', encoding="utf-8")
    lue = etude.lire(fichier)
    assert lue.carbone.facteurs == {"aluminium": 2.3}
    par_nom = {s.nom: s for s in lue.scenarios}
    assert par_nom["bois"].carbone == {"materiaux": {"casquette": "bois"}} and par_nom["donné"].carbone_kg == 950
    fichier.write_text('usage = "bureau"\n[batiment]\nlongueur_m = 20.0\nlargeur_m = 10.0\n[carbone]\nfacteurs = { or = 1 }\n',
                       encoding="utf-8")
    with pytest.raises(etude.EtudeInvalide, match="matériau « or » inconnu"):
        etude.lire(fichier)


def test_un_vitrage_remplace_compte_son_verre_et_une_teinte_n_est_pas_chiffree():
    rendu = carbone.chiffrer([Mesure("vitrage", 10.0, "m² de vitrage remplacés"), Mesure("teinte", 1.0, "")],
                             carbone.Reglages())
    assert rendu["lignes"][0]["element"] == "vitrage remplacé" and rendu["kgco2e"] == round(10 * 20 * 1.26)
    assert rendu["non_chiffres"] == ["teinte : une peinture de façade"]


def test_un_isolant_se_compte_par_m2_et_par_resistance():
    # 10 cm à 0,040 W/m.K (la conductivité du modèle) sur 200 m² : 200 × 0,10 / 0,040 = 500 m² × m².K/W
    isolant = [Mesure("isolant", 500.0, "m² × m².K/W")]
    laine = carbone.chiffrer(isolant, carbone.Reglages())
    bois = carbone.chiffrer(isolant, carbone.Reglages(materiaux={"isolant": "fibre_de_bois"}))
    pse = carbone.chiffrer(isolant, carbone.Reglages(materiaux={"isolant": "polystyrene"}))
    assert laine["kgco2e"] == 815 and bois["kgco2e"] == 1830
    assert laine["lignes"][0]["masse_kg"] is None                         # la donnée par défaut ne dit pas de masse
    # le polystyrène reste pris par kg : sa masse volumique et la conductivité du modèle le portent par m² et par R
    assert pse["kgco2e"] == round(500 * 2.83 * 20 * 0.04) and pse["lignes"][0]["masse_kg"] == 400
    donne = carbone.chiffrer(isolant, carbone.Reglages(facteurs_m2_r={"laine_minerale": 1.39}))
    assert donne["kgco2e"] == 695 and donne["lignes"][0]["sources"] == ["[U] donné dans l'étude, par m² et par m².K/W"]
    # un facteur par kg sur un isolant déclaré par résistance ne se convertit pas sans sa masse volumique : dit, pas compté
    par_kg = carbone.chiffrer(isolant, carbone.Reglages(facteurs={"laine_minerale": 1.35}))
    assert par_kg["kgco2e"] == 0 and "facteurs_m2_r" in par_kg["non_chiffres"][0]
    # un isolant posé en casquette n'a pas de facteur par kg : dit, pas compté
    casquette = carbone.chiffrer([Mesure("casquette", 1.0, "m²")], carbone.Reglages(materiaux={"casquette": "laine_minerale"}))
    assert casquette["kgco2e"] == 0 and "pas de facteur par kg" in casquette["non_chiffres"][0]

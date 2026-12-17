"""La toiture végétalisée, sans calcul : ce qu'elle pose sur le modèle, ce qu'elle écrit pour EnergyPlus, ses refus."""

from types import SimpleNamespace

import pytest

pytest.importorskip("honeybee_energy")
from honeybee.model import Model  # noqa: E402
from honeybee.room import Room  # noqa: E402

from rayflect import carbone, etude, toit_frais  # noqa: E402
from rayflect import hypotheses as hyp  # noqa: E402
from rayflect import toiture_vegetalisee as tveg  # noqa: E402

MERIGNAC = (86.9, 66.9, 63.3, 75.6, 71.1, 70.4, 48.6, 56.7, 81.2, 83.3, 114.5, 106.4)


def _bureau():
    piece = Room.from_box("bureau", 10, 6, 3)
    return Model("essai", rooms=[piece]), piece


def test_les_reglages_par_defaut_sont_ceux_d_une_extensive_et_dans_les_bornes_d_energyplus():
    t = tveg.ToitureVegetalisee()
    assert (t.eau, t.epaisseur_m, t.indice_foliaire, t.resistance_stomatique_min_s_m) == ("seche", 0.10, 2.5, 300.0)
    assert t.masse_saturee_kg_m2 == pytest.approx(0.10 * (750 + 450))                 # 120 kg/m², sans drainage
    m = t.materiau()
    assert (m.thickness, m.conductivity, m.sat_vol_moist_cont, m.init_vol_moist_cont) == (0.10, 0.20, 0.45, 0.15)
    assert m.min_stomatal_resist == 300 and m.leaf_area_index == 2.5 and m.moist_diff_model == "Simple"


@pytest.mark.parametrize("faux", [{"eau": "noyee"}, {"epaisseur_m": 0.04}, {"resistance_stomatique_min_s_m": 500},
                                  {"indice_foliaire": 6}, {"teneur_initiale": 0.6}, {"eau": "pluie"},
                                  {"eau": "seche", "pluie_mm_par_mois": MERIGNAC},
                                  {"eau": "pluie", "pluie_mm_par_mois": MERIGNAC[:11]},
                                  {"eau": "pluie", "pluie_mm_par_mois": (700.0,) * 12}])
def test_les_reglages_faux_sont_refuses(faux):
    with pytest.raises(ValueError):
        tveg.ToitureVegetalisee(**faux)


def test_le_substrat_s_ajoute_au_toit_sans_retirer_l_isolant():
    modele, piece = _bureau()
    toit = next(f for f in piece.faces if f.type.name == "RoofCeiling")
    avant = [c.identifier for c in toit.properties.energy.construction.materials]
    texte, dits = tveg.poser(modele, tveg.ToitureVegetalisee())
    apres = toit.properties.energy.construction.materials
    assert apres[0].identifier == tveg.NOM_DU_MATERIAU and [c.identifier for c in apres[1:]] == avant
    assert "Material:RoofVegetation" in apres[0].to_idf()
    assert dits[0].startswith("toiture végétalisée : 60 m² de toit, substrat de 10 cm posé SUR le toit existant")
    assert "ALERTE STRUCTURE : substrat saturé 120 kg/m²" in dits[2]
    assert "SANS EAU" in dits[1] and "NON COMPTÉ" in dits[4]
    # sèche : ni pluie ni arrosage dans le fichier, seulement les sorties de la toiture
    assert "Site:Precipitation" not in texte and "RoofIrrigation" not in texte
    assert "Green Roof Current Evapotranspiration Depth, Hourly" in texte
    murs = [f for f in piece.faces if f.type.name == "Wall"]
    assert all(f.properties.energy.construction.materials[0].identifier != tveg.NOM_DU_MATERIAU for f in murs)


def test_la_pluie_et_l_arrosage_s_ecrivent_explicitement():
    pluie = tveg.texte(tveg.ToitureVegetalisee(eau="pluie", pluie_mm_par_mois=MERIGNAC))
    assert "Site:Precipitation,\n  ScheduleAndDesignLevel, 0.9249, rayflect_pluie, 0.9249;" in pluie
    assert f"Through: 1/31,\n  For: AllDays,\n  Until: 24:00, {86.9 / 744 / 1000:.9f}," in pluie  # janvier, en m/h
    assert "RoofIrrigation" not in pluie
    arrose = tveg.texte(tveg.ToitureVegetalisee(eau="arrosee"))
    assert "RoofIrrigation,\n  SmartSchedule, rayflect_arrosage, 40;" in arrose
    assert "Through: 3/31, For: AllDays, Until: 24:00, 0," in arrose                       # rien avant avril
    assert "Through: 10/31, For: AllDays, Until: 05:00, 0, Until: 06:00, 0.005000, Until: 24:00, 0," in arrose
    assert "Site:Precipitation" not in arrose
    assert max(tveg.ToitureVegetalisee(eau="pluie", pluie_mm_par_mois=MERIGNAC).debit_de_pluie_mm_h()) < 0.8


def test_un_toit_pentu_est_refuse():
    from honeybee.face import Face
    from ladybug_geometry.geometry3d import Face3D, Point3D

    modele, piece = _bureau()
    toit = next(f for f in piece.faces if f.type.name == "RoofCeiling")
    pentu = Face3D([Point3D(0, 0, 3), Point3D(10, 0, 3), Point3D(10, 6, 6), Point3D(0, 6, 6)])
    assert isinstance(toit, Face)
    toit._geometry = pentu
    with pytest.raises(ValueError, match="penche de 27°"):
        tveg.poser(modele, tveg.ToitureVegetalisee())


def test_l_etude_refuse_les_melanges_et_lit_l_element():
    lu = etude.element({"type": "toiture_vegetalisee", "eau": "pluie", "pluie_mm_par_mois": list(MERIGNAC)})
    assert isinstance(lu, tveg.ToitureVegetalisee) and lu.pluie_mm_par_mois == MERIGNAC
    for autre in ({"type": "toit"}, {"type": "photovoltaique"}, {"type": "toiture_vegetalisee"}):
        fiche = {"nom": "mélange", "element": [{"type": "toiture_vegetalisee"}, autre]}
        with pytest.raises(etude.EtudeInvalide, match="toiture_vegetalisee"):
            etude._scenarios(fiche, hyp.Parois())
    seule = etude._scenarios({"nom": "seule", "element": [{"type": "toiture_vegetalisee"}]}, hyp.Parois())
    assert isinstance(seule[0].elements[0], tveg.ToitureVegetalisee)


def test_le_toit_frais_lit_la_toiture_face_au_meme_scenario_sans_elle():
    scenarios = [SimpleNamespace(nom="tel quel", elements=[], parois={}),
                 SimpleNamespace(nom="végétalisée", elements=[tveg.ToitureVegetalisee()], parois={})]
    assert toit_frais.change_le_toit(scenarios[1]) and not toit_frais.change_le_toit(scenarios[0])
    assert toit_frais.reference_de(scenarios[1], scenarios) == "tel quel"


def test_le_carbone_de_la_toiture_se_donne():
    rendu = carbone.chiffrer([carbone.Mesure("toiture_vegetalisee", 360.0, "m² de toit")], carbone.Reglages())
    assert rendu["kgco2e"] == 0 and rendu["non_chiffres"][0].startswith("toiture_vegetalisee : le substrat")

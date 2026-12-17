"""La serre accolée : la fiche, les refus, la zone qu'elle ajoute et ce qu'elle écrit pour EnergyPlus. Sans calcul."""

from datetime import datetime
from types import SimpleNamespace

import pytest

pytest.importorskip("honeybee_energy")
from honeybee.model import Model  # noqa: E402
from honeybee.room import Room  # noqa: E402
from honeybee_energy.simulation.parameter import SimulationParameter  # noqa: E402
from ladybug_geometry.geometry3d import Point3D  # noqa: E402

from rayflect import etude, hypotheses as hyp, lumiere, serre as serres  # noqa: E402


def _batiment(niveaux: int = 2):
    """2 niveaux de 10 × 6 × 3 m, une baie au sud et une au nord par niveau."""
    pieces = []
    for n in range(niveaux):
        piece = Room.from_box(f"niveau_{n}", 10, 6, 3, origin=Point3D(0, 0, 3 * n))
        for face in piece.faces:
            if face.type.name == "Wall" and round(face.azimuth) in (0, 180):
                face.apertures_by_ratio_rectangle(0.3, 1.5, 1.0, 2.0)
        pieces.append(piece)
    Room.solve_adjacency(pieces, 0.01)
    modele = Model("essai", rooms=pieces)
    hyp.appliquer(modele, hyp.Hypotheses())
    return modele


def _contexte(niveaux: int = 2):
    rendu = SimpleNamespace(etiquettes={f"niveau_{n}": (n, f"niveau {n}", "entier") for n in range(niveaux)},
                            z_du_sol_m=0.0)
    return {"reglages": SimulationParameter(), "scenario": "essai", "rendu": rendu}


def test_une_fiche_impossible_est_refusee():
    for faux in (dict(orientation="Sud"), dict(profondeur_m=0.1), dict(vitrage="triple"), dict(toit="tuile"),
                 dict(sol="terre"), dict(echange="toujours"), dict(niveaux=(0, 2)), dict(niveaux=()),
                 dict(ouverture_c=5.0),
                 dict(mois_d_ouverture=(0, 5)), dict(mois_d_ouverture=()), dict(toit="opaque", part_opaque_du_toit=0.5),
                 dict(infiltration_vol_h=0.0), dict(part_opaque_du_toit=1.5)):
        with pytest.raises(ValueError):
            serres.Serre(**faux)
    assert serres.Serre(niveaux=(1, 0)).niveaux == (0, 1)


def test_la_serre_est_une_zone_non_chauffee_hors_des_m2_et_les_baies_du_sud_donnent_sur_elle():
    modele, contexte = _batiment(), _contexte()
    aire, fuites = modele.floor_area, modele.rooms[0].properties.energy.infiltration
    debit = fuites.flow_per_exterior_area * modele.rooms[0].exposed_area
    texte = serres.poser(modele, serres.Serre(profondeur_m=2.0), contexte)
    serre = modele.rooms[-1]
    assert serre.identifier == "serre_0" and serre.exclude_floor_area
    assert modele.floor_area == pytest.approx(aire)                 # la serre ne gonfle pas les m²
    assert serre.properties.energy.hvac is None and serre.properties.energy.setpoint is None
    assert serre.volume == pytest.approx(10 * 2 * 3)
    assert contexte["reglages"].shadow_calculation.solar_distribution.startswith(serres.SOLEIL_SUIVI_DEDANS)
    sud = next(f for f in modele.rooms[0].faces if f.type.name == "Wall" and round(f.azimuth) == 180)
    assert sud.boundary_condition.name == "Surface"
    assert all(b.boundary_condition.name == "Surface" for b in sud.apertures)
    # La pièce garde le même débit de fuites, bien que sa façade sud ne soit plus sur le dehors.
    apres = modele.rooms[0].properties.energy.infiltration
    assert apres.flow_per_exterior_area * modele.rooms[0].exposed_area == pytest.approx(debit)
    # Le niveau 1 n'est pas couvert : son sud reste sur le dehors.
    assert next(f for f in modele.rooms[1].faces if round(f.azimuth) == 180 and f.type.name == "Wall"
                ).boundary_condition.name == "Outdoors"
    assert "ZoneCrossMixing" not in texte and "ZoneVentilation" not in texte
    pose = contexte["serres"]["essai"]
    assert pose["pieces"] == ["niveau_0"] and pose["aire_m2"] == 20.0
    idf = modele.to.idf(modele)
    assert "serre_0_dos_0" in idf


def test_l_ete_et_le_prechauffage_s_ecrivent_et_les_ouvrants_couverts_sont_retires():
    modele, contexte = _batiment(), _contexte()
    fiche = serres.Serre(niveaux=(0, 1), ouverture_c=26.0, echange="prechauffage", store_d_ete=True)
    texte = serres.poser(modele, fiche, contexte)
    assert texte.count("ZoneCrossMixing") == 2 and "serre_prechauffage_jusqu_a, , 22" in texte
    assert "ZoneVentilation:WindandStackOpenArea" in texte and ", 26, , 100, , 0," in texte
    baie = contexte["serres"]["essai"]["baies_couvertes"][0]
    nord = "ouvrant_autre"
    fichier = (f"ZoneVentilation:WindandStackOpenArea,\n  ouvrant_{baie},  !- Name\n  niveau_0;  !- Zone\n"
               f"ZoneVentilation:WindandStackOpenArea,\n  {nord},  !- Name\n  niveau_0;  !- Zone\n")
    retouche = serres.retoucher(fichier, fiche, contexte)
    assert f"ouvrant_{baie}" not in retouche and nord in retouche
    # L'ouverture joue toute l'année par défaut, comme un ouvrant à thermostat ; mois_d_ouverture la restreint.
    ouverture = texte.split("serre_ouverture, ,")[1].split(";")[0]
    assert ouverture.count("Through:") == 12 and ouverture.count("24:00, 1") == 12
    restreinte = serres.poser(_batiment(), serres.Serre(ouverture_c=26.0, mois_d_ouverture=[9, 5, 6, 7, 8]), _contexte())
    ouverture = restreinte.split("serre_ouverture, ,")[1].split(";")[0]
    assert ouverture.count("24:00, 1") == 5 and "Through: 10/31, For: AllDays, Until: 24:00, 0" in ouverture
    serre = modele.rooms[-1]
    assert type(serre.faces[0].apertures[0].properties.energy.construction).__name__ == "WindowConstructionShade"


def test_les_refus_disent_pourquoi():
    modele = _batiment()
    for face in modele.rooms[0].faces:
        if round(face.azimuth) == 90 and face.type.name == "Wall":
            from honeybee.boundarycondition import boundary_conditions
            face.boundary_condition = boundary_conditions.adiabatic
    with pytest.raises(ValueError, match="mitoyenne"):
        serres.poser(modele, serres.Serre(orientation="E"), _contexte())
    with pytest.raises(ValueError, match="aucun mur"):
        serres.poser(_batiment(), serres.Serre(niveaux=(5,)), _contexte())
    # Une aile en face, à 1 m de la façade sud : pas la place pour 2 m.
    modele = _batiment(1)
    aile = Room.from_box("aile", 10, 3, 3, origin=Point3D(0, -4, 0))
    modele.add_room(aile)
    with pytest.raises(ValueError, match="pas la place"):
        serres.poser(modele, serres.Serre(profondeur_m=2.0), {**_contexte(1)})


def test_les_autres_elements_sur_la_meme_facade_et_la_maquette_ifc_sont_refuses(tmp_path):
    base = 'usage = "bureau"\n[lieu]\nlatitude = 44.8\nlongitude = -0.6\n[batiment]\nlongueur_m = 10.0\nlargeur_m = 6.0\n' \
           'niveaux = 1\nhauteur_d_etage_m = 3.0\n'
    for autre in ('type = "casquette"\norientations = ["S"]', 'type = "mur_trombe"', 'type = "bso"'):
        fichier = tmp_path / "e.toml"
        fichier.write_text(base + '[[scenario]]\nnom = "x"\n[[scenario.element]]\ntype = "serre"\n'
                           f'[[scenario.element]]\n{autre}\n', encoding="utf-8")
        with pytest.raises(etude.EtudeInvalide, match="serre"):
            etude.lire(fichier)
    fichier.write_text(base + '[[scenario]]\nnom = "x"\n[[scenario.element]]\ntype = "serre"\n'
                       '[[scenario.element]]\ntype = "casquette"\norientations = ["N"]\n'
                       '[[scenario.element]]\ntype = "ouvrants"\n', encoding="utf-8")
    assert len(etude.lire(fichier).scenarios[0].elements) == 3
    fichier.write_text('maquette = "x.ifc"\nusage = "bureau"\n[[scenario]]\nnom = "x"\n[[scenario.element]]\n'
                       'type = "serre"\n', encoding="utf-8")
    with pytest.raises(etude.EtudeInvalide, match="IFC"):
        etude.lire(fichier)


def test_une_piece_derriere_la_serre_garde_sa_lumiere_et_la_serre_n_en_a_pas():
    modele = _batiment(1)
    for face in modele.rooms[0].faces:
        if round(face.azimuth) == 0 and face.type.name == "Wall":
            face.remove_apertures()                     # le jour ne vient plus que du sud, par la serre
    serres.poser(modele, serres.Serre(), _contexte(1))
    assert lumiere.poser_les_capteurs(modele) == ["niveau_0"]


def test_les_temperatures_de_la_serre():
    from datetime import datetime

    instants = [datetime(2017, 1, 1, 1), datetime(2017, 7, 1, 1), datetime(2017, 7, 1, 2)]
    t = serres.temperatures([4.0, 30.0, 40.0], instants)
    assert (t["heures_au_dessus_de_26"], t["heures_au_dessus_de_35"], t["degres_heures_au_dessus_de_26"],
            t["heures_sous_5"], t["moyenne_en_saison_de_chauffe_c"]) == (2, 1, 18, 1, 4.0)


def test_les_heures_ouvertes_en_prechauffant_et_la_serre_trop_chaude_se_disent():
    ouverte = serres.ouverte_en_prechauffant([0.0, 2.0, 3.0, 0.5], [1.0, 4.0, 0.0, 1.0])
    assert ouverte == {"heures": 2, "perdu_dehors_kwh": 2, "cede_aux_pieces_kwh": 5}
    temperature = serres.temperatures([20.0, 41.0, 45.0], [datetime(2017, 1, 1, h) for h in range(3)])
    assert temperature["heures_au_dessus_de_40"] == 2
    lu = {"ouverture_c": None, "temperature": temperature}
    assert any("40 °C pendant 2 h" in ligne and "ouverture_c" in ligne for ligne in serres._alertes(lu))
    assert not serres._alertes({**lu, "ouverture_c": 26.0})
    lignes = serres._alertes({**lu, "ouverture_c": 26.0, "ouverte_en_prechauffant": ouverte})
    assert len(lignes) == 1 and "pendant qu'elle préchauffe les pièces 2 h" in lignes[0]


def test_la_serre_se_pose_apres_les_autres_elements_et_ne_recoit_pas_le_toit_vegetalise():
    from rayflect import protections_solaires as ps, toiture_vegetalisee as tveg

    serre, sedums, toit = serres.Serre(), tveg.ToitureVegetalisee(), ps.Toit(0.3)
    assert etude.dans_l_ordre_de_pose([serre, sedums, toit]) == [sedums, toit, serre]

    modele, contexte = _batiment(), _contexte()
    for pose in etude.dans_l_ordre_de_pose([serre, sedums]):
        if pose is serre:
            serres.poser(modele, serre, contexte)
        else:
            tveg.poser(modele, sedums)
    toits = {f.identifier: f.properties.energy.construction.identifier for f in ps.toits(modele)}
    assert any(nom.startswith(serres.PREFIXE) for nom in toits)
    for nom, construction in toits.items():
        assert construction.endswith("_vegetalisee") != nom.startswith(serres.PREFIXE)

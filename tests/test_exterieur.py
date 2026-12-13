"""Le sol sous le plancher, le vent sur les parois, la teinte des parois, l'air neuf hors occupation et le
fichier météo donné : ce que ces réglages lisent, ce qu'ils refusent, ce qu'ils écrivent."""

from types import SimpleNamespace

import pytest

from rayflect import etude, exterieur, hypotheses as hyp


def _meteo(par_mois):
    heures = []
    for valeur, jours in zip(par_mois, exterieur.JOURS_PAR_MOIS):
        heures += [float(valeur)] * (24 * jours)
    return SimpleNamespace(dry_bulb_temperature=SimpleNamespace(values=heures),
                           wind_speed=SimpleNamespace(values=[3.0] * 8760))


AIR = [5, 7, 10, 12, 16, 20, 23, 22, 19, 14, 9, 6]


def test_sans_reglage_le_sol_est_a_18_degres_et_le_dit():
    sol = exterieur.sol(_meteo(AIR))
    assert sol.temperatures_c == (18.0,) * 12 and "par défaut d'EnergyPlus" in sol.origine and sol.a_demander is None
    assert exterieur.texte_du_sol(sol).count("18.0") == 12
    assert "Site:GroundTemperature:BuildingSurface" in exterieur.texte_du_sol(sol)


def test_le_sol_se_donne_mois_par_mois_ou_par_une_constante():
    donne = exterieur.sol(_meteo(AIR), temperatures_c=[10, 10, 11, 13, 15, 17, 18, 18, 17, 15, 12, 11])
    assert donne.temperatures_c[0] == 10.0 and donne.temperatures_c[6] == 18.0 and "mois par mois" in donne.origine
    assert exterieur.sol(_meteo(AIR), loi="constante", temperature_c=15).temperatures_c == (15.0,) * 12


def test_le_sol_amorti_suit_l_air_avec_un_mois_de_retard_et_moins_d_ampleur():
    sol = exterieur.sol(_meteo(AIR), loi="air_amorti")
    assert max(sol.temperatures_c) - min(sol.temperatures_c) == pytest.approx(0.4 * (23 - 5), abs=0.11)
    assert sol.temperatures_c.index(max(sol.temperatures_c)) == AIR.index(23) + 1       # août, un mois après juillet
    assert sum(sol.temperatures_c) / 12 == pytest.approx(sum(a * j for a, j in zip(AIR, exterieur.JOURS_PAR_MOIS)) / 365,
                                                         abs=0.3)


@pytest.mark.parametrize("reglage, attendu", [
    (dict(temperatures_c=[10] * 11), "12 températures"),
    (dict(temperatures_c=[10] * 12, loi="constante"), "pas les 2"),
    (dict(loi="iso"), "n'est pas dans"),
    (dict(loi="air_amorti", temperature_c=12), "ne vaut qu'avec"),
    (dict(loi="constante", temperature_c=80), "n'est pas une température de sol"),
])
def test_un_sol_mal_regle_est_refuse_avec_la_raison(reglage, attendu):
    with pytest.raises(ValueError, match=attendu):
        exterieur.sol(_meteo(AIR), **reglage)


def test_le_vent_a_10_m_en_terrain_degage_est_celui_de_la_station_et_il_est_plus_faible_en_ville():
    assert exterieur.vent_a_la_hauteur(5.0, 10.0, "Country") == pytest.approx(5.0)
    assert exterieur.vent_a_la_hauteur(5.0, 10.0, "City") < exterieur.vent_a_la_hauteur(5.0, 10.0, "Suburbs") < 5.0
    assert exterieur.vent_a_la_hauteur(5.0, 20.0, "City") > exterieur.vent_a_la_hauteur(5.0, 10.0, "City")
    # Ville : 5 × (270 / 10)^0,14 × (10 / 460)^0,33
    assert exterieur.vent_a_la_hauteur(5.0, 10.0, "City") == pytest.approx(5.0 * 27.0 ** 0.14 * (10.0 / 460.0) ** 0.33)
    assert exterieur.echange_iso_6946(0.0) == 4.0 and exterieur.echange_iso_6946(2.5) == 14.0


def test_la_convection_iso_ecrit_un_planning_par_famille_de_parois(tmp_path):
    pytest.importorskip("honeybee")
    from honeybee.model import Model
    from honeybee.room import Room

    modele = Model("m", rooms=[Room.from_box("salle", 8, 6, 12)])
    texte = exterieur.texte_de_la_convection(modele, _meteo(AIR), tmp_path)
    assert texte.count("SurfaceProperty:ConvectionCoefficients:MultipleSurface") == 3
    # Les plannings : le nom du fichier seul (un chemin complet à accent n'est pas trouvé), et « No » à « Adjust Schedule
    # for Daylight Savings » : lus à l'heure normale de la météo, que l'heure d'été d'une étude à l'heure légale ne décale pas.
    for colonne in (1, 2):
        assert f"echange_exterieur.csv, {colonne}, 1, 8760, Comma, No, 60, No;" in texte
    assert str(tmp_path) not in texte
    for famille in ("AllExteriorWalls", "AllExteriorWindows", "AllExteriorRoofs"):
        assert f"{famille}, Outside, Schedule, , " in texte
    lignes = (tmp_path / "echange_exterieur.csv").read_text(encoding="utf-8").splitlines()
    assert len(lignes) == 8761
    murs, toit = (float(v) for v in lignes[1].split(","))
    assert murs == pytest.approx(4 + 4 * exterieur.vent_a_la_hauteur(3.0, 6.0), abs=0.001)
    assert toit == pytest.approx(4 + 4 * exterieur.vent_a_la_hauteur(3.0, 12.0), abs=0.001) and toit > murs
    with pytest.raises(ValueError, match="terrain inconnu"):
        exterieur.texte_de_la_convection(modele, _meteo(AIR), tmp_path, terrain="Montagne")


def test_la_teinte_des_murs_et_du_toit_se_donne_et_se_lit_dans_les_hypotheses():
    pytest.importorskip("honeybee_energy")
    from honeybee.model import Model
    from honeybee.room import Room

    modele = Model("m", rooms=[Room.from_box("salle", 8, 6, 3)])
    choix = hyp.Hypotheses(parois=hyp.Parois(absorption_des_murs=0.65, absorption_du_toit=0.78))
    hyp.appliquer(modele, choix)
    faces = {f.type.name: f for f in modele.rooms[0].faces}
    assert faces["Wall"].properties.energy.construction.materials[0].solar_absorptance == 0.65
    assert faces["RoofCeiling"].properties.energy.construction.materials[0].solar_absorptance == 0.78
    lignes = choix.justification()
    assert "absorption solaire des murs : 0.65, donnée" in lignes and "absorption solaire du toit : 0.78, donnée" in lignes
    assert "absorption solaire des murs : 0.7, teinte moyenne [H]" in hyp.Hypotheses().justification()
    with pytest.raises(ValueError, match="absorption_du_toit"):
        hyp.Parois(absorption_du_toit=1.4)


def test_une_absorption_solaire_de_0_est_acceptee_et_ni_negative_ni_au_dessus_de_1():
    from honeybee.model import Model
    from honeybee.room import Room

    assert hyp.Parois(absorption_du_toit=0.0).absorption_du_toit == 0.0
    assert hyp.Parois(absorption_des_murs=1.0).absorption_des_murs == 1.0
    for valeur in (-0.1, 1.01):
        with pytest.raises(ValueError, match="absorption_des_murs"):
            hyp.Parois(absorption_des_murs=valeur)
    modele = Model("m", rooms=[Room.from_box("salle", 8, 6, 3)])
    hyp.appliquer(modele, hyp.Hypotheses(parois=hyp.Parois(absorption_du_toit=0.0)))
    toit = {f.type.name: f for f in modele.rooms[0].faces}["RoofCeiling"]
    assert toit.properties.energy.construction.materials[0].solar_absorptance == 0.0
    assert "absorption solaire du toit : 0, donnée" in hyp.Hypotheses(parois=hyp.Parois(absorption_du_toit=0.0)).justification()


def test_l_air_neuf_peut_demarrer_avant_l_occupation_et_ne_pas_se_couper():
    pytest.importorskip("honeybee_energy")
    from honeybee.model import Model
    from honeybee.room import Room

    coupe = Model("a", rooms=[Room.from_box("salle", 8, 6, 3)])
    hyp.appliquer(coupe, hyp.Hypotheses("bureau"))
    assert sorted(set(coupe.rooms[0].properties.energy.ventilation.schedule.values())) == [0.0, 1.0]
    regle = hyp.Hypotheses("bureau", reglages_d_usage=(
        ("air_neuf_avance_h", 2), ("air_neuf_maintien_h", 1), ("air_neuf_m3_h_m2", 2.0), ("air_neuf_reduit_m3_h_m2", 0.5)))
    modele = Model("b", rooms=[Room.from_box("salle2", 8, 6, 3)])
    hyp.appliquer(modele, regle)
    planning = modele.rooms[0].properties.energy.ventilation.schedule
    lundi = planning.values()[24:48]                       # l'année de calcul commence un dimanche
    assert lundi[5] == 0.25 and lundi[6] == 1.0 and lundi[18] == 1.0 and lundi[19] == 0.25
    assert set(planning.values()[:24]) == {0.25}           # le dimanche : le débit réduit
    assert list(planning.winter_designday_schedule.values) == [1.0]
    assert any("0.50 m³/h par m² le reste du temps, mis en marche 2 h avant" in ligne for ligne in regle.justification())
    assert any("coupé hors occupation" in ligne for ligne in hyp.Hypotheses("bureau").justification())
    with pytest.raises(ValueError, match="dépasse le débit en occupation"):
        hyp.usage_regle("bureau", {"air_neuf_reduit_m3_h_m2": 9.0})


def _ecrire(tmp_path, texte):
    fichier = tmp_path / "etude.toml"
    fichier.write_text(texte, encoding="utf-8")
    return fichier


def test_le_fichier_d_etude_lit_le_sol_la_convection_et_la_meteo_donnee(tmp_path):
    lue = etude.lire(_ecrire(tmp_path, '''maquette = "a.ifc"
convection_exterieure = "iso_6946"
[sol]
loi = "air_amorti"
[lieu]
meteo = "donnees/bordeaux_2019.epw"
[parois]
absorption_des_murs = 0.65
'''))
    assert lue.convection_exterieure == "iso_6946" and lue.sol == {"loi": "air_amorti"} and lue.terrain is None
    assert etude.lire(_ecrire(tmp_path, 'maquette = "a.ifc"\nterrain = "Country"\n')).terrain == "Country"
    assert lue.meteo == (tmp_path / "donnees" / "bordeaux_2019.epw").resolve()
    assert lue.parois.absorption_des_murs == 0.65
    simple = etude.lire(_ecrire(tmp_path, 'maquette = "a.ifc"\n'))
    assert simple.meteo is None and simple.sol == {} and simple.convection_exterieure == "energyplus"


@pytest.mark.parametrize("texte, attendu", [
    ('convection_exterieure = "doe2"\n', "convection_exterieure"),
    ('terrain = "Montagne"\n', "terrain"),
    ('[sol]\nprofondeur_m = 2\n', r"\[sol\] : clés inconnues : profondeur_m"),
])
def test_un_reglage_du_dehors_mal_ecrit_est_refuse_avec_la_raison(tmp_path, texte, attendu):
    with pytest.raises(etude.EtudeInvalide, match=attendu):
        etude.lire(_ecrire(tmp_path, 'maquette = "a.ifc"\n' + texte))


def test_l_albedo_du_sol_se_lit_dans_lieu_et_se_refuse_hors_de_0_a_1(tmp_path):
    assert etude.lire(_ecrire(tmp_path, 'maquette = "a.ifc"\n')).albedo_du_sol is None
    assert etude.lire(_ecrire(tmp_path, 'maquette = "a.ifc"\n[lieu]\nalbedo_du_sol = 0.15\n')).albedo_du_sol == 0.15
    assert etude.lire(_ecrire(tmp_path, 'maquette = "a.ifc"\n[lieu]\nalbedo_du_sol = 0\n')).albedo_du_sol == 0
    for valeur in ("1.2", "-0.1", "true", '"clair"'):
        with pytest.raises(etude.EtudeInvalide, match=r"\[lieu\] : albedo_du_sol"):
            etude.lire(_ecrire(tmp_path, f'maquette = "a.ifc"\n[lieu]\nalbedo_du_sol = {valeur}\n'))


def test_l_albedo_du_sol_absent_n_ecrit_rien_et_donne_ecrit_12_valeurs():
    assert exterieur.texte_de_l_albedo(None) == ""
    texte = exterieur.texte_de_l_albedo(0.15)
    assert texte.count("Site:GroundReflectance") == 1 and texte.count("0.15") == 12 and texte.rstrip().endswith("0.15;")


def test_l_albedo_du_sol_est_dit_avec_son_origine():
    defaut = exterieur.dire_l_albedo(None)
    assert defaut.startswith("albédo du sol : 0,2, valeur par défaut d'EnergyPlus [H") and "NREL" in defaut
    assert exterieur.dire_l_albedo(0.15) == "albédo du sol : 0,15, donné"


# --- Un local à température donnée sous le plancher bas (ticket 23) ---------------------------------------------------
CAVE_C = [5, 5, 7, 9, 12, 15, 17, 17, 15, 12, 8, 6]


def _fichier_horaire(dossier, valeurs, colonne="temperature_c"):
    fichier = dossier / "cave.csv"
    fichier.write_text(f"heure;{colonne}\n" + "".join(f"{k};{str(v).replace('.', ',')}\n" for k, v in enumerate(valeurs)),
                       encoding="utf-8")
    return fichier


def test_le_local_se_donne_par_une_constante_12_mois_ou_8760_heures(tmp_path):
    constant = exterieur.local_sous_le_plancher("cave", temperature_c=12)
    assert constant.temperatures_c == (12.0,) and constant.loi == "constante" and constant.resistance_m2k_w == 0.04
    mensuel = exterieur.local_sous_le_plancher("vide sanitaire", temperatures_c=CAVE_C, resistance_superficielle_m2k_w=0.17)
    assert mensuel.loi == "mensuelle" and mensuel.temperatures_c[6] == 17.0 and mensuel.resistance_m2k_w == 0.17
    assert "0,17 m².K/W, donnée" in exterieur.dire_le_local(mensuel)
    lu = exterieur.local_sous_le_plancher("cave", fichier=_fichier_horaire(tmp_path, [16.8] * 8759 + [19.8]),
                                          colonne="temperature_c")
    assert lu.loi == "horaire" and len(lu.temperatures_c) == 8760 and lu.temperatures_c[-1] == 19.8
    assert "lue heure par heure dans cave.csv, colonne « temperature_c »" in lu.origine
    dit = exterieur.dire_le_local(lu)
    assert dit.startswith("sous le plancher bas : cave, local à température donnée, de 16,8 à 19,8 °C") and "[D" in dit
    assert exterieur.local_sous_le_plancher(temperatures_c=[10.0] * 8760).loi == "horaire"


@pytest.mark.parametrize("reglage, attendu", [
    (dict(), "d'une seule façon"),
    (dict(temperature_c=12, temperatures_c=CAVE_C), "ici : temperature_c, temperatures_c"),
    (dict(temperatures_c=CAVE_C[:11]), "12 températures"),
    (dict(temperature_c=80), "n'est pas une température de local"),
    (dict(temperature_c=True), "n'est pas une température de local"),
    (dict(temperatures_c=CAVE_C[:11] + ["douze"]), "n'est pas une température de local"),
    (dict(fichier="cave.csv"), "fichier et colonne vont ensemble"),
    (dict(temperature_c=12, colonne="t"), "fichier et colonne vont ensemble"),
    (dict(temperature_c=12, resistance_superficielle_m2k_w=0), "resistance_superficielle_m2k_w"),
    (dict(temperature_c=12, nom=""), "nom"),
])
def test_un_local_mal_donne_est_refuse_avec_la_raison(reglage, attendu):
    with pytest.raises(ValueError, match=attendu):
        exterieur.local_sous_le_plancher(**reglage)


def test_un_fichier_de_local_incomplet_ou_sans_la_colonne_est_refuse(tmp_path):
    with pytest.raises(ValueError, match="8759 heures"):
        exterieur.local_sous_le_plancher(fichier=_fichier_horaire(tmp_path, [15.0] * 8759), colonne="temperature_c")
    with pytest.raises(ValueError, match="pas de colonne « t_cave »"):
        exterieur.local_sous_le_plancher(fichier=_fichier_horaire(tmp_path, [15.0] * 8760), colonne="t_cave")
    with pytest.raises(ValueError, match="fichier illisible"):
        exterieur.local_sous_le_plancher(fichier=tmp_path / "absent.csv", colonne="t")


def _modele_sur_le_sol():
    from honeybee.model import Model
    from honeybee.room import Room

    modele = Model("m", rooms=[Room.from_box("salle", 8, 6, 3)])
    hyp.appliquer(modele, hyp.Hypotheses())
    return modele


def test_le_plancher_passe_du_sol_au_local_sans_changer_de_paroi():
    pytest.importorskip("honeybee_energy")
    from rayflect import ponts_thermiques as ponts

    modele = _modele_sur_le_sol()
    assert ponts.lineaires(modele)["salle"]["plancher_bas_sur_le_sol"] == pytest.approx(28.0)
    plancher = next(f for f in modele.faces if f.type.name == "Floor")
    avant = plancher.properties.energy.construction.identifier
    assert exterieur.poser_le_local(modele) == [plancher.identifier] == exterieur.faces_sur_le_local(modele)
    assert plancher.boundary_condition.name == "OtherSideTemperature"
    assert plancher.properties.energy.construction.identifier == avant == "plancher"
    # Le pied des murs n'est plus « sur le sol » : la liaison plancher bas / mur d'un local (3CL, rayflect.ponts_thermiques).
    compte = ponts.lineaires(modele)["salle"]
    assert compte["plancher_bas_sur_le_sol"] == 0 and compte["plancher_bas_autre"] == pytest.approx(28.0)
    assert exterieur.poser_le_local(modele) == []           # plus rien sur le sol


def test_le_texte_du_local_remplace_l_objet_de_honeybee_et_ajoute_le_planning(tmp_path):
    pytest.importorskip("honeybee_energy")
    modele = _modele_sur_le_sol()
    faces = exterieur.poser_le_local(modele)
    texte = modele.to.idf(modele)
    constant = exterieur.texte_du_local(texte, exterieur.local_sous_le_plancher(temperature_c=12), tmp_path, faces)
    assert f"{faces[0]}_OtherTemp, 25, 12, 1, 0, 0, 0, 0, ;" in constant and "Schedule" not in constant[len(texte) - 50:]
    mensuel = exterieur.texte_du_local(texte, exterieur.local_sous_le_plancher(temperatures_c=CAVE_C), tmp_path, faces)
    assert f"{faces[0]}_OtherTemp, 25, 0, 1, 0, 0, 0, 0, local_sous_le_plancher;" in mensuel
    assert mensuel.count("Through: ") == 12 and "Through: 12/31, For: AllDays, Until: 24:00, 6.00;" in mensuel
    horaire = exterieur.texte_du_local(texte, exterieur.local_sous_le_plancher(
        temperatures_c=[15.5] * 8760, resistance_superficielle_m2k_w=0.1), tmp_path, faces)
    # Le nom du fichier seul, lu à l'heure normale (« No » : ni décalé à l'heure d'été), comme rayflect.apports.
    assert "local_sous_le_plancher.csv, 1, 1, 8760, Comma, No, 60, No;" in horaire and str(tmp_path) not in horaire
    assert f"{faces[0]}_OtherTemp, 10, 0, 1" in horaire
    lignes = (tmp_path / "local_sous_le_plancher.csv").read_text(encoding="utf-8").splitlines()
    assert lignes[0] == "temperature_c" and len(lignes) == 8761 and lignes[1] == "15.5"
    for t in (constant, mensuel, horaire):
        assert t.count("SurfaceProperty:OtherSideCoefficients,") == 1
    with pytest.raises(ValueError, match="n'a pas son objet"):
        exterieur.texte_du_local(texte, exterieur.local_sous_le_plancher(temperature_c=12), tmp_path, ["autre_plancher"])
    with pytest.raises(ValueError, match="aucun plancher"):
        exterieur.texte_du_local(texte, exterieur.local_sous_le_plancher(temperature_c=12), tmp_path, [])


def test_un_modele_construit_a_la_main_sur_une_cave_prend_la_temperature_mesuree(tmp_path):
    """Le chemin de verification/maisons_jumelles_phases.py : une face posée sur OtherSideTemperature par le script,
    puis texte_du_local à la place de son expression régulière."""
    pytest.importorskip("honeybee_energy")
    from honeybee.model import Model
    from honeybee.room import Room
    from honeybee_energy.boundarycondition import OtherSideTemperature

    piece = Room.from_box("rdc", 8, 6, 3)
    plancher = next(f for f in piece.faces if f.type.name == "Floor")
    plancher.boundary_condition = OtherSideTemperature(18.0, 1.0 / 0.04)
    modele = Model("maison", rooms=[piece])
    cave = exterieur.local_sous_le_plancher("cave", temperatures_c=[16.8 + k % 3 for k in range(8760)],
                                            resistance_superficielle_m2k_w=0.04)
    texte = exterieur.texte_du_local(modele.to.idf(modele), cave, tmp_path, [plancher.identifier])
    assert f"{plancher.identifier}_OtherTemp, 25, 0, 1, 0, 0, 0, 0, local_sous_le_plancher;" in texte
    assert (tmp_path / "local_sous_le_plancher.csv").read_text(encoding="utf-8").splitlines()[1:4] == ["16.8", "17.8", "18.8"]


def test_le_fichier_d_etude_lit_le_local_et_refuse_ce_qui_ne_va_pas(tmp_path):
    lue = etude.lire(_ecrire(tmp_path, 'maquette = "a.ifc"\n[local_sous_le_plancher]\nnom = "cave"\n'
                                       'fichier = "mesures/cave.csv"\ncolonne = "temperature_c"\n'))
    assert lue.local_sous_le_plancher == {"nom": "cave", "fichier": str((tmp_path / "mesures" / "cave.csv").resolve()),
                                          "colonne": "temperature_c"}
    assert etude.lire(_ecrire(tmp_path, 'maquette = "a.ifc"\n')).local_sous_le_plancher == {}
    with pytest.raises(etude.EtudeInvalide, match=r"\[local_sous_le_plancher\] : clés inconnues : b\. Connues : nom, "):
        etude.lire(_ecrire(tmp_path, 'maquette = "a.ifc"\n[local_sous_le_plancher]\nb = 0.4\n'))
    with pytest.raises(etude.EtudeInvalide, match=r"\[sol\] et \[local_sous_le_plancher\] ensemble"):
        etude.lire(_ecrire(tmp_path, 'maquette = "a.ifc"\n[sol]\nloi = "constante"\n'
                                     '[local_sous_le_plancher]\ntemperature_c = 12\n'))
    with pytest.raises(etude.EtudeInvalide, match="une table"):
        etude.lire(_ecrire(tmp_path, 'maquette = "a.ifc"\nlocal_sous_le_plancher = 12\n'))

"""Le ventilateur de plafond, sans EnergyPlus : les paliers de la source, son domaine, la part couverte, la plage."""

import pytest

from rayflect import confort, etude, horloge as horloges, ventilateur_de_plafond as v

V = v.VentilateurDePlafond


@pytest.mark.parametrize("vitesse, ecart", [(0.59, 0.0), (0.6, 1.2), (0.89, 1.2), (0.9, 1.8), (1.19, 1.8), (1.2, 2.2),
                                            (2.0, 2.2)])
def test_les_paliers_de_la_norme_sans_interpolation_ni_extrapolation(vitesse, ecart):
    assert v.relevement_k(vitesse) == ecart


@pytest.mark.parametrize("cles, mot", [({"puissance_w": 40, "vitesse_d_air_m_s": 0.5}, "vitesse"),
                                       ({"puissance_w": 40, "vitesse_d_air_m_s": 2.5}, "vitesse"),
                                       ({"puissance_w": 0}, "puissance_w"),
                                       ({"puissance_w": 40, "manoeuvre": "occupants"}, "occupants"),
                                       ({"puissance_w": 40, "part_couverte": 0}, "part_couverte"),
                                       ({"puissance_w": 40, "nombre": 0}, "nombre"),
                                       ({"puissance_w": 40, "heures": [8, 8]}, "heures"),
                                       ({"puissance_w": 40, "temperature_de_marche_c": 40}, "temperature")])
def test_les_reglages_hors_domaine_sont_refuses(cles, mot):
    with pytest.raises(ValueError, match=mot):
        V(**cles)


def test_la_vitesse_par_defaut_est_le_premier_palier():
    pose = V(puissance_w=40)
    assert pose.vitesse_d_air_m_s == 0.6 and v.relevement_k(pose.vitesse_d_air_m_s) == 1.2
    assert pose.temperature_de_marche_c == 25.0 and pose.manoeuvre == "automatique"


def test_un_appareil_par_15_m2_et_la_part_bornee_par_le_nombre_donne():
    assert v.nombre_et_part(V(puissance_w=40), 60.0) == (4, 1.0)
    assert v.nombre_et_part(V(puissance_w=40), 61.0)[0] == 5
    assert v.nombre_et_part(V(puissance_w=40, part_couverte=0.5), 60.0) == (2, 0.5)
    nombre, part = v.nombre_et_part(V(puissance_w=40, nombre=2), 60.0)
    assert nombre == 2 and part == pytest.approx(0.5)


def test_le_seuil_n_est_releve_qu_aux_heures_de_marche_dans_le_domaine():
    seuils = [27.0, 27.0, 27.0, 27.0, None, 26.0]
    marche = [1.0, 0.5, 1.0, 1.0, 1.0, 0.0]
    operative = [28.0, 28.0, 24.9, 30.0, 30.0, 30.0]
    air = [28.0, 28.0, 24.9, 35.5, 30.0, 30.0]
    assert v.seuils_releves(seuils, marche, operative, air, 0.9) == [28.8, 27.9, 27.0, 27.0, None, 26.0]


def test_la_temperature_operative_n_est_pas_touchee_et_le_dh_baisse():
    operative = [29.0] * 10
    seuils = [27.0] * 10
    occupe = [True] * 10
    sans = confort.indicateurs(operative, seuils, occupe, False)
    releves = v.seuils_releves(seuils, [1.0] * 10, operative, operative, 0.6)
    avec = confort.indicateurs(operative, releves, occupe, False)
    assert operative == [29.0] * 10
    assert sans["dh"] == 20 and avec["dh"] == 8
    assert v.melanger(avec, sans, 0.5)["dh"] == 14
    assert v.melanger(avec, sans, 1.0) == avec


def test_la_plage_est_l_occupation_et_les_heures_donnees():
    horloge = horloges.Horloge()
    occupe = [True] * horloges.HEURES_DE_L_ANNEE
    toute = v.plage(V(puissance_w=40), occupe, horloge)
    assert sum(toute) == horloges.HEURES_DE_L_ANNEE
    apres_midi = v.plage(V(puissance_w=40, heures=(14, 18), mois=(6, 8)), occupe, horloge)
    assert sum(apres_midi) == 4 * (30 + 31 + 31)
    assert sum(v.plage(V(puissance_w=40), [False] * horloges.HEURES_DE_L_ANNEE, horloge)) == 0


def test_l_electricite_est_la_marche_fois_la_puissance():
    assert v.electricite_horaire({"A": [1.0, 0.5], "B": [0.0, 1.0]}, {"A": 100.0, "B": 40.0}) == [0.1, 0.09]


def test_le_type_se_lit_dans_un_fichier_d_etude(tmp_path):
    fichier = tmp_path / "etude.toml"
    fichier.write_text('''usage = "bureau"
[batiment]
longueur_m = 10.0
largeur_m = 8.0
niveaux = 1
hauteur_d_etage_m = 3.0
vitrage_m2 = { S = 8.0 }
[[scenario]]
nom = "tel quel"
[[scenario]]
nom = "ventilateurs"
[[scenario.element]]
type = "ventilateur_de_plafond"
puissance_w = 40
vitesse_d_air_m_s = 0.9
heures = [8, 19]
''', encoding="utf-8")
    lue = etude.lire(fichier)
    pose = lue.scenarios[1].elements[0]
    assert isinstance(pose, V) and pose.vitesse_d_air_m_s == 0.9 and tuple(pose.heures) == (8, 19)


def test_le_texte_d_energyplus_ne_marche_que_dans_le_domaine(tmp_path):
    texte = v._texte_ems(V(puissance_w=40, temperature_de_marche_c=26), ["SALLE"])
    assert "rfv_top_1 >= 26" in texte and "rfv_air_1 <= 35" in texte and "rfv_plage > 0.5" in texte
    assert "Zone Operative Temperature" in texte and "vplafond_marche_1, Schedule Value, Hourly" in texte


def test_le_compte_rendu_ne_dit_jamais_que_la_piece_refroidit():
    du = {"pose": V(puissance_w=40), "nombre": 4, "part": 1.0, "watts": {"A": 160.0}}
    dits = " ".join(v.dire(du, 120.0, 300, climatisation=True, habitation=True))
    assert "ne refroidit pas l'air" in dits and "n'évite aucun froid" in dits and "[H" in dits
    assert "baisse la température" not in dits

"""Ce que font les occupants : l'assiduité des ouvrants et les appareils décrits en quelques clés. Sans calcul."""

import re
from types import SimpleNamespace

import pytest

pytest.importorskip("honeybee_energy")
from honeybee.model import Model  # noqa: E402
from honeybee.room import Room  # noqa: E402
from ladybug_geometry.geometry3d import Point3D  # noqa: E402

from rayflect import aeration, apports, appareils, etude, horloge as horloges, hypotheses as hyp  # noqa: E402
from rayflect.config import calendrier  # noqa: E402

USAGE = hyp.Hypotheses().l_usage()
PARIS = horloges.Horloge("legale", "Europe/Paris", horloges.jours_d_ete("Europe/Paris"),
                         tuple(sorted(calendrier.jours_feries(horloges.ANNEE_DE_CONVENTION))))


@pytest.fixture()
def plateau():
    """Une pièce de 8 m sur 6, des baies au nord et au sud."""
    piece = Room.from_box("plateau", 8, 6, 3)
    piece.faces[1].apertures_by_ratio(0.4)
    piece.faces[3].apertures_by_ratio(0.4)
    modele = Model("essai", rooms=[piece])
    hyp.appliquer(modele, hyp.Hypotheses())
    return modele


# --- A. L'assiduité des ouvrants ---

@pytest.mark.parametrize("part, sur, attendu", [(0.5, 365, 183), (2 / 7, 365, 104), (1.0, 365, 365), (0.0, 365, 0),
                                                (0.25, 8, 2)])
def test_le_nombre_d_unites_ouvertes_est_l_arrondi_de_la_part(part, sur, attendu):
    assert sum(aeration.retenue(n, part) for n in range(sur)) == attendu


def test_les_jours_ouverts_sont_bien_repartis():
    assert [aeration.retenue(n, 0.5) for n in range(6)] == [True, False] * 3
    deux_sur_sept = [n for n in range(70) if aeration.retenue(n, 2 / 7)]
    ecarts = {b - a for a, b in zip(deux_sur_sept, deux_sur_sept[1:])}
    assert ecarts <= {3, 4}                                 # jamais 2 jours de suite, jamais une semaine sans
    assert all(sum(aeration.retenue(n, 2 / 7) for n in range(s, s + 7)) == 2 for s in range(0, 63, 7))


def test_une_nuit_qui_passe_minuit_est_une_seule_unite():
    valeurs, ouvertes, toutes = aeration.ouvertures(aeration.Ouvrants(heures=(22, 6), assiduite=0.5), USAGE)
    assert (ouvertes, toutes) == (183, 366)                 # la nuit du 31 décembre 2016 au 1er janvier compte
    for jour in range(364):
        soir = valeurs[24 * jour + 22: 24 * jour + 24]
        matin = valeurs[24 * (jour + 1): 24 * (jour + 1) + 6]
        assert len(set(soir + matin)) == 1                  # le soir et le matin d'une même nuit vont ensemble
        assert valeurs[24 * jour + 12] == 0                 # jamais en journée
    nuits = [valeurs[24 * jour + 22] for jour in range(365)]
    assert all(a != b for a, b in zip(nuits, nuits[1:]))     # 1 nuit sur 2, en alternance
    assert valeurs[:6] == [1] * 6                           # la première unité est ouverte


def test_les_heures_sont_celles_des_occupants():
    valeurs, _o, _t = aeration.ouvertures(aeration.Ouvrants(heures=(22, 6)), USAGE, PARIS)
    juillet = 24 * 190                                      # le 10 juillet, à l'heure d'été
    assert valeurs[juillet + 21] == 1 and valeurs[juillet + 20] == 0       # 22 h légales = 21 h normales
    assert valeurs[juillet + 24 + 4] == 1 and valeurs[juillet + 24 + 5] == 0
    janvier = 24 * 10
    assert valeurs[janvier + 22] == 1 and valeurs[janvier + 21] == 0


def test_aux_heures_d_occupation_seuls_les_jours_occupes_comptent():
    occupe = horloges.occupees(USAGE, PARIS)
    valeurs, ouvertes, toutes = aeration.ouvertures(aeration.Ouvrants(assiduite=0.5), USAGE, PARIS)
    assert toutes == sum(occupe) // 10 == 251
    assert ouvertes == 126 and sum(valeurs) == 1260
    assert all(o for v, o in zip(valeurs, occupe) if v)


def test_sans_assiduite_rien_ne_change(plateau):
    """La clé absente ou à 1 : le même planning qu'avant, le même texte au caractère près."""
    pour = Model.from_dict(plateau.to_dict())
    texte_sans, dit_sans = aeration.poser(plateau, aeration.Ouvrants(heures=(22, 6)), USAGE)
    texte_un, dit_un = aeration.poser(pour, aeration.Ouvrants(heures=(22, 6), assiduite=1), USAGE, PARIS)
    assert texte_sans == texte_un and dit_sans == dit_un
    assert pour.rooms[0].properties.energy.window_vent_control.schedule.identifier == "ouvrants_aux_heures"


def test_une_assiduite_ecrit_son_planning_et_le_dit(plateau, tmp_path):
    texte, dit = aeration.poser(plateau, aeration.Ouvrants(heures=(22, 6), assiduite=0.5), USAGE, PARIS, tmp_path)
    # Le planning est écrit à part, nommé sans son chemin (un chemin accentué n'est pas trouvé par EnergyPlus -x).
    assert plateau.rooms[0].properties.energy.window_vent_control is None
    assert "Schedule:File,\n  ouvrants_assidus, ouvrants_assidus_part, ouvrants_assidus.csv, 1, 1, 8760" in texte
    assert texte.count("ouvrants_assidus,  !- Opening Area Fraction Schedule Name") == len(plateau.apertures)
    lu = (tmp_path / "ouvrants_assidus.csv").read_text(encoding="utf-8").splitlines()
    attendu = PARIS.pour_energyplus(aeration.ouvertures(aeration.Ouvrants(heures=(22, 6), assiduite=0.5), USAGE,
                                                        PARIS)[0])
    assert lu[0] == "ouvert" and [int(v) for v in lu[1:]] == attendu
    assert any("183 nuits sur 366" in d and "1 nuit sur 2 en moyenne" in d for d in dit)
    _t, dit = aeration.poser(plateau, aeration.Ouvrants(heures=(22, 6), assiduite=0), USAGE, PARIS, tmp_path)
    assert any("jamais ouvertes" in d for d in dit)
    with pytest.raises(ValueError, match="dossier du calcul"):
        aeration.poser(plateau, aeration.Ouvrants(assiduite=0.5), USAGE, PARIS)


def test_une_assiduite_impossible_est_refusee():
    for faux in (1.5, -0.1, True, "moitié"):
        with pytest.raises(ValueError):
            aeration.Ouvrants(assiduite=faux)
    assert etude.element({"type": "ouvrants", "heures": [22, 6], "assiduite": 0.5}).assiduite == 0.5


# --- B. L'appareil ---

def test_un_appareil_marche_aux_heures_jours_et_mois_dits():
    assert sum(appareils.marche(appareils.Appareil(2500, (19, 20)))) == 365
    assert appareils.kwh_par_an(appareils.Appareil(2500, (19, 20))) == pytest.approx(912.5)
    assert sum(appareils.marche(appareils.Appareil(100, (19, 20), mois=(6, 8)))) == 30 + 31 + 31
    assert sum(appareils.marche(appareils.Appareil(100, (19, 20), mois=(11, 2)))) == 30 + 31 + 31 + 28
    # 2017 commence un dimanche : 53 dimanches et 52 samedis, 260 jours de lundi à vendredi.
    assert sum(appareils.marche(appareils.Appareil(100, (9, 17), jours="week_end"))) == 105 * 8
    assert sum(appareils.marche(appareils.Appareil(100, (9, 17), jours="ouvres"))) == 260 * 8
    # Les jours fériés que l'étude ferme ne sont pas ouvrés : 251 jours en 2017, à Paris.
    assert sum(appareils.marche(appareils.Appareil(100, (9, 17), jours="ouvres"), PARIS)) == 251 * 8


def test_une_plage_qui_passe_minuit_appartient_au_jour_ou_elle_commence():
    marche = appareils.marche(appareils.Appareil(100, (22, 2), jours="week_end"))
    assert sum(marche) == 105 * 4 - 2 + 2          # le samedi 31 décembre déborde de l'année, le dimanche 1er janvier
    lundi = 24 * 1                                  # le 2 janvier 2017, lundi : sa nuit vient du dimanche soir
    assert marche[lundi: lundi + 2] == [1, 1] and marche[lundi + 22] == 0
    samedi = 24 * 6                                 # le 7 janvier, samedi : sa nuit vient du vendredi soir
    assert marche[samedi: samedi + 2] == [0, 0] and marche[samedi + 22: samedi + 24] == [1, 1]


def test_l_appareil_suit_l_heure_des_occupants():
    marche = appareils.marche(appareils.Appareil(100, (19, 20)), PARIS)
    juillet, janvier = 24 * 190, 24 * 10
    assert marche[juillet + 18] == 1 and marche[juillet + 19] == 0      # 19 h légales = 18 h normales
    assert marche[janvier + 19] == 1 and marche[janvier + 18] == 0


def _deux_niveaux():
    """Un rez-de-chaussée de 60 m², et à l'étage 2 pièces de 60 et 30 m²."""
    bas = Room.from_box("bas", 10, 6, 3)
    haut = Room.from_box("haut", 10, 6, 3, origin=Point3D(0, 0, 3))
    petit = Room.from_box("petit", 5, 6, 3, origin=Point3D(10, 0, 3))
    modele = Model("niveaux", rooms=[bas, haut, petit])
    hyp.appliquer(modele, hyp.Hypotheses())
    rendu = SimpleNamespace(etiquettes={"bas": (0, "rdc", "entier"), "haut": (1, "étage", "entier"),
                                        "petit": (1, "étage", "entier")})
    return modele, rendu


def test_la_puissance_se_repartit_a_la_surface_et_le_compte_rendu_dit_les_kwh(tmp_path):
    modele, rendu = _deux_niveaux()
    contexte = {"dossier": tmp_path, "rendu": rendu, "horloge": PARIS}
    texte = appareils.poser(modele, appareils.Appareil(3000, (19, 21), niveau=1, nom="four"), contexte)
    niveaux = dict(re.findall(r"OtherEquipment,\n  appareil_1_(\w+), None, \w+, appareil_1_marche, EquipmentLevel, "
                              r"([0-9.]+),", texte))
    assert set(niveaux) == {"haut", "petit"}                         # le niveau de rang 1 seul
    assert float(niveaux["haut"]) == pytest.approx(2000.0) and float(niveaux["petit"]) == pytest.approx(1000.0)
    assert any("« four »" in d and "730 heures de marche, 2190 kWh apportés" in d for d in contexte["a_dire"])
    lu = (tmp_path / "appareil_1.csv").read_text(encoding="utf-8").splitlines()
    assert lu[0] == "marche" and len(lu) == 8761
    assert [int(v) for v in lu[1:]] == PARIS.pour_energyplus(appareils.marche(
        appareils.Appareil(3000, (19, 21)), PARIS))
    with pytest.raises(ValueError, match="aucun niveau de rang 4"):
        appareils.poser(modele, appareils.Appareil(3000, (19, 21), niveau=4), contexte)


def test_plusieurs_appareils_et_un_apport_horaire_cohabitent(tmp_path):
    modele, rendu = _deux_niveaux()
    contexte = {"dossier": tmp_path, "rendu": rendu}
    donne = tmp_path / "procede.csv"
    donne.write_text("puissance_w\n" + "100\n" * 8760, encoding="utf-8")
    texte = (appareils.poser(modele, appareils.Appareil(2500, (19, 20), nom="four"), contexte)
             + appareils.poser(modele, appareils.Appareil(800, (8, 18), jours="ouvres", nom="machines"), contexte)
             + apports.poser(modele, apports.ApportHoraire(str(donne), "puissance_w"), contexte))
    noms = re.findall(r"\n(?:OtherEquipment|Schedule:File|ScheduleTypeLimits),\n  ([^,]+),", texte)
    assert len(noms) == len(set(noms))                              # aucun nom écrit 2 fois
    assert sum(1 for n in noms if n.startswith("appareil_1_")) == 2 + 3      # ses limites, son planning, 3 pièces
    assert sum(1 for n in noms if n.startswith("appareil_2_")) == 2 + 3
    assert (tmp_path / "appareil_1.csv").exists() and (tmp_path / "appareil_2.csv").exists()
    dits = contexte["a_dire"]
    assert any("« four »" in d and "365 heures de marche, 912 kWh" in d for d in dits)
    assert any("« machines »" in d and "2080 kWh" in d for d in dits)        # 260 jours de 10 heures à 800 W
    assert any("apport horaire" in d for d in dits)


@pytest.mark.parametrize("faux", [dict(puissance_w=0, heures=(19, 20)), dict(puissance_w=100, heures=(19, 19)),
                                  dict(puissance_w=100, heures=(19, 25)), dict(puissance_w=100, heures=(19, 20),
                                                                              jours="lundi"),
                                  dict(puissance_w=100, heures=(19, 20), mois=(0, 3)),
                                  dict(puissance_w=100, heures=(19, 20), part_radiative=1.5),
                                  dict(puissance_w=100, heures=(19, 20), niveau=-1),
                                  dict(puissance_w=True, heures=(19, 20))])
def test_une_fiche_d_appareil_impossible_est_refusee(faux):
    with pytest.raises(ValueError):
        appareils.Appareil(**faux)


def test_la_puissance_et_les_heures_se_donnent():
    with pytest.raises(etude.EtudeInvalide):
        etude.element({"type": "appareil", "heures": [19, 20]})
    lu = etude.element({"type": "appareil", "nom": "four", "puissance_w": 2500, "heures": [19, 20], "mois": [6, 8]})
    assert lu == appareils.Appareil(2500, (19, 20), mois=(6, 8), nom="four")


def test_aussi_en_occupation_ajoute_les_heures_de_bureau_chaque_jour():
    occupe = horloges.occupees(USAGE, PARIS)
    nuits = aeration.ouvertures(aeration.Ouvrants(heures=(18, 8), assiduite=0.5), USAGE, PARIS)[0]
    les_2, ouvertes, toutes = aeration.ouvertures(
        aeration.Ouvrants(heures=(18, 8), assiduite=0.5, aussi_en_occupation=True), USAGE, PARIS)
    assert (ouvertes, toutes) == (183, 366)                 # l'assiduité ne vaut que pour la plage
    assert les_2 == [1 if n or o else 0 for n, o in zip(nuits, occupe)]
    jamais_la_nuit = aeration.ouvertures(
        aeration.Ouvrants(heures=(18, 8), assiduite=0, aussi_en_occupation=True), USAGE, PARIS)[0]
    assert jamais_la_nuit == [1 if o else 0 for o in occupe]
    assert "et en occupation" in aeration.Ouvrants(heures=(18, 8), aussi_en_occupation=True).quand()
    for faux in (dict(aussi_en_occupation=True), dict(heures=(18, 8), aussi_en_occupation="oui")):
        with pytest.raises(ValueError):
            aeration.Ouvrants(**faux)

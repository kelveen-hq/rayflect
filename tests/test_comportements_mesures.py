"""Les comportements mesurés : le catalogue, la part des occupants, la loi de Haldi et Robinson, la population des BSO.
Sans calcul."""

import math

import pytest

pytest.importorskip("honeybee_energy")
from honeybee.model import Model  # noqa: E402
from honeybee.room import Room  # noqa: E402

from rayflect import aeration, bso_occupants, comportements as cat, etude, horloge as horloges  # noqa: E402
from rayflect import hypotheses as hyp, protections_solaires as ps  # noqa: E402
from rayflect.config import calendrier  # noqa: E402

BUREAU = hyp.Hypotheses().l_usage()
LOGEMENT = hyp.Hypotheses("logement").l_usage()
PARIS = horloges.Horloge("legale", "Europe/Paris", horloges.jours_d_ete("Europe/Paris"),
                         tuple(sorted(calendrier.jours_feries(horloges.ANNEE_DE_CONVENTION))))
# Une météo d'essai : 20 °C toute l'année, sauf le 10 juillet à 30 °C.
METEO = [20.0] * 8760
METEO[24 * 190: 24 * 191] = [30.0] * 24


@pytest.fixture()
def plateau():
    piece = Room.from_box("plateau", 8, 6, 3)
    piece.faces[1].apertures_by_ratio(0.4)
    piece.faces[3].apertures_by_ratio(0.4)
    modele = Model("essai", rooms=[piece])
    hyp.appliquer(modele, hyp.Hypotheses())
    return modele


# --- Le catalogue ---

def test_le_catalogue_porte_les_valeurs_lues_et_leur_source():
    haldi = cat.CATALOGUE["haldi_robinson_2009"]
    assert (haldi.a, haldi.b) == (-2.4716, 0.12118)
    # Les valeurs que la loi donne (relevé du 07/12/2026) : 0,22 à 10 °C, 0,49 à 20 °C, 0,76 à 30 °C.
    assert [round(cat.part_ouverte(haldi, t), 2) for t in (10, 20, 30)] == [0.22, 0.49, 0.76]
    assert cat.CATALOGUE["renoptim_nuit_ete_classique"].valeur == 0.37
    assert cat.CATALOGUE["renoptim_nuit_canicule"].valeur == 0.50
    assert cat.CATALOGUE["renoptim_journees_nuit_ouverte"].valeur == pytest.approx(0.38 + 0.16)
    for entree in cat.CATALOGUE.values():
        assert entree.forme in cat.FORMES and entree.source.startswith("[S]") and entree.ou and entree.usages
        assert chr(0x2014) not in entree.citer()          # pas de tiret long
    assert "infoscience.epfl.ch" in haldi.citer() and haldi.a_l_essai
    renoptim = cat.CATALOGUE["renoptim_nuit_canicule"].citer()
    assert "RENOPTIM_Rapport_RestitutionResultatsCampagneExperimentale_v2.pdf" in renoptim
    assert all(e.adresse and e.adresse.startswith("https://") for e in cat.CATALOGUE.values())
    assert not any("adresse non relevée" in e.citer() for e in cat.CATALOGUE.values())


def test_une_entree_inconnue_ou_d_une_autre_forme_est_refusee_en_clair():
    with pytest.raises(ValueError, match="inconnu.*renoptim_nuit_canicule"):
        cat.lire("renoptim_nuit", ("part_d_etat",))
    with pytest.raises(ValueError, match="loi t exterieure"):
        cat.lire("haldi_robinson_2009", ("part_d_etat",))
    assert cat.avertissement(cat.CATALOGUE["renoptim_nuit_canicule"], "logement") is None
    assert "mesuré en logement" in cat.avertissement(cat.CATALOGUE["renoptim_nuit_canicule"], "bureau")


# --- La part des occupants ---

def test_la_part_des_occupants_vaut_sur_la_plage_seule():
    ouvrants = aeration.Ouvrants(heures=(18, 8), part_des_occupants="renoptim_nuit_ete_classique",
                                 aussi_en_occupation=True)
    valeurs, _o, _t = aeration.ouvertures(ouvrants, BUREAU, PARIS)
    occupe = horloges.occupees(BUREAU, PARIS)
    nuit = aeration.ouvertures(aeration.Ouvrants(heures=(18, 8)), BUREAU, PARIS)[0]
    assert valeurs == [1 if o else (0.37 if n else 0) for o, n in zip(occupe, nuit)]
    assert aeration.ouvertures(aeration.Ouvrants(heures=(22, 6), part_des_occupants=0.5), BUREAU)[0][23] == 0.5


def test_part_des_occupants_et_part_ouvrable_ne_se_confondent_pas():
    for faux in (dict(part_des_occupants=0), dict(part_des_occupants=1.2), dict(part_des_occupants=True),
                 dict(part_des_occupants="haldi_robinson_2009"), dict(part_des_occupants="inconnue"),
                 dict(assiduite="renoptim_nuit_canicule"), dict(loi="renoptim_nuit_canicule"),
                 dict(loi="haldi_robinson_2009", part_des_occupants=0.5),
                 dict(loi="haldi_robinson_2009", seuil_interieur_c=22.0),
                 dict(loi="haldi_robinson_2009", heures=(18, 8), aussi_en_occupation=True)):
        with pytest.raises(ValueError):
            aeration.Ouvrants(**faux)
    assert aeration.Ouvrants(assiduite="renoptim_journees_nuit_ouverte").la_assiduite == pytest.approx(0.54)


def test_la_part_mesuree_s_ecrit_et_cite_sa_source(plateau, tmp_path):
    texte, dit = aeration.poser(plateau, aeration.Ouvrants(heures=(22, 6), part_des_occupants="renoptim_nuit_canicule"),
                                BUREAU, PARIS, tmp_path)
    lu = [float(v) for v in (tmp_path / "ouvrants_assidus.csv").read_text(encoding="utf-8").splitlines()[1:]]
    assert set(lu) == {0.0, 0.5}
    assert "24,  !- Minimum Indoor Temperature" in texte                    # les seuils restent posés
    assert any("50 %, entrée du catalogue" in d for d in dit)
    assert any("RENOPTIM" in d and "diapositive 123" in d for d in dit)
    assert any("mesuré en logement" in d and "un bureau" in d for d in dit)  # transposée : c'est dit
    _t, dit = aeration.poser(plateau, aeration.Ouvrants(heures=(22, 6), part_des_occupants="renoptim_nuit_canicule"),
                             LOGEMENT, PARIS, tmp_path)
    assert not any("mesuré en logement" in d for d in dit)


# --- La loi de Haldi et Robinson ---

def test_la_loi_suit_la_temperature_de_chaque_heure_d_occupation():
    valeurs, _o, _t = aeration.ouvertures(aeration.Ouvrants(loi="haldi_robinson_2009"), BUREAU, PARIS, METEO)
    occupe = horloges.occupees(BUREAU, PARIS)
    a_20 = round(1 / (1 + math.exp(2.4716 - 0.12118 * 20)), 4)
    a_30 = round(1 / (1 + math.exp(2.4716 - 0.12118 * 30)), 4)
    juillet = range(24 * 190, 24 * 191)
    assert all(v == (a_30 if k in juillet else a_20) for k, (v, o) in enumerate(zip(valeurs, occupe)) if o)
    assert all(v == 0 for v, o in zip(valeurs, occupe) if not o)
    with pytest.raises(ValueError, match="8 760 températures"):
        aeration.ouvertures(aeration.Ouvrants(loi="haldi_robinson_2009"), BUREAU, PARIS)


def test_la_loi_remplace_les_seuils_et_le_dit(plateau, tmp_path):
    texte, dit = aeration.poser(plateau, aeration.Ouvrants(loi="haldi_robinson_2009"), BUREAU, PARIS, tmp_path, METEO)
    assert "-100,  !- Minimum Indoor Temperature" in texte and "-100,  !- Delta Temperature" in texte
    assert "-100,  !- Minimum Outdoor Temperature" in texte and "24,  !- Minimum" not in texte
    assert any("sans seuil de température" in d for d in dit)
    assert any("49 % en moyenne" in d for d in dit)
    assert any("Haldi" in d and "p. 546" in d for d in dit)
    assert not any("mesuré en" in d for d in dit)                           # mesurée en bureaux : pas transposée
    # Mais à l'essai : la part trouvée ouverte devient une aire ouverte [H], et l'air d'hiver est surestimé.
    assert aeration.AVERTISSEMENT_LOI in dit and "loi à l'essai" in aeration.AVERTISSEMENT_LOI
    assert any("(à l'essai)" in d for d in dit)


def test_l_etude_lit_les_noms_du_catalogue():
    lu = etude.element({"type": "ouvrants", "heures": [22, 6], "part_des_occupants": "renoptim_nuit_ete_classique"})
    assert lu.la_part == 0.37
    with pytest.raises(etude.EtudeInvalide, match="inconnu"):
        etude.element({"type": "ouvrants", "loi": "haldi"})


# --- La population des BSO ---

def test_la_population_des_bso_se_regle_depuis_l_etude():
    lu = etude.element({"type": "bso", "pilotage": "occupants",
                        "population": [["jamais_baisse", 0.65], ["toujours_baisse", 0.35]]})
    assert lu.population == (("jamais_baisse", 0.65), ("toujours_baisse", 0.35))
    for faux in ({"pilotage": "chaleur", "population": [["jamais_baisse", 1.0]]},
                 {"pilotage": "occupants", "population": [["jamais_baisse", 0.5]]},
                 {"pilotage": "occupants", "population": [["paresseux", 1.0]]},
                 {"pilotage": "occupants", "population": ["jamais_baisse"]}):
        with pytest.raises(etude.EtudeInvalide):
            etude.element({"type": "bso", **faux})


def test_la_population_donnee_fait_les_plannings():
    soleil = [0.0] * 8760
    series = bso_occupants.plannings(BUREAU, False, 20, soleil, population=(("jamais_baisse", 0.65),
                                                                              ("toujours_baisse", 0.35)))
    assert sorted(c for c, _v in series).count("toujours_baisse") == 7
    assert all(sum(v) == (8760 if c == "toujours_baisse" else 0) for c, v in series)
    assert ps.BSO("occupants").population is None


# --- La loi de Rijal et al. 2008 : la part suit la température de la pièce, jouée dans EnergyPlus ---

RIJAL = aeration.Ouvrants(loi="rijal_2008")


def test_la_loi_de_rijal_porte_les_valeurs_lues():
    rijal = cat.CATALOGUE["rijal_2008"]
    assert (rijal.forme, rijal.a, rijal.b, rijal.c, rijal.usages) == ("loi_t_interieure_exterieure", -6.43, 0.171,
                                                                        0.166, ("bureau",))
    assert "p. 12, équation 3" in rijal.ou and "p. 35" in rijal.ou and rijal.a_l_essai
    assert "strathprints.strath.ac.uk/7487" in rijal.citer()
    # Aux médianes de la source (p. 22, tableau 2) : fenêtres ouvertes 23,3 °C dedans et 15,9 °C dehors, fermées 22,4
    # et 9,8 °C. La loi y donne 55 % et 27 % : plus de fenêtres ouvertes du côté des fenêtres trouvées ouvertes.
    assert round(cat.part_ouverte(rijal, 15.9, 23.3), 2) == 0.55
    assert round(cat.part_ouverte(rijal, 9.8, 22.4), 2) == 0.27
    with pytest.raises(ValueError, match="température de la pièce"):
        cat.part_ouverte(rijal, 10.0)
    assert "T opérative de la pièce" in cat.dire(rijal) and "(à l'essai)" in cat.dire(rijal)


def test_la_loi_de_rijal_ouvre_aux_heures_d_occupation_et_energyplus_en_fait_la_part():
    valeurs, _o, _t = aeration.ouvertures(RIJAL, BUREAU, PARIS)          # pas de météo : la part se décide au calcul
    occupe = horloges.occupees(BUREAU, PARIS)
    assert valeurs == [1 if o else 0 for o in occupe]
    assert aeration.heures_de_la_loi(RIJAL, BUREAU, PARIS) == valeurs
    assert aeration.heures_de_la_loi(HALDI_ICI, BUREAU, PARIS) == [0] * 8760


HALDI_ICI = aeration.Ouvrants(loi="haldi_robinson_2009")


def test_la_loi_de_rijal_s_ecrit_en_programme_ems(plateau, tmp_path):
    texte, dit = aeration.poser(plateau, RIJAL, BUREAU, PARIS, tmp_path)
    assert "ouvrants_loi_piece_1,  !- Opening Area Fraction Schedule Name" in texte
    assert "-100,  !- Minimum Indoor Temperature" in texte and "24,  !- Minimum" not in texte
    assert "plateau, Zone Operative Temperature;" in texte and "BeginTimestepBeforePredictor" in texte
    assert "SET rf_x = 0.171 * rf_top_1 + 0.166 * rf_t_dehors - 6.43," in texte
    assert "SET rf_part_1 = rf_fixe + rf_loi / (1 + (@Exp (0 - rf_x)));" in texte
    lire = lambda nom: [float(v) for v in (tmp_path / f"{nom}.csv").read_text(encoding="utf-8").splitlines()[1:]]  # noqa: E731
    assert set(lire("ouvrants_assidus")) == {0.0}                       # rien de fixe : tout passe par la loi
    assert sum(lire("ouvrants_loi")) == sum(horloges.occupees(BUREAU, PARIS))
    assert any("rijal_2008" in d and "programme EMS" in d for d in dit)
    assert aeration.AVERTISSEMENT_LOI_DE_LA_PIECE in dit
    assert not any("mesuré en" in d for d in dit)                       # mesurée en bureaux : pas transposée
    _t, dit = aeration.poser(plateau, RIJAL, LOGEMENT, PARIS, tmp_path)
    assert any("mesuré en bureau" in d for d in dit)


def test_la_loi_en_occupation_garde_la_nuit_et_ses_seuils(plateau, tmp_path):
    nuits = aeration.Ouvrants(heures=(18, 8), aussi_en_occupation=True, part_des_occupants=0.37,
                              loi_en_occupation="rijal_2008")
    texte, _dit = aeration.poser(plateau, nuits, BUREAU, PARIS, tmp_path)
    lire = lambda nom: [float(v) for v in (tmp_path / f"{nom}.csv").read_text(encoding="utf-8").splitlines()[1:]]  # noqa: E731
    occupe = horloges.occupees(BUREAU, PARIS)
    loi, fixe, seuil = lire("ouvrants_loi"), lire("ouvrants_assidus"), lire("ouvrants_seuil_interieur")
    assert sum(loi) == sum(occupe) and not any(f and g for f, g in zip(fixe, loi))     # jamais les 2 à la même heure
    assert set(fixe) == {0.0, 0.37}
    assert {s for s, g in zip(seuil, loi) if g} == {-100.0} and {s for s, g in zip(seuil, loi) if not g} == {24.0}
    assert "ouvrants_seuil_interieur,  !- Minimum Indoor Temperature Schedule Name" in texte
    assert "ScheduleTypeLimits,\n  ouvrants_seuil_interieur_c, -100, 100, Continuous;" in texte
    # Une plage « jour et nuit » : la loi aux seules heures occupées, la plage garde le reste, ses jours et ses seuils.
    jour_et_nuit = aeration.Ouvrants(heures=(0, 24), assiduite=0.6, loi_en_occupation="rijal_2008")
    assert aeration.heures_de_la_loi(jour_et_nuit, BUREAU, PARIS) == [1 if o else 0 for o in occupe]
    de_jour = aeration.Ouvrants(heures=(13, 18), loi_en_occupation="rijal_2008")
    heures = aeration.heures_de_la_loi(de_jour, BUREAU, PARIS)
    assert 0 < sum(heures) < sum(occupe) and all(o for o, g in zip(occupe, heures) if g)
    for faux in (dict(loi_en_occupation="rijal_2008"),
                 dict(heures=(18, 8), aussi_en_occupation=True, loi_en_occupation="haldi_robinson_2009"),
                 dict(heures=(18, 8), aussi_en_occupation=True, loi_en_occupation="rijal_2008",
                      assiduite_en_occupation=0.5)):
        with pytest.raises(ValueError):
            aeration.Ouvrants(**faux)


class _Serie:
    def __init__(self, cle, valeurs):
        from datetime import datetime, timedelta
        self.header = type("H", (), {"metadata": {"System": cle}})()
        self.values = valeurs
        debut = datetime(2017, 1, 1)
        self.datetimes = [debut + timedelta(hours=k) for k in range(len(valeurs))]


def test_ce_que_la_loi_a_ouvert_se_lit_par_saison():
    loi = [1 if 9 <= k % 24 < 17 else 0 for k in range(8760)]
    part = [0.1 if k < 24 * 59 else 0.5 for k in range(8760)]           # 10 % en janvier et février, 50 % ensuite
    resultats = type("R", (), {"data_collections_by_output_name": lambda self, nom: [
        _Serie("OUVRANTS_LOI", loi), _Serie("OUVRANTS_LOI_PIECE_1", part)]})()
    parts = aeration.parts_de_la_loi(resultats)
    assert parts["été"] == pytest.approx(0.5) and parts["mi-saison"] == pytest.approx(0.5)
    assert parts["hiver"] == pytest.approx((59 * 0.1 + 31 * 0.5) / 90)
    assert "hiver 24 %, mi-saison 50 %, été 50 %" in aeration.dire_les_parts(parts)
    vide = type("R", (), {"data_collections_by_output_name": lambda self, nom: []})()
    assert aeration.parts_de_la_loi(vide) is None

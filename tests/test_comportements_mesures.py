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

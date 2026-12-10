"""Les usages hébergement, commerce et industrie en 3 × 8 h (ticket 13) : leurs valeurs RE2020, leurs consignes, leur
calendrier, sans EnergyPlus."""

from datetime import date

import pytest

pytest.importorskip("honeybee_energy")
from rayflect import emetteur, horloge as horloges, hypotheses as hyp  # noqa: E402
from rayflect.config import consignes  # noqa: E402

HEBERGEMENT = hyp.USAGES["hebergement"]
COMMERCE = hyp.USAGES["commerce"]
INDUSTRIE = hyp.USAGES["industrie_3x8"]


def _ouvertes(masque, jour: date):
    k0 = (jour - date(horloges.ANNEE_DE_CONVENTION, 1, 1)).days * 24
    return [h for h in range(24) if masque[k0 + h]]


def test_chaque_nouvel_usage_a_ses_consignes_sourcees():
    # Th-BCE 2020 consolidée, tableau des scénarios : p. 24, usage 8 ; p. 25, usages 17 et 23.
    assert consignes.CONSIGNES_PAR_USAGE["hotel"][:2] == (19.0, 26.0)
    assert "p. 24, usages 8 à 11" in consignes.CONSIGNES_PAR_USAGE["hotel"][2]
    assert consignes.CONSIGNES_PAR_USAGE["retail"][:2] == (19.0, 26.0)
    assert "usage 17" in consignes.CONSIGNES_PAR_USAGE["retail"][2]
    assert consignes.CONSIGNES_PAR_USAGE["industrial_3x8"][:2] == (15.0, 26.0)
    assert "usage 23" in consignes.CONSIGNES_PAR_USAGE["industrial_3x8"][2]
    assert hyp.CONSIGNES_DE_LA_RE2020["hebergement"] == ((19.0, 16.0, 7.0, 26.0, 30.0, 30.0), 24)
    assert hyp.CONSIGNES_DE_LA_RE2020["commerce"] == ((19.0, 16.0, 7.0, 26.0, 30.0, 30.0), 25)
    assert hyp.CONSIGNES_DE_LA_RE2020["industrie_3x8"] == ((15.0, 7.0, 7.0, 26.0, 30.0, 30.0), 25)
    for usage, attendu in (("hebergement", 19.0), ("commerce", 19.0), ("industrie_3x8", 15.0)):
        chaud, froid, reduit, _source = hyp.Hypotheses(usage).les_consignes()
        assert (chaud, froid, reduit) == (attendu, 26.0, None)


def test_l_hebergement_tient_les_valeurs_de_l_usage_8():
    # Feuille HOT012_N : chambre 72,8 %, 0,05 occupant/m² à 90 W, 4 W/m² ; 83,3 et 56,35 heures pleines par semaine.
    assert hyp.DENSITE_HEBERGEMENT == pytest.approx(0.0364)
    assert hyp.APPORTS_HEBERGEMENT == pytest.approx(2.601, abs=1e-3)
    assert (HEBERGEMENT.heures, HEBERGEMENT.jours_ouvres_seuls, HEBERGEMENT.part_hors_occupation) == ((0, 24), False,
                                                                                                       1.0)
    assert HEBERGEMENT.air_neuf_m3_h_m2 == pytest.approx(1.09)
    assert HEBERGEMENT.part_ouvrante == pytest.approx(0.64)
    assert not HEBERGEMENT.habitation           # Th-BCE p. 1401 : ni l'hôtel ni le commerce ne sont des habitations
    assert "[H]" in HEBERGEMENT.source_apports   # la catégorie d'hôtel


def test_le_commerce_tient_les_valeurs_de_l_usage_17():
    # Feuille COM : 0,1935 occupant/m² au plus à 105 W, présence moyenne 33,66 heures pleines sur 90.
    assert hyp.DENSITE_COMMERCE == pytest.approx(0.1935)
    assert hyp.APPORTS_COMMERCE == pytest.approx(0.1935 * 105.0 * 33.66 / 90.0 + 6.044, abs=1e-3)
    assert (COMMERCE.heures, COMMERCE.jours_ouvres_seuls, COMMERCE.samedi_ouvre) == ((7, 22), True, True)
    assert COMMERCE.part_hors_occupation == 0.0
    assert COMMERCE.air_neuf_m3_h_m2 == pytest.approx(5.8)
    assert COMMERCE.part_ouvrante == pytest.approx(0.56)


def test_l_industrie_en_3x8_tient_les_valeurs_de_l_usage_23():
    assert hyp.APPORTS_INDUSTRIE_3X8 == pytest.approx(10.837, abs=1e-3)
    assert (INDUSTRIE.heures, INDUSTRIE.jours_ouvres_seuls, INDUSTRIE.part_hors_occupation) == ((0, 24), False, 1.0)
    assert INDUSTRIE.air_neuf_m3_h_m2 == pytest.approx(4.03)
    assert "procédé" in INDUSTRIE.source_apports


def test_le_commerce_ouvre_le_samedi_et_ferme_le_dimanche_et_le_1er_mai():
    horloge = horloges.de_l_etude("legale", True, None, "33", 1.0, COMMERCE)
    masque = horloges.occupees(COMMERCE, horloge)
    assert _ouvertes(masque, date(2017, 1, 7)) == list(range(7, 22))       # un samedi
    assert _ouvertes(masque, date(2017, 1, 8)) == []                       # un dimanche
    assert _ouvertes(masque, date(2017, 5, 1)) == []
    assert _ouvertes(masque, date(2017, 5, 8)) == list(range(6, 21))       # férié, mais ouvert ; heure d'été
    assert len(horloge.feries) == 3 and "L3133-4" in " ".join(horloge.dits)
    planning = hyp._occupation(hyp.Hypotheses("commerce", feries=horloge.feries_du_planning()).l_usage(), 1.0, 0.0,
                               "presence")
    semaine = planning.schedule_rules[-1]
    assert semaine.apply_saturday and semaine.apply_friday and not semaine.apply_sunday
    # Sans horloge, l'ancien calcul compte aussi le samedi.
    assert sum(hyp.heures_occupees(COMMERCE)) == 312 * 15


def test_les_nouveaux_usages_disent_leurs_sources():
    for usage in ("hebergement", "commerce", "industrie_3x8"):
        lignes = hyp.Hypotheses(usage).justification()
        assert "[S]" in lignes[1] and "[S]" in lignes[2]
    assert "du lundi au samedi" in hyp.Hypotheses("commerce").justification()[0]
    assert "[S] RE2020 (p. 25)" in hyp.Hypotheses("commerce").justification()[0]
    for usage in ("hebergement", "commerce", "industrie_3x8"):
        assert "[H" in emetteur.retenu(usage, False).origine

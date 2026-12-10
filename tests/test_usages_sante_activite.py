"""Les usages santé et local d'activité : leurs valeurs RE2020, leur émetteur, leur calendrier, leur confort d'été."""

from datetime import date

import pytest

pytest.importorskip("honeybee_energy")
from rayflect import confort, emetteur, horloge as horloges, hypotheses as hyp  # noqa: E402

SANTE = hyp.USAGES["sante"]
ACTIVITE = hyp.USAGES["activite"]


def _ouvertes(masque, jour: date):
    k0 = (jour - date(horloges.ANNEE_DE_CONVENTION, 1, 1)).days * 24
    return [h for h in range(24) if masque[k0 + h]]


def test_les_8_usages():
    assert set(hyp.USAGES) == {"bureau", "enseignement", "logement", "sante", "activite", "hebergement", "commerce",
                               "industrie_3x8"}
    assert all(nom == u.nom for nom, u in hyp.USAGES.items())


def test_la_sante_tient_les_valeurs_de_l_usage_19():
    # RE2020, feuille EHPAD : 0,0515 occupant/m² ; moyenne de la semaine 5,7 W/m² ; 21 °C et 26 °C (p. 25).
    assert hyp.DENSITE_SANTE == pytest.approx(0.0515)
    assert SANTE.apports_w_m2 == pytest.approx(5.7)
    assert (SANTE.heures, SANTE.jours_ouvres_seuls, SANTE.ferme_l_ete, SANTE.part_hors_occupation) == ((0, 24), False,
                                                                                                         False, 1.0)
    assert SANTE.air_neuf_m3_h_m2 == pytest.approx(1.38)
    assert SANTE.part_ouvrante == pytest.approx(0.64)
    assert SANTE.habitation
    chaud, froid, reduit, source = hyp.Hypotheses("sante").les_consignes()
    assert (chaud, froid, reduit) == (21.0, 26.0, None)
    assert "R241-28" in source and "RE2020" in source


def test_le_local_d_activite_tient_les_valeurs_de_l_usage_24():
    # RE2020, feuille IND_8_18h : 0,094 occupant/m² à 105 W et 2,8 W/m² d'équipements ; 15 °C et 26 °C (p. 25).
    assert hyp.DENSITE_ACTIVITE == pytest.approx(0.094)
    assert ACTIVITE.apports_w_m2 == pytest.approx(12.7)
    assert ACTIVITE.part_hors_occupation == pytest.approx(0.014)
    assert (ACTIVITE.heures, ACTIVITE.jours_ouvres_seuls, ACTIVITE.ferme_l_ete) == ((8, 18), True, False)
    assert ACTIVITE.air_neuf_m3_h_m2 == pytest.approx(4.03)
    assert ACTIVITE.part_ouvrante == pytest.approx(0.56)
    assert not ACTIVITE.habitation
    chaud, froid, reduit, source = hyp.Hypotheses("activite").les_consignes()
    assert (chaud, froid, reduit) == (15.0, 26.0, None)
    assert "usage 24" in source
    assert "procédé" in ACTIVITE.source_apports


def test_chaque_nouvel_usage_dit_sa_source():
    for usage in ("sante", "activite"):
        lignes = hyp.Hypotheses(usage).justification()
        assert "[S] RE2020 (p. 25)" in lignes[0]
        assert "[S]" in lignes[1] and "[S]" in lignes[2]
    assert "tous les jours" in hyp.Hypotheses("sante").justification()[0]
    assert "jours ouvrés" in hyp.Hypotheses("activite").justification()[0]
    assert "[H]" in hyp.Hypotheses("activite", reglages_d_usage=(("heures", [6, 20]),)).justification()[0]


def test_les_emetteurs_types_des_nouveaux_usages():
    attendus = {("sante", False): ("radiateurs_a_eau", 0.3), ("sante", True): ("radiateurs_a_eau", 0.3),
                ("activite", False): ("soufflage", 0.0), ("activite", True): ("soufflage", 0.0)}
    for (usage, clim), (nom, part) in attendus.items():
        retenu = emetteur.retenu(usage, clim)
        assert (retenu.nom, retenu.part_rayonnante) == (nom, part)
    variante = emetteur.retenu("activite", False, "tubes_radiants")
    assert variante.part_rayonnante == 0.9


def test_la_sante_ne_ferme_ni_le_dimanche_ni_le_1er_mai():
    masque = horloges.occupees(SANTE, horloges.de_l_etude("legale", True, None, "33", 1.0, SANTE))
    assert sum(masque) == 8760
    assert _ouvertes(masque, date(2017, 5, 1)) == list(range(24))
    assert _ouvertes(masque, date(2017, 1, 1)) == list(range(24))          # un dimanche
    planning = hyp._occupation(hyp.Hypotheses("sante", feries=((5, 1),)).l_usage(), 1.0, 0.0, "presence")
    assert len(planning.schedule_rules) == 1


def test_le_local_d_activite_ferme_le_dimanche_et_le_1er_mai():
    horloge = horloges.de_l_etude("legale", True, None, "33", 1.0, ACTIVITE)
    masque = horloges.occupees(ACTIVITE, horloge)
    assert _ouvertes(masque, date(2017, 1, 1)) == []                       # un dimanche
    assert _ouvertes(masque, date(2017, 5, 1)) == []
    assert _ouvertes(masque, date(2017, 1, 9)) == list(range(8, 18))
    assert _ouvertes(masque, date(2017, 7, 10)) == list(range(7, 17))      # l'heure d'été
    assert _ouvertes(masque, date(2017, 8, 7)) == list(range(7, 17))       # pas fermé l'été
    assert sum(masque) == 2510                                             # comme le bureau : 251 jours de 10 h


def test_le_seuil_de_nuit_de_la_sante_est_celui_du_logement():
    # Th-BCE, p. 1401 : l'établissement sanitaire avec hébergement est un usage d'habitation ; pas le local d'activité.
    dehors = [30.0] * 8760
    sante = confort.seuils(dehors, 26.0, SANTE.habitation)
    activite = confort.seuils(dehors, 26.0, ACTIVITE.habitation)
    midi, minuit = 200 * 24 + 12, 200 * 24 + 23
    assert sante[minuit] == 26.0 and activite[minuit] == pytest.approx(28.0)
    assert sante[midi] == activite[midi] == pytest.approx(28.0)
    assert hyp.USAGES["logement"].habitation and not hyp.USAGES["bureau"].habitation

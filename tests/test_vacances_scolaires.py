"""Les vacances scolaires des 3 zones (rayflect.config.calendrier) et l'école qui se vide pendant celles de sa zone
(rayflect.horloge, rayflect.hypotheses), lues sur les plannings produits, sans EnergyPlus."""

from datetime import date

import pytest

pytest.importorskip("honeybee_energy")
from honeybee.model import Model  # noqa: E402
from honeybee.room import Room  # noqa: E402

from rayflect import horloge as horloges, hypotheses as hyp  # noqa: E402
from rayflect.config import calendrier  # noqa: E402

ECOLE = hyp.USAGES["enseignement"]


def _ouvertes(masque, jour: date):
    k0 = (jour - date(horloges.ANNEE_DE_CONVENTION, 1, 1)).days * 24
    return [h for h in range(24) if masque[k0 + h]]


def _jour(valeurs, jour: date):
    k0 = (jour - date(horloges.ANNEE_DE_CONVENTION, 1, 1)).days * 24
    return valeurs[k0:k0 + 24]


def _ecole(departement="59", vacances_scolaires=True, zone=None, reglages=(), climatisation=False):
    horloge = horloges.de_l_etude("legale", True, None, departement, 1.0, ECOLE, vacances_scolaires=vacances_scolaires,
                                  zone_scolaire=zone)
    choix = hyp.Hypotheses("enseignement", climatisation=climatisation, reglages_d_usage=reglages,
                           feries=horloge.feries_du_planning(), vacances=horloge.vacances_du_planning())
    return horloge, choix


def test_la_zone_se_deduit_du_departement():
    assert calendrier.zone_scolaire("33") == ("A", "Bordeaux")
    assert calendrier.zone_scolaire("59") == ("B", "Lille")
    assert calendrier.zone_scolaire("75") == ("C", "Paris")
    assert calendrier.zone_scolaire("3") == ("A", "Clermont-Ferrand")         # un numéro sans son 0
    assert calendrier.zone_scolaire("2A") is None and calendrier.zone_scolaire("974") is None
    assert calendrier.zone_scolaire(None) is None
    # Toutes les académies de métropole hors Corse ont une zone, et 94 départements une académie.
    assert set(calendrier.DEPARTEMENTS_PAR_ACADEMIE) == set(calendrier.ZONE_PAR_ACADEMIE)
    assert len(calendrier.ACADEMIE_PAR_DEPARTEMENT) == 94


def test_les_dates_lues_dans_le_jeu_du_ministere():
    # fr-en-calendrier-scolaire, 2024-2025 : vacances d'hiver décalées d'une semaine d'une zone à l'autre.
    hiver = {z: [p for p in calendrier.vacances(z, 2025)[0] if p[0].month == 2][0] for z in "ABC"}
    assert hiver == {"A": (date(2025, 2, 22), date(2025, 3, 10)), "B": (date(2025, 2, 8), date(2025, 2, 24)),
                     "C": (date(2025, 2, 15), date(2025, 3, 3))}
    assert calendrier.vacances("B", 2025)[1] and calendrier.vacances("C", 2026)[1]
    assert not calendrier.vacances("B", 2017)[1]            # 2016-2017 non lu pour les zones B et C : règle type
    assert not calendrier.vacances("C", 2027)[1]            # 2027-2028 non publié en entier : règle type
    assert calendrier.vacances_zone_a(2019) == calendrier.vacances("A", 2019)
    with pytest.raises(ValueError):
        calendrier.vacances("D", 2020)


def test_une_ecole_vide_ses_salles_pendant_les_vacances_de_sa_zone():
    horloge, choix = _ecole("59")                    # Lille, zone B ; 2017, règle type hors du 2nd semestre publié
    assert horloge.zone_scolaire == "B"
    u = choix.l_usage()
    assert u.vacances and not u.ferme_l_ete
    masque = horloges.occupees(u, horloge)
    assert _ouvertes(masque, date(2017, 3, 14)) == list(range(8, 17))      # un mardi de mars
    assert _ouvertes(masque, date(2017, 2, 14)) == []                      # un mardi des vacances d'hiver
    assert _ouvertes(masque, date(2017, 10, 24)) == []                     # la Toussaint 2017 (publiée)
    assert _ouvertes(masque, date(2017, 11, 7)) == list(range(8, 17))      # la rentrée de la Toussaint
    assert sum(masque) < sum(horloges.occupees(hyp.Hypotheses("enseignement").l_usage(), horloge))
    # Les plannings que joue EnergyPlus : présence, apports et chauffage, lus heure par heure.
    presence = hyp._occupation(u, 1.0, 0.0, "presence").values()
    assert max(_jour(presence, date(2017, 3, 14))) == 1.0 and max(_jour(presence, date(2017, 2, 14))) == 0.0
    apports = hyp._occupation(u, 1.0, u.part_hors_occupation, "apports").values()
    assert set(_jour(apports, date(2017, 2, 14))) == {u.part_hors_occupation}


def test_pendant_les_vacances_le_chauffage_tombe_au_reduit_long_de_la_re2020():
    horloge, choix = _ecole("33", climatisation=True)
    piece = Room.from_box("classe", 10, 8, 3)
    modele = Model("ecole", [piece])
    hyp.appliquer(modele, choix)
    consignes = piece.properties.energy.setpoint
    chaud, froid = consignes.heating_schedule.values(), consignes.cooling_schedule.values()
    assert set(_jour(chaud, date(2017, 2, 14))) == {7.0}                   # vacances d'hiver, zone A 2016-2017
    assert set(_jour(froid, date(2017, 2, 14))) == {30.0}
    assert set(_jour(chaud, date(2017, 3, 14))) == {19.0}                  # un jour de classe : 19 °C à toute heure
    assert set(_jour(froid, date(2017, 3, 14))) == {26.0}
    assert set(_jour(chaud, date(2017, 3, 18))) == {19.0}                  # un samedi : rien ne change
    assert any("vacances scolaires : " in ligne and "7 °C" in ligne for ligne in choix.justification())
    # La clé de l'étude change le chauffage des vacances.
    _horloge, autre = _ecole("33", reglages=(("chauffage_vacances_c", 12.0),))
    hyp.appliquer(Model("ecole", [piece]), autre)
    assert set(_jour(piece.properties.energy.setpoint.heating_schedule.values(), date(2017, 2, 14))) == {12.0}


def test_l_ancien_comportement_se_retrouve_par_une_cle():
    horloge, choix = _ecole("59", vacances_scolaires=False)
    assert horloge.vacances == () and "vacances_scolaires = false" in " ".join(horloge.dits)
    u = choix.l_usage()
    assert u.ferme_l_ete and u.vacances == ()
    assert horloges.occupees(u, horloge) == horloges.occupees(hyp.Hypotheses(
        "enseignement", feries=horloge.feries_du_planning()).l_usage(), horloge)
    avant = hyp._occupation(hyp.Hypotheses("enseignement").l_usage(), 1.0, 0.0, "presence")
    apres = hyp._occupation(hyp.Hypotheses("enseignement", vacances=()).l_usage(), 1.0, 0.0, "presence")
    assert avant.to_idf() == apres.to_idf()


def test_une_zone_qui_ne_se_deduit_pas_se_demande():
    horloge, choix = _ecole("2A")
    assert horloge.vacances == () and "zone_scolaire" in " ".join(horloge.dits)
    assert choix.l_usage().ferme_l_ete
    horloge, _choix = _ecole("2A", zone="C")
    assert horloge.zone_scolaire == "C" and "donnée dans l'étude" in " ".join(horloge.dits)
    with pytest.raises(ValueError):
        horloges.de_l_etude("legale", True, None, "33", 1.0, ECOLE, zone_scolaire="D")


def test_un_autre_usage_ne_suit_pas_les_vacances():
    bureau = hyp.USAGES["bureau"]
    horloge = horloges.de_l_etude("legale", True, None, "33", 1.0, bureau)
    assert horloge.vacances == () and not any("vacances" in d for d in horloge.dits)
    with pytest.raises(ValueError):
        hyp.usage_regle("bureau", {"chauffage_vacances_c": 10.0})
    with pytest.raises(ValueError):
        hyp.usage_regle("enseignement", {"chauffage_vacances_c": 25.0})


def test_le_29_fevrier_d_une_annee_bissextile():
    # 2024, zone A : les vacances d'hiver vont du 17 février au 3 mars ; le 29 février est retiré comme de la météo.
    horloge = horloges.de_l_etude("legale", True, None, "33", 1.0, ECOLE, annee=2024)
    assert ((2, 17), (3, 3)) in horloge.vacances_du_planning()
    planning = hyp._occupation(hyp.Hypotheses("enseignement", vacances=horloge.vacances_du_planning(),
                                              jours_ouvres_avant_mars=horloge.jours_ouvres_avant_mars()).l_usage(),
                               1.0, 0.0, "presence")
    assert planning.schedule_rules

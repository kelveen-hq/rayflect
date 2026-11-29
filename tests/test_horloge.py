"""L'heure des horaires humains (rayflect.horloge) : heure d'été et jours fériés, sans EnergyPlus."""

from datetime import date

import pytest

pytest.importorskip("honeybee_energy")
from rayflect import confort, horloge as horloges, hypotheses as hyp  # noqa: E402

BUREAU = hyp.USAGES["bureau"]
LOGEMENT = hyp.USAGES["logement"]


def _paris(heure="legale", feries=True, usage=BUREAU, departement="33", fuseau_de_la_meteo=1.0):
    return horloges.de_l_etude(heure, feries, None, departement, fuseau_de_la_meteo, usage)


def _ouvertes(masque, jour: date):
    k0 = (jour - date(horloges.ANNEE_DE_CONVENTION, 1, 1)).days * 24
    return [h for h in range(24) if masque[k0 + h]]


def test_le_passage_de_mars_et_celui_d_octobre_tombent_le_bon_jour():
    # [S] décret 2017 : l'heure d'été du dimanche 26 mars à 2 h au dimanche 29 octobre à 3 h. Le 29, midi est déjà
    # à l'heure normale : le dernier jour d'été entier est le 28.
    assert horloges.jours_d_ete("Europe/Paris") == (date(2017, 3, 26), date(2017, 10, 28))
    assert _paris().ete == (date(2017, 3, 26), date(2017, 10, 28))
    assert horloges.jours_d_ete("Asia/Tokyo") is None


def test_un_lundi_d_hiver_et_un_lundi_d_ete_ouvrent_a_la_bonne_heure_normale():
    masque = horloges.occupees(BUREAU, _paris())
    # 8 h à 18 h légales : la même heure normale l'hiver, 1 heure plus tôt l'été (de 7 h à 17 h).
    assert _ouvertes(masque, date(2017, 1, 9)) == list(range(8, 18))
    assert _ouvertes(masque, date(2017, 7, 10)) == list(range(7, 17))
    assert _ouvertes(masque, date(2017, 3, 27)) == list(range(7, 17))       # le lendemain du passage
    assert _ouvertes(masque, date(2017, 10, 30)) == list(range(8, 18))      # le lendemain du retour


def test_le_1er_mai_et_le_lundi_de_paques_sont_fermes():
    masque = horloges.occupees(BUREAU, _paris())
    for ferie in (date(2017, 5, 1), date(2017, 4, 17)):          # 2 lundis en 2017
        assert _ouvertes(masque, ferie) == []
    sans = horloges.occupees(BUREAU, _paris(feries=False))
    assert _ouvertes(sans, date(2017, 5, 1)) == list(range(7, 17))
    assert date(2017, 4, 17) in _paris().feries and len(_paris().feries) == 11


def test_les_heures_occupees_des_bureaux_sont_celles_de_l_autre_logiciel():
    # Heure légale et jours fériés : 260 jours ouvrés, moins les 9 fériés qui tombent en semaine en 2017, 10 heures.
    assert sum(horloges.occupees(BUREAU, _paris())) == 2510
    assert sum(horloges.occupees(BUREAU, _paris("legale", False))) == 2600


def test_les_options_a_l_ancien_comportement_redonnent_l_ancien_horaire():
    ancienne = _paris("normale", False)
    assert ancienne.ete is None and ancienne.feries == ()
    assert horloges.occupees(BUREAU, ancienne) == hyp.heures_occupees(BUREAU)
    for usage in ("bureau", "enseignement", "logement"):
        u = hyp.USAGES[usage]
        assert hyp.heures_occupees(u, horloge=ancienne) == hyp.heures_occupees(u)
    avant = hyp._occupation(BUREAU, 1.0, 0.0, "presence")
    apres = hyp._occupation(hyp.Hypotheses("bureau", feries=ancienne.feries_du_planning()).l_usage(), 1.0, 0.0,
                            "presence")
    assert avant.to_idf() == apres.to_idf()


def test_un_jour_ferie_ferme_le_planning_des_bureaux_pas_celui_du_logement():
    feries = _paris().feries_du_planning()
    bureau = hyp._occupation(hyp.Hypotheses("bureau", feries=feries).l_usage(), 1.0, 0.0, "presence")
    assert len(bureau.schedule_rules) == 1 + len(feries)
    assert bureau.schedule_rules[0].start_date.month == 1 and bureau.schedule_rules[0].apply_monday
    logement = hyp._occupation(hyp.Hypotheses("logement", feries=feries).l_usage(), 1.0, 0.0, "presence")
    assert len(logement.schedule_rules) == 1
    assert all(horloges.occupees(LOGEMENT, _paris(usage=LOGEMENT)))
    assert "sans effet" in " ".join(_paris(usage=LOGEMENT).dits)


def test_une_serie_qui_suit_la_meteo_est_ecrite_pour_etre_lue_a_l_heure_normale():
    horloge = _paris()
    serie = [float(k) for k in range(8760)]
    ecrit = horloge.pour_energyplus(serie)
    # EnergyPlus lit la ligne k + 1 à l'heure normale k d'un jour d'été, la ligne k sinon.
    lu = [ecrit[k + 1] if horloge.en_ete(k) else ecrit[k] for k in range(8759)]
    faux = [k for k in range(8759) if lu[k] != serie[k]]
    assert len(faux) == 1 and date(2017, 1, 1).toordinal() + faux[0] // 24 == date(2017, 10, 28).toordinal()
    assert horloges.Horloge().pour_energyplus(serie) == serie


def test_la_nuit_du_logement_se_lit_a_l_heure_legale():
    legales = _paris(usage=LOGEMENT).heures_legales()
    k = (date(2017, 7, 10) - date(2017, 1, 1)).days * 24 + 21     # 21 h normales, 22 h légales : la nuit commence
    assert legales[k] == 22 and confort.est_la_nuit(legales[k]) and not confort.est_la_nuit(21)


def test_hors_de_france_ou_si_la_meteo_n_est_pas_au_fuseau_pas_d_heure_d_ete():
    hors = _paris(departement=None)
    assert hors.ete is None and hors.feries == () and "à donner par [lieu] fuseau" in " ".join(hors.dits)
    assert _paris(departement="972").ete is None
    douteux = _paris(fuseau_de_la_meteo=0.0)
    assert douteux.ete is None and "douteuse" in " ".join(douteux.dits)
    donne = horloges.de_l_etude("legale", True, "Europe/Berlin", None, 1.0, BUREAU)
    assert donne.ete == (date(2017, 3, 26), date(2017, 10, 28)) and donne.feries == ()


def test_les_defauts_tiennent_en_une_constante_chacun():
    from rayflect import etude

    assert horloges.HEURE_PAR_DEFAUT == "legale" and horloges.FERIES_PAR_DEFAUT is True
    lue = etude.Etude(batiment={"longueur_m": 10.0})
    assert lue.heure_des_horaires == horloges.HEURE_PAR_DEFAUT and lue.jours_feries is horloges.FERIES_PAR_DEFAUT
    with pytest.raises(etude.EtudeInvalide, match="heure_des_horaires"):
        etude.Etude(batiment={"longueur_m": 10.0}, heure_des_horaires="ete")
    with pytest.raises(etude.EtudeInvalide, match="fuseau"):
        etude.Etude(batiment={"longueur_m": 10.0}, fuseau="Europe/Nulle_part")

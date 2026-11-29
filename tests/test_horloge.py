"""L'heure des horaires humains (rayflect.horloge) : heure d'été et jours fériés, sans EnergyPlus."""

from datetime import date, timedelta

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


# L'ANNÉE DU CALENDRIER (rayflect.horloge, en-tête).

def _annee(annee, usage=BUREAU):
    return horloges.de_l_etude("legale", True, None, "33", 1.0, usage, annee, "essai")


def _ouvertes_en(horloge, jour: date, usage=BUREAU):
    masque = horloges.occupees(usage, horloge)
    rang = (jour - date(jour.year, 1, 1)).days - (1 if jour.month > 2 and jour.year % 4 == 0 else 0)
    return [h for h in range(24) if masque[rang * 24 + h]]


def test_2019_commence_un_mardi_ferie_et_le_premier_lundi_ouvre():
    h = _annee(2019)
    assert h.annee == 2019 and date(2019, 1, 1).weekday() == 1
    assert _ouvertes_en(h, date(2019, 1, 1)) == []                      # le 1er janvier, mardi férié
    assert _ouvertes_en(h, date(2019, 1, 2)) == list(range(8, 18))      # mercredi
    assert _ouvertes_en(h, date(2019, 1, 5)) == [] and _ouvertes_en(h, date(2019, 1, 6)) == []
    assert _ouvertes_en(h, date(2019, 1, 7)) == list(range(8, 18))      # le premier lundi
    assert "qui commence un mardi" in h.dits[-1] and "2019" in h.dits[-1]


def test_les_heures_occupees_de_2019_et_ses_10_feries_en_semaine():
    h = _annee(2019)
    en_semaine = [j for j in h.feries if j.weekday() < 5]
    assert len(h.feries) == 11 and len(en_semaine) == 10                # le 14 juillet 2019 est un dimanche
    assert sum(horloges.occupees(BUREAU, h)) == (261 - 10) * 10 == 2510


@pytest.mark.parametrize("annee, lundi_de_paques", [(2019, date(2019, 4, 22)), (2022, date(2022, 4, 18))])
def test_paques_ferme_le_bon_lundi(annee, lundi_de_paques):
    h = _annee(annee)
    assert lundi_de_paques in h.feries and lundi_de_paques.weekday() == 0
    assert _ouvertes_en(h, lundi_de_paques) == []
    assert _ouvertes_en(h, lundi_de_paques + timedelta(days=1)) == list(range(7, 17))   # le mardi, à l'heure d'été


@pytest.mark.parametrize("annee, ete", [(2019, (date(2019, 3, 31), date(2019, 10, 26))),
                                        (2022, (date(2022, 3, 27), date(2022, 10, 29)))])
def test_les_passages_a_l_heure_d_ete_suivent_l_annee(annee, ete):
    # [S] base IANA : dernier dimanche de mars et dernier dimanche d'octobre ; le dernier jour d'été entier est la veille.
    h = _annee(annee)
    assert h.ete == ete and ete[0].weekday() == 6 and (ete[1] + timedelta(days=1)).weekday() == 6
    assert f"{annee}" in " ".join(h.dits)


@pytest.mark.parametrize("annee", [2020, 2024])
def test_une_annee_bissextile_garde_ses_jours_de_la_semaine_en_mars(annee):
    h = _annee(annee)
    assert h._jour(58 * 24) == date(annee, 2, 28) and h._jour(59 * 24) == date(annee, 3, 1)     # le 29 février retiré
    assert h._jour(364 * 24) == date(annee, 12, 31)
    for jour in (date(annee, 3, 2), date(annee, 3, 3), date(annee, 3, 4), date(annee, 3, 5)):
        assert bool(_ouvertes_en(h, jour)) is (jour.weekday() < 5)
    for jour in (date(annee, 1, 6), date(annee, 1, 7), date(annee, 1, 8), date(annee, 2, 28)):
        assert bool(_ouvertes_en(h, jour)) is (jour.weekday() < 5)
    # EnergyPlus joue une année ordinaire dont le 1er mars tombe le même jour ; janvier et février se rattrapent.
    jouee = horloges.annee_jouee(annee)
    assert jouee % 4 != 0 and date(jouee, 3, 1).weekday() == date(annee, 3, 1).weekday()
    assert h.jours_ouvres_avant_mars() == (1, 2, 3, 4, 5) and _annee(2019).jours_ouvres_avant_mars() == ()
    assert "bissextile" in h.dits[-1]


def test_le_runperiod_prend_l_annee_jouee_et_reste_tel_quel_en_2017():
    from honeybee_energy.simulation.parameter import SimulationParameter

    texte = SimulationParameter().to_idf()
    assert _annee(2017).au_calendrier(texte) == texte
    for annee, jouee, jour in ((2019, 2019, "Tuesday"), (2022, 2022, "Saturday"), (2024, 2019, "Tuesday")):
        parametres = SimulationParameter()
        _annee(annee).regler(parametres)
        bloc = _annee(annee).au_calendrier(parametres.to_idf()).split("RunPeriod,", 1)[1].split(";")[0]
        assert bloc.count(f" {jouee},") == 2 and f" {jour}," in bloc and "2017" not in bloc


def test_le_defaut_est_la_convention_sur_l_annee_type_et_l_annee_de_la_meteo_sinon(monkeypatch):
    assert horloges.annee_par_defaut(None, None, "l'année type mêle 12 mois de 12 années")[0] == 2017
    annee, origine = horloges.annee_par_defaut(None, 2022, "année 2022")
    assert annee == 2022 and "[D]" in origine
    assert horloges.annee_par_defaut(2019, 2022, "année 2022") == (2019, "donnée dans l'étude, [lieu] "
                                                                         "annee_du_calendrier [D]")
    monkeypatch.setattr(horloges, "CALENDRIER_DE_LA_METEO", False)
    assert horloges.annee_par_defaut(None, 2022, "année 2022")[0] == horloges.ANNEE_DE_CONVENTION == 2017
    assert "convention" in _paris().dits[-1] and "dimanche" in _paris().dits[-1]


def test_l_annee_d_un_fichier_meteo_donne(tmp_path):
    def fichier(annees, jour):
        en_tete = ["LOCATION,x,,,,,44.8,-0.6,1.0,10"] + ["X"] * 6 + [f"DATA PERIODS,1,1,Data,{jour}, 1/ 1,12/31"]
        chemin = tmp_path / f"m_{len(annees)}_{jour}.epw"
        chemin.write_text("\n".join(en_tete + [f"{a},1,1,1,0,x" for a in annees]) + "\n", encoding="utf-8")
        return chemin

    assert horloges.annee_d_un_fichier(fichier([2022] * 3, "Saturday"))[0] == 2022
    assert horloges.annee_d_un_fichier(fichier([2022] * 3, "Thursday"))[0] is None       # l'en-tête d'une autre année
    assert horloges.annee_d_un_fichier(fichier([2005, 2012, 2009], "Thursday"))[0] is None    # une année type


def test_l_annee_du_calendrier_se_lit_et_se_controle(tmp_path):
    from rayflect import etude

    assert etude.Etude(batiment={"longueur_m": 10.0}).annee_du_calendrier is None
    fichier = tmp_path / "etude.toml"
    fichier.write_text('[batiment]\nlongueur_m = 20.0\n[lieu]\nlatitude = 44.8\nlongitude = -0.6\n'
                       'annee_du_calendrier = 2019\n', encoding="utf-8")
    assert etude.lire(fichier).annee_du_calendrier == 2019
    for faux in (1800, 2019.5, True, "2019"):
        with pytest.raises(etude.EtudeInvalide, match="annee_du_calendrier"):
            etude.Etude(batiment={"longueur_m": 10.0}, annee_du_calendrier=faux)


def test_le_defaut_d_une_etude_sous_climat_2022_est_2022_et_sous_l_annee_type_la_convention(tmp_path):
    from rayflect import etude
    from rayflect.io import climats

    def annee(meteo_donnee, autre, donnee=None):
        return horloges.annee_par_defaut(donnee, *etude.annee_de_la_meteo(meteo_donnee, autre))

    assert annee(None, None) == (2017, "la convention de Honeybee : l'année type mêle 12 mois de 12 années, aucun "
                                       "calendrier réel ne lui correspond [H]")
    assert annee(None, climats.Climat(tmp_path / "x.epw", "année 2022", [], 2022))[0] == 2022
    assert annee(None, climats.Climat(tmp_path / "x.epw", "l'été 2022 en 2040-2049", [], 2022))[0] == 2022
    assert annee(None, climats.Climat(tmp_path / "x.epw", "climat 2040-2049"))[0] == 2017      # l'année type déformée
    assert annee(None, climats.Climat(tmp_path / "x.epw", "année 2022", [], 2022), donnee=2019)[0] == 2019

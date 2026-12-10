"""Les systèmes de chauffage et de climatisation (rayflect.systemes), sans EnergyPlus : des heures écrites à la main.

Ce qui est vérifié : un sens physique (un plancher rend plus qu'un radiateur, une chaudière trop grande rend moins, un
bâtiment isolé demande une PAC plus petite, une heure chaude baisse l'EER), le réglage du niveau sur la référence, les
valeurs des tableaux de la 3CL recopiées, et qu'une étude qui garde les anciennes clés rend les mêmes chiffres.
"""

import pytest

from rayflect import energie, resultats, systemes

HEURES = 8760


def _annee(t_hiver=-5.0, t_ete=30.0):
    """Une année grossière : 4 000 heures d'hiver de -5 à 15 °C, le reste doux ou chaud."""
    t, chauffage, froid = [], [], []
    for h in range(HEURES):
        if h < 4000:
            dehors = t_hiver + 20.0 * (h % 100) / 100.0
            t.append(dehors)
            chauffage.append(max(0.0, 0.5 * (16.0 - dehors)))
            froid.append(0.0)
        elif h < 6000:
            dehors = 20.0 + (t_ete - 20.0) * (h % 50) / 50.0
            t.append(dehors)
            chauffage.append(0.0)
            froid.append(max(0.0, 0.3 * (dehors - 20.0)))
        else:
            t.append(17.0)
            chauffage.append(0.0)
            froid.append(0.0)
    return t, chauffage, froid


def _horaires(chauffage, froid):
    return {"chauffage": chauffage, "froid": froid, "par_piece": {"0 | RDC | S": 5.0}, "par_niveau": {"RDC": 5.0}}


def _calculer(chauffage, installation, facteur_isole=0.6, base_c=-7.0, climatise=False):
    t, ch, fr = _annee()
    isole = [q * facteur_isole for q in ch]
    horaires = {"tel quel": _horaires(ch, fr), "isolé": _horaires(isole, fr)}
    puissances = {"tel quel": 0.5 * (16.0 - base_c), "isolé": 0.5 * (16.0 - base_c) * facteur_isole}
    return systemes.calculer(chauffage, installation, ["tel quel", "isolé"], horaires, puissances, t, base_c, "H2c",
                             "1975_1988", climatise)


# ---------------------------------------------------------------------------------------------------------------
# Rien ne change pour une étude qui ne demande rien.
# ---------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("cle", list(energie.SYSTEMES_DE_CHAUFFAGE))
def test_les_anciennes_cles_gardent_leurs_chiffres(cle):
    config = energie.Energie(cle)
    assert not config.detaille
    prix = {"gaz": energie.Prix(0.1, "donné"), "electricite": energie.Prix(0.2, "donné")}
    attendu_ch = 9000.0 / energie.SYSTEMES_DE_CHAUFFAGE[cle][1]
    compte = energie.bilan(9000.0, 3000.0, config, prix)
    assert compte["chauffage_kwh"] == round(attendu_ch)
    assert compte["climatisation_kwh"] == round(3000.0 / energie.RENDEMENT_CLIMATISATION)
    assert energie.justification(config, prix, True)[0].startswith("chauffage : ")


def test_un_rendement_donne_a_bilan_passe_avant_celui_de_la_config():
    config = energie.Energie("gaz")
    assert energie.bilan(9000.0, 0.0, config, {}, 0.75)["chauffage_kwh"] == 12000
    assert energie.bilan(9000.0, 0.0, config, {})["chauffage_kwh"] == 10000


# ---------------------------------------------------------------------------------------------------------------
# Ce que l'étude peut écrire, et ce qu'elle ne peut pas.
# ---------------------------------------------------------------------------------------------------------------

def test_une_cle_inconnue_de_l_installation_est_refusee():
    with pytest.raises(energie.EnergieInvalide, match="clés inconnues : puissance"):
        energie.Energie("pac_air_eau", installation={"puissance": 8})


def test_les_contradictions_sont_refusees():
    with pytest.raises(energie.EnergieInvalide, match="calcule son rendement"):
        energie.Energie("pac_air_eau", rendement_chauffage=3.0)
    with pytest.raises(energie.EnergieInvalide, match="ne vaut qu'avec un générateur décrit"):
        energie.Energie("gaz", installation={"emetteur": "radiateurs"})
    with pytest.raises(energie.EnergieInvalide, match="chauffe par"):
        energie.Energie("pac_air_air", installation={"emetteur": "radiateurs"})
    with pytest.raises(energie.EnergieInvalide, match="climatiseur inconnu"):
        energie.Energie("gaz", installation={"climatiseur": "fenetre"})
    with pytest.raises(energie.EnergieInvalide, match="calcule son rendement"):
        energie.Energie("gaz", rendement_climatisation=3.0, installation={"climatiseur": "split"})


def test_un_climatiseur_decrit_marche_avec_une_ancienne_cle_de_chauffage():
    config = energie.Energie("gaz", installation={"climatiseur": "split", "seer": 5.0})
    assert config.detaille and config.energie_de_chauffage == "gaz"
    assert config.rendement_de_chauffage == 0.90                # le gaz garde son rendement fixe


def test_le_rendement_d_un_generateur_decrit_ne_se_lit_qu_apres_le_calcul():
    config = energie.Energie("pac_air_eau")
    assert config.energie_de_chauffage == "electricite"
    with pytest.raises(energie.EnergieInvalide, match="pas avant"):
        config.rendement_de_chauffage
    config.retenir(2.9, None)
    assert config.rendement_de_chauffage == 2.9


# ---------------------------------------------------------------------------------------------------------------
# Les tableaux et les lois recopiés.
# ---------------------------------------------------------------------------------------------------------------

def test_les_valeurs_de_la_3cl_sont_celles_du_texte():
    assert systemes.RD_EAU[("individuel", "basse")] == (0.91, 0.95)
    assert systemes.RD_EAU[("collectif", "haute")] == (0.85, 0.87)
    assert systemes.EMETTEURS["plancher_chauffant"][0] == 1.0
    assert systemes.scop_3cl("pac_air_eau", "radiateurs", 2018, "H2c") == 2.8
    assert systemes.scop_3cl("pac_air_eau", "plancher_chauffant", 2018, "H3") == 3.8
    assert systemes.scop_3cl("pac_air_air", "soufflage", 2020, "H1a") == 3.0
    assert systemes.eer_3cl(None, 2020, "H2") == (pytest.approx(0.95 * 6.7), "0,95 × SEER par défaut de la 3CL (6.7)")
    assert systemes.eer_3cl(None, 2005, "H2")[0] == 3.6       # avant 2008, la valeur est déjà un EER
    assert sum(systemes.PONDERATIONS) == pytest.approx(1.0)


def test_la_loi_de_ruhnau_et_ses_lois_d_eau():
    # radiateurs par -10 °C : départ 50 °C, écart 60 K, (6,08 - 5,4 + 1,8) × 0,85
    assert systemes.cop_air_eau(-10.0, systemes.depart_ruhnau("radiateurs", -10.0)) == pytest.approx(2.108)
    # l'écart ne descend pas sous 15 K
    assert systemes.cop_air_eau(30.0, 25.0) == systemes.cop_air_eau(10.0, 25.0)
    # la loi droite retrouve celles de l'article pour une base de -10 °C
    for t in (-10.0, 0.0, 12.0):
        assert systemes.depart_par_loi_droite(t, 50.0, -10.0) == pytest.approx(40.0 - t)
        assert systemes.depart_par_loi_droite(t, 35.0, -10.0) == pytest.approx(30.0 - 0.5 * t)


def test_la_matrice_de_la_th_bce_est_celle_du_texte():
    # Th-BCE 2020 tableaux 151 et 152 (2012 : tableaux 132 et 133) : puissance fournie = Pabs × COP, pivot 7 °C / 35 °C
    f = systemes.puissance_relative_air_eau
    assert f(7.0, 35.0) == pytest.approx(1.0)
    assert f(-7.0, 35.0) == pytest.approx(0.86 * 0.50)
    assert f(2.0, 35.0) == pytest.approx(0.95 * 0.80)
    assert f(-15.0, 35.0) == pytest.approx(0.86 * 0.92 * 0.50 * 0.80)
    assert f(7.0, 45.0) == pytest.approx(0.9 * 0.8)
    assert f(7.0, 55.0) == pytest.approx(0.9 * 0.915 * 0.8 * 0.8)
    assert f(7.0, 25.0) == pytest.approx(1.09 * 1.10)
    assert f(-7.0, 35.0, plus_de_100_kw=True) == pytest.approx(0.86 * 0.60)
    # interpolation bilinéaire de Pabs et du COP, chacun ; hors de la matrice, la valeur du bord (p. 811)
    pabs = 0.86 * 0.9 + (0.95 - 0.86) * 0.9 * 2 / 9
    cop = 0.5 * 0.8 + (0.8 - 0.5) * 0.8 * 2 / 9
    assert f(-5.0, 45.0) == pytest.approx(pabs * cop)
    assert f(-25.0, 80.0) == f(-15.0, 65.0)


def test_la_regression_sur_machines_certifiees_et_son_domaine():
    # hplib, groupe 4 « Generic_average », recalculée et rapportée à 7 °C / 35 °C
    g = systemes.puissance_relative_air_eau_mesuree
    for (t, d), attendu in {(-7.0, 35.0): 0.630, (-5.0, 35.0): 0.680, (2.0, 35.0): 0.861, (-15.0, 35.0): 0.445,
                            (-7.0, 55.0): 0.468, (-5.0, 45.0): 0.627}.items():
        assert g(t, d) == pytest.approx(attendu, abs=0.001)
    # la convention de la Th-BCE est un majorant de la puissance requise : la machine y rend toujours moins
    for t in (-15.0, -7.0, -5.0, 2.0):
        for d in (35.0, 45.0, 55.0):
            assert g(t, d) > systemes.puissance_relative_air_eau(t, d, True)
    # la régression seule s'arrête au bord de son domaine
    assert g(-5.0, 30.0) == g(-5.0, 35.0) and g(-5.0, 65.0) == g(-5.0, 55.0) and g(-20.0, 45.0) == g(-15.0, 45.0)


def test_hors_du_domaine_mesure_la_valeur_par_defaut_reste_du_cote_prudent():
    d, g, c = (systemes.puissance_relative_air_eau_par_defaut, systemes.puissance_relative_air_eau_mesuree,
               systemes.puissance_relative_air_eau)
    # dedans : la régression seule (l'exemple des systèmes, 45 °C par -5 °C, ne change pas : 90,36 et 75,89 kW)
    assert d(-5.0, 45.0) == d(-5.0, 45.0, True) == g(-5.0, 45.0) == pytest.approx(0.627, abs=0.001)
    chaine = 0.95 * 0.95 * 0.95
    assert round(48.58 / chaine / d(-5.0, 45.0), 2) == 90.36 and round(40.80 / chaine / d(-5.0, 45.0), 2) == 75.89
    # au bord de 55 °C, la régression ; au-delà, la convention, plafonnée par le bord : un saut assumé
    assert d(-5.0, 55.0) == g(-5.0, 55.0) == pytest.approx(0.526, abs=0.001)
    assert d(-5.0, 55.5) == c(-5.0, 55.5) == pytest.approx(0.259, abs=0.001)
    assert d(-5.0, 65.0) == c(-5.0, 65.0) == pytest.approx(0.191, abs=0.001)
    assert d(-5.0, 65.0, True) == c(-5.0, 65.0, True) == pytest.approx(0.218, abs=0.001)
    # sous -15 °C dehors, de même
    assert d(-20.0, 45.0) == c(-20.0, 45.0) == c(-15.0, 45.0) == pytest.approx(0.228, abs=0.001)
    # du côté prudent (départ sous 35 °C, plus de 20 °C dehors), la valeur du bord reste
    assert d(-5.0, 30.0) == g(-5.0, 35.0) and d(25.0, 35.0) == g(20.0, 35.0)
    # jamais plus que la valeur du bord, partout au-delà
    for t in (-25.0, -15.5, -5.0, 2.0, 7.0, 15.0):
        for dep in (56.0, 60.0, 65.0, 80.0):
            assert d(t, dep) <= g(t, dep) and d(t, dep, True) <= g(t, dep)
    assert systemes.hors_du_domaine_mesure(-5.0, 45.0) is None
    assert "sous 35 °C" in systemes.hors_du_domaine_mesure(-5.0, 32.5)
    for t, dep in ((-5.0, 65.0), (-20.0, 45.0)):
        assert "la convention de la Th-BCE la remplace" in systemes.hors_du_domaine_mesure(t, dep)


def test_les_courbes_d_energyplus_valent_1_au_point_nominal():
    assert systemes.puissance_relative_pac(8.33) == pytest.approx(1.0, abs=0.003)
    assert systemes.eir_chaud_pac_air_air(8.33) == pytest.approx(1.0, abs=0.003)
    assert systemes.eir_froid("split", 35.0) == pytest.approx(1.0, abs=0.003)
    assert systemes.eir_froid("eau_glacee", 35.0) == pytest.approx(1.0, abs=0.005)


# ---------------------------------------------------------------------------------------------------------------
# Le sens physique.
# ---------------------------------------------------------------------------------------------------------------

def test_un_plancher_rend_plus_que_des_radiateurs():
    radiateurs = _calculer("pac_air_eau", systemes.Installation(emetteur="radiateurs"))
    plancher = _calculer("pac_air_eau", systemes.Installation(emetteur="plancher_chauffant"))
    cop = lambda r: r["resultats"]["scenarios"]["tel quel"]["chauffage"]["cop_saisonnier"]  # noqa: E731
    assert cop(plancher) > cop(radiateurs) > 1.5
    # sans SCOP donné, le niveau est celui de la 3CL (H2, posée en 2015 ou après) ; Ruhnau ne donne que la forme
    assert cop(radiateurs) == pytest.approx(2.8, abs=0.01) and cop(plancher) == pytest.approx(3.2, abs=0.01)


def test_isoler_baisse_la_pac_requise_et_la_machine_reste_celle_de_la_reference():
    rendu = _calculer("pac_air_eau", None)["resultats"]["scenarios"]
    ref, isole = rendu["tel quel"], rendu["isolé"]
    assert isole["chauffage"]["puissance_requise_kw"] < ref["chauffage"]["puissance_requise_kw"]
    assert isole["ecart_jour_de_base_kw"] < 0 and ref["ecart_jour_de_base_kw"] == 0
    assert isole["chauffage"]["puissance_generateur_kw"] == ref["chauffage"]["puissance_generateur_kw"]
    assert ref["chauffage"]["appoint_kwh"] == 0 and ref["chauffage"]["temperature_de_bivalence_c"] is None


BESOIN_DE_BASE = 0.5 * (16.0 + 7.0) / (0.95 * 0.95 * 0.95)      # radiateurs, réseau individuel isolé, robinets
DEPART_DE_BASE = 47.0                                            # radiateurs 40 - T, par -7 °C


def test_la_pac_air_eau_requise_suit_les_machines_certifiees_et_dit_la_convention():
    rendu = _calculer("pac_air_eau", None)
    ref = rendu["resultats"]["scenarios"]["tel quel"]["chauffage"]
    assert systemes.depart_ruhnau("radiateurs", -7.0) == DEPART_DE_BASE
    assert ref["puissance_requise_kw"] == pytest.approx(
        BESOIN_DE_BASE / systemes.puissance_relative_air_eau_mesuree(-7.0, DEPART_DE_BASE), abs=0.01)
    assert ref["puissance_requise_par_convention_kw"] == pytest.approx(
        BESOIN_DE_BASE / systemes.puissance_relative_air_eau(-7.0, DEPART_DE_BASE), abs=0.01)
    assert ref["puissance_requise_kw"] < ref["puissance_requise_par_convention_kw"]
    assert ref["puissance_generateur_kw"] == ref["puissance_requise_kw"] and ref["appoint_kwh"] == 0
    assert any("hplib" in d for d in rendu["dits"]) and any("majorant" in d for d in rendu["dits"])
    lignes = "\n".join(systemes.dire(rendu["resultats"], ["tel quel", "isolé"], {"tel quel": "a", "isolé": "b"}))
    assert "par convention, faute d'essai, kW" in lignes and "hplib" in lignes
    air_air = _calculer("pac_air_air", None)["resultats"]["scenarios"]["tel quel"]["chauffage"]
    assert air_air["puissance_requise_par_convention_kw"] is None


def test_la_convention_se_prend_pour_le_calcul_par_une_cle():
    rendu = _calculer("pac_air_eau", systemes.Installation(puissance_par_la_convention=True))
    ref = rendu["resultats"]["scenarios"]["tel quel"]["chauffage"]
    assert ref["puissance_requise_kw"] == ref["puissance_requise_par_convention_kw"] == pytest.approx(
        BESOIN_DE_BASE / systemes.puissance_relative_air_eau(-7.0, DEPART_DE_BASE), abs=0.01)
    assert ref["appoint_kwh"] == 0
    lignes = "\n".join(systemes.dire(rendu["resultats"], ["tel quel"], {"tel quel": "a"}))
    assert "prise pour le calcul" in lignes and "par convention, faute d'essai, kW" not in lignes
    with pytest.raises(systemes.SystemeInvalide, match="l'une ou l'autre"):
        systemes.Installation.lire({"puissance_par_la_convention": True, "puissance_par_la_courbe_air_air": True},
                                   "pac_air_eau")
    with pytest.raises(systemes.SystemeInvalide, match="air-eau"):
        systemes.Installation.lire({"puissance_par_la_convention": True}, "pac_air_air")


def test_l_heure_suit_la_meme_loi_que_la_puissance_requise():
    # la machine des machines certifiées, jouée par la convention : elle manque de puissance par grand froid
    mesuree = _calculer("pac_air_eau", None)["resultats"]["scenarios"]["tel quel"]["chauffage"]
    p7 = mesuree["puissance_requise_kw"]
    convention = _calculer("pac_air_eau", systemes.Installation(puissance_generateur_kw=p7,
                                                                puissance_par_la_convention=True))
    ref = convention["resultats"]["scenarios"]["tel quel"]["chauffage"]
    assert ref["appoint_kwh"] > 0 and ref["temperature_de_bivalence_c"] > -7.0
    meme = _calculer("pac_air_eau", systemes.Installation(puissance_generateur_kw=p7))
    assert meme["resultats"]["scenarios"]["tel quel"]["chauffage"]["appoint_kwh"] == 0


def test_un_plancher_sous_35_degres_reste_dans_la_valeur_du_bord():
    rendu = _calculer("pac_air_eau", systemes.Installation(emetteur="plancher_chauffant"))
    ref = rendu["resultats"]["scenarios"]["tel quel"]["chauffage"]
    besoin = 0.5 * (16.0 + 7.0) / (1.0 * 0.95 * 0.95)          # plancher : Re 1, Rd basse température, Rr 0,95
    assert systemes.depart_ruhnau("plancher_chauffant", -7.0) == 33.5
    assert ref["puissance_requise_kw"] == pytest.approx(
        besoin / systemes.puissance_relative_air_eau_mesuree(-7.0, 35.0), abs=0.01)
    assert ref["appoint_kwh"] == 0 and ref["cop_saisonnier"] == pytest.approx(3.2, abs=0.01)
    assert any("sous 35 °C" in d for d in rendu["dits"])


def test_des_radiateurs_anciens_a_65_degres_prennent_la_convention():
    rendu = _calculer("pac_air_eau", systemes.Installation(temperature_de_depart_c=65.0))
    ref = rendu["resultats"]["scenarios"]["tel quel"]["chauffage"]
    besoin = 0.5 * (16.0 + 7.0) / (0.95 * 0.92 * 0.95)        # réseau d'eau chaude à 65 °C ou plus : Rd 0,92
    assert ref["puissance_requise_kw"] == pytest.approx(besoin / systemes.puissance_relative_air_eau(-7.0, 65.0), abs=0.01)
    assert ref["puissance_requise_kw"] == ref["puissance_requise_par_convention_kw"]
    assert ref["appoint_kwh"] == 0
    assert any("la convention de la Th-BCE la remplace" in d for d in rendu["dits"])


def test_un_dehors_sous_moins_15_degres_prend_la_convention():
    rendu = _calculer("pac_air_eau", systemes.Installation(emetteur="plancher_chauffant"), base_c=-20.0)
    ref = rendu["resultats"]["scenarios"]["tel quel"]["chauffage"]
    depart = systemes.depart_ruhnau("plancher_chauffant", -20.0)      # 40 °C
    besoin = 0.5 * (16.0 + 20.0) / (1.0 * 0.95 * 0.95)
    assert ref["puissance_requise_kw"] == pytest.approx(besoin / systemes.puissance_relative_air_eau(-20.0, depart),
                                                        abs=0.01)
    assert any("-20 °C dehors, sous -15 °C" in d for d in rendu["dits"])


def test_l_ancienne_courbe_air_air_se_retrouve_par_une_cle():
    rendu = _calculer("pac_air_eau", systemes.Installation(puissance_par_la_courbe_air_air=True))
    ref = rendu["resultats"]["scenarios"]["tel quel"]["chauffage"]
    rapport = systemes.puissance_relative_pac(7.0) / systemes.puissance_relative_pac(-7.0)
    assert ref["puissance_requise_kw"] == round(BESOIN_DE_BASE * rapport, 2)
    assert ref["puissance_requise_par_convention_kw"] is not None     # la convention reste dite
    assert "l'ancien calcul" in "\n".join(systemes.dire(rendu["resultats"], ["tel quel"], {"tel quel": "a"}))
    with pytest.raises(systemes.SystemeInvalide, match="air-eau"):
        systemes.Installation.lire({"puissance_par_la_courbe_air_air": True}, "pac_air_air")


def test_au_dela_de_100_kw_la_colonne_des_grosses_machines():
    t, ch, fr = _annee()
    chaine = 0.95 * 0.95 * 0.95
    petite, grosse = (systemes.puissance_relative_air_eau(-7.0, DEPART_DE_BASE, g) for g in (False, True))

    def par_convention(besoin):
        p = besoin * chaine
        horaires = {"a": _horaires([q * p / 11.5 for q in ch], fr)}
        rendu = systemes.calculer("pac_air_eau", None, ["a"], horaires, {"a": p}, t, -7.0, "H2c", "1975_1988", False)
        return rendu["resultats"]["scenarios"]["a"]["chauffage"]["puissance_requise_par_convention_kw"]

    assert par_convention(20.0) == pytest.approx(20.0 / petite, abs=0.01) and 20.0 / petite < 100.0
    assert par_convention(40.0) == pytest.approx(40.0 / grosse, abs=0.01) and 40.0 / grosse > 100.0
    assert 32.0 / petite > 100.0 > 32.0 / grosse                                # ni l'une ni l'autre ne tient
    assert par_convention(32.0) == 100.0


def test_une_pac_trop_petite_appelle_l_appoint_et_dit_sa_bivalence():
    rendu = _calculer("pac_air_eau", systemes.Installation(puissance_generateur_kw=5.0))["resultats"]["scenarios"]
    ref = rendu["tel quel"]["chauffage"]
    assert ref["appoint_kwh"] > 0 and 0 < ref["part_sans_appoint"] < 1
    assert -7.0 < ref["temperature_de_bivalence_c"] < 16.0
    assert rendu["isolé"]["chauffage"]["appoint_kwh"] < ref["appoint_kwh"]


def test_le_scop_donne_regle_le_niveau_sur_la_reference():
    for chauffage, emetteur in (("pac_air_air", "soufflage"), ("pac_air_eau", "radiateurs")):
        rendu = _calculer(chauffage, systemes.Installation(emetteur=emetteur, scop=3.4))["resultats"]["scenarios"]
        assert rendu["tel quel"]["chauffage"]["cop_saisonnier"] == pytest.approx(3.4, abs=0.01)
    defaut = _calculer("pac_air_air", None)["resultats"]["scenarios"]["tel quel"]["chauffage"]
    assert defaut["cop_saisonnier"] == pytest.approx(3.0, abs=0.01)       # 3CL, H2, posée en 2015 ou après


def test_une_chaudiere_trop_grande_rend_moins():
    rendu = _calculer("chaudiere_gaz_condensation", systemes.Installation(annee_du_generateur=2010))
    ref, isole = rendu["resultats"]["scenarios"]["tel quel"], rendu["resultats"]["scenarios"]["isolé"]
    assert isole["chauffage"]["generation"] < ref["chauffage"]["generation"]
    assert ref["chauffage"]["puissance_generateur_kw"] == pytest.approx(round(1.2 / 0.95 ** 3 * 11.5, 1))
    # condensation au-dessus de standard, standard au-dessus de classique
    standard = _calculer("chaudiere_gaz_standard", systemes.Installation(annee_du_generateur=2010))
    classique = _calculer("chaudiere_gaz_classique", systemes.Installation(annee_du_generateur=1980))
    rg = lambda r: r["resultats"]["scenarios"]["tel quel"]["chauffage"]["generation"]  # noqa: E731
    assert rg(rendu) > rg(standard) > rg(classique)


def test_une_chaudiere_hors_de_sa_periode_est_refusee():
    with pytest.raises(systemes.SystemeInvalide, match="1900 à 1990"):
        _calculer("chaudiere_gaz_classique", systemes.Installation(annee_du_generateur=2010))


def test_l_effet_joule_et_le_reseau_de_chaleur_suivent_la_3cl():
    joule = _calculer("effet_joule", systemes.Installation(emetteur="panneaux_rayonnants"))
    ch = joule["resultats"]["scenarios"]["tel quel"]["chauffage"]
    assert ch["rendement_saisonnier"] == pytest.approx(0.97 * 0.99, abs=1e-3)
    reseau = _calculer("sous_station", systemes.Installation(emetteur="radiateurs", reseau="collectif"))
    ch = reseau["resultats"]["scenarios"]["tel quel"]["chauffage"]
    # émetteurs de 1988 à 70 °C : réseau collectif haute température isolé 0,87 ; Re 0,95 ; Rr 0,95 ; Rg 0,97
    assert ch["rendement_saisonnier"] == pytest.approx(0.97 * 0.95 * 0.87 * 0.95, abs=1e-3)


def test_la_climatisation_suit_le_dehors_et_son_niveau_la_3cl():
    rendu = _calculer("gaz", systemes.Installation(climatiseur="split"), climatise=True)
    clim = rendu["resultats"]["scenarios"]["tel quel"]["climatisation"]
    assert clim["eer_saisonnier"] == pytest.approx(0.95 * 6.7, abs=0.01)
    assert rendu["resultats"]["scenarios"]["tel quel"]["chauffage"] is None
    assert rendu["rendements"]["tel quel"][0] is None             # le gaz garde le rendement de rayflect.energie
    chaud = [systemes.eir_froid("split", t) for t in (25.0, 30.0, 35.0, 40.0)]
    assert chaud == sorted(chaud)                                # plus il fait chaud, plus le kWh de froid coûte
    eau = [systemes.eir_froid("eau_glacee", t) for t in (25.0, 30.0, 35.0, 40.0)]
    assert eau == sorted(eau)


def test_un_climatiseur_sans_climatisation_est_dit_ignore():
    rendu = _calculer("gaz", systemes.Installation(climatiseur="vrv"), climatise=False)
    assert rendu["resultats"]["scenarios"]["tel quel"]["climatisation"] is None
    assert any("ignoré" in d for d in rendu["dits"])


def test_ce_qui_est_rendu_suit_le_format_des_resultats():
    rendu = _calculer("pac_air_eau", systemes.Installation(climatiseur="eau_glacee"), climatise=True)["resultats"]
    schema = resultats.lire_le_schema()
    erreurs = []
    resultats._controler(rendu, schema["properties"]["systemes"], schema, "systemes", erreurs)
    assert erreurs == []
    assert systemes.dire(rendu, ["tel quel", "isolé"], {"tel quel": "A", "isolé": "B"})

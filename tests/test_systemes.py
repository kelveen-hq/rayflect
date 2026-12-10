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

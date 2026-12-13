"""Essais rapides des calculs par phase des maisons jumelles (chauffe constante, occupants 1) : sans données ni
EnergyPlus."""

import math
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "verification"))
import maisons_jumelles_phases as C  # noqa: E402


# La ligne EPW, l'année complétée, la rosée et le calage de l'heure : tests/test_meteo_mesuree.py.
def _station(t_c=1.0, **autres):
    ligne = {c: 1.0 for c in C.COLONNES_METEO}
    ligne.update({"AmbientAirTemperature": t_c, "Pressure_Atmosphere": 930.0, "SnowHight": 25.0}, **autres)
    return ligne


def test_mesures_du_site_dans_les_unites_de_rayflect():
    t = datetime(2018, 12, 8, 1)
    rendu = C.mesures_du_site({t: _station(), t + timedelta(hours=1): _station(SnowHight=None)}, {t: 0.8})
    assert rendu[t]["pression_hpa"] == 930.0 and rendu[t]["neige_cm"] == pytest.approx(2.5) and rendu[t]["albedo"] == 0.8
    suivante = rendu[t + timedelta(hours=1)]
    assert suivante["neige_cm"] == 0.0 and suivante["albedo"] == C.ALBEDO_HERBE
    assert set(C.meteo_mesuree.REQUISES) <= set(rendu[t])


def test_la_meteo_du_cas_par_repli(tmp_path):
    """Le cas écrit son fichier par rayflect.io.meteo_mesuree, sans ERA5 ici : le repli, l'en-tête de N2."""
    t = datetime(2018, 12, 8, 13)
    rendu = C.ecrire_la_meteo({t: _station(Radiation_Global=200.0, Radiation_Diffuse=100.0)}, {}, tmp_path,
                              completer=False)
    texte = rendu.chemin.read_text(encoding="utf-8").splitlines()
    assert rendu.chemin.name == "n2.epw" and rendu.heures_mesurees == 1 and len(texte) == 8 + 8760
    assert texte[0].startswith("LOCATION,Holzkirchen N2,BY,DEU,") and texte[0].split(",")[8] == "1.0"
    assert C.instant_de_rang(0) == datetime(2018, 1, 1, 1)


def test_moyenne_ponderee_des_pieces():
    assert C.moyenne_ponderee({"a": 20.0, "b": 23.0}, {"a": 2.0, "b": 1.0}) == pytest.approx(21.0)
    assert C.moyenne_ponderee({"a": None, "b": 23.0}, {"a": 2.0, "b": 1.0}) == pytest.approx(23.0)
    assert C.moyenne_ponderee({"a": None}, {"a": 2.0}) is None


def test_temperatures_par_niveau():
    t = datetime(2018, 12, 10, 12)
    ligne = {f"n2_aroom_{p}_110_AT": 20.0 for p in C.NIVEAUX["rdc"]}
    ligne["n2_aroom_living_110_AT"] = 22.0
    ligne.update({f"n2_aroom_{p}_110_AT": 30.0 for p in C.NIVEAUX["combles"]})
    rendu = C.temperatures_par_niveau({t: ligne})
    aire_rdc = sum(C.POIDS[p] for p in C.NIVEAUX["rdc"])
    assert rendu["rdc"][t] == pytest.approx(20.0 + 2.0 * C.POIDS["living"] / aire_rdc)
    assert rendu["combles"][t] == pytest.approx(30.0)


def test_chauffage_mesure_par_niveau():
    debut = datetime(2018, 12, 10)
    n2 = {debut + timedelta(hours=h): {"n2_aroom_living_heat_elP": 1000.0, "n2_aroom_child1_heat_elP": 500.0}
          for h in range(0, 4)}
    rendu = C.chauffage_mesure(n2, debut, debut + timedelta(hours=3))
    assert rendu == {"rdc": pytest.approx(3.0), "combles": pytest.approx(1.5)}


def test_regression_redonne_htc_et_ouverture():
    """P = HTC ΔT - A S, exactement : la régression de P/ΔT sur S/ΔT redonne HTC et A."""
    ti = [21.0] * 6
    te = [-5.0, -2.0, 0.0, 3.0, -8.0, 1.0]
    s = [0.0, 120.0, 300.0, 50.0, 0.0, 400.0]
    p = [100.0 * (a - b) - 8.0 * x for a, b, x in zip(ti, te, s)]
    r = C.regression_htc(p, ti, te, s)
    assert r["htc"] == pytest.approx(100.0) and r["ouverture_m2"] == pytest.approx(8.0) and r["points"] == 6


def test_journalier_garde_les_jours_complets():
    debut = datetime(2018, 12, 10, 1)
    instants = [debut + timedelta(hours=h) for h in range(30)]
    (moyennes,) = C.journalier(instants, list(range(30)))
    assert moyennes == [pytest.approx(11.5)]


def test_delta_u_dans_l_isolant():
    couches = [("brique", 0.30, 0.22, 800.0, 1000.0), ("laine", 0.12, 0.04, 80.0, 840.0)]
    u = C.u_des_couches(couches, 0.13, 0.04)
    nouvelles = C.avec_delta_u(couches, 0.05, 0.13, 0.04)
    assert C.u_des_couches(nouvelles, 0.13, 0.04) == pytest.approx(u + 0.05)
    assert nouvelles[0] == couches[0] and nouvelles[1][1] == couches[1][1]
    with pytest.raises(ValueError):
        C.avec_delta_u(couches, 10.0, 0.13, 0.04)


def test_toit_redonne_le_u_du_classeur():
    assert C.u_des_couches(C.toit_du_classeur(), 0.10, 0.04) == pytest.approx(0.216)


def test_chaque_pont_a_sa_zone_et_rien_ne_se_perd():
    total = sum(q * v for g, _l, q, _u, v, _s, _c in C.mj.description(C.mj.U_CLASSEUR) if g.startswith("ponts"))
    par_zone = C.ponts_par_zone()
    assert sum(par_zone.values()) == pytest.approx(total)
    assert C.zones_du_pont("angles est, 1 de chaque") and C.zones_du_pont("faîtage (TM-01)") == [("combles", 1.0)]


def test_les_phases_et_la_chauffe_inchangee():
    assert C.CHAUFFE.debut == datetime(2018, 12, 7, 18) and C.CHAUFFE.fin == datetime(2018, 12, 19, 9)
    assert C.DEBUT_VERDICT == datetime(2018, 12, 10, 18) and not C.CHAUFFE.enjambe
    o = C.OCCUPANTS_1
    assert (o.debut, o.fin, o.enjambe) == (datetime(2018, 12, 19, 9), datetime(2019, 2, 1, 10, 30), True)
    assert C.instants_du_calcul(C.CHAUFFE) == C.meteo_mesuree.instants_de_l_annee(2018)


def test_les_instants_d_un_calcul_qui_passe_le_31_decembre():
    instants = C.instants_du_calcul(C.OCCUPANTS_1)
    assert len(instants) == 8760 and instants[0] == datetime(2019, 1, 1, 1)
    assert instants[-1] == datetime(2019, 1, 1, 0)            # l'heure du 31/12 de 23 h à 24 h est de 2018
    assert datetime(2018, 11, 1, 1) in instants and datetime(2019, 2, 1, 10) in instants
    assert datetime(2018, 2, 1, 10) not in instants and datetime(2019, 11, 1, 1) not in instants
    assert len(set(instants)) == 8760


def _profil(t, **autres):
    ligne = {f"Tset_{p}": 21.0 for p in C.CONSIGNES}
    ligne.update({f"n2_aroom_{p}_110_AT": 21.0 for p in C.CONSIGNES})
    ligne.update({"n2_aroom_child1_win_pos": 0.0, "n2_aroom_kitchen_door_pos": 1.0}, **autres)
    return ligne


def test_les_bornes_de_l_accident_dans_les_mesures():
    """Fenêtre ouverte et consignes changées, puis le retour : l'écart va jusqu'à la dernière heure hors de 0,5 K ;
    une fenêtre seule n'est pas un accident et touche la fin de la phase."""
    debut = datetime(2019, 1, 20)
    phase = C.Phase("essai", "essai", debut, debut + timedelta(hours=20), (2, 1), True)
    n2 = {debut + timedelta(hours=h): _profil(debut + timedelta(hours=h)) for h in range(1, 21)}
    n2[debut + timedelta(hours=3)].update({"n2_aroom_child1_win_pos": 0.67, "Tset_child2": 16.0})
    n2[debut + timedelta(hours=4)].update({"Tset_child2": 16.0, "n2_aroom_child2_110_AT": 17.0})
    n2[debut + timedelta(hours=5)]["n2_aroom_child2_110_AT"] = 19.0           # pas encore revenue
    n2[debut + timedelta(hours=6)]["n2_aroom_child2_110_AT"] = 20.6           # revenue à 0,4 K
    for h in range(18, 21):
        n2[debut + timedelta(hours=h)]["n2_aroom_child1_win_pos"] = 0.83
    ecarts = C.bornes_des_ecarts(n2, phase)
    assert ecarts == [(debut + timedelta(hours=2), debut + timedelta(hours=5), True),
                      (debut + timedelta(hours=17), phase.fin, False)]
    donnees = {"n2": n2, "ecarts": ecarts}
    phase_courte = C.Phase("essai", "essai", debut - timedelta(days=3), phase.fin, (2, 1), True)
    heures = C.heures_du_verdict(donnees, phase_courte)
    assert debut + timedelta(hours=3) not in heures and debut + timedelta(hours=5) not in heures
    assert debut + timedelta(hours=6) in heures and debut + timedelta(hours=19) in heures
    assert debut + timedelta(hours=19) not in C.heures_du_verdict(donnees, phase_courte, sans_fenetre=True)


def test_ventilation_par_niveau_et_air_souffle():
    t = datetime(2019, 1, 5, 12)
    ligne = {"n2_Vent_living_SUA_VFR": 100.0, "n2_Vent_living_SUA_AT": 6.0, "n2_Vent_child1_SUA_VFR": 50.0,
             "n2_Vent_child1_SUA_AT": 4.0, "n2_Vent_child2_SUA_VFR": 150.0, "n2_Vent_child2_SUA_AT": 8.0,
             "n2_Vent_bath_EHA_VFR": 60.0, "n2_Vent_dining_EHA_VFR": 40.0}
    v = C.ventilation_par_niveau({t: ligne})
    assert v["rdc"]["debit"][t] == 100.0 and v["rdc"]["soufflage"][t] == 6.0 and v["rdc"]["extraction"][t] == 100.0
    assert v["combles"]["debit"][t] == 200.0 and v["combles"]["soufflage"][t] == pytest.approx(7.0)
    # 100 m³/h normaux, 10 K de plus que dehors : 100 × 1,204 / 3600 × 1005 × 10 = 336,1 W
    assert C.apport_de_l_air_souffle(100.0, 6.0, -4.0) == pytest.approx(336.1, abs=0.1)
    assert C.apport_de_l_air_souffle(100.0, None, -4.0) == 0.0


def test_densite_standard_d_energyplus_en_altitude():
    """1,204 kg/m³ au niveau de la mer ; 1,110 à 680 m : le débit normal mesuré est multiplié par 1,085 [D]."""
    assert C.densite_standard_energyplus(0.0) == pytest.approx(1.204, abs=0.001)
    assert C.densite_standard_energyplus(680.0) == pytest.approx(1.110, abs=0.001)
    assert C.DEBIT_POUR_ENERGYPLUS == pytest.approx(1.085, abs=0.001)


def test_apports_par_niveau_et_trous_a_zero():
    t = datetime(2019, 1, 5, 12)
    rendu = C.par_niveau({t: {"n2_aroom_living_IHS_elP": 50.0, "n2_aroom_bed_IHS_elP": None,
                              "n2_aroom_child1_IHS_elP": 20.0}}, C.APPORTS, "n2_aroom_{}_IHS_elP")
    assert rendu == {"rdc": {t: 50.0}, "combles": {t: 20.0}}


def test_ecarts_horaires_et_de_temperature():
    """Biais Σ(c - m) / Σm et CV √(Σ(c - m)² / (n - 1)) / moyenne(m), à la main."""
    e = C.ecarts_horaires([110.0, 90.0, 130.0], [100.0, 100.0, 100.0])
    assert e["biais"] == pytest.approx(0.10) and e["cv"] == pytest.approx(math.sqrt(1100.0 / 2) / 100.0)
    t = C.ecarts_de_temperature([21.0, 23.0], [22.0, 22.0])
    assert t["moyen_k"] == pytest.approx(0.0) and t["quadratique_k"] == pytest.approx(1.0)


def test_consignes_de_la_temperature_predite():
    debut = C.OCCUPANTS_1.debut
    avant, apres = debut - timedelta(hours=1), debut + timedelta(hours=1)
    donnees = {"consignes": {n: {avant: 20.0, apres: 21.0} for n in C.NIVEAUX}}
    assert C.consignes_du_calcul(donnees, C.OCCUPANTS_1, "base", "besoin")["rdc"][apres] == 21.0
    libre = C.consignes_du_calcul(donnees, C.OCCUPANTS_1, "base", "temperature")["rdc"]
    assert libre[avant] == 20.0 and libre[apres] == C.CONSIGNE_LIBRE_C
    assert C.debit_d_echange("echange_200") == 200.0 and C.debit_d_echange("base") is None


def test_poids_des_hauteurs():
    """2,60 m : 0,6, 0,8, 0,7 et 0,5 m de tranche pour 10, 110, 170 cm et sous plafond."""
    w = C.poids_des_hauteurs(2.60)
    assert sum(w.values()) == pytest.approx(1.0)
    assert [w[h] for h in C.HAUTEURS_SONDES] == pytest.approx([0.6 / 2.6, 0.8 / 2.6, 0.7 / 2.6, 0.5 / 2.6])
    with pytest.raises(ValueError):
        C.poids_des_hauteurs(1.7)


def test_temperatures_stratifiees_et_gradient():
    t = datetime(2019, 1, 5, 12)
    ligne = {}
    for n, pieces in C.NIVEAUX.items():
        for p in pieces:
            ligne.update({f"n2_aroom_{p}_010_AT": 19.0, f"n2_aroom_{p}_110_AT": 20.0, f"n2_aroom_{p}_170_AT": 21.0,
                          f"n2_aroom_{p}_-10_AT": 22.0})
    ligne.pop("n2_aroom_stairs_110_AT")
    rendu = C.temperatures_stratifiees({t: ligne})
    w = C.POIDS_DES_HAUTEURS["rdc"]
    assert rendu["rdc"][t] == pytest.approx(19 * w["010"] + 20 * w["110"] + 21 * w["170"] + 22 * w["-10"])
    # Les combles à poids égaux ; l'escalier sans 110 cm : (19 + 21 + 22) / 3
    aire = sum(C.POIDS[p] for p in C.NIVEAUX["combles"])
    attendu = (20.5 * (aire - C.POIDS["stairs"]) + 62.0 / 3 * C.POIDS["stairs"]) / aire
    assert rendu["combles"][t] == pytest.approx(attendu)
    g = C.gradient_mesure({"full2": {t: ligne}}, [t])
    assert g["rdc"][0] == pytest.approx(0.5) and g["combles"][0] == pytest.approx(0.5)


def test_apport_du_soufflage_par_variante():
    """La base (depuis le 12/12/2026) n'apporte que l'électricité du soufflage ; soufflage_mesure tout le
    réchauffement mesuré ; les gaines des combles prises au rez-de-chaussée : la maison reçoit autant que la base."""
    t = datetime(2019, 1, 5, 12)
    n2 = {t: {"n2_Vent_living_SUA_fan_elP": 40.0, "n2_Vent_living_SUA_IHS_elP": 30.0,
              "n2_Vent_child1_child2_SUA_fan_elP": 30.0, "n2_Vent_child1_child2_SUA_IHS_elP": 10.0}}
    ventilation = {n: {"debit": {t: 100.0}, "soufflage": {t: 6.0}} for n in C.NIVEAUX}
    donnees = {"n2": n2, "ventilation": ventilation, "meteo": {t: {"AmbientAirTemperature": -1.0}}}
    mesure = C.apport_de_l_air_souffle(100.0, 6.0, -1.0)
    assert C.apport_du_soufflage(donnees, "rdc", "base")[t] == pytest.approx(70.0)
    assert C.apport_du_soufflage(donnees, "rdc", "soufflage_electrique+stratification")[t] == pytest.approx(70.0)
    assert C.apport_du_soufflage(donnees, "rdc", "soufflage_mesure+stratification")[t] == pytest.approx(mesure)
    rdc, co = (C.apport_du_soufflage(donnees, n, "gaines_au_rdc")[t] for n in ("rdc", "combles"))
    assert co == pytest.approx(mesure) and rdc == pytest.approx(70.0 - (mesure - 40.0))
    assert rdc + co == pytest.approx(70.0 + 40.0)
    assert C._a("soufflage_electrique+stratification", "stratification") and not C._a("base", "stratification")


def test_brasseurs_10_fois_le_canal_ou_336_w():
    """Le canal des prises est la somme divisée par 10 (liste des canaux) ; la variante prend 336 W quand ils tournent."""
    assert C.BRASSEURS_PAR_CANAL == 10 and C.PART_DES_BRASSEURS["rdc"] + C.PART_DES_BRASSEURS["combles"] == 1.0
    t0, t1 = datetime(2018, 12, 8, 12), datetime(2018, 12, 20, 12)
    donnees = {"brasseurs": {t0: 300.0, t1: 0.0}}
    assert C.brasseurs_du_calcul(donnees, "base") == {t0: 300.0, t1: 0.0}
    assert C.brasseurs_du_calcul(donnees, "brasseurs_336+albedo_023") == {t0: 336.0, t1: 0.0}


def test_masques_du_plan_dans_le_repere_du_modele():
    """N2 mesurée sur le plan retombe sur ses cotes ; O5 est au sud-ouest ; le bâtiment neuf n'est que de l'été."""
    assert C._vers_le_modele(C.N2_SUD_PT, C.N2_OUEST_PT) == (0.0, 0.0)
    x, y = C._vers_le_modele(305.6, 214.1)                  # le coin nord-est de N2 relevé sur la page
    assert x == pytest.approx(C.LX, abs=0.1) and y == pytest.approx(C.LY, abs=0.15)
    o5 = next(o for o in C.OBSTACLES if o[0] == "o5")
    faces = C.faces_d_obstacle(*o5[1:8])
    assert len(faces) == 8 and max(p[2] for f in faces for p in f) == 6.7
    assert all(p[0] < 0 and p[1] < 0 for f in faces for p in f)          # au sud-ouest de N2
    assert len(C.faces_d_obstacle(167.0, 200.0, 214.0, 222.0, 0.0, 3.0, "rampe")) == 4
    hiver = C.Phase("h", "h", datetime(2018, 12, 7), datetime(2018, 12, 19), (12, 19))
    ete = C.Phase("e", "e", datetime(2019, 4, 1), datetime(2019, 6, 1), (6, 1))
    noms = {s.identifier.rsplit("_", 1)[0] for s in C.masques_proches(hiver)}
    assert "masque_essai_neuf" not in noms and "masque_o5" in noms
    assert "masque_essai_neuf" in {s.identifier.rsplit("_", 1)[0] for s in C.masques_proches(ete)}


def test_phases_ajoutees_annee_et_criteres_d_ete():
    """Occupants 2 passe le 31/12 sans chercher d'accident ; l'évolution libre est de 2019, de l'expérience étendue."""
    assert C.OCCUPANTS_2.enjambe and not C.OCCUPANTS_2.profil_unique and C.OCCUPANTS_1.profil_unique
    e = C.EVOLUTION_LIBRE
    assert e.etendue and not e.enjambe and e.annee == 2019 and e.debut_du_calcul == (4, 1)
    instants = C.instants_du_calcul(e)
    assert len(instants) == 8760 and instants[0] == datetime(2019, 1, 1, 1) and instants[-1].year == 2020
    ind = C.indicateurs_d_ete([25.0, 26.5, 27.5, 28.0], [25.0, 26.2, 26.8, 27.4])
    assert ind["max_calcule_c"] == 28.0 and ind["heures_sup_26"] == [3, 3] and ind["heures_sup_27"] == [2, 1]
    lignes = C.verdict_d_ete(ind)
    assert "+0.6 K : tient" in lignes[0] and all("tient" in ligne for ligne in lignes[1:])
    assert C.debit_d_echange("echange_cooper") == C.DEBIT_COOPER_M3_H == 8.4
    assert C.debit_d_echange("echange_50") == 50.0 and C.debit_d_echange("base") is None


def test_ua_de_la_description_par_niveau():
    """Le découpage par niveau rend le total du contrôle 3 (U du classeur, sans infiltration, cave à b = 1)."""
    d = C.ua_par_niveau_de_la_description()
    total = C.mj.coefficient_deperdition(C.mj.description(C.mj.U_CLASSEUR), 1.0)
    attendu = total["total"] - total["groupes"]["infiltration"]
    assert sum(v for n in d.values() for v in n.values()) == pytest.approx(attendu, rel=1e-6)


def test_baie_entiere():
    u, g, _tl = C.baie_entiere(1)
    larg, haut, verre, bord, cadre = C.mj.BAIES[1]
    assert u == pytest.approx((verre * 1.1 + cadre * 1.0 + bord * 0.05) / (larg * haut))
    assert 0 < g < 0.602 and not math.isnan(u)


def _mesures_stratifiees(t):
    """Chaque pièce à 19, 20, 21 et 22 °C aux 4 hauteurs, sauf le plafond du rez-de-chaussée à 23 °C."""
    ligne = {}
    for n, pieces in C.NIVEAUX.items():
        for p in pieces:
            ligne.update({f"n2_aroom_{p}_010_AT": 19.0, f"n2_aroom_{p}_110_AT": 20.0, f"n2_aroom_{p}_170_AT": 21.0,
                          f"n2_aroom_{p}_-10_AT": 23.0 if n == "rdc" else 22.0})
    ligne.pop("n2_aroom_stairs_110_AT")                     # le classeur « full2 » ne l'a pas
    return {"full2": {t: ligne}, "n2": {t: {"n2_aroom_stairs_110_AT": 20.0}}}


def test_moyennes_par_hauteur_et_escalier_du_classeur_principal():
    t = datetime(2019, 1, 5, 12)
    m = C.moyennes_par_hauteur(_mesures_stratifiees(t))
    assert [m["rdc"][h][t] for h in C.HAUTEURS_SONDES] == pytest.approx([19.0, 20.0, 21.0, 23.0])
    assert [m["combles"][h][t] for h in C.HAUTEURS_SONDES] == pytest.approx([19.0, 20.0, 21.0, 22.0])


def test_transferts_de_stratification_plafond_seul_puis_toutes_les_parois():
    """Le plancher entre niveaux voit 23 °C dessous et 19 °C dessus, soit 4 K de plus que les 2 sondes à 110 cm : ce
    que le rez-de-chaussée perd, les combles le gagnent. Les autres parois perdent selon l'air à leur hauteur."""
    t = datetime(2019, 1, 5, 12)
    donnees = _mesures_stratifiees(t)
    ua = {"rdc": {"plafond ou plancher entre niveaux": 40.0, "plancher sur cave": 30.0, "murs et ponts": 20.0,
                  "baies": 15.0, "porte": 5.0},
          "combles": {"plafond ou plancher entre niveaux": 40.0, "murs et ponts": 10.0, "baies": 5.0, "toit": 25.0}}
    seul = C.transferts_de_stratification(donnees, ua, plafond_seul=True)
    assert seul["rdc"][t] == pytest.approx(-160.0) and seul["combles"][t] == pytest.approx(160.0)
    tout = C.transferts_de_stratification(donnees, ua, plafond_seul=False)
    w = C.POIDS_DES_HAUTEURS["rdc"]
    hauteur_rdc = 19 * w["010"] + 20 * w["110"] + 21 * w["170"] + 23 * w["-10"] - 20.0
    assert tout["rdc"][t] == pytest.approx(-160.0 - 30.0 * (19.0 - 20.0) - 40.0 * hauteur_rdc)
    assert tout["combles"][t] == pytest.approx(160.0 - 15.0 * 0.5 - 25.0 * 1.0)
    # Une heure sans toutes ses hauteurs n'est pas jouée.
    donnees["full2"][t].pop("n2_aroom_child1_010_AT")
    donnees["full2"][t].pop("n2_aroom_child2_010_AT")
    donnees["full2"][t].pop("n2_aroom_stairs_010_AT")
    assert C.transferts_de_stratification(donnees, ua, plafond_seul=True) == {"rdc": {}, "combles": {}}


def test_objets_d_une_puissance_des_2_signes(tmp_path):
    """Un planning d'EnergyPlus refuse le négatif : la perte passe par un niveau de puissance de -1."""
    objets = C.objets_d_une_puissance("stratification", "rdc", [10.0, -5.0, 0.0], tmp_path)
    assert len(objets) == 4 and ",1,,,0,0,0,0,stratification;" in objets[1] and ",-1,,,0,0,0,0,stratification;" in objets[3]
    assert (tmp_path / "stratification_plus_rdc.csv").read_text().split() == ["10.0", "0.0", "0.0"]
    assert (tmp_path / "stratification_moins_rdc.csv").read_text().split() == ["0.0", "5.0", "0.0"]
    assert len(C.objets_d_une_puissance("stratification", "rdc", [1.0, 2.0], tmp_path)) == 2


def test_variantes_de_l_enquete_du_13_12():
    """4 + 4 v à 0,14 m/s ; toute l'infiltration en bas ; le facteur des fluxmètres ; le volet de la cuisine."""
    assert C.CONVECTION_BRASSEE_W_M2K == pytest.approx(4.56)
    assert C.PART_DU_TIRAGE == {"rdc": 1.0, "combles": 0.0}
    assert C.FACTEUR_MURS_FLUXMETRES == 1.28 and C.VOLET_DE_LA_CUISINE in C.VOLETS_BAISSES

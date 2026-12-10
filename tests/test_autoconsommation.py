"""Le photovoltaïque heure par heure : le bilan, les mois, l'heure d'été, le fichier et les euros, sans calcul."""

import csv
from datetime import date, datetime, timedelta
from types import SimpleNamespace

import pytest

from rayflect import autoconsommation as ac, energie, horloge as horloges, hypotheses as hyp, resultats


def test_le_consomme_sur_place_est_le_plus_petit_des_2_a_chaque_heure():
    b = ac.bilan([2.0, 0.0, 5.0, 1.0], [1.0, 3.0, 5.0, 4.0], mois=[1, 1, 2, 2])
    assert b["production_kwh"] == 8 and b["consommation_kwh"] == 13
    assert b["consomme_sur_place_kwh"] == 1 + 0 + 5 + 1
    assert b["surplus_kwh"] == 1 and b["achete_kwh"] == 6
    assert b["autoconsommation"] == pytest.approx(7 / 8, abs=0.001)
    assert b["autoproduction"] == pytest.approx(7 / 13, abs=0.001)
    janvier, fevrier = b["par_mois"][0], b["par_mois"][1]
    assert (janvier["production_kwh"], janvier["consomme_sur_place_kwh"], janvier["surplus_kwh"]) == (2, 1, 1)
    assert (fevrier["production_kwh"], fevrier["consomme_sur_place_kwh"], fevrier["surplus_kwh"]) == (6, 6, 0)
    assert b["par_mois"][5]["autoconsommation"] is None         # pas de production en juin : pas de part


def test_une_somme_horaire_n_est_pas_le_min_des_sommes():
    """Produire 24 kWh à midi et consommer 24 kWh en 24 heures ne fait consommer sur place que l'heure de midi."""
    production = [0.0] * 24
    production[12] = 24.0
    consommation = [1.0] * 24
    b = ac.bilan(production, consommation, mois=[1] * 24)
    assert b["consomme_sur_place_kwh"] == 1
    assert b["surplus_kwh"] == 23 and b["achete_kwh"] == 23
    assert min(sum(production), sum(consommation)) == 24


def test_les_mois_de_l_annee():
    mois = ac.mois_des_heures()
    assert len(mois) == 8760
    assert mois.count(1) == 31 * 24 and mois.count(2) == 28 * 24 and mois[-1] == 12


def test_une_production_negative_ne_compte_pas():
    b = ac.bilan([-0.01, 1.0], [1.0, 1.0], mois=[1, 1])
    assert b["production_kwh"] == 1 and b["consomme_sur_place_kwh"] == 1


def test_des_series_de_longueurs_differentes_sont_refusees():
    with pytest.raises(ValueError):
        ac.bilan([1.0], [1.0, 2.0], mois=[1, 1])
    with pytest.raises(ValueError):
        ac.consommation({"equipements": [1.0], "chauffage": [1.0, 2.0]})


def test_les_equipements_du_bureau_viennent_des_locaux_types_de_la_re2020():
    en_occupation, hors, origine = hyp.equipements_retenus(hyp.USAGES["bureau"])
    assert en_occupation == pytest.approx(10.72, abs=0.01)     # 16 W/m² sur 60,47 %, 10 sur 10,47 %
    # 1,77776 W/m² sur 60,47 %, soit 1,075 ; le calcul joue la part arrondie (0,053) des apports arrondis (20,1).
    assert hors == pytest.approx(hyp.USAGES["bureau"].part_hors_occupation * hyp.USAGES["bureau"].apports_w_m2, abs=0.001)
    assert hors == pytest.approx(1.075, abs=0.015)
    assert origine.startswith("[D]")
    # Les occupants ne consomment pas d'électricité : leurs 9,4 W/m² restent hors du compte.
    assert hyp.USAGES["bureau"].apports_w_m2 - en_occupation == pytest.approx(9.4, abs=0.05)


def test_des_apports_donnes_gardent_les_equipements_de_la_re2020_et_le_disent():
    _, _, origine = hyp.equipements_retenus(hyp.usage_regle("bureau", {"apports_w_m2": 30.0}))
    assert origine.startswith("[H]")
    faibles, _, _ = hyp.equipements_retenus(hyp.usage_regle("bureau", {"apports_w_m2": 5.0}))
    assert faibles == 5.0


def test_le_logement_tient_ses_equipements_constants():
    en_occupation, hors, _ = hyp.equipements_retenus(hyp.USAGES["logement"])
    assert en_occupation == pytest.approx((76 * 5.7 + 92 * 1.14) / 168, abs=0.001)
    assert all(hyp.heures_occupees(hyp.USAGES["logement"]))


def _ete_2017():
    return horloges.Horloge(heure="legale", fuseau="Europe/Paris", ete=(date(2017, 3, 26), date(2017, 10, 28)))


def _heure(mois, jour, heure_normale):
    return (datetime(2017, mois, jour, heure_normale) - datetime(2017, 1, 1)) // timedelta(hours=1)


def test_a_l_heure_d_ete_les_equipements_suivent_les_occupants_et_la_production_le_soleil():
    """Le bureau ouvre à 8 h légales : 8 h normales l'hiver, 7 h normales l'été. Le soleil ne bouge pas."""
    usage = hyp.USAGES["bureau"]
    occupe = horloges.occupees(usage, _ete_2017())
    serie = ac.equipements(occupe, 100.0, 10.0, 1.0)
    hiver, ete = _heure(1, 11, 0), _heure(6, 14, 0)          # 2 mercredis
    assert serie[hiver + 7] == pytest.approx(0.1) and serie[hiver + 8] == pytest.approx(1.0)
    assert serie[ete + 6] == pytest.approx(0.1) and serie[ete + 7] == pytest.approx(1.0)
    assert serie[ete + 17] == pytest.approx(0.1)             # 18 h légales : fermé
    # Une production de midi, en heure normale : la même heure été comme hiver, rien ne la décale.
    production = [0.0] * 8760
    for jour in (hiver, ete):
        production[jour + 12] = 2.0
    b = ac.bilan(production, serie)
    assert b["consomme_sur_place_kwh"] == 2 and b["surplus_kwh"] == 2


def test_l_heure_d_ete_change_ce_qui_est_consomme_sur_place():
    """Un soleil de 7 h normales : l'été, le bureau est déjà ouvert (8 h légales) ; l'hiver, pas encore."""
    occupe = horloges.occupees(hyp.USAGES["bureau"], _ete_2017())
    serie = ac.equipements(occupe, 100.0, 10.0, 0.0)
    production = [0.0] * 8760
    hiver, ete = _heure(1, 11, 7), _heure(6, 14, 7)
    production[hiver] = production[ete] = 1.0
    b = ac.bilan(production, serie)
    assert b["par_mois"][0]["consomme_sur_place_kwh"] == 0
    assert b["par_mois"][5]["consomme_sur_place_kwh"] == 1


def _cadre(energie_=None, climatisation=False, horloge=None, usage="bureau"):
    choix = hyp.Hypotheses(usage)
    return SimpleNamespace(etude=SimpleNamespace(energie=energie_, climatisation=climatisation), choix=choix,
                           occupe=hyp.heures_occupees(choix.l_usage(), horloge=horloge), horloge=horloge)


def test_les_postes_comptes_et_ceux_qui_ne_le_sont_pas():
    from rayflect import appareils, etude, protections_solaires as ps

    four = appareils.Appareil(2000.0, (12, 14), nom="four", electrique=True)
    poele = appareils.Appareil(1000.0, (19, 20), nom="poêle")
    pv = ps.PhotovoltaiqueEnToiture(consommation_en_plus_kw=0.5)
    pret = SimpleNamespace(scenario=SimpleNamespace(elements=[pv, four, poele]), aire_equipee_m2=720.0)
    horaire = {"chauffage": [2.0] * 8760, "froid": [3.0] * 8760}
    postes, comptes, non = etude.postes_electriques(_cadre(), pret, horaire)
    assert set(postes) == {"equipements", "appareils", "en_plus"}
    assert sum(postes["appareils"]) == pytest.approx(365 * 2 * 2.0)
    assert sum(postes["en_plus"]) == pytest.approx(8760 * 0.5)
    assert any("chauffage" in n for n in non) and any("éclairage" in n for n in non)
    assert any("non déclarés électriques" in n for n in non)
    electrique = energie.Energie(chauffage="pac")
    postes, comptes, non = etude.postes_electriques(_cadre(electrique, climatisation=True), pret, horaire)
    assert postes["chauffage"][0] == pytest.approx(2.0 / 3.0) and postes["climatisation"][0] == pytest.approx(1.0)
    gaz = energie.Energie(chauffage="gaz")
    postes, _, _ = etude.postes_electriques(_cadre(gaz), pret, horaire)
    assert "chauffage" not in postes


def test_le_fichier_horaire(tmp_path):
    heures = [f"2017-01-01 {h:02d}:00" for h in range(3)]
    fichier = tmp_path / ac.nom_du_fichier("pv")
    ac.ecrire(fichier, heures, [0.0, 2.0, 1.0], {"equipements": [1.0, 1.0, 1.0], "en_plus": [0.5, 0.5, 0.5]})
    assert chr(13).encode() not in fichier.read_bytes()
    with open(fichier, newline="", encoding="utf-8") as flux:
        lignes = list(csv.reader(flux))
    assert lignes[0] == ["date_heure_normale", "production_kwh", "consommation_kwh", "equipements_kwh", "chauffage_kwh",
                         "climatisation_kwh", "appareils_kwh", "en_plus_kwh", "consomme_sur_place_kwh", "surplus_kwh",
                         "achete_kwh"]
    assert lignes[2] == ["2017-01-01 01:00", "2.0000", "1.5000", "1.0000", "0.0000", "0.0000", "0.0000", "0.5000",
                         "1.5000", "0.5000", "0.0000"]
    with pytest.raises(ValueError):
        ac.ecrire(fichier, heures, [0.0], {})


def test_le_surplus_sans_tarif_donne_vaut_0_euro():
    config = energie.Energie(chauffage="gaz", prix_electricite_eur_kwh=0.2)
    prix = {"electricite": energie.Prix(0.2, "donné")}
    b = energie.bilan_photovoltaique(1000.0, 500.0, config, prix)
    assert b["achat_evite_euros"] == 200 and b["surplus_euros"] == 0 and not b["tarif_du_surplus_donne"]
    assert b["achat_evite_kgco2"] == round(1000 * energie.FACTEURS_KGCO2_KWH["electricite_refroidissement"])
    assert any("0 €" in ligne for ligne in energie.justification_photovoltaique(config, prix))
    avec = energie.Energie(chauffage="gaz", tarif_du_surplus_eur_kwh=0.05)
    assert energie.bilan_photovoltaique(1000.0, 500.0, avec, prix)["surplus_euros"] == 25
    assert energie.bilan_photovoltaique(1000.0, 500.0, avec, {})["achat_evite_euros"] is None
    with pytest.raises(energie.EnergieInvalide):
        energie.Energie(tarif_du_surplus_eur_kwh=-0.1)


def test_le_bilan_suit_le_format_des_resultats():
    schema = resultats.lire_le_schema()
    assert "photovoltaique" not in schema["required"]
    b = ac.bilan([1.0] * 8760, [0.5] * 8760)
    bloc = {"fichier": "photovoltaique_horaire_pv.csv", "puissance_crete_kw": 10.0, "production_dc_kwh": 9000,
            **b, "kwh_par_kwc": 876, "postes_kwh": {"equipements": 4380}, "comptes": ["équipements"],
            "non_comptes": ["l'éclairage"], "dits": []}
    trouvees = resultats.erreurs({"photovoltaique": {"pv": bloc}}, schema)
    assert not [e for e in trouvees if "photovoltaique" in e]
    trouvees = resultats.erreurs({"photovoltaique": {"pv": {**bloc, "inconnue": 1}}}, schema)
    assert any("inconnue" in e for e in trouvees)


def test_la_consommation_en_plus_et_l_appareil_electrique_se_verifient():
    from rayflect import appareils, protections_solaires as ps

    with pytest.raises(ValueError):
        ps.PhotovoltaiqueEnToiture(consommation_en_plus_kw=-1.0)
    with pytest.raises(ValueError):
        appareils.Appareil(1000.0, (8, 9), electrique="oui")

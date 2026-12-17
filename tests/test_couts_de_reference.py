"""Les coûts de référence demandés par l'étude (rayflect.couts_de_reference, rayflect.rentabilite), sans EnergyPlus.

Chaque valeur est recopiée ici une 2e fois, depuis la page de l'étude citée, pour qu'une faute de frappe dans le module
ne passe pas. Le principe ne change pas : sans prix_de_reference, rien n'est supposé et la sortie reste la même.
"""

import json

import pytest

from rayflect import couts_de_reference as ref, etude, rentabilite, resultats

ORDRE = ["tel quel", "rénové", "autre"]
EUROS = {"tel quel": 3000.0, "rénové": 2000.0, "autre": 2500.0}

# Relu le 12/12/2026 dans les 2 PDF : (bas, médian, haut, année des prix, début des taxes).
LUES = {
    "isolation_murs_par_l_exterieur_m2": (111, 148, 181, 2018, "HT"),       # ADEME 2018, tableau 4, p. 18
    "isolation_murs_par_l_interieur_m2": (42, 55, 71, 2018, "HT"),
    "isolation_combles_perdus_m2": (26, 40, 57, 2018, "HT"),
    "isolation_rampants_m2": (48, 65, 89, 2018, "HT"),
    "isolation_plancher_bas_m2": (40, 49, 60, 2018, "HT"),
    "fenetres": (381, 563, 850, 2018, "HT"),                                 # tableau 17, p. 30
    "ventilation_simple_flux": (672, 876, 1193, 2018, "HT"),                 # tableau 21, p. 34
    "ventilation_hygro_b": (870, 1155, 1426, 2018, "HT"),
    "ventilation_double_flux": (3508, 4493, 5504, 2018, "HT"),
    "pompe_a_chaleur_air_eau": (9797, 12668, 14846, 2018, "HT"),             # tableau 11, p. 24
    "photovoltaique_toiture_36_a_100_kwc": (1115, 1115, 1115, 2022, "HT"),   # ADEME 2024, graphique 29, p. 43
    "photovoltaique_surimpose_3_kwc": (3321, 3321, 3321, 2022, "TTC"),       # tableau 5, p. 40
    "photovoltaique_surimpose_9_kwc": (2547, 2547, 2547, 2022, "TTC"),
    "pompe_a_chaleur_geothermique_sondes": (29080, 29080, 29080, 2022, "HT"),  # graphiques 91, p. 115
}


def _calculer(couts, usage="logement", taux=None, derive=None):
    return rentabilite.calculer(couts, ORDRE, EUROS, {}, {}, taux, derive, None, {}, usage)


@pytest.mark.parametrize("cle", sorted(LUES))
def test_chaque_reference_porte_la_valeur_lue_et_se_chiffre(cle):
    bas, median, haut, annee, taxes = LUES[cle]
    lue = ref.REFERENCES[cle]
    assert (lue.bas, lue.median, lue.haut, lue.annee_des_prix) == (bas, median, haut, annee)
    assert lue.taxes.startswith(taxes) and "[S]" in lue.taxes and lue.marque == "[S]"
    assert lue.source.startswith("ADEME") and "copie lue : https://" in lue.source and "p. " in lue.ou
    quantite = 2 if lue.unite == "installation" else 6 if lue.unite == "kWc" and lue.puissance_kwc != (36.0, 100.0) \
        else 50
    if lue.puissance_kwc in ((3.0, 3.0), (9.0, 9.0)):
        quantite = lue.puissance_kwc[0]
    cout = rentabilite.lire_cout({"prix_de_reference": {cle: quantite}})
    rendu = _calculer({"rénové": cout})["scenarios"]["rénové"]
    assert rendu["fourchette"]["investissement_eur"] == {"bas": round(quantite * bas), "median": round(quantite * median),
                                                         "haut": round(quantite * haut)}
    assert rendu["investissement_eur"] == round(quantite * median)
    demande = rendu["prix_de_reference"][0]
    assert demande["mesure"] == cle and demande["annee_des_prix"] == annee and demande["emprunt"] is None


def test_le_retour_sort_en_fourchette_et_le_compte_rendu_dit_la_source():
    cout = rentabilite.lire_cout({"prix_de_reference": {"isolation_murs_par_l_exterieur_m2": 100}, "duree_de_vie_ans": 40})
    rendu = _calculer({"rénové": cout}, taux=0.03, derive=0.01)
    renove = rendu["scenarios"]["rénové"]
    # 1 000 € évités par an : 111, 148 et 181 € par m² sur 100 m²
    assert renove["fourchette"]["retour_simple_ans"] == {"bas": 11.1, "median": 14.8, "haut": 18.1}
    assert renove["retour_simple_ans"] == 14.8 and renove["remarque"] is None
    van = renove["fourchette"]["valeur_actuelle_nette_eur"]
    assert van["bas"] > van["median"] > van["haut"] and renove["valeur_actuelle_nette_eur"] == van["median"]
    texte = "\n".join(rentabilite.dire(rendu, {"rénové": "(2)"}))
    assert "coûts de référence demandés" in texte and "11.1 à 18.1" in texte and "11100 à 18100" in texte
    assert "tableau 4, p. 18" in texte and "prix de 2018" in texte and "NON ACTUALISÉS" in texte
    assert "HT [S]" in texte and "habitat individuel" in texte and "pas un devis" in texte


def test_une_valeur_seule_ne_s_elargit_pas_et_l_extrapolation_est_dite():
    cout = rentabilite.lire_cout({"prix_de_reference": {"photovoltaique_toiture_36_a_100_kwc": 50}})
    rendu = _calculer({"rénové": cout}, usage="bureau")
    f = rendu["scenarios"]["rénové"]["fourchette"]["investissement_eur"]
    assert f["bas"] == f["median"] == f["haut"] == 55750
    assert any("une seule valeur" in d and "extrapolée" in d for d in rendu["hypotheses"])
    assert rendu["scenarios"]["rénové"]["prix_de_reference"][0]["emprunt"] is None      # pas relevé sur des logements


def test_une_mesure_sans_source_est_refusee_et_le_cout_demande():
    for cle in ("bso", "volets_roulants", "store_toile", "serre", "triple_vitrage", "casquette"):
        with pytest.raises(rentabilite.CoutInvalide,
                           match="aucune source publique n'a été trouvée.*refaite le 16/12/2026.*investissement_eur"):
            rentabilite.lire_cout({"prix_de_reference": {cle: 10}})
    for cle in ("pergola", "ventilateur", "mur_trombe", "film_solaire"):      # lus, mais pas repris : refusés aussi
        with pytest.raises(rentabilite.CoutInvalide, match="mesure inconnue"):
            rentabilite.lire_cout({"prix_de_reference": {cle: 10}})
    with pytest.raises(rentabilite.CoutInvalide, match="mesure inconnue"):
        rentabilite.lire_cout({"prix_de_reference": {"isolation_murs": 10}})
    with pytest.raises(rentabilite.CoutInvalide, match="strictement positive, en m² d'isolant posé"):
        rentabilite.lire_cout({"prix_de_reference": {"isolation_rampants_m2": 0}})
    with pytest.raises(rentabilite.CoutInvalide, match="table"):
        rentabilite.lire_cout({"prix_de_reference": "fenetres"})


def test_hors_logement_la_reference_est_un_emprunt():
    cout = rentabilite.lire_cout({"prix_de_reference": {"fenetres": 30}})
    rendu = _calculer({"rénové": cout}, usage="bureau")
    assert rendu["scenarios"]["rénové"]["prix_de_reference"][0]["emprunt"] == \
        "emprunté aux logements pour un usage bureau [H]"
    assert any("emprunté aux logements pour un usage bureau [H]" in d for d in rendu["hypotheses"])
    logement = _calculer({"rénové": cout}, usage="logement")
    assert not any("emprunté" in d for d in logement["hypotheses"])


def test_une_puissance_hors_de_la_classe_de_la_source_est_dite():
    cout = rentabilite.lire_cout({"prix_de_reference": {"photovoltaique_surimpose_3_kwc": 6}})
    rendu = _calculer({"rénové": cout})
    assert "hors de la classe de la source (3 kWc)" in rendu["scenarios"]["rénové"]["prix_de_reference"][0]["emprunt"]


def test_un_cout_donne_s_ajoute_et_les_taxes_melees_sont_dites():
    cout = rentabilite.lire_cout({"investissement_eur": 2000, "prix_de_reference": {"fenetres": 10,
                                                                                   "photovoltaique_surimpose_3_kwc": 3}})
    renove = _calculer({"rénové": cout})
    f = renove["scenarios"]["rénové"]["fourchette"]["investissement_eur"]
    assert f == {"bas": 2000 + 3810 + 9963, "median": 2000 + 5630 + 9963, "haut": 2000 + 8500 + 9963}
    assert any(d.startswith("taxes mêlées : HT, TTC et investissement_eur donné") for d in renove["hypotheses"])


def test_une_reference_dans_le_scenario_de_reference_se_retranche_borne_a_borne():
    couts = {"tel quel": rentabilite.lire_cout({"prix_de_reference": {"isolation_combles_perdus_m2": 10}}),
             "rénové": rentabilite.lire_cout({"prix_de_reference": {"isolation_combles_perdus_m2": 110}})}
    f = _calculer(couts)["scenarios"]["rénové"]["fourchette"]["investissement_eur"]
    assert f == {"bas": 2600, "median": 4000, "haut": 5700}


def test_sans_reference_la_sortie_ne_change_pas():
    couts = {"rénové": rentabilite.Cout(6000.0, 100.0, 30.0), "autre": rentabilite.Cout(1000.0)}
    sans_usage = rentabilite.calculer(couts, ORDRE, EUROS, {}, {}, 0.04, 0.02, None, {})
    avec_usage = _calculer(couts, usage="bureau", taux=0.04, derive=0.02)
    assert json.dumps(sans_usage, ensure_ascii=False) == json.dumps(avec_usage, ensure_ascii=False)
    assert all("fourchette" not in s and "prix_de_reference" not in s for s in avec_usage["scenarios"].values())
    assert not any("référence" in d and "coût de référence" in d for d in avec_usage["hypotheses"])
    texte = rentabilite.dire(avec_usage, {})
    assert texte[1] == "Retour sur investissement, face à « tel quel » (coûts donnés par l'étude)"
    assert not any("fourchette" in ligne for ligne in texte)


def test_chaque_valeur_porte_sa_marque():
    sans = ref.Reference("essai", "m²", 1, 2, 3, "lue", "p. 1", 2018, "HT", "[S] logement", "ADEME", True)
    with pytest.raises(ValueError, match="marque sans marque"):
        ref.controler_les_marques({"essai": sans})
    ref.controler_les_marques(ref.REFERENCES)
    assert all(r.perimetre.startswith("[S]") for r in ref.REFERENCES.values())


def test_le_rendu_suit_le_format_des_resultats():
    couts = {"rénové": rentabilite.lire_cout({"prix_de_reference": {"fenetres": 12}, "duree_de_vie_ans": 30}),
             "autre": rentabilite.Cout(500.0)}
    rendu = _calculer(couts, usage="enseignement", taux=0.04, derive=0.02)
    schema = resultats.lire_le_schema()
    erreurs = []
    resultats._controler(rendu, schema["properties"]["rentabilite"], schema, "rentabilite", erreurs)
    assert erreurs == []
    assert "fourchette" not in rendu["scenarios"]["autre"]


def test_le_fichier_d_etude_les_lit_et_les_refuse(tmp_path):
    fichier = tmp_path / "etude.toml"
    fichier.write_text('maquette = "a.ifc"\n[[scenario]]\nnom = "tel quel"\n[[scenario]]\nnom = "isolé"\n'
                       '[scenario.cout]\nprix_de_reference = { isolation_murs_par_l_exterieur_m2 = 420, fenetres = 24 }\n',
                       encoding="utf-8")
    lue = etude.lire(fichier)
    assert lue.scenarios[1].cout.prix_de_reference == (("isolation_murs_par_l_exterieur_m2", 420.0), ("fenetres", 24.0))
    fichier.write_text('maquette = "a.ifc"\n[[scenario]]\nnom = "tel quel"\n[[scenario]]\nnom = "bso"\n'
                       '[scenario.cout]\nprix_de_reference = { bso = 40 }\n', encoding="utf-8")
    with pytest.raises(etude.EtudeInvalide, match="scénario « bso », \\[scenario.cout\\].*aucune source publique"):
        etude.lire(fichier)


# Relu le 16/12/2026 dans les PDF : (valeur seule, année des prix ou None, début des taxes, début de la source, page).
VALEURS_SEULES = {
    "mur_vegetalise_m2": (700, None, "HT", "Plante & Cité", "p. 3"),                    # « de l'ordre de 700 € HT/m² »
    "toiture_vegetalisee_extensive_m2": (60, None, "non dit par la source", "ADEME", "p. 35"),
    "arbre_plante_espace_urbain": (1000, None, "non dit par la source", "ADEME", "p. 31"),
    "toit_clair_entree_de_gamme_m2": (20, None, "HT", "CSTB", "p. 71"),                 # durée de vie 5 ans
    "toit_clair_moyenne_gamme_m2": (25, None, "HT", "CSTB", "p. 71"),                   # 8 ans
    "toit_clair_haut_de_gamme_m2": (35, None, "HT", "CSTB", "p. 71"),                   # 20 ans, jugée excessive
}


@pytest.mark.parametrize("cle", sorted(VALEURS_SEULES))
def test_la_vegetation_et_le_toit_clair_sont_des_valeurs_seules_sans_annee_supposee(cle):
    valeur, annee, taxes, source, page = VALEURS_SEULES[cle]
    lue = ref.REFERENCES[cle]
    assert (lue.bas, lue.median, lue.haut, lue.annee_des_prix) == (valeur, valeur, valeur, annee)
    assert lue.une_seule_valeur and lue.lecture and lue.marque == "[S]" and not lue.logement
    assert lue.taxes.startswith(taxes) and "[S]" in lue.taxes and lue.source.startswith(source) and page in lue.ou
    assert "non dit par la source" in lue.perimetre
    cout = rentabilite.lire_cout({"prix_de_reference": {cle: 10}})
    rendu = _calculer({"rénové": cout}, usage="bureau")
    f = rendu["scenarios"]["rénové"]["fourchette"]["investissement_eur"]
    assert f == {"bas": 10 * valeur, "median": 10 * valeur, "haut": 10 * valeur}
    demande = rendu["scenarios"]["rénové"]["prix_de_reference"][0]
    assert demande["annee_des_prix"] is None and demande["emprunt"] is None
    schema = resultats.lire_le_schema()
    erreurs = []
    resultats._controler(rendu, schema["properties"]["rentabilite"], schema, "rentabilite", erreurs)
    assert erreurs == []
    texte = "\n".join(rendu["hypotheses"])
    assert "une seule valeur" in texte and "année des prix non dite par la source" in texte
    assert "quartile bas, médiane" not in texte and "aucune année dite" in texte


def test_le_toit_clair_dit_que_c_est_un_prix_de_fournisseur_sans_le_nommer():
    for cle in ("toit_clair_entree_de_gamme_m2", "toit_clair_moyenne_gamme_m2", "toit_clair_haut_de_gamme_m2"):
        lue = ref.REFERENCES[cle]
        assert "PRIX DE FOURNISSEUR" in lue.perimetre and "COVALBA" not in lue.perimetre + lue.source + lue.ou
    assert "20 ans" in ref.REFERENCES["toit_clair_haut_de_gamme_m2"].perimetre
    assert "excessive" in ref.REFERENCES["toit_clair_haut_de_gamme_m2"].ou
    assert "5 ans" in ref.REFERENCES["toit_clair_entree_de_gamme_m2"].perimetre


def test_l_entretien_lu_du_mur_vegetalise_n_est_pas_ajoute():
    lue = ref.REFERENCES["mur_vegetalise_m2"]
    assert "60 € HT/m² par an" in lue.ou and "N'EST PAS AJOUTÉ" in lue.ou
    rendu = _calculer({"rénové": rentabilite.lire_cout({"prix_de_reference": {"mur_vegetalise_m2": 20}})})
    assert rendu["scenarios"]["rénové"]["entretien_en_plus_eur_an"] == 0


def test_une_annee_non_dite_doit_etre_dite_et_les_taxes_non_dites_se_melent_en_le_disant():
    sans = ref.Reference("essai", "m²", 1, 1, 1, "[S]", "p. 1", None, "HT [S]", "[S] logement", "ADEME", False)
    with pytest.raises(ValueError, match="année des prix absente"):
        ref.controler_les_marques({"essai": sans})
    cout = rentabilite.lire_cout({"prix_de_reference": {"mur_vegetalise_m2": 5, "arbre_plante_espace_urbain": 2}})
    texte = "\n".join(_calculer({"rénové": cout})["hypotheses"])
    assert "taxes mêlées : HT, taxes non dites" in texte

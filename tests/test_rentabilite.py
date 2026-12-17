"""Le retour sur investissement sur les coûts donnés (rayflect.rentabilite), sans EnergyPlus.

Rien n'est supposé : sans coût, rien ne sort ; sans taux ni dérive, pas de valeur actuelle nette. Les cas limites :
économie nulle ou négative, scénario plus cher en énergie, coût nul, retour au-delà de la durée de vie.
"""

import pytest

from rayflect import energie, rentabilite, resultats

ORDRE = ["tel quel", "isolé", "pire", "gratuit"]
EUROS = {"tel quel": 2000.0, "isolé": 1400.0, "pire": 2100.0, "gratuit": 1900.0}


def _calculer(couts, taux=None, derive=None, systemes=None, carbone=None, euros=EUROS):
    return rentabilite.calculer(couts, ORDRE, euros, {}, {}, taux, derive, systemes, carbone or {})


def test_sans_cout_rien_ne_sort():
    assert _calculer({}) is None
    assert _calculer({"tel quel": rentabilite.Cout(500.0)}) is None   # la référence seule ne se compare à rien


def test_le_delai_simple_et_l_entretien():
    rendu = _calculer({"isolé": rentabilite.Cout(12000.0, 100.0, 30.0)})
    isole = rendu["scenarios"]["isolé"]
    assert isole["depense_evitee_eur_an"] == 600 and isole["gain_net_eur_an"] == 500
    assert isole["retour_simple_ans"] == 24.0 and isole["remarque"] is None
    assert isole["valeur_actuelle_nette_eur"] is None
    assert any("ne suppose ni taux ni dérive" in d for d in rendu["hypotheses"])


def test_l_entretien_non_donne_est_dit():
    rendu = _calculer({"isolé": rentabilite.Cout(6000.0)})
    assert rendu["scenarios"]["isolé"]["retour_simple_ans"] == 10.0
    assert any("entretien non donné, compté nul" in d for d in rendu["hypotheses"])


def test_la_valeur_actuelle_nette_seulement_avec_taux_derive_et_duree():
    rendu = _calculer({"isolé": rentabilite.Cout(6000.0, 0.0, 20.0)}, taux=0.04, derive=0.02)
    # -6000 + somme de 600 × 1,02^(t-1) / 1,04^t sur 20 ans
    attendu = -6000 + sum(600 * 1.02 ** (t - 1) / 1.04 ** t for t in range(1, 21))
    assert rendu["scenarios"]["isolé"]["valeur_actuelle_nette_eur"] == round(attendu)
    # sans durée de vie, pas de VAN même avec taux et dérive
    rendu = _calculer({"isolé": rentabilite.Cout(6000.0)}, taux=0.04, derive=0.02)
    assert rendu["scenarios"]["isolé"]["valeur_actuelle_nette_eur"] is None
    # à taux et dérive nuls, la VAN est la somme des gains moins l'investissement
    assert rentabilite.valeur_actuelle_nette(1000.0, 100.0, 10.0, 12, 0.0, 0.0) == pytest.approx(80.0)


def test_un_scenario_plus_cher_en_energie_n_a_pas_de_retour():
    pire = _calculer({"pire": rentabilite.Cout(3000.0)})["scenarios"]["pire"]
    assert pire["depense_evitee_eur_an"] == -100 and pire["retour_simple_ans"] is None
    assert "plus cher en énergie" in pire["remarque"]


def test_une_economie_mangee_par_l_entretien_n_a_pas_de_retour():
    gratuit = _calculer({"gratuit": rentabilite.Cout(1000.0, 100.0)})["scenarios"]["gratuit"]
    assert gratuit["gain_net_eur_an"] == 0 and gratuit["retour_simple_ans"] is None
    assert gratuit["remarque"] == "aucune économie nette par an"


def test_un_cout_nul_se_rembourse_tout_de_suite():
    gratuit = _calculer({"gratuit": rentabilite.Cout(0.0)})["scenarios"]["gratuit"]
    assert gratuit["retour_simple_ans"] == 0.0 and "rien à rembourser" in gratuit["remarque"]


def test_un_retour_au_dela_de_la_duree_de_vie_est_dit():
    isole = _calculer({"isolé": rentabilite.Cout(30000.0, 0.0, 25.0)})["scenarios"]["isolé"]
    assert isole["retour_simple_ans"] == 50.0 and isole["remarque"] == "au-delà de la durée de vie donnée"


def test_sans_prix_rien_ne_se_chiffre_et_c_est_demande():
    rendu = _calculer({"isolé": rentabilite.Cout(6000.0)}, euros={n: None for n in ORDRE})
    assert rendu["scenarios"]["isolé"]["retour_simple_ans"] is None
    assert any(d.startswith("À DEMANDER") for d in rendu["hypotheses"])


def test_le_photovoltaique_et_le_capteur_entrent_dans_la_depense():
    pv = {"euros": {"achat_evite_euros": 300, "surplus_euros": 50}}
    capteur = {"euros": {"net_euros": 40}}
    assert rentabilite.depense_par_an(1000.0, pv, capteur) == 610.0
    assert rentabilite.depense_par_an(1000.0, {"euros": {"achat_evite_euros": None}}, None) is None


def test_l_ecart_de_puissance_et_le_retour_carbone_sont_a_cote():
    systemes = {"scenarios": {"tel quel": {"chauffage": {"puissance_requise_kw": 80.0}},
                              "isolé": {"chauffage": {"puissance_requise_kw": 68.5}}}}
    rendu = _calculer({"isolé": rentabilite.Cout(6000.0)}, systemes=systemes, carbone={"isolé": {"retour_ans": 9.5}})
    isole = rendu["scenarios"]["isolé"]
    assert isole["ecart_puissance_requise_kw"] == -11.5 and isole["retour_carbone_ans"] == 9.5
    texte = "\n".join(rentabilite.dire(rendu, {"isolé": "(2)"}))
    assert "retour carbone, ans" in texte and "jamais converti en euros" in texte


def test_un_cout_de_la_reference_se_retranche():
    rendu = _calculer({"tel quel": rentabilite.Cout(1000.0, 50.0), "isolé": rentabilite.Cout(7000.0, 50.0)})
    isole = rendu["scenarios"]["isolé"]
    assert isole["investissement_eur"] == 6000 and isole["entretien_en_plus_eur_an"] == 0
    assert isole["retour_simple_ans"] == 10.0


def test_ce_qui_se_saisit_mal_est_refuse():
    with pytest.raises(rentabilite.CoutInvalide, match="clés inconnues : prix"):
        rentabilite.lire_cout({"investissement_eur": 10, "prix": 3})
    with pytest.raises(rentabilite.CoutInvalide, match="investissement_eur manque"):
        rentabilite.lire_cout({"entretien_eur_an": 10})
    with pytest.raises(rentabilite.CoutInvalide, match="positif"):
        rentabilite.lire_cout({"investissement_eur": -1})
    with pytest.raises(rentabilite.CoutInvalide, match="strictement positif"):
        rentabilite.lire_cout({"investissement_eur": 1, "duree_de_vie_ans": 0})
    with pytest.raises(energie.EnergieInvalide, match="taux_d_actualisation"):
        energie.Energie("gaz", taux_d_actualisation=4)
    with pytest.raises(energie.EnergieInvalide, match="taux_d_actualisation"):
        energie.Energie("gaz", taux_d_actualisation=-0.01)
    assert energie.Energie("gaz", derive_du_prix_de_l_energie=-0.01).derive_du_prix_de_l_energie == -0.01


def test_le_rendu_suit_le_format_des_resultats():
    rendu = _calculer({"isolé": rentabilite.Cout(6000.0, 0.0, 20.0), "pire": rentabilite.Cout(1.0)}, 0.04, 0.02)
    schema = resultats.lire_le_schema()
    erreurs = []
    resultats._controler(rendu, schema["properties"]["rentabilite"], schema, "rentabilite", erreurs)
    assert erreurs == []


# Le prix maximal : [energie] retour_vise_ans retourne la question, sans aucun coût supposé.

def _plafonds(couts, n=20, taux=None, derive=None, euros=EUROS):
    return rentabilite.prix_maximal(couts, ORDRE, euros, {}, {}, taux, derive, n)


def test_sans_retour_vise_pas_de_prix_maximal():
    assert _plafonds({}, n=None) is None
    assert _plafonds({"isolé": rentabilite.Cout(6000.0)}, n=None) is None


def test_le_prix_maximal_sans_aucun_cout_se_calcule_a_la_main():
    rendu = _plafonds({})
    # 2000 - 1400 = 600 € évités par an, entretien compté nul : 600 × 20 = 12 000 €
    isole = rendu["scenarios"]["isolé"]
    assert isole["gain_net_eur_an"] == 600 and isole["prix_maximal_eur"] == 12000
    assert isole["entretien_donne"] is False and isole["prix_maximal_actualise_eur"] is None
    assert rendu["scenarios"]["gratuit"]["prix_maximal_eur"] == 2000          # 100 × 20
    assert list(rendu["scenarios"]) == ORDRE[1:]                              # chaque scénario sauf la référence
    assert any("entretien non donné, compté nul" in d for d in rendu["hypotheses"])
    assert any("pas le confort" in d for d in rendu["hypotheses"])
    assert _plafonds({}, n=12.5)["scenarios"]["isolé"]["prix_maximal_eur"] == 7500


def test_l_entretien_baisse_le_prix_maximal():
    rendu = _plafonds({"isolé": rentabilite.Cout(6000.0, 100.0)})
    isole = rendu["scenarios"]["isolé"]
    assert isole["gain_net_eur_an"] == 500 and isole["prix_maximal_eur"] == 10000 and isole["entretien_donne"]
    # l'entretien seul, sans investissement, ne se lit qu'avec retour_vise_ans
    seul = rentabilite.lire_cout({"entretien_eur_an": 100}, entretien_seul=True)
    assert seul.investissement_donne is False and seul.entretien_eur_an == 100.0
    assert _plafonds({"isolé": seul})["scenarios"]["isolé"]["prix_maximal_eur"] == 10000
    # et ce coût sans investissement n'a pas de retour simple : il n'entre pas dans le retour
    assert _calculer({"isolé": seul}) is None


def test_un_gain_nul_ou_negatif_ne_donne_aucun_prix():
    rendu = _plafonds({"gratuit": rentabilite.Cout(0.0, 100.0)}, taux=0.04, derive=0.02)
    for nom in ("pire", "gratuit"):     # -100 € par an, et 100 - 100 = 0
        un = rendu["scenarios"][nom]
        assert un["prix_maximal_eur"] is None and un["prix_maximal_actualise_eur"] is None
        assert un["remarque"] == "aucun prix : pas d'économie nette"
    texte = "\n".join(rentabilite.dire(None, {}, rendu))
    assert "« pire » : aucun prix : pas d'économie nette" in texte and "-2000" not in texte


def test_le_prix_maximal_actualise_annule_la_valeur_actuelle_nette():
    rendu = _plafonds({"isolé": rentabilite.Cout(0.0, 50.0)}, taux=0.04, derive=0.02)
    isole = rendu["scenarios"]["isolé"]
    attendu = sum((600 * 1.02 ** (t - 1) - 50) / 1.04 ** t for t in range(1, 21))
    assert isole["prix_maximal_actualise_eur"] == round(attendu)
    assert isole["prix_maximal_eur"] == 11000
    # à ce prix, la VAN sur 20 ans est nulle, à l'arrondi à l'euro près
    assert abs(rentabilite.valeur_actuelle_nette(isole["prix_maximal_actualise_eur"], 600, 50, 20, 0.04, 0.02)) <= 0.5
    texte = "\n".join(rentabilite.dire(None, {}, rendu))
    assert f"prix maximal en 20 ans, actualisé, €{'':<4}" in texte and str(round(attendu)) in texte


def test_sans_depense_le_prix_maximal_est_demande():
    rendu = _plafonds({}, euros={n: None for n in ORDRE})
    assert rendu["scenarios"]["isolé"]["prix_maximal_eur"] is None
    assert rendu["scenarios"]["isolé"]["remarque"] == "aucun prix : dépense d'énergie inconnue"
    assert rendu["hypotheses"][0].startswith("À DEMANDER")


def test_le_retour_vise_se_saisit_entre_0_et_100_ans():
    assert energie.Energie("gaz", retour_vise_ans=20).retour_vise_ans == 20
    assert energie.Energie("gaz", retour_vise_ans=100).retour_vise_ans == 100
    for mauvais in (0, -5, 100.5, True, "20", float("nan")):
        with pytest.raises(energie.EnergieInvalide, match="retour_vise_ans"):
            energie.Energie("gaz", retour_vise_ans=mauvais)
    with pytest.raises(rentabilite.CoutInvalide, match="ne se lit qu'avec \\[energie\\] retour_vise_ans"):
        rentabilite.lire_cout({"entretien_eur_an": 100})


def test_le_prix_maximal_va_dans_le_tableau_du_retour():
    couts = {"isolé": rentabilite.Cout(6000.0, 0.0, 20.0)}
    sans = rentabilite.dire(_calculer(couts, 0.04, 0.02), {"isolé": "(2)"})
    avec = rentabilite.dire(_calculer(couts, 0.04, 0.02), {"isolé": "(2)"}, _plafonds(couts, taux=0.04, derive=0.02))
    # sans retour visé, la sortie est celle d'avant ; avec, les colonnes sont tous les scénarios autres que la référence
    assert rentabilite.dire(_calculer(couts, 0.04, 0.02), {"isolé": "(2)"}, None) == sans
    assert not any("prix maximal" in ligne for ligne in sans)
    entete = next(ligne for ligne in avec if "(2)" in ligne)
    assert all(n in entete for n in ("pire", "gratuit"))
    simple = next(ligne for ligne in avec if ligne.startswith("prix maximal en 20 ans, simple"))
    assert simple == f"{'prix maximal en 20 ans, simple, €':<40}{12000:>15}{'':>15}{2000:>15}"     # « pire » : vide
    assert sum("ne suppose ni taux ni dérive" in ligne for ligne in avec) == 0
    assert sum("taux d'actualisation 0.04" in ligne for ligne in avec) == 2     # la VAN et le prix actualisé


def test_le_prix_maximal_suit_le_format_des_resultats():
    rendu = _plafonds({"isolé": rentabilite.Cout(0.0, 50.0)}, taux=0.04, derive=0.02)
    schema = resultats.lire_le_schema()
    erreurs = []
    resultats._controler(rendu, schema["properties"]["prix_maximal"], schema, "prix_maximal", erreurs)
    assert erreurs == []
    rendu["scenarios"]["isolé"]["prix_maximal_eur"] = -1
    resultats._controler(rendu, schema["properties"]["prix_maximal"], schema, "prix_maximal", erreurs)
    assert erreurs


def test_l_etude_lit_le_retour_vise_et_l_entretien_seul(tmp_path):
    from rayflect import etude
    scenario = '[[scenario]]\nnom = "sans"\n[[scenario]]\nnom = "toit"\n[scenario.cout]\nentretien_eur_an = 40\n'
    fichier = tmp_path / "etude.toml"
    fichier.write_text('maquette = "a.ifc"\n[energie]\nchauffage = "gaz"\n' + scenario, encoding="utf-8")
    with pytest.raises(etude.EtudeInvalide, match="« toit », \\[scenario.cout\\] : investissement_eur manque"):
        etude.lire(fichier)
    fichier.write_text('maquette = "a.ifc"\n[energie]\nchauffage = "gaz"\nretour_vise_ans = 20\n' + scenario,
                       encoding="utf-8")
    lue = etude.lire(fichier)
    assert lue.energie.retour_vise_ans == 20 and lue.scenarios[1].cout.investissement_donne is False
    fichier.write_text('maquette = "a.ifc"\n[energie]\nchauffage = "gaz"\nretour_vise_ans = 0\n', encoding="utf-8")
    with pytest.raises(etude.EtudeInvalide, match="\\[energie\\] : retour_vise_ans : 0"):
        etude.lire(fichier)

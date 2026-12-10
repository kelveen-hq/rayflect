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

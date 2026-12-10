"""Le capteur solaire à air : le bilan de la tôle, l'échange avec l'air, le couplage au bâtiment, l'élément d'étude."""

import csv
from dataclasses import replace
from datetime import date

import pytest

from rayflect import capteur_solaire_a_air as capteurs
from rayflect import energie as energies
from rayflect import etude
from rayflect import horloge as horloges
from rayflect import hypotheses as hyp

HIVER = dict(t_dehors_c=5.0, vent_m_s=1.0, t_ciel_c=-10.0)


def _heure(soleil=700.0, debit=73.2, tole="pleine", eps=0.4, **change):
    conditions = {**HIVER, **change}
    return capteurs.bilan_de_l_heure(soleil, conditions["t_dehors_c"], conditions["vent_m_s"], conditions["t_ciel_c"],
                                     debit, tole, 0.9, 0.9, eps)


# --- Le bilan de la tôle ------------------------------------------------------------------------------------------

@pytest.mark.parametrize("tole", capteurs.TOLES)
def test_sans_soleil_rien(tole):
    nuit = _heure(soleil=0.0, tole=tole)
    assert nuit.puissance_w_m2 <= 0            # la tôle rayonne vers un ciel froid : l'air sort plus froid
    assert nuit.t_sortie_c <= HIVER["t_dehors_c"]
    assert nuit.rendement is None


@pytest.mark.parametrize("tole", capteurs.TOLES)
@pytest.mark.parametrize("soleil", [0.0, 150.0, 700.0, 1000.0])
def test_conservation_de_l_energie(tole, soleil):
    for vent in (0.0, 2.0, 7.0):
        heure = _heure(soleil=soleil, tole=tole, vent_m_s=vent)
        pertes = capteurs.pertes_de_la_face_avant(heure, HIVER["t_dehors_c"], vent, HIVER["t_ciel_c"], tole)
        # le soleil absorbé = la chaleur prise par l'air + les pertes de la face avant, à 0,01 W/m² près
        assert abs(0.9 * soleil - heure.puissance_w_m2 - pertes) < 0.01


@pytest.mark.parametrize("tole", capteurs.TOLES)
def test_plus_de_debit_air_moins_chaud_mais_plus_de_chaleur(tole):
    faible, fort = _heure(debit=30.0, tole=tole), _heure(debit=120.0, tole=tole)
    assert fort.t_sortie_c < faible.t_sortie_c
    assert fort.puissance_w_m2 > faible.puissance_w_m2
    # ...et avec l'efficacité que le débit fait changer
    eps = (capteurs.efficacite_perforee if tole == "perforee" else lambda q: capteurs.efficacite_pleine(q, 6.0))
    faible = _heure(debit=30.0, tole=tole, eps=eps(30.0))
    fort = _heure(debit=120.0, tole=tole, eps=eps(120.0))
    assert fort.t_sortie_c < faible.t_sortie_c and fort.puissance_w_m2 > faible.puissance_w_m2


def test_plus_de_vent_moins_de_rendement():
    rendements = [_heure(tole="pleine", vent_m_s=v).rendement for v in (0.0, 1.0, 3.0, 6.0)]
    assert rendements == sorted(rendements, reverse=True) and rendements[0] > rendements[-1]
    # La tôle perforée ne perd rien au vent jusqu'à 5 m/s (EnergyPlus), puis perd.
    perfore = [_heure(tole="perforee", eps=0.7, vent_m_s=v).rendement for v in (0.0, 3.0, 5.0, 6.0, 9.0)]
    assert perfore[0] == perfore[1] == perfore[2] > perfore[3] > perfore[4]


def test_la_tole_perforee_rend_plus_que_la_pleine_au_meme_debit():
    perfore = _heure(tole="perforee", eps=capteurs.efficacite_perforee(73.2))
    pleine = _heure(tole="pleine", eps=capteurs.efficacite_pleine(73.2, 6.0))
    assert perfore.rendement > pleine.rendement


def test_temperature_du_ciel():
    # 300 W/m² d'infrarouge : (300 / σ)^0,25 = 269,7 K
    assert capteurs.temperature_du_ciel(300.0) == pytest.approx(269.71 - 273.15, abs=0.01)
    with pytest.raises(ValueError):
        capteurs.temperature_du_ciel(9999.0)


# --- L'efficacité d'échange ---------------------------------------------------------------------------------------

def test_efficacite_perforee_de_kutscher():
    sigma = capteurs.porosite_en_quinconce(0.0016, 0.01689)
    assert sigma == pytest.approx(0.00814, abs=1e-5)
    eps = capteurs.efficacite_perforee(73.2)
    assert 0.65 < eps < 0.73
    assert capteurs.efficacite_perforee(150.0) < eps < capteurs.efficacite_perforee(30.0)
    assert capteurs.efficacite_perforee(73.2, vent_m_s=2.0) > eps     # le vent de travers ajoute un peu d'échange


def test_efficacite_pleine_de_mcadams():
    assert capteurs.convection_de_la_lame(73.2, 6.0, 0.1) == pytest.approx(5.62 + 3.9 * 73.2 * 6.0 / 3600 / 0.1)
    assert capteurs.efficacite_pleine(73.2, 10.0) > capteurs.efficacite_pleine(73.2, 3.0)
    assert capteurs.efficacite_pleine(150.0, 6.0) < capteurs.efficacite_pleine(30.0, 6.0)


def test_efficacite_donnee_ou_calculee():
    donnee = capteurs.CapteurSolaireAAir(tole="pleine", efficacite_d_echange=0.55)
    assert capteurs.efficacite(donnee, 6.0) == (0.55, "donnée")
    pleine = capteurs.CapteurSolaireAAir(tole="pleine")
    assert capteurs.efficacite(pleine, 6.0)[0] == pytest.approx(capteurs.efficacite_pleine(capteurs.DEBIT_CONSEILLE_M3_H_M2,
                                                                                            6.0))
    trajet = capteurs.CapteurSolaireAAir(tole="pleine", hauteur_du_trajet_m=3.0)
    assert capteurs.efficacite(trajet, 6.0)[0] < capteurs.efficacite(pleine, 6.0)[0]


# --- Le couplage au bâtiment --------------------------------------------------------------------------------------

def _coupler(**change):
    reglages = dict(debit_du_capteur_m3_h=1000.0, t_sortie_c=[25.0], t_dehors_c=[5.0], t_dedans_c=[20.0],
                    air_neuf_m3_h=[1000.0], besoin_kwh=[50.0])
    reglages.update(change)
    return capteurs.coupler(**reglages)


def test_l_air_remplace_l_air_neuf():
    rendu = _coupler()
    attendu = 0.34 * 1000.0 * 20.0 / 1000.0      # 6,8 kWh
    assert rendu["evite_kwh"][0] == pytest.approx(attendu)
    assert rendu["produite_kwh"][0] == pytest.approx(attendu)
    assert rendu["non_utilisee_kwh"][0] == pytest.approx(0.0)
    assert rendu["en_marche"][0] == 1.0 and rendu["debit_souffle_m3_h"][0] == 1000.0


def test_le_chauffage_evite_est_borne_par_le_besoin_le_reste_est_devie():
    rendu = _coupler(besoin_kwh=[2.0])
    assert rendu["evite_kwh"][0] == pytest.approx(2.0)
    assert rendu["non_utilisee_kwh"][0] == pytest.approx(6.8 - 2.0)
    sans_besoin = _coupler(besoin_kwh=[0.0])
    assert sans_besoin["evite_kwh"][0] == 0.0 and sans_besoin["en_marche"][0] == 0.0
    assert sans_besoin["non_utilisee_kwh"][0] == pytest.approx(sans_besoin["produite_kwh"][0])


def test_l_air_en_plus_ne_compte_qu_au_dessus_de_la_piece():
    rendu = _coupler(air_neuf_m3_h=[400.0])
    attendu = 0.34 * (400.0 * 20.0 + 600.0 * (25.0 - 20.0)) / 1000.0
    assert rendu["evite_kwh"][0] == pytest.approx(attendu)
    tiede = _coupler(air_neuf_m3_h=[400.0], t_sortie_c=[18.0])
    assert tiede["evite_kwh"][0] == pytest.approx(0.34 * 400.0 * 13.0 / 1000.0)
    assert tiede["debit_souffle_m3_h"][0] == 400.0            # l'air plus froid que dedans n'est pas soufflé


def test_la_double_flux_ne_laisse_que_sa_part():
    assert _coupler(recuperation=0.73)["evite_kwh"][0] == pytest.approx(6.8 * 0.27)


def test_le_seuil_et_les_heures_de_marche():
    assert _coupler(t_sortie_c=[6.5])["produite_kwh"][0] == 0.0           # 1,5 K : sous les 2 K
    assert _coupler(t_sortie_c=[6.5], seuil_k=1.0)["produite_kwh"][0] > 0
    hors_ventilation = _coupler(air_neuf_m3_h=[0.0])
    assert hors_ventilation["produite_kwh"][0] == 0.0
    au_besoin = _coupler(air_neuf_m3_h=[0.0], marche="besoin")
    assert au_besoin["evite_kwh"][0] == pytest.approx(0.34 * 1000.0 * 5.0 / 1000.0)


def test_le_ventilateur():
    assert _coupler()["ventilateur_kwh"][0] == 0.0
    rendu = _coupler(puissance_specifique_w_m3_h=0.25)
    assert rendu["ventilateur_kwh"][0] == pytest.approx(0.25)
    assert _coupler(puissance_specifique_w_m3_h=0.25, besoin_kwh=[0.0])["ventilateur_kwh"][0] == 0.0
    # Le seuil monte au point où la chaleur paie l'électricité : 1,2 W par m³/h → 3,5 K
    assert capteurs.CapteurSolaireAAir(tole="pleine", puissance_specifique_w_m3_h=1.2).seuil_k() == pytest.approx(
        1.2 / 0.34)


def test_l_air_neuf_suit_l_heure_d_ete():
    bureau = hyp.usage_regle("bureau")
    paris = horloges.Horloge("legale", "Europe/Paris", (date(2017, 3, 26), date(2017, 10, 28)))
    parts = capteurs.air_neuf_horaire(bureau, paris)
    hiver = (date(2017, 1, 10) - date(2017, 1, 1)).days * 24      # un mardi
    ete = (date(2017, 6, 13) - date(2017, 1, 1)).days * 24        # un mardi
    assert parts[hiver + 7] == 0.0 and parts[hiver + 8] == 1.0 and parts[hiver + 17] == 1.0
    assert parts[ete + 7] == 1.0 and parts[ete + 17] == 0.0       # 8 h et 18 h légales : 7 h et 17 h normales
    assert len(parts) == 8760
    reduit = capteurs.air_neuf_horaire(bureau, paris, reduit_m3_h_m2=bureau.air_neuf_m3_h_m2 / 2, avance_h=1)
    assert reduit[hiver + 7] == 1.0 and reduit[hiver + 3] == pytest.approx(0.5)


def test_le_bilan_de_l_annee_et_le_fichier(tmp_path):
    n = 8760
    series = {"evite_kwh": [1.0] * n, "produite_kwh": [2.0] * n, "non_utilisee_kwh": [1.0] * n,
              "ventilateur_kwh": [0.0] * n, "en_marche": [1.0] * n}
    an = capteurs.resumer(series, [4.0] * n, [4000.0] * n, ventilateur_compte=False)
    assert an["chauffage_evite_kwh"] == 8760 and an["besoin_de_chauffage_kwh"] == 4 * 8760
    assert an["part_du_besoin_couverte"] == 0.25 and an["rendement_en_marche"] == 0.5
    assert an["ventilateur_kwh"] is None and an["par_mois"][0]["chauffage_evite_kwh"] == 31 * 24
    assert len(an["par_mois"]) == 12
    colonnes = {c: [0.0] * 3 for c in capteurs.SERIES}
    chemin = tmp_path / "h.csv"
    capteurs.ecrire(chemin, ["2017-01-01 00:00", "2017-01-01 01:00", "2017-01-01 02:00"], colonnes)
    with open(chemin, encoding="utf-8") as flux:
        lignes = list(csv.reader(flux))
    assert lignes[0] == ["date_heure_normale"] + list(capteurs.SERIES) and len(lignes) == 4
    with pytest.raises(ValueError):
        capteurs.ecrire(chemin, ["2017-01-01 00:00"], colonnes)


# --- La surface, l'élément, l'énergie -----------------------------------------------------------------------------

MURS = {"S": {"murs": {"a": 40.0}, "aire_opaque_m2": 40.0, "hauteur_m": 6.0, "milieu_m": 3.0},
        "E": {"murs": {"b": 20.0}, "aire_opaque_m2": 20.0, "hauteur_m": 6.0, "milieu_m": 3.0}}


def test_la_surface():
    capteur = capteurs.CapteurSolaireAAir(tole="pleine", orientations=("S", "E"), debit_m3_h_m2=50.0)
    aires, origine = capteurs.surfaces(capteur, MURS, air_neuf_m3_h=1500.0)
    assert aires == pytest.approx({"S": 20.0, "E": 10.0}) and "FEMP" in origine
    aires, origine = capteurs.surfaces(capteur, MURS, air_neuf_m3_h=6000.0)
    assert sum(aires.values()) == pytest.approx(60.0) and "bornée" in origine
    part = replace(capteur, part_de_la_facade=0.5)
    assert sum(capteurs.surfaces(part, MURS, 0.0)[0].values()) == pytest.approx(30.0)
    with pytest.raises(capteurs.CapteurInvalide):
        capteurs.surfaces(replace(capteur, surface_m2=61.0), MURS, 0.0)
    with pytest.raises(capteurs.CapteurInvalide):
        capteurs.surfaces(capteur, MURS, air_neuf_m3_h=0.0)


@pytest.mark.parametrize("fiche", [{}, {"tole": "ondulee"}, {"tole": "pleine", "orientations": ("SUD",)},
                                   {"tole": "pleine", "surface_m2": 10.0, "part_de_la_facade": 0.5},
                                   {"tole": "pleine", "absorption": 1.2}, {"tole": "pleine", "debit_m3_h_m2": 0},
                                   {"tole": "pleine", "marche": "toujours"}, {"tole": "pleine", "ecart_minimal_k": -1}])
def test_un_capteur_mal_decrit_est_refuse(fiche):
    with pytest.raises(capteurs.CapteurInvalide):
        capteurs.CapteurSolaireAAir(**fiche)


def test_l_element_d_etude(tmp_path):
    texte = '''usage = "bureau"
[lieu]
latitude = 44.84
longitude = -0.57
[batiment]
longueur_m = 20.0
largeur_m = 10.0
niveaux = 1
hauteur_d_etage_m = 3.0
[[scenario]]
nom = "capteur"
[[scenario.element]]
type = "capteur_solaire_a_air"
tole = "perforee"
orientations = ["S", "SE"]
'''
    fichier = tmp_path / "etude.toml"
    fichier.write_text(texte, encoding="utf-8")
    pose = etude.lire(fichier).scenarios[0].elements[0]
    assert isinstance(pose, capteurs.CapteurSolaireAAir) and pose.orientations == ("S", "SE")
    fichier.write_text(texte + '[[scenario.element]]\ntype = "capteur_solaire_a_air"\ntole = "pleine"\n', encoding="utf-8")
    with pytest.raises(etude.EtudeInvalide, match="un seul"):
        etude.lire(fichier)
    fichier.write_text(texte.replace('tole = "perforee"', ''), encoding="utf-8")
    with pytest.raises(etude.EtudeInvalide, match="tole à donner"):
        etude.lire(fichier)


def test_l_energie_du_capteur():
    config = energies.Energie(chauffage="gaz", prix_chauffage_eur_kwh=0.1, prix_electricite_eur_kwh=0.2)
    prix = {"gaz": energies.Prix(0.1, "donné"), "electricite": energies.Prix(0.2, "donné")}
    sans = energies.bilan_capteur_solaire_a_air(900.0, None, config, prix)
    assert sans["achat_evite_kwh"] == 1000 and sans["net_euros"] is None and sans["ventilateur_kwh"] is None
    avec = energies.bilan_capteur_solaire_a_air(900.0, 100.0, config, prix)
    assert avec["ventilateur_euros"] == 20 and avec["net_euros"] == avec["euros_evites"] - 20
    assert avec["ventilateur_kgco2"] == round(100.0 * energies.FACTEURS_KGCO2_KWH["electricite_chauffage"])


# --- Le recoupement avec les mesures indépendantes ------------------------------------------------------------------

def test_recoupement_grandeur_reelle_canada():
    """Mesquita et al., EuroSun 2024 : capteur perforé sélectif (0,935 ; 0,025), 2,70 kg/s sur 97,9 m², 0,9 m/s de vent,
    82 % de rendement journalier mesuré. La perte avant de 2,6 W/m².K en est tirée : le bilan doit le retrouver."""
    debit = 2.70 / 97.9 / 1.2 * 3600.0
    heure = capteurs.bilan_de_l_heure(487.0, -0.5, 0.9, -20.5, debit, "perforee", 0.935, 0.025,
                                      capteurs.efficacite_perforee(debit))
    assert heure.rendement == pytest.approx(0.82, abs=0.015)


@pytest.mark.parametrize("soleil, dehors, vent", [(400.0, 5.0, 1.0), (600.0, 0.0, 1.0), (800.0, 0.0, 2.0)])
def test_recoupement_nrel(soleil, dehors, vent):
    """Fiche FEMP : capteur perforé noir du NREL, 4 CFM par ft² (73,2 m³/h par m²), 63 % mesurés, « typiquement 60 à
    65 % » par an, jusqu'à 40 °F (22 K) d'écart, environ 400 W/m² en plein soleil. Le bilan reste dans 5 points."""
    heure = capteurs.bilan_de_l_heure(soleil, dehors, vent, dehors - 20.0, 73.2, "perforee", 0.9, 0.9,
                                      capteurs.efficacite_perforee(73.2))
    assert 0.55 <= heure.rendement <= 0.65
    assert heure.t_sortie_c - dehors <= 22.2

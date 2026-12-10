"""Le capteur solaire à air de bout en bout, avec EnergyPlus : un bâtiment de bureaux d'un niveau à Denver, chauffé au gaz.

  - le capteur ne change rien au calcul du bâtiment : le besoin de chauffage et la puissance restent ceux du bâtiment
    sans capteur ; seules les sorties du soleil sur ses murs s'ajoutent ;
  - il évite du chauffage, au plus le besoin, mois par mois ; la tôle perforée en évite plus que la pleine ;
  - derrière une double flux, il en évite moins : l'échangeur rendait déjà une part de la chaleur de l'air neuf ;
  - le fichier horaire a ses 8 760 heures et ses colonnes s'additionnent comme le bilan ;
  - avec une puissance de ventilateur donnée, son électricité et le net en euros sortent.
Sauté sans EnergyPlus ou sans la météo de référence.
"""

import csv
import sys
from pathlib import Path

import pytest

pytest.importorskip("honeybee_energy")
from honeybee_energy.config import folders  # noqa: E402

if not folders.energyplus_exe:
    pytest.skip("EnergyPlus n'est pas installé", allow_module_level=True)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "verification"))
import reference  # noqa: E402

try:
    DENVER = reference.meteo_de_denver()
except reference.ReferenceIndisponible as erreur:
    pytest.skip(f"météo de référence indisponible : {erreur}", allow_module_level=True)

from rayflect import etude  # noqa: E402

ETUDE = '''usage = "bureau"
fenetres = "fermees"
ombres_tous_les_n_jours = 30
[lieu]
meteo = '{meteo}'
fuseau = "America/Denver"
[energie]
chauffage = "gaz"
prix_chauffage_eur_kwh = 0.1
prix_electricite_eur_kwh = 0.2
[batiment]
longueur_m = 20.0
largeur_m = 10.0
niveaux = 1
hauteur_d_etage_m = 3.0
vitrage_m2 = {{ S = 12.0, N = 8.0 }}
[[scenario]]
nom = "sans"
[[scenario]]
nom = "perforé"
[[scenario.element]]
type = "capteur_solaire_a_air"
tole = "perforee"
[[scenario]]
nom = "plein"
[[scenario.element]]
type = "capteur_solaire_a_air"
tole = "pleine"
puissance_specifique_w_m3_h = 0.2
[[scenario]]
nom = "double flux"
[[scenario.element]]
type = "ventilation"
double_flux = true
[[scenario]]
nom = "perforé et double flux"
[[scenario.element]]
type = "ventilation"
double_flux = true
[[scenario.element]]
type = "capteur_solaire_a_air"
tole = "perforee"
'''


@pytest.fixture(scope="module")
def calcul(tmp_path_factory):
    dossier = tmp_path_factory.mktemp("air")
    fichier = dossier / "etude.toml"
    fichier.write_text(ETUDE.format(meteo=DENVER), encoding="utf-8")
    sortie = dossier / "s"
    return etude.calculer(etude.lire(fichier), sortie, dire=lambda _texte: None), sortie


def test_le_capteur_ne_change_pas_le_calcul_du_batiment(calcul):
    bilan, _ = calcul
    for nom in ("perforé", "plein"):
        assert bilan["chauffage_kwh"][nom] == bilan["chauffage_kwh"]["sans"]
        assert bilan["puissance"][nom]["chauffage_au_jour_de_base_kw"] == bilan["puissance"]["sans"][
            "chauffage_au_jour_de_base_kw"]
    assert bilan["chauffage_kwh"]["perforé et double flux"] == bilan["chauffage_kwh"]["double flux"]
    assert set(bilan["capteur_solaire_a_air"]) == {"perforé", "plein", "perforé et double flux"}


def test_le_chauffage_evite_est_borne_par_le_besoin(calcul):
    bilan, _ = calcul
    for nom, un in bilan["capteur_solaire_a_air"].items():
        assert abs(un["besoin_de_chauffage_kwh"] - bilan["chauffage_kwh"][nom]) <= 2
        assert 0 < un["chauffage_evite_kwh"] <= un["besoin_de_chauffage_kwh"]
        assert un["chauffage_evite_kwh"] + un["chaleur_non_utilisee_kwh"] <= un["chaleur_produite_kwh"] + 2
        for mois in un["par_mois"]:
            assert mois["chauffage_evite_kwh"] <= mois["besoin_de_chauffage_kwh"] + 1
        assert 0 < un["part_du_besoin_couverte"] < 1
        assert 0.1 < un["rendement_en_marche"] < 0.9
        # Denver, une façade sud : plus de 1 000 kWh/m² de soleil par an sur le mur vertical.
        assert 900 < un["faces"]["S"]["soleil_kwh_m2"] < 1800


def test_la_tole_perforee_gagne_plus_et_la_double_flux_mange_le_gain(calcul):
    bilan, _ = calcul
    capteurs = bilan["capteur_solaire_a_air"]
    assert capteurs["perforé"]["chauffage_evite_kwh"] > capteurs["plein"]["chauffage_evite_kwh"]
    assert capteurs["perforé et double flux"]["chauffage_evite_kwh"] < capteurs["perforé"]["chauffage_evite_kwh"]
    assert capteurs["perforé et double flux"]["recuperation"] > 0


def test_le_ventilateur_et_le_net(calcul):
    bilan, _ = calcul
    plein, perfore = bilan["capteur_solaire_a_air"]["plein"], bilan["capteur_solaire_a_air"]["perforé"]
    assert plein["ventilateur_kwh"] > 0 and perfore["ventilateur_kwh"] is None
    assert plein["euros"]["net_euros"] == plein["euros"]["euros_evites"] - plein["euros"]["ventilateur_euros"]
    assert perfore["euros"]["net_euros"] is None
    assert any("ventilateur non compté" in d for d in perfore["dits"])
    assert any("À L'ESSAI" in d for d in plein["dits"]) and not any("À L'ESSAI" in d for d in perfore["dits"])


def test_le_fichier_horaire(calcul):
    bilan, sortie = calcul
    un = bilan["capteur_solaire_a_air"]["perforé"]
    with open(sortie / un["fichier"], encoding="utf-8") as flux:
        lignes = list(csv.DictReader(flux))
    assert len(lignes) == 8760
    assert lignes[0]["date_heure_normale"].endswith("00:00")
    assert abs(sum(float(ligne["evite_kwh"]) for ligne in lignes) - un["chauffage_evite_kwh"]) <= 1
    assert abs(sum(float(ligne["besoin_kwh"]) for ligne in lignes) - un["besoin_de_chauffage_kwh"]) <= 1
    en_marche = [ligne for ligne in lignes if ligne["en_marche"] == "1"]
    assert en_marche and all(float(ligne["t_sortie_c"]) > float(ligne["t_dehors_c"]) for ligne in en_marche)


def test_le_compte_rendu(calcul):
    bilan, _ = calcul
    texte = etude.presenter(bilan)
    assert "Capteur solaire à air en façade" in texte
    assert "le tableau du chauffage plus haut ne le compte pas" in texte
    assert "tôle perforée" in texte and "73,2 m³/h par m²" in texte

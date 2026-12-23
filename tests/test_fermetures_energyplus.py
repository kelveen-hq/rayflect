"""Les fermetures, les stores en toile et le pont thermique des balcons, joués par EnergyPlus.

Un logement d'un niveau, décrit par ses chiffres, à Denver (la météo de la norme ANSI/ASHRAE 140), climatisé :
  - des volets roulants fermés la nuit baissent le chauffage, du même ordre que ce que leur ΔR donne à la main :
    A × (Uw − Uws) × les degrés-heures des nuits fermées, une borne haute (la nuit n'est pas toujours chauffée) ;
  - fermés le jour l'été, ils baissent le froid ; un store banne déployé l'été aussi ;
  - le pont thermique d'un balcon monte le chauffage, du même ordre que ψ × L × les degrés-heures ;
  - un balcon sans pont thermique ne change pas le chauffage d'un balcon de l'ancien code.
Sauté sans EnergyPlus ou sans la météo de référence.
"""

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

from ladybug.epw import EPW  # noqa: E402

from rayflect import etude, fermetures  # noqa: E402

VITRAGE_M2 = 20.0
UW = 2.6                    # le double vitrage de la période 1975-1988 (rayflect.hypotheses.VITRAGES)
CHAUFFAGE_C = 19.0          # la consigne de chauffage du logement
# Sans les ponts thermiques comptés par défaut (rayflect.ponts_thermiques) : le pont du balcon se mesure seul ; avec
# eux, il remplacerait la liaison plancher / mur sous sa dalle, et le chauffage ne bougerait presque pas (-74 kWh).
ETUDE = '''ponts_thermiques = false
usage = "logement"
fenetres = "fermees"
climatisation = true
ombres_tous_les_n_jours = 30
calculs_en_meme_temps = 2
[lieu]
meteo = '{meteo}'
fuseau = "America/Denver"
[batiment]
longueur_m = 20.0
largeur_m = 10.0
niveaux = 1
hauteur_d_etage_m = 3.0
vitrage_m2 = {{ S = 12.0, N = 8.0 }}
[[scenario]]
nom = "sans"
[[scenario]]
nom = "volets la nuit"
[[scenario.element]]
type = "fermeture"
fermeture = "volet_roulant_pvc"
[[scenario]]
nom = "volets le jour en ete"
[[scenario.element]]
type = "fermeture"
fermeture = "volet_roulant_pvc"
la_nuit = false
le_jour = "toujours"
mois = [6, 8]
[[scenario]]
nom = "store banne"
[[scenario.element]]
type = "store_toile"
deploiement = "saison"
orientations = ["S"]
[[scenario]]
nom = "store banne jamais deploye"
[[scenario.element]]
type = "store_toile"
seuil_soleil_w_m2 = 100000.0
[[scenario]]
nom = "balcon"
[[scenario.element]]
type = "balcon"
orientations = ["S"]
[[scenario]]
nom = "balcon et pont thermique"
[[scenario.element]]
type = "balcon"
orientations = ["S"]
isolation_du_mur = "iti"
'''


@pytest.fixture(scope="module")
def calcul(tmp_path_factory):
    dossier = tmp_path_factory.mktemp("fermetures")
    fichier = dossier / "etude.toml"
    fichier.write_text(ETUDE.format(meteo=DENVER), encoding="utf-8")
    sortie = dossier / "s"
    return etude.calculer(etude.lire(fichier), sortie, dire=lambda _texte: None), sortie


def _degres_heures(heures) -> float:
    """Σ max(0, consigne − T dehors) sur ces heures, en K.h, à la météo de Denver."""
    dehors = EPW(str(DENVER)).dry_bulb_temperature.values
    return sum(max(0.0, CHAUFFAGE_C - dehors[k]) for k in heures)


def test_les_volets_fermes_la_nuit_baissent_le_chauffage_comme_le_dit_leur_delta_r(calcul):
    bilan, _sortie = calcul
    chaud = bilan["chauffage_kwh"]
    gagne = chaud["sans"] - chaud["volets la nuit"]
    # À la main : la baie perd A × (Uw − Uws) de moins par kelvin, chaque heure fermée.
    fermees = [k for k, v in enumerate(fermetures.etats(fermetures.Fermeture("volet_roulant_pvc"))) if v]
    a_la_main = VITRAGE_M2 * (UW - fermetures.u_ferme(UW, 0.19)) * _degres_heures(fermees) / 1000.0
    print(f"\nchauffage : sans {chaud['sans']} kWh, volets la nuit {chaud['volets la nuit']} kWh ; gagné {gagne} kWh ; "
          f"à la main (borne haute) {a_la_main:.0f} kWh ; rapport {gagne / a_la_main:.2f}")
    # Mesuré le 09/12/2026 : rapport 0,51 (la nuit n'est pas toujours chauffée : la chaleur du jour stockée la couvre).
    assert gagne > 0
    assert 0.4 * a_la_main < gagne < 1.1 * a_la_main
    assert any("ΔR = 0.19" in d for d in bilan["changements"]["volets la nuit"])


def test_fermes_le_jour_en_ete_ils_baissent_le_froid(calcul):
    bilan, _sortie = calcul
    froid = bilan["froid_kwh"]
    print(f"\nfroid : sans {froid['sans']}, volets le jour en été {froid['volets le jour en ete']}, store banne "
          f"{froid['store banne']} kWh ; volets la nuit {froid['volets la nuit']} kWh")
    assert froid["volets le jour en ete"] < 0.95 * froid["sans"]
    assert froid["store banne"] < froid["sans"]


def test_un_store_banne_jamais_deploye_ne_change_rien(calcul):
    """Sa surface reste dans le modèle, transmission 1 : les reflets, eux, la prendraient pour un obstacle."""
    bilan, _sortie = calcul
    for besoin in ("chauffage_kwh", "froid_kwh"):
        # 1 kWh d'écart permis : l'arrondi.
        assert abs(bilan[besoin]["store banne jamais deploye"] - bilan[besoin]["sans"]) <= 1, besoin


def test_le_pont_thermique_du_balcon_monte_le_chauffage(calcul):
    bilan, _sortie = calcul
    chaud = bilan["chauffage_kwh"]
    perdu = chaud["balcon et pont thermique"] - chaud["balcon"]
    # À la main : ψ × L × les degrés-heures de l'année, le long de la façade sud de 20 m.
    a_la_main = 0.92 * 20.0 * _degres_heures(range(8760)) / 1000.0
    print(f"\nchauffage : balcon {chaud['balcon']}, avec pont thermique {chaud['balcon et pont thermique']} kWh ; "
          f"perdu {perdu} kWh ; à la main (borne haute) {a_la_main:.0f} kWh ; rapport {perdu / a_la_main:.2f}")
    # Mesuré le 09/12/2026 : rapport 0,33. La borne compte toutes les heures sous 19 °C dehors ; le jour, le soleil de
    # Denver et les apports couvrent une grande part de la perte, ce qui n'arrive pas la nuit (volets : rapport 0,51).
    assert 0.25 * a_la_main < perdu < 1.1 * a_la_main
    assert any("ψ = 0.92" in d for d in bilan["changements"]["balcon et pont thermique"])


def test_le_compte_rendu_et_le_carbone(calcul):
    bilan, _sortie = calcul
    texte = etude.presenter(bilan)
    assert "volet roulant" in texte and "store banne" in texte
    assert "volets la nuit" in bilan["carbone"]

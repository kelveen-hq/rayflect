"""Les ponts thermiques joués par EnergyPlus : le chauffage monte de l'ordre de ψ × L × les degrés-heures.

Un logement d'un niveau, décrit par ses chiffres, à Denver (la météo de la norme ANSI/ASHRAE 140), construit entre 1975
et 1988 : murs isolés par l'intérieur, plancher sur le sol non isolé, toit isolé par l'extérieur (3CL p. 33). Ses ponts,
à la main : 60 m de pied de mur × 0,31 + 60 m de haut de mur × 0,75 = 63,6 W/K ; les fenêtres au nu intérieur d'un
mur isolé par l'intérieur n'en ont pas (0) ; sans nombre de logements, pas de refend. La même étude, sans la clé, sert
de référence. Sauté sans EnergyPlus ou sans la météo de référence.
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

from rayflect import etude  # noqa: E402

CHAUFFAGE_C = 19.0                      # la consigne de chauffage du logement
PSI_L_W_K = 60.0 * 0.31 + 60.0 * 0.75   # pied de mur sur le sol + haut de mur sous le toit, 20 × 10 m de périmètre 60 m
ETUDE = '''{ponts}
usage = "logement"
periode = "1975_1988"
fenetres = "fermees"
ombres_tous_les_n_jours = 30
calculs_en_meme_temps = 1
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
nom = "tel quel"
'''


@pytest.fixture(scope="module")
def calculs(tmp_path_factory):
    dossier = tmp_path_factory.mktemp("ponts")
    bilans = {}
    # Les ponts sont comptés par défaut ; « false » rend l'ancien calcul.
    for nom, ponts in (("sans", "ponts_thermiques = false"), ("avec", "")):
        fichier = dossier / f"{nom}.toml"
        fichier.write_text(ETUDE.format(meteo=DENVER, ponts=ponts), encoding="utf-8")
        bilans[nom] = etude.calculer(etude.lire(fichier), dossier / nom, dire=lambda _texte: None)
    return bilans


def _degres_heures() -> float:
    """Σ max(0, consigne − T dehors) sur l'année, en K.h, à la météo de Denver."""
    return sum(max(0.0, CHAUFFAGE_C - t) for t in EPW(str(DENVER)).dry_bulb_temperature.values)


def test_les_ponts_montent_le_chauffage_de_l_ordre_de_psi_l_fois_les_degres_heures(calculs):
    sans, avec = calculs["sans"]["chauffage_kwh"]["tel quel"], calculs["avec"]["chauffage_kwh"]["tel quel"]
    perdu = avec - sans
    a_la_main = PSI_L_W_K * _degres_heures() / 1000.0
    print(f"\nchauffage : sans ponts {sans} kWh, avec {avec} kWh ; perdu {perdu} kWh ; à la main (borne haute) "
          f"{a_la_main:.0f} kWh ; rapport {perdu / a_la_main:.2f}")
    # La borne compte toutes les heures sous 19 °C dehors ; le soleil et les apports couvrent une part de la perte le
    # jour (même lecture que le pont du balcon, tests/test_fermetures_energyplus.py : rapport 0,33).
    assert 0.25 * a_la_main < perdu < 1.1 * a_la_main


def test_le_compte_rendu_dit_les_ponts(calculs):
    # 1 ligne dans les hypothèses : les W/K, la part des pertes, la place des menuiseries [H].
    dits = [d for d in calculs["avec"]["hypotheses"] if d.startswith("ponts thermiques")]
    assert len(dits) == 1 and f"{PSI_L_W_K:.0f} W/K" in dits[0] and "menuiseries" in dits[0] and "[H]" in dits[0]
    assert any("refends" in d for d in calculs["avec"]["a_demander"])
    assert not any(d.startswith("ponts thermiques") for d in calculs["sans"]["hypotheses"])

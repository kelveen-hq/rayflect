"""Le toit en pente joué par EnergyPlus (ticket 20).

Un logement de 2 niveaux à Denver (la météo de la norme ANSI/ASHRAE 140), 20 × 10 m, ses baies au rez-de-chaussée et 2
petites au niveau du dessus (sans baie, un dernier niveau à toit plat serait retiré : des combles non occupés).
Ce que l'essai tient : une pente de 0,5° rend le chauffage du pavé à toit plat à 1 % près ; des combles sous 2 pans à
30° (égout à 0,6 m) chauffent moins que le pavé, à volume et à parois moindres ; un châssis de toit au sud se pose
et le calcul passe. Sauté sans EnergyPlus ou sans la météo de référence.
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

from rayflect import etude  # noqa: E402

ETUDE = '''usage = "logement"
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
niveaux = 2
{hauteurs}
[[batiment.baie]]
nom = "s"
orientation = "S"
niveau = 0
largeur_m = 2.5
hauteur_m = 1.2
nombre = 4
[[batiment.baie]]
nom = "n"
orientation = "N"
niveau = 0
largeur_m = 2.0
hauteur_m = 1.0
nombre = 4
[[batiment.baie]]
nom = "s1"
orientation = "S"
niveau = 1
largeur_m = 1.0
hauteur_m = 0.4
allege_m = 0.1
nombre = 2
{autres}
[[scenario]]
nom = "tel quel"
'''
CHASSIS = '''[[batiment.baie]]
nom = "chassis"
paroi = "toit"
orientation = "S"
largeur_m = 1.2
hauteur_m = 1.2
'''


def _toit(pente: float, egout: float) -> str:
    return f"hauteurs_d_etage_m = [3.0]\n[batiment.toit]\npente_deg = {pente}\nhauteur_d_egout_m = {egout}"


@pytest.fixture(scope="module")
def chauffages(tmp_path_factory):
    dossier = tmp_path_factory.mktemp("toit")
    cas = {"plat": ("hauteur_d_etage_m = 3.0", ""), "presque_plat": (_toit(0.5, 3.0), ""),
           "pente": (_toit(30, 0.6), ""), "chassis": (_toit(30, 0.6), CHASSIS)}
    rendu = {}
    for nom, (hauteurs, autres) in cas.items():
        fichier = dossier / f"{nom}.toml"
        fichier.write_text(ETUDE.format(meteo=DENVER, hauteurs=hauteurs, autres=autres), encoding="utf-8")
        rendu[nom] = etude.calculer(etude.lire(fichier), dossier / nom, dire=lambda _texte: None)["chauffage_kwh"][
            "tel quel"]
    return rendu


def test_une_pente_presque_nulle_rend_le_chauffage_du_toit_plat(chauffages):
    assert chauffages["presque_plat"] == pytest.approx(chauffages["plat"], rel=0.01)


def test_des_combles_sous_2_pans_chauffent_moins_que_le_pave(chauffages):
    assert 0.5 * chauffages["plat"] < chauffages["pente"] < chauffages["plat"]


def test_un_chassis_de_toit_se_calcule(chauffages):
    # Un châssis au sud de 1,44 m² : un peu plus de pertes, un peu de soleil ; le chauffage bouge de peu.
    assert chauffages["chassis"] == pytest.approx(chauffages["pente"], rel=0.05)

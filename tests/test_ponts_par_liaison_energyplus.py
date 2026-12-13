"""Les ponts thermiques donnés liaison par liaison, joués par EnergyPlus (ticket 22).

Un logement de 2 niveaux à Denver (la météo de la norme ANSI/ASHRAE 140), 20 × 10 m. Ce que l'essai tient : la liste
qui recopie les forfaits de la 3CL (mêmes ψ, mêmes règles de longueur) rend le chauffage des forfaits, à 1 % près, et
les mêmes W/K vers le dehors. Sauté sans EnergyPlus ou sans la météo de référence.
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
hauteur_d_etage_m = 3.0
vitrage_m2 = {{ S = 12.0, N = 8.0 }}
{ponts}
[[scenario]]
nom = "tel quel"
'''
LIAISON = '[[ponts_thermiques.liaison]]\nnom = "{regle}"\npsi_w_m_k = {psi}\nregle = "{regle}"\n'


@pytest.fixture(scope="module")
def calculs(tmp_path_factory):
    dossier = tmp_path_factory.mktemp("ponts")
    fichier = dossier / "forfaits.toml"
    fichier.write_text(ETUDE.format(meteo=DENVER, ponts=""), encoding="utf-8")
    forfaits = etude.calculer(etude.lire(fichier), dossier / "forfaits", dire=lambda _texte: None)
    w_k = forfaits["ponts_thermiques"]["tel quel"]["w_k"]
    # Les ψ que les forfaits ont pris, relus dans leur décompte : W/K ÷ mètres de la même règle (60 m chacune ici).
    liste = '[ponts_thermiques]\ndimensions = "interieures"\n' + "".join(
        LIAISON.format(regle=cle, psi=round(w_k[cle] / 60.0, 6))
        for cle in ("plancher_bas_sur_le_sol", "plancher_intermediaire", "plancher_haut") if w_k[cle])
    fichier = dossier / "liste.toml"
    fichier.write_text(ETUDE.format(meteo=DENVER, ponts=liste), encoding="utf-8")
    return forfaits, etude.calculer(etude.lire(fichier), dossier / "liste", dire=lambda _texte: None)


def test_la_liste_qui_recopie_les_forfaits_rend_le_meme_chauffage(calculs):
    forfaits, liste = calculs
    assert forfaits["ponts_thermiques"]["tel quel"]["w_k"]["ponts"] > 50
    assert liste["ponts_thermiques"]["tel quel"]["w_k"]["dehors"] == pytest.approx(
        forfaits["ponts_thermiques"]["tel quel"]["w_k"]["ponts"], abs=0.2)
    assert liste["chauffage_kwh"]["tel quel"] == pytest.approx(forfaits["chauffage_kwh"]["tel quel"], rel=0.01)
    assert any("ponts thermiques donnés liaison par liaison" in h for h in liste["hypotheses"])

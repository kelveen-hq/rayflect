"""La fourchette des occupants, jouée par EnergyPlus.

Un bâtiment décrit par ses chiffres, à Denver, fenêtres de l'étude ouvertes en occupation : le bâtiment tel quel, des
nuits ouvertes, des BSO manuels. Joué aux 3 points, puis une fois sans fourchette.
  - « toujours » rejoue l'étude sans fourchette : les fenêtres de l'étude y suivent la même règle, au kWh près ;
  - « jamais » ferme tout : les nuits ouvertes rendent ce que rend le bâtiment tel quel, fenêtres fermées ;
  - ouvrir à chaque occasion fait moins d'heures chaudes que ne jamais ouvrir (le sens physique) ;
  - le bilan écrit suit son format, et dit la fourchette.
Rien n'impose jamais ≤ mesuré ≤ toujours : l'essai ne l'impose pas. Les noms des scénarios à BSO manuels n'ont pas
d'accent (voir test_comportements_mesures_energyplus.py). Sauté sans EnergyPlus ou sans la météo de référence.
"""

import json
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

from rayflect import etude, resultats  # noqa: E402

ETUDE = '''usage = "bureau"
ombres_tous_les_n_jours = 30
calculs_en_meme_temps = 1
fourchette_des_occupants = {fourchette}

[lieu]
meteo = '{meteo}'

[batiment]
longueur_m = 20.0
largeur_m = 10.0
niveaux = 1
hauteur_d_etage_m = 3.0
vitrage_m2 = {{ S = 20.0, N = 12.0 }}

[[scenario]]
nom = "tel quel"
{autres}'''

AUTRES = '''
[[scenario]]
nom = "nuits ouvertes"
[[scenario.element]]
type = "ouvrants"
heures = [22, 6]
aussi_en_occupation = true

[[scenario]]
nom = "BSO manuels"
[[scenario.element]]
type = "bso"
pilotage = "occupants"
'''


@pytest.fixture(scope="module")
def joues(tmp_path_factory):
    dossier = tmp_path_factory.mktemp("fourchette")
    avec, sans = dossier / "avec.toml", dossier / "sans.toml"
    avec.write_text(ETUDE.format(fourchette="true", meteo=DENVER, autres=AUTRES), encoding="utf-8")
    sans.write_text(ETUDE.format(fourchette="false", meteo=DENVER, autres=""), encoding="utf-8")
    muet = lambda _texte: None  # noqa: E731
    return (etude.calculer(etude.lire(avec), dossier / "avec", dire=muet),
            etude.calculer(etude.lire(sans), dossier / "sans", dire=muet), dossier)


def _valeurs(bilan, grandeur, scenario):
    return bilan["fourchette_des_occupants"]["grandeurs"][grandeur]["par_scenario"][scenario]


def test_toujours_rejoue_l_etude_sans_fourchette(joues):
    avec, sans, _dossier = joues
    assert _valeurs(avec, "chauffage_kwh", "tel quel")["toujours"] == sans["chauffage_kwh"]["tel quel"]
    pire = max(ligne["tel quel"] for ligne in sans["heures_au_dessus_de_26"].values())
    assert _valeurs(avec, "heures_au_dessus_de_26", "tel quel")["toujours"] == pire


def test_jamais_ferme_tout(joues):
    avec, _sans, _dossier = joues
    for grandeur in ("chauffage_kwh", "heures_au_dessus_de_26", "dh"):
        assert _valeurs(avec, grandeur, "nuits ouvertes")["jamais"] == _valeurs(avec, grandeur, "tel quel")["jamais"]


def test_ouvrir_a_chaque_occasion_fait_moins_d_heures_chaudes_que_jamais(joues):
    avec, _sans, _dossier = joues
    for scenario in ("tel quel", "nuits ouvertes"):
        v = _valeurs(avec, "heures_au_dessus_de_26", scenario)
        assert v["toujours"] < v["jamais"]


def test_le_bilan_suit_son_format_et_dit_la_fourchette(joues):
    avec, _sans, dossier = joues
    ecrit = json.loads((dossier / "avec" / "resultats.json").read_text(encoding="utf-8"))
    assert resultats.erreurs(ecrit) == [] and ecrit["fourchette_des_occupants"] == avec["fourchette_des_occupants"]
    for point in ("occupants_jamais", "occupants_toujours"):
        assert (dossier / "avec" / point / "resultats.json").exists()
    f = avec["fourchette_des_occupants"]
    assert set(f["grandeurs"]) == {"chauffage_kwh", "dh", "heures_au_dessus_de_26"}
    assert f["phrase"].startswith("Le classement des scénarios")
    assert any("renoptim_nuit_selon_canicule" in d for d in avec["changements"]["nuits ouvertes"])
    texte = etude.presenter(avec)
    assert "La fourchette des occupants" in texte and "[jamais ; toujours]" in texte


@pytest.fixture(scope="module")
def avec_la_loi(tmp_path_factory):
    """L'option des bureaux : le bâtiment tel quel, aux 3 points, le point mesuré par la loi de Rijal."""
    dossier = tmp_path_factory.mktemp("fourchette_rijal")
    fichier = dossier / "rijal.toml"
    fichier.write_text(ETUDE.format(fourchette="true\nfourchette_bureaux_loi_de_rijal = true", meteo=DENVER, autres=""),
                       encoding="utf-8")
    return etude.calculer(etude.lire(fichier), dossier / "sortie", dire=lambda _texte: None)


def test_l_option_des_bureaux_joue_la_loi_et_dit_sa_limite(avec_la_loi, joues):
    avec, _sans, _dossier = joues
    for grandeur in ("chauffage_kwh", "heures_au_dessus_de_26"):         # les 2 bornes ne changent pas
        for point in ("jamais", "toujours"):
            assert _valeurs(avec_la_loi, grandeur, "tel quel")[point] == _valeurs(avec, grandeur, "tel quel")[point]
    # Sans seuil, la loi ouvre aussi l'hiver : plus de chauffage qu'à chaque occasion.
    v = _valeurs(avec_la_loi, "chauffage_kwh", "tel quel")
    assert v["mesure"] > v["toujours"] and v["mesure"] != _valeurs(avec, "chauffage_kwh", "tel quel")["mesure"]
    dits = avec_la_loi["changements"]["tel quel"]
    assert any("rijal_2008" in d for d in dits) and any("borne haute" in d.lower() and "bande morte" in d for d in dits)
    assert any(d.startswith("loi de la pièce, relevée dans le calcul") and "hiver" in d for d in dits)
    assert "rijal" in avec_la_loi["fourchette_des_occupants"]["definitions"]["mesure"]
    assert "rijal" not in avec["fourchette_des_occupants"]["definitions"]["mesure"]      # le défaut : la part fixe

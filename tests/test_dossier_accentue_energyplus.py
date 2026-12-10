"""Une étude rangée dans un dossier au nom accentué, avec une apostrophe et des espaces (« Étude d'été »). Avec EnergyPlus.

EnergyPlus lit son fichier d'entrée octet par octet : un fichier horaire nommé par son chemin entier n'y est pas trouvé
quand ce chemin porte un accent. Les BSO des occupants, écrits par Honeybee, l'étaient : le scénario échouait. Ici, le
même scénario (BSO des occupants, un appareil, des ouvrants assidus, chacun son fichier horaire) est joué dans un
dossier accentué, la météo à côté, et dans un dossier sans accent : il rend les mêmes chiffres.
"""

import shutil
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
ombres_tous_les_n_jours = 30
calculs_en_meme_temps = 1
[lieu]
meteo = "météo de Denver.epw"
[batiment]
longueur_m = 12.0
largeur_m = 8.0
niveaux = 1
hauteur_d_etage_m = 3.0
vitrage_m2 = { S = 15.0, N = 8.0 }
[[scenario]]
nom = "sans"
[[scenario]]
nom = "BSO manuels et machine"
[[scenario.element]]
type = "bso"
pilotage = "occupants"
[[scenario.element]]
type = "appareil"
puissance_w = 2000.0
heures = [8, 18]
[[scenario.element]]
type = "ouvrants"
heures = [18, 8]
aussi_en_occupation = true
assiduite = 0.5
'''


def _jouer(dossier: Path) -> tuple:
    dossier.mkdir(parents=True)
    shutil.copyfile(DENVER, dossier / "météo de Denver.epw")
    (dossier / "étude.toml").write_text(ETUDE, encoding="utf-8")
    sortie = dossier / "sortie d'été"
    return etude.calculer(etude.lire(dossier / "étude.toml"), sortie, dire=lambda _texte: None), sortie


@pytest.fixture(scope="module")
def joues(tmp_path_factory):
    racine = tmp_path_factory.mktemp("dossiers")
    return _jouer(racine / "Étude d'été"), _jouer(racine / "simple")


def test_un_dossier_accentue_se_calcule_et_ecrit_chez_lui(joues):
    (bilan, sortie), _simple = joues
    assert set(bilan["chauffage_kwh"]) == {"sans", "BSO manuels et machine"}
    assert (sortie / "resultats.json").is_file()
    assert len(list(sortie.rglob("eplusout.sql"))) == 2
    # Les fichiers horaires sont nommés depuis le dossier du calcul, sans le chemin accentué.
    texte = next(sortie.rglob("BSO_manuels*/in.idf")).read_text(encoding="utf-8")
    assert "plannings\\bso_manuel_0.csv" in texte or "plannings/bso_manuel_0.csv" in texte
    assert "Étude" not in texte


def test_un_dossier_accentue_rend_les_memes_chiffres(joues):
    (accentue, _), (simple, _) = joues
    for cle in ("chauffage_kwh", "heures_au_dessus_de_26", "puissance"):
        assert accentue[cle] == simple[cle], cle

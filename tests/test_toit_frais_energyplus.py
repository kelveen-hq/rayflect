"""Le toit frais joué par EnergyPlus : absorption, émissivité, les 3 états d'un revêtement, et le bilan de l'année.

Un bâtiment de bureaux d'un niveau, décrit par ses chiffres, à Denver, climatisé, chauffé au gaz :
  - sans émissivité donnée, le fichier écrit garde 0,9 sur la face extérieure du toit (le défaut d'EnergyPlus et de
    Honeybee) ; donnée, elle y est écrite ;
  - un toit clair neuf évite du froid et coûte du chauffage ; vieilli, il fait entre le neuf et le toit d'origine ;
  - le même toit clair qui rayonne peu (émissivité 0,25, un métal nu) garde sa chaleur : plus de froid, moins de
    chauffage que le toit clair émissif ;
  - le compte rendu met côte à côte le froid évité, le chauffage en plus et le net, et la puissance de chauffage ne
    change pas (le jour de base se joue sans soleil).
Sauté sans EnergyPlus ou sans la météo de référence.
"""

import re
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
climatisation = true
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
nom = "neuf"
[[scenario.element]]
type = "toit"
etat = "neuf"
[[scenario]]
nom = "vieilli"
[[scenario.element]]
type = "toit"
etat = "vieilli"
[[scenario]]
nom = "neuf peu emissif"
[[scenario.element]]
type = "toit"
etat = "neuf"
emissivite = 0.25
'''


@pytest.fixture(scope="module")
def calcul(tmp_path_factory):
    dossier = tmp_path_factory.mktemp("toit")
    fichier = dossier / "etude.toml"
    fichier.write_text(ETUDE.format(meteo=DENVER), encoding="utf-8")
    sortie = dossier / "s"
    return etude.calculer(etude.lire(fichier), sortie, dire=lambda _texte: None), sortie


def _emissivite_ecrite(sortie: Path, scenario: str) -> float:
    """L'émissivité (Thermal Absorptance) de la couche extérieure du toit, lue dans le fichier qu'EnergyPlus a joué."""
    (idf,) = list((sortie / etude.nom_de_dossier(scenario)).rglob("*.idf"))
    texte = idf.read_text(encoding="utf-8", errors="replace")
    nom = re.search(r"BuildingSurface:Detailed,\s*[^,]+,\s*!-[^\n]*\n\s*Roof,\s*!-[^\n]*\n\s*([^,]+),", texte).group(1)
    toit = re.search(r"Construction,\s*" + re.escape(nom.strip()) + r",\s*!-[^\n]*\n\s*([^,;]+)[,;]", texte)
    couche = toit.group(1).strip()
    bloc = re.search(r"Material:NoMass,\s*" + re.escape(couche) + r",(.*?);", texte, re.S).group(1)
    (ligne,) = [ligne for ligne in bloc.splitlines() if ligne.split("!-")[-1].strip().lower() == "thermal absorptance"]
    return float(ligne.split("!-")[0].strip().rstrip(","))


def test_l_emissivite_est_celle_du_fichier_ecrit(calcul):
    _bilan, sortie = calcul
    assert _emissivite_ecrite(sortie, "sans") == pytest.approx(0.9)
    assert _emissivite_ecrite(sortie, "neuf") == pytest.approx(0.9)
    assert _emissivite_ecrite(sortie, "neuf peu emissif") == pytest.approx(0.25)


def test_le_toit_clair_evite_du_froid_et_coute_du_chauffage(calcul):
    bilan, _sortie = calcul
    froid, chaud = bilan["froid_kwh"], bilan["chauffage_kwh"]
    assert froid["neuf"] < froid["vieilli"] < froid["sans"]
    assert chaud["sans"] < chaud["vieilli"] < chaud["neuf"]
    # Rayonner peu vers le ciel garde la chaleur du toit, l'été comme l'hiver.
    assert froid["neuf peu emissif"] > froid["neuf"] and chaud["neuf peu emissif"] < chaud["neuf"]


def test_le_bilan_de_l_annee_du_toit(calcul):
    bilan, _sortie = calcul
    toit = bilan["toit_frais"]
    assert set(toit) == {"neuf", "vieilli", "neuf peu emissif"}
    neuf = toit["neuf"]
    assert neuf["froid_evite_kwh"] == bilan["froid_kwh"]["sans"] - bilan["froid_kwh"]["neuf"]
    assert neuf["chauffage_en_plus_kwh"] == bilan["chauffage_kwh"]["neuf"] - bilan["chauffage_kwh"]["sans"]
    assert neuf["net_kwh"] == neuf["froid_evite_kwh"] - neuf["chauffage_en_plus_kwh"]
    assert neuf["euros_evites"] == bilan["energie"]["sans"]["euros"] - bilan["energie"]["neuf"]["euros"]
    assert neuf["puissance_inchangee"] is True
    # Le toit apporte moins de chaleur l'été une fois clair.
    assert neuf["toiture"]["ete"] < neuf["toiture_reference"]["ete"]
    assert any("émissivité 0.9 → 0.25" in d for d in bilan["changements"]["neuf peu emissif"])
    assert any("état neuf" in d for d in bilan["changements"]["neuf"])
    texte = etude.presenter(bilan)
    assert "Le toit sur l'année" in texte and "froid évité" in texte

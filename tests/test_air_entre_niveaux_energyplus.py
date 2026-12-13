"""L'air entre niveaux joué par EnergyPlus (ticket 26).

Un logement de 2 niveaux à Denver (la météo de la norme ANSI/ASHRAE 140), 20 × 10 m, l'étage non chauffé. Ce que
l'essai tient : une trappe de 0,57 × 1,39 m fait monter de la chaleur à l'étage (le chauffage monte), moins qu'un débit
donné de 800 m³/h ; le débit qu'EnergyPlus fait passer suit la corrélation de Cooper heure par heure (médiane du
rapport à 5 % près) et s'annule quand l'étage est plus chaud. Sauté sans EnergyPlus ou sans la météo de référence.
"""

import glob
import sqlite3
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

from rayflect import air_entre_niveaux as an, etude  # noqa: E402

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
niveaux_non_chauffes = [1]
{air}
[[scenario]]
nom = "tel quel"
'''
TRAPPE = "[[air_entre_niveaux]]\nniveaux = [0, 1]\nlargeur_m = 0.57\nlongueur_m = 1.39\n"
DONNE = "[[air_entre_niveaux]]\nniveaux = [0, 1]\ndebit_m3_h = 800\n"


@pytest.fixture(scope="module")
def calculs(tmp_path_factory):
    dossier = tmp_path_factory.mktemp("air")
    rendu = {}
    for nom, air in (("sans", ""), ("trappe", TRAPPE), ("donne", DONNE)):
        fichier = dossier / f"{nom}.toml"
        fichier.write_text(ETUDE.format(meteo=DENVER, air=air), encoding="utf-8")
        resultats = etude.calculer(etude.lire(fichier), dossier / nom, dire=lambda _texte: None)
        rendu[nom] = (resultats["chauffage_kwh"]["tel quel"], dossier / nom)
    return rendu


def _series(dossier: Path, nom: str) -> dict:
    base = sqlite3.connect(glob.glob(str(dossier / "**" / "*.sql"), recursive=True)[0])
    rendu = {}
    for cle, valeur in base.execute(
            "select d.KeyValue, v.Value from ReportData v join ReportDataDictionary d on "
            "v.ReportDataDictionaryIndex = d.ReportDataDictionaryIndex where d.Name = ? order by v.TimeIndex", (nom,)):
        rendu.setdefault(cle, []).append(valeur)
    return rendu


def test_la_trappe_fait_monter_de_la_chaleur_moins_qu_un_grand_debit(calculs):
    assert calculs["sans"][0] < calculs["trappe"][0] < calculs["donne"][0]


def test_le_debit_suit_la_correlation_heure_par_heure(calculs):
    dossier = calculs["trappe"][1]
    air = _series(dossier, "Zone Mean Air Temperature")
    bas, haut = (air[k] for k in sorted(air))
    melange = next(iter(_series(dossier, "Zone Mixing Volume").values()))
    rapports = sorted(m / an.debit_d_echange_m3_h(a - b, 0.57, 1.39) for a, b, m in zip(bas, haut, melange)
                      if an.debit_d_echange_m3_h(a - b, 0.57, 1.39) > 5.0)
    assert len(rapports) > 1000
    assert rapports[len(rapports) // 2] == pytest.approx(1.0, abs=0.05)
    # L'étage plus chaud : aucun échange, à la marche près (le mélange se décide pas de temps par pas de temps).
    a_l_envers = [m for a, b, m in zip(bas, haut, melange) if a < b - 0.5]
    assert a_l_envers and max(a_l_envers) < 1.0

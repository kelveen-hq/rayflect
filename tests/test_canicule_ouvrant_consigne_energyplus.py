"""La canicule, le type d'ouvrant et la consigne mesurée, joués par EnergyPlus.

1. Une salle de logement à Denver : la part des fenêtres ouvertes la nuit, 37 % ou 50 % selon que la nuit commence un
   jour de canicule, telle qu'EnergyPlus la joue heure par heure, est celle que Rayflect a choisie.
2. Un bâtiment décrit par ses chiffres, la même météo : un ouvrant oscillo-battant, qui libère 4 fois moins d'aire
   qu'un ouvrant à la française (Th-BCE, tableau 44), laisse plus d'heures chaudes ; une consigne mesurée haute (le
   centile 90 de CNL2, 21,8 °C) chauffe plus que les 19 °C de l'étude ; et le compte rendu dit que la canicule n'est
   pas cherchée hors de France.
Sauté sans EnergyPlus ou sans la météo de référence.
"""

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

from honeybee.model import Model  # noqa: E402
from honeybee.room import Room  # noqa: E402
from honeybee_energy.run import run_idf  # noqa: E402
from ladybug.epw import EPW  # noqa: E402

from rayflect import aeration, canicule, etude, hypotheses as hyp  # noqa: E402

NUITS = aeration.Ouvrants(heures=(22, 6), part_des_occupants="renoptim_nuit_selon_canicule")


def _serie(sql, nom: str, cle: str):
    with sqlite3.connect(str(sql)) as base:
        environnement = base.execute("select max(EnvironmentPeriodIndex) from Time").fetchone()[0]
        return [v for (v,) in base.execute(
            "select d.Value from ReportData d join ReportDataDictionary k on d.ReportDataDictionaryIndex = "
            "k.ReportDataDictionaryIndex join Time t on d.TimeIndex = t.TimeIndex where k.Name = ? and "
            "k.KeyValue = ? and t.EnvironmentPeriodIndex = ? order by d.TimeIndex", (nom, cle, environnement))]


@pytest.fixture(scope="module")
def salle(tmp_path_factory):
    dossier = tmp_path_factory.mktemp("canicule")
    piece = Room.from_box("salle", 8, 6, 3)
    sud = next(f for f in piece.faces if f.type.name == "Wall" and abs(f.azimuth - 180.0) < 1.0)
    sud.apertures_by_ratio(0.3)
    modele = Model("canicule", rooms=[piece])
    choix = hyp.Hypotheses("logement", "1975_1988", fenetres_ouvrables=False)
    hyp.appliquer(modele, choix)
    # Une canicule repérée du 20 au 22 juillet (jours 200 à 202), pour l'essai : la météo de Denver n'a pas de département.
    trouvee = canicule.Canicule((200, 201, 202), True, "canicule d'essai")
    ouvrants, _dit = aeration.poser(modele, NUITS, choix.l_usage(), None, dossier, canicule=trouvee)
    idf = dossier / "in.idf"
    idf.write_text(etude._reglages(EPW(str(DENVER)), False).to_idf() + "\n\n"
                   + modele.to.idf(modele, schedule_directory=str(dossier / "plannings")) + ouvrants
                   + "\nOutput:Variable, OUVRANTS_ASSIDUS, Schedule Value, Hourly;\n", encoding="utf-8")
    sql = run_idf(str(idf), str(DENVER), silent=True)[0]
    assert sql is not None, "EnergyPlus n'a rien rendu"
    return choix.l_usage(), sql, trouvee


def test_la_part_jouee_suit_la_canicule(salle):
    usage, sql, trouvee = salle
    joue = _serie(sql, "Schedule Value", "OUVRANTS_ASSIDUS")
    attendu = aeration.ouvertures(NUITS, usage, None, None, trouvee)[0]
    assert len(joue) == 8760 and all(abs(a - b) < 1e-6 for a, b in zip(joue, attendu))
    assert joue[24 * 200 + 23] == pytest.approx(0.5) and joue[24 * 199 + 23] == pytest.approx(0.37)


ETUDE = '''usage = "bureau"
fenetres = "fermees"
ombres_tous_les_n_jours = 30
[lieu]
meteo = '{meteo}'
[batiment]
longueur_m = 20.0
largeur_m = 10.0
niveaux = 1
hauteur_d_etage_m = 3.0
vitrage_m2 = {{ S = 20.0, N = 12.0 }}
[[scenario]]
nom = "fermées"
[[scenario]]
nom = "à la française"
[[scenario.element]]
type = "ouvrants"
[[scenario]]
nom = "oscillo-battants"
[[scenario.element]]
type = "ouvrants"
type_d_ouvrant = "oscillo_battant"
[[scenario]]
nom = "consigne mesurée haute"
chauffage_c = "cnl2_chambre_hiver:p90"
'''


@pytest.fixture(scope="module")
def bilan(tmp_path_factory):
    dossier = tmp_path_factory.mktemp("ouvrant")
    fichier = dossier / "etude.toml"
    fichier.write_text(ETUDE.format(meteo=DENVER), encoding="utf-8")
    return etude.calculer(etude.lire(fichier), dossier / "sortie", dire=lambda _texte: None)


def _heures_chaudes(bilan, nom):
    return sum(ligne[nom] for ligne in bilan["heures_au_dessus_de_26"].values())


def test_un_oscillo_battant_rafraichit_moins_qu_une_francaise(bilan):
    chaud = {nom: _heures_chaudes(bilan, nom) for nom in bilan["scenarios"]}
    assert chaud["à la française"] < chaud["oscillo-battants"] < chaud["fermées"]
    assert any("Rouvmax 0.2" in d for d in bilan["changements"]["oscillo-battants"])


def test_une_consigne_mesuree_haute_chauffe_plus_et_le_dit(bilan):
    assert bilan["chauffage_kwh"]["consigne mesurée haute"] > 1.05 * bilan["chauffage_kwh"]["fermées"]
    dits = bilan["changements"]["consigne mesurée haute"]
    assert any("21.8 °C" in d and "centile 90" in d for d in dits)
    assert any("pas le réglage d'un thermostat" in d for d in dits)
    assert any("canicule : non cherchée" in r for r in bilan["meteo_a_savoir"])

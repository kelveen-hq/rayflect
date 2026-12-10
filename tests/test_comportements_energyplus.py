"""Ce que font les occupants, joué par EnergyPlus : les fenêtres qu'on oublie d'ouvrir, et un appareil à heures fixes.

1. Une salle de bureaux à Denver, à l'heure d'été du lieu : le planning des ouvrants 1 nuit sur 2 et celui d'un four,
   tels qu'EnergyPlus les joue heure par heure, sont ceux que Rayflect a choisis ; la chaleur du four se retrouve
   dans les sorties, au kWh près.
2. Un bâtiment décrit par ses chiffres, la même météo : moins on ouvre la nuit, plus il fait chaud ; jamais ouvrir,
   c'est fenêtres fermées ; un four le soir réchauffe et chauffe à la place du chauffage. Les noms des scénarios
   portent des accents : leurs plannings doivent être trouvés quand même.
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

from rayflect import aeration, appareils, etude, horloge as horloges, hypotheses as hyp  # noqa: E402

FOUR = appareils.Appareil(2500, (19, 21), nom="four")
NUITS = aeration.Ouvrants(heures=(22, 6), assiduite=0.5)


def _serie(sql, nom: str, cle: str):
    with sqlite3.connect(str(sql)) as base:
        environnement = base.execute("select max(EnvironmentPeriodIndex) from Time").fetchone()[0]
        return [v for (v,) in base.execute(
            "select d.Value from ReportData d join ReportDataDictionary k on d.ReportDataDictionaryIndex = "
            "k.ReportDataDictionaryIndex join Time t on d.TimeIndex = t.TimeIndex where k.Name = ? and "
            "k.KeyValue = ? and t.EnvironmentPeriodIndex = ? order by d.TimeIndex", (nom, cle, environnement))]


@pytest.fixture(scope="module")
def salle(tmp_path_factory):
    dossier = tmp_path_factory.mktemp("comportements")
    horloge = horloges.Horloge("legale", "America/Denver", horloges.jours_d_ete("America/Denver"))
    piece = Room.from_box("salle", 8, 6, 3)
    sud = next(f for f in piece.faces if f.type.name == "Wall" and abs(f.azimuth - 180.0) < 1.0)
    sud.apertures_by_ratio(0.3)
    modele = Model("comportements", rooms=[piece])
    choix = hyp.Hypotheses("bureau", "1975_1988", fenetres_ouvrables=False)
    hyp.appliquer(modele, choix)
    ouvrants, _dit = aeration.poser(modele, NUITS, choix.l_usage(), horloge, dossier)
    contexte = {"dossier": dossier, "horloge": horloge}
    four = appareils.poser(modele, FOUR, contexte)
    idf = dossier / "in.idf"
    idf.write_text(etude._reglages(EPW(str(DENVER)), False, horloge=horloge).to_idf() + "\n\n"
                   + modele.to.idf(modele, schedule_directory=str(dossier / "plannings")) + ouvrants + four
                   + "\nOutput:Variable, OUVRANTS_ASSIDUS, Schedule Value, Hourly;\n"
                   + "\nOutput:Variable, APPAREIL_1_MARCHE, Schedule Value, Hourly;\n"
                   + "\nOutput:Variable, APPAREIL_1_SALLE, Other Equipment Total Heating Energy, Hourly;\n",
                   encoding="utf-8")
    sql = run_idf(str(idf), str(DENVER), silent=True)[0]
    assert sql is not None, "EnergyPlus n'a rien rendu"
    return horloge, choix.l_usage(), sql, contexte


def test_les_nuits_ouvertes_jouees_sont_celles_choisies(salle):
    horloge, usage, sql, _contexte = salle
    joue = [round(v) for v in _serie(sql, "Schedule Value", "OUVRANTS_ASSIDUS")]
    attendu = aeration.ouvertures(NUITS, usage, horloge)[0]
    assert len(joue) == 8760 and sum(attendu) > 1400
    assert sum(1 for a, b in zip(joue, attendu) if a != b) <= 1     # le jour du retour à l'heure normale, 1 heure


def test_le_four_marche_a_l_heure_des_occupants_et_rend_sa_chaleur(salle):
    horloge, _usage, sql, contexte = salle
    joue = [round(v) for v in _serie(sql, "Schedule Value", "APPAREIL_1_MARCHE")]
    attendu = appareils.marche(FOUR, horloge)
    assert sum(1 for a, b in zip(joue, attendu) if a != b) <= 1
    assert joue[24 * 190 + 18] == 1 and joue[24 * 190 + 20] == 0       # en juillet, 19 h légales = 18 h normales
    chaleur_kwh = sum(_serie(sql, "Other Equipment Total Heating Energy", "APPAREIL_1_SALLE")) / 3.6e6
    assert chaleur_kwh == pytest.approx(appareils.kwh_par_an(FOUR, horloge), abs=2.5)       # 1 heure de 2,5 kW
    assert any("1825 kWh apportés" in d for d in contexte["a_dire"])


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
nom = "toutes les nuits"
[[scenario.element]]
type = "ouvrants"
heures = [22, 6]
traversant = true
[[scenario]]
nom = "1 nuit sur 2, fenêtres"
[[scenario.element]]
type = "ouvrants"
heures = [22, 6]
traversant = true
assiduite = 0.5
[[scenario]]
nom = "jamais"
[[scenario.element]]
type = "ouvrants"
heures = [22, 6]
traversant = true
assiduite = 0
[[scenario]]
nom = "four allumé"
[[scenario.element]]
type = "appareil"
nom = "four"
puissance_w = 3000
heures = [19, 21]
[[scenario.element]]
type = "appareil"
nom = "machines"
puissance_w = 1000
heures = [9, 17]
jours = "ouvres"
'''


@pytest.fixture(scope="module")
def bilan(tmp_path_factory):
    dossier = tmp_path_factory.mktemp("assiduite")
    fichier = dossier / "etude.toml"
    fichier.write_text(ETUDE.format(meteo=DENVER), encoding="utf-8")
    return etude.calculer(etude.lire(fichier), dossier / "sortie", dire=lambda _texte: None)


def _heures_chaudes(bilan, nom):
    return sum(ligne[nom] for ligne in bilan["heures_au_dessus_de_26"].values())


def test_moins_on_ouvre_la_nuit_plus_il_fait_chaud(bilan):
    chaud = {nom: _heures_chaudes(bilan, nom) for nom in bilan["scenarios"]}
    assert chaud["toutes les nuits"] < chaud["1 nuit sur 2, fenêtres"] < chaud["jamais"]
    assert chaud["jamais"] == pytest.approx(chaud["fermées"], abs=2)
    assert bilan["chauffage_kwh"]["jamais"] == pytest.approx(bilan["chauffage_kwh"]["fermées"], rel=0.002)


def test_les_appareils_rechauffent_et_chauffent(bilan):
    assert _heures_chaudes(bilan, "four allumé") > _heures_chaudes(bilan, "fermées")
    assert bilan["chauffage_kwh"]["four allumé"] < bilan["chauffage_kwh"]["fermées"]
    dits = bilan["changements"]["four allumé"]
    assert any("« four »" in d and "2190 kWh apportés" in d for d in dits)
    assert any("« machines »" in d for d in dits)
    assert any("assiduité de 0.5" in d and "nuits sur" in d for d in bilan["changements"]["1 nuit sur 2, fenêtres"])

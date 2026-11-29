"""L'heure des horaires humains, jouée par EnergyPlus : les heures occupées relues sont celles du calcul.

Une salle de bureaux à Denver, avec l'heure d'été du lieu et les 11 jours fériés français (pour en avoir) : la présence
que joue EnergyPlus, heure par heure, doit être celle que rayflect.horloge relit ; et une série qui suit la météo, écrite
par `pour_energyplus`, doit être lue à l'heure normale malgré l'heure d'été. Sauté sans EnergyPlus ou sans la météo de
référence.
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

from rayflect import etude, horloge as horloges, hypotheses as hyp  # noqa: E402
from rayflect.config import calendrier  # noqa: E402


def _serie(sql, cle: str):
    with sqlite3.connect(str(sql)) as base:
        environnement = base.execute("select max(EnvironmentPeriodIndex) from Time").fetchone()[0]
        return [v for (v,) in base.execute(
            "select d.Value from ReportData d join ReportDataDictionary k on d.ReportDataDictionaryIndex = "
            "k.ReportDataDictionaryIndex join Time t on d.TimeIndex = t.TimeIndex where k.Name = 'Schedule Value' and "
            "k.KeyValue = ? and t.EnvironmentPeriodIndex = ? order by d.TimeIndex", (cle, environnement))]


@pytest.fixture(scope="module")
def calcul(tmp_path_factory):
    dossier = tmp_path_factory.mktemp("horloge")
    horloge = horloges.Horloge("legale", "America/Denver", horloges.jours_d_ete("America/Denver"),
                               tuple(sorted(calendrier.jours_feries(horloges.ANNEE_DE_CONVENTION))))
    piece = Room.from_box("salle", 8, 6, 3)
    modele = Model("horloge", rooms=[piece])
    choix = hyp.Hypotheses("bureau", "1975_1988", fenetres_ouvrables=False, feries=horloge.feries_du_planning())
    hyp.appliquer(modele, choix)
    serie = dossier / "meteo_k.csv"
    serie.write_text("\n".join(f"{v:g}" for v in horloge.pour_energyplus([float(k) for k in range(8760)])) + "\n",
                     encoding="utf-8")
    idf = dossier / "in.idf"
    idf.write_text(etude._reglages(EPW(str(DENVER)), False, horloge=horloge).to_idf() + "\n\n"
                   + modele.to.idf(modele, schedule_directory=str(dossier / "plannings"))
                   + f"\nSchedule:File,\n  meteo_k, , {serie.resolve()}, 1, 0, 8760, Comma, No, 60;\n"
                   + "\nOutput:Variable, PRESENCE, Schedule Value, Hourly;\n"
                   + "\nOutput:Variable, METEO_K, Schedule Value, Hourly;\n", encoding="utf-8")
    sql = run_idf(str(idf), str(DENVER), silent=True)[0]
    assert sql is not None, "EnergyPlus n'a rien rendu"
    return horloge, choix.l_usage(), sql


def test_les_heures_occupees_relues_sont_celles_que_le_calcul_joue(calcul):
    horloge, usage, sql = calcul
    jouees = [v > 0.5 for v in _serie(sql, "PRESENCE")]
    assert len(jouees) == 8760
    assert jouees == horloges.occupees(usage, horloge)
    assert jouees != hyp.heures_occupees(usage)                 # l'heure d'été et les fériés ont bien joué


def test_une_serie_qui_suit_la_meteo_reste_a_l_heure_normale(calcul):
    _horloge, _usage, sql = calcul
    lues = _serie(sql, "METEO_K")
    assert sum(1 for k, v in enumerate(lues) if v != k) <= 1    # le jour du retour, 1 heure


@pytest.fixture(scope="module", params=[2019, 2024])
def calcul_d_une_annee(request, tmp_path_factory):
    """La même salle de bureaux, au calendrier d'une autre année que 2017 : 2019 (qui commence un mardi), et 2024,
    bissextile, dont la météo de 365 jours n'a pas de 29 février."""
    annee = request.param
    dossier = tmp_path_factory.mktemp(f"calendrier_{annee}")
    horloge = horloges.Horloge("legale", "America/Denver", horloges.jours_d_ete("America/Denver", annee),
                               tuple(sorted(calendrier.jours_feries(annee))), annee=annee)
    piece = Room.from_box("salle", 8, 6, 3)
    modele = Model("calendrier", rooms=[piece])
    choix = hyp.Hypotheses("bureau", "1975_1988", fenetres_ouvrables=False, feries=horloge.feries_du_planning(),
                           jours_ouvres_avant_mars=horloge.jours_ouvres_avant_mars())
    hyp.appliquer(modele, choix)
    idf = dossier / "in.idf"
    idf.write_text(horloge.au_calendrier(etude._reglages(EPW(str(DENVER)), False, horloge=horloge).to_idf()) + "\n\n"
                   + modele.to.idf(modele, schedule_directory=str(dossier / "plannings"))
                   + "\nOutput:Variable, PRESENCE, Schedule Value, Hourly;\n", encoding="utf-8")
    sql = run_idf(str(idf), str(DENVER), silent=True)[0]
    assert sql is not None, "EnergyPlus n'a rien rendu"
    return horloge, choix.l_usage(), sql


def test_la_presence_jouee_est_celle_du_calendrier_d_une_autre_annee(calcul_d_une_annee):
    horloge, usage, sql = calcul_d_une_annee
    jouees = [v > 0.5 for v in _serie(sql, "PRESENCE")]
    assert len(jouees) == 8760
    attendues = horloges.occupees(usage, horloge)
    assert sum(attendues) == 2510                                 # 251 jours ouvrés de 10 heures en 2019 comme en 2024
    assert jouees == attendues
    with sqlite3.connect(str(sql)) as base:                        # l'année jouée : 2019 elle-même, 2019 pour 2024
        assert base.execute("select distinct Year from Time where Year > 0").fetchall() == [(2019,)]

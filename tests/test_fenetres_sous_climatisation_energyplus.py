"""Les fenêtres d'une salle climatisée, jouées par EnergyPlus au pas de temps, avec et sans la règle.

Une salle de bureau à Denver, climatisée à 26 °C, fenêtres ouvrables jour et nuit selon les seuils de la RE2020. Sans
la règle (l'ancienne, `fenetres_ouvertes_sous_climatisation = true`), elles s'ouvrent souvent quand il fait plus
chaud dehors que 26 °C, pendant que la climatisation tourne. Avec elle, plus un seul pas de temps où une fenêtre
laisse entrer de l'air plus chaud que la consigne, et moins de froid sur l'année.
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

from rayflect import aeration, etude, hypotheses as hyp  # noqa: E402

SORTIES = ("Zone Ventilation Current Density Volume Flow Rate", "Zone Ideal Loads Zone Sensible Cooling Rate",
           "Site Outdoor Air Drybulb Temperature")


def _serie(sql, nom: str):
    """Une sortie au pas de temps sur l'année (la dernière période jouée), sommée sur ses clés."""
    with sqlite3.connect(str(sql)) as base:
        environnement = base.execute("select max(EnvironmentPeriodIndex) from Time").fetchone()[0]
        lignes = base.execute(
            "select d.TimeIndex, sum(d.Value) from ReportData d join ReportDataDictionary k on "
            "d.ReportDataDictionaryIndex = k.ReportDataDictionaryIndex join Time t on d.TimeIndex = t.TimeIndex "
            "where k.Name = ? and t.EnvironmentPeriodIndex = ? group by d.TimeIndex order by d.TimeIndex",
            (nom, environnement)).fetchall()
    return [v for _t, v in lignes]


def _jouer(dossier: Path, fermer: bool):
    piece = Room.from_box("salle", 8, 6, 3)
    for face in piece.faces:
        if face.type.name == "Wall" and round(face.azimuth) in (0, 180):
            face.apertures_by_ratio(0.4)
    modele = Model("clim", rooms=[piece])
    choix = hyp.Hypotheses("bureau", "1975_1988", climatisation=True)
    hyp.appliquer(modele, choix)
    ouvrants, _dit = aeration.poser(modele, aeration.Ouvrants(heures=(0, 24)), choix.l_usage(),
                                    fermer_sous_climatisation=fermer)
    dossier.mkdir()
    idf = dossier / "in.idf"
    idf.write_text(etude._reglages(EPW(str(DENVER)), False).to_idf() + "\n\n"
                   + modele.to.idf(modele, schedule_directory=str(dossier / "plannings")) + ouvrants
                   + "".join(f"\nOutput:Variable, *, {nom}, Timestep;\n" for nom in SORTIES), encoding="utf-8")
    sql = run_idf(str(idf), str(DENVER), silent=True)[0]
    assert sql is not None, "EnergyPlus n'a rien rendu"
    debit, froid, dehors = (_serie(sql, nom) for nom in SORTIES)
    assert len(debit) == len(froid) == len(dehors) == 8760 * 4
    return debit, froid, dehors


@pytest.fixture(scope="module")
def joues(tmp_path_factory):
    dossier = tmp_path_factory.mktemp("sous_clim")
    return {fermer: _jouer(dossier / ("fermer" if fermer else "ancienne"), fermer) for fermer in (False, True)}


def _pas(debit, froid, dehors, consigne_c=26.0):
    ouverts = [k for k, q in enumerate(debit) if q > 1e-9]
    chauds = [k for k in ouverts if dehors[k] > consigne_c + 1e-6]
    return ouverts, chauds, [k for k in chauds if froid[k] > 0.0]


def test_aucune_fenetre_ne_laisse_entrer_l_air_plus_chaud_que_la_consigne(joues):
    ouverts, chauds, refroidis = _pas(*joues[True])
    assert ouverts                                  # les fenêtres s'ouvrent encore, quand l'air du dehors est frais
    assert chauds == [] and refroidis == []
    _ouverts, chauds_avant, refroidis_avant = _pas(*joues[False])
    assert len(refroidis_avant) > 100               # l'ancienne règle le faisait, climatisation en marche


def test_la_regle_baisse_le_froid_de_l_annee(joues):
    froid_avant, froid_apres = (sum(joues[fermer][1]) for fermer in (False, True))
    assert froid_apres < froid_avant

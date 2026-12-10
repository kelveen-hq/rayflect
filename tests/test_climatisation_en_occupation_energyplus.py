"""La climatisation en occupation seule, jouée par EnergyPlus : la consigne de froid heure par heure est celle voulue,
et le froid de l'année baisse.

Une salle de bureaux à Denver, avec l'heure d'été du lieu et les 11 jours fériés français (pour en avoir), climatisée
à 26 °C : une fois à toute heure (sans la clé, l'ancien comportement), une fois en occupation seule, à 30 °C hors
occupation (`froid_reduit_c = "re2020"`). Sauté sans EnergyPlus ou sans la météo de référence.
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

HORLOGE = horloges.Horloge("legale", "America/Denver", horloges.jours_d_ete("America/Denver"),
                           tuple(sorted(calendrier.jours_feries(horloges.ANNEE_DE_CONVENTION))))


def _serie(sql, nom: str, cle=None):
    with sqlite3.connect(str(sql)) as base:
        environnement = base.execute("select max(EnvironmentPeriodIndex) from Time").fetchone()[0]
        requete = ("select d.Value from ReportData d join ReportDataDictionary k on d.ReportDataDictionaryIndex = "
                   "k.ReportDataDictionaryIndex join Time t on d.TimeIndex = t.TimeIndex where k.Name = ? and "
                   "t.EnvironmentPeriodIndex = ?" + (" and k.KeyValue = ?" if cle else "") + " order by d.TimeIndex")
        return [v for (v,) in base.execute(requete, (nom, environnement) + ((cle,) if cle else ()))]


def _jouer(dossier: Path, reglages: tuple):
    dossier.mkdir(parents=True, exist_ok=True)
    modele = Model("clim", rooms=[Room.from_box("salle", 8, 6, 3)])
    choix = hyp.Hypotheses("bureau", "1975_1988", fenetres_ouvrables=False, climatisation=True,
                           reglages_d_usage=reglages, feries=HORLOGE.feries_du_planning())
    hyp.appliquer(modele, choix)
    idf = dossier / "in.idf"
    idf.write_text(etude._reglages(EPW(str(DENVER)), False, horloge=HORLOGE).to_idf() + "\n\n"
                   + modele.to.idf(modele, schedule_directory=str(dossier / "plannings"))
                   + "\nOutput:Variable, FROID, Schedule Value, Hourly;\n"
                   + "\nOutput:Variable, *, Zone Ideal Loads Supply Air Sensible Cooling Energy, Hourly;\n",
                   encoding="utf-8")
    sql = run_idf(str(idf), str(DENVER), silent=True)[0]
    assert sql is not None, "EnergyPlus n'a rien rendu"
    return choix, sql


@pytest.fixture(scope="module")
def calculs(tmp_path_factory):
    dossier = tmp_path_factory.mktemp("clim")
    return _jouer(dossier / "toute", ()), _jouer(dossier / "occ", (("froid_reduit_c", "re2020"),))


def test_sans_la_cle_la_consigne_jouee_est_26_a_toute_heure(calculs):
    (_choix, sql), _ = calculs
    jouee = _serie(sql, "Schedule Value", "FROID")
    assert len(jouee) == 8760 and set(jouee) == {26.0}


def test_avec_la_cle_la_consigne_jouee_suit_les_heures_des_occupants(calculs):
    _, (choix, sql) = calculs
    jouee = _serie(sql, "Schedule Value", "FROID")
    voulue = [26.0 if occupe else 30.0 for occupe in horloges.occupees(choix.l_usage(), HORLOGE)]
    assert jouee == voulue                                  # heure d'été et jours fériés compris
    sans_heure_d_ete = [26.0 if occupe else 30.0 for occupe in
                        horloges.occupees(choix.l_usage(), horloges.Horloge("normale", feries=HORLOGE.feries))]
    assert jouee != sans_heure_d_ete                        # l'heure d'été a bien joué


def test_le_froid_de_l_annee_baisse_en_occupation_seule(calculs):
    (_c1, sql_toute), (_c2, sql_occ) = calculs
    nom = "Zone Ideal Loads Supply Air Sensible Cooling Energy"
    toute, occ = sum(_serie(sql_toute, nom)), sum(_serie(sql_occ, nom))
    assert toute > 0
    assert occ < toute

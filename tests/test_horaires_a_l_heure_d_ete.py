"""Les fichiers horaires qui suivent la météo, lus par EnergyPlus à l'heure normale malgré l'heure d'été.

Une étude à l'heure légale (le défaut) pose l'heure d'été d'EnergyPlus, qui décale TOUS les horaires, ceux des fichiers
(Schedule:File) compris, sauf si leur champ « Adjust Schedule for Daylight Savings » vaut No. Un apport horaire donné et
la convection du vent doivent être lus à l'heure normale, celle de la météo. Ici : un apport reconnaissable (la valeur
de l'heure k est k) et la convection du vent de Denver, relus heure par heure dans les sorties, un jour d'hiver et un
jour d'été, et toute l'année. Le calcul se fait dans un dossier à accent, comme un scénario « des machines en journée » :
EnergyPlus ne trouve pas un fichier nommé par son chemin entier quand ce chemin porte un accent.
Sauté sans EnergyPlus ou sans la météo de référence.
"""

import csv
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
from ladybug.epw import EPW  # noqa: E402

from rayflect import apports, etude, exterieur, horloge as horloges, hypotheses as hyp, moteur  # noqa: E402

JANVIER, JUILLET = 14, 195          # le 15 janvier et le 15 juillet de 2017 : jours de la série, de 0 à 364


def _serie(sql, cle: str):
    with sqlite3.connect(str(sql)) as base:
        environnement = base.execute("select max(EnvironmentPeriodIndex) from Time").fetchone()[0]
        return [v for (v,) in base.execute(
            "select d.Value from ReportData d join ReportDataDictionary k on d.ReportDataDictionaryIndex = "
            "k.ReportDataDictionaryIndex join Time t on d.TimeIndex = t.TimeIndex where k.Name = 'Schedule Value' and "
            "k.KeyValue = ? and t.EnvironmentPeriodIndex = ? order by d.TimeIndex", (cle, environnement))]


@pytest.fixture(scope="module")
def calcul(tmp_path_factory):
    dossier = tmp_path_factory.mktemp("des_machines_en_journée")
    horloge = horloges.Horloge("legale", "America/Denver", horloges.jours_d_ete("America/Denver"))
    modele = Model("heure_d_ete", rooms=[Room.from_box("salle", 8, 6, 3)])
    hyp.appliquer(modele, hyp.Hypotheses("bureau", "1975_1988", fenetres_ouvrables=False))
    donne = dossier / "donne.csv"
    donne.write_text("w\n" + "\n".join(str(k) for k in range(8760)) + "\n", encoding="utf-8")
    ajout = apports.poser(modele, apports.ApportHoraire(str(donne), "w"), {"dossier": dossier, "horloge": horloge})
    vent = exterieur.texte_de_la_convection(modele, EPW(str(DENVER)), dossier)
    idf = dossier / "in.idf"
    idf.write_text(etude._reglages(EPW(str(DENVER)), False, horloge=horloge).to_idf() + "\n\n"
                   + modele.to.idf(modele, schedule_directory=str(dossier / "plannings")) + ajout + vent
                   + "".join(f"\nOutput:Variable, {nom}, Schedule Value, Hourly;\n"
                             for nom in ("APPORT_HORAIRE_1_APPORTE", "ECHANGE_DES_MURS", "ECHANGE_DU_TOIT")),
                   encoding="utf-8")
    sql = moteur.lancer(idf, DENVER)[0]
    assert sql is not None and Path(sql).exists(), "EnergyPlus n'a rien rendu"
    assert horloge.ete is not None
    return horloge, dossier, sql


def test_un_apport_horaire_est_lu_a_l_heure_normale_un_jour_d_hiver_et_un_jour_d_ete(calcul):
    horloge, _dossier, sql = calcul
    lues = _serie(sql, "APPORT_HORAIRE_1_APPORTE")
    assert len(lues) == 8760
    assert horloge.en_ete(JUILLET * 24) and not horloge.en_ete(JANVIER * 24)
    for jour in (JANVIER, JUILLET):
        assert lues[jour * 24:(jour + 1) * 24] == [float(k) for k in range(jour * 24, (jour + 1) * 24)]
    assert lues == [float(k) for k in range(8760)]


def test_la_convection_du_vent_est_lue_a_l_heure_normale_un_jour_d_hiver_et_un_jour_d_ete(calcul):
    _horloge, dossier, sql = calcul
    with open(dossier / "echange_exterieur.csv", newline="", encoding="utf-8") as flux:
        ecrites = list(csv.reader(flux))[1:]
    murs, toit = [float(ligne[0]) for ligne in ecrites], [float(ligne[1]) for ligne in ecrites]
    assert len(set(murs)) > 50                                  # un vent qui change : un décalage se verrait
    vents = EPW(str(DENVER)).wind_speed.values
    attendus = [round(exterieur.echange_iso_6946(exterieur.vent_a_la_hauteur(v, 1.5, "City")), 3) for v in vents]
    assert murs == attendus                                     # écrit tel quel, heure par heure, sans compensation
    lus_murs, lus_toit = _serie(sql, "ECHANGE_DES_MURS"), _serie(sql, "ECHANGE_DU_TOIT")
    for jour in (JANVIER, JUILLET):
        assert lus_murs[jour * 24:(jour + 1) * 24] == pytest.approx(murs[jour * 24:(jour + 1) * 24], abs=1e-6)
        assert lus_toit[jour * 24:(jour + 1) * 24] == pytest.approx(toit[jour * 24:(jour + 1) * 24], abs=1e-6)
    assert lus_murs == pytest.approx(murs, abs=1e-6)
    assert lus_toit == pytest.approx(toit, abs=1e-6)

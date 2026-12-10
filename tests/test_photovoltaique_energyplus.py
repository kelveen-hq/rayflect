"""Le photovoltaïque joué par EnergyPlus, heure par heure : production après l'onduleur, rangées inclinées, autoconsommation.

Un bâtiment de bureaux décrit par ses chiffres, à Denver, à l'heure d'été du lieu, chauffé par une pompe à chaleur :
  - la production alternative est un peu plus faible que la continue (l'onduleur), et le fichier horaire la redonne ;
  - des rangées au sud inclinées à 30° produisent plus par kWc que la nappe à plat ; serrées, elles s'ombrent l'une
    l'autre et produisent moins par kWc qu'espacées ; est-ouest à 10°, moins qu'au sud à 30° ;
  - les heures où les équipements consomment sont celles où EnergyPlus joue les apports de l'usage, heure d'été
    comprise : la consommation suit l'heure des occupants, la production le soleil ;
  - le consommé sur place est la somme horaire de min(production, consommation).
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

from rayflect import etude  # noqa: E402

ETUDE = '''usage = "bureau"
fenetres = "fermees"
ombres_tous_les_n_jours = 7
[lieu]
meteo = '{meteo}'
fuseau = "America/Denver"
[energie]
chauffage = "pac"
prix_electricite_eur_kwh = 0.2
[batiment]
longueur_m = 20.0
largeur_m = 10.0
niveaux = 1
hauteur_d_etage_m = 3.0
vitrage_m2 = {{ S = 20.0, N = 12.0 }}
[[scenario]]
nom = "sans"
[[scenario]]
nom = "nappe à plat"
[[scenario.element]]
type = "photovoltaique"
[[scenario]]
nom = "sud 30 espacées"
[[scenario.element]]
type = "photovoltaique"
inclinaison_deg = 30
couverture = 0.35
[[scenario]]
nom = "sud 30 serrées"
[[scenario.element]]
type = "photovoltaique"
inclinaison_deg = 30
couverture = 0.9
[[scenario]]
nom = "est-ouest 10"
[[scenario.element]]
type = "photovoltaique"
inclinaison_deg = 10
est_ouest = true
couverture = 0.35
consommation_en_plus_kw = 1.0
'''


@pytest.fixture(scope="module")
def calcul(tmp_path_factory):
    dossier = tmp_path_factory.mktemp("pv")
    fichier = dossier / "etude.toml"
    fichier.write_text(ETUDE.format(meteo=DENVER), encoding="utf-8")
    sortie = dossier / "s"
    return etude.calculer(etude.lire(fichier), sortie, dire=lambda _texte: None), sortie


def _par_kwc(bilan, nom):
    pv = bilan["photovoltaique"][nom]
    return pv["production_kwh"] / pv["puissance_crete_kw"]


def test_la_production_alternative_passe_par_l_onduleur(calcul):
    bilan, sortie = calcul
    assert set(bilan["photovoltaique"]) == {"nappe à plat", "sud 30 espacées", "sud 30 serrées", "est-ouest 10"}
    for nom, pv in bilan["photovoltaique"].items():
        assert pv["production_dc_kwh"] == bilan["production_pv_kwh"][nom]
        assert 0.90 * pv["production_dc_kwh"] < pv["production_kwh"] < 0.98 * pv["production_dc_kwh"], nom
        with open(sortie / pv["fichier"], newline="", encoding="utf-8") as flux:
            lignes = list(csv.DictReader(flux))
        assert len(lignes) == 8760
        assert sum(float(ligne["production_kwh"]) for ligne in lignes) == pytest.approx(pv["production_kwh"], abs=1)
        sur_place = sum(min(float(ligne["production_kwh"]), float(ligne["consommation_kwh"])) for ligne in lignes)
        assert sur_place == pytest.approx(pv["consomme_sur_place_kwh"], abs=1)
        assert pv["consomme_sur_place_kwh"] + pv["surplus_kwh"] == pytest.approx(pv["production_kwh"], abs=1)
        assert sum(m["production_kwh"] for m in pv["par_mois"]) == pytest.approx(pv["production_kwh"], abs=6)
        assert pv["euros"]["surplus_euros"] == 0 and not pv["euros"]["tarif_du_surplus_donne"]
        assert pv["euros"]["achat_evite_euros"] == round(pv["consomme_sur_place_kwh"] * 0.2)
        assert "chauffage" in pv["postes_kwh"]
    assert "sans" not in bilan["photovoltaique"]


def test_les_rangees_inclinees_et_leur_ombre(calcul):
    bilan, _sortie = calcul
    assert _par_kwc(bilan, "sud 30 espacées") > 1.08 * _par_kwc(bilan, "nappe à plat")
    assert _par_kwc(bilan, "sud 30 serrées") < 0.97 * _par_kwc(bilan, "sud 30 espacées")
    assert _par_kwc(bilan, "est-ouest 10") < _par_kwc(bilan, "sud 30 espacées")
    assert bilan["photovoltaique"]["sud 30 serrées"]["puissance_crete_kw"] > 2 * \
        bilan["photovoltaique"]["sud 30 espacées"]["puissance_crete_kw"]
    assert any("rangées inclinés de 30°" in d for d in bilan["changements"]["sud 30 serrées"])


def test_la_consommation_suit_les_apports_que_joue_energyplus(calcul):
    """Les heures où les équipements tournent à plein sont celles où EnergyPlus joue les apports à plein."""
    bilan, sortie = calcul
    pv = bilan["photovoltaique"]["nappe à plat"]
    with open(sortie / pv["fichier"], newline="", encoding="utf-8") as flux:
        equipements = [float(ligne["equipements_kwh"]) for ligne in csv.DictReader(flux)]
    (sql,) = list((sortie / etude.nom_de_dossier("nappe à plat")).rglob("eplusout.sql"))
    with sqlite3.connect(str(sql)) as base:
        environnement = base.execute("select max(EnvironmentPeriodIndex) from Time").fetchone()[0]
        joue = [v for (v,) in base.execute(
            "select sum(d.Value) from ReportData d join ReportDataDictionary k on d.ReportDataDictionaryIndex = "
            "k.ReportDataDictionaryIndex join Time t on d.TimeIndex = t.TimeIndex where k.Name = "
            "'Zone Electric Equipment Electricity Energy' and t.EnvironmentPeriodIndex = ? group by d.TimeIndex "
            "order by d.TimeIndex", (environnement,))]
    assert len(joue) == 8760
    haut = max(equipements)
    pleines = [e > 0.5 * haut for e in equipements]
    a_plein = [j > 0.5 * max(joue) for j in joue]
    assert sum(pleines) > 2000
    assert sum(1 for a, b in zip(pleines, a_plein) if a != b) <= 10         # le jour du retour, quelques heures
    # En juillet, 8 h légales à Denver sont 7 h normales : les équipements y sont à plein, pas à 6 h.
    juillet = 24 * 192                                                   # le 12 juillet 2017, un mercredi
    assert pleines[juillet + 7] and not pleines[juillet + 6]
    assert pleines[24 * 10 + 8] and not pleines[24 * 10 + 7]            # le 11 janvier, à l'heure normale


def test_la_consommation_en_plus_compte(calcul):
    bilan, _sortie = calcul
    assert bilan["photovoltaique"]["est-ouest 10"]["postes_kwh"]["en_plus"] == 8760
    assert "en_plus" not in bilan["photovoltaique"]["nappe à plat"]["postes_kwh"]

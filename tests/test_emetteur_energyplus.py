"""L'émetteur rayonnant joué par EnergyPlus (rayflect.emetteur), sur des bureaux non climatisés à Denver.

Ce qui est vérifié : le montage, radiateur compris, redonne le soufflage quand le radiateur ne rayonne pas ; à 0,3
le chauffage monte ; le chauffage rendu est la somme du système idéal et du radiateur, partout où il se lit (total,
bilan de chaleur, puissance au jour de base) ; le bilan se referme toujours. Rien n'est demandé au réseau.
Sauté si Honeybee, EnergyPlus ou le fichier météo de référence manque.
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

from rayflect import bilan, emetteur, etude, lieu as lieux, moteur  # noqa: E402

ETUDE = '''usage = "bureau"
ombres_tous_les_n_jours = 30
calculs_en_meme_temps = 1
{en_plus}
[lieu]
meteo = '{meteo}'
[batiment]
longueur_m = 12.0
largeur_m = 8.0
niveaux = 1
hauteur_d_etage_m = 3.0
vitrage_m2 = {{ S = 12.0, N = 4.0 }}
[dimensionnement]
temperature_de_base_c = -15.0
[[scenario]]
nom = "tel quel"
'''


def _jouer(dossier: Path, en_plus: str) -> dict:
    fichier = dossier / "etude.toml"
    fichier.write_text(ETUDE.format(meteo=DENVER, en_plus=en_plus), encoding="utf-8")
    completer, lieux.completer = lieux.completer, lambda lieu, *a, **k: lieu      # rien n'est demandé au réseau
    try:
        return etude.calculer(etude.lire(fichier), dossier / "s", dire=lambda _texte: None)
    finally:
        lieux.completer = completer


@pytest.fixture(scope="module")
def joues(tmp_path_factory):
    dossiers = {nom: tmp_path_factory.mktemp(f"em_{nom}") for nom in ("souffle", "radiateurs")}
    return {"souffle": (_jouer(dossiers["souffle"], 'emetteur = "soufflage"'), dossiers["souffle"]),
            "radiateurs": (_jouer(dossiers["radiateurs"], ""), dossiers["radiateurs"])}


def _somme(sql, nom: str) -> float:
    """La somme sur l'année d'une sortie horaire, en kWh (sans le jour de base)."""
    connexion = sqlite3.connect(sql)
    try:
        periode = connexion.execute("SELECT EnvironmentPeriodIndex FROM EnvironmentPeriods "
                                    "WHERE EnvironmentType = 3").fetchone()[0]
        valeur = connexion.execute(
            "SELECT SUM(r.Value) FROM ReportData r JOIN ReportDataDictionary d "
            "ON r.ReportDataDictionaryIndex = d.ReportDataDictionaryIndex JOIN Time t ON r.TimeIndex = t.TimeIndex "
            "WHERE t.EnvironmentPeriodIndex = ? AND d.Name = ? AND d.ReportingFrequency = 'Hourly'",
            (periode, nom)).fetchone()[0]
    finally:
        connexion.close()
    return (valeur or 0.0) / 3.6e6


def test_par_defaut_des_bureaux_non_climatises_ont_des_radiateurs(joues):
    rendu, dossier = joues["radiateurs"]
    assert rendu["emetteur"]["nom"] == "radiateurs_a_eau" and rendu["emetteur"]["part_rayonnante"] == 0.3
    assert "Baseboard" in (dossier / "s" / "tel_quel" / "in.idf").read_text(encoding="utf-8")
    souffle, dossier = joues["souffle"]
    assert souffle["emetteur"] == {"nom": "soufflage", "part_rayonnante": 0.0, "origine": souffle["emetteur"]["origine"]}
    assert "Baseboard" not in (dossier / "s" / "tel_quel" / "in.idf").read_text(encoding="utf-8")


def test_le_montage_sans_rayonnement_redonne_le_soufflage(joues, tmp_path):
    _rendu, dossier = joues["souffle"]
    texte = (dossier / "s" / "tel_quel" / "in.idf").read_text(encoding="utf-8")
    retouche, zones = emetteur.retoucher(texte, 0.0, meme_a_zero=True)
    assert zones
    idf = tmp_path / "in.idf"
    idf.write_text(retouche, encoding="utf-8")
    sql, _journal = moteur.lancer(idf, DENVER)
    avec_le_montage = _somme(sql, etude.CHAUFFAGE) + _somme(sql, emetteur.SORTIE)
    assert _somme(sql, emetteur.SORTIE) > 0.9 * avec_le_montage            # le radiateur fait le chauffage
    sans = _somme(dossier / "s" / "tel_quel" / "eplusout.sql", etude.CHAUFFAGE)
    assert avec_le_montage == pytest.approx(sans, rel=1e-3)


def test_a_0_3_le_chauffage_monte(joues):
    souffle = joues["souffle"][0]["chauffage_kwh"]["tel quel"]
    radiateurs = joues["radiateurs"][0]["chauffage_kwh"]["tel quel"]
    assert 1.03 * souffle < radiateurs < 1.15 * souffle


def test_le_chauffage_est_la_somme_du_systeme_ideal_et_du_radiateur(joues):
    rendu, dossier = joues["radiateurs"]
    sql = dossier / "s" / "tel_quel" / "eplusout.sql"
    ideal, radiateur = _somme(sql, etude.CHAUFFAGE), _somme(sql, emetteur.SORTIE)
    assert ideal > 0 and radiateur > 0
    assert rendu["chauffage_kwh"]["tel quel"] == round(ideal + radiateur)
    assert rendu["emetteur"]["radiateur_kwh"]["tel quel"] == round(radiateur)
    chaleur = rendu["bilan_de_chaleur"]["tel quel"]
    poste = sum(ligne["kwh"] for ligne in chaleur["postes"] if ligne["poste"] == bilan.CHAUFFAGE)
    assert abs(poste - rendu["chauffage_kwh"]["tel quel"]) <= 2
    for joue, _dossier in joues.values():
        assert joue["bilan_de_chaleur"]["tel quel"]["ecart_part"] < 0.015
    # la puissance au jour de base compte le radiateur : elle ne tombe pas à la part du seul système idéal
    de_base = rendu["puissance"]["tel quel"]["chauffage_au_jour_de_base_kw"]
    assert de_base == pytest.approx(joues["souffle"][0]["puissance"]["tel quel"]["chauffage_au_jour_de_base_kw"],
                                    rel=0.05)

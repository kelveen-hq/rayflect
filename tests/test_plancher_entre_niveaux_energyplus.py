"""Le plancher entre 2 niveaux chauffés joué par EnergyPlus (ticket 30).

Un logement de 2 niveaux à Denver (la météo de la norme ANSI/ASHRAE 140), 20 × 10 m, fenêtres fermées, le
rez-de-chaussée tenu à 22 °C et l'étage à 16 °C toute l'année (`consigne_horaire` par niveau). Ce que l'essai tient :
  - ce qui traverse la dalle vaut l'écart de température de ses 2 faces sur sa résistance (20 cm de béton armé), à 2 %
    près, en janvier ;
  - en régime établi (le mois de janvier, consignes constantes), la chaleur qui monte par la dalle vaut 0,66 fois
    U × aire × l'écart des températures d'air, à 10 % près de ce rapport ; U est le conventionnel, Rsi 0,10 m².K/W
    des 2 côtés (hypotheses.u_du_plancher_intermediaire, 3,33 W/m².K). L'écart à la convention est expliqué dans
    l'essai : les échanges de surface d'EnergyPlus, pas la dalle ;
  - la dalle porte la chaleur du rez-de-chaussée à l'étage : avec `planchers_adiabatiques = true` (l'ancien calcul),
    le rez-de-chaussée chauffe moins et l'étage plus, et le compte rendu le dit.
Sauté sans EnergyPlus ou sans la météo de référence.
"""

import glob
import json
import shutil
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

from rayflect import bilan, etude, hypotheses as hyp, moteur  # noqa: E402

ETUDE = '''usage = "logement"
periode = "1975_1988"
fenetres = "fermees"
ombres_tous_les_n_jours = 30
calculs_en_meme_temps = 1
{cle}
[lieu]
meteo = '{meteo}'
fuseau = "America/Denver"
heure_des_horaires = "normale"
[batiment]
longueur_m = 20.0
largeur_m = 10.0
niveaux = 2
hauteur_d_etage_m = 3.0
vitrage_m2 = {{ S = 12.0, N = 8.0 }}
[[scenario]]
nom = "22 et 16"
[[scenario.element]]
type = "consigne_horaire"
fichier = "consignes.csv"
colonne = "rdc"
niveau = 0
[[scenario.element]]
type = "consigne_horaire"
fichier = "consignes.csv"
colonne = "etage"
niveau = 1
'''
AIRE_M2 = 200.0
HEURES_DE_JANVIER = 744


@pytest.fixture(scope="module")
def calculs(tmp_path_factory):
    dossier = tmp_path_factory.mktemp("plancher")
    (dossier / "consignes.csv").write_text("rdc,etage\n" + "22,16\n" * 8760, encoding="utf-8")
    rendu = {}
    for nom, cle in (("conduit", ""), ("adiabatique", "planchers_adiabatiques = true")):
        fichier = dossier / f"{nom}.toml"
        fichier.write_text(ETUDE.format(meteo=DENVER, cle=cle), encoding="utf-8")
        resultats = etude.calculer(etude.lire(fichier), dossier / nom, dire=lambda _texte: None)
        sql = glob.glob(str(dossier / nom / "**" / "*.sql"), recursive=True)[0]
        rendu[nom] = (resultats, sql, json.dumps(resultats, ensure_ascii=False))
    return rendu


def _par_niveau(sql: str, nom: str) -> dict:
    """Les séries horaires d'une sortie, par zone, sur l'année du calcul (sans le jour de base)."""
    base = sqlite3.connect(sql)
    series = {}
    for cle, valeur in base.execute(
            "select d.KeyValue, v.Value from ReportData v join ReportDataDictionary d on "
            "v.ReportDataDictionaryIndex = d.ReportDataDictionaryIndex where d.Name = ? order by v.TimeIndex", (nom,)):
        series.setdefault(cle.upper(), []).append(valeur)
    base.close()
    return {cle: valeurs[-8760:] for cle, valeurs in series.items()}


def _par_zone(series: dict) -> tuple:
    bas = next(v for k, v in series.items() if "NIVEAU_0" in k)
    haut = next(v for k, v in series.items() if "NIVEAU_1" in k)
    return bas, haut


def _monte_par_la_dalle_kwh(sql: str) -> list:
    """Par mois : la chaleur qui entre dans l'étage par son plancher (face intérieure), en kWh."""
    base = sqlite3.connect(sql)
    zones = {i: str(n).upper() for i, n in base.execute("SELECT ZoneIndex, ZoneName FROM Zones")}
    planchers = [str(n).upper() for n, c, z, b in base.execute(
        "SELECT SurfaceName, ClassName, ZoneIndex, ExtBoundCond FROM Surfaces WHERE HeatTransferSurf = 1")
        if str(c).lower() == "floor" and b > 0 and "NIVEAU_1" in zones[z]]
    lu = bilan._par_mois(base, bilan.SORTIES_AVEC_RADIATEUR)
    base.close()
    assert planchers
    return [sum(lu[(p, bilan.CONDUCTION)][m] for p in planchers) for m in range(12)]


def _faces_de_la_dalle(dossier: Path) -> dict:
    """Le calcul rejoué avec les températures des faces : {sortie : {face : série horaire de janvier}}."""
    copie = dossier.parent / (dossier.name + "_faces")
    shutil.copytree(dossier, copie, ignore=shutil.ignore_patterns("eplus*", "*.sql", "*.err", "*.audit", "*.eso"))
    idf = copie / "in.idf"
    idf.write_text(idf.read_text(encoding="utf-8") + "".join(
        f"\nOutput:Variable,*,{n},Hourly;\n" for n in ("Surface Inside Face Temperature",
                                                     "Surface Inside Face Conduction Heat Transfer Rate")),
        encoding="utf-8")
    sql, _journal = moteur.lancer(idf, DENVER)
    return {n: {k: v[:HEURES_DE_JANVIER] for k, v in _par_niveau(sql, n).items()}
            for n in ("Surface Inside Face Temperature", "Surface Inside Face Conduction Heat Transfer Rate")}


def test_la_dalle_conduit_l_ecart_de_ses_faces_sur_sa_resistance(calculs):
    """Ce qui traverse la dalle : (température de sa face du dessous − celle du dessus) / (e / λ), heure par heure."""
    faces = _faces_de_la_dalle(Path(calculs["conduit"][1]).parent)
    temperatures = faces["Surface Inside Face Temperature"]
    plafond = next(k for k in temperatures if "NIVEAU_0" in k and k.endswith("FACE5"))
    plancher = next(k for k in temperatures if "NIVEAU_1" in k and k.endswith("FACE0"))
    r = hyp.PLANCHER_INTERMEDIAIRE["epaisseur"] / hyp.PLANCHER_INTERMEDIAIRE["k"]
    attendu = sum(b - h for b, h in zip(temperatures[plafond], temperatures[plancher])) / r * AIRE_M2
    trouve = sum(faces["Surface Inside Face Conduction Heat Transfer Rate"][plancher])
    assert trouve == pytest.approx(attendu, rel=0.02)


def test_en_regime_etabli_la_dalle_passe_les_deux_tiers_de_u_fois_aire_fois_l_ecart_d_air(calculs):
    """Le mois de janvier, consignes constantes : la chaleur montée par la dalle, contre U × aire × l'écart des
    températures d'air avec le U conventionnel (Rsi 0,10 des 2 côtés). EnergyPlus en passe les 2 tiers (0,66 au
    12/12/2026) : ses faces échangent moins que la convention, la convection naturelle de TARP sous le plafond et sur
    le plancher (h_c 2,2 et 1,7 W/m².K contre 5 pour NF EN ISO 6946) et le plafond du rez-de-chaussée rayonne vers ses
    murs et ses baies froids (18,9 °C pour un air à 22). Contre l'écart des températures opératives : 0,83."""
    _resultats, sql, _compte_rendu = calculs["conduit"]
    bas, haut = _par_zone(_par_niveau(sql, "Zone Mean Air Temperature"))
    ecart_k_h = sum(b - h for b, h in zip(bas[:HEURES_DE_JANVIER], haut[:HEURES_DE_JANVIER]))
    attendu_kwh = hyp.u_du_plancher_intermediaire() * AIRE_M2 * ecart_k_h / 1000.0
    trouve_kwh = _monte_par_la_dalle_kwh(sql)[0]
    print(f"\njanvier : écart moyen {ecart_k_h / HEURES_DE_JANVIER:.2f} K ; U × A × écart {attendu_kwh:.0f} kWh ; "
          f"EnergyPlus {trouve_kwh:.0f} kWh ; rapport {trouve_kwh / attendu_kwh:.3f}")
    assert ecart_k_h / HEURES_DE_JANVIER > 5.5              # les 2 consignes tiennent : 6 K
    assert trouve_kwh / attendu_kwh == pytest.approx(0.66, abs=0.066)


def test_sans_conduction_le_rez_de_chaussee_chauffe_moins_et_l_etage_plus(calculs):
    def chauffages(nom):
        _resultats, sql, _ = calculs[nom]
        bas, haut = _par_zone(_par_niveau(sql, "Zone Ideal Loads Supply Air Total Heating Energy"))
        return sum(bas) / 3.6e6, sum(haut) / 3.6e6

    (bas_c, haut_c), (bas_a, haut_a) = chauffages("conduit"), chauffages("adiabatique")
    print(f"\nchauffage, kWh : rez-de-chaussée {bas_a:.0f} → {bas_c:.0f}, étage {haut_a:.0f} → {haut_c:.0f}")
    assert bas_c > bas_a * 1.2 and haut_c < haut_a * 0.8
    assert "plancher entre niveaux :" not in calculs["adiabatique"][2]
    assert "plancher entre niveaux : 200 m²" in calculs["conduit"][2]

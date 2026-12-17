"""Un toit blanc sous des panneaux photovoltaïques : ce qu'il gagne l'été, ce qu'il coûte l'hiver, et pourquoi.

La question et les résultats : exemples/toit_frais/LISEZMOI.md (« Sous des panneaux photovoltaïques ») et
verification/toit_frais/LISEZMOI.md.

LE CAS : le bâtiment de l'exemple du toit frais (bureaux de 30 × 12 m sur 2 niveaux à Bordeaux, 1975 à 1988, année type
de PVGIS), sans climatisation, chauffé au gaz. 6 scénarios : le toit nu, puis les panneaux de
exemples/photovoltaique posés en nappe à plat ou en rangées au sud à 30° (la moitié du toit couverte), chacun sans et
avec le toit blanc neuf. Ombres chaque jour.

CE QUI SE LIT :
  1. dans le bilan de l'étude (resultats.json) : les degrés-heures du dernier étage et le chauffage de chaque scénario,
     et pour chaque toit blanc, face au même scénario sans lui, les degrés-heures évités et le chauffage en plus ;
  2. le bilan d'hiver (novembre à mars) de la face extérieure du toit, sous la nappe et sous les rangées, face au toit
     nu : le fichier d'EnergyPlus que Rayflect a joué (eplusout.expidf) est rejoué avec les sorties mensuelles de la
     face extérieure de chaque toit, sur la même météo. Les grandeurs par m² (coefficient d'échange infrarouge avec le
     ciel, soleil incident) sont moyennées sur les toits, les énergies et l'aire au soleil sont sommées.

Usage :
    python verification/toit_frais_panneaux.py <dossier de sortie>

Le dossier de sortie doit avoir un chemin court : EnergyPlus échoue sans le dire au-delà de 260 caractères.
Environ 9 minutes sur le poste d'essai.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path
from typing import Dict, Optional, Sequence

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "src"))

from rayflect import cache, etude  # noqa: E402
from rayflect.io import meteo  # noqa: E402

LIEU = (44.841, -0.570)
ETUDE = f'''usage = "bureau"
periode = "1975_1988"
climatisation = false
ombres_tous_les_n_jours = 1

[lieu]
latitude = {LIEU[0]}
longitude = {LIEU[1]}

[batiment]
longueur_m = 30.0
largeur_m = 12.0
niveaux = 2
hauteur_d_etage_m = 3.0
vitrage_m2 = {{ S = 60.0, N = 40.0 }}

[energie]
chauffage = "gaz"
'''
NAPPE = '[[scenario.element]]\ntype = "photovoltaique"\n'
RANGEES = ('[[scenario.element]]\ntype = "photovoltaique"\ninclinaison_deg = 30\nazimut_deg = 180\n'
           'couverture = 0.5\n')
BLANC = '[[scenario.element]]\ntype = "toit"\netat = "neuf"\n'


def _scenario(nom: str, *elements: str) -> str:
    return f'\n[[scenario]]\nnom = "{nom}"\n' + "".join(elements)


SCENARIOS = (_scenario("tel quel") + _scenario("toit neuf", BLANC) + _scenario("a plat", NAPPE)
             + _scenario("a plat + neuf", NAPPE, BLANC) + _scenario("sud 30", RANGEES)
             + _scenario("sud 30 + neuf", RANGEES, BLANC))
REJOUES = ("tel_quel", "a_plat", "sud_30")       # les dossiers de scénario que Rayflect écrit
HIVER = (11, 12, 1, 2, 3)
VARIABLES = ("Surface Outside Face Solar Radiation Heat Gain Energy",
             "Surface Outside Face Net Thermal Radiation Heat Gain Energy",
             "Surface Outside Face Convection Heat Gain Energy", "Surface Outside Face Conduction Heat Transfer Energy",
             "Surface Inside Face Conduction Heat Transfer Energy",
             "Surface Outside Face Thermal Radiation to Sky Heat Transfer Coefficient",
             "Surface Outside Face Incident Solar Radiation Rate per Area", "Surface Outside Face Sunlit Fraction",
             "Surface Outside Face Sunlit Area", "Surface Outside Face Temperature")
PAR_M2 = ("Coefficient", "Rate per Area", "Fraction", "Temperature")      # moyennées sur les toits ; le reste, sommé


def energyplus() -> str:
    from honeybee_energy.config import folders

    if not folders.energyplus_exe:
        raise SystemExit("EnergyPlus est introuvable (docs/INSTALLATION.md)")
    return folders.energyplus_exe


def tableau(bilan: dict) -> str:
    """Les degrés-heures du dernier étage et le chauffage, lus dans le bilan de l'étude."""
    pieces = bilan["confort_d_ete"]["pieces"]
    etage = [k for k in pieces if "niveau 1" in k]
    assert len(etage) == 1, list(pieces)
    dh, ch = pieces[etage[0]], bilan["chauffage_kwh"]
    lignes = [f"Degrés-heures de « {etage[0]} » (°C.h) et chauffage (kWh par an) :"]
    for s in bilan["scenarios"]:
        ligne = f"  {s:<15} degrés-heures {dh[s]['dh']:>5}  chauffage {ch[s]:>7}"
        t = bilan.get("toit_frais", {}).get(s)
        if t:
            ligne += (f"  | face à « {t['reference']} » : degrés-heures évités {t['dh_evites']}, "
                      f"chauffage en plus {t['chauffage_en_plus_kwh']}")
        lignes.append(ligne)
    lignes.append(f"  panneaux seuls, chauffage face au toit nu : nappe {ch['a plat'] - ch['tel quel']:+}, "
                  f"rangées {ch['sud 30'] - ch['tel quel']:+}")
    return "\n".join(lignes)


def face_du_toit(scenario: Path, dossier: Path, epw: Path, exe: str) -> Dict[str, Dict[str, list]]:
    """Rejoue le scénario avec les sorties mensuelles de la face extérieure de ses toits ; {variable : {toit : 12 mois}}
    en kWh pour les énergies."""
    if not (dossier / "eplusout.sql").exists():
        dossier.mkdir(parents=True, exist_ok=True)
        for f in scenario.glob("*.csv"):               # les horaires lus par Schedule:File
            shutil.copy(f, dossier / f.name)
        idf = (scenario / "eplusout.expidf").read_text(encoding="utf-8")
        toits = re.findall(r"BuildingSurface:Detailed,\s*([^,]+),\s*!-[^\n]*\n\s*Roof,", idf)
        assert toits, "aucun toit dans l'IDF"
        idf += "".join(f"\nOutput:Variable,\n  {t.strip()},\n  {v},\n  Monthly;\n" for t in toits for v in VARIABLES)
        (dossier / "in.idf").write_text(idf, encoding="utf-8")
        subprocess.run([exe, "-w", str(epw), "-d", str(dossier), str(dossier / "in.idf")], cwd=str(dossier),
                       check=True, capture_output=True)
    con = sqlite3.connect(str(dossier / "eplusout.sql"))
    periode = con.execute("select max(EnvironmentPeriodIndex) from Time").fetchone()[0]
    rendu: Dict[str, Dict[str, list]] = {}
    for nom, cle, unite, valeur, mois in con.execute(
            "select k.Name, k.KeyValue, k.Units, d.Value, t.Month from ReportData d join ReportDataDictionary k on "
            "d.ReportDataDictionaryIndex = k.ReportDataDictionaryIndex join Time t on d.TimeIndex = t.TimeIndex "
            "where k.ReportingFrequency = 'Monthly' and t.EnvironmentPeriodIndex = ?", (periode,)):
        serie = rendu.setdefault(nom, {}).setdefault(cle, [0.0] * 12)
        serie[mois - 1] += valeur / 3.6e6 if unite == "J" else valeur
    con.close()
    return rendu


def hiver(par_toit: Dict[str, Dict[str, list]]) -> Dict[str, float]:
    """De novembre à mars : la moyenne mensuelle des grandeurs par m² et de l'aire au soleil, la somme des énergies."""
    rendu = {}
    for variable, toits in par_toit.items():
        total = [sum(serie[m] for serie in toits.values()) for m in range(12)]
        if "Sunlit Area" in variable:
            rendu[variable] = sum(total[m - 1] for m in HIVER) / len(HIVER)
        elif any(k in variable for k in PAR_M2):
            rendu[variable] = sum(total[m - 1] / len(toits) for m in HIVER) / len(HIVER)
        else:
            rendu[variable] = sum(total[m - 1] for m in HIVER)
    return rendu


def bilan_d_hiver(faces: Dict[str, Dict[str, float]]) -> str:
    nu = faces["tel_quel"]
    lignes = ["Face extérieure du toit, novembre à mars, face au toit nu :"]
    for s in ("a_plat", "sud_30"):
        lignes.append(f"  {s}")
        for variable in sorted(nu):
            v = faces[s][variable]
            ecart = (v / nu[variable] - 1) * 100 if nu[variable] else float("nan")
            rapport = nu[variable] / v if v else float("nan")
            lignes.append(f"    {variable:<72} {v:12.3f}  {ecart:+6.1f} %  (toit nu / ceci = {rapport:.2f})")
    return "\n".join(lignes)


def main(argv: Optional[Sequence[str]] = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    analyseur = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    analyseur.add_argument("sortie", help="dossier de sortie, hors du dépôt, au chemin court")
    arguments = analyseur.parse_args(argv)
    sortie = Path(arguments.sortie).resolve()
    if RACINE in sortie.parents or sortie == RACINE:
        raise SystemExit("le dossier de sortie doit être hors du dépôt")
    sortie.mkdir(parents=True, exist_ok=True)
    (sortie / "etude.toml").write_text(ETUDE + SCENARIOS, encoding="utf-8")
    bilan = etude.calculer(etude.lire(sortie / "etude.toml"), sortie / "s", dire=lambda _t: None)
    epw = meteo.preparer(*LIEU, cache.dossier("meteo"))[0]          # la météo que l'étude a jouée
    exe = energyplus()
    faces = {s: hiver(face_du_toit(sortie / "s" / s, sortie / "r" / s, epw, exe)) for s in REJOUES}
    texte = tableau(bilan) + "\n\n" + bilan_d_hiver(faces)
    (sortie / "toit_frais_panneaux.json").write_text(json.dumps(faces, indent=1, ensure_ascii=False), encoding="utf-8")
    (sortie / "toit_frais_panneaux.txt").write_text(texte + "\n", encoding="utf-8")
    print(texte)
    return 0


if __name__ == "__main__":
    sys.exit(main())

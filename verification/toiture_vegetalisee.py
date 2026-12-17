"""La toiture végétalisée, relue dans ce qu'EnergyPlus a calculé, et confrontée aux mesures de Liu (Ottawa, 2003).

Rien dans `src/` n'est changé ici. Le script lit le dossier de sortie d'une étude déjà calculée par Rayflect (celle de
docs/INSTALLATION.md §4 avec les scénarios de toiture, voir verification/toiture_vegetalisee/LISEZMOI.md) :

  1. L'EAU QUE LE MOTEUR A VRAIMENT VUE, scénario par scénario : pluie, arrosage, évapotranspiration et ruissellement
     de l'année (mm), la teneur en eau des racines par mois. Un scénario « seche » doit montrer 0 mm de pluie : les
     fichiers météo de Rayflect n'en portent pas, et EnergyPlus n'en invente pas.
  2. LE FLUX PAR LE TOIT, été (juin à août) et hiver (novembre à mars), le poste « toiture » du bilan de chaleur
     (rayflect.bilan), face au « tel quel ». Les mesures publiées les plus proches qu'on ait pu lire en entier :
     Liu, « Engineering performance of rooftop gardens through field evaluation », RCI 18th International Convention,
     2003, NRCC-46294, https://nrc-publications.canada.ca/eng/view/accepted/?id=203f1a6a-1ab5-4256-8814-bb4af92782ea,
     tableau 3 : sur 22 mois à Ottawa, toit isolé, 150 mm de substrat, les apports de chaleur par le toit baissent de
     95 % (19,3 → 0,9 kWh/m²) et les pertes de 26 % (44,1 → 32,8 kWh/m²) ; et Liu et Baskaran, « Thermal performance of
     extensive green roofs in cold climates », 2005, même archive, id 11095d5f... : 70 à 90 % de flux en moins l'été,
     10 à 30 % l'hiver. Climat froid continental, pas celui de Bordeaux : seul le SENS et l'ordre de grandeur se
     comparent.

    python verification/toiture_vegetalisee.py <dossier de sortie de l'étude>
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

SORTIES = {"pluie": "Green Roof Current Precipitation Depth", "arrosage": "Green Roof Current Irrigation Depth",
           "evapotranspiration": "Green Roof Current Evapotranspiration Depth",
           "ruissellement": "Green Roof Current Runoff Depth"}
HUMIDITE = "Green Roof Soil Root Moisture Ratio"
HIVER, ETE = (11, 12, 1, 2, 3), (6, 7, 8)


def mensuel(sql: Path, nom: str, moyenne: bool = False) -> list:
    """Les 12 valeurs d'une sortie horaire, sommées (ou moyennées) par mois, sur l'année seule et sur la première clé
    trouvée (la toiture est la même sur tous les toits)."""
    with sqlite3.connect(f"file:{sql}?mode=ro", uri=True) as base:
        lignes = base.execute(
            "SELECT t.Month, d.Value, d.ReportDataDictionaryIndex FROM ReportData d "
            "JOIN ReportDataDictionary r ON d.ReportDataDictionaryIndex = r.ReportDataDictionaryIndex "
            "JOIN Time t ON d.TimeIndex = t.TimeIndex JOIN EnvironmentPeriods e "
            "ON t.EnvironmentPeriodIndex = e.EnvironmentPeriodIndex WHERE r.Name = ? AND e.EnvironmentType = 3",
            (nom,)).fetchall()
    if not lignes:
        return []
    premiere = lignes[0][2]
    par_mois = [[] for _ in range(12)]
    for mois, valeur, cle in lignes:
        if cle == premiere:
            par_mois[mois - 1].append(valeur)
    return [(sum(v) / len(v) if moyenne else sum(v)) if v else 0.0 for v in par_mois]


def eau(dossier: Path) -> dict:
    rendu = {}
    for sql in sorted(dossier.glob("*/eplusout.sql")):
        if not mensuel(sql, SORTIES["evapotranspiration"]):
            continue
        un = {cle: round(sum(mensuel(sql, nom)) * 1000.0) for cle, nom in SORTIES.items()}
        un["humidite_par_mois"] = [round(v, 3) for v in mensuel(sql, HUMIDITE, moyenne=True)]
        rendu[sql.parent.name] = un
    return rendu


def toiture(resultats: dict) -> dict:
    """Par scénario : le poste toiture (kWh) l'hiver et l'été, apports et pertes confondus, depuis le bilan de chaleur."""
    rendu = {}
    for nom, chaleur in (resultats.get("bilan_de_chaleur") or {}).items():
        ligne = next((p for p in chaleur["postes"] if p["poste"] == "toiture"), None)
        if ligne is not None:
            rendu[nom] = {"hiver": sum(ligne["par_mois"][m - 1] for m in HIVER),
                          "ete": sum(ligne["par_mois"][m - 1] for m in ETE)}
    return rendu


def main(dossier: str) -> int:
    dossier = Path(dossier)
    print("1. L'eau vue par EnergyPlus, mm par an (et la teneur en eau des racines, janvier à décembre)")
    for nom, un in eau(dossier).items():
        print(f"  {nom} : pluie {un['pluie']}, arrosage {un['arrosage']}, évapotranspiration {un['evapotranspiration']}, "
              f"ruissellement {un['ruissellement']} ; teneur {un['humidite_par_mois']}")
    resultats = json.loads((dossier / "resultats.json").read_text(encoding="utf-8"))
    flux = toiture(resultats)
    print("2. Le poste toiture du bilan, kWh nets par saison (négatif : le toit prend de la chaleur aux pièces "
          "chauffées) ; un net d'été n'est pas l'apport brut que mesure Liu")
    reference = flux.get("tel quel")
    for nom, un in flux.items():
        ligne = f"  {nom} : hiver {un['hiver']:+d}, été {un['ete']:+d}"
        if reference and nom != "tel quel" and reference["hiver"] < 0 and un["hiver"] < 0:
            ligne += f" ; pertes d'hiver {100.0 * (un['hiver'] / reference['hiver'] - 1):+.0f} %"
        print(ligne)
    print("   mesuré à Ottawa (Liu 2003, tableau 3) : apports -95 %, pertes -26 % ; Toronto (Liu et Baskaran 2005) : "
          "-70 à -90 % l'été, -10 à -30 % l'hiver")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(sys.argv[1]))

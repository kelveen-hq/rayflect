"""Ce que le cas de Loughborough dit de Rayflect : le plancher bas en été, et le débit d'une fenêtre ouverte.

Suite du calcul des étés mesurés (`verification/etes_mesures_calcul.py`, partie 7 de
`verification/etes_mesures/LISEZMOI.md`) ; les résultats sont écrits dans la partie 8 de ce LISEZMOI.

3 temps, sans rien changer à `src/` :
  1. le U du plancher bas tel que Rayflect le pose (le U de la 3CL, ou des couches données, contre la température
     imposée sous la dalle) face au U d'un plancher sur le sol ou sur vide sanitaire de NF EN ISO 13370 (formules
     citées de mémoire [H] : aucun texte de la norme n'est dans le dépôt) ;
  2. l'étude de bureaux de `docs/INSTALLATION.md` §4 (scénario « tel quel », ombres tous les 30 jours), plancher de
     Rayflect contre plancher au U d'ISO 13370 (`[scenario.parois] u_plancher`), sol à 18 °C (le défaut) et sol
     `air_amorti` : degrés-heures du rez-de-chaussée sans climatisation, besoin de froid avec ;
  3. le débit des fenêtres des chambres de la maison East les 3 nuits du traceur, par les formules et les réglages
     exacts de Rayflect (`rayflect.aeration`), face au débit mesuré.

Usage :
    python verification/etes_mesures_plancher.py <météo EPW de Bordeaux> [dossier de sortie] [--sans-calcul]
La météo : le fichier PVGIS que Rayflect garde dans son cache pour 44,841 N, 0,570 O (`pvgis53_44.841_-0.570.epw`),
donné par son chemin : le script coupe le réseau et ne télécharge rien. Le dossier de sortie doit être court
(EnergyPlus refuse les chemins de plus de 260 caractères).
"""

from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import etes_mesures as em  # noqa: E402
import etes_mesures_calcul as ec  # noqa: E402

LAMBDA_SOL = 2.0            # W/m.K, argile ou limon [H : NF EN ISO 13370, valeur de sol par défaut, de mémoire]
EPAISSEUR_DU_MUR_M = 0.3    # [H]
RSI_BAS, RSE = 0.17, 0.04   # flux descendant, extérieur [S : NF EN ISO 6946, repris par rayflect.hypotheses]


def u_terre_plein(aire_m2: float, perimetre_m: float, u_dalle: float) -> float:
    """Le U d'un plancher sur terre-plein, NF EN ISO 13370 [H : formule citée de mémoire] : B' = A / (P/2),
    dt = w + λ (Rsi + Rf + Rse) ; si dt < B', U = 2 λ / (π B' + dt) ln(π B' / dt + 1), sinon λ / (0,457 B' + dt).
    Rf : la résistance de la dalle seule, tirée de son U de paroi (1 / U - 0,17, comme Rayflect)."""
    b = aire_m2 / (0.5 * perimetre_m)
    rf = 1.0 / u_dalle - 0.17
    dt = EPAISSEUR_DU_MUR_M + LAMBDA_SOL * (RSI_BAS + rf + RSE)
    if dt < b:
        return 2 * LAMBDA_SOL / (math.pi * b + dt) * math.log(math.pi * b / dt + 1)
    return LAMBDA_SOL / (0.457 * b + dt)


CAS = (     # (nom, aire, périmètre exposé, U de Rayflect posé contre la température du sol, U d'ISO 13370, source)
    ("(a) West de Loughborough, plancher bois sur vide sanitaire ventilé, sol air_amorti", 6.2 * 8.61, 21.01,
     1.0 / (0.17 + 0.005 / 0.06 + 0.02 / 0.13), ec.resistance_du_vide_sanitaire()[0],
     "couches de l'étude ; ISO : vide sanitaire, etes_mesures_calcul.resistance_du_vide_sanitaire"),
)


def cas_par_defaut() -> list:
    """Les cas (b) et (c) : U de la 3CL (Upb, zone H2, rayflect.hypotheses) contre le sol à 18 °C."""
    from rayflect import hypotheses as hyp

    rendu = list(CAS)
    for nom, periode, aire, perimetre in (
            ("(b) bureaux de docs/INSTALLATION.md §4, 1975_1988, 30 × 12 m, terre-plein", "1975_1988", 360.0, 84.0),
            ("(c) logement avant_1948, 10 × 8 m [H], terre-plein", "avant_1948", 80.0, 36.0),
            ("(c) logement 1975_1988, 10 × 8 m [H], terre-plein", "1975_1988", 80.0, 36.0)):
        u = hyp.parois_retenues(periode, hyp.Parois(), "H2")["u_plancher"][0]
        rendu.append((nom, aire, perimetre, u, u_terre_plein(aire, perimetre, u), f"3CL Upb {periode}, zone H2"))
    return rendu


# --------------------------------------------------------------------------------------------------------------
BUREAU = """usage = "bureau"
periode = "1975_1988"
ombres_tous_les_n_jours = 30
voisins = false
{climatisation}
[lieu]
latitude = 44.841
longitude = -0.570
meteo = "{meteo}"
{sol}
[batiment]
longueur_m = 30.0
largeur_m = 12.0
niveaux = 2
hauteur_d_etage_m = 3.0
vitrage_m2 = {{ S = 60.0, N = 40.0 }}

[[scenario]]
nom = "plancher de Rayflect"

[[scenario]]
nom = "plancher ISO 13370"
[scenario.parois]
u_plancher = {u_iso:.3f}
"""


def degres_heures_du_rdc(dossier: Path, scenario: str) -> float:
    """Les degrés-heures au-dessus de 26 °C de la température ressentie du rez-de-chaussée, sur l'année (toutes les
    pièces du niveau 0, moyenne simple des zones) [D]."""
    from rayflect import etude

    fichier = next(dossier.glob(f"temperatures_horaires_*{etude.nom_de_dossier(scenario)}*.csv"))
    with open(fichier, encoding="utf-8") as flux:
        lignes = list(csv.DictReader(flux))
    colonnes = [c for c in lignes[0] if c.startswith("ressentie_c [0 |")]
    return sum(max(0.0, sum(float(x[c]) for c in colonnes) / len(colonnes) - 26.0) for x in lignes)


def bureau(meteo: Path, sortie: Path, calculer: bool) -> None:
    from rayflect import etude

    u_3cl = next(c for c in cas_par_defaut() if c[0].startswith("(b)"))[3]
    u_iso = u_terre_plein(360.0, 84.0, u_3cl)
    print(f"\n2. bureaux du guide : plancher de Rayflect U {u_3cl:.2f}, ISO 13370 U {u_iso:.2f} W/m².K")
    for sol, nom_sol in (("", "sol 18 °C (défaut)"), ('\n[sol]\nloi = "air_amorti"\n', "sol air_amorti")):
        for clim in (False, True):
            nom = f"b{'c' if clim else 'n'}{'a' if sol else 'd'}"
            dossier = sortie / nom
            texte = BUREAU.format(climatisation="climatisation = true" if clim else "", meteo=meteo.as_posix(),
                                  sol=sol, u_iso=u_iso)
            if calculer:
                dossier.mkdir(parents=True, exist_ok=True)
                (dossier / "etude.toml").write_text(texte, encoding="utf-8")
                journal = []
                etude.calculer(etude.lire(dossier / "etude.toml"), dossier / "s", dire=journal.append)
                (dossier / "journal.txt").write_text("\n".join(journal), encoding="utf-8")
            resultats = json.loads((dossier / "s" / "resultats.json").read_text(encoding="utf-8"))
            for scenario in ("plancher de Rayflect", "plancher ISO 13370"):
                if clim:
                    froid = resultats["bilan"]["froid_kwh"][scenario] if "bilan" in resultats else None
                    if froid is None:
                        froid = _cherche(resultats, "froid_kwh")[scenario]
                    chaud = _cherche(resultats, "chauffage_kwh")[scenario]
                    print(f"  {nom_sol}, climatisé, {scenario} : froid {froid:.0f} kWh/an, chauffage {chaud:.0f} kWh/an")
                else:
                    print(f"  {nom_sol}, sans climatisation, {scenario} : degrés-heures du rez-de-chaussée au-dessus "
                          f"de 26 °C {degres_heures_du_rdc(dossier / 's', scenario):.0f} °C.h")


def _cherche(objet, cle):
    """La 1re valeur de `cle` dans le JSON, à toute profondeur."""
    if isinstance(objet, dict):
        if cle in objet:
            return objet[cle]
        objet = list(objet.values())
    if isinstance(objet, list):
        for valeur in objet:
            trouve = _cherche(valeur, cle)
            if trouve is not None:
                return trouve
    return None


# --------------------------------------------------------------------------------------------------------------
# Les chambres de l'East : baie entière (guide 2019, figures 1.18 à 1.22 : largeur développée × hauteur), aire libre
# géométrique de ses ouvrants (tableaux 1.15, 1.18, 1.20), azimut, sonde d'air (guide 2022, tableau 4), débit du
# traceur des 3 nuits (tableau 8, l/s ; None : non mesuré).
CHAMBRES = (
    ("grande chambre", 3.19, 1.33, 2 * (0.1302 + 0.14725), "U53", (19.79, 34.44, 19.69)),
    ("chambre arrière", 1.70, 1.19, 0.1395, "U70", (7.30, 8.84, 7.21)),
    ("petite chambre", 1.095, 1.18, 0.0594, "U79", (7.56, 6.14, None)))
Z_DES_FENETRES_M = 4.1      # mi-hauteur des baies de l'étage au-dessus du sol (2,64 + 0,9 + 0,6) [D]


def debits_rayflect(dossier: Path) -> None:
    from rayflect import aeration, exterieur, hypotheses as hyp

    table = em.lire_csv_2021(dossier / "dl2021" / "East_AT_hourly.csv")
    meteo = em.lire_meteo_2021(dossier / "dl2021" / "Weather_hourly.csv")
    part_logement = hyp.USAGES["logement"].part_ouvrante / hyp.OUVRANT_FRANCAISE     # Pocc
    print("\n3. débit des fenêtres des chambres de l'East, réglages de Rayflect, contre traceur (l/s)")
    print(f"   une façade : Ce {aeration.EFFICACITE_DU_VENT_UNE_FACADE}, Cd {aeration.COEFFICIENT_DE_TIRAGE:.4f}, "
          f"H = hauteur de la baie, vent à {Z_DES_FENETRES_M} m en terrain Suburbs ; aire : baie × Pocc "
          f"{part_logement:.2f} × Rouvmax (italienne {hyp.OUVRANTS['italienne']}), ou l'aire libre mesurée")
    for k, (nom_nuit, debut, fin, *_mesures) in enumerate(ec.TRACEUR_EAST):
        heures = [i for i, t in enumerate(table["dates"]) if debut.replace(minute=0) <= t < fin]
        # la météo : la ligne étiquetée H couvre de H - 1 à H en heure d'été (contrôle 2b) ; l'heure mesurée
        # étiquetée t (début d'heure) est la ligne t + 1 h
        lignes_meteo = [meteo["dates"].index(table["dates"][i].replace(minute=0) + ec.dt.timedelta(hours=1))
                        for i in heures]
        dehors = sum(meteo["temperature"][j] for j in lignes_meteo) / len(lignes_meteo)
        vent = sum(meteo["vent"][j] for j in lignes_meteo) / len(lignes_meteo)
        v = exterieur.vent_a_la_hauteur(vent, Z_DES_FENETRES_M, "Suburbs")
        morceaux = []
        for nom, large, haut, libre, sonde, mesures in CHAMBRES:
            dedans = sum(em.colonne(table, sonde)[1][i] for i in heures) / len(heures)
            q_type = aeration.debit_m3_s(large * haut * part_logement * hyp.OUVRANTS["italienne"], haut, dedans, dehors,
                                         v, aeration.EFFICACITE_DU_VENT_UNE_FACADE) * 1000
            q_libre = aeration.debit_m3_s(libre, haut, dedans, dehors, v, aeration.EFFICACITE_DU_VENT_UNE_FACADE) * 1000
            mesure = mesures[k]
            morceaux.append(f"{nom} : {q_type:.1f} (aire Rayflect) ; {q_libre:.1f} (aire libre) ; traceur "
                            + (f"{mesure:.2f}" if mesure is not None else "non mesuré")
                            + f" ; dedans {dedans:.1f} °C")
        print(f"  {nom_nuit} (dehors {dehors:.1f} °C, vent {vent:.1f} m/s à 10 m, {v:.2f} à la fenêtre)")
        for m in morceaux:
            print(f"    {m}")


def west_au_sol_par_defaut(sortie: Path, calculer: bool) -> None:
    """La West de la partie 7, le seul `[sol]` retiré : le sol à 18 °C, ce que voit l'utilisateur qui ne dit rien."""
    import re

    print("\n2 bis. la West, sol à 18 °C (le défaut, sans [sol]) au lieu de air_amorti")
    texte, n = re.subn(r"\n\[sol\]\nloi = \"air_amorti\"[^\n]*\n", "\n", ec._texte_de_l_etude(em.DOSSIER_DEFAUT / em.EPW_BASE))
    if n != 1:
        raise RuntimeError("la table [sol] de l'étude n'est pas où le script l'attend")
    ec.declarer()
    ec.CONDITIONS.update(ec.conditions_mesurees(em.DOSSIER_DEFAUT))
    ec.RELIRE = not calculer
    e = ec.avec_les_scenarios(ec.lire_l_etude(texte, sortie / "etudes", "west_sol18"), {"sol 18": {}})
    ec.juger(ec.mesures_de(em.DOSSIER_DEFAUT), ec.calculer(e, sortie / "w18"), sortie / "w18", avec_verdict="")


def main(argv) -> int:
    ec.couper_le_reseau()
    arguments = [a for a in argv if not a.startswith("--")]
    if not arguments:
        print(__doc__, file=sys.stderr)
        return 1
    meteo = Path(arguments[0]).resolve()
    sortie = Path(arguments[1]) if len(arguments) > 1 else Path("plancher")
    print("Ce que le cas de Loughborough dit de Rayflect")
    print("\n1. le plancher bas : U contre la température imposée (Rayflect) et U de NF EN ISO 13370 [H]")
    for nom, aire, perimetre, u_r, u_iso, source in cas_par_defaut():
        print(f"  {nom} : B' {aire / (0.5 * perimetre):.2f} m ; Rayflect U {u_r:.2f} (R {1 / u_r:.2f}) ; "
              f"ISO U {u_iso:.2f} (R {1 / u_iso:.2f}) ; rapport {u_r / u_iso:.1f} ; {source}")
    bureau(meteo, sortie, "--sans-calcul" not in argv)
    west_au_sol_par_defaut(sortie, "--sans-calcul" not in argv)
    debits_rayflect(em.DOSSIER_DEFAUT)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

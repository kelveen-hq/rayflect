"""Face au rapport du CSTB : le froid qu'un toit blanc évite, de l'exemple du toit frais au bureau ancien du rapport.

La question et les résultats : exemples/toit_frais/LISEZMOI.md (« Face au rapport du CSTB », « D'où vient l'écart ») et
verification/toit_frais/LISEZMOI.md.

LE RAPPORT : CSTB pour la DHUP, « Étude d'impact des peintures réfléchissantes mises en œuvre en toiture de bâtiments
tertiaires », DEB/R2EB 2024-105, 25/06/2024. Il simule avec COMETH des bâtiments types en zone H2b, absorption du toit
0,6 puis 0,1 (p. 25). Son bureau ancien (tableau 4, p. 31) est celui qui se compare à l'exemple.

LA MÉTHODE, en 2 temps :
  1. Rayflect écrit et calcule 4 études : l'exemple du toit frais (« tel quel » et « toit neuf »), le même avec
     `convection_exterieure = "iso_6946"`, et le bureau ancien du CSTB rebâti, à Bordeaux et à La Rochelle. Ce sont
     ses propres chiffres, ombres chaque jour pour l'exemple.
  2. Le banc reprend le fichier d'EnergyPlus (in.idf) que Rayflect a écrit pour le scénario de référence, et le rejoue
     en changeant une cause à la fois (l'absorption du toit, son U, l'échange de sa face extérieure, les consignes, la
     météo), en cumulant les causes de l'exemple vers les hypothèses du rapport. Chaque cas se joue 2 fois, toit
     d'origine et toit peint ; le froid et le chauffage se lisent par niveau dans la base SQLite d'EnergyPlus, pour
     dire le froid évité par m² de toit du dernier étage, comme le rapport.

POURQUOI REJOUER L'IDF plutôt qu'une étude par cas : l'échange du toit fixé à 25 W/m².K et le froid en occupation seule
avec le seul toit changé ne se règlent pas tous dans une étude ; rejouer le même fichier garantit que rien d'autre ne
bouge entre 2 cas. Le banc calcule les ombres tous les 30 jours (Rayflect : chaque jour pour l'exemple) et retire
l'éclairage naturel, qui ne pèse sur aucun besoin ici (pas d'éclairage dans le modèle) : sur la référence, le froid
évité tombe au kWh près sur celui de Rayflect, le chauffage en plus à 1 % près ; avec les ombres chaque jour, le banc
redonne les chiffres de Rayflect à 1 kWh près (2 543 et 2 706 pour 2 543 et 2 707, mesuré le 13/12/2026).

LA MÉTÉO est demandée par Rayflect lui-même (`rayflect.io.meteo.preparer`, l'année type de PVGIS mise en cache, son
ciel réparé s'il est faux) : le banc rejoue chaque IDF sur le fichier que l'étude a joué.

Usage :
    python verification/toit_frais_cstb.py <dossier de sortie> [--travailleurs 4]

Le dossier de sortie doit avoir un chemin court : EnergyPlus échoue sans le dire au-delà de 260 caractères.
Environ 5 minutes sur le poste d'essai (4 études Rayflect, puis 16 calculs d'une année).
"""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "src"))

from rayflect import cache, etude  # noqa: E402
from rayflect.io import meteo  # noqa: E402

EXEMPLE = RACINE / "exemples" / "toit_frais" / "etude.toml"
BORDEAUX = (44.841, -0.570)             # le lieu de l'exemple
LA_ROCHELLE = (46.160, -1.150)          # [H] une approche de la zone H2b du rapport, dont la météo n'est pas publiée
TOIT = "batiment_1_niveau_1..Face5"      # les noms que Rayflect donne au toit et aux 2 niveaux d'un bâtiment par chiffres
NIVEAUX = ("BATIMENT_0_NIVEAU_0", "BATIMENT_1_NIVEAU_1")
AIRE_EXEMPLE = 360.0                    # 30 × 12 m, le toit du dernier étage de l'exemple
AIRE_CSTB = 770.0                       # [S : rapport, tableau 4, p. 31, « 770 m² de surface au sol »]
HE_CONVENTION = 25.0                    # [H : méthode Th-BCE, §5.17, sur laquelle repose COMETH ; le rapport ne le dit pas]
HE_RAYONNEMENT = 5.0                    # [H] la part de rayonnement de grande longueur d'onde que EnergyPlus compte à part
OCCUPATION = (26.0, 30.0)               # [S : Th-BCE 2020, p. 24, froid à 26 °C en occupation, 30 °C hors occupation]
CHAUFFAGE = (19.0, 16.0)                # [H] 19 °C en occupation, réduit à 16 °C hors occupation


def bureau_du_cstb(latitude: float, longitude: float) -> str:
    """Le bureau ancien du rapport (« années 90 »), rebâti dans Rayflect. Ce que le rapport ne donne pas est marqué [H] ;
    ce qu'il donne et que l'étude ne reprend pas est dit à la fin."""
    return f'''# Bureau ancien du rapport du CSTB DEB/R2EB 2024-105, rebâti dans Rayflect (verification/toit_frais_cstb.py)
usage = "bureau"                    # [S : tableau 4, p. 31]
periode = "1989_2000"               # [H] « bâtiment ancien (années 90) » (tableau 4) ; ses parois sont données plus bas
climatisation = true                # [H] le rapport compte des besoins de froid (fig. 17, p. 45)
ombres_tous_les_n_jours = 30        # [H] comme le banc

[lieu]
latitude = {latitude}
longitude = {longitude}

[batiment]
longueur_m = 38.5                   # [H] 38,5 × 20 m : le rapport donne 770 m² au sol (tableau 4), pas la forme
largeur_m = 20.0
niveaux = 2                         # [S : R+1, tableau 4]
hauteur_d_etage_m = 3.0             # [H]
# [D] 23 % de vitrage en façade [S : tableau 9, p. 38] réparti comme les taux par façade du même tableau (27 % au sud,
# 32 % à l'ouest, 15 % au nord, 35 % à l'est), ramenés à 23 % des 702 m² de façades : 162 m²
vitrage_m2 = {{ S = 57.0, O = 35.0, N = 32.0, E = 38.0 }}

[parois]
u_mur = 0.5                         # [S : tableau 4]
u_toit = 0.5                        # [S : tableau 4]
u_plancher = 0.6                    # [S : tableau 4]
u_vitrage = 3.6                     # [S : tableau 4, Uw]
g_vitrage = 0.5                     # [S : tableau 4, facteur solaire]
absorption_du_toit = 0.6            # [S : p. 25]

[ventilation]
double_flux = true                  # [S : tableau 4]
recuperation = 0.5                  # [S : tableau 4, efficacité de l'échangeur 50 %]

[usage_regle]
chauffage_reduit_c = {CHAUFFAGE[1]}            # [H] le rapport ne donne pas ses consignes

# Non repris du tableau 4 : la perméabilité à l'air (1,7 m3/h.m²), l'inertie (moyenne) ; Rayflect prend ses valeurs
# par défaut de la période.

[[scenario]]
nom = "base"
'''


def exemple_reduit(lignes_en_tete: str = "") -> str:
    """L'exemple du toit frais, réduit à « tel quel » et « toit neuf », des lignes ajoutées en tête."""
    texte = EXEMPLE.read_text(encoding="utf-8")
    texte = texte[:texte.index("# Le même après 3 ans sans entretien")]
    assert texte.count("[[scenario]]") == 2 and texte.count('\nusage = "bureau"') == 1
    return texte.replace('\nusage = "bureau"', "\n" + lignes_en_tete + 'usage = "bureau"', 1)


ETUDES = {
    "ex": (exemple_reduit(), BORDEAUX, "tel_quel"),
    "is": (exemple_reduit('convection_exterieure = "iso_6946"\n'), BORDEAUX, "tel_quel"),
    "bx": (bureau_du_cstb(*BORDEAUX), BORDEAUX, "base"),
    "lr": (bureau_du_cstb(*LA_ROCHELLE), LA_ROCHELLE, "base"),
}


# ---- les causes, une fonction par changement du fichier d'EnergyPlus ----
def _objet(texte: str, classe: str, nom: str):
    m = re.search(r"^%s,\s*\n\s*%s\s*,.*?;[^\n]*\n" % (re.escape(classe), re.escape(nom)), texte, re.S | re.M)
    if not m:
        raise KeyError((classe, nom))
    return m.start(), m.end()


def rapide(texte: str) -> str:
    """Ombres tous les 30 jours, sans éclairage naturel (voir l'en-tête)."""
    texte = texte.replace(" 1,                        !- calculation frequency",
                          " 30,                       !- calculation frequency")
    for classe in ("Daylighting:Controls", "Daylighting:ReferencePoint"):
        texte = re.sub(r"^%s,.*?;[^\n]*\n" % re.escape(classe), "", texte, flags=re.S | re.M)
    return re.sub(r"^Output:Variable,\s*\n \*,[^\n]*\n Daylighting[^\n]*\n[^\n]*\n", "", texte, flags=re.M)


def toit(absorption: float, u: float) -> Callable[[str], str]:
    """L'isolant du toit, que Rayflect pose en couche sans masse sur 15 cm de béton (1,65 W/m.K) : sa résistance
    redonne le U voulu avec 0,17 m².K/W de résistances superficielles ; sa face extérieure porte l'absorption."""
    def changer(texte: str) -> str:
        r = 1.0 / u - 0.17 - 0.15 / 1.65
        a, b = _objet(texte, "Material:NoMass", "isolant_toit")
        isolant = f"Material:NoMass,\n isolant_toit, MediumRough, {r}, 0.9, {absorption}, {absorption};\n"
        return texte[:a] + isolant + texte[b:]
    return changer


def he_toit(he: float = HE_CONVENTION) -> Callable[[str], str]:
    """L'échange de la face extérieure du toit fixé ; EnergyPlus reçoit la seule convection."""
    return lambda texte: texte + f"\nSurfaceProperty:ConvectionCoefficients,\n {TOIT}, Outside, Value, {he - HE_RAYONNEMENT};\n"


def _horaire_d_occupation(texte: str, cible: str, occupe: float, inoccupe: float) -> str:
    """Recopie l'horaire de présence que Rayflect écrit (0 ou 1, heure légale, jours fériés fermés) en consignes."""
    blocs = []
    for m in re.finditer(r"^Schedule:(Year|Week:Daily|Day:Interval),\s*\n\s*presence[ _,].*?;[^\n]*\n", texte, re.S | re.M):
        bloc = m.group(0).replace("presence", cible).replace("Fractional", "Temperature")
        if m.group(1) == "Day:Interval":
            bloc = re.sub(r"^ 1\.0([,;])", lambda k: f" {occupe}{k.group(1)}", bloc, flags=re.M)
            bloc = re.sub(r"^ 0\.0([,;])", lambda k: f" {inoccupe}{k.group(1)}", bloc, flags=re.M)
        blocs.append(bloc)
    assert blocs, "pas d'horaire de présence dans l'IDF"
    return texte + "\n" + "\n".join(blocs)


def froid_en_occupation(texte: str) -> str:
    """Froid à 26 °C en occupation, 30 °C hors occupation. Les fenêtres suivent la même consigne : Rayflect les ferme
    quand il fait plus chaud dehors que la consigne de froid de l'heure (rayflect.aeration)."""
    texte = _horaire_d_occupation(texte, "froidocc", *OCCUPATION)
    avant = " froid,                    !- cooling setpoint schedule"
    assert texte.count(avant) == 2
    texte = texte.replace(avant, " froidocc,                 !- cooling setpoint schedule")
    texte, n = re.subn(r"^(\s*)froid,(\s*!- Maximum Outdoor Temperature Schedule Name)", r"\1froidocc,\2", texte, flags=re.M)
    assert n > 0
    return texte


def chauffage_reduit(texte: str) -> str:
    """Chauffage à 19 °C en occupation, 16 °C hors occupation."""
    texte = _horaire_d_occupation(texte, "chaudocc", *CHAUFFAGE)
    avant = " chauffage,                !- heating setpoint schedule"
    assert texte.count(avant) == 2
    return texte.replace(avant, " chaudocc,                 !- heating setpoint schedule")


# ---- les cas : (nom, étude de base, absorptions, U du toit, causes, aire du toit) ; cumulés comme dans la notice ----
CAS = (
    ("ref", "ex", (0.7, 0.2), 0.70, (), AIRE_EXEMPLE),
    ("he25", "ex", (0.7, 0.2), 0.70, (he_toit(),), AIRE_EXEMPLE),
    ("k1", "ex", (0.6, 0.1), 0.70, (), AIRE_EXEMPLE),
    ("k2", "ex", (0.6, 0.1), 0.50, (), AIRE_EXEMPLE),
    ("k3", "ex", (0.6, 0.1), 0.50, (he_toit(),), AIRE_EXEMPLE),
    ("k4", "ex", (0.6, 0.1), 0.50, (he_toit(), froid_en_occupation, chauffage_reduit), AIRE_EXEMPLE),
    # le bureau du CSTB a déjà son chauffage réduit (bureau_du_cstb) : le froid en occupation et l'échange s'y ajoutent
    ("bx", "bx", (0.6, 0.1), 0.50, (froid_en_occupation, he_toit()), AIRE_CSTB),
    ("lr", "lr", (0.6, 0.1), 0.50, (froid_en_occupation, he_toit()), AIRE_CSTB),
)
LIBELLES = {
    "ref": "l'exemple tel qu'il est calculé",
    "he25": "l'exemple, échange du toit à 25 W/m².K",
    "k1": "absorption 0,6 → 0,1 au lieu de 0,7 → 0,2",
    "k2": "toit à U = 0,5 au lieu de 0,70",
    "k3": "échange du toit à 25 W/m².K",
    "k4": "froid en occupation seule, chauffage réduit à 16 °C",
    "bx": "leur bâtiment entier, à Bordeaux",
    "lr": "le même sur la météo de La Rochelle",
}


def energyplus() -> str:
    from honeybee_energy.config import folders

    if not folders.energyplus_exe:
        raise SystemExit("EnergyPlus est introuvable (docs/INSTALLATION.md)")
    return folders.energyplus_exe


def jouer(dossier: Path, texte: str, epw: Path, exe: str) -> Path:
    """Un calcul d'une année ; repris tel quel s'il a déjà abouti dans ce dossier."""
    fin = dossier / "eplusout.end"
    if fin.exists() and "Successfully" in fin.read_text(errors="replace"):
        return dossier
    dossier.mkdir(parents=True, exist_ok=True)
    (dossier / "in.idf").write_text(texte, encoding="utf-8")
    subprocess.run([exe, "-x", "-w", str(epw), "-d", str(dossier), str(dossier / "in.idf")],
                   capture_output=True, text=True, cwd=str(dossier))
    if not (fin.exists() and "Successfully" in fin.read_text(errors="replace")):
        raise RuntimeError(f"EnergyPlus n'a pas abouti dans {dossier} (chemin trop long ? voir eplusout.err)")
    return dossier


def besoins(dossier: Path) -> Dict[str, float]:
    """Froid et chauffage de l'année par niveau, en kWh."""
    con = sqlite3.connect(str(dossier / "eplusout.sql"))
    rendu = {}
    for cle, variable in (("chaud", "Zone Ideal Loads Supply Air Total Heating Energy"),
                          ("froid", "Zone Ideal Loads Supply Air Sensible Cooling Energy")):
        for i, niveau in enumerate(NIVEAUX):
            heures, total = con.execute(
                "select count(*), sum(v.Value) from ReportData v join ReportDataDictionary d on "
                "d.ReportDataDictionaryIndex = v.ReportDataDictionaryIndex join Time t on t.TimeIndex = v.TimeIndex "
                "join EnvironmentPeriods e on e.EnvironmentPeriodIndex = t.EnvironmentPeriodIndex "
                "where d.Name = ? and e.EnvironmentType = 3 and d.ReportingFrequency = 'Hourly' "
                "and upper(d.KeyValue) like ?", (variable, niveau + "%")).fetchone()
            assert heures == 8760, (dossier, variable, niveau, heures)
            rendu[f"{cle}{i}"] = total / 3.6e6
    con.close()
    return rendu


def calculer_les_etudes(sortie: Path) -> Dict[str, dict]:
    """Les 4 études de Rayflect ; rend {nom : bilan}."""
    def une(nom: str):
        texte, _lieu, _ref = ETUDES[nom]
        dossier = sortie / "e" / nom
        dossier.mkdir(parents=True, exist_ok=True)
        (dossier / "etude.toml").write_text(texte, encoding="utf-8")
        return nom, etude.calculer(etude.lire(dossier / "etude.toml"), dossier / "s", dire=lambda _t: None)

    with ThreadPoolExecutor(max_workers=2) as file:
        return dict(file.map(une, ETUDES))


def calculer_le_banc(sortie: Path, travailleurs: int) -> List[dict]:
    exe = energyplus()
    epw = {nom: meteo.preparer(*lieu, cache.dossier("meteo"))[0] for nom, (_t, lieu, _r) in ETUDES.items()}
    base = {nom: (sortie / "e" / nom / "s" / ref / "in.idf").read_text(encoding="utf-8")
            for nom, (_t, _l, ref) in ETUDES.items()}
    taches = []
    for nom, etu, absorptions, u, causes, _aire in CAS:
        for suffixe, absorption in zip("ab", absorptions):
            texte = rapide(base[etu])
            for cause in (*causes, toit(absorption, u)):
                texte = cause(texte)
            taches.append((sortie / "b" / f"{nom}_{suffixe}", texte, epw[etu], exe))
    with ThreadPoolExecutor(max_workers=travailleurs) as file:
        list(file.map(lambda t: jouer(*t), taches))
    rendus = []
    for nom, _etu, _abs, _u, _causes, aire in CAS:
        a, b = besoins(sortie / "b" / f"{nom}_a"), besoins(sortie / "b" / f"{nom}_b")
        rendus.append({
            "nom": nom, "aire_m2": aire,
            "froid_kwh": a["froid0"] + a["froid1"], "froid_evite_kwh": a["froid0"] + a["froid1"] - b["froid0"] - b["froid1"],
            "froid_etage_kwh": a["froid1"], "froid_evite_etage_kwh": a["froid1"] - b["froid1"],
            "chauffage_kwh": a["chaud0"] + a["chaud1"],
            "chauffage_en_plus_kwh": b["chaud0"] + b["chaud1"] - a["chaud0"] - a["chaud1"]})
    return rendus


def presenter(bilans: Dict[str, dict], rendus: Sequence[dict]) -> str:
    lignes = ["Rayflect, études entières (besoins du bâtiment, kWh par an) :"]
    for nom in ("ex", "is"):
        fr, ch = bilans[nom]["froid_kwh"], bilans[nom]["chauffage_kwh"]
        evite = fr["tel quel"] - fr["toit neuf"]
        lignes.append(f"  {nom} : froid évité {evite:.0f} ({100 * evite / fr['tel quel']:.1f} % du froid du bâtiment), "
                      f"chauffage en plus {ch['toit neuf'] - ch['tel quel']:.0f}")
    lignes += ["", "Banc, froid évité et chauffage en plus par m² de toit du dernier étage (kWh/m² par an) :",
               f"  {'cas':<6}{'froid évité':>12}{'froid étage':>12}{'part étage':>11}{'chauffage en plus':>19}"
               f"{'kWh bâtiment':>14}   ce qui change"]
    for r in rendus:
        a = r["aire_m2"]
        lignes.append(f"  {r['nom']:<6}{r['froid_evite_kwh'] / a:12.2f}{r['froid_etage_kwh'] / a:12.1f}"
                      f"{100 * r['froid_evite_etage_kwh'] / r['froid_etage_kwh']:10.0f} %"
                      f"{r['chauffage_en_plus_kwh'] / a:19.2f}{r['froid_evite_kwh']:14.0f}   {LIBELLES[r['nom']]}")
    lignes.append("  le rapport : environ 1,6 kWh/m² de froid évité, 1,2 de chauffage en plus (fig. 17 et 19, p. 45-46)")
    return "\n".join(lignes)


def main(argv: Optional[Sequence[str]] = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    analyseur = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    analyseur.add_argument("sortie", help="dossier de sortie, hors du dépôt, au chemin court")
    analyseur.add_argument("--travailleurs", type=int, default=4, help="calculs d'EnergyPlus en même temps")
    arguments = analyseur.parse_args(argv)
    sortie = Path(arguments.sortie).resolve()
    if RACINE in sortie.parents or sortie == RACINE:
        raise SystemExit("le dossier de sortie doit être hors du dépôt")
    bilans = calculer_les_etudes(sortie)
    rendus = calculer_le_banc(sortie, arguments.travailleurs)
    texte = presenter(bilans, rendus)
    (sortie / "toit_frais_cstb.json").write_text(json.dumps(rendus, indent=1, ensure_ascii=False), encoding="utf-8")
    (sortie / "toit_frais_cstb.txt").write_text(texte + "\n", encoding="utf-8")
    print(texte)
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Les maisons jumelles de Holzkirchen, les 3 contrôles sur les données seules, avant tout calcul EnergyPlus.

Le plan du cas est `verification/maisons_jumelles/LISEZMOI.md` ; ce script en joue la partie 5, sur la maison N2,
et rien d'autre : ni modèle Honeybee, ni EnergyPlus.

LA SOURCE [S : M. Kersken et P. Strachan, « Twin House Experiment IEA EBC Annex 71, Validation of Building Energy
Simulation Tools, Specifications and dataset », Fraunhofer IBP, version 1.0 du 27/04/2020, dépôt Fordatis
fordatis.fraunhofer.de/handle/fordatis/161.2, licence CC BY-SA 4.0] : la spécification (« spéc. » ci-dessous),
les mesures de l'expérience principale et les documents annexes (plans cotés, classeur des parois, ponts
thermiques, résumé du coheating). LES DONNÉES NE SONT PAS DANS LE DÉPÔT (partage à l'identique) : elles se rangent
dans `verification/meteo/holzkirchen_annexe71/`, ou le dossier se donne en argument.

CE QU'ON COMPARE :
  1. le calage de l'heure : le centre de gravité du rayonnement global des jours clairs contre le midi solaire de
     pvlib, aux pas de 10 et de 60 minutes. Un horodatage de fin d'heure le place 30 minutes (5 au pas de 10) après
     le midi ; le reste est l'erreur d'horloge, qui doit tenir dans 15 minutes [H : plan, partie 5] ;
  2. le soleil sur les façades : le global et le diffus horizontaux mesurés, transposés vers les 4 façades
     verticales, contre les 4 pyranomètres verticaux de la station, en cumul par phase. La transposition est celle
     qu'EnergyPlus applique au calcul de Rayflect : direct normal tiré du global et du diffus par la hauteur du
     soleil, ciel anisotrope de Perez (1990) [S : EnergyPlus Engineering Reference, « Sky Radiance Model »], sol
     isotrope d'albédo 0,23 [S : spéc. §3.17]. Ici par pvlib (`model="perez"`, coefficients de 1990). Attendu :
     ±10 % au sud [H : plan] ;
  3. le coefficient de déperdition statique de la description : U × aires, ψ × longueurs, χ des poteaux et
     infiltration, contre les 107 W/K mesurés par le coheating [S : spéc. §3.2.3], à ±10 % [H : plan]. Les aires
     et les longueurs viennent des plans cotés, en dimensions extérieures, comme les ψ « external » des tableaux 6
     à 11. Ce qui part vers la cave est multiplié par le facteur b = (Ti - Tcave) / (Ti - Te), mesuré pendant la
     chauffe constante [D], parce que la régression du coheating rapporte la puissance à Ti - Te.

CE QUI DIFFÈRE OU MANQUE (voir aussi la liste « à demander » que le script imprime) :
  - l'orientation des façades et des pyranomètres est prise plein nord, est, sud, ouest [H : flèche du plan] ;
  - la neige change l'albédo, que le contrôle 2 garde à 0,23 : le script dit les heures de neige et donne, en
    diagnostic seulement, la transposition avec l'albédo mesuré devant le séjour (canal `n2_downwards_SW_rad`) ;
  - les combles sont chauffés pendant le coheating (trappe ouverte) : le plancher des combles et ses ponts
    (TM-08, TM-10, TM-12, TM-23) ne sont pas des déperditions et sortent du compte [D] ;
  - le caisson des volets, la hauteur de l'allège du séjour et les ψ de la porte d'entrée et du châssis de toit
    ne sont pas donnés : hypothèses marquées [H] ou valeur nulle, listées « à demander ».

LE RÉSULTAT (12/12/2026, données de l'expérience principale, pvlib 0.16.1) :
  1. L'HEURE TIENT. Horodatage en FIN de période, aux 2 pas : 18 jours clairs, centre de gravité du global +29,2 min
     après le midi solaire au pas horaire (+4,1 au pas de 10 min), soit une erreur d'horloge de −0,8 min. Le global
     horaire à t est bien la moyenne des 10 min de ]t − 1 h, t] (écart moyen 0,4 W/m2).
  2. LE SUD TIENT EN PHASES 1 ET 2, PAS EN PHASE 3 : calculé / mesuré 0,98 (chauffe constante), 0,94 (occupants 1),
     0,89 (occupants 2). Nord 0,77 / 0,73 / 0,65, est 0,91 / 0,84 / 0,87, ouest 0,81 / 0,77 / 0,74 : le calcul
     MANQUE du soleil, surtout sur les façades qui vivent du diffus et du sol. La neige couvre le sol 52 à 100 % des
     heures (jusqu'à 731 mm) et l'albédo mesuré devant le séjour vaut 0,53 à 0,72, pas 0,23 : avec cet albédo
     mesuré (diagnostic, pas un réglage), les rapports passent à 0,90 à 1,15. La neige est la première cause.
  3. LE COEFFICIENT DE DÉPERDITION TIENT : 107,9 W/K contre 107 mesurés (1,01), dont toit 26,5, murs 37,9,
     fenêtres 28,2, infiltration 7,0, plancher 3,5 (b = 0,11 : la cave est restée entre 17 et 20 °C), ponts 3,0,
     porte 1,9. Avec les U du classeur des parois au lieu de la spécification : 105,9 W/K.

Usage :
    python verification/maisons_jumelles.py [dossier holzkirchen_annexe71]
"""

from __future__ import annotations

import math
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
DOSSIER_DEFAUT = RACINE / "verification" / "meteo" / "holzkirchen_annexe71"
FORDATIS = "https://fordatis.fraunhofer.de/handle/fordatis/161.2"
MESURES = Path("mesures_principales") / "03_Data_Main_Experiment"
METEO_60 = MESURES / "Weather Data" / "Twin_house_weather_exp1_60min_compensated.xlsx"
METEO_10 = MESURES / "Weather Data" / "Twin_house_weather_exp1_10min_compensated.xlsx"
N2_60 = MESURES / "Experiment1 - open" / "Twin_house_N2_exp1_full1_60min.xlsx"

LATITUDE, LONGITUDE, ALTITUDE_M = 47.874, 11.728, 680.0          # [S : spéc. §3.1]
FUSEAU = "Etc/GMT-1"                                               # UTC+1 toute l'année [S : spéc. §3.1]
FUSEAU_H = 1.0                                                     # le même, en heures
ALBEDO = 0.23                                                      # sur herbe [S : spéc. §3.17]
HTC_MESURE = 107.0                                                 # W/K, N2 [S : spéc. §3.2.3]
HTC_MESURE_JOURNALIER = 111.72                                     # W/K, moyennes journalières [S : résumé du coheating]
TOLERANCE_HTC = 0.10                                               # [H : plan, partie 5]
TOLERANCE_SUD = 0.10                                               # [H : plan, partie 5]
TOLERANCE_HEURE_MIN = 15.0                                         # [H : plan, partie 5]
FRACTION_DIFFUSE_CLAIR = 0.30                                      # jour clair : diffus / global du jour [H]
RHO_CP_AIR = 0.34                                                  # Wh/(m3.K) [H : valeur conventionnelle]

PHASES = (                                                         # [S : plan, partie 2]
    ("chauffe constante", datetime(2018, 12, 7, 18), datetime(2018, 12, 19, 9)),
    ("occupants 1", datetime(2018, 12, 19, 9), datetime(2019, 2, 1, 10, 30)),
    ("occupants 2", datetime(2019, 2, 1, 10, 30), datetime(2019, 3, 1, 0)),
)
FACADES = (("nord", 0.0, "Radiation_North"), ("est", 90.0, "Radiation_East"),
           ("sud", 180.0, "Radiation_South"), ("ouest", 270.0, "Radiation_West"))

# Surfaces des pièces de N2 [S : plans cotés, Plans_TwinHouses.pdf p. 1 et 2], pour la moyenne de Ti.
PIECES_M2 = {"kitchen": 7.44, "doorway": 5.84, "bed": 11.19, "living": 33.65, "corridor": 5.46, "bath": 6.92,
             "dining": 11.19, "stairs": 12.92, "child1": 34.50, "child2": 36.64}

A_DEMANDER = (
    "U et dimensions du caisson de volet roulant (tableau 2 : 0,20 m de haut au-dessus de chaque baie) : compté ici "
    "comme le mur qui l'entoure [H]",
    "hauteur de l'allège de la baie du séjour (U 0,25, spéc. tableau 3) : prise à 2,37 - 1,54 = 0,83 m [H]",
    "ψ de pose de la porte d'entrée et de la porte-fenêtre du séjour : pris égaux à ceux des fenêtres du même mur, "
    "sans appui pour la porte d'entrée [H]",
    "ψ de pose du châssis de toit, et son Ug en pente : ψ nul, Ug vertical [H]",
    "nature et isolation de la couche de 9 cm sous la dalle du rez-de-chaussée (coupe) : absente du classeur des "
    "parois et du calcul HEAT2, ignorée ici",
    "volume d'air à prendre pour l'infiltration : 337 m3 au §3.2.1, 364,15 m3 au tableau 12",
    "ligne d'enveloppe du toit à l'égout (la cote de 3,565 m va au faîte extérieur, couverture comprise) : hauteur "
    "d'égout tirée de cette cote [D], incertaine d'environ 0,1 m",
    "quel ψ d'égout vaut pour N2 : TM-04 « combined » (-0,015) ou TM-05 « isolated » (0,070) ; TM-04 retenu [H]",
)


# --------------------------------------------------------------------------------------------------------------
# Lecture des classeurs, par la bibliothèque standard (openpyxl n'est pas une dépendance du dépôt)
# --------------------------------------------------------------------------------------------------------------
_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


def _colonne(reference: str) -> str:
    return re.match(r"[A-Z]+", reference).group()


def lire_xlsx(chemin, feuille: str | None = None) -> list:
    """Les lignes de la feuille (la première par défaut), chacune un dict {lettre de colonne: texte}."""
    with zipfile.ZipFile(chemin) as z:
        partages = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iter(f"{_NS}si"):
                partages.append("".join(t.text or "" for t in si.iter(f"{_NS}t")))
        cibles = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
        feuilles = [(s.get("name"), cibles[s.get(_REL)]) for s in ET.fromstring(z.read("xl/workbook.xml")).iter(f"{_NS}sheet")]
        nom, cible = next((f for f in feuilles if feuille in (None, f[0])), (None, None))
        if cible is None:
            raise KeyError(f"pas de feuille « {feuille} » dans {chemin}")
        cible = cible.lstrip("/")
        cible = cible if cible.startswith("xl/") else "xl/" + cible
        lignes = []
        with z.open(cible) as flux:
            for _, element in ET.iterparse(flux):
                if element.tag != f"{_NS}row":
                    continue
                ligne = {}
                for c in element.iter(f"{_NS}c"):
                    v, genre = c.find(f"{_NS}v"), c.get("t")
                    if genre == "inlineStr":
                        ligne[_colonne(c.get("r"))] = "".join(t.text or "" for t in c.iter(f"{_NS}t"))
                    elif v is not None:
                        ligne[_colonne(c.get("r"))] = partages[int(v.text)] if genre == "s" else v.text
                lignes.append(ligne)
                element.clear()
    return lignes


def date_excel(numero) -> datetime:
    """Un numéro de série Excel (système de 1900) en date, arrondie à la minute."""
    return datetime(1899, 12, 30) + timedelta(minutes=round(float(numero) * 1440.0))


def _nombre(texte):
    if texte is None or str(texte).strip().upper() in ("NA", "NAN", ""):
        return None
    return float(texte)


def tableau(chemin, colonnes) -> dict:
    """{"DATE": [datetime], nom: [float ou None]} : la 1re ligne donne les noms, la colonne DATE les dates."""
    lignes = lire_xlsx(chemin)
    entete = {nom: lettre for lettre, nom in lignes[0].items()}
    manquantes = [n for n in ("DATE", *colonnes) if n not in entete]
    if manquantes:
        raise KeyError(f"{Path(chemin).name} : colonnes absentes {manquantes}")
    rendu = {"DATE": [], **{n: [] for n in colonnes}}
    for ligne in lignes[1:]:
        if entete["DATE"] not in ligne:
            continue
        rendu["DATE"].append(date_excel(ligne[entete["DATE"]]))
        for n in colonnes:
            rendu[n].append(_nombre(ligne.get(entete[n])))
    return rendu


def phase_de(instant: datetime):
    """La phase de l'heure (ou des 10 minutes) qui FINIT à `instant` : début < instant <= fin."""
    for nom, debut, fin in PHASES:
        if debut < instant <= fin:
            return nom
    return None


# --------------------------------------------------------------------------------------------------------------
# 1. Le calage de l'heure
# --------------------------------------------------------------------------------------------------------------
def calage_heure(meteo: dict, pas_min: float) -> dict:
    """Décalage médian (minutes) entre le centre de gravité du global des jours clairs et le midi solaire
    (`rayflect.io.meteo_mesuree.calage_de_l_heure`), un jour clair à FRACTION_DIFFUSE_CLAIR de diffus au plus."""
    from rayflect.io import meteo_mesuree

    return meteo_mesuree.calage_de_l_heure(meteo["DATE"], meteo["Radiation_Global"], meteo["Radiation_Diffuse"],
                                           LATITUDE, LONGITUDE, FUSEAU_H, pas_min, FRACTION_DIFFUSE_CLAIR)


def coherence_10_60(meteo10: dict, meteo60: dict) -> float:
    """Écart moyen absolu (W/m2) entre le global horaire à t et la moyenne des 6 valeurs de 10 min de ]t-1 h, t]."""
    dix = dict(zip(meteo10["DATE"], meteo10["Radiation_Global"]))
    ecarts = []
    for t, g in zip(meteo60["DATE"], meteo60["Radiation_Global"]):
        six = [dix.get(t - timedelta(minutes=10 * k)) for k in range(6)]
        if g is None or None in six:
            continue
        ecarts.append(abs(g - sum(six) / 6.0))
    return sum(ecarts) / len(ecarts) if ecarts else float("nan")


# --------------------------------------------------------------------------------------------------------------
# 2. Le soleil sur les façades
# --------------------------------------------------------------------------------------------------------------
def direct_normal(dates, ghi, dhi, pression_hpa, decalage_min=30.0) -> dict:
    """Le direct normal tiré du global et du diffus horizontaux, pour des moyennes horaires finissant à `dates`.

    Le soleil est pris au milieu de l'heure (`decalage_min` avant l'horodatage, d'après le contrôle 1). Le direct
    normal est (global - diffus) / cos(zénith) [S : plan, partie 4] : la règle de `rayflect.io.meteo_mesuree.direct_normal`,
    celle du fichier météo du calcul, appliquée au lieu de N2. Rend les tableaux numpy "dni", "ghi", "dhi" (le diffus
    corrigé), "extra" et la position du soleil "soleil".
    """
    from rayflect.io import meteo_mesuree

    return meteo_mesuree.direct_normal(dates, ghi, dhi, pression_hpa, LATITUDE, LONGITUDE, ALTITUDE_M, FUSEAU_H,
                                       decalage_min)


def transposition(dates, ghi, dhi, pression_hpa, albedo, decalage_min=30.0, modele="perez"):
    """Le rayonnement reçu par les 4 façades verticales, W/m2, pour des moyennes horaires finissant à `dates`.

    Le direct normal et le diffus viennent de `direct_normal`, la règle qu'applique aussi le fichier météo du calcul.
    """
    import numpy as np
    import pvlib

    tire = direct_normal(dates, ghi, dhi, pression_hpa, decalage_min)
    soleil, dni, g, d, extra = tire["soleil"], tire["dni"], tire["ghi"], tire["dhi"], tire["extra"]
    masse = pvlib.atmosphere.get_relative_airmass(soleil["apparent_zenith"]).to_numpy()
    if np.ndim(albedo) == 0:
        albedo = np.full(len(g), float(albedo))
    rendu = {}
    for nom, azimut, _ in FACADES:
        total = pvlib.irradiance.get_total_irradiance(
            90.0, azimut, soleil["apparent_zenith"].to_numpy(), soleil["azimuth"].to_numpy(), dni, g, d,
            dni_extra=extra, airmass=np.nan_to_num(masse, nan=40.0), albedo=albedo, model=modele)
        rendu[nom] = np.nan_to_num(np.asarray(total["poa_global"], dtype=float), nan=0.0)
        rendu[nom + "_sol"] = np.nan_to_num(np.asarray(total["poa_ground_diffuse"], dtype=float), nan=0.0)
    return rendu


def soleil_facades(meteo: dict, albedo_mesure: dict | None, decalage_min: float) -> dict:
    """Cumuls par phase (kWh/m2) : mesuré, Perez albédo 0,23, isotrope, Perez albédo mesuré ; neige."""
    colonnes = ["Radiation_Global", "Radiation_Diffuse", "Pressure_Atmosphere"] + [c for _, _, c in FACADES]
    garde = [i for i, t in enumerate(meteo["DATE"])
             if phase_de(t) and all(meteo[c][i] is not None for c in colonnes)]
    dates = [meteo["DATE"][i] for i in garde]
    ghi = [meteo["Radiation_Global"][i] for i in garde]
    dhi = [meteo["Radiation_Diffuse"][i] for i in garde]
    pression = [meteo["Pressure_Atmosphere"][i] for i in garde]
    perez = transposition(dates, ghi, dhi, pression, ALBEDO, decalage_min, "perez")
    iso = transposition(dates, ghi, dhi, pression, ALBEDO, decalage_min, "isotropic")
    if albedo_mesure:
        alb = [albedo_mesure.get(t, ALBEDO) for t in dates]
        perez_alb = transposition(dates, ghi, dhi, pression, alb, decalage_min, "perez")
    else:
        perez_alb = None
    rendu = {}
    for nom_phase, _, _ in PHASES:
        lignes = [k for k, t in enumerate(dates) if phase_de(t) == nom_phase]
        neige = [meteo["SnowHight"][garde[k]] for k in lignes if meteo["SnowHight"][garde[k]] is not None]
        phase = {"heures": len(lignes), "heures_neige": sum(1 for s in neige if s > 0),
                 "neige_max_mm": max(neige) if neige else None, "global": sum(ghi[k] for k in lignes) / 1000.0}
        for nom, _, colonne in FACADES:
            mesure = sum(max(meteo[colonne][garde[k]], 0.0) for k in lignes) / 1000.0
            calcule = sum(perez[nom][k] for k in lignes) / 1000.0
            phase[nom] = {
                "mesure": mesure, "perez": calcule, "rapport": calcule / mesure if mesure else float("nan"),
                "isotrope": sum(iso[nom][k] for k in lignes) / 1000.0 / mesure if mesure else float("nan"),
                "part_sol": sum(perez[nom + "_sol"][k] for k in lignes) / 1000.0 / calcule if calcule else float("nan"),
                "albedo_mesure": (sum(perez_alb[nom][k] for k in lignes) / 1000.0 / mesure
                                  if perez_alb is not None and mesure else None)}
        rendu[nom_phase] = phase
    return rendu


def albedo_mesure_n2(n2: dict, meteo: dict) -> tuple:
    """L'albédo horaire devant le séjour de N2 (descendant / global, global > 50 W/m2) et sa moyenne par phase."""
    globale = dict(zip(meteo["DATE"], meteo["Radiation_Global"]))
    horaire, par_phase = {}, {}
    for t, bas in zip(n2["DATE"], n2["n2_downwards_SW_rad"]):
        g = globale.get(t)
        if bas is None or g is None or g <= 50.0:
            continue
        horaire[t] = min(max(bas / g, 0.0), 1.0)
        nom = phase_de(t)
        if nom:
            s = par_phase.setdefault(nom, [0.0, 0.0])
            s[0] += max(bas, 0.0)
            s[1] += g
    return horaire, {nom: s[0] / s[1] for nom, s in par_phase.items() if s[1] > 0}


# --------------------------------------------------------------------------------------------------------------
# 3. Le coefficient de déperdition de la description
# --------------------------------------------------------------------------------------------------------------
# Dimensions extérieures [S : Plans_TwinHouses.pdf, cotes ; p. 3 pour la coupe]
L_NORD_SUD_FACADE = 10.242          # longueur des façades nord et sud (cote d'ensemble est-ouest) [S : plans p. 1]
L_EST_OUEST_FACADE = 10.296         # longueur des façades est et ouest [S : plans p. 1]
H_RDC = 0.22 + 2.96                 # dessous de la dalle du rez-de-chaussée au dessus du plancher des combles [S : coupe]
PENTE = math.radians(30.0)          # [S : coupe]
H_FAITE = 3.565                     # dessus du plancher des combles au faîte extérieur [S : coupe]
H_EGOUT = H_FAITE - L_EST_OUEST_FACADE / 2.0 * math.tan(PENTE)    # au nu extérieur des murs nord et sud [D]
H_PIGNON = L_EST_OUEST_FACADE / 2.0 * math.tan(PENTE)             # triangle des pignons est et ouest [D]
RAMPANT = L_EST_OUEST_FACADE / 2.0 / math.cos(PENTE)              # longueur d'un rampant [D]
H_ALLEGE = 2.37 - 1.54              # allège de la baie du séjour, têtes de baie alignées [H]
VOLUME_AIR = 337.0                  # m3 [S : spéc. §3.2.1] (364,15 au tableau 12)
N_INFILTRATION = 0.061              # 1/h, 7 % de n50 = 0,87 [S : spéc. §3.2.1, tableau 1]

UG, UF, PSI_G = 1.1, 1.0, 0.05      # [S : spéc. §3.5]
# Types de baies [S : spéc. tableau 2] : largeur, hauteur hors caisson, vitrage m2, bord de vitrage m, cadre m2
BAIES = {1: (1.23, 1.54, 1.29, 4.62, 0.60), 2: (1.11, 2.37, 1.84, 6.04, 0.79), 3: (3.34, 1.54, 4.11, 14.4, 1.03),
         4: (1.20, 1.24, 0.90, 3.8, 0.59), 5: (1.23, 2.44, 2.18, 6.38, 0.82)}
# Baies par façade [S : plans p. 1 et 2, spéc. figure 9] ; le type 4 est le châssis de toit
BAIES_PAR_FACADE = {"nord": [1], "sud": [2, 3, 1], "ouest": [1, 1, 1], "est": [1, 5], "toit": [4]}
PORTE = (1.00, 2.00, 0.94)          # largeur, hauteur [S : plans p. 1], U [S : spéc. tableau 3]
# ψ de pose (jambage, linteau, appui) par isolant [S : spéc. tableau 11, TM-14 à TM-22]
PSI_POSE = {"nord": (0.037, 0.039, 0.034), "sud": (0.037, 0.039, 0.034),
            "ouest": (0.038, 0.040, 0.035), "est": (0.029, 0.032, 0.027)}

# Murs intérieurs du rez-de-chaussée posés sur la dalle, longueurs hors portes de 0,935 m [D : plans p. 1]
MURS_EPAIS = (5.205 - 2 * 0.935) + (9.36 - 0.935)
MURS_MINCES = 2.625 + 2 * (3.885 - 0.935) + (3.31 - 0.935)

# U des parois, W/(m2.K) : la spécification fait foi [S : spéc. tableau 3] ; le classeur des parois, qui en diffère,
# sert de variante [S : 01_Constructions_TwinHouses.xlsx, feuilles « Summary U-Values », « South », « North », « roof »]
U_SPEC = {"nord_rdc": 0.21, "nord_egout": 0.29, "sud_rdc": 0.21, "sud_allege": 0.25, "sud_egout": 0.28, "est": 0.24,
          "ouest": 0.24, "toit": 0.22, "plancher": 0.29}
U_CLASSEUR = {"nord_rdc": 0.2145, "nord_egout": 0.2898, "sud_rdc": 0.2145, "sud_allege": 0.2609, "sud_egout": 0.2898,
              "est": 0.2222, "ouest": 0.2182, "toit": 0.216, "plancher": 0.2945}


def description(u: dict = U_SPEC, volume_air: float = VOLUME_AIR) -> list:
    """Les postes de la description : (groupe, libellé, quantité, unité, valeur, source, vers la cave)."""
    postes = []

    def baie(type_):
        _, _, verre, bord, cadre = BAIES[type_]
        return (verre * UG + cadre * UF + bord * PSI_G)

    aire_baies = {f: sum(BAIES[t][0] * BAIES[t][1] for t in types) for f, types in BAIES_PAR_FACADE.items()}
    for facade, types in BAIES_PAR_FACADE.items():
        for t in types:
            larg, h = BAIES[t][:2]
            postes.append(("fenêtres", f"baie type {t}, {facade}", larg * h, "m2", baie(t) / (larg * h),
                           "[S : spéc. tableau 2 et §3.5, Ug 1,1, Uf 1,0, ψg 0,05]", False))
    postes.append(("porte", "porte d'entrée, nord", PORTE[0] * PORTE[1], "m2", PORTE[2], "[S : plans p. 1 ; tableau 3]",
                   False))

    rdc_nord_sud = L_NORD_SUD_FACADE * H_RDC
    egout = L_NORD_SUD_FACADE * H_EGOUT
    allege = BAIES[3][0] * H_ALLEGE
    pignon = L_EST_OUEST_FACADE * (H_RDC + H_EGOUT) + L_EST_OUEST_FACADE * H_PIGNON / 2.0
    murs = (("nord, rez-de-chaussée", rdc_nord_sud - aire_baies["nord"] - PORTE[0] * PORTE[1], u["nord_rdc"]),
            ("nord, mur d'égout des combles", egout, u["nord_egout"]),
            ("sud, rez-de-chaussée", rdc_nord_sud - aire_baies["sud"] - allege, u["sud_rdc"]),
            ("sud, allège de la baie du séjour [H : hauteur]", allege, u["sud_allege"]),
            ("sud, mur d'égout des combles", egout, u["sud_egout"]),
            ("est, pignon", pignon - aire_baies["est"], u["est"]),
            ("ouest, pignon", pignon - aire_baies["ouest"], u["ouest"]))
    for libelle, aire, u_mur in murs:
        postes.append(("murs", libelle, aire, "m2", u_mur, "[S : U spéc. tableau 3 ; aire D : cotes des plans et de la coupe]",
                       False))
    toit = L_NORD_SUD_FACADE * L_EST_OUEST_FACADE / math.cos(PENTE) - aire_baies["toit"]
    postes.append(("toit", "2 versants à 30°, châssis de toit retiré", toit, "m2", u["toit"],
                   "[S : U spéc. tableau 3 ; aire D : emprise / cos 30°]", False))
    postes.append(("plancher", "plancher sur cave", L_NORD_SUD_FACADE * L_EST_OUEST_FACADE, "m2", u["plancher"],
                   "[S : U spéc. tableau 3 ; aire D : emprise extérieure]", True))

    hauteur_angle = H_RDC + H_EGOUT
    ponts = (
        ("angles est (sud-est, nord-est), 70 mm", 2 * hauteur_angle, -0.095, "tableau 8", False),
        ("angles ouest (sud-ouest, nord-ouest), 120 mm", 2 * hauteur_angle, -0.110, "tableau 8", False),
        ("mur-plancher est, vers dehors", L_EST_OUEST_FACADE, -0.064, "tableau 10, io", False),
        ("mur-plancher nord, sud, ouest, vers dehors", 2 * L_NORD_SUD_FACADE + L_EST_OUEST_FACADE, -0.059,
         "tableau 10, io", False),
        ("mur-plancher est, vers la cave", L_EST_OUEST_FACADE, 0.045, "tableau 10, ib", True),
        ("mur-plancher nord, sud, ouest, vers la cave", 2 * L_NORD_SUD_FACADE + L_EST_OUEST_FACADE, 0.044,
         "tableau 10, ib", True),
        ("mur-plafond pignon est, vers dehors", L_EST_OUEST_FACADE, 0.121, "tableau 7, io ; côté combles nul [H]", False),
        ("mur-plafond pignon ouest, vers dehors", L_EST_OUEST_FACADE, 0.115, "tableau 7, io ; côté combles nul [H]", False),
        ("mur-plafond des murs d'égout (TM-06)", 2 * L_NORD_SUD_FACADE, 0.022, "tableau 11", False),
        ("égout (TM-04)", 2 * L_NORD_SUD_FACADE, -0.015, "tableau 11 [H : TM-04 plutôt que TM-05]", False),
        ("rive ouest, laine minérale (TM-02)", 2 * RAMPANT, 0.043, "tableau 11", False),
        ("rive est, polyuréthane (TM-03)", 2 * RAMPANT, 0.051, "tableau 11", False),
        ("faîtage (TM-01)", L_NORD_SUD_FACADE, -0.009, "tableau 11", False),
        ("murs intérieurs épais sur dalle (TM-13)", MURS_EPAIS, 0.331, "tableau 11 ; longueur D : plans p. 1", True),
        ("murs intérieurs minces sur dalle (TM-11)", MURS_MINCES, 0.239, "tableau 11 ; longueur D : plans p. 1", True),
    )
    for libelle, longueur, psi, source, cave in ponts:
        postes.append(("ponts linéiques", libelle, longueur, "m", psi, f"[S : spéc. {source}]", cave))
    for facade, types in BAIES_PAR_FACADE.items():
        if facade == "toit":
            continue
        jambage, linteau, appui = PSI_POSE[facade]
        for t in types:
            larg, h = BAIES[t][:2]
            postes.append(("ponts linéiques", f"pose baie type {t}, {facade}", 1.0, "baie",
                           2 * h * jambage + larg * (linteau + appui), "[S : spéc. tableau 11, TM-14 à TM-22]", False))
    jambage, linteau, _ = PSI_POSE["nord"]
    postes.append(("ponts linéiques", "pose porte d'entrée [H : ψ des fenêtres du mur nord, sans appui]", 1.0, "porte",
                   2 * PORTE[1] * jambage + PORTE[0] * linteau, "[H]", False))
    postes.append(("ponts ponctuels", "poteaux sur dalle (TM-07)", 4, "poteaux", 0.656,
                   "[S : spéc. tableau 11 ; 4 poteaux, §3.3]", True))
    postes.append(("infiltration", f"{N_INFILTRATION} 1/h × {volume_air:.0f} m3 × {RHO_CP_AIR}", N_INFILTRATION * volume_air,
                   "m3/h", RHO_CP_AIR, "[S : spéc. §3.2.1 ; ρc H]", False))
    return postes


def coefficient_deperdition(postes: list, b_cave: float) -> dict:
    """{"total": W/K, "groupes": {groupe: W/K}, "postes": [(groupe, libellé, W/K)]}, la cave pondérée par b."""
    detail = [(g, libelle, q * v * (b_cave if cave else 1.0)) for g, libelle, q, _, v, _, cave in postes]
    groupes = {}
    for g, _, w in detail:
        groupes[g] = groupes.get(g, 0.0) + w
    return {"total": sum(w for _, _, w in detail), "groupes": groupes, "postes": detail}


def facteur_cave(n2: dict, meteo: dict, nom_phase: str = "chauffe constante", jours_ecartes: int = 3) -> dict:
    """b = Σ(Ti - Tcave) / Σ(Ti - Te) sur la phase, ses 3 premiers jours écartés [H : comme le plan, partie 6]."""
    debut = next(d for n, d, _ in PHASES if n == nom_phase) + timedelta(days=jours_ecartes)
    exterieur = dict(zip(meteo["DATE"], meteo["AmbientAirTemperature"]))
    num = den = 0.0
    sommes = {"ti": 0.0, "cave": 0.0, "te": 0.0, "n": 0}
    caves_jour = []
    for i, t in enumerate(n2["DATE"]):
        if phase_de(t) != nom_phase or t <= debut:
            continue
        ti = [n2[f"n2_aroom_{p}_110_AT"][i] for p in PIECES_M2]
        caves = [n2[c][i] for c in ("n2_cellar_285_AT", "n2_cellar_285_AT2") if n2[c][i] is not None]
        te = exterieur.get(t)
        if None in ti or not caves or te is None:
            continue
        ti_moy = sum(v * a for v, a in zip(ti, PIECES_M2.values())) / sum(PIECES_M2.values())
        cave = sum(caves) / len(caves)
        num += ti_moy - cave
        den += ti_moy - te
        sommes["ti"] += ti_moy
        sommes["cave"] += cave
        sommes["te"] += te
        sommes["n"] += 1
        caves_jour.append(cave)
    n = sommes["n"]
    return {"b": num / den, "heures": n, "ti": sommes["ti"] / n, "cave": sommes["cave"] / n, "te": sommes["te"] / n,
            "cave_min": min(caves_jour), "cave_max": max(caves_jour)}


# --------------------------------------------------------------------------------------------------------------
def _verifier_donnees(dossier: Path) -> None:
    manquants = [p for p in (METEO_60, METEO_10, N2_60) if not (dossier / p).exists()]
    if manquants:
        sys.exit(f"Données absentes dans {dossier} :\n  " + "\n  ".join(str(p) for p in manquants) +
                 f"\nElles se téléchargent depuis le dépôt Fordatis {FORDATIS} (03_Data_Main_Experiment.zip), à "
                 "décompresser dans mesures_principales/, et se donnent en argument si elles sont ailleurs.")


def main(argv: list) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    dossier = Path(argv[1]) if len(argv) > 1 else DOSSIER_DEFAUT
    _verifier_donnees(dossier)
    colonnes_meteo = ["AmbientAirTemperature", "Pressure_Atmosphere", "Radiation_Global", "Radiation_Diffuse",
                      "SnowHight"] + [c for _, _, c in FACADES]
    meteo60 = tableau(dossier / METEO_60, colonnes_meteo)
    meteo10 = tableau(dossier / METEO_10, ["Radiation_Global", "Radiation_Diffuse"])
    colonnes_n2 = [f"n2_aroom_{p}_110_AT" for p in PIECES_M2] + ["n2_cellar_285_AT", "n2_cellar_285_AT2",
                                                                "n2_downwards_SW_rad"]
    n2 = tableau(dossier / N2_60, colonnes_n2)

    print("1. CALAGE DE L'HEURE (centre de gravité du global des jours clairs moins le midi solaire de pvlib)")
    decalage_fin = None
    for meteo, pas in ((meteo10, 10.0), (meteo60, 60.0)):
        r = calage_heure(meteo, pas)
        if r["decalage_min"] is None:
            print(f"   pas de {pas:.0f} min : aucun jour clair (diffus / global <= {FRACTION_DIFFUSE_CLAIR})")
            continue
        horloge = r["decalage_min"] - pas / 2.0
        print(f"   pas de {pas:.0f} min : {len(r['jours'])} jours clairs, décalage médian {r['decalage_min']:+.1f} min "
              f"(de {r['min']:+.1f} à {r['max']:+.1f}) ; attendu +{pas / 2:.0f} si fin de période, "
              f"-{pas / 2:.0f} si début ; erreur d'horloge en fin de période {horloge:+.1f} min "
              f"-> {'tient' if abs(horloge) <= TOLERANCE_HEURE_MIN else 'NE TIENT PAS'} (±{TOLERANCE_HEURE_MIN:.0f})")
        if pas == 60.0:
            decalage_fin = r["decalage_min"]
            print(f"   jours retenus : {', '.join(j.strftime('%d/%m') for j in r['jours'])}")
    print(f"   le global horaire à t contre la moyenne des 10 min de ]t - 1 h, t] : écart moyen "
          f"{coherence_10_60(meteo10, meteo60):.2f} W/m2")
    fin_de_periode = decalage_fin is not None and abs(decalage_fin - 30.0) < abs(decalage_fin + 30.0)
    print(f"   -> horodatage en {'FIN' if fin_de_periode else 'DÉBUT'} de période : le soleil se prend "
          f"{'30 min avant' if fin_de_periode else '30 min après'} l'horodatage horaire")

    print("\n2. SOLEIL SUR LES FAÇADES (kWh/m2 par phase ; Perez, albédo 0,23 ; direct = (global - diffus) / cos z)")
    horaire, albedo_phase = albedo_mesure_n2(n2, meteo60)
    soleil = soleil_facades(meteo60, horaire, 30.0 if fin_de_periode else -30.0)
    for nom_phase, phase in soleil.items():
        alb = albedo_phase.get(nom_phase)
        print(f"   {nom_phase} : {phase['heures']} h complètes, global {phase['global']:.1f} kWh/m2, neige au sol "
              f"{phase['heures_neige']} h (max {phase['neige_max_mm'] or 0:.0f} mm), albédo mesuré devant le séjour "
              f"{'%.2f' % alb if alb is not None else 'non mesuré'}")
        for nom, _, _ in FACADES:
            f = phase[nom]
            verdict = ""
            if nom == "sud":
                verdict = " -> tient" if abs(f["rapport"] - 1) <= TOLERANCE_SUD else " -> NE TIENT PAS"
            diag = f", Perez albédo mesuré {f['albedo_mesure']:.3f}" if f["albedo_mesure"] is not None else ""
            print(f"     {nom:5s} mesuré {f['mesure']:6.2f}  calculé {f['perez']:6.2f}  rapport {f['rapport']:.3f}"
                  f"{verdict}  (isotrope {f['isotrope']:.3f}, part du sol {100 * f['part_sol']:.0f} %{diag})")

    print("\n3. COEFFICIENT DE DÉPERDITION DE LA DESCRIPTION (dimensions extérieures, combles chauffés)")
    cave = facteur_cave(n2, meteo60)
    print(f"   chauffe constante, 3 premiers jours écartés, {cave['heures']} h : Ti {cave['ti']:.2f} °C, cave "
          f"{cave['cave']:.2f} °C (de {cave['cave_min']:.1f} à {cave['cave_max']:.1f}), dehors {cave['te']:.2f} °C -> "
          f"b = {cave['b']:.3f} [D]")
    postes = description()
    resultat = coefficient_deperdition(postes, cave["b"])
    for g, libelle, q, unite, v, source, vers_cave in postes:
        w = q * v * (cave["b"] if vers_cave else 1.0)
        print(f"     {g:15s} {libelle[:58]:58s} {q:8.2f} {unite:7s} × {v:7.3f}{' × b' if vers_cave else '    '} "
              f"= {w:6.2f} W/K  {source}")
    for g, w in resultat["groupes"].items():
        print(f"   {g:16s} {w:7.2f} W/K")
    total = resultat["total"]
    sans_b = coefficient_deperdition(postes, 1.0)["total"]
    tient = abs(total / HTC_MESURE - 1) <= TOLERANCE_HTC
    print(f"   TOTAL {total:.1f} W/K contre {HTC_MESURE:.0f} mesurés : rapport {total / HTC_MESURE:.3f} -> "
          f"{'tient' if tient else 'NE TIENT PAS'} (±{100 * TOLERANCE_HTC:.0f} %)")
    print(f"   pour mémoire : {total / HTC_MESURE_JOURNALIER:.3f} contre {HTC_MESURE_JOURNALIER} W/K (régression sur "
          f"moyennes journalières du résumé du coheating) ; {sans_b:.1f} W/K si la cave était à la température du dehors")
    classeur = coefficient_deperdition(description(U_CLASSEUR), cave["b"])["total"]
    volume = coefficient_deperdition(description(volume_air=364.15), cave["b"])["total"]
    print(f"   variantes de description, sans verdict : U du classeur des parois {classeur:.1f} W/K ; volume du tableau 12 "
          f"(364,15 m3) {volume:.1f} W/K")

    print("\nÀ DEMANDER (valeurs absentes des sources, remplacées par une hypothèse marquée) :")
    for ligne in A_DEMANDER:
        print(f"   - {ligne}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

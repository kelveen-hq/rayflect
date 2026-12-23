"""Le plancher bas des études de Rayflect face au sol calculé d'EnergyPlus (Foundation:Kiva), et des corrections.

Ce que le banc mesure : sur des bâtiments décrits par leurs chiffres (une maison de plain-pied, une maison de 2 niveaux,
les bureaux de `docs/INSTALLATION.md` §4), 3 périodes et 2 climats, l'écart entre le plancher bas tel que Rayflect le
pose et le même plancher posé sur un sol calculé en 2 dimensions par Kiva : température ressentie du rez-de-chaussée
(été, hiver, degrés-heures au-dessus de 26 °C), besoin de chauffage, besoin de froid, flux par le plancher mois par
mois. Puis les mêmes écarts pour des corrections candidates. Rien n'est changé dans `src/` : chaque variante retouche
le fichier d'EnergyPlus que l'étude a écrit, juste avant le calcul (`rayflect.moteur.lancer` est enveloppé ici).

Les variantes (une étude par variante et par cas : chacune est sa propre référence, voir `etude.calculer`) :
  - r18      : l'ancien défaut, le Upb de la 3CL contre 18 °C toute l'année (sans [sol] jusqu'au 18/12/2026,
               `[sol] loi = "constante"` depuis : le même fichier d'EnergyPlus) ;
  - raa      : le même plancher, sol `air_amorti` (rayflect.exterieur.sol) ;
  - kiva     : la même dalle (mêmes couches) posée sur le sol calculé par Kiva : LA RÉFÉRENCE du banc ;
  - kiva_idd : Kiva avec le sol par défaut d'EnergyPlus (sensibilité au sol) ;
  - ue_air   : le Ue de la 3CL (terre-plein) contre la moyenne mensuelle de l'air du dehors ;
  - ue_aa    : le Ue de la 3CL contre la loi `air_amorti` ;
  - iso      : le U de NF EN ISO 13370 contre une température mensuelle tirée de sa méthode périodique ;
  - ue_iso   : le Ue de la 3CL contre la même température mensuelle (amplitude H_pe / (A Ue)) ;
  - defaut   : l'étude sans [sol], telle que Rayflect la pose depuis le 19/12/2026 (ue_aa écrit par `src/`), sans
               retouche : elle doit rendre les chiffres de ue_aa.
Chaque variante qui change le U garde la construction de Rayflect (isolant sans masse, puis 15 cm de béton) : seule la
résistance de l'isolant change, comme le ferait `[scenario.parois] u_plancher`.

Sources :
  [S1] Méthode 3CL-DPE 2021, annexe 1 de l'arrêté du 31 mars 2021, §3.2.2, tableaux « Si le plancher donne sur
       terre-plein », avant 2001 et à partir de 2001 (p. 18 de la copie lue, hors du dépôt) : Ue selon Upb et 2S/P ;
       2S/P arrondi à l'entier le plus proche, interpolation et extrapolation linéaires entre les valeurs du tableau.
  [S2] EnergyPlus 25.2, Energy+.idd : Foundation:Kiva, Foundation:Kiva:Settings (sol par défaut 1,73 W/m.K,
       1 842 kg/m3, 419 J/kg.K), SurfaceProperty:ExposedFoundationPerimeter.
  [S3] EnergyPlus 25.2, Engineering Reference §3.11 : Kiva en 2 dimensions (largeur A / P exposé), initialisation
       accélérée propre à Kiva (§3.11.7), le haut du mur de rive adiabatique (§3.11.4).
  [H]  NF EN ISO 13370, citée de mémoire (aucun texte de la norme n'est dans le dépôt) : formules de U et de la
       méthode périodique, sol par défaut λ 2,0 W/m.K et ρc 2,0 MJ/m3.K.

Usage (avec PYTHONPATH=src ; dossier de sortie court : EnergyPlus refuse les chemins de plus de 260 caractères) :
    python verification/plancher_bas.py <dossier de sortie> [--sans-calcul] [--refaire] [--cas motif] [--variantes v1,v2]
    python verification/plancher_bas.py <dossier de sortie> --loughborough [--sans-calcul]
Le second rejoue la West de Loughborough (verification/etes_mesures) avec la correction ; ses mesures doivent être dans
verification/meteo/loughborough (dossier ignoré par Git, voir verification/etes_mesures/LISEZMOI.md).
Les météos : les années types PVGIS que Rayflect garde dans son cache (rayflect.cache), lues par leur chemin ; le
réseau est coupé, rien n'est téléchargé. Une météo absente du cache arrête le banc en le disant.
"""

from __future__ import annotations

import csv
import json
import math
import os
import socket
import sqlite3
import sys
import time
import urllib.request
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
if str(RACINE / "src") not in sys.path:
    sys.path.insert(0, str(RACINE / "src"))

CALCULS_A_LA_FOIS = max(1, min(6, (os.cpu_count() or 2) - 2))

# --------------------------------------------------------------------------------------------------------------
# Les cas
# --------------------------------------------------------------------------------------------------------------
CLIMATS = {     # nom : (fichier de l'année type PVGIS dans le cache de Rayflect, latitude, longitude)
    "Bordeaux": ("pvgis53_44.841_-0.570.epw", 44.841, -0.570),
    "Strasbourg": ("pvgis53_48.573_7.752.epw", 48.573, 7.752),
}
PERIODES = ("avant_1948", "1975_1988", "2013_2020")
PERIODES_AVANT_2001 = ("avant_1948", "1975_1988")


@dataclass(frozen=True)
class Batiment:
    usage: str
    longueur_m: float
    largeur_m: float
    niveaux: int
    hauteur_m: float
    vitrage: str                # table TOML des baies, m2 par orientation, pour tout le bâtiment


BATIMENTS = {
    # [H] une maison de plain-pied de 80 m2, 15 m2 de baies (19 % de la surface habitable)
    "plain-pied": Batiment("logement", 10.0, 8.0, 1, 2.5, "{ S = 8.0, N = 3.0, E = 2.0, O = 2.0 }"),
    # [H] la même emprise sur 2 niveaux : le plancher bas pèse 2 fois moins dans le bilan
    "2 niveaux": Batiment("logement", 10.0, 8.0, 2, 2.5, "{ S = 16.0, N = 6.0, E = 4.0, O = 4.0 }"),
    # [S] docs/INSTALLATION.md §4
    "bureaux": Batiment("bureau", 30.0, 12.0, 2, 3.0, "{ S = 60.0, N = 40.0 }"),
}
VARIANTES = ("r18", "raa", "kiva", "kiva_idd", "kiva_ss", "ue_air", "ue_aa", "iso", "ue_iso", "defaut")
REFERENCE = "kiva"
EN_CLAIR = {
    "r18": "ancien défaut : Upb contre 18 °C", "raa": "Upb contre air_amorti", "kiva": "Kiva (référence)",
    "kiva_idd": "Kiva, sol par défaut d'EnergyPlus", "kiva_ss": "Kiva, sol du dehors sans soleil",
    "ue_air": "Ue 3CL contre l'air du mois",
    "ue_aa": "Ue 3CL contre air_amorti", "iso": "U ISO 13370 contre sa loi mensuelle",
    "ue_iso": "Ue 3CL contre la loi mensuelle d'ISO", "defaut": "le défaut du 19/12/2026, sans [sol]"}

# --------------------------------------------------------------------------------------------------------------
# Le sol et les formules
# --------------------------------------------------------------------------------------------------------------
SOL_ISO = (2.0, 2000.0, 1000.0)     # λ W/m.K, ρ kg/m3, c J/kg.K [H : ISO 13370, sol inconnu, λ 2,0, ρc 2,0 MJ/m3.K]
SOL_IDD = (1.73, 1842.0, 419.0)     # [S2] les défauts de Foundation:Kiva:Settings
EPAISSEUR_DU_MUR_M = 0.3            # w d'ISO 13370 [H]
RSI_BAS, RSE = 0.17, 0.04           # [S : NF EN ISO 6946 ; Rayflect, hypotheses.R_SURFACES = 0,17 pour Rsi + Rse]
R_SURFACES_RAYFLECT = 0.17          # [S : rayflect.hypotheses.R_SURFACES]
SECONDES_PAR_AN = 3.15e7            # [H : ISO 13370, période annuelle]
# Le rive de Kiva : un mur de béton de 20 cm sous les murs du rez-de-chaussée, sans débord au-dessus du sol [H] ;
# l'isolant d'une dalle de Rayflect, sans masse, devient une couche à masse quasi nulle de même résistance [H] :
# Kiva maille ses couches.
RIVE = (0.20, 1.65, 2300.0, 1000.0)                 # épaisseur, λ, ρ, c [S : hypotheses.BETON pour le béton ; H]
ISOLANT_KIVA = (0.04, 30.0, 1400.0)                 # λ, ρ, c [H]
# Le sol profond : sans réglage, EnergyPlus le place à la nappe estimée, ici à 1,1 m (avertissement de son journal,
# mesuré le 18/12/2026) ; il est pris à 40 m sans flux, comme le champ lointain, les défauts de longueur du [S2] [H].
CHAMP_LOINTAIN_M, SOL_PROFOND_M = 40.0, 40.0

# [S1] Ue d'un plancher sur terre-plein (W/m2.K) : colonnes de Upb, lignes de 2S/P.
UE_AVANT_2001 = ((3.4, 1.5, 0.85, 0.6, 0.46, 0.37, 0.31), {
    3: (0.7, 0.6, 0.49, 0.39, 0.33, 0.28, 0.25), 4: (0.65, 0.55, 0.45, 0.36, 0.31, 0.26, 0.23),
    5: (0.58, 0.5, 0.42, 0.34, 0.29, 0.25, 0.22), 6: (0.52, 0.45, 0.38, 0.32, 0.27, 0.24, 0.21),
    7: (0.48, 0.42, 0.36, 0.3, 0.26, 0.23, 0.2), 8: (0.45, 0.39, 0.33, 0.28, 0.25, 0.22, 0.2),
    9: (0.39, 0.35, 0.31, 0.27, 0.24, 0.21, 0.19), 10: (0.38, 0.34, 0.3, 0.26, 0.23, 0.2, 0.18),
    12: (0.35, 0.31, 0.27, 0.23, 0.21, 0.19, 0.17), 14: (0.3, 0.27, 0.24, 0.21, 0.19, 0.17, 0.16),
    16: (0.26, 0.24, 0.22, 0.2, 0.18, 0.16, 0.15), 18: (0.25, 0.24, 0.21, 0.18, 0.17, 0.15, 0.14),
    20: (0.23, 0.21, 0.19, 0.17, 0.16, 0.14, 0.13)})
UE_DES_2001 = ((3.4, 1.5, 0.85, 0.59, 0.46), {
    3: (0.78, 0.56, 0.43, 0.35, 0.3), 4: (0.68, 0.51, 0.4, 0.33, 0.28), 5: (0.6, 0.46, 0.38, 0.32, 0.27),
    6: (0.54, 0.43, 0.35, 0.3, 0.26), 7: (0.49, 0.39, 0.33, 0.28, 0.25), 8: (0.45, 0.37, 0.31, 0.27, 0.24),
    9: (0.42, 0.34, 0.29, 0.26, 0.23), 10: (0.39, 0.32, 0.28, 0.24, 0.22), 12: (0.35, 0.29, 0.25, 0.22, 0.2),
    14: (0.31, 0.26, 0.23, 0.2, 0.19), 16: (0.28, 0.24, 0.21, 0.19, 0.17), 18: (0.26, 0.22, 0.2, 0.18, 0.16),
    20: (0.24, 0.21, 0.18, 0.17, 0.15)})


def _droite(x: float, xs, ys) -> float:
    """Interpolation linéaire, et extrapolation par le segment du bout [S1 : « en traçant des droites »]."""
    points = sorted(zip(xs, ys))
    if x <= points[0][0]:
        a, b = points[0], points[1]
    elif x >= points[-1][0]:
        a, b = points[-2], points[-1]
    else:
        a, b = next((p, q) for p, q in zip(points, points[1:]) if p[0] <= x <= q[0])
    return a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0])


def ue_3cl(upb: float, aire_m2: float, perimetre_m: float, avant_2001: bool) -> float:
    """Le Ue de la 3CL pour un terre-plein [S1]. 2S/P est arrondi à l'entier ; hors des lignes du tableau (11, 13...),
    interpolé entre les 2 lignes voisines ; borné à 3 et 20, les bouts du tableau [H]."""
    colonnes, lignes = UE_AVANT_2001 if avant_2001 else UE_DES_2001
    rang = min(20, max(3, int(2.0 * aire_m2 / perimetre_m + 0.5)))
    par_ligne = {n: _droite(upb, colonnes, v) for n, v in lignes.items()}
    rangs = sorted(par_ligne)
    return max(0.05, _droite(rang, rangs, [par_ligne[n] for n in rangs]))


def iso_13370(aire_m2: float, perimetre_m: float, r_dalle: float, sol=SOL_ISO) -> dict:
    """NF EN ISO 13370, terre-plein sans isolant de rive [H : formules citées de mémoire].
    U : B' = A / (P/2), dt = w + λ (Rsi + Rf + Rse) ; si dt < B', U = 2 λ / (π B' + dt) ln(π B' / dt + 1), sinon
    λ / (0,457 B' + dt). Méthode périodique : δ = racine(3,15e7 λ / (π ρ c)), H_pe = 0,37 P λ ln(δ / dt + 1), déphasage
    β = 1,5 - 0,42 ln(δ / (dt + 1)) mois. Rf : la résistance de la dalle seule (couches de Rayflect, sans les
    échanges)."""
    lam, rho, c = sol
    b = aire_m2 / (0.5 * perimetre_m)
    dt = EPAISSEUR_DU_MUR_M + lam * (RSI_BAS + r_dalle + RSE)
    u = (2 * lam / (math.pi * b + dt) * math.log(math.pi * b / dt + 1)) if dt < b else lam / (0.457 * b + dt)
    delta = math.sqrt(SECONDES_PAR_AN * lam / (math.pi * rho * c))
    h_pe = 0.37 * perimetre_m * lam * math.log(delta / dt + 1)
    beta = 1.5 - 0.42 * math.log(delta / (dt + 1))
    return {"b_prime_m": b, "dt_m": dt, "u": u, "delta_m": delta, "h_pe_w_k": h_pe, "beta_mois": beta}


def loi_periodique(air_par_mois, part: float, retard_mois: float):
    """La température mensuelle sous la dalle : moyenne annuelle de l'air, plus `part` fois l'écart de l'air
    `retard_mois` plus tôt (interpolé entre les milieux de mois, l'année bouclée) [D : la méthode périodique d'ISO
    13370 écrite comme une température équivalente derrière le U ; le signe du déphasage est celui d'un retard, H]."""
    annee = sum(a * j for a, j in zip(air_par_mois, JOURS)) / 365.0
    rendu = []
    for m in range(12):
        x = m - retard_mois
        k = math.floor(x)
        f = x - k
        t = (1 - f) * air_par_mois[k % 12] + f * air_par_mois[(k + 1) % 12]
        rendu.append(annee + part * (t - annee))
    return rendu


JOURS = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)


# --------------------------------------------------------------------------------------------------------------
# Le fichier d'EnergyPlus : lecture et retouche
# --------------------------------------------------------------------------------------------------------------
def objets(texte: str):
    """Les objets du fichier : [(début, fin, champs)], commentaires ôtés, `fin` juste après le « ; »."""
    rendu, morceau, debut, i, n = [], [], None, 0, len(texte)
    while i < n:
        ch = texte[i]
        if ch == "!":
            while i < n and texte[i] != "\n":
                i += 1
            continue
        if debut is None:
            if ch.isspace():
                i += 1
                continue
            debut = i
        if ch == ";":
            champs = [c.strip() for c in "".join(morceau).split(",")]
            rendu.append((debut, i + 1, champs))
            morceau, debut = [], None
        else:
            morceau.append(ch)
        i += 1
    return rendu


def remplacer(texte: str, remplacements) -> str:
    """`remplacements` : [(début, fin, nouveau texte)], sans chevauchement."""
    for debut, fin, nouveau in sorted(remplacements, reverse=True):
        texte = texte[:debut] + nouveau + texte[fin:]
    return texte


def _aire_et_cotes(sommets):
    aire = 0.0
    for (x0, y0, _), (x1, y1, _) in zip(sommets, sommets[1:] + sommets[:1]):
        aire += x0 * y1 - x1 * y0
    cotes = [(tuple(round(v, 3) for v in a), tuple(round(v, 3) for v in b))
             for a, b in zip(sommets, sommets[1:] + sommets[:1])]
    return abs(aire) / 2.0, cotes


def lire_le_plancher(texte: str) -> dict:
    """Les planchers posés sur le sol (Ground) : noms, aire, périmètre exposé (côtés non partagés avec un autre
    plancher sur le sol), couches de leur construction et résistance de la dalle sans les échanges."""
    tous = objets(texte)
    materiaux, constructions, planchers = {}, {}, []
    for debut, fin, ch in tous:
        genre = ch[0].lower()
        if genre == "material:nomass":
            materiaux[ch[1]] = ("nomass", float(ch[3]))
        elif genre == "material":
            materiaux[ch[1]] = ("masse", float(ch[3]), float(ch[4]), float(ch[5]), float(ch[6]))
        elif genre == "construction":
            constructions[ch[1]] = ch[2:]
        elif genre == "buildingsurface:detailed" and ch[2].lower() == "floor" and ch[6].lower() == "ground":
            valeurs = [float(v) for v in ch[12:] if v]
            sommets = [tuple(valeurs[k:k + 3]) for k in range(0, len(valeurs), 3)]
            planchers.append({"nom": ch[1], "construction": ch[3], "debut": debut, "fin": fin, "champs": ch,
                              "sommets": sommets})
    if not planchers:
        raise ValueError("aucun plancher sur le sol dans le fichier")
    tous_les_cotes = []
    for p in planchers:
        p["aire"], p["cotes"] = _aire_et_cotes(p["sommets"])
        tous_les_cotes += [frozenset(c) for c in p["cotes"]]
    for p in planchers:
        p["exposes"] = [tous_les_cotes.count(frozenset(c)) == 1 for c in p["cotes"]]
        p["perimetre_expose"] = sum(math.dist(a, b) for (a, b), e in zip(p["cotes"], p["exposes"]) if e)
    noms = {p["construction"] for p in planchers}
    if len(noms) != 1:
        raise ValueError(f"planchers sur le sol de plusieurs constructions : {sorted(noms)}")
    couches = constructions[noms.pop()]
    r_dalle = sum(materiaux[c][1] if materiaux[c][0] == "nomass" else materiaux[c][1] / materiaux[c][2]
                  for c in couches)
    return {"planchers": planchers, "couches": couches, "materiaux": materiaux, "r_dalle": r_dalle,
            "aire": sum(p["aire"] for p in planchers), "perimetre": sum(p["perimetre_expose"] for p in planchers),
            "upb": 1.0 / (r_dalle + R_SURFACES_RAYFLECT), "objets": tous}


def _surface(champs, construction: str, condition: str, objet: str) -> str:
    champs = list(champs)
    champs[3], champs[6], champs[7] = construction, condition, objet
    return ",\n  ".join(champs) + ";"


def _temperatures_du_sol(lu: dict, valeurs) -> list:
    for debut, fin, ch in lu["objets"]:
        if ch[0].lower() == "site:groundtemperature:buildingsurface":
            return [(debut, fin, "Site:GroundTemperature:BuildingSurface,\n  "
                     + ", ".join(f"{t:.2f}" for t in valeurs) + ";")]
    raise ValueError("pas de Site:GroundTemperature:BuildingSurface dans le fichier")


def _sorties(lu: dict) -> str:
    return "".join(f"\nOutput:Variable, {p['nom']}, Surface Inside Face Conduction Heat Transfer Rate per Area, Hourly;"
                   for p in lu["planchers"]) + "\n"


def avec_u(texte: str, lu: dict, u: float, temperatures) -> str:
    """Le plancher bas au U donné (l'isolant sans masse de Rayflect ajusté, le béton gardé) contre les 12 températures
    données."""
    r_masse = sum(lu["materiaux"][c][1] / lu["materiaux"][c][2] for c in lu["couches"]
                  if lu["materiaux"][c][0] == "masse")
    r_isolant = max(0.01, 1.0 / u - R_SURFACES_RAYFLECT - r_masse)
    couches = ["isolant_plancher_banc"] + [c for c in lu["couches"] if lu["materiaux"][c][0] == "masse"]
    ajout = (f"\nMaterial:NoMass, isolant_plancher_banc, MediumRough, {r_isolant:.5f}, 0.9, 0.7, 0.7;"
             f"\nConstruction, plancher_banc, {', '.join(couches)};\n")
    rempl = [(p["debut"], p["fin"], _surface(p["champs"], "plancher_banc", "Ground", "")) for p in lu["planchers"]]
    return remplacer(texte, rempl + _temperatures_du_sol(lu, temperatures)) + ajout + _sorties(lu)


def avec_kiva(texte: str, lu: dict, sol, soleil: float = 0.9) -> str:
    """Le plancher bas sur le sol calculé : la même dalle (l'isolant sans masse devenu une couche à masse quasi nulle
    de même résistance), Foundation:Kiva sans isolant de rive, mur de rive de béton sous les murs, sans hauteur au-dessus
    du sol ni profondeur sous la dalle [H] ; le périmètre exposé côté par côté [S2]."""
    lam_i, rho_i, c_i = ISOLANT_KIVA
    morceaux, couches = [], []
    for c in lu["couches"]:
        m = lu["materiaux"][c]
        if m[0] == "nomass":
            epaisseur = max(0.05, m[1] * lam_i)
            morceaux.append(f"Material, {c}_kiva, MediumRough, {epaisseur:.4f}, {epaisseur / m[1]:.5f}, {rho_i}, {c_i};")
            couches.append(f"{c}_kiva")
        else:
            couches.append(c)
    e, lam_r, rho_r, c_r = RIVE
    lam, rho, c = sol
    morceaux += [
        f"Construction, plancher_kiva, {', '.join(couches)};",
        f"Material, rive_kiva, MediumRough, {e}, {lam_r}, {rho_r}, {c_r};",
        "Construction, rive_kiva, rive_kiva;",
        "Foundation:Kiva, sol_kiva, , , , , , , , , , , , 0.0, 0.0, rive_kiva;",
        f"Foundation:Kiva:Settings, {lam}, {rho}, {c}, {soleil}, 0.9, 0.03, {CHAMP_LOINTAIN_M}, ZeroFlux, "
        f"{SOL_PROFOND_M}, 0.02, 1.5, Hourly;"]
    for p in lu["planchers"]:
        morceaux.append(f"SurfaceProperty:ExposedFoundationPerimeter, {p['nom']}, BySegment, , , "
                        + ", ".join("Yes" if x else "No" for x in p["exposes"]) + ";")
    rempl = [(p["debut"], p["fin"], _surface(p["champs"], "plancher_kiva", "Foundation", "sol_kiva"))
             for p in lu["planchers"]]
    return remplacer(texte, rempl) + "\n" + "\n".join(morceaux) + "\n" + _sorties(lu)


def air_par_mois(chemin_epw) -> list:
    from ladybug.epw import EPW

    from rayflect import exterieur
    return exterieur._moyennes_par_mois(list(EPW(str(chemin_epw)).dry_bulb_temperature.values))


def parametres(lu: dict, periode: str, chemin_epw) -> dict:
    """Ce que chaque variante pose : U et 12 températures, et les grandeurs dont ils viennent."""
    from ladybug.epw import EPW

    from rayflect import exterieur
    air = air_par_mois(chemin_epw)
    amorti = list(exterieur.sol(EPW(str(chemin_epw)), loi="air_amorti").temperatures_c)
    a, p, upb = lu["aire"], lu["perimetre"], lu["upb"]
    iso = iso_13370(a, p, lu["r_dalle"])
    ue = ue_3cl(upb, a, p, periode in PERIODES_AVANT_2001)
    part_iso = min(1.0, iso["h_pe_w_k"] / (a * iso["u"]))
    part_ue = min(1.0, iso["h_pe_w_k"] / (a * ue))
    return {"aire_m2": a, "perimetre_expose_m": p, "deux_s_sur_p": 2 * a / p, "upb": upb, "ue_3cl": ue,
            "iso": iso, "part_iso": part_iso, "part_ue_iso": part_ue, "air_par_mois": air, "air_amorti": amorti,
            "loi_iso": loi_periodique(air, part_iso, iso["beta_mois"]),
            "loi_ue_iso": loi_periodique(air, part_ue, iso["beta_mois"])}


def retoucher(texte: str, variante: str, periode: str, chemin_epw) -> str:
    """Le fichier de la variante, depuis celui que l'étude a écrit (sol à 18 °C par défaut)."""
    lu = lire_le_plancher(texte)
    if variante in ("r18", "defaut"):
        return texte + _sorties(lu)
    if variante in ("kiva", "kiva_idd"):
        return avec_kiva(texte, lu, SOL_ISO if variante == "kiva" else SOL_IDD)
    if variante == "kiva_ss":
        return avec_kiva(texte, lu, SOL_ISO, soleil=0.0)
    q = parametres(lu, periode, chemin_epw)
    u, t = {"raa": (q["upb"], q["air_amorti"]), "ue_air": (q["ue_3cl"], q["air_par_mois"]),
            "ue_aa": (q["ue_3cl"], q["air_amorti"]), "iso": (q["iso"]["u"], q["loi_iso"]),
            "ue_iso": (q["ue_3cl"], q["loi_ue_iso"])}[variante]
    return avec_u(texte, lu, u, t)


# --------------------------------------------------------------------------------------------------------------
# Le calcul
# --------------------------------------------------------------------------------------------------------------
def couper_le_reseau() -> None:
    def refus(*_a, **_k):
        raise OSError("réseau coupé par verification/plancher_bas.py")
    urllib.request.urlopen = refus
    socket.create_connection = refus
    socket.socket.connect = lambda self, *a, **k: refus()


def chemin_meteo(climat: str) -> Path:
    from rayflect import cache
    chemin = cache.dossier("meteo") / CLIMATS[climat][0]
    if not chemin.exists():
        raise SystemExit(f"la météo de {climat} n'est pas dans le cache de Rayflect : {chemin}")
    return chemin


def texte_de_l_etude(batiment: str, periode: str, climat: str, climatise: bool, variante: str) -> str:
    b = BATIMENTS[batiment]
    _, lat, lon = CLIMATS[climat]
    return (f'usage = "{b.usage}"\nperiode = "{periode}"\nombres_tous_les_n_jours = 30\nvoisins = false\n'
            + ("climatisation = true\n" if climatise else "")
            + f'\n[lieu]\nlatitude = {lat}\nlongitude = {lon}\nmeteo = "{chemin_meteo(climat).as_posix()}"\n'
            f"\n[batiment]\nlongueur_m = {b.longueur_m}\nlargeur_m = {b.largeur_m}\nniveaux = {b.niveaux}\n"
            f"hauteur_d_etage_m = {b.hauteur_m}\nvitrage_m2 = {b.vitrage}\n"
            # Toutes les variantes retouchent le fichier de l'ancien défaut (Upb contre 18 °C), que [sol] constante rend
            # tel quel depuis le 19/12/2026 ; « defaut » est l'étude sans [sol], écrite par Rayflect seul.
            + ("" if variante == "defaut" else '\n[sol]\nloi = "constante"\n')
            + f"\n[[scenario]]\nnom = \"{variante}\"\n")


def nom_du_cas(batiment: str, periode: str, climat: str) -> str:
    return f"{batiment} | {periode} | {climat}"


def dossier_du_calcul(sortie: Path, batiment: str, periode: str, climat: str, climatise: bool, variante: str) -> Path:
    court = {"plain-pied": "pp", "2 niveaux": "m2", "bureaux": "bu"}[batiment]
    return sortie / f"{court}_{periode[:4]}_{climat[:3]}_{'c' if climatise else 'n'}" / variante


_LANCER_D_ORIGINE = []
_EN_COURS = {}


def _envelopper(periode: str, variante: str, chemin_epw: Path) -> None:
    """`rayflect.moteur.lancer` retouche le fichier avant de lancer EnergyPlus. Le processus sert à plusieurs calculs
    l'un après l'autre : l'enveloppe est posée une fois, la variante du calcul en cours est lue dans `_EN_COURS`."""
    from rayflect import moteur

    _EN_COURS.update(periode=periode, variante=variante, epw=chemin_epw)
    if _LANCER_D_ORIGINE:
        return
    _LANCER_D_ORIGINE.append(moteur.lancer)

    def lancer_retouche(idf, epw, suivre=None):
        chemin = Path(idf)
        texte = chemin.read_text(encoding="utf-8")
        (chemin.parent / "in_rayflect.idf").write_text(texte, encoding="utf-8")
        chemin.write_text(retoucher(texte, _EN_COURS["variante"], _EN_COURS["periode"], _EN_COURS["epw"]),
                          encoding="utf-8")
        return _LANCER_D_ORIGINE[0](idf, epw, suivre)

    moteur.lancer = lancer_retouche


def un_calcul(travail) -> dict:
    """Une étude d'un seul scénario, la variante. Tourne dans son propre processus."""
    batiment, periode, climat, climatise, variante, sortie = travail
    couper_le_reseau()
    from rayflect import etude

    dossier = dossier_du_calcul(Path(sortie), batiment, periode, climat, climatise, variante)
    dossier.mkdir(parents=True, exist_ok=True)
    (dossier / "etude.toml").write_text(texte_de_l_etude(batiment, periode, climat, climatise, variante),
                                        encoding="utf-8")
    _envelopper(periode, variante, chemin_meteo(climat))
    journal = []
    debut = time.time()
    etude.calculer(etude.lire(dossier / "etude.toml"), dossier / "s", dire=journal.append)
    (dossier / "journal.txt").write_text("\n".join(journal), encoding="utf-8")
    return {"dossier": str(dossier), "duree_s": round(time.time() - debut, 1)}


# --------------------------------------------------------------------------------------------------------------
# La lecture
# --------------------------------------------------------------------------------------------------------------
def lire_un_calcul(dossier: Path, variante: str) -> dict:
    from rayflect import etude

    resultats = json.loads((dossier / "s" / "resultats.json").read_text(encoding="utf-8"))
    fichier = dossier / "s" / f"temperatures_horaires_{etude.nom_de_dossier(variante)}.csv"
    with open(fichier, encoding="utf-8") as flux:
        lignes = list(csv.DictReader(flux))
    colonnes = [c for c in lignes[0] if c.startswith("ressentie_c [0 |")]
    rdc = [(x["date_heure_normale"], sum(float(x[c]) for c in colonnes) / len(colonnes)) for x in lignes]

    def moyenne(mois):
        v = [t for d, t in rdc if int(d[5:7]) in mois]
        return sum(v) / len(v)

    calcul = dossier / "s" / etude.nom_de_dossier(variante)
    lu = lire_le_plancher((calcul / "in_rayflect.idf").read_text(encoding="utf-8"))
    base = sqlite3.connect(calcul / "eplusout.sql")
    try:
        rangs = base.execute(
            "SELECT d.KeyValue, r.Value FROM ReportData r JOIN ReportDataDictionary d ON r.ReportDataDictionaryIndex = "
            "d.ReportDataDictionaryIndex JOIN Time t ON t.TimeIndex = r.TimeIndex JOIN EnvironmentPeriods e ON "
            "e.EnvironmentPeriodIndex = t.EnvironmentPeriodIndex WHERE d.Name = ? AND d.ReportingFrequency = 'Hourly' "
            "AND e.EnvironmentType = 3 ORDER BY r.TimeIndex",
            ("Surface Inside Face Conduction Heat Transfer Rate per Area",)).fetchall()
    finally:
        base.close()
    horaires = {}
    for cle, valeur in rangs:
        horaires.setdefault(cle.upper(), []).append(valeur)
    if not horaires or any(len(v) != 8760 for v in horaires.values()):
        raise RuntimeError(f"{calcul} : flux horaire du plancher introuvable")
    par_face, debuts = {}, [24 * sum(JOURS[:m]) for m in range(13)]
    for cle, v in horaires.items():     # moyenne de chaque mois [D]
        par_face[cle] = [sum(v[debuts[m]:debuts[m + 1]]) / (debuts[m + 1] - debuts[m]) for m in range(12)]
    aires = {p["nom"].upper(): p["aire"] for p in lu["planchers"]}
    total = sum(aires[k] for k in par_face)
    # perte vers le sol, W/m2 : la conduction vers la face intérieure est comptée positive quand elle entre dans le local
    flux = [-sum(par_face[k][m] * aires[k] for k in par_face) / total for m in range(12)]
    return {"ete_c": moyenne((6, 7, 8)), "hiver_c": moyenne((12, 1, 2)), "rdc_par_mois": [moyenne((m,)) for m in range(1, 13)],
            "dh26": sum(max(0.0, t - 26.0) for _, t in rdc),
            "chauffage_kwh": resultats["chauffage_kwh"][variante],
            "froid_kwh": resultats["froid_kwh"].get(variante),
            "duree_energyplus_s": resultats["duree_s"][variante], "flux_w_m2": flux}


def lire_le_cas(sortie: Path, batiment: str, periode: str, climat: str, variantes) -> dict:
    rendu = {}
    for v in variantes:
        libre = lire_un_calcul(dossier_du_calcul(sortie, batiment, periode, climat, False, v), v)
        clim = lire_un_calcul(dossier_du_calcul(sortie, batiment, periode, climat, True, v), v)
        libre["froid_kwh"] = clim["froid_kwh"]
        libre["chauffage_climatise_kwh"] = clim["chauffage_kwh"]
        libre["duree_climatise_s"] = clim["duree_energyplus_s"]
        rendu[v] = libre
    texte = dossier_du_calcul(sortie, batiment, periode, climat, False, REFERENCE) / "s" / REFERENCE / "in_rayflect.idf"
    lu = lire_le_plancher(texte.read_text(encoding="utf-8"))
    q = parametres(lu, periode, chemin_meteo(climat))
    q["air_par_mois_c"] = q.pop("air_par_mois")
    rendu["parametres"] = q
    return rendu


# --------------------------------------------------------------------------------------------------------------
# Les écarts et la sortie
# --------------------------------------------------------------------------------------------------------------
def ecarts(cas: dict, variante: str, reference: str = REFERENCE) -> dict:
    v, r = cas[variante], cas[reference]

    def relatif(a, b):
        return None if a is None or b is None or b <= 0 else a / b - 1

    rms = math.sqrt(sum((a - b) ** 2 for a, b in zip(v["flux_w_m2"], r["flux_w_m2"])) / 12)
    return {"ete_k": v["ete_c"] - r["ete_c"], "hiver_k": v["hiver_c"] - r["hiver_c"],
            "dh26": v["dh26"] - r["dh26"], "dh26_rel": relatif(v["dh26"], r["dh26"]),
            "chauffage_rel": relatif(v["chauffage_kwh"], r["chauffage_kwh"]),
            "froid_rel": relatif(v["froid_kwh"], r["froid_kwh"]),
            "flux_rms_w_m2": rms,
            "flux_annuel_kwh_m2": sum(f * j * 24 for f, j in zip(v["flux_w_m2"], JOURS)) / 1000.0,
            "flux_ete_w_m2": sum(v["flux_w_m2"][m] for m in (5, 6, 7)) / 3 - sum(r["flux_w_m2"][m] for m in (5, 6, 7)) / 3,
            "flux_hiver_w_m2": (sum(v["flux_w_m2"][m] for m in (11, 0, 1)) / 3
                                - sum(r["flux_w_m2"][m] for m in (11, 0, 1)) / 3)}


def caler(tous: dict) -> dict:
    """Diagnostic : la loi mensuelle qui, derrière le Ue de la 3CL, rendrait le mieux le flux de Kiva.
    T_eq = T du rez-de-chaussée moins flux / Ue, mois par mois, ajustée sur l'air du dehors (part, retard, écart) par
    moindres carrés, tous cas ensemble [D]."""
    points = []
    for cas in tous.values():
        q, k = cas["parametres"], cas[REFERENCE]
        air = q["air_par_mois_c"]
        annee = sum(a * j for a, j in zip(air, JOURS)) / 365.0
        teq = [t - f / q["ue_3cl"] for t, f in zip(k["rdc_par_mois"], k["flux_w_m2"])]
        points.append((air, annee, teq))
    meilleur = None
    for dixiemes in range(0, 41):
        retard = dixiemes / 10.0
        xs, ys = [], []
        for air, annee, teq in points:
            decale = loi_periodique(air, 1.0, retard)
            xs += [d - annee for d in decale]
            ys += [t - annee for t in teq]
        n = len(xs)
        mx, my = sum(xs) / n, sum(ys) / n
        part = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
        ecart = my - part * mx
        residu = math.sqrt(sum((y - part * x - ecart) ** 2 for x, y in zip(xs, ys)) / n)
        if meilleur is None or residu < meilleur["residu_k"]:
            meilleur = {"part": part, "retard_mois": retard, "ecart_k": ecart, "residu_k": residu}
    return meilleur


def _pc(x) -> str:
    return "-" if x is None else f"{100 * x:+.0f} %"


def synthese(tous: dict, variantes, reference: str) -> None:
    print(f"\nSynthèse sur tous les cas, contre {reference} ({EN_CLAIR[reference]}) : moyenne (et pire) de la valeur "
          f"absolue de l'écart ; biais moyen d'été.")
    print(f"{'variante':10s} | {'été K':>13s} | {'biais été':>9s} | {'hiver K':>13s} | {'DH °C.h':>15s} | "
          f"{'chauffage':>13s} | {'froid':>13s} | {'flux W/m²':>13s}")
    for v in variantes:
        if v == reference:
            continue
        es = [ecarts(cas, v, reference) for cas in tous.values()]

        def m(cle, pc=False):
            xs = [abs(e[cle]) for e in es if e[cle] is not None]
            if not xs:
                return "-"
            f = (lambda x: f"{100 * x:.0f} %") if pc else (lambda x: f"{x:.2f}" if x < 100 else f"{x:.0f}")
            return f"{f(sum(xs) / len(xs))} ({f(max(xs))})"

        biais = sum(e["ete_k"] for e in es) / len(es)
        print(f"{v:10s} | {m('ete_k'):>13s} | {biais:+9.2f} | {m('hiver_k'):>13s} | {m('dh26'):>15s} | "
              f"{m('chauffage_rel', True):>13s} | {m('froid_rel', True):>13s} | {m('flux_rms_w_m2'):>13s}")


def dire(tous: dict, variantes) -> None:
    print("\nPar cas : la variante moins Kiva. Rez-de-chaussée, température ressentie : écart moyen en juin-août et en "
          "décembre-février (K), degrés-heures > 26 °C sur l'année (°C.h, Kiva entre crochets) ; chauffage sans "
          "climatisation, froid climatisé (écart relatif) ; flux par le plancher : écart quadratique des 12 mois "
          "(W/m²), perte nette sur l'année (kWh/m²).")
    for nom, cas in tous.items():
        q = cas["parametres"]
        k = cas[REFERENCE]
        print(f"\n{nom} : A {q['aire_m2']:.0f} m², P {q['perimetre_expose_m']:.0f} m, 2S/P {q['deux_s_sur_p']:.2f} ; "
              f"Upb {q['upb']:.2f}, Ue 3CL {q['ue_3cl']:.2f}, U ISO {q['iso']['u']:.2f} ; loi ISO : part "
              f"{q['part_iso']:.2f} (Ue : {q['part_ue_iso']:.2f}), retard {q['iso']['beta_mois']:.1f} mois")
        print(f"  Kiva : été {k['ete_c']:.2f} °C, hiver {k['hiver_c']:.2f} °C, {k['dh26']:.0f} °C.h, chauffage "
              f"{k['chauffage_kwh']:.0f} kWh, froid {k['froid_kwh']:.0f} kWh, perte par le plancher "
              f"{ecarts(cas, REFERENCE)['flux_annuel_kwh_m2']:.1f} kWh/m².an")
        for v in variantes:
            if v == REFERENCE:
                continue
            e = ecarts(cas, v)
            print(f"  {v:9s} été {e['ete_k']:+.2f} K, hiver {e['hiver_k']:+.2f} K, DH {e['dh26']:+.0f} °C.h "
                  f"({_pc(e['dh26_rel'])}), chauffage {_pc(e['chauffage_rel'])}, froid {_pc(e['froid_rel'])}, flux "
                  f"{e['flux_rms_w_m2']:.2f} W/m² rms, {e['flux_annuel_kwh_m2']:.1f} kWh/m².an")
    for reference in (REFERENCE, "kiva_ss"):
        if reference in variantes:
            synthese(tous, variantes, reference)
    print("\nFlux par le plancher, mois par mois (W/m², perte vers le sol), quelques cas :")
    for nom, cas in tous.items():
        if not nom.startswith("plain-pied") or "2013" in nom:
            continue
        print(f"  {nom}")
        for v in variantes:
            print(f"    {v:9s} " + " ".join(f"{f:6.2f}" for f in cas[v]["flux_w_m2"]))
    c = caler(tous)
    print(f"\nDiagnostic, la loi qui, derrière Ue, rendrait le mieux Kiva : part {c['part']:.2f}, retard "
          f"{c['retard_mois']:.1f} mois, écart {c['ecart_k']:+.2f} K ; reste {c['residu_k']:.2f} K d'écart quadratique "
          f"mois par mois")
    durees = {v: [cas[v]["duree_energyplus_s"] for cas in tous.values()] for v in variantes}
    print("\nDurée du calcul EnergyPlus (moyenne sur les cas, sans climatisation, calculs en parallèle) : "
          + ", ".join(f"{v} {sum(d) / len(d):.0f} s" for v, d in durees.items()))


# --------------------------------------------------------------------------------------------------------------
# Le cas mesuré de Loughborough (verification/etes_mesures) avec la correction
# --------------------------------------------------------------------------------------------------------------
# [S1] Ue d'un plancher sur vide sanitaire ou sous-sol non chauffé, ligne 2S/P = 5 (la West : 2 × 53,4 / 21,0 = 5,1).
UE_VIDE_SANITAIRE_5 = ((3.33, 1.43, 0.83, 0.45, 0.41, 0.37, 0.34, 0.31), (0.38, 0.36, 0.34, 0.32, 0.3, 0.28, 0.26, 0.25))
R_PLANCHER_WEST = 0.005 / 0.06 + 0.02 / 0.13        # moquette et plancher bois de l'étude [S : maison_west.toml]


def loughborough(sortie: Path, calculer: bool) -> None:
    """La West, le plancher bas au Ue de la 3CL (vide sanitaire) contre l'air du mois ou air_amorti, au lieu
    de la base de la partie 7 (dalle de bois seule contre air_amorti) ; puis l'étude sans [sol], le défaut du
    19/12/2026 (Ue du terre-plein contre air_amorti, posé par Rayflect). Écarts au mesuré, sans verdict. Un calcul
    déjà rendu dans la sortie est relu, pas refait."""
    import re

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import etes_mesures as em
    import etes_mesures_calcul as ec

    upb = 1.0 / (R_SURFACES_RAYFLECT + R_PLANCHER_WEST)
    ue = _droite(upb, *UE_VIDE_SANITAIRE_5)
    epw = em.DOSSIER_DEFAUT / em.EPW_BASE
    air = air_par_mois(epw)
    from ladybug.epw import EPW

    from rayflect import exterieur
    lois = {"Ue, air du mois": air,
            "Ue, air_amorti": list(exterieur.sol(EPW(str(epw)), loi="air_amorti").temperatures_c),
            "le défaut du 19/12/2026, sans [sol]": None}
    print(f"\nLa West de Loughborough : Upb {upb:.2f}, Ue 3CL (vide sanitaire, 2S/P 5) {ue:.2f} W/m².K")
    ancre = 'conductivite_w_m_k = 0.13\nmasse_volumique_kg_m3 = 500\nchaleur_massique_j_kg_k = 1600\n\n[[parois.paroi]]\n'
    ec.declarer()
    ec.CONDITIONS.update(ec.conditions_mesurees(em.DOSSIER_DEFAUT))
    for k, (nom, temperatures) in enumerate(lois.items()):
        ec.RELIRE = not calculer or any((sortie / f"west_{k}").glob("temperatures_horaires_*.csv"))
        texte = ec._texte_de_l_etude(epw)
        if temperatures is None:
            texte, n = re.subn(r"\n\[sol\]\nloi = \"air_amorti\"[^\n]*\n", "\n", texte)
            if n != 1:
                raise RuntimeError("la table [sol] de l'étude n'est pas où le script l'attend")
            print(f"  {nom}")
            e = ec.avec_les_scenarios(ec.lire_l_etude(texte, sortie / "etudes", f"west_{k}"), {nom: {}})
            ec.juger(ec.mesures_de(em.DOSSIER_DEFAUT), ec.calculer(e, sortie / f"west_{k}"), sortie / f"west_{k}",
                     avec_verdict="")
            continue
        if texte.count(ancre) != 1:
            raise RuntimeError("le plancher bas de l'étude n'est pas où le script l'attend")
        couche = (f'[[parois.paroi.couches]]\nnom = "sol, pour le Ue de la 3CL ({ue:.2f})"\n'
                  f"resistance_m2k_w = {1.0 / ue - R_SURFACES_RAYFLECT - R_PLANCHER_WEST:.3f}\n\n")
        texte = texte.replace(ancre, ancre[:-len("[[parois.paroi]]\n")] + couche + "[[parois.paroi]]\n", 1)
        texte, n = re.subn(r"\n\[sol\]\nloi = \"air_amorti\"[^\n]*\n",
                           "\n[sol]\ntemperatures_c = [" + ", ".join(f"{t:.1f}" for t in temperatures) + "]\n", texte)
        if n != 1:
            raise RuntimeError("la table [sol] de l'étude n'est pas où le script l'attend")
        print(f"  {nom} : sol " + " ".join(f"{t:.1f}" for t in temperatures) + " °C")
        e = ec.avec_les_scenarios(ec.lire_l_etude(texte, sortie / "etudes", f"west_{k}"), {nom: {}})
        ec.juger(ec.mesures_de(em.DOSSIER_DEFAUT), ec.calculer(e, sortie / f"west_{k}"), sortie / f"west_{k}",
                 avec_verdict="")


def main(argv) -> int:
    arguments = [a for a in argv if not a.startswith("--")]
    if not arguments:
        print(__doc__, file=sys.stderr)
        return 1
    couper_le_reseau()
    sortie = Path(arguments[0]).resolve()
    if "--loughborough" in argv:
        loughborough(sortie / "loughborough", "--sans-calcul" not in argv)
        return 0
    motif = argv[argv.index("--cas") + 1] if "--cas" in argv else ""
    variantes = argv[argv.index("--variantes") + 1].split(",") if "--variantes" in argv else list(VARIANTES)
    if REFERENCE not in variantes:
        variantes.insert(0, REFERENCE)
    for v in variantes:
        if v not in VARIANTES:
            raise SystemExit(f"variante inconnue : {v}")
    cas = [(b, p, c) for b in BATIMENTS for p in PERIODES for c in CLIMATS if motif in nom_du_cas(b, p, c)]
    print(f"Le plancher bas des études face à Kiva : {len(cas)} cas, {len(variantes)} variantes ; sortie {sortie}")
    for climat in CLIMATS:
        print(f"  météo de {climat} : {chemin_meteo(climat)}")
    if "--sans-calcul" not in argv:
        travaux = [(b, p, c, clim, v, str(sortie)) for b, p, c in cas for clim in (False, True) for v in variantes
                   if "--refaire" in argv
                   or not (dossier_du_calcul(sortie, b, p, c, clim, v) / "s" / "resultats.json").exists()]
        print(f"  {len(travaux)} calculs à faire (les calculs déjà rendus sont repris ; --refaire les refait)")
        debut = time.time()
        with ProcessPoolExecutor(max_workers=CALCULS_A_LA_FOIS) as file:
            for k, rendu in enumerate(file.map(un_calcul, travaux), start=1):
                if k % 10 == 0 or k == len(travaux):
                    print(f"  {k}/{len(travaux)} calculs ({time.time() - debut:.0f} s)", flush=True)
    tous = {nom_du_cas(b, p, c): lire_le_cas(sortie, b, p, c, variantes) for b, p, c in cas}
    (sortie / "plancher_bas.json").write_text(json.dumps(tous, indent=1, ensure_ascii=False), encoding="utf-8")
    dire(tous, variantes)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

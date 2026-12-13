"""L'îlot de chaleur mesuré par les stations de Météo-France : 6 villes, 2020 à 2024, et la piste la plus courte pour
qu'une étude prenne la température de la ville plutôt que celle de l'aéroport (suite du ticket 15).

La question et les résultats : verification/ilot_de_chaleur/LISEZMOI.md.

Ce script lit :
  - les données horaires de base de Météo-France (Licence Ouverte 2.0), un fichier par département pour 2020 à 2024,
    trouvé et gardé dans le cache par rayflect.io.annee_mesuree.fichier_du_departement (pour Paris : 75, 91, 92, 93,
    94 ; les 3 derniers font 2,2 Mo en tout) ;
  - la BD TOPO de l'IGN par le service WFS que Rayflect emploie déjà (rayflect.environnement.SERVICE), autour de
    chaque station seulement : les bâtiments (part bâtie), les surfaces en eau et la limite terre-mer. Les demandes ne
    portent que les coordonnées des stations ; elles sont gardées dans le cache et espacées d'une demi-seconde.

Parties :
  1. l'écart centre moins périphérie par heure, en été (juin à août) et en hiver (décembre à février), en moyenne et
     les jours chauds ; ses effets sur les degrés-heures au-dessus de 26 °C, les nuits au-dessus de 20 °C et les
     degrés-jours de chauffage ; ce qui n'est pas de l'îlot (altitude, eau, mer, parc) ;
  2. les stations qui mesurent la température à moins de 25 km de chaque ville, et leur tissu (part bâtie) ;
  3. la piste (a) : la température à la station la plus proche qui la mesure, le reste à celle que Rayflect prend
     aujourd'hui (la plus proche qui mesure tout), année par année ;
  4. avec --epw DOSSIER : le fichier EPW de Bordeaux 2022 de la piste (a) (température de Bordeaux-Paulin, le reste de
     Mérignac), et les 4 études EnergyPlus qui le comparent à celui de Mérignac seule (2 à 3 min).

Usage :
    python verification/ilot_de_chaleur.py                  (parties 1 à 3 ; environ 5 min au 1er passage)
    python verification/ilot_de_chaleur.py --epw DOSSIER    (et la partie 4, dans un dossier au chemin court)

La sortie n'emploie que des caractères que la console de Windows sait écrire (cp1252).
"""

from __future__ import annotations

import contextlib
import datetime
import gzip
import hashlib
import http.client
import json
import math
import shutil
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rayflect import cache, environnement  # noqa: E402
from rayflect.io import annee_mesuree, climats  # noqa: E402

ANNEES = (2020, 2021, 2022, 2023, 2024)
ORIGINE = datetime.date(2020, 1, 1)
N_HEURES = (datetime.date(2025, 1, 1) - ORIGINE).days * 24      # 43 848 heures UTC
FUSEAU_H = 1                        # les jours en heure normale de la France
ETE, HIVER = (6, 7, 8), (12, 1, 2)
SEUIL_DH = 26.0
SEUIL_NUIT = 20.0
BASE_DJU = 18.0                     # [H] base des degrés-jours de chauffage, sur la moyenne des 24 heures du jour
SEUIL_JOUR_CHAUD = 32.0             # [H] jour chaud : la station de périphérie atteint 32 °C ou plus dans la journée
RAYON_KM = annee_mesuree.DISTANCE_MAX_KM
PART_T_MIN = 0.9                    # [H] une station « mesure la température » si elle en a 90 % des heures de 5 ans
GRADIENT_K_PAR_M = 0.0065           # [H] le gradient de l'atmosphère type ; faux par nuit d'inversion
DEMI_COTES_M = (100.0, 500.0)       # les carrés où se compte la part bâtie, de 200 m et de 1 km de côté
BATI_URBAIN = 0.20                  # [H] « en tissu urbain » : 20 % ou plus du km² autour de la station est bâti
SURFACE_EAU_MIN_M2 = 10_000.0       # [H] une eau de 1 ha ou plus (les morceaux d'une même rivière réunis)

# Le lieu (la mairie, à 4 décimales), les départements lus, la station de centre, la station de périphérie, et ce
# qu'on sait d'avance de chacune (les noms de Météo-France ; le reste se mesure plus bas).
VILLES = (
    ("Bordeaux", 44.8378, -0.5792, ("33",), "33063001", "33281001"),
    ("Strasbourg", 48.5734, 7.7521, ("67",), "67482001", "67124001"),
    ("Marseille", 43.2965, 5.3698, ("13",), "13055001", "13054001"),
    ("Paris", 48.8566, 2.3522, ("75", "91", "92", "93", "94"), "75114001", "91027002"),
    ("Lyon", 45.7640, 4.8357, ("69",), "69123002", "69029001"),
    ("Nantes", 47.2184, -1.5536, ("44",), "44109012", "44020001"),
)
LUES = ("T", "U", "FF", "DD", "GLO")


def _ecrire(texte: str = "") -> None:
    print(texte.encode("cp1252", errors="replace").decode("cp1252"))


# --- Lecture des stations -----------------------------------------------------------------------------------------

def _rang(quand: str, jours: Dict[str, int]) -> int:
    jour = jours.get(quand[:8])
    if jour is None:
        jour = jours[quand[:8]] = (datetime.date(int(quand[:4]), int(quand[4:6]), int(quand[6:8])) - ORIGINE).days
    return jour * 24 + int(quand[8:10])


def stations() -> Dict[str, Dict[str, dict]]:
    """Par ville : les stations des départements lus à moins de 25 km du lieu, avec leur température horaire (UTC,
    2020 à 2024) et, par année, le nombre d'heures mesurées de T, U, FF, DD, GLO. La station de centre et celle de
    périphérie gardent aussi GLO et FF heure par heure. Un extrait est gardé dans le cache."""
    dossier = cache.dossier("meteo")
    cle = hashlib.sha1(json.dumps([[list(v[:4]), v[4], v[5]] for v in VILLES]).encode()).hexdigest()[:12]
    extrait = dossier / f"ilot_stations_{cle}.json.gz"
    if extrait.exists():
        return json.loads(gzip.decompress(extrait.read_bytes()).decode("utf-8"))
    rendu: Dict[str, Dict[str, dict]] = {v[0]: {} for v in VILLES}
    jours: Dict[str, int] = {}
    for dep in sorted({d for v in VILLES for d in v[3]}):
        villes = [v for v in VILLES if dep in v[3]]
        fichier = annee_mesuree.fichier_du_departement(dep, 2022, dossier)
        retenue: Dict[str, List[Tuple[str, dict]]] = {}
        with gzip.open(fichier, "rt", encoding="latin-1", newline="") as f:
            colonnes = f.readline().rstrip("\r\n").split(";")
            rang = {nom: k for k, nom in enumerate(colonnes)}
            for ligne in f:
                champs = ligne.rstrip("\r\n").split(";")
                numero = champs[rang["NUM_POSTE"]]
                ou = retenue.get(numero)
                if ou is None:
                    lat, lon = float(champs[rang["LAT"]]), float(champs[rang["LON"]])
                    ou = retenue[numero] = []
                    for v in villes:
                        d = annee_mesuree.distance_km(v[1], v[2], lat, lon)
                        if d <= RAYON_KM:
                            s = {"numero": numero, "nom": champs[rang["NOM_USUEL"]].strip(), "latitude": lat,
                                 "longitude": lon, "altitude_m": float(champs[rang["ALTI"]] or "nan"),
                                 "distance_km": d, "departement": dep, "T": [None] * N_HEURES,
                                 "heures": {str(a): {c: 0 for c in LUES} for a in ANNEES}}
                            if numero in v[4:6]:
                                s["GLO"], s["FF"] = [None] * N_HEURES, [None] * N_HEURES
                            rendu[v[0]][numero] = s
                            ou.append((v[0], s))
                if not ou:
                    continue
                quand = champs[rang["AAAAMMJJHH"]]
                if quand[:4] not in ("2020", "2021", "2022", "2023", "2024"):
                    continue
                k = _rang(quand, jours)
                for _, s in ou:
                    compte = s["heures"][quand[:4]]
                    for c in LUES:
                        texte = champs[rang[c]]
                        if texte != "":
                            compte[c] += 1
                            if c == "T" or c in s:
                                s[c][k] = float(texte)
    cache.deposer(extrait, gzip.compress(json.dumps(rendu).encode("utf-8")))
    return rendu


# --- Les indicateurs ----------------------------------------------------------------------------------------------

def _date(k: int) -> datetime.date:
    """Le jour en heure normale de l'heure UTC de rang k (la mesure de k, prise à l'instant k, finit l'heure k - 1)."""
    return ORIGINE + datetime.timedelta(days=(k - 1 + FUSEAU_H) // 24)


def ecart_par_heure(c: List[Optional[float]], p: List[Optional[float]], mois: Sequence[int],
                    jours: Optional[set] = None) -> Tuple[List[float], int]:
    """La moyenne de c - p par heure UTC, sur les heures communes des mois donnés (et des jours donnés)."""
    sommes, n = [0.0] * 24, [0] * 24
    for k in range(N_HEURES):
        if c[k] is None or p[k] is None:
            continue
        d = _date(k)
        if d.month not in mois or (jours is not None and d not in jours):
            continue
        sommes[k % 24] += c[k] - p[k]
        n[k % 24] += 1
    return [s / m if m else float("nan") for s, m in zip(sommes, n)], sum(n)


def journees(serie: List[Optional[float]], communes: Optional[List[Optional[float]]] = None) -> Dict[datetime.date,
                                                                                                         List[float]]:
    """Les jours complets (24 heures mesurées, et 24 aussi dans `communes`), en heure normale."""
    rendu: Dict[datetime.date, List[float]] = {}
    for k in range(1, N_HEURES):
        if serie[k] is None or (communes is not None and communes[k] is None):
            continue
        rendu.setdefault(_date(k), []).append(serie[k])
    return {d: v for d, v in rendu.items() if len(v) == 24 and d.year in ANNEES}


def indicateurs(serie: List[Optional[float]], communes: Optional[List[Optional[float]]] = None,
                annee: Optional[int] = None) -> dict:
    """Degrés-heures au-dessus de 26 °C (heures communes), nuits au-dessus de 20 °C (le minimum des 24 heures du jour)
    et degrés-jours de chauffage base 18 °C (moyenne des 24 heures), sur les jours complets des deux séries."""
    heures = [serie[k] for k in range(1, N_HEURES) if serie[k] is not None
              and (communes is None or communes[k] is not None) and (annee is None or _date(k).year == annee)]
    jours = {d: v for d, v in journees(serie, communes).items() if annee is None or d.year == annee}
    return {"dh26": sum(max(0.0, t - SEUIL_DH) for t in heures),
            "n20": sum(1 for v in jours.values() if min(v) > SEUIL_NUIT),
            "dju": sum(max(0.0, BASE_DJU - sum(v) / 24.0) for v in jours.values()),
            "jours": len(jours), "heures": len(heures)}


def _part(nombre: float, base: float) -> str:
    return f"{100.0 * (nombre / base - 1.0):+.0f} %" if base else "n.d."


# --- BD TOPO autour des stations ----------------------------------------------------------------------------------

def _wfs(couche: str, lat: float, lon: float, demi_cote_m: float) -> List[dict]:
    """Les objets d'une couche de la BD TOPO dans le carré donné, page par page."""
    sud, ouest, nord, est = environnement._emprise_en_degres(lat, lon, demi_cote_m)
    objets, debut, page = [], 0, 1000
    while True:
        requete = urllib.parse.urlencode({
            "SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetFeature", "TYPENAMES": couche,
            "OUTPUTFORMAT": "application/json", "SRSNAME": "EPSG:4326", "COUNT": str(page), "STARTINDEX": str(debut),
            "BBOX": f"{sud:.6f},{ouest:.6f},{nord:.6f},{est:.6f},urn:ogc:def:crs:EPSG::4326"})
        demande = urllib.request.Request(f"{environnement.SERVICE}?{requete}",
                                         headers={"User-Agent": annee_mesuree.CLIENT})
        for essai in range(3):
            time.sleep(0.5 + 5.0 * essai)
            try:
                with urllib.request.urlopen(demande, timeout=120) as reponse:
                    lus = json.loads(reponse.read().decode("utf-8")).get("features", [])
                break
            except (OSError, http.client.HTTPException):
                if essai == 2:
                    raise
        objets += lus
        if len(lus) < page:
            return objets
        debut += page


def _formes(objets: List[dict], lat: float, lon: float):
    from shapely.geometry import LineString, Polygon

    formes = []
    for objet in objets:
        g = objet.get("geometry") or {}
        if g.get("type") in ("Polygon", "MultiPolygon"):
            polygones = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
            for p in polygones:
                if p and len(p[0]) >= 4:
                    forme = Polygon([environnement.vers_metres(q[1], q[0], lat, lon) for q in p[0]])
                    formes.append(forme if forme.is_valid else forme.buffer(0))
        elif g.get("type") in ("LineString", "MultiLineString"):
            lignes = [g["coordinates"]] if g["type"] == "LineString" else g["coordinates"]
            for li in lignes:
                if len(li) >= 2:
                    formes.append(LineString([environnement.vers_metres(q[1], q[0], lat, lon) for q in li]))
    return formes


def tissu(numero: str, lat: float, lon: float, avec_eau: bool) -> dict:
    """La part bâtie des carrés de 200 m et de 1 km de côté autour de la station ; avec_eau : la distance à l'eau de
    1 ha ou plus (à 2 km au plus) et à la mer (à 10 km au plus). Gardé dans le cache."""
    from shapely.geometry import Point, box
    from shapely.ops import unary_union

    fichier = cache.dossier("meteo") / f"ilot_tissu_{numero}_{lat:.4f}_{lon:.4f}.json"
    rendu = json.loads(fichier.read_text(encoding="utf-8")) if fichier.exists() else {}
    if "bati_500" not in rendu:
        bati = unary_union(_formes(_wfs(environnement.COUCHE, lat, lon, DEMI_COTES_M[-1]), lat, lon))
        for demi in DEMI_COTES_M:
            carre = box(-demi, -demi, demi, demi)
            rendu[f"bati_{demi:.0f}"] = bati.intersection(carre).area / carre.area
    if avec_eau and "eau_m" not in rendu:
        eau = unary_union(_formes(_wfs("BDTOPO_V3:surface_hydrographique", lat, lon, 2000.0), lat, lon))
        morceaux = [m for m in getattr(eau, "geoms", [eau]) if m.area >= SURFACE_EAU_MIN_M2]
        rendu["eau_m"] = min((m.distance(Point(0, 0)) for m in morceaux), default=None)
        mer = _formes(_wfs("BDTOPO_V3:limite_terre_mer", lat, lon, 10_000.0), lat, lon)
        rendu["mer_m"] = min((m.distance(Point(0, 0)) for m in mer), default=None)
    cache.deposer(fichier, json.dumps(rendu).encode("utf-8"))
    return rendu


def _m(valeur: Optional[float], au_dela: str) -> str:
    if valeur is None:
        return au_dela
    return f"{valeur / 1000.0:.1f} km" if valeur >= 1000.0 else f"{valeur:.0f} m"


# --- Partie 1 -----------------------------------------------------------------------------------------------------

def partie_1(st: Dict[str, Dict[str, dict]]) -> None:
    _ecrire("\n## 1. Les couples de stations et ce qui n'est pas de l'îlot\n")
    _ecrire("| Ville | Station | Distance au lieu | Altitude | Bâti, 200 m | Bâti, 1 km | Eau de 1 ha ou plus | "
            "Mer | T manquante, 5 ans |")
    _ecrire("|---|---|---|---|---|---|---|---|---|")
    for v in VILLES:
        for role, n in (("C", v[4]), ("P", v[5])):
            s = st[v[0]][n]
            t = tissu(n, s["latitude"], s["longitude"], True)
            manque = sum(1 for x in s["T"] if x is None)
            _ecrire(f"| {v[0]} | {role} : {s['nom']} ({n}) | {s['distance_km']:.1f} km | {s['altitude_m']:.0f} m | "
                    f"{100 * t['bati_100']:.0f} % | {100 * t['bati_500']:.0f} % | {_m(t['eau_m'], 'plus de 2 km')} | "
                    f"{_m(t['mer_m'], 'plus de 10 km')} | {manque} h |")
    _ecrire("\nÉcart d'altitude C - P et ce qu'il vaut à 6,5 K/km [H] (l'air plus bas est plus chaud, de jour ; la nuit,"
            " une inversion peut le renverser) :\n")
    for v in VILLES:
        c, p = st[v[0]][v[4]], st[v[0]][v[5]]
        dz = c["altitude_m"] - p["altitude_m"]
        _ecrire(f"- {v[0]} : {dz:+.0f} m, soit {-dz * GRADIENT_K_PAR_M:+.2f} K attendus du seul relief")

    _ecrire("\n## 2. Écart C - P par heure UTC (heure légale d'été = UTC + 2, d'hiver = UTC + 1), en K\n")
    _ecrire(f"Jour chaud [H] : la station de périphérie atteint {SEUIL_JOUR_CHAUD:.0f} °C ou plus dans la journée "
            f"(jour en heure normale), de juin à août.\n")
    entete = "| Ville, saison | n heures | " + " | ".join(f"{h} h" for h in range(0, 24, 2)) + " | moyenne |"
    _ecrire(entete)
    _ecrire("|---|---|" + "---|" * 13)
    for v in VILLES:
        c, p = st[v[0]][v[4]]["T"], st[v[0]][v[5]]["T"]
        chauds = {d for d, t in journees(p).items() if d.month in ETE and max(t) >= SEUIL_JOUR_CHAUD}
        for nom, mois, jours in (("été", ETE, None), (f"jours chauds ({len(chauds)})", ETE, chauds),
                                 ("hiver", HIVER, None)):
            ecarts, n = ecart_par_heure(c, p, mois, jours)
            moyenne = sum(ecarts) / 24.0
            _ecrire(f"| {v[0]}, {nom} | {n} | " + " | ".join(f"{ecarts[h]:+.1f}" for h in range(0, 24, 2))
                    + f" | {moyenne:+.2f} |")

    _ecrire("\n## 3. Les effets sur 5 ans (2020 à 2024), heures et jours mesurés aux 2 stations\n")
    _ecrire("| Ville | DH > 26 °C, C | P | C/P | Nuits > 20 °C, C | P | DJU 18 par an, C | P | C/P | "
            "heures communes | jours communs |")
    _ecrire("|---|---|---|---|---|---|---|---|---|---|---|")
    for v in VILLES:
        c, p = st[v[0]][v[4]]["T"], st[v[0]][v[5]]["T"]
        ic, ip = indicateurs(c, p), indicateurs(p, c)
        ans = ic["jours"] / 365.25
        _ecrire(f"| {v[0]} | {ic['dh26']:.0f} | {ip['dh26']:.0f} | {_part(ic['dh26'], ip['dh26'])} | {ic['n20']} | "
                f"{ip['n20']} | {ic['dju'] / ans:.0f} | {ip['dju'] / ans:.0f} | {_part(ic['dju'], ip['dju'])} | "
                f"{ic['heures']} | {ic['jours']} |")

    _ecrire("\n## 4. L'écart C - P de l'après-midi d'été (12 à 15 h UTC) selon le soleil et le vent à la périphérie\n")
    _ecrire("Rayonnement global horaire à P : couvert sous 1 000 kJ/m2 (J/cm2 < 100), ensoleillé au-dessus de 2 500 kJ/m2"
            " ; vent à P : calme sous 3 m/s, venté à 5 m/s ou plus. Nuit : 0 à 3 h UTC, vent seul.\n")
    _ecrire("| Ville | après-midi couvert | après-midi ensoleillé | après-midi calme | après-midi venté | nuit calme | "
            "nuit ventée |")
    _ecrire("|---|---|---|---|---|---|---|")
    for v in VILLES:
        sc, sp = st[v[0]][v[4]], st[v[0]][v[5]]
        classes: Dict[str, List[float]] = {k: [] for k in ("couv", "sol", "calme", "vent", "ncalme", "nvent", "")}

        def vent(ff: float, prefixe: str) -> str:
            return prefixe + "calme" if ff < 3.0 else prefixe + "vent" if ff >= 5.0 else ""

        for k in range(N_HEURES):
            if sc["T"][k] is None or sp["T"][k] is None or _date(k).month not in ETE:
                continue
            e, h, glo, ff = sc["T"][k] - sp["T"][k], k % 24, sp["GLO"][k], sp["FF"][k]
            if 12 <= h <= 15:
                if glo is not None:
                    classes["couv" if glo < 100.0 else "sol" if glo > 250.0 else ""].append(e)
                if ff is not None:
                    classes[vent(ff, "")].append(e)
            elif h <= 3 and ff is not None:
                classes[vent(ff, "n")].append(e)

        def m(cle):
            x = classes[cle]
            return f"{sum(x) / len(x):+.2f} ({len(x)} h)" if x else "n.d."
        _ecrire(f"| {v[0]} | {m('couv')} | {m('sol')} | {m('calme')} | {m('vent')} | {m('ncalme')} | {m('nvent')} |")


# --- Partie 2 -----------------------------------------------------------------------------------------------------

def partie_2(st: Dict[str, Dict[str, dict]]) -> None:
    _ecrire(f"\n## 5. Les stations qui mesurent la température à moins de {RAYON_KM:.0f} km du lieu\n")
    _ecrire(f"Mesurer la température : en avoir {100 * PART_T_MIN:.0f} % des heures de 2020 à 2024. Départements lus : "
            "ceux de la colonne (une station d'un département voisin n'est pas vue, comme dans annee_mesuree). "
            f"En tissu urbain [H] : {100 * BATI_URBAIN:.0f} % ou plus de bâti dans le km2 centré sur la station.\n")
    _ecrire("| Ville (départements) | Stations à 25 km | qui mesurent T | dont GLO aussi | T en tissu urbain | "
            "les stations T, de la plus proche : distance, bâti 1 km (bâti 200 m), GLO |")
    _ecrire("|---|---|---|---|---|---|")
    for v in VILLES:
        toutes = sorted(st[v[0]].values(), key=lambda s: s["distance_km"])
        mesurent = [s for s in toutes if sum(x is not None for x in s["T"]) >= PART_T_MIN * N_HEURES]
        details, urbaines, avec_glo = [], 0, 0
        for s in mesurent:
            t = tissu(s["numero"], s["latitude"], s["longitude"], False)
            glo = sum(s["heures"][str(a)]["GLO"] for a in ANNEES) >= PART_T_MIN * N_HEURES
            avec_glo += glo
            urbaines += t["bati_500"] >= BATI_URBAIN
            details.append(f"{s['nom']} {s['distance_km']:.1f} km, {100 * t['bati_500']:.0f} % "
                           f"({100 * t['bati_100']:.0f} %){', GLO' if glo else ''}")
        _ecrire(f"| {v[0]} ({', '.join(v[3])}) | {len(toutes)} | {len(mesurent)} | {avec_glo} | {urbaines} | "
                + " ; ".join(details) + " |")


# --- Partie 3 -----------------------------------------------------------------------------------------------------

def _peut(s: dict, annee: int, codes: Sequence[str]) -> bool:
    heures = (datetime.date(annee + 1, 1, 1) - datetime.date(annee, 1, 1)).days * 24
    return all(s["heures"][str(annee)][c] >= (1.0 - annee_mesuree.PART_MANQUANTE_MAX) * heures for c in codes)


def partie_3(st: Dict[str, Dict[str, dict]]) -> None:
    _ecrire("\n## 6. Piste (a) : la température à la plus proche qui la mesure, contre tout à la plus proche qui mesure "
            "tout\n")
    _ecrire("Année par année, stations du département du lieu seul (comme annee_mesuree), à 2 % d'heures manquantes "
            "au plus (comptées en heures UTC de l'année civile, une approximation). « Aujourd'hui » : la plus proche "
            "qui mesure T, U, FF, DD et GLO. « Piste (a) » : la plus proche qui mesure T. Indicateurs sur les heures "
            "et jours communs aux deux.\n")
    _ecrire("| Ville | Année | Aujourd'hui | Piste (a) | DH > 26 °C aujourd'hui | piste (a) | écart | Nuits > 20 °C | "
            "piste (a) | DJU 18 | piste (a) |")
    _ecrire("|---|---|---|---|---|---|---|---|---|---|---|")
    for v in VILLES:
        du_dep = sorted((s for s in st[v[0]].values() if s["departement"] == v[3][0]), key=lambda s: s["distance_km"])
        somme = {"a": [0.0, 0, 0.0], "b": [0.0, 0, 0.0]}
        for a in ANNEES:
            tout = next((s for s in du_dep if _peut(s, a, LUES)), None)
            temp = next((s for s in du_dep if _peut(s, a, ("T",))), None)
            if tout is None or temp is None:
                _ecrire(f"| {v[0]} | {a} | {tout and tout['nom']} | {temp and temp['nom']} | n.d. |||||||")
                continue
            ia, ib = indicateurs(tout["T"], temp["T"], a), indicateurs(temp["T"], tout["T"], a)
            for cle, i in (("a", ia), ("b", ib)):
                somme[cle][0] += i["dh26"]
                somme[cle][1] += i["n20"]
                somme[cle][2] += i["dju"]
            meme = " (la même)" if tout is temp else ""
            _ecrire(f"| {v[0]} | {a} | {tout['nom']} {tout['distance_km']:.1f} km | {temp['nom']} "
                    f"{temp['distance_km']:.1f} km{meme} | {ia['dh26']:.0f} | {ib['dh26']:.0f} | "
                    f"{_part(ib['dh26'], ia['dh26'])} | {ia['n20']} | {ib['n20']} | {ia['dju']:.0f} | {ib['dju']:.0f} |")
        a, b = somme["a"], somme["b"]
        _ecrire(f"| {v[0]} | 5 ans | | | {a[0]:.0f} | {b[0]:.0f} | {_part(b[0], a[0])} | {a[1]} | {b[1]} | "
                f"{a[2]:.0f} | {b[2]:.0f} |")


# --- Partie 4 -----------------------------------------------------------------------------------------------------

LIEU_EPW = (44.84, -0.58)           # le lieu de l'étude Bordeaux 2022 de la vérification annee_mesuree
EPW_MERIGNAC = "mesuree_33281001_44.840_-0.580_2022.epw"
PAULIN = "33063001"


def _humidite(t: float, rosee: float) -> float:
    """L'humidité relative d'après la rosée, par la formule de Magnus de meteo._rosee (17,62 et 243,12 °C)."""
    a, b = 17.62, 243.12
    return 100.0 * math.exp(a * rosee / (b + rosee) - a * t / (b + t))


def epw_piste_a(sortie: Path) -> Tuple[Path, Path, List[str]]:
    """L'EPW de Mérignac 2022 (tel qu'annee_mesuree l'écrit) et sa copie où la température est celle de Paulin, la
    rosée gardée, l'humidité recalculée. Rend (mérignac, piste_a, remarques)."""
    dossier = cache.dossier("meteo")
    source = dossier / EPW_MERIGNAC
    if not source.exists():
        raise FileNotFoundError(f"{source} manque : le refaire par python verification/annee_mesuree.py (Bordeaux 2022)")
    en_tete, donnees = climats._type(source)
    instants = annee_mesuree.heures_utc(2022, climats._fuseau(en_tete))
    paulin = annee_mesuree.lire_stations(annee_mesuree.fichier_du_departement("33", 2022, dossier),
                                         instants)[PAULIN]["mesures"]["T"]
    sortie.mkdir(parents=True, exist_ok=True)
    merignac = sortie / "merignac_2022.epw"
    shutil.copyfile(source, merignac)
    lignes, interpolees, gardees, rosee_abaissee = [], 0, 0, 0
    for h, ligne in enumerate(donnees):
        t = paulin[h]
        if t is None:
            avant = next((k for k in range(h - 1, max(-1, h - 4), -1) if paulin[k] is not None), None)
            apres = next((k for k in range(h + 1, min(len(paulin), h + 4)) if paulin[k] is not None), None)
            if avant is not None and apres is not None and apres - avant <= annee_mesuree.TROU_INTERPOLE_MAX_H + 1:
                t = paulin[avant] + (paulin[apres] - paulin[avant]) * (h - avant) / (apres - avant)
                interpolees += 1
            else:
                t = float(ligne[climats.C_TEMPERATURE])
                gardees += 1
        rosee = float(ligne[climats.C_ROSEE])
        if rosee > t:
            rosee, rosee_abaissee = t, rosee_abaissee + 1
        nouvelle = list(ligne)
        nouvelle[climats.C_TEMPERATURE] = f"{t:.1f}"
        nouvelle[climats.C_ROSEE] = f"{rosee:.1f}"
        nouvelle[climats.C_HUMIDITE] = f"{min(100.0, max(1.0, _humidite(t, rosee))):.0f}"
        lignes.append(nouvelle)
    from rayflect.io import meteo
    piste = meteo.ecrire_epw(en_tete, lignes, "Rayflect, verification ilot_de_chaleur : temperature de "
                             "Bordeaux-Paulin (33063001), le reste de Merignac (33281001), 2022",
                             sortie / "paulin_2022.epw")
    remarques = [f"température de Paulin : {interpolees} h interpolées, {gardees} h gardées de Mérignac ; rosée de "
                 f"Mérignac gardée ({rosee_abaissee} h abaissées à la température), humidité recalculée"]
    return merignac, piste, remarques


def _etude(modele: str, epw: Path, climatisee: bool, chemin: Path) -> None:
    texte = modele.split("[lieu]")
    reste = texte[1].split("\n\n", 1)[1]
    entete = texte[0].replace("calculs_en_meme_temps = 2\n", "calculs_en_meme_temps = 2\n" + (
        "climatisation = true\n" if climatisee else ""))
    lieu = f"[lieu]\nlatitude = {LIEU_EPW[0]}\nlongitude = {LIEU_EPW[1]}\nmeteo = \"{epw.name}\"\n\n"
    if climatisee:
        reste = reste.split("\n# Fermés chaque nuit")[0] + "\n"
    chemin.write_text(entete + lieu + reste, encoding="utf-8")


def partie_4(dossier: Path) -> None:
    from rayflect.cli import main as rayflect

    merignac, piste, remarques = epw_piste_a(dossier)
    modele = (Path(__file__).resolve().parents[1] / "exemples" / "volets_roulants" / "etude.toml").read_text(
        encoding="utf-8")
    resultats = {}
    for nom, epw in (("mer", merignac), ("pau", piste)):
        for clim in (False, True):
            cle = f"{nom}_{'clim' if clim else 'vr'}"
            toml = dossier / f"{cle}.toml"
            _etude(modele, epw, clim, toml)
            sortie = dossier / f"s_{cle}"
            if not (sortie / "resultats.json").exists():
                with open(dossier / f"{cle}.log", "w", encoding="utf-8") as journal, \
                        contextlib.redirect_stdout(journal):
                    code = rayflect(["etude", str(toml), "--sortie", str(sortie)])
                if code:
                    raise RuntimeError(f"l'étude {cle} sort en erreur ({code})")
            resultats[cle] = json.loads((sortie / "resultats.json").read_text(encoding="utf-8"))

    _ecrire("\n## 7. Bordeaux 2022 dans EnergyPlus : tout de Mérignac, contre la température de Paulin (piste a)\n")
    for r in remarques:
        _ecrire(f"- {r}")
    t_m = [float(d[climats.C_TEMPERATURE]) for d in climats._type(merignac)[1]]
    t_p = [float(d[climats.C_TEMPERATURE]) for d in climats._type(piste)[1]]
    _ecrire(f"- dehors : DH > 26 °C {sum(max(0, t - 26) for t in t_m):.0f} (Mérignac) contre "
            f"{sum(max(0, t - 26) for t in t_p):.0f} (Paulin) ; moyenne annuelle {sum(t_m) / len(t_m):.2f} contre "
            f"{sum(t_p) / len(t_p):.2f} °C\n")
    _ecrire("| Résultat | Mérignac | Paulin (piste a) | écart |")
    _ecrire("|---|---|---|---|")
    for scenario in ("volets ouverts", "fermés la nuit", "fermés la nuit et à la chaleur"):
        for piece in ("0 | niveau 0 | entier", "1 | niveau 1 | entier"):
            a = resultats["mer_vr"]["confort_d_ete"]["pieces"][piece][scenario]["dh"]
            b = resultats["pau_vr"]["confort_d_ete"]["pieces"][piece][scenario]["dh"]
            _ecrire(f"| DH d'inconfort, {piece.split(' | ')[1]}, {scenario} | {a} | {b} | {_part(b, a)} |")
    for piece in ("0 | niveau 0 | entier", "1 | niveau 1 | entier"):
        a = resultats["mer_vr"]["heures_au_dessus_de_26"][piece]["volets ouverts"]
        b = resultats["pau_vr"]["heures_au_dessus_de_26"][piece]["volets ouverts"]
        _ecrire(f"| heures > 26 °C, {piece.split(' | ')[1]}, volets ouverts | {a} | {b} | {_part(b, a)} |")
    for cle, nom in (("chauffage_kwh", "chauffage (kWh), non climatisé"), ("froid_kwh", "froid (kWh), climatisé")):
        source = "vr" if cle == "chauffage_kwh" else "clim"
        a = resultats[f"mer_{source}"][cle]["volets ouverts"]
        b = resultats[f"pau_{source}"][cle]["volets ouverts"]
        _ecrire(f"| {nom}, volets ouverts | {a:.0f} | {b:.0f} | {_part(b, a)} |")


def main(argv: Sequence[str]) -> int:
    st = stations()
    partie_1(st)
    partie_2(st)
    partie_3(st)
    if "--epw" in argv:
        partie_4(Path(argv[argv.index("--epw") + 1]).resolve())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

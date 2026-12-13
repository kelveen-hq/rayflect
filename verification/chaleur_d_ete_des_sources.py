"""La chaleur d'été d'Open-Meteo contre les stations de Météo-France : 8 villes, 2020 à 2024 (suite du ticket 15).

La question et les résultats : verification/chaleur_d_ete_des_sources/LISEZMOI.md.

Ce script lit :
  - les données horaires de base de Météo-France (Licence Ouverte 2.0), un fichier par département et pour 2020 à
    2024, trouvé et gardé dans le cache par rayflect.io.annee_mesuree.fichier_du_departement ;
  - l'API d'archives d'Open-Meteo, gratuite, sans clé (CC BY 4.0, usage non commercial), température à 2 m seule, de
    mai à septembre : les demandes sont groupées (plusieurs points, plusieurs modèles par appel), gardées dans le cache,
    et espacées selon le poids que le service leur compte (600 par minute, un appel par point, par modèle et par
    tranche de 2 semaines [S : https://open-meteo.com/en/pricing]). Si le service répond qu'une limite est atteinte,
    le script s'arrête et le dit.

Parties :
  1. villes x années : station de centre, station de périphérie, Open-Meteo au point que Rayflect demande
     (les coordonnées du lieu à 4 décimales, era5_seamless, sans `elevation` ni `cell_selection`, comme
     climats.annee_reelle) et Open-Meteo au point de chaque station ;
  2. le biais moyen par heure du jour, de juin à août ;
  3. les modèles et réglages de l'archive, 3 villes, 2022 (et 2020 pour CERRA, qui s'arrête en juin 2021) ;
  4. era5 contre era5_seamless, au lieu, sur les 8 villes et les 5 ans.

Usage :
    python verification/chaleur_d_ete_des_sources.py            (tout, environ 10 min au 1er passage)
    python verification/chaleur_d_ete_des_sources.py --modeles  (les parties 3 et 4 seules)
"""

from __future__ import annotations

import datetime
import gzip
import hashlib
import json
import math
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rayflect import cache  # noqa: E402
from rayflect.io import annee_mesuree, climats, meteo  # noqa: E402

ARCHIVE = climats.ARCHIVE
ANNEES = (2020, 2021, 2022, 2023, 2024)
MOIS = (5, 6, 7, 8, 9)              # [H] la chaleur au-dessus de 26 °C tombe de mai à septembre
ETE = (6, 7, 8)
FUSEAU_H = 1                        # les jours en heure normale de la France
SEUILS = (26.0, 28.0)
POIDS_PAR_MINUTE = 600.0            # [S : https://open-meteo.com/en/pricing]

# Le lieu (la mairie, à 4 décimales, comme une étude donnée par ses coordonnées), les départements où chercher, et les
# 2 stations retenues : de centre-ville, et d'aéroport ou de périphérie (None : il n'y en a pas à moins de 25 km).
VILLES = (
    ("Bordeaux", 44.8378, -0.5792, ("33",), "33063001", "33281001"),        # Paulin, Mérignac
    ("Strasbourg", 48.5734, 7.7521, ("67",), "67482001", "67124001"),      # Botanique, Entzheim
    ("Marseille", 43.2965, 5.3698, ("13",), "13055001", "13054001"),       # Observatoire, Marignane
    ("Paris", 48.8566, 2.3522, ("75", "91"), "75114001", "91027002"),      # Montsouris, Orly
    ("Lyon", 45.7640, 4.8357, ("69",), "69123002", "69029001"),            # Tête d'Or, Bron
    ("Toulouse", 43.6047, 1.4442, ("31",), None, "31069001"),              # Blagnac
    ("Nantes", 47.2184, -1.5536, ("44",), "44109012", "44020001"),         # Nantes-Ville, Bouguenais
    ("Lille", 50.6292, 3.0573, ("59",), None, "59343001"),                 # Lesquin
)
VILLES_DES_MODELES = ("Bordeaux", "Strasbourg", "Marseille")
MODELES = ("era5_seamless", "era5", "era5_land", "best_match", "ecmwf_ifs")
MODELE_JUSQU_A_2021 = "cerra"


class LimiteAtteinte(RuntimeError):
    pass


# --- Les stations -------------------------------------------------------------------------------------------------

def stations(numeros: Sequence[str], departements: Sequence[str]) -> Dict[str, dict]:
    """Les températures horaires (UTC) de mai à septembre 2020 à 2024 des stations données, gardées dans le cache."""
    dossier = cache.dossier("meteo")
    cle = hashlib.sha1(json.dumps([sorted(numeros), sorted(departements)]).encode()).hexdigest()[:12]
    extrait = dossier / f"chaleur_stations_{cle}.json"
    if extrait.exists():
        return json.loads(extrait.read_text(encoding="utf-8"))
    voulus = set(numeros)
    rendu: Dict[str, dict] = {}
    for dep in departements:
        fichier = annee_mesuree.fichier_du_departement(dep, 2022, dossier)
        with gzip.open(fichier, "rt", encoding="latin-1", newline="") as f:
            colonnes = f.readline().rstrip("\r\n").split(";")
            rang = {nom: k for k, nom in enumerate(colonnes)}
            for ligne in f:
                champs = ligne.rstrip("\r\n").split(";")
                numero = champs[0]
                if numero not in voulus:
                    continue
                quand = champs[rang["AAAAMMJJHH"]]
                if int(quand[:4]) not in ANNEES or int(quand[4:6]) not in MOIS:
                    continue
                s = rendu.setdefault(numero, {"nom": champs[rang["NOM_USUEL"]].strip(),
                                              "latitude": float(champs[rang["LAT"]]),
                                              "longitude": float(champs[rang["LON"]]),
                                              "altitude_m": float(champs[rang["ALTI"]]), "T": {}})
                if champs[rang["T"]] != "":
                    s["T"][quand] = float(champs[rang["T"]])
    meteo.deposer(extrait, json.dumps(rendu).encode("utf-8"))
    return rendu


# --- Open-Meteo ---------------------------------------------------------------------------------------------------

def open_meteo(points: Sequence[Tuple[float, float]], annee: int, modeles: Sequence[str],
               reglages: Optional[dict] = None, mois=MOIS) -> List[dict]:
    """La température horaire (UTC) de chaque point et de chaque modèle, de mai à septembre de `annee`.
    Rend, par point : {"elevation", "latitude", "longitude", modele: {AAAAMMJJHH: °C}}."""
    reglages = dict(reglages or {})
    debut, fin = datetime.date(annee, mois[0], 1), datetime.date(annee, mois[-1] + 1, 1) - datetime.timedelta(days=1)
    parametres = {"latitude": ",".join(f"{p[0]:.4f}" for p in points),
                  "longitude": ",".join(f"{p[1]:.4f}" for p in points),
                  "start_date": debut.isoformat(), "end_date": fin.isoformat(), "hourly": "temperature_2m",
                  "timezone": "GMT", "models": ",".join(modeles), **reglages}
    cle = hashlib.sha1(json.dumps(parametres, sort_keys=True).encode()).hexdigest()[:16]
    fichier = cache.dossier("meteo") / f"chaleur_om_{cle}.json"
    if fichier.exists():
        brut = json.loads(fichier.read_text(encoding="utf-8"))
    else:
        poids = len(points) * len(modeles) * math.ceil(((fin - debut).days + 1) / 14.0)
        time.sleep(max(2.0, 1.2 * poids / POIDS_PAR_MINUTE * 60.0))     # [H] 20 % de marge sur la limite par minute
        requete = urllib.request.Request(f"{ARCHIVE}?{urllib.parse.urlencode(parametres)}",
                                         headers={"User-Agent": annee_mesuree.CLIENT})
        try:
            with urllib.request.urlopen(requete, timeout=300) as reponse:
                contenu = reponse.read()
        except urllib.error.HTTPError as erreur:
            texte = erreur.read()[:300]
            if erreur.code == 429:
                raise LimiteAtteinte(f"Open-Meteo : limite atteinte ({erreur.code}, {texte!r}) ; arrêt") from erreur
            raise RuntimeError(f"Open-Meteo refuse ({erreur.code}, {texte!r})") from erreur
        brut = json.loads(contenu)
        meteo.deposer(fichier, contenu)
    liste = brut if isinstance(brut, list) else [brut]
    rendu = []
    for un in liste:
        h = un["hourly"]
        cles = [t[:4] + t[5:7] + t[8:10] + t[11:13] for t in h["time"]]
        point = {"elevation": un.get("elevation"), "latitude": un.get("latitude"), "longitude": un.get("longitude")}
        for modele in modeles:
            serie = h.get(f"temperature_2m_{modele}", h.get("temperature_2m") if len(modeles) == 1 else None)
            point[modele] = {c: v for c, v in zip(cles, serie or []) if v is not None}
        rendu.append(point)
    return rendu


# --- Les indicateurs ----------------------------------------------------------------------------------------------

def _jour(cle: str) -> Tuple[datetime.date, int]:
    t = datetime.datetime(int(cle[:4]), int(cle[4:6]), int(cle[6:8]), int(cle[8:10])) + datetime.timedelta(hours=FUSEAU_H)
    return t.date(), int(cle[8:10])


def indicateurs(serie: Dict[str, float], annee: int, heures: Optional[set] = None) -> dict:
    """Degrés-heures de mai à septembre ; moyenne des maximales et des minimales, jours à 30 °C, nuits au-dessus de
    20 °C de juin à août (jours en heure normale, complets seulement). `heures` : ne garder que celles-ci."""
    valeurs = {c: v for c, v in serie.items() if c[:4] == str(annee) and (heures is None or c in heures)}
    rendu = {f"dh{s:.0f}": sum(max(0.0, v - s) for v in valeurs.values()) for s in SEUILS}
    jours: Dict[datetime.date, List[float]] = {}
    for c, v in valeurs.items():
        d, _ = _jour(c)
        if d.month in ETE and d.year == annee:
            jours.setdefault(d, []).append(v)
    complets = [v for v in jours.values() if len(v) == 24]
    rendu["jours"] = len(complets)
    rendu["tmax"] = sum(max(v) for v in complets) / len(complets) if complets else float("nan")
    rendu["tmin"] = sum(min(v) for v in complets) / len(complets) if complets else float("nan")
    rendu["j30"] = sum(1 for v in complets if max(v) >= 30.0)
    rendu["n20"] = sum(1 for v in complets if min(v) > 20.0)
    rendu["heures"] = len(valeurs)
    return rendu


def biais_par_heure(a: Dict[str, float], b: Dict[str, float]) -> List[float]:
    """La moyenne de a - b par heure UTC, de juin à août, sur les heures communes."""
    sommes, n = [0.0] * 24, [0] * 24
    for c, v in a.items():
        if int(c[4:6]) in ETE and c in b:
            h = int(c[8:10])
            sommes[h] += v - b[c]
            n[h] += 1
    return [s / k if k else float("nan") for s, k in zip(sommes, n)]


def ecart(a: Dict[str, float], b: Dict[str, float]) -> Tuple[float, float, float]:
    """Biais, écart quadratique et corrélation de a contre b, de juin à août, sur les heures communes."""
    paires = [(v, b[c]) for c, v in a.items() if int(c[4:6]) in ETE and c in b]
    n = len(paires)
    ma, mb = sum(p[0] for p in paires) / n, sum(p[1] for p in paires) / n
    eqm = math.sqrt(sum((x - y) ** 2 for x, y in paires) / n)
    cov = sum((x - ma) * (y - mb) for x, y in paires)
    r = cov / math.sqrt(sum((x - ma) ** 2 for x, _ in paires) * sum((y - mb) ** 2 for _, y in paires))
    return ma - mb, eqm, r


def _ligne(nom: str, i: dict) -> str:
    return (f"| {nom} | {i['dh26']:.0f} | {i['dh28']:.0f} | {i['tmax']:.1f} | {i['tmin']:.1f} | {i['j30']} | "
            f"{i['n20']} |")


# --- Les parties --------------------------------------------------------------------------------------------------

def partie_1_et_2() -> None:
    numeros = [n for v in VILLES for n in v[4:6] if n]
    deps = sorted({d for v in VILLES for d in v[3]})
    st = stations(numeros, deps)
    points = [(v[1], v[2]) for v in VILLES] + [(st[n]["latitude"], st[n]["longitude"]) for n in numeros]
    par_annee = {a: open_meteo(points, a, ("era5_seamless",)) for a in ANNEES}
    om_lieu = {v[0]: {} for v in VILLES}
    om_station = {n: {} for n in numeros}
    for a in ANNEES:
        for k, v in enumerate(VILLES):
            om_lieu[v[0]].update(par_annee[a][k]["era5_seamless"])
        for k, n in enumerate(numeros):
            om_station[n].update(par_annee[a][len(VILLES) + k]["era5_seamless"])

    print("\n## Les points et les stations\n")
    print("| Ville | Lieu demandé | Maille rendue par Open-Meteo | Altitude d'Open-Meteo (m) | Station de centre | "
          "Station de périphérie |")
    print("|---|---|---|---|---|---|")
    for k, v in enumerate(VILLES):
        rendu = par_annee[2022][k]

        def dire(n):
            if not n:
                return "aucune"
            s, i = st[n], numeros.index(n)
            d = annee_mesuree.distance_km(v[1], v[2], s["latitude"], s["longitude"])
            alt_om = par_annee[2022][len(VILLES) + i]["elevation"]
            attendues = sum(24 * ((datetime.date(a, 10, 1) - datetime.date(a, 5, 1)).days) for a in ANNEES)
            manque = attendues - len(s["T"])
            return (f"{s['nom']} ({n}), {d:.1f} km, {s['altitude_m']:.0f} m (Open-Meteo à son point : "
                    f"{alt_om:.0f} m), {manque} h manquantes")
        print(f"| {v[0]} | {v[1]}, {v[2]} | {rendu['latitude']:.3f}, {rendu['longitude']:.3f} | "
              f"{rendu['elevation']:.0f} | {dire(v[4])} | {dire(v[5])} |")

    print("\n## Villes x années, de mai à septembre (degrés-heures) et de juin à août (le reste)\n")
    print("Sources : C = station de centre, P = station de périphérie, OM = Open-Meteo au lieu (comme Rayflect), "
          "OM(P) = Open-Meteo au point de la station de périphérie.\n")
    print("| Ville, année, source | DH > 26 °C | DH > 28 °C | Tmax moy. JJA | Tmin moy. JJA | Jours à 30 °C ou plus | "
          "Nuits > 20 °C |")
    print("|---|---|---|---|---|---|---|")
    cumul: Dict[str, Dict[str, float]] = {}
    for v in VILLES:
        for a in ANNEES:
            sources = []
            if v[4]:
                sources.append(("C", st[v[4]]["T"]))
            if v[5]:
                sources.append(("P", st[v[5]]["T"]))
            sources.append(("OM", om_lieu[v[0]]))
            if v[5]:
                sources.append(("OM(P)", om_station[v[5]]))
            for nom, serie in sources:
                i = indicateurs(serie, a)
                print(_ligne(f"{v[0]} {a} {nom}", i))
                c = cumul.setdefault(f"{v[0]}|{nom}", {"dh26": 0.0, "dh28": 0.0})
                c["dh26"] += i["dh26"]
                c["dh28"] += i["dh28"]

    print("\n## Rapport des degrés-heures au-dessus de 26 °C, cumulés sur 2020 à 2024\n")
    print("| Ville | C | P | OM | OM / C | OM / P | OM(P) / P |")
    print("|---|---|---|---|---|---|---|")
    for v in VILLES:
        def dh(nom):
            return cumul.get(f"{v[0]}|{nom}", {}).get("dh26")
        c, p, om, omp = dh("C"), dh("P"), dh("OM"), dh("OM(P)")
        print(f"| {v[0]} | {c or 0:.0f} | {p or 0:.0f} | {om:.0f} | {om / c if c else float('nan'):.2f} | "
              f"{om / p if p else float('nan'):.2f} | {omp / p if p else float('nan'):.2f} |")

    print("\n## Biais par heure du jour, juin à août 2020 à 2024 (°C, Open-Meteo moins station, heure UTC)\n")
    entete = " | ".join(f"{h} h" for h in range(0, 24, 2))
    print(f"| Comparaison | {entete} | moyenne | EQM | r |")
    print("|---|" + "---|" * 15)
    for v in VILLES:
        for nom, a_, b_ in (("OM - C", om_lieu[v[0]], st[v[4]]["T"] if v[4] else None),
                            ("OM - P", om_lieu[v[0]], st[v[5]]["T"] if v[5] else None),
                            ("OM(P) - P", om_station[v[5]] if v[5] else None, st[v[5]]["T"] if v[5] else None)):
            if a_ is None or b_ is None:
                continue
            b = biais_par_heure(a_, b_)
            moyenne, eqm, r = ecart(a_, b_)
            print(f"| {v[0]} {nom} | " + " | ".join(f"{b[h]:+.1f}" for h in range(0, 24, 2))
                  + f" | {moyenne:+.2f} | {eqm:.2f} | {r:.3f} |")


def partie_3() -> None:
    villes = [v for v in VILLES if v[0] in VILLES_DES_MODELES]
    numeros = [n for v in villes for n in v[4:6] if n]
    st = stations([n for v in VILLES for n in v[4:6] if n], sorted({d for v in VILLES for d in v[3]}))
    points = [(st[n]["latitude"], st[n]["longitude"]) for n in numeros]
    essais = [(m, 2022, (m,), None) for m in MODELES]
    essais += [
        ("era5_seamless, elevation=nan (maille, sans correction)", 2022, ("era5_seamless",),
         {"elevation": ",".join(["nan"] * len(numeros))}),
        ("era5_seamless, cell_selection=nearest", 2022, ("era5_seamless",), {"cell_selection": "nearest"}),
        ("era5_seamless, elevation = altitude de la station", 2022, ("era5_seamless",),
         {"elevation": ",".join(f"{st[n]['altitude_m']:.0f}" for n in numeros)}),
        ("era5_seamless (2020)", 2020, ("era5_seamless",), None),
        (MODELE_JUSQU_A_2021 + " (2020)", 2020, (MODELE_JUSQU_A_2021,), None)]
    print("\n## Modèles et réglages de l'archive, au point de chaque station, juin à août\n")
    print("| Essai | Station | Altitude rendue (m) | Biais (°C) | EQM (°C) | r | DH > 26 °C (station) | "
          "Tmax moy. (station) | Tmin moy. (station) |")
    print("|---|---|---|---|---|---|---|---|---|")
    for nom, annee, modeles, reglages in essais:
        try:
            rendus = open_meteo(points, annee, modeles, reglages)
        except RuntimeError as erreur:
            print(f"| {nom} | refusé : {erreur} | | | | | | | |")
            continue
        for k, n in enumerate(numeros):
            serie = rendus[k][modeles[0]]
            if not serie:
                print(f"| {nom} | {st[n]['nom']} | aucune donnée | | | | | | |")
                continue
            de_l_annee = {c: v for c, v in st[n]["T"].items() if c[:4] == str(annee)}
            biais, eqm, r = ecart(serie, de_l_annee)
            i, j = indicateurs(serie, annee), indicateurs(st[n]["T"], annee)
            print(f"| {nom} | {st[n]['nom']} | {rendus[k]['elevation']:.0f} | {biais:+.2f} | {eqm:.2f} | {r:.3f} | "
                  f"{i['dh26']:.0f} ({j['dh26']:.0f}) | {i['tmax']:.1f} ({j['tmax']:.1f}) | "
                  f"{i['tmin']:.1f} ({j['tmin']:.1f}) |")


def partie_4() -> None:
    """era5 (0,25°) contre era5_seamless (la température d'ERA5-Land, 0,1°) sur toutes les villes et toutes les années,
    au lieu que Rayflect demande : le seul autre modèle de l'archive qui couvre 1940 à aujourd'hui."""
    numeros = [n for v in VILLES for n in v[4:6] if n]
    st = stations(numeros, sorted({d for v in VILLES for d in v[3]}))
    points = [(v[1], v[2]) for v in VILLES]
    series = {m: {v[0]: {} for v in VILLES} for m in ("era5_seamless", "era5")}
    for a in ANNEES:
        for m in series:
            # era5_seamless : la même demande que la partie 1 (le lieu, puis les stations), déjà dans le cache.
            pts = points + [(st[n]["latitude"], st[n]["longitude"]) for n in numeros] if m == "era5_seamless" else points
            rendus = open_meteo(pts, a, (m,))
            for k, v in enumerate(VILLES):
                series[m][v[0]].update(rendus[k][m])
    print("\n## era5 contre era5_seamless au lieu, 2020 à 2024 : degrés-heures cumulés et écart horaire de juin à août\n")
    print("| Ville | DH > 26 °C : C | P | era5_seamless | era5 | EQM contre P : era5_seamless | era5 | "
          "biais contre P : era5_seamless | era5 |")
    print("|---|---|---|---|---|---|---|---|---|")
    for v in VILLES:
        def dh(serie):
            return sum(indicateurs(serie, a)["dh26"] for a in ANNEES)
        c = f"{dh(st[v[4]]['T']):.0f}" if v[4] else "aucune"
        p_ = st[v[5]]["T"]
        es, e5 = ecart(series["era5_seamless"][v[0]], p_), ecart(series["era5"][v[0]], p_)
        print(f"| {v[0]} | {c} | {dh(p_):.0f} | {dh(series['era5_seamless'][v[0]]):.0f} | "
              f"{dh(series['era5'][v[0]]):.0f} | {es[1]:.2f} | {e5[1]:.2f} | {es[0]:+.2f} | {e5[0]:+.2f} |")


def main(argv: Sequence[str]) -> int:
    try:
        if "--modeles" not in argv:
            partie_1_et_2()
        partie_3()
        partie_4()
    except LimiteAtteinte as erreur:
        print(f"\nARRÊT : {erreur}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

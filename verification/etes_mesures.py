"""Les étés mesurés de Loughborough, les contrôles sur les données seules, avant tout calcul EnergyPlus.

Le plan du cas est `verification/etes_mesures/LISEZMOI.md` ; ce script en joue la partie 5 et rien d'autre : ni
modèle Honeybee, ni EnergyPlus, ni étude Rayflect.

LES SOURCES (licence CC BY 4.0 toutes les 2) :
  - 2017 : B.M. Roberts, D. Allinson et K.J. Lomas, « Prediction of overheating in synthetically occupied UK homes:
    dataset for validating dynamic thermal models of buildings », Loughborough University, DOI 10.17028/rd.lboro.8094575
    (version 2) ; « guide 2019 » ci-dessous : « Guidance for modellers », version 1 du 20/06/2019 ;
  - 2021 : B.M. Roberts, D. Allinson, B. Abel et K.J. Lomas, « Measured indoor temperature, weather, infiltration, and
    ventilation in synthetically occupied test houses: summer 2021, UK », DOI 10.17028/rd.lboro.19308299 (version 2) ;
    « guide 2022 » ci-dessous : « IMPROVE Guidance for modellers », version 2.0 du 16/05/2022.
LES DONNÉES NE SONT PAS DANS LE DÉPÔT : elles se rangent dans `verification/meteo/loughborough/` (dossier ignoré par
Git), `dl2017/` et `dl2021/`, ou le dossier se donne en argument.

CE QUE LE SCRIPT CONTRÔLE (plan, partie 5) :
  1. les périodes et les trous de chaque sonde, contre les dates du tableau 4 du guide 2022 ;
  2. l'horloge : les apports mesurés de la maison East contre leur horaire écrit (tableau 2 du guide 2022, heure
     d'été britannique) ; le global de la météo contre le soleil (centre de gravité des jours clairs, et décalage qui
     accorde le mieux le global au ciel clair) ; la même chose sur la station de 2017, minute par minute ;
  3. la cohérence des sondes : globe contre air, les 4 coins et les 3 hauteurs de la grande chambre avant, les 2
     globes de cette chambre, l'écart entre les pièces d'un niveau, le poids des aires dans la moyenne d'un niveau,
     l'écart entre les 2 maisons et avec le comble ;
  4. le bilan de la météo : global contre ciel clair (Ineichen, turbidité de Linke climatologique, pvlib), heures du
     soir mises à 0, diffus, température, humidité, vent, valeurs figées ;
  5. 2 contrôles de la description, à la main : le U du mur creux tiré de ses couches contre le U mesuré, et
     l'infiltration que Rayflect tirerait du n50 contre celle du gaz traceur ;
puis il écrit, dans le dossier des données (hors dépôt), les températures mesurées ramenées aux niveaux et les 2
fichiers météo EPW du calcul (décidés le 18/12/2026, plan partie 6) : `loughborough_2021.epw`, le fichier publié à
l'heure remise d'aplomb (la base), et `loughborough_2021_soir_comble.epw` (la variante). Le calcul EnergyPlus est
dans `verification/etes_mesures_calcul.py`.

Usage :
    python verification/etes_mesures.py [dossier loughborough]
"""

from __future__ import annotations

import csv
import datetime as dt
import math
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from maisons_jumelles import date_excel, lire_xlsx  # noqa: E402    le lecteur de classeurs sans openpyxl

RACINE = Path(__file__).resolve().parents[1]
DOSSIER_DEFAUT = RACINE / "verification" / "meteo" / "loughborough"
DOI_2017 = "10.17028/rd.lboro.8094575 (version 2)"
DOI_2021 = "10.17028/rd.lboro.19308299 (version 2)"
FICHIERS_2021 = ("West_AT_hourly.csv", "West_BG_hourly.csv", "West_ST_hourly.csv", "East_AT_hourly.csv",
                 "East_BG_hourly.csv", "East_ST_hourly.csv", "East_IHG_hourly.csv", "Weather_hourly.csv")
FICHIERS_2017 = ("MeasuredTemperature_16Jun-6Jul_2017.xlsx", "Weather_16Jun-6Jul_2017.xlsx")

LATITUDE, LONGITUDE = 52.771071, -1.224264          # [S : guide 2019, chap. 1, p. 4]
ALTITUDE_M = 50.0                                   # [S : guide 2019, fig. 1.6, cotes de 47,9 à 50,3 m autour du site]
PRESSION_HPA = 1007.3                               # [D : atmosphère normalisée à 50 m ; aucune pression dans le fichier]
AZIMUT_AVANT_DEG = 160.0                            # [S : guide 2019, p. 4, la façade avant regarde au 160°]
SEUIL_C = 26.0                                      # [H : plan, partie 6]
INCERTITUDE_SONDE_K = 0.3                           # globe et air [S : guide 2022, tableau 3]

# Les niveaux de chaque maison : les globes (BG) et les sondes d'air (U) au centre des pièces, à 1,1 m [S : guide
# 2022, tableau 4], et le poids de chaque pièce, son aire au sol prise au rectangle qui l'enveloppe sur le plan de la
# maison West, sans la baie ni le conduit de cheminée [D : Internal_Ground.dxf et Internal_First.dxf, cotes en m ;
# l'échelle vérifiée sur la baie du séjour, 2,13 m sur le plan pour 2 130 mm au guide 2019, p. 12]. La maison
# East est le miroir de la West [S : guide 2019, plans] : mêmes poids [H].
PIECES = {
    "rez-de-chaussée": (("living", 14.96), ("dining", 15.25), ("kitchen", 5.66), ("hall", 9.23)),
    "étage": (("frontbedroom", 15.04), ("rearbedroom", 15.34), ("singlebedroom", 4.05), ("bathroom", 3.68),
              ("landing", 6.62)),
    "comble": (("loft", 1.0),),
}
CODES = {   # pièce : (globe West, air West, globe East, air East) [S : guide 2022, tableau 4]
    "living": ("BG02", "U01", "BG42", "U41"), "dining": ("BG08", "U07", "BG48", "U47"),
    "kitchen": ("BG10", "U09", "BG50", "U49"), "hall": ("BG12", "U11", "BG52", "U51"),
    "frontbedroom": ("BG20", "U13", "BG60", "U53"), "rearbedroom": ("BG28", "U27", "BG71", "U70"),
    "singlebedroom": ("BG34", "U33", "BG80", "U79"), "bathroom": ("BG36", "U35", "BG82", "U81"),
    "landing": ("BG38", "U37", "BG84", "U83"), "loft": ("BG40", "U39", "BG87", "U86"),
}
# Les dates de début de chaque sonde au tableau 4 du guide 2022 (jour/mois 2021), quand ce n'est pas le 01/05.
DEBUTS_TABLEAU_4 = {"U14": (30, 5), "U15": (30, 5), "U16": (30, 5), "U17": (30, 5), "U18": (30, 5), "U19": (30, 5),
                    "U54": (30, 5), "U55": (30, 5), "U56": (30, 5), "U57": (30, 5), "U58": (30, 5), "U59": (30, 5),
                    "BG21": (29, 5), "BG61": (28, 5), "U35": (30, 5), "U37": (30, 5), "BG38": (29, 5),
                    "U83": (30, 5), "BG84": (28, 5)}
# La période qui portera le verdict (plan, partie 6) : du 01/06/2021 à 0 h au 30/09/2021 à 24 h, heure d'été, toutes
# les sondes des niveaux en place.
VERDICT = (dt.datetime(2021, 6, 1, 0), dt.datetime(2021, 10, 1, 0))

# L'horaire des apports de la maison East [S : guide 2022, tableau 2, heure d'été] : la puissance moyenne mesurée du
# séjour change à 9 h (45 -> 213 W), 18 h (213 -> 407 W), 22 h (407 -> 60 W) et 0 h (60 -> 45 W).
CHANGEMENTS_SEJOUR_H = (0, 9, 18, 22)


# --------------------------------------------------------------------------------------------------------------
# Lecture
# --------------------------------------------------------------------------------------------------------------
def _nombre(texte):
    texte = (texte or "").strip()
    if texte.upper() in ("", "NA", "NAN"):
        return None
    return float(texte)


def lire_csv_2021(chemin: Path) -> dict:
    """{"dates": [datetime naïve, l'étiquette du fichier], "colonnes": {nom: [float ou None]}, "zeros": {nom: n},
    "na": {nom: n}}. Un 0 exact est compté à part et pris pour une absence : aucune pièce n'est à 0 °C en été, et le
    fichier en met à la 1re heure des sondes posées plus tard (lu dans les fichiers)."""
    with open(chemin, encoding="utf-8-sig", newline="") as flux:
        lignes = list(csv.reader(flux))
    noms = lignes[0][1:]
    rendu = {"dates": [], "colonnes": {n: [] for n in noms}, "zeros": dict.fromkeys(noms, 0), "na": dict.fromkeys(noms, 0)}
    for ligne in lignes[1:]:
        rendu["dates"].append(dt.datetime.strptime(ligne[0][:19], "%Y-%m-%dT%H:%M:%S"))
        for nom, texte in zip(noms, ligne[1:]):
            v = _nombre(texte)
            if v is None:
                rendu["na"][nom] += 1
            elif v == 0.0 and "IHG" not in chemin.name:
                rendu["zeros"][nom] += 1
                v = None
            rendu["colonnes"][nom].append(v)
    return rendu


def lire_meteo_2021(chemin: Path) -> dict:
    """La météo compilée de 2021 : la ligne k (« Year Hour ») est la k-ième heure depuis le 01/01/2021 à 0 h, à
    l'horloge du fichier ; la date écrite perd 1 minute à partir de la ligne 101 (arrondi, lu dans le fichier) et
    n'est donc pas lue."""
    with open(chemin, encoding="utf-8-sig", newline="") as flux:
        lignes = list(csv.reader(flux))
    entete = lignes[0]
    colonnes = {"global": 2, "diffus": 3, "nebulosite": 4, "temperature": 5, "humidite": 6, "vent": 7, "direction": 8}
    rendu = {"dates": [], "ecrites": [], **{n: [] for n in colonnes}, "entete": entete}
    for ligne in lignes[1:]:
        rendu["dates"].append(dt.datetime(2021, 1, 1) + dt.timedelta(hours=int(ligne[0]) - 1))
        rendu["ecrites"].append(ligne[1].strip())
        for nom, k in colonnes.items():
            rendu[nom].append(_nombre(ligne[k]))
    return rendu


def colonne(table: dict, code: str):
    """La colonne dont le nom commence par `code` suivi de « _ »."""
    noms = [n for n in table["colonnes"] if n.split("_")[0] == code]
    if len(noms) != 1:
        raise KeyError(f"sonde {code} : {len(noms)} colonnes trouvées")
    return noms[0], table["colonnes"][noms[0]]


# --------------------------------------------------------------------------------------------------------------
# Outils
# --------------------------------------------------------------------------------------------------------------
def moyenne(valeurs):
    v = [x for x in valeurs if x is not None]
    return statistics.fmean(v) if v else float("nan")


def centile(valeurs, p):
    v = sorted(x for x in valeurs if x is not None)
    if not v:
        return float("nan")
    return v[min(len(v) - 1, max(0, round(p / 100.0 * (len(v) - 1))))]


def niveau(table: dict, maison: str, nom_niveau: str, genre: str = "BG", poids: bool = True):
    """La moyenne du niveau heure par heure (pondérée par les aires, ou simple), None dès qu'une pièce manque."""
    rang = {("West", "BG"): 0, ("West", "U"): 1, ("East", "BG"): 2, ("East", "U"): 3}[(maison, genre)]
    series = [(colonne(table, CODES[p][rang])[1], a if poids else 1.0) for p, a in PIECES[nom_niveau]]
    rendu = []
    for k in range(len(table["dates"])):
        vals = [(s[k], a) for s, a in series]
        rendu.append(None if any(v is None for v, _ in vals) else sum(v * a for v, a in vals) / sum(a for _, a in vals))
    return rendu


def dans_verdict(t: dt.datetime) -> bool:
    return VERDICT[0] <= t < VERDICT[1]


def _f(x, n=2):
    return "n.d." if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.{n}f}".replace(".", ",")


# --------------------------------------------------------------------------------------------------------------
# 1. Périodes et trous
# --------------------------------------------------------------------------------------------------------------
def controle_periodes(tables: dict) -> None:
    print("\n1. PÉRIODES ET TROUS (fichiers horaires de 2021)")
    for nom, table in tables.items():
        dates = table["dates"]
        pas = {dates[k + 1] - dates[k] for k in range(len(dates) - 1)}
        print(f"  {nom} : {len(dates)} heures, du {dates[0]:%d/%m %H:%M} au {dates[-1]:%d/%m %H:%M} (étiquettes), "
              f"pas {', '.join(str(p) for p in sorted(pas))}")
        for col, serie in table["colonnes"].items():
            valides = [k for k, v in enumerate(serie) if v is not None]
            code = col.split("_")[0]
            if not valides:
                print(f"    {col} : aucune valeur")
                continue
            premier, dernier = dates[valides[0]], dates[valides[-1]]
            trous = sum(1 for k in range(valides[0], valides[-1] + 1) if serie[k] is None)
            attendu = DEBUTS_TABLEAU_4.get(code)
            ecart = ""
            if attendu and (premier.day, premier.month) != attendu:
                ecart = f" ; tableau 4 : début le {attendu[0]:02d}/{attendu[1]:02d}"
            elif not attendu and code[0] in "UB" and premier.date() != dt.date(2021, 5, 1):
                ecart = " ; tableau 4 : début le 01/05"
            n_zero, n_na = table["zeros"].get(col, 0), table["na"].get(col, 0)
            if trous or ecart or premier.date() != dt.date(2021, 5, 1) or n_zero:
                print(f"    {col} : {len(valides)} valeurs, du {premier:%d/%m %H:%M} au {dernier:%d/%m %H:%M}, "
                      f"{trous} heures manquantes entre les 2, {n_zero} zéros pris pour absents, {n_na} NA{ecart}")
    # Les niveaux complets dans la période du verdict
    print("  Niveaux complets (toutes les pièces) dans la période du verdict, 01/06 au 30/09 (2 928 heures) :")
    for maison in ("West", "East"):
        for genre in ("BG", "U"):
            table = tables[f"{maison}_{'BG' if genre == 'BG' else 'AT'}_hourly.csv"]
            for nom_niveau in PIECES:
                serie = niveau(table, maison, nom_niveau, genre)
                n = sum(1 for t, v in zip(table["dates"], serie) if dans_verdict(t) and v is not None)
                manque = [t for t, v in zip(table["dates"], serie) if dans_verdict(t) and v is None]
                dit = f", manquent du {manque[0]:%d/%m %H:%M} au {manque[-1]:%d/%m %H:%M}" if manque else ""
                print(f"    {maison} {genre:2s} {nom_niveau:15s} : {n} heures{dit}")


# --------------------------------------------------------------------------------------------------------------
# 2. L'horloge
# --------------------------------------------------------------------------------------------------------------
def controle_horloge_apports(ihg: dict) -> dict:
    """L'heure d'étiquette où la puissance du séjour East change, contre l'horaire écrit (heure d'été)."""
    print("\n2a. L'HORLOGE DES MESURES INTÉRIEURES : les apports du séjour East contre leur horaire écrit")
    nom, serie = colonne(ihg, "living")
    par_heure = {h: moyenne([v for t, v in zip(ihg["dates"], serie) if t.hour == h]) for h in range(24)}
    sauts = sorted(range(24), key=lambda h: -abs(par_heure[h] - par_heure[(h - 1) % 24]))[:4]
    print("  puissance moyenne du séjour par heure d'étiquette (W) : "
          + " ".join(f"{h}:{par_heure[h]:.0f}" for h in range(24)))
    print(f"  les 4 plus grands sauts tombent aux étiquettes {sorted(sauts)} ; horaire écrit : {list(CHANGEMENTS_SEJOUR_H)} "
          f"(heure d'été, guide 2022, tableau 2)")
    decalage = 0 if sorted(sauts) == list(CHANGEMENTS_SEJOUR_H) else None
    print("  => les étiquettes des fichiers intérieurs sont en HEURE D'ÉTÉ (BST), début d'heure, malgré le « Z » "
          "qui les dit en temps universel" if decalage == 0 else "  => l'horloge des étiquettes ne suit pas l'horaire écrit")
    return {"decalage_h": decalage, "par_heure": par_heure}


def _ciel_clair(instants_utc):
    import pandas as pd
    import pvlib

    lieu = pvlib.location.Location(LATITUDE, LONGITUDE, tz="UTC", altitude=ALTITUDE_M)
    index = pd.DatetimeIndex(instants_utc).tz_localize("UTC")
    ciel = lieu.get_clearsky(index, model="ineichen")
    hauteur = lieu.get_solarposition(index)["apparent_elevation"].to_numpy()
    return ciel["ghi"].to_numpy(), hauteur


def controle_horloge_meteo(meteo: dict) -> dict:
    """Le global de la météo de 2021 contre le soleil. Les étiquettes lues comme des débuts d'heure en temps universel
    (GMT) : un décalage de 0 dit que c'est juste ; -60, que le fichier est à l'heure d'été ; -120, à 2 heures."""
    from rayflect.io import meteo_mesuree

    print("\n2b. L'HORLOGE DE LA MÉTÉO DE 2021 : le global contre le soleil (mai à septembre)")
    ete = [k for k, t in enumerate(meteo["dates"]) if 5 <= t.month <= 9]
    dates = [meteo["dates"][k] for k in ete]
    g = [meteo["global"][k] for k in ete]
    d = [meteo["diffus"][k] for k in ete]
    calage = meteo_mesuree.calage_de_l_heure(dates, g, d, LATITUDE, LONGITUDE, 0.0, 60.0)
    if calage["decalage_min"] is not None:
        print(f"  centre de gravité du global de {len(calage['jours'])} jours clairs (diffus <= 30 % du global) : "
              f"{calage['decalage_min']:+.0f} min après le midi solaire en temps universel, étiquettes prises telles "
              f"quelles (de {calage['min']:+.0f} à {calage['max']:+.0f}) ; attendu -30 pour des débuts d'heure en "
              f"temps universel, +30 pour des débuts d'heure en heure d'été, +90 pour des fins d'heure en heure d'été")
    # Le décalage qui accorde le mieux le global au ciel clair
    import numpy as np

    gg = np.array(g, dtype=float)
    meilleur = None
    print("  décalage appliqué aux étiquettes (min) : corrélation avec le ciel clair ; heures de ciel clair > 150 W/m² "
          "où le global vaut 0 ; heures de nuit où le global dépasse 5 W/m²")
    resultats = {}
    for decalage in range(-180, 61, 30):
        instants = [t + dt.timedelta(minutes=30 + decalage) for t in dates]
        cc, _ = _ciel_clair(instants)
        ok = (cc > 50) & (gg > 0)
        r = float(np.corrcoef(gg[ok], cc[ok])[0, 1])
        zeros = int(((cc > 150) & (gg == 0)).sum())
        nuit = int(((cc < 1) & (gg > 5)).sum())
        resultats[decalage] = (r, zeros, nuit)
        print(f"    {decalage:+5d} : {_f(r, 3)} ; {zeros} ; {nuit}")
        if meilleur is None or r > resultats[meilleur][0]:
            meilleur = decalage
    print(f"  => meilleur accord à {meilleur:+d} min : la valeur étiquetée H couvre l'heure de H - 1 à H en heure "
          f"d'été (-120 : fin d'heure, heure d'été) ; le guide 2022 (p. 14, §4) dit début d'heure : 1 h d'écart avec les "
          f"fichiers intérieurs, dont l'horloge (2a) suit le début d'heure")
    # Le soir mis à 0 : au meilleur décalage, les heures de ciel clair > 100 W/m² où le global vaut 0, par heure
    instants = [t + dt.timedelta(minutes=30 + meilleur) for t in dates]
    cc, hauteur = _ciel_clair(instants)
    zero_par_heure = {}
    for t, c, v in zip(dates, cc, gg):
        if c > 100 and v == 0:
            zero_par_heure[t.hour] = zero_par_heure.get(t.hour, 0) + 1
    premiers = {}
    for t, v in zip(dates, gg):
        if v > 0:
            j = premiers.setdefault(t.date(), [t.hour, t.hour])
            j[0], j[1] = min(j[0], t.hour), max(j[1], t.hour)
    debuts = sorted({a for a, _ in premiers.values()})
    fins = sorted({b for _, b in premiers.values()})
    print(f"  au meilleur décalage, heures de ciel clair > 100 W/m² où le global vaut 0, par étiquette : "
          f"{dict(sorted(zero_par_heure.items()))}")
    print(f"  1re et dernière étiquette où le global est > 0, sur les jours de mai à septembre : débuts {debuts}, "
          f"fins {fins}")
    perdu = sum(c for t, c, v in zip(dates, cc, gg) if t.hour >= 20 and v == 0)
    print(f"  le soir coupé : ciel clair des heures étiquetées 20 h et plus où le global vaut 0, {_f(perdu / 1000, 1)} "
          f"kWh/m² sur mai à septembre, {_f(100 * perdu / cc.sum(), 1)} % du ciel clair de la période")
    return {"calage": calage, "meilleur_min": meilleur, "accords": resultats, "zero_par_heure": zero_par_heure}


def controle_meteo_2017(dossier: Path) -> None:
    """La station du campus en 2017 (minute par minute) : son horloge, son global contre le ciel clair, et la
    température de la station des maisons."""
    from rayflect.io import meteo_mesuree

    print("\n2c et 4b. LA MÉTÉO DE 2017 (station ABCE du campus, minute par minute ; station des maisons pour l'air)")
    chemin = dossier / "dl2017" / "Weather_16Jun-6Jul_2017.xlsx"
    lignes = lire_xlsx(chemin, "1. Weather (16 Jun to 6 Jul)")
    entete = lignes[0]
    lettre = {nom: k for k, nom in entete.items()}
    dates, g, d, air, rh, pression = [], [], [], {}, [], []
    for ligne in lignes[2:]:
        if "A" not in ligne:
            continue
        t = date_excel(ligne["A"])
        gv, dv = _nombre(ligne.get(lettre["Total(SPN1).Avg1"])), _nombre(ligne.get(lettre["Diffuse(SPN1).Avg1"]))
        dates.append(t)
        g.append(gv)
        d.append(dv)
        if lettre["AirTemp"] in ligne:
            air[t] = _nombre(ligne[lettre["AirTemp"]])
            rh.append(_nombre(ligne.get(lettre["RH"])))
            pression.append(_nombre(ligne.get(lettre["Pressure"])))
    print(f"  {len(dates)} minutes, du {dates[0]:%d/%m/%Y %H:%M} au {dates[-1]:%d/%m/%Y %H:%M} ; {len(air)} relevés "
          f"de 10 minutes (air, humidité, pression, vent)")
    p = [x for x in pression if x is not None]
    print(f"  pression : de {min(p):.0f} à {max(p):.0f} hPa, médiane {statistics.median(p):.0f} ; "
          f"{sum(1 for x in p if x < 950)} relevés sous 950 hPa")
    h = [x for x in rh if x is not None]
    print(f"  humidité : de {min(h):.0f} à {max(h):.0f} %")
    diffus_trop = sum(1 for a, b in zip(g, d) if a is not None and b is not None and b > a + 5)
    print(f"  minutes où le diffus dépasse le global de plus de 5 W/m² : {diffus_trop}")
    # La minute t est-elle la fin, le début ou le milieu de sa minute ? Au pas de 1 min, seule compte l'horloge.
    calage = meteo_mesuree.calage_de_l_heure(dates, g, d, LATITUDE, LONGITUDE, 0.0, 1.0)
    if calage["decalage_min"] is None:
        print("  calage : aucun jour clair complet")
    else:
        print(f"  calage : {len(calage['jours'])} jours clairs, centre du global {_f(calage['decalage_min'], 1)} min "
              f"après le midi solaire en temps universel (attendu 0 en temps universel, +60 en heure d'été)")
    # Le global horaire contre le ciel clair, à l'heure du décalage trouvé
    import numpy as np

    decale = 60.0 if calage["decalage_min"] is not None and calage["decalage_min"] > 30 else 0.0
    instants = [t - dt.timedelta(minutes=decale) for t in dates]
    cc, haut = _ciel_clair(instants)
    gg = np.array([np.nan if x is None else x for x in g])
    ok = (haut > 10) & ~np.isnan(gg)
    rapport = gg[ok] / cc[ok]
    print(f"  global / ciel clair, soleil à plus de 10° (minutes) : médiane {_f(float(np.median(rapport)))}, "
          f"centile 99 {_f(float(np.percentile(rapport, 99)))}, {int((rapport > 1.3).sum())} minutes au-dessus de 1,3 ; "
          f"somme du global / somme du ciel clair {_f(float(np.nansum(gg[ok]) / cc[ok].sum()))}")
    # L'air des maisons contre l'air du campus, par heure
    seconde = lire_xlsx(chemin, "2. Dry-bulb (16 Jun to 6 Jul)")
    maisons = {}
    for ligne in seconde[1:]:
        if "A" in ligne and "B" in ligne:
            t = date_excel(ligne["A"])
            maisons.setdefault(t.replace(minute=0, second=0), []).append(float(ligne["B"]))
    pas = sorted({len(v) for v in maisons.values()})
    campus = {}
    for t, v in air.items():
        if v is not None:
            campus.setdefault(t.replace(minute=0, second=0), []).append(v)
    ecarts = [statistics.fmean(maisons[t]) - statistics.fmean(campus[t]) for t in maisons if t in campus]
    print(f"  air : {len(maisons)} heures aux maisons ({pas[0]} à {pas[-1]} relevés par heure), écart maisons - campus "
          f"moyen {_f(statistics.fmean(ecarts))} K, écart type {_f(statistics.pstdev(ecarts))} K, "
          f"de {_f(min(ecarts))} à {_f(max(ecarts))} K")


# --------------------------------------------------------------------------------------------------------------
# 3. Cohérence des sondes
# --------------------------------------------------------------------------------------------------------------
def controle_sondes(tables: dict) -> None:
    print("\n3. COHÉRENCE DES SONDES (période du verdict, 01/06 au 30/09/2021, heures d'été)")
    for maison in ("West", "East"):
        bg, at = tables[f"{maison}_BG_hourly.csv"], tables[f"{maison}_AT_hourly.csv"]
        rang_bg, rang_u = (0, 1) if maison == "West" else (2, 3)
        print(f"  {maison} : globe - air par pièce, moyenne / nuit (0 h à 5 h) / centile 95 du jour (K)")
        for piece in CODES:
            sb, sa = colonne(bg, CODES[piece][rang_bg])[1], colonne(at, CODES[piece][rang_u])[1]
            ec = [(t, b - a) for t, b, a in zip(bg["dates"], sb, sa) if dans_verdict(t) and b is not None and a is not None]
            nuit = [e for t, e in ec if t.hour < 6]
            jour = [e for t, e in ec if 9 <= t.hour < 18]
            print(f"    {piece:14s} {_f(moyenne([e for _, e in ec]))} / {_f(moyenne(nuit))} / {_f(centile(jour, 95))}"
                  f"  ({len(ec)} h)")
    # La grande chambre avant : 4 coins, 3 hauteurs, 2 globes
    for maison, centre, coins, bas, haut, g1, g2 in (
            ("West", "U13", ("U16", "U17", "U18", "U19"), "U15", "U14", "BG20", "BG21"),
            ("East", "U53", ("U56", "U57", "U58", "U59"), "U55", "U54", "BG60", "BG61")):
        at, bg = tables[f"{maison}_AT_hourly.csv"], tables[f"{maison}_BG_hourly.csv"]
        c = colonne(at, centre)[1]
        ecarts_coins = []
        for code in coins:
            s = colonne(at, code)[1]
            ecarts_coins.append(moyenne([abs(a - b) for t, a, b in zip(at["dates"], s, c)
                                         if dans_verdict(t) and a is not None and b is not None]))
        sb, sh = colonne(at, bas)[1], colonne(at, haut)[1]
        strat = [h - b for t, b, h in zip(at["dates"], sb, sh) if dans_verdict(t) and b is not None and h is not None]
        s1, s2 = colonne(bg, g1)[1], colonne(bg, g2)[1]
        globes = [b - a for t, a, b in zip(bg["dates"], s1, s2) if dans_verdict(t) and a is not None and b is not None]
        print(f"  {maison}, grande chambre avant : coin - centre à 1,1 m, écart absolu moyen "
              f"{' ; '.join(_f(e) for e in ecarts_coins)} K ; 2,2 m - 0,1 m moyen {_f(moyenne(strat))} K "
              f"(centile 95 {_f(centile(strat, 95))}) ; 2e globe - 1er moyen {_f(moyenne(globes))} K")
    # L'écart entre pièces d'un niveau, et le poids des aires
    print("  écart entre les pièces d'un niveau (globes, max - min de l'heure) et effet du poids des aires :")
    for maison in ("West", "East"):
        bg = tables[f"{maison}_BG_hourly.csv"]
        rang = 0 if maison == "West" else 2
        for nom_niveau in ("rez-de-chaussée", "étage"):
            series = [colonne(bg, CODES[p][rang])[1] for p, _ in PIECES[nom_niveau]]
            etendues = []
            for k, t in enumerate(bg["dates"]):
                v = [s[k] for s in series]
                if dans_verdict(t) and None not in v:
                    etendues.append(max(v) - min(v))
            pond, simple = niveau(bg, maison, nom_niveau), niveau(bg, maison, nom_niveau, poids=False)
            d = [a - b for t, a, b in zip(bg["dates"], pond, simple) if dans_verdict(t) and a is not None and b is not None]
            print(f"    {maison} {nom_niveau:15s} : étendue moyenne {_f(moyenne(etendues))} K, centile 95 "
                  f"{_f(centile(etendues, 95))} K ; pondérée - simple moyenne {_f(moyenne(d))} K, au plus "
                  f"{_f(max(abs(x) for x in d))} K")
    # Les 2 maisons et le comble
    bw, be = tables["West_BG_hourly.csv"], tables["East_BG_hourly.csv"]
    print("  East - West par niveau (globes), qui dit ce que le mur mitoyen voit :")
    for nom_niveau in PIECES:
        w, e = niveau(bw, "West", nom_niveau), niveau(be, "East", nom_niveau)
        d = [b - a for t, a, b in zip(bw["dates"], w, e) if dans_verdict(t) and a is not None and b is not None]
        print(f"    {nom_niveau:15s} : moyen {_f(moyenne(d))} K, de {_f(min(d))} à {_f(max(d))} K")
    for maison, table in (("West", bw), ("East", be)):
        etage, comble = niveau(table, maison, "étage"), niveau(table, maison, "comble")
        d = [c - a for t, a, c in zip(table["dates"], etage, comble) if dans_verdict(t) and a is not None and c is not None]
        print(f"  {maison}, comble - étage : moyen {_f(moyenne(d))} K, de {_f(min(d))} à {_f(max(d))} K")
    # Valeurs hors de la plage plausible
    for nom, table in tables.items():
        if "IHG" in nom or "Weather" in nom:
            continue
        hors = sum(1 for s in table["colonnes"].values() for v in s if v is not None and not 5.0 <= v <= 50.0)
        if hors:
            print(f"  {nom} : {hors} valeurs hors de 5 à 50 °C")


def resume_mesure(tables: dict) -> None:
    """Ce que la mesure dit des niveaux sur la période du verdict ; imprimé après que les critères ont été écrits."""
    print("\n3b. LES NIVEAUX MESURÉS, période du verdict (imprimés après l'écriture des critères du plan, partie 6)")
    print("    maison niveau : moyenne ; maximum ; heures > 26 °C ; degrés-heures > 26 °C ; amplitude jour/nuit moyenne")
    for maison in ("West", "East"):
        table = tables[f"{maison}_BG_hourly.csv"]
        for nom_niveau in PIECES:
            serie = [(t, v) for t, v in zip(table["dates"], niveau(table, maison, nom_niveau))
                     if dans_verdict(t) and v is not None]
            vals = [v for _, v in serie]
            jours = {}
            for t, v in serie:
                jours.setdefault(t.date(), []).append(v)
            amplitude = moyenne([max(v) - min(v) for v in jours.values() if len(v) == 24])
            print(f"    {maison} {nom_niveau:15s} : {_f(moyenne(vals))} ; {_f(max(vals))} ; "
                  f"{sum(1 for v in vals if v > SEUIL_C)} ; {_f(sum(max(0.0, v - SEUIL_C) for v in vals), 0)} ; "
                  f"{_f(amplitude)} K")


# --------------------------------------------------------------------------------------------------------------
# 4. Le bilan de la météo de 2021
# --------------------------------------------------------------------------------------------------------------
def controle_meteo_2021(meteo: dict, meilleur_min: int) -> None:
    import numpy as np

    print("\n4a. LE BILAN DE LA MÉTÉO DE 2021")
    n = len(meteo["dates"])
    print(f"  {n} heures, du {meteo['dates'][0]:%d/%m/%Y %H:%M} au {meteo['dates'][-1]:%d/%m/%Y %H:%M} (horloge du "
          f"fichier, sans changement d'heure) ; colonnes : {', '.join(c for c in meteo['entete'] if c)}")
    print(f"  dates écrites : 1re « {meteo['ecrites'][0]} », 101e « {meteo['ecrites'][100]} », "
          f"dernière « {meteo['ecrites'][-1]} »")
    for mois in range(1, 13):
        k = [i for i, t in enumerate(meteo["dates"]) if t.month == mois]
        air = [meteo["temperature"][i] for i in k if meteo["temperature"][i] is not None]
        decimales = sum(1 for x in air if abs(x * 10 - round(x * 10)) > 1e-6)
        manq = sum(1 for i in k for c in ("global", "diffus", "temperature", "humidite", "vent", "direction")
                   if meteo[c][i] is None)
        g = sum(meteo["global"][i] or 0.0 for i in k) / 1000.0
        print(f"    mois {mois:2d} : global {g:6.1f} kWh/m², air de {min(meteo['temperature'][i] for i in k):5.1f} à "
              f"{max(meteo['temperature'][i] for i in k):5.1f} °C, {decimales} heures à plus d'une décimale, "
              f"{manq} valeurs manquantes")
    ete = [i for i, t in enumerate(meteo["dates"]) if 5 <= t.month <= 9]
    g = np.array([meteo["global"][i] for i in ete], dtype=float)
    d = np.array([meteo["diffus"][i] for i in ete], dtype=float)
    instants = [meteo["dates"][i] + dt.timedelta(minutes=30 + meilleur_min) for i in ete]
    cc, haut = _ciel_clair(instants)
    ok = (haut > 10) & (g > 0)
    r = g[ok] / cc[ok]
    print(f"  mai à septembre, au décalage {meilleur_min:+d} min : global / ciel clair, soleil à plus de 10° : médiane "
          f"{_f(float(np.median(r)))}, centile 99 {_f(float(np.percentile(r, 99)))}, {int((r > 1.2).sum())} heures "
          f"au-dessus de 1,2 ; somme du global / somme du ciel clair {_f(float(g.sum() / cc[haut > 0].sum()))}")
    print(f"  diffus > global : {int((d > g + 1).sum())} heures ; diffus = global (couvert ou nuit exclue) : "
          f"{int(((d == g) & (g > 0)).sum())} heures ; part diffuse quand global / ciel clair > 0,8 : médiane "
          f"{_f(float(np.median((d / np.where(g > 0, g, 1))[ok & (g / np.where(cc > 0, cc, 1) > 0.8)])))}")
    for nom, bornes in (("temperature", (-30, 45)), ("humidite", (1, 100)), ("vent", (0, 40)), ("direction", (0, 360))):
        v = [meteo[nom][i] for i in ete]
        hors = sum(1 for x in v if x is None or not bornes[0] <= x <= bornes[1])
        fige, plus_long, courant = 0, 0, 1
        for a, b in zip(v, v[1:]):
            courant = courant + 1 if a == b else 1
            plus_long = max(plus_long, courant)
            fige += 1 if courant == 6 else 0
        print(f"  {nom:11s} mai à septembre : de {min(v):.1f} à {max(v):.1f}, moyenne {statistics.fmean(v):.2f}, "
              f"{hors} hors de {bornes}, {fige} suites de 6 heures identiques ou plus, la plus longue {plus_long} h")
    trou = [i for i, t in enumerate(meteo["dates"]) if dt.datetime(2021, 6, 17, 17) <= t <= dt.datetime(2021, 6, 18, 16)]
    print("  17 et 18/06, toutes les 3 h (station des maisons arrêtée du 17/06 18 h 15 au 18/06 15 h 06, guide 2022, p. 11 ; "
          "comblée par le campus, p. 12) : air "
          + " ".join(f"{meteo['temperature'][i]:.1f}" for i in trou[::3]))


# --------------------------------------------------------------------------------------------------------------
# 5. La description, à la main
# --------------------------------------------------------------------------------------------------------------
def controle_description() -> None:
    print("\n5. LA DESCRIPTION, À LA MAIN")
    # Le mur creux : brique 0,105, lame d'air 0,07, brique 0,105, plâtre 0,013 m [S : guide 2019, tableau 1.23]
    rsi, rse, lame = 0.13, 0.04, 0.18          # [H : NF EN ISO 6946, valeurs citées de mémoire, non relues]
    lambda_brique, lambda_platre = 0.77, 0.57  # [H : valeurs conventionnelles, non relues ; non données par la source]
    r = rsi + 0.105 / lambda_brique + lame + 0.105 / lambda_brique + 0.013 / lambda_platre + rse
    print(f"  mur creux non rempli : U des couches {_f(1.0 / r)} W/m².K [H sur les conductivités] pour 1,57 mesuré "
          f"[S : guide 2022, p. 5] ; rapport {_f(1.0 / r / 1.57)}")
    # L'air : n50 15,3 /h (West) [S : guide 2019, tableau 1.28] ; gaz traceur 0,22 /h le 16/07/2021 [S : guide 2022,
    # tableau 7] ; la règle « divisé par 20 » [S : guide 2022, p. 13, qui trouve le traceur plus bas] ; Rayflect, 0,07 × n50
    # (3CL, `hypotheses.COEFFICIENT_DE_PROTECTION_E`).
    n50, traceur = 15.3, 0.22
    print(f"  infiltration de la West : gaz traceur {_f(traceur)} /h ; n50 / 20 = {_f(n50 / 20)} /h ; ce que l'étude "
          f"Rayflect en tirerait, 0,07 × n50 = {_f(0.07 * n50)} /h, soit {_f(0.07 * n50 / traceur, 1)} fois le traceur")


# --------------------------------------------------------------------------------------------------------------
# Sorties pour la phase 2 (dans le dossier des données, jamais dans le dépôt)
# --------------------------------------------------------------------------------------------------------------
def ecrire_niveaux(tables: dict, sortie: Path) -> None:
    """Les températures mesurées ramenées aux niveaux, heure par heure, étiquettes en heure d'été (début d'heure)."""
    colonnes = {}
    for maison in ("West", "East"):
        for genre, fichier in (("BG", "BG"), ("U", "AT")):
            table = tables[f"{maison}_{fichier}_hourly.csv"]
            for nom_niveau in PIECES:
                colonnes[f"{maison}_{'operative' if genre == 'BG' else 'air'}_{nom_niveau}"] = niveau(table, maison,
                                                                                                         nom_niveau, genre)
    dates = tables["West_BG_hourly.csv"]["dates"]
    with open(sortie, "w", encoding="utf-8", newline="") as flux:
        ecrivain = csv.writer(flux)
        ecrivain.writerow(["debut_d_heure_bst", *colonnes])
        for k, t in enumerate(dates):
            ecrivain.writerow([t.isoformat(timespec="minutes"),
                               *("" if s[k] is None else f"{s[k]:.3f}" for s in colonnes.values())])
    print(f"\n  écrit : {sortie} ({len(dates)} heures, {len(colonnes)} colonnes ; hors dépôt)")


DECALAGE_EPW_H = -1     # l'heure d'été ramenée au temps universel ; fin d'heure [D : contrôle 2b ; décidé le 18/12/2026]
EPW_BASE = "loughborough_2021.epw"
EPW_SOIR_COMBLE = "loughborough_2021_soir_comble.epw"


def soir_comble(meteo: dict) -> tuple:
    """Le global et le diffus d'avril à septembre, le soir coupé comblé (variante, sans verdict ; plan, partie 6) :
    après la dernière heure non nulle d'un jour, tant que le ciel clair est positif, le global vaut l'indice de clarté
    de cette dernière heure fois le ciel clair, et le diffus garde sa part diffuse [H]. Rend (global, diffus, heures
    comblées, kWh/m² ajoutés)."""
    g, d = list(meteo["global"]), list(meteo["diffus"])
    instants = [t + dt.timedelta(minutes=-90) for t in meteo["dates"]]      # le milieu de l'heure, temps universel
    cc, _ = _ciel_clair(instants)
    jours = {}
    for k, t in enumerate(meteo["dates"]):
        if 4 <= t.month <= 9:
            jours.setdefault(t.date(), []).append(k)
    comblees, ajoute = 0, 0.0
    for rangs in jours.values():
        positifs = [k for k in rangs if (g[k] or 0.0) > 0.0]
        if not positifs or cc[positifs[-1]] <= 0.0:
            continue
        dernier = positifs[-1]
        clarte, part = g[dernier] / cc[dernier], d[dernier] / g[dernier]
        for k in rangs:
            if k > dernier and cc[k] > 0.0:
                g[k] = clarte * float(cc[k])
                d[k] = part * g[k]
                comblees += 1
                ajoute += g[k]
    return g, d, comblees, ajoute / 1000.0


def ecrire_epw(meteo: dict, sortie: Path, comble: bool = False) -> None:
    """Le fichier EPW du site : les heures du fichier de 2021 ramenées au temps universel (DECALAGE_EPW_H) et datées
    par leur fin (contrôle 2b) ; pression constante [H] ; infrarouge du ciel recalculé par Rayflect ; le soir coupé
    laissé tel quel en base, comblé en variante (`comble`). Aucune demande au réseau (completer=False)."""
    from rayflect.io import meteo_mesuree

    g, d, dit = meteo["global"], meteo["diffus"], "soir tel que publié"
    if comble:
        g, d, n, kwh = soir_comble(meteo)
        dit = f"soir comblé : {n} heures, {_f(kwh, 1)} kWh/m² ajoutés"
    mesures = {}
    for k, t in enumerate(meteo["dates"]):
        mesures[t + dt.timedelta(hours=DECALAGE_EPW_H)] = {
            "temperature_c": meteo["temperature"][k], "humidite_pc": meteo["humidite"][k], "pression_hpa": PRESSION_HPA,
            "vent_m_s": meteo["vent"][k], "direction_deg": meteo["direction"][k], "global_w_m2": g[k],
            "diffus_w_m2": d[k]}
    rendu = meteo_mesuree.ecrire(
        mesures, sortie, horodatage="fin", latitude=LATITUDE, longitude=LONGITUDE, altitude_m=ALTITUDE_M, fuseau_h=0.0,
        annee=2021, nom_du_lieu="Loughborough maisons d'essai", pays="GBR", source="Roberts et al. 2022",
        attribution=f"CC BY 4.0 DOI {DOI_2021}; heure d'ete ramenee au temps universel; {'soir comble' if comble else 'base'}",
        completer=False)
    print(f"\n  écrit : {rendu.chemin} ({dit})")
    for remarque in rendu.remarques:
        print(f"    {remarque}")


# --------------------------------------------------------------------------------------------------------------
def main(argv) -> int:
    arguments = [a for a in argv if not a.startswith("--")]
    dossier = Path(arguments[0]) if arguments else DOSSIER_DEFAUT
    manquants = [f"dl2021/{f}" for f in FICHIERS_2021 if not (dossier / "dl2021" / f).exists()]
    manquants += [f"dl2017/{f}" for f in FICHIERS_2017 if not (dossier / "dl2017" / f).exists()]
    if manquants:
        print(f"Données absentes dans {dossier} : {', '.join(manquants)}.\n"
              f"Les télécharger (CC BY 4.0) depuis le dépôt de l'université de Loughborough et les ranger dans "
              f"{DOSSIER_DEFAUT} (dossier ignoré par Git), sous dl2017/ et dl2021/ :\n"
              f"  2017 : DOI {DOI_2017} ;\n  2021 : DOI {DOI_2021}.", file=sys.stderr)
        return 1

    print(f"Les étés mesurés de Loughborough, contrôles sur les données seules ; données : {dossier}")
    tables = {f: lire_csv_2021(dossier / "dl2021" / f) for f in FICHIERS_2021 if f != "Weather_hourly.csv"}
    meteo = lire_meteo_2021(dossier / "dl2021" / "Weather_hourly.csv")

    controle_periodes(tables)
    controle_horloge_apports(tables["East_IHG_hourly.csv"])
    horloge = controle_horloge_meteo(meteo)
    controle_meteo_2017(dossier)
    controle_sondes(tables)
    resume_mesure(tables)
    controle_meteo_2021(meteo, horloge["meilleur_min"])
    controle_description()
    ecrire_niveaux(tables, dossier / "niveaux_mesures_2021.csv")
    ecrire_epw(meteo, dossier / EPW_BASE)
    ecrire_epw(meteo, dossier / EPW_SOIR_COMBLE, comble=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

"""L'îlot de chaleur dans l'année type : l'année type de PVGIS ressemble-t-elle à la campagne ou à la ville, et que
vaut un écart moyen ville moins campagne ajouté à elle ? Suite de verification/ilot_de_chaleur.py, mêmes 6 villes et
mêmes couples de stations (C : la station de centre, P : celle de périphérie).

La question et les résultats : verification/ilot_de_chaleur/LISEZMOI.md, partie 8.

Ce script lit, par les fonctions du dépôt et leur cache :
  - les données horaires de base de Météo-France (Licence Ouverte 2.0), départements 13, 33, 44, 67, 69, 75, 91, 92, 93,
    94, périodes 2010-2019 et 2020-2024 (annee_mesuree.fichier_du_departement) ;
  - l'année type de PVGIS 5.3 de chaque ville (meteo.preparer), dont le JSON garde l'heure en temps universel et l'année
    de chaque mois retenu ;
  - avec --open-meteo : les années 2020 à 2024 d'ERA5-Land par Open-Meteo (climats.annee_reelle), déjà en cache ou
    demandées ;
  - avec --epw DOSSIER : l'étude de docs/INSTALLATION.md, partie 4, à Bordeaux, sur l'année type et sur l'année type
    corrigée par la méthode proposée (construite ici : elle n'est PAS dans Rayflect), climatisée et non (4 études de
    4 scénarios, ombres tous les 30 jours, 1 calcul à la fois ; un dossier au chemin court).

Parties :
  1. l'année type contre P et C, aux mêmes heures : les mois de l'année type pris de 2010 à 2023 sont comparés heure par
     heure aux mesures de ce mois-là (l'écart d'une année à l'autre et la tendance du climat s'annulent) ;
  2. de même pour ERA5-Land (Open-Meteo), 2020 à 2024 ;
  3. ce que coûte un écart moyen : pour chaque année Y de 2020 à 2024, P de l'année Y plus l'écart moyen C - P des 5 ans
     d'avant (par mois et heure UTC), contre C mesurée l'année Y ;
  4. l'écart d'altitude entre les 2 stations ;
  5. la méthode dans l'étude de Bordeaux (avec --epw).

Conclusion (partie 8 du LISEZMOI) : l'option n'est PAS ajoutée ; ce banc la mesure.

Usage :
    python verification/ilot_de_chaleur/ilot_dans_l_annee_type.py [--open-meteo] [--epw DOSSIER]

La sortie n'emploie que des caractères que la console de Windows sait écrire (cp1252).
"""

from __future__ import annotations

import contextlib
import datetime
import gzip
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from rayflect import cache  # noqa: E402
from rayflect.io import annee_mesuree, climats, meteo  # noqa: E402

ORIGINE = datetime.datetime(2010, 1, 1)
FIN = datetime.datetime(2025, 1, 1)
N_HEURES = int((FIN - ORIGINE).total_seconds() // 3600)
PERIODES = (2015, 2022)              # une année dans chaque fichier : 2010-2019 et 2020-2024
ETE, HIVER = (6, 7, 8), (12, 1, 2)
NUIT, APRES_MIDI = (0, 1, 2, 3, 4), (12, 13, 14, 15)    # heures UTC ; en été, + 2 h pour l'heure légale
SEUIL_DH, SEUIL_NUIT, BASE_DJU, SEUIL_DH_NUIT = 26.0, 20.0, 18.0, 20.0
HEURES_DH_NUIT = (20, 21, 22, 23, 0, 1, 2, 3, 4)        # [H] la nuit pour les degrés-heures au-dessus de 20 °C, UTC
GRADIENT_K_PAR_M = 0.0065            # [H] l'atmosphère type ; faux par nuit d'inversion

# Les 6 villes de verification/ilot_de_chaleur.py : lieu (la mairie), départements, station C, station P.
VILLES = (
    ("Bordeaux", 44.8378, -0.5792, ("33",), "33063001", "33281001"),
    ("Strasbourg", 48.5734, 7.7521, ("67",), "67482001", "67124001"),
    ("Marseille", 43.2965, 5.3698, ("13",), "13055001", "13054001"),
    ("Paris", 48.8566, 2.3522, ("75", "91"), "75114001", "91027002"),
    ("Lyon", 45.7640, 4.8357, ("69",), "69123002", "69029001"),
    ("Nantes", 47.2184, -1.5536, ("44",), "44109012", "44020001"),
)


def _ecrire(texte: str = "") -> None:
    print(texte.encode("cp1252", errors="replace").decode("cp1252"))


def _rang(t: datetime.datetime) -> int:
    return int((t - ORIGINE).total_seconds() // 3600)


def _instant(k: int) -> datetime.datetime:
    return ORIGINE + datetime.timedelta(hours=k)


def stations() -> Dict[str, dict]:
    """Les stations C et P des 6 villes, leur température horaire UTC de 2010 à 2024 (None si elle manque) et leur
    altitude. Un extrait est gardé dans le cache."""
    dossier = cache.dossier("meteo")
    voulues = {n: v for v in VILLES for n in v[4:6]}
    cle = hashlib.sha1(json.dumps(sorted(voulues)).encode()).hexdigest()[:12]
    extrait = dossier / f"ilot_annee_type_{cle}.json.gz"
    if extrait.exists():
        return json.loads(gzip.decompress(extrait.read_bytes()).decode("utf-8"))
    rendu: Dict[str, dict] = {}
    for dep in sorted({d for v in VILLES for d in v[3]}):
        for annee in PERIODES:
            fichier = annee_mesuree.fichier_du_departement(dep, annee, dossier)
            with gzip.open(fichier, "rt", encoding="latin-1", newline="") as f:
                colonnes = f.readline().rstrip("\r\n").split(";")
                rang = {nom: k for k, nom in enumerate(colonnes)}
                for ligne in f:
                    champs = ligne.rstrip("\r\n").split(";")
                    numero = champs[rang["NUM_POSTE"]]
                    if numero not in voulues:
                        continue
                    s = rendu.get(numero)
                    if s is None:
                        s = rendu[numero] = {"nom": champs[rang["NOM_USUEL"]].strip(),
                                             "altitude_m": float(champs[rang["ALTI"]] or "nan"),
                                             "T": [None] * N_HEURES}
                    quand, texte = champs[rang["AAAAMMJJHH"]], champs[rang["T"]]
                    if texte == "" or not "2010" <= quand[:4] <= "2024":
                        continue
                    k = _rang(datetime.datetime(int(quand[:4]), int(quand[4:6]), int(quand[6:8]), int(quand[8:10])))
                    s["T"][k] = float(texte)
    cache.deposer(extrait, gzip.compress(json.dumps(rendu).encode("utf-8")))
    return rendu


# --- Parties 1 et 2 : une série modélisée contre P et C aux mêmes heures ----------------------------------------------

def _serie_pvgis(lat: float, lon: float) -> Dict[int, float]:
    """La température de l'année type de PVGIS par heure UTC réelle (l'année du mois retenu), de 2010 à 2024."""
    dossier = cache.dossier("meteo")
    meteo.preparer(lat, lon, dossier)
    json_ = dossier / f"pvgis_tmy{meteo.ETIQUETTE_PVGIS}_{lat:.3f}_{lon:.3f}.json"
    rendu = {}
    for h in json.loads(json_.read_text(encoding="utf-8"))["outputs"]["tmy_hourly"]:
        t = datetime.datetime.strptime(h["time(UTC)"], "%Y%m%d:%H%M")
        if ORIGINE <= t < FIN:
            rendu[_rang(t)] = float(h["T2m"])
    return rendu


def _serie_open_meteo(lat: float, lon: float) -> Dict[int, float]:
    """ERA5-Land par Open-Meteo, 2020 à 2024, par heure UTC (les années en cache ou demandées par climats)."""
    dossier = cache.dossier("meteo")
    type_ = meteo.preparer(lat, lon, dossier)[0]
    rendu = {}
    for annee in range(2020, 2025):
        climats.annee_reelle(lat, lon, annee, type_, dossier)
        reponse = json.loads((dossier / f"era5s_{lat:.3f}_{lon:.3f}_{annee}.json").read_text(encoding="utf-8"))
        for quand, t in zip(reponse["hourly"]["time"], reponse["hourly"]["temperature_2m"]):
            instant = datetime.datetime.strptime(quand, "%Y-%m-%dT%H:%M")
            if t is not None and instant.year == annee:
                rendu[_rang(instant)] = float(t)
    return rendu


CLASSES = {"ete_nuit": (ETE, NUIT), "ete_apres_midi": (ETE, APRES_MIDI), "ete_24_h": (ETE, range(24)),
           "hiver_24_h": (HIVER, range(24))}


def comparer(modele: Dict[int, float], c: List[Optional[float]], p: List[Optional[float]]) -> Dict[str, dict]:
    """Par saison et moment : modèle - P sur toutes les heures où P est mesurée (« m_p_tout », n_p heures, et les
    degrés-heures au-dessus de 26 °C du modèle et de P sur ces heures) ; modèle - P, modèle - C et C - P sur les
    heures où C l'est aussi (n heures)."""
    rendu = {}
    for nom, (mois, heures) in CLASSES.items():
        n_p, s_tout, dh = 0, 0.0, [0.0, 0.0]
        n, smp, smc, scp = 0, 0.0, 0.0, 0.0
        for k, tm in modele.items():
            tc, tp = c[k], p[k]
            instant = _instant(k)
            if tp is None or instant.month not in mois or instant.hour not in heures:
                continue
            n_p += 1
            s_tout += tm - tp
            dh[0] += max(0.0, tm - SEUIL_DH)
            dh[1] += max(0.0, tp - SEUIL_DH)
            if tc is None:
                continue
            n += 1
            smp += tm - tp
            smc += tm - tc
            scp += tc - tp
        rendu[nom] = {"n_p": n_p, "m_p_tout": s_tout / n_p if n_p else math.nan, "dh": dh, "n": n,
                      "m_p": smp / n if n else math.nan, "m_c": smc / n if n else math.nan,
                      "c_p": scp / n if n else math.nan}
    return rendu


def _f(x: float) -> str:
    return "n.d." if math.isnan(x) else f"{x:+.2f}"


def avant_apres(modele: Dict[int, float], c: List[Optional[float]], ecart: List[List[float]]) -> Dict[str, dict]:
    """Sur les heures où C est mesurée : le biais moyen du modèle à C, avant (modèle - C) et après l'option (modèle +
    écart moyen C - P de 2020 à 2024, de la même heure UTC et du même mois, - C), et les degrés-heures au-dessus de
    26 °C (l'été) du modèle, du modèle corrigé et de C."""
    rendu = {}
    for nom, (mois, heures) in CLASSES.items():
        n, s_avant, s_apres, dh = 0, 0.0, 0.0, [0.0, 0.0, 0.0]
        for k, tm in modele.items():
            tc, t = c[k], _instant(k)
            if tc is None or t.month not in mois or t.hour not in heures:
                continue
            corrige = tm + ecart[t.month - 1][t.hour]
            n += 1
            s_avant += tm - tc
            s_apres += corrige - tc
            for j, x in enumerate((tm, corrige, tc)):
                dh[j] += max(0.0, x - SEUIL_DH)
        rendu[nom] = {"n": n, "avant": s_avant / n if n else math.nan, "apres": s_apres / n if n else math.nan,
                      "dh": dh}
    return rendu


def partie_avant_apres(st: Dict[str, dict], titre: str, source) -> None:
    _ecrire(f"\n## {titre}\n")
    _ecrire("Biais moyen à C, en K, sur les heures où C est mesurée : avant = modèle - C ; après = modèle + écart C - P "
            "(2020 à 2024, par mois et heure UTC) - C. « mieux » : |après| < |avant|. DH : au-dessus de 26 °C, été.\n")
    _ecrire("| Ville | heures d'été | nuit d'été avant | après | après-midi d'été avant | après | été 24 h avant | "
            "après | hiver avant | après | DH modèle | DH corrigé | DH C | mieux |")
    _ecrire("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for v in VILLES:
        c, p = st[v[4]]["T"], st[v[5]]["T"]
        r = avant_apres(source(v[1], v[2]), c, ecart_moyen(c, p, range(2020, 2025)))
        cases = [r[nom] for nom in ("ete_nuit", "ete_apres_midi", "ete_24_h", "hiver_24_h")]
        mieux = sum(1 for x in cases if x["n"] and abs(x["apres"]) < abs(x["avant"]))
        connus = sum(1 for x in cases if x["n"])
        dh = r["ete_24_h"]["dh"]
        _ecrire(f"| {v[0]} | {r['ete_24_h']['n']} | " + " | ".join(f"{_f(x['avant'])} | {_f(x['apres'])}" for x in cases)
                + f" | {dh[0]:.0f} | {dh[1]:.0f} | {dh[2]:.0f} | {mieux} sur {connus} |")


def partie_modele(st: Dict[str, dict], titre: str, source) -> Dict[str, Dict[str, dict]]:
    _ecrire(f"\n## {titre}\n")
    _ecrire("En K. « toutes » : sur toutes les heures où P est mesurée ; « avec C » : sur celles où C l'est aussi. "
            "Nuit : 0 à 4 h UTC ; après-midi : 12 à 15 h UTC ; été : juin à août ; hiver : décembre à février. DH : "
            "degrés-heures au-dessus de 26 °C, sur toutes les heures d'été où P est mesurée.\n")
    _ecrire("| Ville | heures d'été (avec C) | nuit d'été, modèle - P toutes | avec C : modèle - P | modèle - C | C - P "
            "| après-midi d'été, modèle - P toutes | avec C : modèle - P | modèle - C | C - P | été 24 h, modèle - P | "
            "hiver, modèle - P | DH modèle | DH P |")
    _ecrire("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    tout = {}
    for v in VILLES:
        r = comparer(source(v[1], v[2]), st[v[4]]["T"], st[v[5]]["T"])
        tout[v[0]] = r
        n, a, j, h = r["ete_nuit"], r["ete_apres_midi"], r["ete_24_h"], r["hiver_24_h"]
        _ecrire(f"| {v[0]} | {j['n_p']} ({j['n']}) | {_f(n['m_p_tout'])} | {_f(n['m_p'])} | {_f(n['m_c'])} | "
                f"{_f(n['c_p'])} | {_f(a['m_p_tout'])} | {_f(a['m_p'])} | {_f(a['m_c'])} | {_f(a['c_p'])} | "
                f"{_f(j['m_p_tout'])} | {_f(h['m_p_tout'])} | {j['dh'][0]:.0f} | {j['dh'][1]:.0f} |")
    return tout


def mois_retenus(lat: float, lon: float) -> str:
    dossier = cache.dossier("meteo")
    json_ = dossier / f"pvgis_tmy{meteo.ETIQUETTE_PVGIS}_{lat:.3f}_{lon:.3f}.json"
    choisis = json.loads(json_.read_text(encoding="utf-8"))["outputs"]["months_selected"]
    return ", ".join(f"{m['month']}/{m['year']}" + ("" if m["year"] >= 2010 else " (hors)") for m in choisis)


# --- Partie 3 : ce que coûte un écart moyen ---------------------------------------------------------------------------

def ecart_moyen(c: List[Optional[float]], p: List[Optional[float]], annees: Sequence[int]) -> List[List[float]]:
    """L'écart moyen C - P par mois (0 à 11) et heure UTC, sur les heures communes des années données."""
    s = [[0.0] * 24 for _ in range(12)]
    n = [[0] * 24 for _ in range(12)]
    for annee in annees:
        for k in range(_rang(datetime.datetime(annee, 1, 1)), _rang(datetime.datetime(annee + 1, 1, 1))):
            if c[k] is not None and p[k] is not None:
                t = _instant(k)
                s[t.month - 1][t.hour] += c[k] - p[k]
                n[t.month - 1][t.hour] += 1
    return [[s[m][h] / n[m][h] if n[m][h] else 0.0 for h in range(24)] for m in range(12)]


def indicateurs(serie: Dict[int, float]) -> dict:
    """DH au-dessus de 26 °C, DH de nuit au-dessus de 20 °C, nuits au-dessus de 20 °C, DJU 18 (jours UTC complets)."""
    jours: Dict[datetime.date, List[float]] = {}
    dh = dhn = 0.0
    for k, t in serie.items():
        instant = _instant(k)
        dh += max(0.0, t - SEUIL_DH)
        if instant.hour in HEURES_DH_NUIT:
            dhn += max(0.0, t - SEUIL_DH_NUIT)
        jours.setdefault(instant.date(), []).append(t)
    complets = [v for v in jours.values() if len(v) == 24]
    return {"dh": dh, "dhn": dhn, "n20": sum(1 for v in complets if min(v) > SEUIL_NUIT),
            "dju": sum(max(0.0, BASE_DJU - sum(v) / 24.0) for v in complets)}


def partie_3(st: Dict[str, dict]) -> None:
    _ecrire("\n## 3. Ce que coûte un écart moyen : P de l'année Y + écart moyen C - P des 4 autres années de 2020 à "
            "2024, contre C mesurée l'année Y\n")
    _ecrire("Y de 2020 à 2024, sommé ; heures où C et P sont mesurées l'année Y. DH : au-dessus de 26 °C ; DH nuit : "
            "au-dessus de 20 °C, de 20 à 4 h UTC ; nuits : minimum du jour UTC au-dessus de 20 °C ; DJU 18 : par an. "
            "Part retrouvée : (P + écart - P) / (C - P). Erreur horaire : écart quadratique moyen à C, en K.\n")
    _ecrire("| Ville | DH P | DH P + écart | DH C | part retrouvée | DH nuit P | P + écart | C | part retrouvée | "
            "nuits P | P + écart | C | DJU P | P + écart | C | erreur horaire P | P + écart |")
    _ecrire("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for v in VILLES:
        c, p = st[v[4]]["T"], st[v[5]]["T"]
        somme = {"p": {}, "pe": {}, "c": {}}
        e2p = e2pe = 0.0
        n = 0
        for annee in range(2020, 2025):
            ecart = ecart_moyen(c, p, [a for a in range(2020, 2025) if a != annee])
            sp, spe, sc = {}, {}, {}
            for k in range(_rang(datetime.datetime(annee, 1, 1)), _rang(datetime.datetime(annee + 1, 1, 1))):
                if c[k] is None or p[k] is None:
                    continue
                t = _instant(k)
                sp[k], sc[k] = p[k], c[k]
                spe[k] = p[k] + ecart[t.month - 1][t.hour]
                e2p += (p[k] - c[k]) ** 2
                e2pe += (spe[k] - c[k]) ** 2
                n += 1
            for cle, serie in (("p", sp), ("pe", spe), ("c", sc)):
                for nom, x in indicateurs(serie).items():
                    somme[cle][nom] = somme[cle].get(nom, 0.0) + x
        p_, pe, c_ = somme["p"], somme["pe"], somme["c"]

        def part(nom: str) -> str:
            ecart_vrai = c_[nom] - p_[nom]
            return f"{100 * (pe[nom] - p_[nom]) / ecart_vrai:.0f} %" if abs(ecart_vrai) > 1e-9 else "n.d."
        _ecrire(f"| {v[0]} | {p_['dh']:.0f} | {pe['dh']:.0f} | {c_['dh']:.0f} | {part('dh')} | {p_['dhn']:.0f} | "
                f"{pe['dhn']:.0f} | {c_['dhn']:.0f} | {part('dhn')} | {p_['n20']:.0f} | {pe['n20']:.0f} | {c_['n20']:.0f} | "
                f"{p_['dju'] / 5:.0f} | {pe['dju'] / 5:.0f} | {c_['dju'] / 5:.0f} | {math.sqrt(e2p / n):.2f} | "
                f"{math.sqrt(e2pe / n):.2f} |")


def partie_ecart_applique(st: Dict[str, dict]) -> None:
    _ecrire("\n## 4. L'écart moyen C - P de 2020 à 2024 (celui que l'option ajouterait), et l'altitude\n")
    _ecrire("| Ville | nuit d'été (0 à 4 h UTC) | après-midi d'été (12 à 15 h UTC) | été 24 h | hiver 24 h | année | "
            "altitude C - P | relief seul, 6,5 K/km |")
    _ecrire("|---|---|---|---|---|---|---|---|")
    for v in VILLES:
        c, p = st[v[4]], st[v[5]]
        e = ecart_moyen(c["T"], p["T"], range(2020, 2025))

        def m(mois, heures):
            return sum(e[mo - 1][h] for mo in mois for h in heures) / (len(mois) * len(heures))
        dz = c["altitude_m"] - p["altitude_m"]
        _ecrire(f"| {v[0]} | {m(ETE, NUIT):+.2f} | {m(ETE, APRES_MIDI):+.2f} | {m(ETE, range(24)):+.2f} | "
                f"{m(HIVER, range(24)):+.2f} | {m(range(1, 13), range(24)):+.2f} | {dz:+.0f} m | "
                f"{-dz * GRADIENT_K_PAR_M:+.2f} |")


# --- Partie 5 : l'option dans l'étude de docs/INSTALLATION.md ----------------------------------------------------------

ETUDE = """usage = "bureau"
periode = "1975_1988"
ombres_tous_les_n_jours = 30
calculs_en_meme_temps = 1
{clim}
[lieu]
latitude = 44.841
longitude = -0.570
meteo = "{meteo}"

[batiment]
longueur_m = 30.0
largeur_m = 12.0
niveaux = 2
hauteur_d_etage_m = 3.0
vitrage_m2 = {{ S = 60.0, N = 40.0 }}

[[scenario]]
nom = "tel quel"

[[scenario]]
nom = "casquettes"
[[scenario.element]]
type = "casquette"
profondeur_m = 1.0
orientations = ["S"]

[[scenario]]
nom = "nuit ouverte"
[[scenario.element]]
type = "ouvrants"
heures = [0, 24]
traversant = true

[[scenario]]
nom = "les 2"
[[scenario.element]]
type = "casquette"
profondeur_m = 1.0
orientations = ["S"]
[[scenario.element]]
type = "ouvrants"
heures = [0, 24]
traversant = true
"""


LIEU = (44.841, -0.570, "33")       # le lieu de l'étude de docs/INSTALLATION.md
PART_MESUREE_MIN, ANNEES_MIN = 0.90, 3      # [H] une année compte à 90 % des heures ; 3 années communes au moins


def epw_corrige(dossier: Path):
    """La méthode proposée, construite pour la mesurer : la station la plus proche du lieu qui mesure la température
    (90 % des heures, 3 années sur 2020-2024), la station de référence (la plus proche qui mesure aussi le rayonnement
    global), leur écart moyen par mois et heure UTC, ajouté à l'année type ; rosée gardée, humidité recalculée.
    Rend (année type copiée, année corrigée, ce qu'il faut en dire)."""
    import shutil

    lat, lon, dep = LIEU
    cache_ = cache.dossier("meteo")
    debut = datetime.datetime(2020, 1, 1)
    instants = [debut + datetime.timedelta(hours=k) for k in range(_rang(FIN) - _rang(debut))]
    st = annee_mesuree.lire_stations(annee_mesuree.fichier_du_departement(dep, 2022, cache_), instants)

    def annees(serie):
        par: Dict[int, List[int]] = {}
        for t, x in zip(instants, serie):
            par.setdefault(t.year, [0, 0])
            par[t.year][0] += x is not None
            par[t.year][1] += 1
        return {a for a, (n, total) in par.items() if n >= PART_MESUREE_MIN * total}

    proches = []
    for s in st.values():
        s["distance_km"] = annee_mesuree.distance_km(lat, lon, s["latitude"], s["longitude"])
        s["annees_t"], s["annees_glo"] = annees(s["mesures"]["T"]), annees(s["mesures"]["GLO"])
        if s["distance_km"] <= annee_mesuree.DISTANCE_MAX_KM and len(s["annees_t"]) >= ANNEES_MIN:
            proches.append(s)
    proches.sort(key=lambda s: s["distance_km"])
    proche = proches[0]
    reference = next(s for s in proches if len(s["annees_t"] & s["annees_glo"]) >= ANNEES_MIN)
    communes = sorted(proche["annees_t"] & reference["annees_t"])
    somme = [[0.0] * 24 for _ in range(12)]
    nombre = [[0] * 24 for _ in range(12)]
    for t, a, b in zip(instants, proche["mesures"]["T"], reference["mesures"]["T"]):
        if a is not None and b is not None and t.year in communes:
            somme[t.month - 1][t.hour] += a - b
            nombre[t.month - 1][t.hour] += 1
    ecart = [[somme[m][h] / nombre[m][h] for h in range(24)] for m in range(12)]

    chemin_type = meteo.preparer(lat, lon, cache_)[0]
    type_ = dossier / "annee_type.epw"
    shutil.copyfile(chemin_type, type_)
    en_tete, donnees = climats._type(chemin_type)
    lignes, abaissees = [], 0
    for t, d in zip(annee_mesuree.heures_utc(2019, climats._fuseau(en_tete)), donnees):
        temperature = float(d[climats.C_TEMPERATURE]) + ecart[t.month - 1][t.hour]
        rosee = float(d[climats.C_ROSEE])
        if rosee > temperature:
            rosee, abaissees = temperature, abaissees + 1
        ligne = list(d)
        ligne[climats.C_TEMPERATURE] = f"{temperature:.2f}"
        ligne[climats.C_ROSEE] = f"{rosee:.2f}"
        ligne[climats.C_HUMIDITE] = f"{min(100.0, max(1.0, annee_mesuree.humidite_relative(temperature, rosee))):.2f}"
        lignes.append(ligne)
    corrige = meteo.ecrire_epw(en_tete, lignes, f"verification ilot_dans_l_annee_type : annee type + ecart "
                               f"{proche['numero']} - {reference['numero']}", dossier / "annee_type_ilot.epw")

    def m(mois, heures):
        return sum(ecart[mo - 1][h] for mo in mois for h in heures) / (len(mois) * len(heures))
    avant = [float(d[climats.C_TEMPERATURE]) for d in donnees]
    apres = [float(d[climats.C_TEMPERATURE]) for d in lignes]
    dits = [f"station proche : {proche['nom']} ({proche['numero']}), {proche['distance_km']:.1f} km, "
            f"{proche['altitude_m']:.0f} m ; référence : {reference['nom']} ({reference['numero']}), "
            f"{reference['distance_km']:.1f} km, {reference['altitude_m']:.0f} m ; années {communes[0]} à {communes[-1]}",
            f"écart appliqué : nuit d'été {m(ETE, NUIT):+.2f} K, après-midi d'été {m(ETE, APRES_MIDI):+.2f} K, hiver "
            f"{m(HIVER, range(24)):+.2f} K, année {m(range(1, 13), range(24)):+.2f} K ; {abaissees} rosées ramenées",
            f"dehors : DH au-dessus de 26 °C {sum(max(0.0, t - SEUIL_DH) for t in avant):.0f} contre "
            f"{sum(max(0.0, t - SEUIL_DH) for t in apres):.0f} ; {climats.chaleur(avant)}, contre "
            f"{climats.chaleur(apres)}"]
    return type_, corrige, dits


def _somme_dh(resultats: dict, scenario: str) -> float:
    return sum(p[scenario]["dh"] for p in resultats["confort_d_ete"]["pieces"].values())


def partie_5(dossier: Path) -> None:
    from rayflect.cli import main as rayflect

    dossier.mkdir(parents=True, exist_ok=True)
    type_, corrige, dits = epw_corrige(dossier)
    resultats = {}
    for ilot in (False, True):
        for clim in (False, True):
            cle = f"{'ilot' if ilot else 'type'}_{'clim' if clim else 'libre'}"
            toml = dossier / f"{cle}.toml"
            toml.write_text(ETUDE.format(clim="climatisation = true\n" if clim else "",
                                         meteo=(corrige if ilot else type_).name), encoding="utf-8")
            sortie = dossier / f"s_{cle}"
            if not (sortie / "resultats.json").exists():
                with open(dossier / f"{cle}.log", "w", encoding="utf-8") as journal, contextlib.redirect_stdout(journal):
                    code = rayflect(["etude", str(toml), "--sortie", str(sortie)])
                if code:
                    raise RuntimeError(f"l'étude {cle} sort en erreur ({code}) : voir {dossier / (cle + '.log')}")
            resultats[cle] = json.loads((sortie / "resultats.json").read_text(encoding="utf-8"))
    _ecrire("\n## 5. L'étude de docs/INSTALLATION.md, partie 4, à Bordeaux : année type, contre année type + écart "
            "mesuré (la méthode proposée, construite ici, non ajoutée à Rayflect)\n")
    for d in dits:
        _ecrire(f"- {d}")
    _ecrire("\nOmbres tous les 30 jours ; les 2 fichiers donnés par [lieu] meteo. DH : degrés-heures d'inconfort, somme "
            "des pièces, non climatisé ; froid : climatisé à toute heure ; chauffage : non climatisé.\n")
    _ecrire("| Scénario | DH, année type | + écart | écart | froid (kWh), année type | + écart | écart | chauffage "
            "(kWh), année type | + écart | écart |")
    _ecrire("|---|---|---|---|---|---|---|---|---|---|")
    for scenario in ("tel quel", "casquettes", "nuit ouverte", "les 2"):
        a, b = _somme_dh(resultats["type_libre"], scenario), _somme_dh(resultats["ilot_libre"], scenario)
        fa, fb = (resultats[f"{x}_clim"]["froid_kwh"][scenario] for x in ("type", "ilot"))
        ca, cb = (resultats[f"{x}_libre"]["chauffage_kwh"][scenario] for x in ("type", "ilot"))
        _ecrire(f"| {scenario} | {a:.0f} | {b:.0f} | {100 * (b / a - 1):+.0f} % | {fa:.0f} | {fb:.0f} | "
                f"{100 * (fb / fa - 1):+.0f} % | {ca:.0f} | {cb:.0f} | {100 * (cb / ca - 1):+.0f} % |")


def main(argv: Sequence[str]) -> int:
    st = stations()
    _ecrire("Mois de l'année type de PVGIS 5.3 (« hors » : avant 2010, non comparés) :\n")
    for v in VILLES:
        _ecrire(f"- {v[0]} : {mois_retenus(v[1], v[2])}")
    partie_modele(st, "1. L'année type de PVGIS (ERA5) contre P et C, mêmes heures (mois retenus de 2010 à 2023)",
                  _serie_pvgis)
    partie_avant_apres(st, "1 bis. L'année type de PVGIS, avant et après l'option, contre C", _serie_pvgis)
    if "--open-meteo" in argv:
        partie_modele(st, "2. ERA5-Land par Open-Meteo contre P et C, 2020 à 2024", _serie_open_meteo)
        partie_avant_apres(st, "2 bis. ERA5-Land, avant et après le même écart, contre C (2020 à 2024 : l'écart est "
                           "mesuré sur les mêmes années)", _serie_open_meteo)
    partie_3(st)
    partie_ecart_applique(st)
    if "--epw" in argv:
        partie_5(Path(argv[argv.index("--epw") + 1]).resolve())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

"""Prototype : une année réelle horaire sans compte ni clé, comparée à celle d'Open-Meteo (ticket 15).

Usage : python prototype/annee_reelle_sans_compte.py [latitude] [longitude] [année]
        (par défaut Bordeaux, 44,84 N, -0,58 E, 2022)

Source essayée : NASA POWER, API horaire (https://power.larc.nasa.gov/docs/services/api/temporal/hourly/), sans clé,
licence CC BY 4.0 (https://power.larc.nasa.gov/llms.txt). Météo de MERRA-2, soleil de CERES SYN1deg : ce n'est PAS
ERA5. Les voies ERA5 à la source (Climate Data Store, Earth Data Hub) demandent un compte ; le miroir ARCO-ERA5 de
Google est anonyme, mais découpé heure par heure sur le globe entier (environ 2 Mo par heure et par grandeur), donc
inutilisable pour 1 point et 1 an.

La réponse de POWER est gardée dans prototype/meteo/ (non versionné). Celle d'Open-Meteo est demandée par le code de
Rayflect (rayflect.io.climats._demander), qui la garde dans son cache comme d'habitude.
Rien n'est branché dans src/ : ce script mesure seulement les écarts.
"""

from __future__ import annotations

import json
import math
import sys
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent / "src"))

from rayflect import cache  # noqa: E402
from rayflect.io import climats  # noqa: E402

POWER = "https://power.larc.nasa.gov/api/temporal/hourly/point"
# 11 grandeurs, la limite de l'API est de 15 par demande [S : page de l'API horaire ci-dessus].
GRANDEURS_POWER = ("T2M", "T2MDEW", "RH2M", "PS", "WS10M", "WD10M", "ALLSKY_SFC_SW_DWN", "ALLSKY_SFC_SW_DNI",
                   "ALLSKY_SFC_SW_DIFF", "ALLSKY_SFC_LW_DWN", "CLOUD_AMT")
SEUIL_C = 26.0


def power(latitude: float, longitude: float, annee: int) -> dict:
    fichier = ICI / "meteo" / f"nasapower_{latitude:.3f}_{longitude:.3f}_{annee}.json"
    if fichier.exists():
        return json.loads(fichier.read_text(encoding="utf-8"))
    parametres = {"parameters": ",".join(GRANDEURS_POWER), "community": "SB", "latitude": f"{latitude:.4f}",
                  "longitude": f"{longitude:.4f}", "start": f"{annee}0101", "end": f"{annee}1231", "format": "JSON",
                  "time-standard": "UTC"}
    requete = urllib.request.Request(f"{POWER}?{urllib.parse.urlencode(parametres)}",
                                     headers={"User-Agent": "rayflect-prototype"})
    with urllib.request.urlopen(requete, timeout=300) as reponse:
        brut = reponse.read()
    fichier.parent.mkdir(parents=True, exist_ok=True)
    fichier.write_bytes(brut)
    return json.loads(brut)


def open_meteo(latitude: float, longitude: float, annee: int) -> dict:
    """La même demande que climats.annee_reelle, sur l'année civile en temps universel."""
    return climats._demander(climats.ARCHIVE, {
        "latitude": f"{latitude:.4f}", "longitude": f"{longitude:.4f}", "start_date": f"{annee - 1}-12-31",
        "end_date": f"{annee + 1}-01-01", "hourly": ",".join(climats.HORAIRES), "wind_speed_unit": "ms",
        "timezone": "GMT", "models": climats.MODELE_DU_PASSE},
        cache.dossier("meteo") / f"era5s_{latitude:.3f}_{longitude:.3f}_{annee}.json")


def series_power(reponse: dict, annee: int) -> dict:
    p = reponse["properties"]["parameter"]
    cles = sorted(k for k in p["T2M"] if k.startswith(str(annee)))      # AAAAMMJJHH en UTC
    rendu = {}
    for nom in GRANDEURS_POWER:
        v = np.array([p[nom].get(k, np.nan) for k in cles], dtype=float)
        v[v <= -998] = np.nan                                               # -999 : valeur manquante
        rendu[nom] = v
    rendu["cles"] = [f"{k[:4]}-{k[4:6]}-{k[6:8]}T{k[8:10]}:00" for k in cles]
    return rendu


def series_open_meteo(reponse: dict, cles) -> dict:
    h = reponse["hourly"]
    rang = {t: k for k, t in enumerate(h["time"])}
    return {nom: np.array([h[nom][rang[c]] if h[nom][rang[c]] is not None else np.nan for c in cles], dtype=float)
            for nom in climats.HORAIRES}


def ecarts(a: np.ndarray, b: np.ndarray, decalage: int = 0) -> dict:
    """a (POWER) moins b (Open-Meteo), a décalé de `decalage` heures."""
    if decalage:
        a = np.roll(a, decalage)
    ok = ~(np.isnan(a) | np.isnan(b))
    if decalage:
        ok[:abs(decalage)] = False
        ok[-abs(decalage):] = False
    d = a[ok] - b[ok]
    return {"n": int(ok.sum()), "moy_a": float(a[ok].mean()), "moy_b": float(b[ok].mean()), "biais": float(d.mean()),
            "eqm": float(math.sqrt((d ** 2).mean())), "r": float(np.corrcoef(a[ok], b[ok])[0, 1])}


def degres_heures(t: np.ndarray) -> float:
    return float(np.nansum(np.clip(t - SEUIL_C, 0.0, None)))


STATION = "33281001"       # Bordeaux-Mérignac, 44,83 N, -0,69 E, 47 m
FICHIER_STATION = ICI / "meteo" / "H_33_previous-2020-2024.csv.gz"
# Météo-France, données climatologiques de base horaires, Licence Ouverte 2.0, sans compte
# [S : https://www.data.gouv.fr/datasets/donnees-climatologiques-de-base-horaires/] ; à télécharger à la main dans
# prototype/meteo/ : https://meteofrance.s3.sbg.io.cloud.ovh.net/data/synchro_ftp/BASE/HOR/H_33_previous-2020-2024.csv.gz
J_CM2_EN_W_M2 = 10000.0 / 3600.0


def station(cles) -> dict:
    """Les mesures horaires de Mérignac aux heures `cles` (UTC). Rayonnements en J/cm² sur l'heure, rendus en W/m²."""
    import csv
    import gzip
    colonnes = {"T": "temperature_2m", "TD": "dew_point_2m", "U": "relative_humidity_2m", "FF": "wind_speed_10m",
                "PSTAT": "surface_pressure", "GLO": "shortwave_radiation", "DIF": "diffuse_radiation",
                "INFRAR": "infrarouge"}
    lues = {}
    with gzip.open(FICHIER_STATION, "rt", encoding="latin-1") as f:
        for ligne in csv.DictReader(f, delimiter=";"):
            if ligne["NUM_POSTE"] == STATION and ligne["AAAAMMJJHH"][:4] == cles[0][:4]:
                lues[ligne["AAAAMMJJHH"]] = ligne
    rendu = {}
    for code, nom in colonnes.items():
        v = []
        for c in cles:
            texte = lues.get(c[:4] + c[5:7] + c[8:10] + c[11:13], {}).get(code, "")
            v.append(float(texte) if texte not in ("", None) else np.nan)
        v = np.array(v)
        if code in ("GLO", "DIF", "INFRAR"):
            v = v * J_CM2_EN_W_M2
        rendu[nom] = v
    return rendu


def main() -> None:
    latitude = float(sys.argv[1]) if len(sys.argv) > 1 else 44.84
    longitude = float(sys.argv[2]) if len(sys.argv) > 2 else -0.58
    annee = int(sys.argv[3]) if len(sys.argv) > 3 else 2022
    rp = power(latitude, longitude, annee)
    ro = open_meteo(latitude, longitude, annee)
    p = series_power(rp, annee)
    o = series_open_meteo(ro, p["cles"])
    print(f"POWER : {len(p['cles'])} heures, maille centrée {rp['geometry']['coordinates'][:2]} ; "
          f"manquantes : " + ", ".join(f"{n} {int(np.isnan(p[n]).sum())}" for n in GRANDEURS_POWER))
    print(f"Open-Meteo : point {ro['latitude']}, {ro['longitude']}, altitude {ro.get('elevation')} m")
    couples = [("température (°C)", "T2M", "temperature_2m"), ("rosée (°C)", "T2MDEW", "dew_point_2m"),
               ("humidité relative (%)", "RH2M", "relative_humidity_2m"),
               ("pression (hPa)", "PS", "surface_pressure"), ("vent à 10 m (m/s)", "WS10M", "wind_speed_10m"),
               ("global horizontal (W/m²)", "ALLSKY_SFC_SW_DWN", "shortwave_radiation"),
               ("direct normal (W/m²)", "ALLSKY_SFC_SW_DNI", "direct_normal_irradiance"),
               ("diffus horizontal (W/m²)", "ALLSKY_SFC_SW_DIFF", "diffuse_radiation"),
               ("nébulosité (%)", "CLOUD_AMT", "cloud_cover")]
    p["PS"] = p["PS"] * 10.0                                                # kPa vers hPa
    print("\nDécalage horaire qui maximise la corrélation du rayonnement global (POWER décalé de k heures) :")
    for k in (-2, -1, 0, 1, 2):
        print(f"  k = {k:+d} : r = {ecarts(p['ALLSKY_SFC_SW_DWN'], o['shortwave_radiation'], k)['r']:.4f}")
    meilleur = max((-1, 0, 1), key=lambda k: ecarts(p["ALLSKY_SFC_SW_DWN"], o["shortwave_radiation"], k)["r"])
    print(f"\nPOWER moins Open-Meteo, {annee}, heure par heure (rayonnement décalé de {meilleur:+d} h) :")
    print(f"{'grandeur':28s} {'moy POWER':>10s} {'moy OM':>10s} {'biais':>8s} {'EQM':>8s} {'r':>7s}")
    for libelle, a, b in couples:
        k = meilleur if a.startswith("ALLSKY") else 0
        e = ecarts(p[a], o[b], k)
        print(f"{libelle:28s} {e['moy_a']:10.2f} {e['moy_b']:10.2f} {e['biais']:8.2f} {e['eqm']:8.2f} {e['r']:7.3f}")
    for nom, serie in (("POWER", p["ALLSKY_SFC_SW_DWN"]), ("Open-Meteo", o["shortwave_radiation"])):
        print(f"global annuel {nom} : {np.nansum(serie) / 1000:.0f} kWh/m²")
    jour = (o["shortwave_radiation"] > 0) | (p["ALLSKY_SFC_SW_DWN"] > 0)
    e = ecarts(np.where(jour, p["ALLSKY_SFC_SW_DWN"], np.nan), np.where(jour, o["shortwave_radiation"], np.nan), 0)
    print(f"global, heures de jour seules (sans décalage) : biais {e['biais']:.1f}, EQM {e['eqm']:.1f}, r {e['r']:.3f}")
    print(f"\ndegrés-heures au-dessus de {SEUIL_C:.0f} °C : POWER {degres_heures(p['T2M']):.0f} °C.h, "
          f"Open-Meteo {degres_heures(o['temperature_2m']):.0f} °C.h")
    print(f"heures au-dessus de {SEUIL_C:.0f} °C : POWER {int(np.nansum(p['T2M'] > SEUIL_C))}, "
          f"Open-Meteo {int(np.nansum(o['temperature_2m'] > SEUIL_C))}")
    print(f"maximum : POWER {np.nanmax(p['T2M']):.1f} °C, Open-Meteo {np.nanmax(o['temperature_2m']):.1f} °C ; "
          f"minimum : POWER {np.nanmin(p['T2M']):.1f} °C, Open-Meteo {np.nanmin(o['temperature_2m']):.1f} °C")
    ete = slice(151 * 24, 243 * 24)
    print(f"été (juin à août) : POWER {np.nanmean(p['T2M'][ete]):.2f} °C, Open-Meteo "
          f"{np.nanmean(o['temperature_2m'][ete]):.2f} °C ; amplitude journalière moyenne POWER "
          f"{np.nanmean(np.ptp(p['T2M'][:8760].reshape(365, 24), axis=1)):.1f} K, Open-Meteo "
          f"{np.nanmean(np.ptp(o['temperature_2m'][:8760].reshape(365, 24), axis=1)):.1f} K")
    if not FICHIER_STATION.exists():
        print(f"\n(pas de mesures de station : {FICHIER_STATION.name} absent de prototype/meteo)")
        return
    s = station(p["cles"])
    print(f"\nArbitre : la station Météo-France de Bordeaux-Mérignac ({STATION}), mesures horaires {annee}, UTC")
    print("Décalage qui maximise la corrélation du global (source décalée de k heures contre la station) :")
    for nom, serie in (("POWER", p["ALLSKY_SFC_SW_DWN"]), ("Open-Meteo", o["shortwave_radiation"])):
        print(f"  {nom:10s} " + "  ".join(f"k={k:+d} r={ecarts(serie, s['shortwave_radiation'], k)['r']:.4f}"
                                          for k in (-1, 0, 1)))
    k_p = max((-1, 0, 1), key=lambda k: ecarts(p["ALLSKY_SFC_SW_DWN"], s["shortwave_radiation"], k)["r"])
    k_o = max((-1, 0, 1), key=lambda k: ecarts(o["shortwave_radiation"], s["shortwave_radiation"], k)["r"])
    print(f"\nSource moins station (POWER décalé de {k_p:+d} h et Open-Meteo de {k_o:+d} h pour le rayonnement) :")
    print(f"{'grandeur':28s} {'source':>10s} {'n':>5s} {'moy src':>8s} {'moy sta':>8s} {'biais':>7s} {'EQM':>7s} {'r':>6s}")
    lignes = [("température (°C)", "T2M", "temperature_2m"), ("rosée (°C)", "T2MDEW", "dew_point_2m"),
              ("humidité relative (%)", "RH2M", "relative_humidity_2m"), ("vent à 10 m (m/s)", "WS10M", "wind_speed_10m"),
              ("global horizontal (W/m²)", "ALLSKY_SFC_SW_DWN", "shortwave_radiation"),
              ("diffus horizontal (W/m²)", "ALLSKY_SFC_SW_DIFF", "diffuse_radiation"),
              ("infrarouge du ciel (W/m²)", "ALLSKY_SFC_LW_DWN", "infrarouge")]
    for libelle, cp, co in lignes:
        for nom, serie, k in (("POWER", p[cp], k_p if "SW" in cp else 0),
                              ("Open-Meteo", o.get(co), k_o if co in ("shortwave_radiation", "diffuse_radiation") else 0)):
            if serie is None or np.all(np.isnan(s[co])):
                continue
            e = ecarts(serie, s[co], k)
            print(f"{libelle:28s} {nom:>10s} {e['n']:5d} {e['moy_a']:8.2f} {e['moy_b']:8.2f} {e['biais']:7.2f} "
                  f"{e['eqm']:7.2f} {e['r']:6.3f}")
    ok = ~np.isnan(s["temperature_2m"])
    print(f"degrés-heures au-dessus de {SEUIL_C:.0f} °C sur les {int(ok.sum())} heures mesurées : station "
          f"{degres_heures(s['temperature_2m'][ok]):.0f}, POWER {degres_heures(p['T2M'][ok]):.0f}, Open-Meteo "
          f"{degres_heures(o['temperature_2m'][ok]):.0f} °C.h")
    print(f"maximum : station {np.nanmax(s['temperature_2m']):.1f} °C ; global annuel mesuré "
          f"{np.nansum(s['shortwave_radiation']) / 1000:.0f} kWh/m² ({int(np.isnan(s['shortwave_radiation']).sum())} "
          f"heures manquantes)")


if __name__ == "__main__":
    main()

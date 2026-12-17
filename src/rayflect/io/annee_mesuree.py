"""Une année réelle MESURÉE : la station Météo-France la plus proche, complétée par NASA POWER, sans compte ni clé.

POURQUOI. L'année réelle d'Open-Meteo (rayflect.io.climats) est gratuite pour un usage non commercial seulement. Ces 2
sources-ci se lisent sans compte et sans cette restriction écrite :
  - les données climatologiques de base horaires de Météo-France, Licence Ouverte 2.0, un fichier par département et
    par période sur data.gouv.fr [S : https://www.data.gouv.fr/datasets/donnees-climatologiques-de-base-horaires/,
    lu le 12/12/2026] ;
  - l'API horaire de NASA POWER, CC BY 4.0, « All endpoints are publicly accessible with no authentication »
    [S : https://power.larc.nasa.gov/llms.txt, lu le 12/12/2026] ; citation demandée : le projet POWER de NASA
    Langley, la version et la date [S : https://power.larc.nasa.gov/docs/referencing/]. NON VÉRIFIÉ : POWER n'écrit
    pas en toutes lettres que l'usage commercial est permis ; il n'écrit pas non plus le contraire.

CE QUI VIENT D'OÙ. De la station : la température, l'humidité relative (la rosée en est recalculée), la pression,
le vent et sa direction, et le rayonnement global horizontal, mesurés. De POWER : le partage du global entre direct
et diffus (CERES et MERRA-2, maille d'environ 50 km [S : https://power.larc.nasa.gov/docs/methodology/]), le
rayonnement du ciel et la nébulosité. Le direct et le diffus de POWER sont RECALÉS sur le global mesuré : leur
proportion est gardée, le global est celui de la station (`partager`).

LES HEURES. La station date une température de son instant et un rayonnement de l'heure qui finit, en temps universel :
la convention d'ERA5 chez Open-Meteo. POWER date chaque heure par son début : sa valeur de 10 h couvre 10 h à 11 h. Le
décalage d'une heure a été mesuré à Bordeaux en 2022 : le global de POWER décalé d'une heure suit celui de la station
à r = 0,980, contre 0,934 sans décalage [M : prototype/annee_reelle_sans_compte.py, 12/12/2026].

LA STATION. La plus proche du lieu, dans son département, qui mesure dans l'année demandée la température,
l'humidité, le vent et le rayonnement global, à moins de `DISTANCE_MAX_KM`. Une station plus proche qui ne les mesure
pas est écartée, et le compte rendu le dit. Les heures manquantes sont comblées et comptées : un trou de
`TROU_INTERPOLE_MAX_H` heures au plus par interpolation entre les 2 heures mesurées qui l'entourent, un trou plus long
par la valeur de POWER de la même heure. Au-delà de `PART_MANQUANTE_MAX` d'heures manquantes pour une grandeur, la
station est écartée. Une pression jamais mesurée vient de POWER entière, et le compte rendu le dit.

LA TEMPÉRATURE D'UNE STATION PLUS PROCHE, par défaut dans une étude depuis le 16/12/2026 ([lieu]
temperature_a_la_station_la_plus_proche = false la retire). En
ville, la station qui mesure tout est presque toujours l'aéroport : les stations de centre ne mesurent pas le
rayonnement. L'étude prend la température de l'air à la station la plus proche qui la mesure, à moins de
`DISTANCE_MAX_KM` dans le même département, et garde tout le reste de la station complète (`temperature_proche`).
Mesuré sur 6 villes de 2020 à 2024 : la nuit d'été, la station de centre est plus chaude de 0,7 à 1,2 K ; le jour,
l'écart dépend du site (un parc, un jardin, une brise de mer), de +26 % à -25 % de degrés-heures au-dessus de 26 °C
[M : verification/ilot_de_chaleur/LISEZMOI.md]. C'est le choix du propriétaire ; le compte rendu dit la station et
comment revenir à la station complète. La rosée de la station
complète est gardée et l'humidité relative recalculée. Le rayonnement infrarouge du ciel de POWER n'est PAS recalé sur
la nouvelle température : il vient de la colonne d'air au-dessus de la ville (maille d'environ 50 km), que l'air à 2 m
d'un quartier ne réchauffe pas d'autant. Le recaler (comme la température absolue à la puissance 4) ajouterait, à
Bordeaux en 2022, 2,7 W/m² en moyenne, +1,6 % de degrés-heures d'inconfort et +1,5 % de froid à l'effet de la
température seule (+23 % et +17 %) [M : exemples/volets_roulants posé à Bordeaux, 12/12/2026] : un effet de second
ordre, qu'on ne compte pas deux fois.

LIMITES, dites aussi dans le compte rendu : une station voit son terrain (un aéroport n'est pas un centre-ville) ; ni
l'écart d'altitude ni l'îlot de chaleur ne sont corrigés ; seul le département du lieu est cherché, une station plus
proche de l'autre côté d'une limite départementale n'est pas vue.
"""

from __future__ import annotations

import datetime
import gzip
import json
import math
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from rayflect.io import meteo

# Le jeu « Données climatologiques de base horaires » de data.gouv.fr, par son identifiant : son API donne la liste des
# fichiers et leur adresse du moment, l'adresse d'un fichier n'est pas écrite ici [S : l'API ci-dessous, lue le
# 12/12/2026 ; titres « HOR_departement_33_periode_2020-2024 »].
JEU_METEO_FRANCE = "6569b4473bedf2e7abad3b72"
API_DATA_GOUV = f"https://www.data.gouv.fr/api/1/datasets/{JEU_METEO_FRANCE}/"
TITRE = re.compile(r"^HOR_departement_(\w+)_periode_(\d{4})-(\d{4})$")
POWER = "https://power.larc.nasa.gov/api/temporal/hourly/point"
GRANDEURS_POWER = ("T2M", "RH2M", "PS", "WS10M", "WD10M", "ALLSKY_SFC_SW_DWN", "ALLSKY_SFC_SW_DNI",
                   "ALLSKY_SFC_SW_DIFF", "ALLSKY_SFC_SW_DIRH", "ALLSKY_SFC_LW_DWN", "CLOUD_AMT")   # 15 au plus par demande
CLIENT = "rayflect"                 # l'en-tête User-Agent des demandes : un nom de client générique
DELAI_S = 300.0

DISTANCE_MAX_KM = 25.0              # [H] la maille d'ERA5 (environ 25 km) : plus loin, la réanalyse vaut la station
PART_MANQUANTE_MAX = 0.02           # [H] 2 % des heures (175 h) par grandeur
TROU_INTERPOLE_MAX_H = 3            # [H] au-delà, POWER comble le trou
# [H] une station de température qui manque plus de 10 % des heures de l'année est écartée (la suivante est prise).
# Ses trous sont comblés par la station complète décalée de l'écart moyen entre les 2 à la même heure du jour. Mesuré
# en reconstruisant des années entières de Bordeaux-Paulin depuis Mérignac (2020 à 2024) et de Lyon-Tête d'Or depuis
# Bron (2021 à 2024) : 0,6 à 1,1 K d'erreur quadratique par heure comblée, et 1 à 9 % de degrés-heures au-dessus de
# 26 °C en moins sur les heures comblées. À 10 % d'heures comblées au plus, le biais reste sous 1 % de l'année
# [M : la mesure du 12/12/2026 sur les fichiers de verification/ilot_de_chaleur.py]. Lyon-Tête d'Or en 2020 (57 %
# des heures manquent) est écartée ; en 2021 à 2024, elle passe.
TEMPERATURE_MANQUANTE_MAX = 0.10
DIRECT_NORMAL_MAX_W_M2 = 1100.0     # [H] au-dessus du direct normal d'un ciel clair au sol ; l'excès passe en diffus
J_CM2_EN_W_M2 = 10000.0 / 3600.0    # un rayonnement en J/cm² sur l'heure, en W/m² moyens
RAYON_TERRE_KM = 6371.0
HEURES = 8760
C_CIEL = 12                         # la colonne EPW du rayonnement infrarouge du ciel, à partir de 0

# Les mesures de la station [S : H_descriptif_champs.csv du jeu] : T et U à l'instant, FF le vent moyen sur 10 min à
# 10 m, DD sa direction, GLO le global de l'heure (J/cm²), PSTAT la pression à la station (hPa).
REQUISES = {"T": "la température", "U": "l'humidité", "FF": "le vent", "DD": "la direction du vent",
            "GLO": "le rayonnement global"}
EN_POWER = {"T": ("T2M", 1.0), "U": ("RH2M", 1.0), "FF": ("WS10M", 1.0), "DD": ("WD10M", 1.0),
            "GLO": ("ALLSKY_SFC_SW_DWN", 1.0), "PSTAT": ("PS", 10.0)}     # PS en kPa, PSTAT en hPa


class StationIndisponible(RuntimeError):
    """Pas d'année mesurée pour ce lieu : le message dit pourquoi et quoi faire. (climats la rend ClimatIndisponible.)"""


def _lire_url(url: str, quoi: str) -> bytes:
    requete = urllib.request.Request(url, headers={"User-Agent": CLIENT})
    try:
        with urllib.request.urlopen(requete, timeout=DELAI_S) as reponse:
            return reponse.read()
    except (urllib.error.URLError, OSError) as erreur:
        raise StationIndisponible(f"{quoi} n'a pas répondu ({erreur}) : réessayer plus tard, ou garder "
                                  f"source_de_l_annee_reelle = \"open_meteo\"") from erreur


def departement_meteo_france(departement: Optional[str]) -> Optional[str]:
    """Le numéro de département des fichiers de Météo-France : la Corse y est « 20 » (2A et 2B réunis)."""
    if not departement:
        return None
    departement = str(departement).strip().upper()
    return "20" if departement in ("2A", "2B") else departement


def fichier_du_departement(departement: str, annee: int, dossier) -> Path:
    """Le fichier horaire de Météo-France du département qui couvre `annee`, gardé dans le cache."""
    dossier = Path(dossier)
    for deja in sorted(dossier.glob(f"meteofrance_H_{departement}_*.csv.gz")):
        debut, _, fin = deja.name[len(f"meteofrance_H_{departement}_"):-len(".csv.gz")].partition("-")
        if debut.isdigit() and fin.isdigit() and int(debut) <= annee <= int(fin):
            return deja
    try:
        jeu = json.loads(_lire_url(API_DATA_GOUV, "data.gouv.fr"))
    except ValueError as erreur:
        raise StationIndisponible(f"data.gouv.fr a rendu une réponse illisible ({erreur})") from erreur
    periodes = []
    for ressource in jeu.get("resources", []):
        lu = TITRE.match(str(ressource.get("title", "")))
        if lu and lu.group(1) == departement:
            periodes.append((int(lu.group(2)), int(lu.group(3)), ressource.get("url")))
    if not periodes:
        raise StationIndisponible(f"Météo-France ne publie pas de données horaires pour le département {departement} : "
                                  f"garder source_de_l_annee_reelle = \"open_meteo\", ou donner un fichier par [lieu] meteo")
    retenues = [p for p in periodes if p[0] <= annee <= p[1]]
    if not retenues:
        raise StationIndisponible(
            f"année {annee} : les fichiers horaires de Météo-France du département {departement} couvrent de "
            f"{min(p[0] for p in periodes)} à {max(p[1] for p in periodes)} ; choisir une année de cette période")
    debut, fin, url = retenues[0]
    contenu = _lire_url(url, "Météo-France")
    chemin = dossier / f"meteofrance_H_{departement}_{debut}-{fin}.csv.gz"
    meteo.deposer(chemin, contenu)
    return chemin


def heures_utc(annee: int, fuseau_h: float) -> List[datetime.datetime]:
    """Les 8 760 heures de l'année en heure normale locale, chacune par l'instant qui la FINIT, en temps universel. Le
    29 février est retiré, comme dans climats.annee_reelle."""
    fuseau = datetime.timedelta(hours=fuseau_h)
    debut = datetime.datetime(annee, 1, 1)
    rendu, heure = [], 0
    while len(rendu) < HEURES:
        local = debut + datetime.timedelta(hours=heure + 1)
        heure += 1
        commence = local - datetime.timedelta(hours=1)
        if commence.month == 2 and commence.day == 29:
            continue
        rendu.append(local - fuseau)
    return rendu


def lire_stations(fichier, instants: Sequence[datetime.datetime]) -> Dict[str, dict]:
    """Les stations du fichier et leurs mesures aux `instants` (None quand elle manque)."""
    voulus = {t.strftime("%Y%m%d%H"): k for k, t in enumerate(instants)}
    stations: Dict[str, dict] = {}
    with gzip.open(fichier, "rt", encoding="latin-1", newline="") as f:
        colonnes = f.readline().rstrip("\r\n").split(";")
        rang = {nom: k for k, nom in enumerate(colonnes)}
        lues = ("T", "U", "FF", "DD", "GLO", "PSTAT")
        for ligne in f:
            champs = ligne.rstrip("\r\n").split(";")
            k = voulus.get(champs[rang["AAAAMMJJHH"]])
            if k is None:
                continue
            numero = champs[rang["NUM_POSTE"]]
            station = stations.get(numero)
            if station is None:
                station = stations[numero] = {
                    "numero": numero, "nom": champs[rang["NOM_USUEL"]].strip(), "latitude": float(champs[rang["LAT"]]),
                    "longitude": float(champs[rang["LON"]]), "altitude_m": float(champs[rang["ALTI"]] or "nan"),
                    "mesures": {c: [None] * len(instants) for c in lues}}
            for code in lues:
                texte = champs[rang[code]] if code in rang else ""
                if texte != "":
                    station["mesures"][code][k] = float(texte)
    return stations


def distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (math.sin((p2 - p1) / 2) ** 2
         + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return 2 * RAYON_TERRE_KM * math.asin(math.sqrt(a))


def _pourquoi_pas(station: dict) -> Optional[str]:
    """Pourquoi la station ne peut pas faire l'année, ou None si elle le peut."""
    if all(v is None for v in station["mesures"]["GLO"]):
        return "ne mesure pas le rayonnement global"
    manques = []
    for code, nom in REQUISES.items():
        manque = sum(1 for v in station["mesures"][code] if v is None)
        if manque > PART_MANQUANTE_MAX * len(station["mesures"][code]):
            manques.append(f"{nom} ({manque} h)")
    if manques:
        return f"trop d'heures manquantes, plus de {PART_MANQUANTE_MAX * HEURES:.0f} : " + ", ".join(manques)
    return None


def choisir(stations: Dict[str, dict], latitude: float, longitude: float, departement: str,
            annee: int) -> Tuple[dict, List[str]]:
    """La station la plus proche qui peut faire l'année, et ce qu'il faut dire des plus proches écartées."""
    proches = sorted(stations.values(), key=lambda s: distance_km(latitude, longitude, s["latitude"], s["longitude"]))
    ecartees = []
    for station in proches:
        d = distance_km(latitude, longitude, station["latitude"], station["longitude"])
        station["distance_km"] = d
        if d > DISTANCE_MAX_KM:
            break
        raison = _pourquoi_pas(station)
        if raison is None:
            return station, ecartees
        ecartees.append(f"{station['nom']} ({station['numero']}), à {d:.1f} km, {raison}")
    if not proches:
        raise StationIndisponible(f"aucune station Météo-France n'a de mesure horaire en {annee} dans le département "
                                  f"{departement} : garder source_de_l_annee_reelle = \"open_meteo\", ou donner un "
                                  f"fichier météo par [lieu] meteo")
    if ecartees:
        raise StationIndisponible(
            f"aucune station Météo-France à moins de {DISTANCE_MAX_KM:.0f} km ne mesure toute l'année {annee} : "
            + " ; ".join(ecartees) + ". Choisir une autre année, garder source_de_l_annee_reelle = \"open_meteo\", ou "
            "donner un fichier météo par [lieu] meteo")
    premiere = proches[0]
    raise StationIndisponible(
        f"aucune station Météo-France à moins de {DISTANCE_MAX_KM:.0f} km dans le département {departement} : la plus "
        f"proche, {premiere['nom']}, est à {premiere['distance_km']:.0f} km. Garder source_de_l_annee_reelle = "
        f"\"open_meteo\", ou donner un fichier météo par [lieu] meteo")


def choisir_la_temperature(stations: Dict[str, dict], latitude: float, longitude: float,
                            complete: dict) -> Tuple[dict, List[str]]:
    """La station la plus proche du lieu qui mesure la température de l'air (TEMPERATURE_MANQUANTE_MAX d'heures
    manquantes au plus), et ce qu'il faut dire des plus proches écartées. La station complète en est une : au pire,
    c'est elle."""
    ecartees = []
    for station in sorted(stations.values(),
                          key=lambda s: distance_km(latitude, longitude, s["latitude"], s["longitude"])):
        if station is complete:
            return station, ecartees
        d = distance_km(latitude, longitude, station["latitude"], station["longitude"])
        if d > DISTANCE_MAX_KM:
            break
        manque = sum(1 for v in station["mesures"]["T"] if v is None)
        if manque <= TEMPERATURE_MANQUANTE_MAX * len(station["mesures"]["T"]):
            station["distance_km"] = d
            return station, ecartees
        if manque < len(station["mesures"]["T"]):
            ecartees.append(f"{station['nom']} ({station['numero']}), à {d:.1f} km : {manque} heures sans température, "
                            f"plus de {100 * TEMPERATURE_MANQUANTE_MAX:.0f} %")
    return complete, ecartees


def temperature_proche(proche: Sequence[Optional[float]], complete: Sequence[float],
                       instants: Sequence[datetime.datetime]) -> Tuple[List[float], int, int]:
    """La température de la station proche sans trou : un trou court interpolé (comme `combler`), un trou long pris à
    la station complète décalée de l'écart moyen entre les 2 à la même heure (UTC) du jour, sur les heures que les 2
    mesurent. Rend (série, heures interpolées, heures prises à la station complète)."""
    sommes, nombres = [0.0] * 24, [0] * 24
    for k, t in enumerate(proche):
        if t is not None:
            sommes[instants[k].hour] += t - complete[k]
            nombres[instants[k].hour] += 1
    ecart = [sommes[h] / nombres[h] if nombres[h] else 0.0 for h in range(24)]
    return combler(proche, [complete[k] + ecart[instants[k].hour] for k in range(len(proche))])


def humidite_relative(temperature_c: float, rosee_c: float) -> float:
    """L'humidité relative, en %, d'après la rosée : la formule de Magnus de meteo._rosee, à l'envers."""
    a, b = 17.62, 243.12
    return 100.0 * math.exp(a * rosee_c / (b + rosee_c) - a * temperature_c / (b + temperature_c))


def _part_batie(station: dict, dossier: Path) -> str:
    """La part bâtie du km² centré sur la station, dite en clair, ou pourquoi elle n'a pas été lue. Gardée dans le
    cache une fois lue : la BD TOPO n'est demandée qu'une fois par station."""
    from rayflect import environnement

    fichier = Path(dossier) / f"part_batie_{station['numero']}_{station['latitude']:.4f}_{station['longitude']:.4f}.json"
    try:
        part = json.loads(fichier.read_text(encoding="utf-8"))["part_batie"] if fichier.exists() else None
        if part is None:
            part = environnement.part_batie(station["latitude"], station["longitude"])
            meteo.deposer(fichier, json.dumps({"part_batie": part}).encode("utf-8"))
    except (OSError, ValueError, KeyError) as erreur:
        return f"part bâtie non lue ({erreur})"
    return f"{100 * part:.0f} % de bâti (BD TOPO)"


def demander_power(latitude: float, longitude: float, annee: int, dossier) -> dict:
    """Les grandeurs horaires de POWER en temps universel, du 31 décembre de la veille au 1er janvier du lendemain,
    gardées dans le cache."""
    fichier = Path(dossier) / f"nasapower_{latitude:.3f}_{longitude:.3f}_{annee}.json"
    if fichier.exists():
        return json.loads(fichier.read_text(encoding="utf-8"))
    parametres = {"parameters": ",".join(GRANDEURS_POWER), "community": "SB", "latitude": f"{latitude:.4f}",
                  "longitude": f"{longitude:.4f}", "start": f"{annee - 1}1231", "end": f"{annee + 1}0101",
                  "format": "JSON", "time-standard": "UTC"}
    contenu = _lire_url(f"{POWER}?{urllib.parse.urlencode(parametres)}", "NASA POWER")
    try:
        reponse = json.loads(contenu)
        reponse["properties"]["parameter"]["T2M"]
    except (ValueError, KeyError, TypeError) as erreur:
        raise StationIndisponible(f"NASA POWER a rendu une réponse sans données ({contenu[:200]!r})") from erreur
    meteo.deposer(fichier, contenu)
    return reponse


def series_power(reponse: dict, instants: Sequence[datetime.datetime]) -> Dict[str, List[Optional[float]]]:
    """Les grandeurs de POWER pour chaque heure qui FINIT à l'instant donné : POWER date l'heure par son début."""
    valeurs = reponse["properties"]["parameter"]
    rendu = {}
    for nom in GRANDEURS_POWER:
        serie = valeurs.get(nom, {})
        lues = []
        for t in instants:
            v = serie.get((t - datetime.timedelta(hours=1)).strftime("%Y%m%d%H"))
            lues.append(None if v is None or v <= -998 else float(v))      # -999 : valeur manquante
        rendu[nom] = lues
    return rendu


def combler(serie: Sequence[Optional[float]], de_power: Sequence[Optional[float]]) -> Tuple[List[float], int, int]:
    """La série sans trou : un trou de TROU_INTERPOLE_MAX_H heures au plus, entre 2 heures mesurées, est interpolé ;
    un autre prend la valeur de POWER de la même heure. Rend (série, heures interpolées, heures prises à POWER)."""
    rendu = list(serie)
    interpolees = de_power_n = 0
    k = 0
    while k < len(rendu):
        if rendu[k] is not None:
            k += 1
            continue
        fin = k
        while fin < len(rendu) and rendu[fin] is None:
            fin += 1
        longueur = fin - k
        if longueur <= TROU_INTERPOLE_MAX_H and k > 0 and fin < len(rendu):
            avant, apres = rendu[k - 1], rendu[fin]
            for j in range(k, fin):
                rendu[j] = avant + (apres - avant) * (j - k + 1) / (longueur + 1)
            interpolees += longueur
        else:
            for j in range(k, fin):
                if de_power[j] is None:
                    raise StationIndisponible(f"une heure manque à la station et à POWER (rang {j}) ; prendre une autre "
                                              f"année")
                rendu[j] = de_power[j]
            de_power_n += longueur
        k = fin
    return rendu, interpolees, de_power_n


def partager(global_mesure: float, direct_h: Optional[float], diffus: Optional[float],
             direct_normal: Optional[float]) -> Tuple[float, float, str]:
    """Le direct normal et le diffus d'une heure, recalés sur le global mesuré : la part du diffus de POWER est gardée,
    et le direct horizontal plus le diffus redonnent le global mesuré. Rend (direct normal, diffus, cas).

    Cas : « nuit » (aucun global mesuré), « recale », « tout_diffus » (POWER ne voit aucun soleil, ou pas de direct
    exploitable, quand la station en mesure : tout le global passe en diffus), « plafonne » (le direct normal recalé
    dépasse DIRECT_NORMAL_MAX_W_M2 : l'excès passe en diffus, le global reste celui mesuré)."""
    if global_mesure <= 0.0:
        return 0.0, 0.0, "nuit"
    direct_h, diffus, direct_normal = direct_h or 0.0, diffus or 0.0, direct_normal or 0.0
    somme = direct_h + diffus
    if somme <= 0.0:
        return 0.0, global_mesure, "tout_diffus"
    if direct_h <= 0.0 or direct_normal <= 0.0:
        return 0.0, global_mesure, "recale" if direct_h <= 0.0 and diffus > 0.0 else "tout_diffus"
    rapport = global_mesure / somme
    hauteur = direct_h / direct_normal            # le sinus de la hauteur du soleil sur l'heure, selon POWER
    normal, diffus_recale = direct_normal * rapport, diffus * rapport
    if normal > DIRECT_NORMAL_MAX_W_M2:
        normal = DIRECT_NORMAL_MAX_W_M2
        return normal, global_mesure - normal * hauteur, "plafonne"
    return normal, diffus_recale, "recale"


def annee_mesuree(latitude: float, longitude: float, annee: int, chemin_type: Path, dossier: Path,
                  departement: Optional[str], altitude_m: Optional[float] = None,
                  temperature_a_la_plus_proche: bool = False, numero_station: Optional[str] = None):
    """L'année `annee` mesurée à la station la plus proche, au format de l'année type du lieu. Rend un climats.Climat.
    `temperature_a_la_plus_proche` : la température de l'air à la station la plus proche qui la mesure, le reste à
    la station complète (voir l'en-tête du module) ; faux, rien ne change. `numero_station` : la station complète
    imposée (l'année type mesurée garde la même pour ses 12 mois), sinon la plus proche."""
    from rayflect.io import climats

    derniere = datetime.date.today().year - 1
    if annee > derniere:
        raise StationIndisponible(f"année {annee} : seules les années entières mesurées se prennent, jusqu'à {derniere}")
    numero_dep = departement_meteo_france(departement)
    if numero_dep is None:
        raise StationIndisponible("le département du lieu est inconnu, la station la plus proche ne peut pas être "
                                  "cherchée : donner [lieu] adresse, ou garder source_de_l_annee_reelle = \"open_meteo\"")
    en_tete, donnees = climats._type(chemin_type)
    en_tete[7] = climats._du_premier_janvier(en_tete[7], annee)
    instants = heures_utc(annee, climats._fuseau(en_tete))
    fichier = fichier_du_departement(numero_dep, annee, dossier)
    stations = lire_stations(fichier, instants)
    candidates = stations if numero_station is None else {
        n: s for n, s in stations.items() if n == numero_station}
    station, ecartees = choisir(candidates, latitude, longitude, numero_dep, annee)
    power = series_power(demander_power(latitude, longitude, annee, dossier), instants)

    mesures, comblees = {}, []
    for code in ("T", "U", "FF", "DD", "GLO"):
        nom_power, facteur = EN_POWER[code]
        secours = [None if v is None else v * facteur for v in power[nom_power]]
        mesures[code], interpolees, prises = combler(station["mesures"][code], secours)
        if interpolees or prises:
            comblees.append(f"{REQUISES[code]} {interpolees + prises} h ({interpolees} interpolées, {prises} de POWER)")
    thermometre, thermometres_ecartes, t_proche = station, [], None
    if temperature_a_la_plus_proche:
        thermometre, thermometres_ecartes = choisir_la_temperature(stations, latitude, longitude, station)
        if thermometre is not station:
            t_proche, t_interpolees, t_prises = temperature_proche(thermometre["mesures"]["T"], mesures["T"],
                                                                       instants)
    pression = station["mesures"]["PSTAT"]
    pression_dite = None
    secours = [None if v is None else v * 10.0 for v in power["PS"]]
    if sum(1 for v in pression if v is None) > PART_MANQUANTE_MAX * HEURES:
        if any(v is None for v in secours):
            raise StationIndisponible("la station ne mesure pas la pression et POWER non plus ; prendre une autre année")
        mesures["PSTAT"], pression_dite = secours, ("pression de NASA POWER (la station ne la mesure pas, ou trop "
                                                    "peu) : à l'altitude moyenne de sa maille")
    else:
        mesures["PSTAT"], interpolees, prises = combler(pression, secours)
        if interpolees or prises:
            comblees.append(f"la pression {interpolees + prises} h ({interpolees} interpolées, {prises} de POWER)")
    for nom in ("ALLSKY_SFC_LW_DWN", "CLOUD_AMT"):
        if any(v is None for v in power[nom]):
            raise StationIndisponible(f"NASA POWER : {sum(1 for v in power[nom] if v is None)} heures sans {nom} ; "
                                      f"prendre une autre année")

    cas = {"nuit": 0, "recale": 0, "tout_diffus": 0, "plafonne": 0}
    sortie_lignes: List[List[str]] = []
    for h in range(HEURES):
        t, humidite = mesures["T"][h], min(100.0, max(1.0, mesures["U"][h]))
        rosee = meteo._rosee(t, humidite)
        if t_proche is not None:
            # La rosée de la station complète est GARDÉE et l'humidité relative recalculée : la quantité de vapeur
            # d'eau de l'air varie peu sur quelques km, l'humidité relative suit la température. Garder l'humidité
            # relative rendrait l'air plus chaud du centre plus chargé en eau, sans mesure. Une rosée au-dessus de la
            # nouvelle température (le centre plus frais, par brouillard ou rosée) est ramenée à elle : 100 %.
            t = t_proche[h]
            rosee = min(rosee, t)
            humidite = min(100.0, max(1.0, humidite_relative(t, rosee)))
        global_w = max(0.0, mesures["GLO"][h] * J_CM2_EN_W_M2)
        normal, diffus, un_cas = partager(global_w, power["ALLSKY_SFC_SW_DIRH"][h], power["ALLSKY_SFC_SW_DIFF"][h],
                                          power["ALLSKY_SFC_SW_DNI"][h])
        cas[un_cas] += 1
        ligne = list(donnees[h])
        ligne[climats.C_ANNEE] = str(annee)
        ligne[climats.C_TEMPERATURE] = f"{t:.1f}"
        ligne[climats.C_ROSEE] = f"{rosee:.1f}"
        ligne[climats.C_HUMIDITE] = f"{humidite:.0f}"
        ligne[climats.C_PRESSION] = f"{mesures['PSTAT'][h] * 100.0:.0f}"
        ligne[C_CIEL] = f"{power['ALLSKY_SFC_LW_DWN'][h]:.0f}"
        ligne[climats.C_GLOBAL] = f"{global_w:.0f}"
        ligne[climats.C_DIRECT] = f"{normal:.0f}"
        ligne[climats.C_DIFFUS] = f"{diffus:.0f}"
        ligne[climats.C_DIRECTION] = f"{mesures['DD'][h] % 360.0:.0f}"
        ligne[climats.C_VENT] = f"{max(0.0, mesures['FF'][h]):.1f}"
        ligne[climats.C_NUAGES] = ligne[climats.C_NUAGES_OPAQUES] = str(round(power["CLOUD_AMT"][h] / 10.0))
        sortie_lignes.append(ligne)
    thermo = f"_T{thermometre['numero']}" if t_proche is not None else ""
    chemin = meteo.ecrire_epw(
        en_tete, sortie_lignes, f"Rayflect : annee reelle {annee} mesuree a {station['nom']} ({station['numero']})"
        + (f", temperature a {thermometre['nom']} ({thermometre['numero']})" if thermo else "")
        + ", Meteo-France (Licence Ouverte 2.0) et NASA POWER (CC BY 4.0)",
        Path(dossier) / f"mesuree_{station['numero']}{thermo}_{latitude:.3f}_{longitude:.3f}_{annee}.epw")

    temperatures = [float(d[climats.C_TEMPERATURE]) for d in sortie_lignes]
    altitude_lieu = f"le lieu à {altitude_m:.0f} m" if altitude_m is not None else "l'altitude du lieu inconnue"
    remarques = [
        f"année réelle {annee} mesurée par Météo-France à la station {station['nom']} ({station['numero']}), à "
        f"{station['distance_km']:.1f} km du lieu, à {station['altitude_m']:.0f} m d'altitude ({altitude_lieu}) : "
        f"température, humidité, pression, vent et rayonnement global ; ni l'écart d'altitude ni l'îlot de chaleur "
        f"ne sont corrigés"]
    if ecartees:
        remarques.append("stations plus proches écartées : " + " ; ".join(ecartees))
    if temperature_a_la_plus_proche:
        remarques += _remarques_de_temperature(station, thermometre, thermometres_ecartes, altitude_m,
                                               None if t_proche is None else (t_interpolees, t_prises), dossier)
    remarques.append("heures manquantes comblées : " + (", ".join(comblees) if comblees else "aucune")
                     + f" (un trou de {TROU_INTERPOLE_MAX_H} h au plus interpolé, un plus long pris à NASA POWER)")
    if pression_dite:
        remarques.append(pression_dite)
    remarques += [
        f"direct et diffus : le partage de NASA POWER (maille d'environ 50 km), recalé sur le global mesuré ; "
        f"{cas['tout_diffus']} heures où POWER ne voit pas de direct et la station mesure du soleil : tout le global "
        f"en diffus ; {cas['plafonne']} heures au direct normal plafonné à {DIRECT_NORMAL_MAX_W_M2:.0f} W/m², "
        f"l'excès en diffus",
        "rayonnement du ciel et nébulosité de NASA POWER, heure par heure",
        f"été {annee} (juin à août) : {climats._moyenne_d_ete(temperatures):.1f} °C en moyenne, contre "
        f"{climats._moyenne_d_ete([float(d[climats.C_TEMPERATURE]) for d in donnees]):.1f} °C dans l'année type ; "
        f"{climats.chaleur(temperatures)}",
        "mesures Météo-France sous Licence Ouverte 2.0 (données climatologiques de base horaires, data.gouv.fr) ; "
        "données NASA POWER sous licence CC BY 4.0, à citer (projet POWER de NASA Langley, financé par la NASA Earth "
        "Science Division) ; l'usage commercial de POWER n'est pas écrit en toutes lettres par la NASA, non vérifié"]
    nom = f"année {annee} mesurée à {station['nom']}"
    if t_proche is not None:
        nom += f", température à {thermometre['nom']}"
    return climats.Climat(chemin, nom, remarques, annee)


def _remarques_de_temperature(station: dict, thermometre: dict, ecartees: List[str], altitude_m: Optional[float],
                              comblees: Optional[Tuple[int, int]], dossier: Path) -> List[str]:
    if comblees is None:
        rendu = [f"température à la station la plus proche : c'est déjà {station['nom']} ({station['numero']}), rien "
                 f"ne change"]
    else:
        ecart = (f", {thermometre['altitude_m'] - altitude_m:+.0f} m par rapport au lieu"
                 if altitude_m is not None and not math.isnan(thermometre["altitude_m"]) else "")
        rendu = [
            f"température de l'air à la station la plus proche qui la mesure : {thermometre['nom']} "
            f"({thermometre['numero']}), à {thermometre['distance_km']:.1f} km, à {thermometre['altitude_m']:.0f} m "
            f"d'altitude{ecart}, {_part_batie(thermometre, dossier)} dans le km² centré sur elle ; le reste (humidité, vent, "
            f"pression, rayonnement) de {station['nom']}",
            f"rosée de {station['nom']} gardée, humidité relative recalculée sur la température de "
            f"{thermometre['nom']} ; rayonnement du ciel de NASA POWER inchangé ; heures de température comblées : "
            f"{comblees[0]} interpolées, {comblees[1]} prises à {station['nom']} décalée de l'écart moyen de la même "
            f"heure",
            f"pour prendre aussi la température à {station['nom']} : [lieu] temperature_a_la_station_la_plus_proche = false"]
    if ecartees:
        rendu.append("stations de température plus proches écartées : " + " ; ".join(ecartees))
    rendu.append("une station de centre-ville peut être dans un parc ou un jardin, plus frais le jour qu'une rue ; "
                 "l'îlot de chaleur du bâtiment lui-même n'est pas corrigé (verification/ilot_de_chaleur/LISEZMOI.md)")
    return rendu


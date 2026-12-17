"""Une année type MESURÉE : 12 mois réels de la station Météo-France la plus proche, choisis comme le fait la norme
EN ISO 15927-4, en option ([lieu] climat = "type_mesuree").

POURQUOI. L'année type de PVGIS tire sa température d'ERA5, à maille d'environ 30 km : mesuré sur 6 villes, son cycle
du jour est écrasé, la nuit plus chaude que l'aéroport dans 4 villes sur 6 et l'après-midi plus fraîche dans 5, avec
24 à 105 % de ses degrés-heures au-dessus de 26 °C [M : verification/ilot_de_chaleur/LISEZMOI.md, partie 8]. Une
année type faite de mois mesurés garde le cycle du jour de la station.

LA MÉTHODE.
  - La station COMPLÈTE : la plus proche du lieu, dans son département, à moins de `annee_mesuree.DISTANCE_MAX_KM`,
    qui mesure toute l'année (température, humidité, vent, direction, global, 2 % d'heures manquantes au plus, comme
    annee_mesuree) au moins `ANNEES_MIN` années sur `PERIODE`. Plus proche mais moins longue, une station est écartée.
  - Les MOIS : pour chaque mois du calendrier, parmi ces années, la statistique de Finkelstein-Schafer (l'écart moyen
    entre la distribution des valeurs journalières du mois de l'année et celle du mois sur toutes les années) de la
    température moyenne, de l'humidité relative moyenne et du global du jour ; les années classées par grandeur, les
    rangs additionnés ; des 3 premières, celle dont le vent moyen du mois s'écarte le moins de la moyenne. C'est la
    procédure de la norme EN ISO 15927-4 telle que la décrivent des textes qui la citent ; LE TEXTE DE LA NORME N'A PAS
    ÉTÉ LU (payant) : l'humidité relative plutôt qu'une autre grandeur d'humidité, les jours en temps universel et les
    raccords de `RACCORD_H` heures sont des choix [H].
  - Chaque mois retenu est écrit par la chaîne d'annee_mesuree (station complète, NASA POWER pour le partage du soleil,
    le rayonnement du ciel et la nébulosité), puis les mois sont mis bout à bout. Aux raccords entre 2 mois, et entre
    décembre et janvier, la température, la rosée, la pression et le vent des `RACCORD_H` heures autour de minuit sont
    interpolés en ligne droite ; le soleil ne l'est pas (il est nul à minuit).
  - La TEMPÉRATURE de l'air, par défaut ([lieu] temperature_a_la_station_la_plus_proche = false la retire), vient de la
    station la plus proche qui la mesure (`THERMOMETRE_ANNEES_MIN` années à 90 % des heures au moins) : un mois qu'elle
    a mesuré (90 % des heures) est pris tel quel, ses trous comblés par la station complète décalée de l'écart moyen ;
    un mois qu'elle n'a pas mesuré (les stations de centre ne mesurent que depuis 2018 à 2020) est la station complète
    plus l'écart moyen entre les 2 stations, par mois et heure UTC, sur leurs années communes. Mesuré sur 5 villes :
    ajouté à une année mesurée, cet écart retrouve 86 à 93 % des degrés-heures de la station de centre dans 4 villes,
    57 % à Paris, et les degrés-jours au degré près [M : même LISEZMOI, partie 8.3]. La rosée de la station complète
    est gardée, l'humidité relative recalculée, comme annee_mesuree.

LA PÉRIODE. `PERIODE` = 2010 à 2024, 15 ans : la norme en demande 10 au moins [S, résumé de la norme : « at least ten
years » non lu dans le texte ; H]. Le climat se réchauffe : les mois retenus disent l'année ; le compte rendu dit leur
année moyenne et la compare à celle de PVGIS (12 mois pris de 2005 à 2023).

CE QUE CELA DEMANDE. Les fichiers horaires de Météo-France du département pour 2010-2019 et 2020-2024 (de 23 Mo à
Paris à 107 Mo à Marseille [M], une fois), et une année de NASA POWER (1,8 Mo) par année retenue, 12 au plus. Le 1er
calcul lit les 2 fichiers et chaque année retenue : de 96 à 279 s sur 6 villes, fichiers de Météo-France déjà en cache
[M, 17/12/2026] ; le fichier écrit et le choix des mois restent en cache.

REFUS : le département inconnu ; aucune station complète à moins de 25 km qui mesure `ANNEES_MIN` années entières ; une
année que la station ne peut plus écrire (annee_mesuree la refuse), quand il n'en reste pas assez.

LIMITES, dites dans le compte rendu : une station voit son terrain (souvent un aéroport) ; la température du centre
peut être celle d'un parc ; l'écart moyen lisse les nuits fortes ; seul le département du lieu est cherché ; une année
type est faite pour le chauffage et le froid moyens, pas pour une canicule (la norme le dit elle-même, d'après ses
résumés [H]).
"""

from __future__ import annotations

import array
import datetime
import gzip
import json
import math
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from rayflect.io import annee_mesuree, meteo

PERIODE = (2010, 2024)              # [H] 15 ans ; 2 fichiers de Météo-France par département
ANNEES_MIN = 10                     # [H] la norme demande 10 ans au moins (d'après ses résumés)
THERMOMETRE_ANNEES_MIN = 3          # [H] la station de température : 3 années à 90 % des heures au moins
PART_MESUREE_MIN = 0.90             # [H] une année ou un mois de température compte à 90 % des heures
HEURES_DU_JOUR_MIN = 20             # [H] un jour compte dans la statistique s'il a 20 heures mesurées
RACCORD_H = 8                       # [H] heures interpolées autour de chaque minuit entre 2 mois
CODES = ("T", "U", "FF", "DD", "GLO")
VERSION = 1                         # change le nom des fichiers du cache si la méthode change
JOURS_DU_MOIS = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)


class TypeIndisponible(RuntimeError):
    """L'année type mesurée ne peut pas être faite pour ce lieu : le message dit pourquoi et quoi faire."""


# --- Lecture ----------------------------------------------------------------------------------------------------------

def _origine() -> datetime.datetime:
    return datetime.datetime(PERIODE[0], 1, 1)


def _rang(t: datetime.datetime) -> int:
    return int((t - _origine()).total_seconds() // 3600)


def heures_de_la_periode() -> int:
    return _rang(datetime.datetime(PERIODE[1] + 1, 1, 1))


def lire(departement: str, latitude: float, longitude: float, dossier) -> Dict[str, dict]:
    """Les stations du département à moins de DISTANCE_MAX_KM du lieu et leurs mesures horaires (UTC) de la période,
    NaN quand elles manquent. Une seule lecture par fichier."""
    n = heures_de_la_periode()
    fichiers = []
    for annee in range(PERIODE[0], PERIODE[1] + 1):
        try:
            fichier = annee_mesuree.fichier_du_departement(departement, annee, dossier)
        except annee_mesuree.StationIndisponible as erreur:
            raise TypeIndisponible(str(erreur)) from erreur
        if fichier not in fichiers:
            fichiers.append(fichier)
    stations: Dict[str, dict] = {}
    loin = set()
    for fichier in fichiers:
        with gzip.open(fichier, "rt", encoding="latin-1", newline="") as f:
            colonnes = f.readline().rstrip("\r\n").split(";")
            rang = {nom: k for k, nom in enumerate(colonnes)}
            for ligne in f:
                champs = ligne.rstrip("\r\n").split(";")
                numero = champs[rang["NUM_POSTE"]]
                if numero in loin:
                    continue
                s = stations.get(numero)
                if s is None:
                    lat, lon = float(champs[rang["LAT"]]), float(champs[rang["LON"]])
                    d = annee_mesuree.distance_km(latitude, longitude, lat, lon)
                    if d > annee_mesuree.DISTANCE_MAX_KM:
                        loin.add(numero)
                        continue
                    s = stations[numero] = {
                        "numero": numero, "nom": champs[rang["NOM_USUEL"]].strip(), "latitude": lat, "longitude": lon,
                        "altitude_m": float(champs[rang["ALTI"]] or "nan"), "distance_km": d,
                        "mesures": {c: array.array("f", [math.nan]) * n for c in CODES}}
                quand = champs[rang["AAAAMMJJHH"]]
                if not str(PERIODE[0]) <= quand[:4] <= str(PERIODE[1]):
                    continue
                k = _rang(datetime.datetime(int(quand[:4]), int(quand[4:6]), int(quand[6:8]), int(quand[8:10])))
                for code in CODES:
                    texte = champs[rang[code]] if code in rang else ""
                    if texte != "":
                        s["mesures"][code][k] = float(texte)
    return stations


def _bornes(annee: int) -> Tuple[int, int]:
    return _rang(datetime.datetime(annee, 1, 1)), _rang(datetime.datetime(annee + 1, 1, 1))


def _part(serie, debut: int, fin: int) -> float:
    return sum(1 for k in range(debut, fin) if not math.isnan(serie[k])) / max(1, fin - debut)


def annees_completes(station: dict) -> List[int]:
    """Les années où la station mesure T, U, FF, DD et GLO à 2 % d'heures manquantes au plus (annee_mesuree)."""
    rendu = []
    for annee in range(PERIODE[0], PERIODE[1] + 1):
        debut, fin = _bornes(annee)
        if all(_part(station["mesures"][c], debut, fin) >= 1.0 - annee_mesuree.PART_MANQUANTE_MAX for c in CODES):
            rendu.append(annee)
    return rendu


def annees_de_temperature(station: dict) -> List[int]:
    rendu = []
    for annee in range(PERIODE[0], PERIODE[1] + 1):
        if _part(station["mesures"]["T"], *_bornes(annee)) >= PART_MESUREE_MIN:
            rendu.append(annee)
    return rendu


def choisir_la_station(stations: Dict[str, dict]) -> Tuple[dict, List[int], List[str]]:
    """La station complète la plus proche qui a ANNEES_MIN années entières ; ses années ; les plus proches écartées."""
    ecartees = []
    for s in sorted(stations.values(), key=lambda s: s["distance_km"]):
        if all(math.isnan(v) for v in s["mesures"]["GLO"]):
            continue                                    # pas de rayonnement : ni complète, ni à dire
        annees = annees_completes(s)
        if len(annees) >= ANNEES_MIN:
            return s, annees, ecartees
        ecartees.append(f"{s['nom']} ({s['numero']}), à {s['distance_km']:.1f} km, {len(annees)} années entières "
                        f"sur {PERIODE[0]}-{PERIODE[1]}")
    raise TypeIndisponible(
        f"aucune station Météo-France du département, à moins de {annee_mesuree.DISTANCE_MAX_KM:.0f} km, ne mesure "
        f"température, humidité, vent et rayonnement {ANNEES_MIN} années entières sur {PERIODE[0]}-{PERIODE[1]}"
        + (" (" + " ; ".join(ecartees) + ")" if ecartees else "") + " : garder l'année type de PVGIS")


def choisir_le_thermometre(stations: Dict[str, dict], complete: dict) -> Tuple[Optional[dict], List[int]]:
    """La station la plus proche qui mesure la température THERMOMETRE_ANNEES_MIN années, ou None si c'est la
    complète ; ses années."""
    for s in sorted(stations.values(), key=lambda s: s["distance_km"]):
        if s is complete:
            return None, []
        annees = annees_de_temperature(s)
        if len(annees) >= THERMOMETRE_ANNEES_MIN:
            return s, annees
    return None, []


def ecart_moyen(thermometre: dict, complete: dict, annees: Sequence[int]) -> List[List[float]]:
    """L'écart moyen thermomètre - complète, [mois - 1][heure UTC], sur les heures communes des années données."""
    s = [[0.0] * 24 for _ in range(12)]
    n = [[0] * 24 for _ in range(12)]
    a_, b_ = thermometre["mesures"]["T"], complete["mesures"]["T"]
    for annee in annees:
        debut, fin = _bornes(annee)
        t = datetime.datetime(annee, 1, 1)
        for k in range(debut, fin):
            a, b = a_[k], b_[k]
            if not (math.isnan(a) or math.isnan(b)):
                s[t.month - 1][t.hour] += a - b
                n[t.month - 1][t.hour] += 1
            t += datetime.timedelta(hours=1)
    return [[s[m][h] / n[m][h] if n[m][h] else 0.0 for h in range(24)] for m in range(12)]


# --- Le choix des mois (Finkelstein-Schafer) --------------------------------------------------------------------------

def _journalier(station: dict, annee: int, mois: int) -> Dict[str, List[float]]:
    """Les valeurs journalières (jours UTC) du mois : température et humidité moyennes, global du jour (J/cm²), vent
    moyen. Un jour sans HEURES_DU_JOUR_MIN heures mesurées d'une grandeur est sauté pour elle."""
    rendu: Dict[str, List[float]] = {"T": [], "U": [], "GLO": [], "FF": []}
    for jour in range(1, JOURS_DU_MOIS[mois - 1] + 1):
        k0 = _rang(datetime.datetime(annee, mois, jour))
        for code in rendu:
            valeurs = [v for v in station["mesures"][code][k0:k0 + 24] if not math.isnan(v)]
            if len(valeurs) >= HEURES_DU_JOUR_MIN:
                rendu[code].append(sum(valeurs) * (24.0 / len(valeurs)) if code == "GLO"
                                   else sum(valeurs) / len(valeurs))
    return rendu


def finkelstein_schafer(du_mois: Sequence[float], de_tous: Sequence[float]) -> float:
    """L'écart moyen entre la distribution cumulée des valeurs du mois et celle de toutes les années, aux valeurs du
    mois (Finkelstein et Schafer, 1971)."""
    if not du_mois:
        return math.inf
    tous = sorted(de_tous)
    mois = sorted(du_mois)

    def cumulee(serie, x):
        bas, haut = 0, len(serie)
        while bas < haut:                       # le nombre de valeurs <= x
            milieu = (bas + haut) // 2
            if serie[milieu] <= x:
                bas = milieu + 1
            else:
                haut = milieu
        return bas / len(serie)
    return sum(abs(cumulee(mois, x) - cumulee(tous, x)) for x in mois) / len(mois)


def choisir_les_mois(station: dict, annees: Sequence[int]) -> List[dict]:
    """Pour chaque mois : l'année retenue, et de quoi le dire (rangs, statistiques, vent)."""
    rendu = []
    for mois in range(1, 13):
        par_annee = {a: _journalier(station, a, mois) for a in annees}
        tous = {c: [v for j in par_annee.values() for v in j[c]] for c in ("T", "U", "GLO", "FF")}
        fs = {a: {c: finkelstein_schafer(j[c], tous[c]) for c in ("T", "U", "GLO")} for a, j in par_annee.items()}
        rangs = {a: 0 for a in annees}
        for c in ("T", "U", "GLO"):
            for r, a in enumerate(sorted(annees, key=lambda a: fs[a][c])):
                rangs[a] += r + 1
        premiers = sorted(annees, key=lambda a: (rangs[a], sum(fs[a].values())))[:3]
        vent = sum(tous["FF"]) / len(tous["FF"]) if tous["FF"] else 0.0

        def ecart_de_vent(a):
            v = par_annee[a]["FF"]
            return abs(sum(v) / len(v) - vent) if v else math.inf
        retenue = min(premiers, key=ecart_de_vent)
        rendu.append({"mois": mois, "annee": retenue, "premiers": premiers,
                      "fs": {c: round(fs[retenue][c], 4) for c in fs[retenue]}})
    return rendu


# --- L'écriture --------------------------------------------------------------------------------------------------------

def _raccorder(lignes: List[List[str]], debuts: Sequence[int]) -> None:
    """Aux débuts de mois (rangs de ligne), les RACCORD_H heures autour du raccord interpolées en ligne droite entre la
    dernière heure avant et la première après, pour la température, la rosée, la pression et le vent ; l'humidité
    relative suit. L'année est un cycle : décembre se raccorde à janvier."""
    from rayflect.io import climats

    n, demi = len(lignes), RACCORD_H // 2
    for b in debuts:
        avant, apres = (b - demi - 1) % n, (b + demi) % n
        for colonne in (climats.C_TEMPERATURE, climats.C_ROSEE, climats.C_PRESSION, climats.C_VENT):
            x0, x1 = float(lignes[avant][colonne]), float(lignes[apres][colonne])
            for j in range(1, RACCORD_H + 1):
                lignes[(b - demi - 1 + j) % n][colonne] = f"{x0 + (x1 - x0) * j / (RACCORD_H + 1):.2f}"
        for j in range(RACCORD_H):
            ligne = lignes[(b - demi + j) % n]
            t, rosee = float(ligne[climats.C_TEMPERATURE]), float(ligne[climats.C_ROSEE])
            rosee = min(rosee, t)
            ligne[climats.C_ROSEE] = f"{rosee:.2f}"
            ligne[climats.C_HUMIDITE] = f"{min(100.0, max(1.0, annee_mesuree.humidite_relative(t, rosee))):.0f}"


def choisir(latitude: float, longitude: float, departement: Optional[str], dossier,
            temperature_a_la_plus_proche: bool = True) -> dict:
    """Le choix de la station, du thermomètre et des mois, gardé dans le cache (une lecture des fichiers par lieu)."""
    numero = annee_mesuree.departement_meteo_france(departement)
    if numero is None:
        raise TypeIndisponible("le département du lieu est inconnu, les stations ne peuvent pas être cherchées : "
                               "donner [lieu] adresse, ou garder l'année type de PVGIS")
    dossier = Path(dossier)
    garde = (dossier / f"type_mesuree_v{VERSION}_{numero}_{latitude:.3f}_{longitude:.3f}_{PERIODE[0]}_{PERIODE[1]}"
             f"{'_T' if temperature_a_la_plus_proche else ''}.json")
    if garde.exists():
        return json.loads(garde.read_text(encoding="utf-8"))
    stations = lire(numero, latitude, longitude, dossier)
    complete, annees, ecartees = choisir_la_station(stations)
    thermometre, ecart, communes = None, None, []
    if temperature_a_la_plus_proche:
        thermometre, annees_t = choisir_le_thermometre(stations, complete)
        if thermometre is not None:
            communes = sorted(set(annees_t) & set(annees_de_temperature(complete)))
            if len(communes) < THERMOMETRE_ANNEES_MIN:
                thermometre = None
            else:
                ecart = ecart_moyen(thermometre, complete, communes)
    mois = choisir_les_mois(complete, annees)
    rendu = {"departement": numero, "complete": _fiche(complete), "annees": annees, "ecartees": ecartees,
             "thermometre": _fiche(thermometre) if thermometre else None, "communes": communes, "ecart": ecart,
             "mois": mois}
    if thermometre is not None:
        for m in mois:
            debut = _rang(datetime.datetime(m["annee"], m["mois"], 1))
            fin = debut + 24 * JOURS_DU_MOIS[m["mois"] - 1]
            m["temperature_mesuree"] = _part(thermometre["mesures"]["T"], debut, fin) >= PART_MESUREE_MIN
        rendu["thermometre_t"] = {str(m["annee"]): _annee_de(thermometre["mesures"]["T"], m["annee"])
                                  for m in mois if m["temperature_mesuree"]}
    meteo.deposer(garde, json.dumps(rendu).encode("utf-8"))
    return rendu


def _fiche(s: dict) -> dict:
    return {c: s[c] for c in ("numero", "nom", "latitude", "longitude", "altitude_m", "distance_km")}


def _annee_de(serie, annee: int) -> List[Optional[float]]:
    debut, fin = _bornes(annee)
    return [None if math.isnan(v) else round(v, 2) for v in serie[debut:fin]]


def annee_type_mesuree(latitude: float, longitude: float, chemin_type: Path, dossier, departement: Optional[str],
                       altitude_m: Optional[float] = None, temperature_a_la_plus_proche: bool = True):
    """L'année type mesurée du lieu, au format de son année type de PVGIS. Rend un climats.Climat."""
    from rayflect.io import climats

    choix = choisir(latitude, longitude, departement, dossier, temperature_a_la_plus_proche)
    complete, thermometre = choix["complete"], choix["thermometre"]
    nom_fichier = (f"type_mesuree_v{VERSION}_{complete['numero']}"
                   f"{'_T' + thermometre['numero'] if thermometre else ''}_{latitude:.3f}_{longitude:.3f}.epw")
    chemin = Path(dossier) / nom_fichier
    en_tete, _ = climats._type(chemin_type)
    fuseau = climats._fuseau(en_tete)
    lignes: List[List[str]] = []
    debuts: List[int] = []
    mesurees = decalees = 0
    annees_faites: Dict[int, List[List[str]]] = {}
    for m in choix["mois"]:
        annee = m["annee"]
        if annee not in annees_faites:
            try:
                une = annee_mesuree.annee_mesuree(latitude, longitude, annee, chemin_type, dossier, departement,
                                                  altitude_m, False, numero_station=complete["numero"])
            except annee_mesuree.StationIndisponible as erreur:
                raise TypeIndisponible(f"l'année {annee}, retenue pour le mois {m['mois']}, ne s'écrit pas : "
                                       f"{erreur}") from erreur
            annees_faites[annee] = climats._type(une.chemin)[1]
        rangs = [k for k, d in enumerate(annees_faites[annee]) if int(d[1]) == m["mois"]]
        instants = annee_mesuree.heures_utc(annee, fuseau)
        mesures_t = choix.get("thermometre_t", {}).get(str(annee)) if thermometre is not None else None
        debuts.append(len(lignes))
        for k in rangs:
            ligne = list(annees_faites[annee][k])
            if thermometre is not None:
                t = instants[k]
                heure = int((t - datetime.datetime(annee, 1, 1)).total_seconds() // 3600)
                mesuree = mesures_t[heure] if mesures_t and 0 <= heure < len(mesures_t) else None
                if m["temperature_mesuree"] and mesuree is not None:
                    temperature = mesuree
                    mesurees += 1
                else:
                    temperature = float(ligne[climats.C_TEMPERATURE]) + choix["ecart"][t.month - 1][t.hour]
                    decalees += 1
                rosee = min(float(ligne[climats.C_ROSEE]), temperature)
                ligne[climats.C_TEMPERATURE] = f"{temperature:.1f}"
                ligne[climats.C_ROSEE] = f"{rosee:.1f}"
                ligne[climats.C_HUMIDITE] = \
                    f"{min(100.0, max(1.0, annee_mesuree.humidite_relative(temperature, rosee))):.0f}"
            lignes.append(ligne)
    if len(lignes) != climats.HEURES:
        raise TypeIndisponible(f"les 12 mois font {len(lignes)} heures au lieu de 8 760")
    _raccorder(lignes, debuts)
    meteo.ecrire_epw(en_tete, lignes, "Rayflect : annee type mesuree (EN ISO 15927-4, 12 mois de " +
                     f"{PERIODE[0]}-{PERIODE[1]}) a {complete['nom']} ({complete['numero']}), Meteo-France "
                     "(Licence Ouverte 2.0) et NASA POWER (CC BY 4.0)", chemin)
    type_ = [float(d[climats.C_TEMPERATURE]) for d in climats._type(chemin_type)[1]]
    faites = [float(d[climats.C_TEMPERATURE]) for d in lignes]
    nom = f"année type mesurée à {complete['nom']}" + (f", température à {thermometre['nom']}" if thermometre else "")
    return climats.Climat(chemin, nom, _remarques(choix, altitude_m, type_, faites, mesurees, decalees))


def _remarques(choix: dict, altitude_m: Optional[float], type_: Sequence[float], faites: Sequence[float],
               mesurees: int, decalees: int) -> List[str]:
    from rayflect.io import climats

    complete, thermometre = choix["complete"], choix["thermometre"]
    retenus = ", ".join(f"{m['mois']}/{m['annee']}" for m in choix["mois"])
    ete = [m["annee"] for m in choix["mois"] if m["mois"] in climats.MOIS_D_ETE]
    lieu = f"le lieu à {altitude_m:.0f} m" if altitude_m is not None else "l'altitude du lieu inconnue"
    rendu = [
        f"année type mesurée : 12 mois réels choisis par la statistique de Finkelstein-Schafer (température, humidité, "
        f"rayonnement, puis vent ; la procédure de la norme EN ISO 15927-4 d'après ses descriptions, texte non lu) "
        f"parmi {len(choix['annees'])} années entières de {PERIODE[0]} à {PERIODE[1]} à la station {complete['nom']} "
        f"({complete['numero']}), à {complete['distance_km']:.1f} km, {complete['altitude_m']:.0f} m ({lieu})",
        f"mois retenus : {retenus} ; étés de {', '.join(str(a) for a in ete)}, année moyenne des 12 mois "
        f"{sum(m['annee'] for m in choix['mois']) / 12:.0f} (l'année type de PVGIS tire les siens de 2005 à 2023) : le "
        f"climat se réchauffe, un mois ancien est plus frais qu'un mois récent",
        f"raccords entre mois : {RACCORD_H} heures interpolées autour de minuit (température, rosée, pression, vent)"]
    if choix["ecartees"]:
        rendu.append("stations complètes plus proches écartées, trop peu d'années : " + " ; ".join(choix["ecartees"]))
    if thermometre is not None:
        e = choix["ecart"]
        nuit = sum(e[m - 1][h] for m in climats.MOIS_D_ETE for h in range(0, 5)) / 15
        jour = sum(e[m - 1][h] for m in climats.MOIS_D_ETE for h in range(12, 16)) / 12
        rendu.append(
            f"température de l'air à {thermometre['nom']} ({thermometre['numero']}), à "
            f"{thermometre['distance_km']:.1f} km, {thermometre['altitude_m']:.0f} m : mesurée pour {mesurees} heures ; "
            f"pour {decalees} heures, des mois qu'elle n'a pas mesurés, {complete['nom']} plus l'écart moyen entre les 2 "
            f"de {choix['communes'][0]} à {choix['communes'][-1]} (nuit d'été {nuit:+.2f} K, après-midi d'été "
            f"{jour:+.2f} K) ; rosée de {complete['nom']} gardée, humidité recalculée ; une station de centre peut "
            f"être dans un parc ; [lieu] temperature_a_la_station_la_plus_proche = false prend tout à {complete['nom']}")
    rendu += [
        f"été (juin à août) : {climats._moyenne_d_ete(faites):.1f} °C en moyenne, contre "
        f"{climats._moyenne_d_ete(type_):.1f} °C dans l'année type de PVGIS ; {climats.chaleur(faites)}, contre "
        f"{climats.chaleur(type_)}",
        "une année type est faite pour le chauffage et le froid d'une année moyenne, pas pour une canicule : "
        "climat = \"ete_le_plus_chaud\" ou une année réelle pour cela",
        "mesures Météo-France sous Licence Ouverte 2.0 ; NASA POWER sous CC BY 4.0 (partage du soleil, rayonnement "
        "du ciel, nébulosité), l'usage commercial de POWER n'est pas écrit en toutes lettres, non vérifié"]
    return rendu

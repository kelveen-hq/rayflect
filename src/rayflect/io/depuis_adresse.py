"""Un bâtiment depuis une adresse : des données publiques ouvertes vers un bâtiment commun, version 1.

    rayflect releve --adresse "1 place X, Ville" --sortie batiment.json

écrit un fichier au format du bâtiment commun (`io/lecture_batiment_commun`), qu'une étude joue par
`maquette = "batiment.json"`. Chaque valeur y porte sa provenance ; ce qu'aucune base ne dit est soit supposé,
et dit comme tel, soit laissé à demander.

LES SOURCES, TOUTES EN LIGNE ET SANS CLÉ (conditions lues le 09/12/2026, voir `SOURCES`) :

  1. Le géocodeur de la Géoplateforme (IGN), qui s'appuie sur la Base Adresse Nationale : la position de
     l'adresse, sa commune, et sa clé d'interopérabilité (`id`, par exemple 33281_1870_00060). Une adresse
     reconnue à la rue seulement ne suffit pas : il faut un numéro.
  2. Le Référentiel national des bâtiments (RNB) : les bâtiments rattachés à cette clé d'adresse, avec leur
     identifiant BD TOPO (`ext_ids`). Le paramètre `cle_interop_ban` n'est pas décrit dans la documentation
     de l'API lue le 09/12/2026 ; il répond (mesuré le même jour).
  3. La BD TOPO de l'IGN (couche `BDTOPO_V3:batiment`, déjà lue par `environnement`) : le contour du bâtiment
     retenu, sa hauteur, son nombre d'étages, son usage, sa date d'apparition, l'altitude du sol, et les
     contours des bâtiments qui le touchent (les murs mitoyens).
  4. La Base de données nationale des bâtiments (BDNB, CSTB), par son API ouverte (sans clé, 10 lignes par
     appel) : l'année de construction, le nombre de niveaux, la hauteur moyenne, le vitrage d'un DPE. Elle
     décrit un GROUPE de bâtiments (tous ceux de l'adresse, ou d'une parcelle), pas le bâtiment retenu : elle
     ne sert qu'à défaut de la BD TOPO, et c'est dit.

QUEL BÂTIMENT, QUAND L'ADRESSE EN TOUCHE PLUSIEURS. Mesuré le 09/12/2026 : le RNB rattache 8 bâtiments au
numéro de l'hôtel de ville de Mérignac. La règle, dans l'ordre :
  - `batiment` donné (identifiant RNB ou BD TOPO) : celui-là, s'il est parmi les candidats ;
  - sinon, parmi les bâtiments que le RNB rattache à l'adresse, celui qui contient le point de l'adresse ;
  - sinon le plus grand par son emprise [H : le bâtiment principal d'une adresse est le plus grand] ;
  - sans réponse du RNB, le bâtiment de la BD TOPO qui contient le point, sinon le plus proche à moins de
    `DISTANCE_MAX_M`.
Les autres candidats sont listés dans ce qui manque, avec leur identifiant, pour en choisir un autre.

CE QUI RESTE SUPPOSÉ. La part vitrée des façades n'est lue dans aucune de ces bases : elle se donne
(`part_vitree`, provenance « saisie »), sinon elle vaut `PART_VITREE_SUPPOSEE` [H], la même pour toutes les
périodes, faute de source. La BDNB porte un champ `pourcentage_surface_baie_vitree_exterieur`, issu d'un DPE ;
sa définition n'a pas été trouvée le 09/12/2026 : il est rapporté, pas repris. Le nombre de niveaux, quand
aucune base ne le dit, vient de la hauteur et de `HAUTEUR_D_ETAGE_SUPPOSEE_M` [H].

CE QUI N'EST PAS FAIT. Les baies réelles (leur nombre, leur place) : le vitrage de chaque façade est réparti
en baies régulières par le lecteur du bâtiment commun. Le toit, la teinte des murs, l'usage tertiaire précis,
le système de chauffage, les parties non chauffées : à demander. Un bâtiment en plusieurs morceaux : seul le
plus grand est repris.

DANS L'ÉTUDE, LE LIEU EST CELUI DU BÂTIMENT. Le bâtiment commun porte sa position (le centre du contour), que
`lieu.choisir` prend avant le point de l'adresse : mesuré le 09/12/2026, ce point est à 100 m du bâtiment à Mérignac,
et les voisins posés autour de lui n'étaient pas calés (`environnement.caler`, 40 m de recherche).

Ce module envoie aux services l'adresse donnée, sa clé d'interopérabilité et des coordonnées. Rien d'autre ne
sort. Les réponses sont gardées dans le cache (`cache.dossier("adresses")`), hors du dépôt.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Dict, List, Optional, Sequence, Tuple

from rayflect import cache, lieu as lieux
from rayflect.environnement import COUCHE as COUCHE_BDTOPO, SERVICE as SERVICE_BDTOPO, vers_metres
from rayflect.io import lecture_batiment_commun as commun
from rayflect.io.releve import secteur

RNB = "https://rnb-api.beta.gouv.fr/api/alpha/buildings/"
BDNB = "https://api.bdnb.io/v1/bdnb/donnees/batiment_groupe_complet/adresse"
CHAMPS_BDNB = ("batiment_groupe_id", "annee_construction", "nb_niveau", "hauteur_mean", "usage_niveau_1_txt",
               "type_vitrage", "pourcentage_surface_baie_vitree_exterieur", "type_energie_chauffage",
               "s_geom_groupe", "cle_interop_adr_principale_ban")

# [S] Conditions lues le 09/12/2026, page par page.
SOURCES = {
    "geocodeur": ("Géocodeur de la Géoplateforme (IGN), données BAN, BD TOPO et Parcellaire Express",
                  "Licence Ouverte 2.0 (etalab-2.0) ; 50 requêtes par seconde et par adresse IP",
                  "cartes.gouv.fr/aide/fr/guides-utilisateur/utiliser-les-services-de-la-geoplateforme/geocodage/"),
    "rnb": ("Référentiel national des bâtiments (RNB)", "Licence Ouverte 2.0 ; 20 requêtes par seconde et par "
            "adresse IP", "www.data.gouv.fr/datasets/referentiel-national-des-batiments/ ; "
            "rnb-fr.gitbook.io/documentation/api-et-outils/api-batiments"),
    "bd_topo": ("BD TOPO de l'IGN, couche bâtiment, par le service WFS de la Géoplateforme",
                "Licence Ouverte 2.0", "www.data.gouv.fr/datasets/bd-topo-r/"),
    "bdnb": ("Base de données nationale des bâtiments (BDNB) du CSTB, API ouverte",
             "Licence Ouverte 2.0 ; sans clé, 10 000 requêtes par mois et 120 par minute et par adresse IP",
             "www.data.gouv.fr/datasets/base-de-donnees-nationale-des-batiments/ ; bdnb.io/services/services_api/"),
}

PART_VITREE_SUPPOSEE = 0.20         # [H] sans source : part du mur en verre, à demander
HAUTEUR_D_ETAGE_SUPPOSEE_M = 3.0    # [H] comme `environnement.HAUTEUR_PAR_ETAGE_M`
DISTANCE_MAX_M = 25.0               # [H] sans le RNB, un bâtiment plus loin du point n'est pas celui de l'adresse
MARGE_M = 40.0                      # [H] la carte s'étend autour des candidats, pour voir leurs mitoyens
SIMPLIFICATION_M = 0.5              # [H] les décrochements plus petits sont lissés
LONGUEUR_DE_FACADE_MIN_M = 2.0      # [H] un côté plus court reste un mur, sans façade ni baie
TOLERANCE_MITOYEN_M = 0.5           # [H] un voisin à moins de 0,5 m touche le mur
PART_MITOYENNE_MIN = 0.8            # [H] un mur touché sur 80 % de sa longueur est dit mitoyen
DELAI_S = 30.0
NOMBRE_MAX_BDTOPO = 2000


class AdresseNonReconstruite(ValueError):
    """Le bâtiment n'a pas pu être reconstruit : le message dit pourquoi et quoi donner."""


@dataclass
class Reponses:
    """Les réponses brutes des 4 services, telles qu'elles sont arrivées : les essais les rejouent."""
    adresse: str
    geocodage: dict
    rnb: Optional[dict] = None
    bdtopo: Optional[dict] = None
    bdnb: Optional[list] = None
    pannes: List[str] = field(default_factory=list)       # ce qui n'a pas répondu, dit tel quel


# ════════════════════════════════════════════════════════════════════════════
#  LES DEMANDES
# ════════════════════════════════════════════════════════════════════════════
def _obtenir(url: str, delai_s: float, rafraichir: bool = False) -> Any:
    """Une réponse JSON, gardée dans le cache sous l'empreinte de son adresse."""
    fichier = cache.dossier("adresses") / (hashlib.sha256(url.encode("utf-8")).hexdigest()[:24] + ".json")
    if fichier.exists() and not rafraichir:
        return json.loads(fichier.read_text(encoding="utf-8"))
    requete = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "rayflect"})
    with urllib.request.urlopen(requete, timeout=delai_s) as reponse:
        donnees = json.loads(reponse.read().decode("utf-8") or "null")
    cache.deposer(fichier, json.dumps(donnees, ensure_ascii=False).encode("utf-8"))
    return donnees


def _panne(erreur: Exception) -> str:
    if isinstance(erreur, urllib.error.HTTPError):
        return f"réponse HTTP {erreur.code}"
    if isinstance(erreur, TimeoutError) or "timed out" in str(erreur):
        return "délai dépassé"
    return str(erreur)


def _cadre(points_lon_lat: Sequence[Tuple[float, float]], marge_m: float) -> Tuple[float, float, float, float]:
    """(sud, ouest, nord, est) en degrés, autour des points, avec la marge."""
    lat0 = sum(p[1] for p in points_lon_lat) / len(points_lon_lat)
    d_lat = math.degrees(marge_m / lieux.RAYON_TERRE_M)
    d_lon = d_lat / math.cos(math.radians(lat0))
    return (min(p[1] for p in points_lon_lat) - d_lat, min(p[0] for p in points_lon_lat) - d_lon,
            max(p[1] for p in points_lon_lat) + d_lat, max(p[0] for p in points_lon_lat) + d_lon)


def _points_d_une_forme(forme: Optional[dict]) -> List[Tuple[float, float]]:
    if not isinstance(forme, dict):
        return []
    coords = forme.get("coordinates") or []
    if forme.get("type") == "Point":
        return [(float(coords[0]), float(coords[1]))]
    polygones = [coords] if forme.get("type") == "Polygon" else coords if forme.get("type") == "MultiPolygon" else []
    return [(float(p[0]), float(p[1])) for polygone in polygones for anneau in polygone[:1] for p in anneau]


def interroger(adresse: str, delai_s: float = DELAI_S, rafraichir: bool = False) -> Reponses:
    """Demande aux 4 services ce qu'ils savent de l'adresse. Le géocodeur et la BD TOPO sont indispensables :
    leur silence arrête tout. Le RNB et la BDNB complètent : leur silence est noté dans `pannes`."""
    adresse = " ".join(adresse.split())
    if len(adresse) < 3:
        raise AdresseNonReconstruite("adresse vide : à donner")
    url = f"{lieux.GEOCODEUR}?{urllib.parse.urlencode({'q': adresse, 'limit': '1'})}"
    try:
        geocodage = _obtenir(url, delai_s, rafraichir)
    except (OSError, ValueError) as erreur:
        raise AdresseNonReconstruite(f"le géocodeur de l'IGN ne répond pas ({_panne(erreur)}) : réessayer plus tard, "
                                     f"ou décrire le bâtiment par ses chiffres ([batiment])") from erreur
    reponses = Reponses(adresse, geocodage)
    trouve = (geocodage.get("features") or [None])[0]
    if trouve is None:
        return reponses
    proprietes = trouve.get("properties", {})
    points = [tuple(trouve["geometry"]["coordinates"][:2])]
    cle = proprietes.get("id")
    if cle and proprietes.get("type") == "housenumber":
        try:
            reponses.rnb = _obtenir(f"{RNB}?{urllib.parse.urlencode({'cle_interop_ban': cle})}", delai_s, rafraichir)
            for batiment in (reponses.rnb or {}).get("results") or []:
                points += _points_d_une_forme(batiment.get("shape")) or _points_d_une_forme(batiment.get("point"))
        except (OSError, ValueError) as erreur:
            reponses.pannes.append(f"RNB : {_panne(erreur)} ; le bâtiment est cherché autour du point de l'adresse")
        try:
            reponses.bdnb = _obtenir(f"{BDNB}?" + urllib.parse.urlencode(
                {"cle_interop_adr": f"eq.{cle}", "select": ",".join(CHAMPS_BDNB), "limit": "10"}), delai_s, rafraichir)
        except (OSError, ValueError) as erreur:
            reponses.pannes.append(f"BDNB : {_panne(erreur)} ; période et niveaux viennent de la seule BD TOPO")
    sud, ouest, nord, est = _cadre(points, MARGE_M)
    url = f"{SERVICE_BDTOPO}?" + urllib.parse.urlencode({
        "SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetFeature", "TYPENAMES": COUCHE_BDTOPO,
        "OUTPUTFORMAT": "application/json", "SRSNAME": "EPSG:4326", "COUNT": str(NOMBRE_MAX_BDTOPO),
        "BBOX": f"{sud:.6f},{ouest:.6f},{nord:.6f},{est:.6f},urn:ogc:def:crs:EPSG::4326"})
    try:
        reponses.bdtopo = _obtenir(url, max(delai_s, 60.0), rafraichir)
    except (OSError, ValueError) as erreur:
        raise AdresseNonReconstruite(f"la BD TOPO de l'IGN ne répond pas ({_panne(erreur)}) : le contour du bâtiment "
                                     f"est introuvable ; réessayer plus tard") from erreur
    return reponses


# ════════════════════════════════════════════════════════════════════════════
#  LE CHOIX DU BÂTIMENT
# ════════════════════════════════════════════════════════════════════════════
@dataclass
class Candidat:
    cleabs: str
    rnb_id: Optional[str]
    proprietes: dict
    contour_lon_lat: List[Tuple[float, float]]     # le plus grand morceau, sans répéter le premier point
    morceaux: int
    aire_m2: float = 0.0
    distance_m: float = 0.0


def _morceaux(geometrie: dict) -> List[List[Tuple[float, float]]]:
    coords = geometrie.get("coordinates") or []
    polygones = [coords] if geometrie.get("type") == "Polygon" else coords
    anneaux = []
    for polygone in polygones:
        if polygone and len(polygone[0]) >= 4:
            anneau = [(float(p[0]), float(p[1])) for p in polygone[0]]
            anneaux.append(anneau[:-1] if anneau[0] == anneau[-1] else anneau)
    return anneaux


def _ids_rnb(texte: Any) -> List[str]:
    return [m for m in re.split(r"[^0-9A-Za-z]+", str(texte or "")) if len(m) == 12]


def _candidats(bdtopo: dict, lat0: float, lon0: float) -> List[Candidat]:
    from shapely.geometry import Point, Polygon

    rendus = []
    for element in bdtopo.get("features") or []:
        proprietes = element.get("properties") or {}
        anneaux = _morceaux(element.get("geometry") or {})
        if not anneaux:
            continue
        en_metres = [Polygon([vers_metres(la, lo, lat0, lon0) for lo, la in a]).buffer(0) for a in anneaux]
        rang = max(range(len(anneaux)), key=lambda k: en_metres[k].area)
        rnb = _ids_rnb(proprietes.get("identifiants_rnb"))
        rendus.append(Candidat(str(proprietes.get("cleabs") or element.get("id")), rnb[0] if rnb else None, proprietes,
                               anneaux[rang], len(anneaux), round(sum(p.area for p in en_metres), 1),
                               round(min(p.distance(Point(0.0, 0.0)) for p in en_metres), 1)))
    return rendus


def choisir(reponses: Reponses, batiment: Optional[str] = None) -> Tuple[Candidat, List[Candidat], str, List[Candidat]]:
    """(le bâtiment retenu, les autres candidats de l'adresse, la règle qui l'a choisi, toute la carte)."""
    trouve = (reponses.geocodage.get("features") or [None])[0]
    lon0, lat0 = trouve["geometry"]["coordinates"][:2]
    carte = _candidats(reponses.bdtopo or {}, lat0, lon0)
    par_cleabs = {c.cleabs: c for c in carte}
    lies: List[Candidat] = []
    for fiche in (reponses.rnb or {}).get("results") or []:
        if fiche.get("is_active") is False:
            continue
        cles = [e.get("id") for e in fiche.get("ext_ids") or [] if e.get("source") == "bdtopo"]
        trouve_bd = next((par_cleabs[c] for c in cles if c in par_cleabs), None)
        if trouve_bd is None:
            trouve_bd = next((c for c in carte if fiche.get("rnb_id") and c.rnb_id == fiche.get("rnb_id")), None)
        if trouve_bd is not None and trouve_bd not in lies:
            trouve_bd.rnb_id = fiche.get("rnb_id") or trouve_bd.rnb_id
            lies.append(trouve_bd)
    if batiment:
        voulu = next((c for c in carte if batiment in (c.cleabs, c.rnb_id)), None)
        if voulu is None:
            raise AdresseNonReconstruite(f"le bâtiment {batiment} n'est pas sur la carte autour de l'adresse ; "
                                         f"candidats : {', '.join(_nom(c) for c in (lies or carte[:10]))}")
        return voulu, [c for c in lies if c is not voulu], "choisi par l'identifiant donné", carte
    if lies:
        dedans = [c for c in lies if c.distance_m == 0.0]
        if dedans:
            retenu, regle = dedans[0], "le bâtiment rattaché à l'adresse par le RNB qui contient son point"
        else:
            retenu = max(lies, key=lambda c: c.aire_m2)
            regle = (f"le plus grand des {len(lies)} bâtiments que le RNB rattache à l'adresse [H : le bâtiment "
                     f"principal]" if len(lies) > 1 else "le seul bâtiment que le RNB rattache à l'adresse")
        return retenu, [c for c in lies if c is not retenu], regle, carte
    proches = sorted((c for c in carte if c.distance_m <= DISTANCE_MAX_M), key=lambda c: c.distance_m)
    if not proches:
        raise AdresseNonReconstruite(f"aucun bâtiment de la BD TOPO à moins de {DISTANCE_MAX_M:g} m du point de "
                                     f"l'adresse : donner l'identifiant du bâtiment (--batiment)")
    regle = ("le bâtiment de la BD TOPO qui contient le point de l'adresse" if proches[0].distance_m == 0.0 else
             f"le bâtiment de la BD TOPO le plus proche du point de l'adresse, à {proches[0].distance_m:g} m "
             f"[H : le RNB ne rattache aucun bâtiment à l'adresse]")
    return proches[0], proches[1:], regle, carte


def _nom(c: Candidat) -> str:
    return f"{c.rnb_id or c.cleabs} ({c.aire_m2:.0f} m², à {c.distance_m:.0f} m du point de l'adresse)"


# ════════════════════════════════════════════════════════════════════════════
#  LE BÂTIMENT COMMUN
# ════════════════════════════════════════════════════════════════════════════
def _v(valeur: Any, provenance: str, detail: Optional[str] = None, **plus: Any) -> Dict[str, Any]:
    rendu: Dict[str, Any] = {"valeur": valeur, "provenance": provenance}
    if detail:
        rendu["detail"] = detail[:300]
    rendu.update({k: x for k, x in plus.items() if x is not None})
    return rendu


def periode(annee: int) -> str:
    """La période de construction de `hypotheses`, bornes comprises comme leur nom le dit."""
    for fin, nom in ((1948, "avant_1948"), (1974, "1949_1974"), (1988, "1975_1988"), (2000, "1989_2000"),
                     (2005, "2001_2005"), (2012, "2006_2012"), (2020, "2013_2020")):
        if annee <= fin:
            return nom
    return "2021_et_apres"


def _nombre(x: Any) -> Optional[float]:
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) else None


def _annee(texte: Any) -> Optional[int]:
    trouve = re.match(r"^(\d{4})", str(texte or ""))
    return int(trouve.group(1)) if trouve and 1000 <= int(trouve.group(1)) <= 2100 else None


def _version() -> str:
    try:
        from importlib.metadata import version

        return version("rayflect")
    except Exception:   # noqa: BLE001 : un paquet non installé n'a pas de version, ce n'est pas une erreur
        return "inconnue"


def construire(reponses: Reponses, part_vitree: Optional[float] = None, batiment: Optional[str] = None,
               le: Optional[str] = None) -> Dict[str, Any]:
    """Le bâtiment commun de l'adresse, depuis les réponses déjà obtenues : aucun réseau ici."""
    from shapely.geometry import LineString, Polygon
    from shapely.geometry.polygon import orient
    from shapely.ops import unary_union

    trouves = reponses.geocodage.get("features") or []
    if not trouves:
        raise AdresseNonReconstruite(f"adresse non reconnue : « {reponses.adresse} » (le géocodeur ne couvre que la "
                                     f"France)")
    proprietes = trouves[0].get("properties", {})
    score = float(proprietes.get("score", 0.0))
    if score < lieux.SCORE_MINIMAL:
        raise AdresseNonReconstruite(f"adresse non reconnue : « {reponses.adresse} » (au mieux « "
                                     f"{proprietes.get('label', '?')} », ressemblance {score * 100:.0f} %)")
    if proprietes.get("type") != "housenumber" and not batiment:
        raise AdresseNonReconstruite(
            f"adresse reconnue {lieux.PRECISIONS.get(str(proprietes.get('type')), 'de façon inconnue')} seulement "
            f"(« {proprietes.get('label')} ») : donner le numéro, ou l'identifiant du bâtiment (--batiment)")
    if part_vitree is not None and not 0.0 <= part_vitree <= 0.95:
        raise AdresseNonReconstruite(f"part vitrée {part_vitree} : elle va de 0 à 0,95")
    manques: List[str] = list(reponses.pannes)
    desaccords: List[str] = []
    ailleurs = lieux._autre_commune(reponses.adresse, proprietes)
    if ailleurs is not None:
        manques.append(f"LIEU À VÉRIFIER : l'adresse trouvée est à {ailleurs}, dont le nom n'est pas dans « "
                       f"{reponses.adresse} »")

    retenu, autres, regle, carte = choisir(reponses, batiment)
    if len((reponses.bdtopo or {}).get("features") or []) >= NOMBRE_MAX_BDTOPO:
        manques.append(f"la BD TOPO a rendu {NOMBRE_MAX_BDTOPO} bâtiments, sa limite : la carte est peut-être tronquée, "
                       f"des murs mitoyens peuvent manquer")
    p = retenu.proprietes
    lon_c = sum(x for x, _y in retenu.contour_lon_lat) / len(retenu.contour_lon_lat)
    lat_c = sum(y for _x, y in retenu.contour_lon_lat) / len(retenu.contour_lon_lat)
    # Le repère : un plan est-nord autour du centre du contour, le nord vrai sur l'axe y.
    forme = Polygon([vers_metres(la, lo, lat_c, lon_c) for lo, la in retenu.contour_lon_lat]).buffer(0)
    forme = orient(forme.simplify(SIMPLIFICATION_M, preserve_topology=True), sign=1.0)
    anneau = [(round(x, 3), round(y, 3)) for x, y in list(forme.exterior.coords)[:-1]]
    voisins = [Polygon([vers_metres(la, lo, lat_c, lon_c) for lo, la in c.contour_lon_lat]).buffer(0)
               for c in carte if c is not retenu]
    touche = unary_union(voisins).buffer(TOLERANCE_MITOYEN_M) if voisins else None
    bd = f"BD TOPO, objet {retenu.cleabs}"

    bc: Dict[str, Any] = {
        "schema": commun.FORMAT, "version": commun.VERSION, "empreinte_schema": commun.EMPREINTE_LUE,
        "id": f"rayflect-{retenu.rnb_id or retenu.cleabs}",
        "nom": str(proprietes.get("label") or reponses.adresse)[:200],
        "ecrit_par": {"outil": "rayflect", "version": _version()[:80], "le": le or date.today().isoformat()},
        "source_geometrie": {"type": "contour_public", "fichier": f"BD TOPO {retenu.cleabs}"},
    }
    identifiants = {"cleabs_bdtopo": retenu.cleabs[:40]}
    if retenu.rnb_id:
        identifiants["rnb_id"] = retenu.rnb_id
    bc["lieu"] = {"position": _v({"latitude": round(lat_c, 7), "longitude": round(lon_c, 7)}, "deduite",
                                 f"centre du contour {bd}"),
                  "adresse": str(proprietes.get("label") or reponses.adresse)[:200],
                  "commune": str(proprietes.get("city") or "")[:120] or None, "pays": "FR",
                  "identifiants": identifiants}
    if bc["lieu"]["commune"] is None:
        del bc["lieu"]["commune"]
    sol = _nombre(p.get("altitude_minimale_sol"))
    if sol is not None:
        bc["lieu"]["altitude_m"] = _v(round(sol, 1), "bd_topo", f"altitude_minimale_sol, {bd}")
    bc["repere"] = {"axes": "x_droite_y_haut", "unite": "m",
                    "nord_deg": _v(0, "deduite", "plan local est-nord autour du centre du contour : y vers le nord vrai"),
                    "origine": {"latitude": round(lat_c, 7), "longitude": round(lon_c, 7)}}
    bc["emprise_m"] = _v([list(q) for q in anneau], "bd_topo",
                         f"contour {bd}, lissé à {SIMPLIFICATION_M:g} m" + (
                             f" ; le plus grand de ses {retenu.morceaux} morceaux" if retenu.morceaux > 1 else ""))
    bc["aire_emprise_m2"] = _v(round(forme.area, 1), "deduite", "aire du contour lissé")
    manques.append(f"bâtiment retenu : {_nom(retenu)}, {regle} ; à confirmer")
    if autres:
        manques.append(f"{len(autres)} autre(s) bâtiment(s) à cette adresse, non repris : "
                       + " ; ".join(_nom(c) for c in sorted(autres, key=lambda c: -c.aire_m2)[:8])
                       + ". Pour en choisir un : --batiment <identifiant>")
    if retenu.morceaux > 1:
        manques.append(f"le contour BD TOPO a {retenu.morceaux} morceaux : seul le plus grand est repris")

    # LA BDNB : un groupe de bâtiments, lu à défaut de la BD TOPO
    groupe = next((g for g in reponses.bdnb or [] if isinstance(g, dict)), None)
    de_bdnb = (f"groupe {groupe.get('batiment_groupe_id')} de la BDNB, rattaché à l'adresse, qui peut compter plusieurs "
               f"bâtiments") if groupe else ""
    if groupe:
        bc["lieu"]["identifiants"]["bdnb_id"] = str(groupe.get("batiment_groupe_id"))[:60]
        if len(reponses.bdnb or []) > 1:
            manques.append(f"la BDNB rattache {len(reponses.bdnb)} groupes de bâtiments à l'adresse : seul le premier "
                           f"est lu")
    elif reponses.bdnb is not None:
        manques.append("la BDNB ne connaît pas cette adresse")

    # HAUTEUR ET NIVEAUX
    hauteur = _nombre(p.get("hauteur"))
    if hauteur and hauteur > 0:
        bc["hauteur_m"] = _v(round(hauteur, 2), "bd_topo", f"champ hauteur, {bd}")
    elif groupe and (_nombre(groupe.get("hauteur_mean")) or 0) > 0:
        hauteur = float(groupe["hauteur_mean"])
        bc["hauteur_m"] = _v(round(hauteur, 2), "bdnb", f"hauteur_mean, moyenne du {de_bdnb}")
        manques.append("hauteur : la BD TOPO ne la dit pas ; celle de la BDNB est une moyenne de groupe, à mesurer")
    else:
        hauteur = None
        manques.append("hauteur : ni la BD TOPO ni la BDNB ne la disent ; à mesurer")
    etages = _nombre(p.get("nombre_d_etages"))
    if etages and etages >= 1:
        bc["nombre_de_niveaux"] = _v(int(round(etages)), "bd_topo", f"champ nombre_d_etages, {bd}")
    elif groupe and (_nombre(groupe.get("nb_niveau")) or 0) >= 1:
        bc["nombre_de_niveaux"] = _v(int(round(groupe["nb_niveau"])), "bdnb", f"nb_niveau du {de_bdnb}")
        manques.append("nombre de niveaux : la BD TOPO ne le dit pas ; celui de la BDNB vaut pour le groupe, à compter")
    elif hauteur:
        n = max(1, int(round(hauteur / HAUTEUR_D_ETAGE_SUPPOSEE_M)))
        bc["nombre_de_niveaux"] = _v(n, "supposee", f"hauteur {hauteur:g} m partagée en étages de "
                                                    f"{HAUTEUR_D_ETAGE_SUPPOSEE_M:g} m supposés")
    else:
        bc["nombre_de_niveaux"] = _v(1, "supposee", "aucune base ne dit ni la hauteur ni les niveaux")
    niveaux_bdnb = _nombre(groupe.get("nb_niveau")) if groupe else None
    if etages and niveaux_bdnb and int(round(niveaux_bdnb)) != int(round(etages)):
        desaccords.append(f"niveaux : la BD TOPO dit {int(etages)}, la BDNB {int(groupe['nb_niveau'])} pour son groupe ; "
                          f"la BD TOPO est prise")

    # LES FAÇADES : une par côté du contour, mitoyenne quand un voisin la longe
    if part_vitree is not None:
        part, origine_part = float(part_vitree), "saisie"
        detail_part = f"part vitrée donnée, {part:g}"
    else:
        part, origine_part = PART_VITREE_SUPPOSEE, "supposee"
        detail_part = f"part vitrée de {PART_VITREE_SUPPOSEE:g} supposée [H], aucune base ne la dit"
    hauteur_des_murs = hauteur or HAUTEUR_D_ETAGE_SUPPOSEE_M * bc["nombre_de_niveaux"]["valeur"]
    facades, mitoyen_total = [], 0.0
    for k, (a, b) in enumerate(zip(anneau, anneau[1:] + anneau[:1])):
        longueur = math.dist(a, b)
        partage = 0.0
        if touche is not None and longueur > 2 * TOLERANCE_MITOYEN_M:
            # Le côté est raccourci de la tolérance à chaque bout : un voisin collé au côté d'à côté ne compte pas.
            u = ((b[0] - a[0]) / longueur * TOLERANCE_MITOYEN_M, (b[1] - a[1]) / longueur * TOLERANCE_MITOYEN_M)
            court = LineString([(a[0] + u[0], a[1] + u[1]), (b[0] - u[0], b[1] - u[1])])
            partage = court.intersection(touche).length
            if partage >= PART_MITOYENNE_MIN * court.length:
                partage = longueur
        mitoyen_total += partage
        if longueur < LONGUEUR_DE_FACADE_MIN_M:
            continue
        # Anneau direct : le dehors est à droite du parcours, la normale vaut (dy, -dx).
        azimut = round(math.degrees(math.atan2(b[1] - a[1], -(b[0] - a[0]))) % 360.0, 1) % 360.0
        facade: Dict[str, Any] = {
            "id": f"f{k}", "nom": f"côté {k} ({secteur(azimut)})",
            "azimut_deg": _v(azimut, "deduite", f"normale du côté {k} du contour"),
            "secteur": secteur(azimut), "longueur_m": _v(round(longueur, 2), "deduite", f"côté {k} du contour"),
            "segment_m": [list(a), list(b)],
        }
        if partage >= PART_MITOYENNE_MIN * longueur:
            facade["mitoyenne"] = _v(True, "deduite", f"un bâtiment de la BD TOPO longe {partage:.1f} m sur "
                                                      f"{longueur:.1f} m")
        else:
            facade["mitoyenne"] = _v(False, "deduite", "aucun bâtiment de la BD TOPO ne longe ce côté" if partage < 0.1
                                     else f"un bâtiment de la BD TOPO ne longe que {partage:.1f} m sur {longueur:.1f} m")
            if partage >= 1.0:
                manques.append(f"façade f{k} : mitoyenne sur {partage:.1f} m de ses {longueur:.1f} m ; prise libre, "
                               f"avec son vitrage entier")
            facade["vitrage_m2"] = _v(round(part * longueur * hauteur_des_murs, 2),
                                      "saisie" if origine_part == "saisie" else "supposee",
                                      f"{detail_part}, fois {longueur:.1f} m fois {hauteur_des_murs:g} m de haut")
        facades.append(facade)
    bc["facades"] = facades
    bc["longueur_mitoyenne_m"] = _v(round(mitoyen_total, 1), "deduite",
                                    f"côtés longés à moins de {TOLERANCE_MITOYEN_M:g} m par un autre bâtiment de la BD TOPO")
    if origine_part == "supposee":
        manques.append(f"part vitrée : {PART_VITREE_SUPPOSEE:g} supposée sur chaque façade libre, aucune base ne la "
                       f"dit ; à donner (--part-vitree), ou à relever")
    if groupe and _nombre(groupe.get("pourcentage_surface_baie_vitree_exterieur")) is not None:
        manques.append(f"la BDNB donne pourcentage_surface_baie_vitree_exterieur = "
                       f"{float(groupe['pourcentage_surface_baie_vitree_exterieur']):.3f} pour son groupe (d'un DPE) ; "
                       f"sa définition n'a pas été lue, elle n'est pas reprise")

    # PÉRIODE, VITRAGE, USAGE : ce qui décrit l'étude ; le lecteur propose la ligne à écrire
    enveloppe: Dict[str, Any] = {}
    an_bd, an_bdnb = _annee(p.get("date_d_apparition")), _annee(groupe.get("annee_construction") if groupe else None)
    if an_bd is not None:
        enveloppe["annee_construction"] = _v(an_bd, "bd_topo", f"champ date_d_apparition, {bd}")
    elif an_bdnb is not None:
        enveloppe["annee_construction"] = _v(an_bdnb, "bdnb", f"annee_construction du {de_bdnb}")
    else:
        manques.append("année de construction : ni la BD TOPO ni la BDNB ne la disent ; la période est à donner")
    if an_bd is not None and an_bdnb is not None and periode(an_bd) != periode(an_bdnb):
        desaccords.append(f"année de construction : {an_bd} pour la BD TOPO, {an_bdnb} pour le groupe de la BDNB ; la BD "
                          f"TOPO est prise")
    if "annee_construction" in enveloppe:
        annee = enveloppe["annee_construction"]["valeur"]
        enveloppe["periode"] = _v(periode(annee), "deduite", f"de l'année {annee}")
    vitrage = str(groupe.get("type_vitrage") or "").lower() if groupe else ""
    nom_vitrage = "triple" if "triple" in vitrage else "double" if "double" in vitrage else \
        "simple" if "simple" in vitrage else None
    if nom_vitrage:
        enveloppe["vitrage"] = _v(nom_vitrage, "bdnb", f"type_vitrage « {groupe['type_vitrage']} » d'un DPE du "
                                                       f"{de_bdnb}")
    if enveloppe:
        bc["enveloppe"] = enveloppe
    usage_bd = str(p.get("usage_1") or "")
    usage_bdnb = str(groupe.get("usage_niveau_1_txt") or "") if groupe else ""
    if usage_bd.lower().startswith("résidentiel"):
        bc["usage"] = _v("logement", "bd_topo", f"usage_1 « {usage_bd} », {bd}", confirmee=False)
    else:
        dits = [f"la BD TOPO dit « {usage_bd} »" if usage_bd else "", f"la BDNB « {usage_bdnb} »" if usage_bdnb else ""]
        manques.append("usage : " + (" ; ".join(d for d in dits if d) or "aucune base ne le dit")
                       + " ; à donner dans l'étude (usage)")
    if groupe and groupe.get("type_energie_chauffage"):
        manques.append(f"chauffage : la BDNB dit l'énergie « {groupe['type_energie_chauffage']} » (d'un DPE du groupe), "
                       f"pas le générateur ; à donner dans [energie]")
    manques += ["toit : genre, pente et teinte ne sont dans aucune de ces bases ; toit plat pris par le calcul",
                "baies : leur nombre et leur place ne sont dans aucune de ces bases ; le vitrage de chaque façade est "
                "réparti en baies régulières",
                "parties non chauffées, teinte des murs, climatisation : à demander"]
    bc["manques"] = [m[:500] for m in dict.fromkeys(manques)]
    if desaccords:
        bc["desaccords"] = [d[:500] for d in desaccords]
    return bc


# ════════════════════════════════════════════════════════════════════════════
#  LE COMPTE RENDU
# ════════════════════════════════════════════════════════════════════════════
LUES = {"bd_topo": "BD TOPO", "rnb": "RNB", "bdnb": "BDNB", "saisie": "donnée"}


def _valeurs(objet: Any, chemin: str = "") -> List[Tuple[str, dict]]:
    if isinstance(objet, dict):
        if "provenance" in objet and "valeur" in objet:
            return [(chemin, objet)]
        return [x for cle, valeur in objet.items() if cle not in ("manques", "desaccords")
                for x in _valeurs(valeur, f"{chemin}.{cle}" if chemin else cle)]
    if isinstance(objet, list):
        return [x for rang, valeur in enumerate(objet)
                for x in _valeurs(valeur, f"{chemin}[{valeur.get('id', rang) if isinstance(valeur, dict) else rang}]")]
    return []


def _court(valeur: Any) -> str:
    if isinstance(valeur, list):
        return f"{len(valeur)} points"
    if isinstance(valeur, dict):
        return ", ".join(f"{k} {v}" for k, v in valeur.items())
    return str(valeur)


# Les valeurs clés du bâtiment pour une étude, et où les trouver dans le bâtiment commun. Liste [H] : ce que
# l'étude ne peut pas tirer d'ailleurs. Chacune compte pour 1, sans pondération ; une valeur que plusieurs façades
# portent (le vitrage) est supposée dès qu'une façade l'est.
VALEURS_CLES = (("position", "lieu.position"), ("emprise", "emprise_m"), ("hauteur", "hauteur_m"),
                ("niveaux", "nombre_de_niveaux"), ("année de construction", "enveloppe.annee_construction"),
                ("usage", "usage"), ("vitrage", "vitrage_m2"), ("mitoyenneté", "longueur_mitoyenne_m"))
BASES = ("bd_topo", "rnb", "bdnb")


def completude(bc: Dict[str, Any]) -> Dict[str, List[str]]:
    """Les valeurs clés rangées par origine : lue (dans une base), donnee, deduite, supposee (ou absente)."""
    provenances: Dict[str, List[str]] = {}
    for chemin, champ in _valeurs(bc):
        cle = chemin.rsplit(".", 1)[-1] if chemin.startswith("facades[") else chemin
        provenances.setdefault(cle, []).append(champ["provenance"])
    rangs: Dict[str, List[str]] = {"lue": [], "donnee": [], "deduite": [], "supposee": []}
    for nom, chemin in VALEURS_CLES:
        vues = provenances.get(chemin, [])
        if not vues or any(p == "supposee" for p in vues):
            rangs["supposee"].append(nom)
        elif any(p == "saisie" for p in vues):
            rangs["donnee"].append(nom)
        elif all(p in BASES for p in vues):
            rangs["lue"].append(nom)
        else:
            rangs["deduite"].append(nom)
    return rangs


def phrase_de_completude(bc: Dict[str, Any]) -> str:
    """« 4 valeurs clés sur 8 lues dans une base, 2 déduites, 2 supposées ou absentes (usage, vitrage) »."""
    rangs = completude(bc)
    morceaux = [f"{len(rangs['lue'])} valeurs clés sur {len(VALEURS_CLES)} lues dans une base"]
    if rangs["donnee"]:
        morceaux.append(f"{len(rangs['donnee'])} données ({', '.join(rangs['donnee'])})")
    morceaux.append(f"{len(rangs['deduite'])} déduites de valeurs lues"
                    + (f" ({', '.join(rangs['deduite'])})" if rangs["deduite"] else ""))
    morceaux.append(f"{len(rangs['supposee'])} supposées ou absentes"
                    + (f" ({', '.join(rangs['supposee'])})" if rangs["supposee"] else ""))
    return ", ".join(morceaux)


def compte_rendu(bc: Dict[str, Any], reponses: Optional[Reponses] = None) -> str:
    """Ce qui est lu [S], déduit [D], supposé [H], ce qui manque, et d'où viennent les données."""
    lues, deduites, supposees = [], [], []
    for chemin, champ in _valeurs(bc):
        if chemin.startswith("facades[") and not chemin.endswith(("mitoyenne", "vitrage_m2")):
            continue
        ligne = f"  {chemin} = {_court(champ['valeur'])}" + (f" ({champ['detail']})" if champ.get("detail") else "")
        provenance = champ["provenance"]
        (lues if provenance in LUES else supposees if provenance == "supposee" else deduites).append(
            ligne + (f" [{LUES[provenance]}]" if provenance in LUES else ""))
    lignes = [f"{bc['nom']} : bâtiment {bc['lieu']['identifiants'].get('rnb_id') or bc['lieu']['identifiants']['cleabs_bdtopo']}",
              f"COMPLÉTUDE : {phrase_de_completude(bc)}", "LU [S]"] + lues + ["DÉDUIT [D]"] + deduites
    lignes += ["SUPPOSÉ [H]"] + (supposees or ["  rien"])
    lignes += ["À DEMANDER"] + [f"  {m}" for m in bc.get("manques", [])]
    if bc.get("desaccords"):
        lignes += ["DÉSACCORDS ENTRE SOURCES"] + [f"  {d}" for d in bc["desaccords"]]
    lignes.append(f"DONNÉES (demandées le {bc['ecrit_par']['le']})")
    servies = {"geocodeur", "bd_topo"} | ({"rnb"} if reponses is None or reponses.rnb else set()) | (
        {"bdnb"} if reponses is None or reponses.bdnb else set())
    for cle, (nom, licence, page) in SOURCES.items():
        if cle in servies:
            lignes.append(f"  {nom} : {licence} ({page})")
    return "\n".join(lignes)


def depuis_adresse(adresse: str, part_vitree: Optional[float] = None, batiment: Optional[str] = None,
                   delai_s: float = DELAI_S, rafraichir: bool = False) -> Tuple[Dict[str, Any], Reponses]:
    """Le bâtiment commun d'une adresse, et les réponses dont il vient."""
    reponses = interroger(adresse, delai_s, rafraichir)
    return construire(reponses, part_vitree, batiment), reponses


def commande(arguments) -> int:
    """`rayflect releve --adresse ...` : écrit le bâtiment commun, le relit comme une étude le lira, et le dit."""
    import sys
    from pathlib import Path

    from rayflect.io import releve

    if not arguments.adresse:
        print("RELEVÉ NON FAIT : donner une maquette, des plans, ou --adresse", file=sys.stderr)
        return 1
    sortie = Path(arguments.sortie or "batiment.json").resolve()
    try:
        bc, reponses = depuis_adresse(arguments.adresse, arguments.part_vitree, arguments.batiment)
        relu = commun.depuis(bc, sortie.name)
    except (AdresseNonReconstruite, commun.BatimentNonLu) as erreur:
        print(f"BÂTIMENT NON RECONSTRUIT : {erreur}", file=sys.stderr)
        return 1
    sortie.write_text(json.dumps(bc, indent=1, ensure_ascii=False), encoding="utf-8")
    print(compte_rendu(bc, reponses))
    print()
    print(releve.resume(relu))
    position = bc["lieu"]["position"]["valeur"]
    print()
    print(f"bâtiment commun écrit dans {sortie} ; une étude le joue par maquette = \"{sortie.name}\" ; son lieu "
          f"est la position du bâtiment ({position['latitude']}, {position['longitude']}), prise avant une adresse")
    return 0

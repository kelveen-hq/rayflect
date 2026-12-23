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
     ne sert qu'à défaut de la BD TOPO, et c'est dit. Son DPE représentatif des logements (table
     `batiment_groupe_dpe_representatif_logement`, demandée par l'identifiant du groupe) donne une période de
     construction (« 1948-1974 ») : elle n'est pas prise, elle RECOUPE l'année retenue.

LA PÉRIODE CONTREDITE. Sur le banc des consommations mesurées, 3 immeubles sur 15 ont une année de construction (BDNB,
fichiers fonciers) que leur DPE contredit (2009 contre 1972, 1900 contre 1971, 1916 contre 1978-1982) ; mesuré le
10/12/2026, l'hôtel de ville de Mérignac aussi (2017 contre 1948-1974). Quand la période de l'étude tirée de l'année
retenue n'est pas une de celles que le DPE permet, l'année est gardée mais l'écart est dit dans ce qui est à demander
et dans les désaccords, et la note de confiance (`io/confiance`) baisse : la période fixe le U des murs, celui du
toit et l'étanchéité par défaut, l'entrée la plus lourde du relevé.

QUEL BÂTIMENT, QUAND L'ADRESSE EN TOUCHE PLUSIEURS. Mesuré le 09/12/2026 : le RNB rattache 8 bâtiments au
numéro de l'hôtel de ville de Mérignac. La règle, dans l'ordre :
  - `batiment` donné (identifiant RNB ou BD TOPO) : celui-là, s'il est parmi les candidats ;
  - sinon, parmi les bâtiments que le RNB rattache à l'adresse, celui qui contient le point de l'adresse ;
  - sinon le plus grand par son emprise [H : le bâtiment principal d'une adresse est le plus grand] ;
  - sans réponse du RNB, le bâtiment de la BD TOPO qui contient le point, sinon le plus proche à moins de
    `DISTANCE_MAX_M`.
Les autres candidats sont listés dans ce qui manque, avec leur identifiant, pour en choisir un autre.

LA PART VITRÉE. Pour Rayflect, c'est l'aire des baies d'une façade libre rapportée à son aire brute (longueur fois
hauteur des murs, baies et portes comprises) : `vitrage_m2` = part × longueur × hauteur. Dans l'ordre :
  1. donnée (`part_vitree`, provenance « saisie ») ;
  2. lue dans le DPE représentatif des logements du groupe de la BDNB (`pourcentage_surface_baie_vitree_exterieur`,
     provenance « bdnb », comptée lue par `io/confiance`). Le dictionnaire de la BDNB (millésime 2026-02.b) la dit
     « rapportée à la surface totale des murs extérieurs » ; recalculée le 10/12/2026 sur 31 DPE de l'API (maisons,
     appartements, immeubles, arrêtés 2012 et 2021), elle vaut sur les 31, à l'arrondi près :
         toutes les baies (nord, sud, est, ouest, horizontales) / (surface_mur_exterieur + toutes les baies + portes)
     où `surface_mur_exterieur` est la partie opaque. C'est le dénominateur de Rayflect, une aire brute de paroi :
     la conversion est l'identité [D]. Deux écarts, laissés : les baies horizontales (fenêtres de toit) sont comptées
     dans la part (au plus 3,2 m² sur ces lignes), et les murs vers un local non chauffé n'y sont pas.
     Réserve : c'est la part d'un logement ou de l'immeuble du groupe, appliquée à chaque façade libre ; elle est
     dite à confirmer. Absente, nulle ou hors de `PART_VITREE_LUE_BORNES` [H] : non lue, et c'est dit. Le champ du
     même nom de `batiment_groupe_complet` (déjà demandé) vaut celui du DPE à Mérignac ; il sert si le DPE ne
     répond pas ;
  3. pour une maison ou un logement collectif, quand le type se lit (nombre de logements du bâtiment,
     `nombre_de_logements` de la BD TOPO, 1 pour une maison ; clé building d'OpenStreetMap d'un fichier ; sinon type
     du DPE du groupe), déduite de la surface habitable :
         surface habitable estimée = aire de l'emprise × niveaux × un coefficient du type et du nombre de niveaux
             (`HABITABLE_SUR_EMPRISE`) [S : médianes arrondies à 0,05 d'un tirage de la BDNB le 20/12/2026,
             `verification/part_vitree_bdnb.py` partie 4, surface habitable du DPE / (`s_geom_groupe` × `nb_niveau`)] :
                 maison à 1 niveau 0,80 (109 maisons, quartiles 0,66 et 0,95), à 2 niveaux 0,55 (144 ; 0,47 et 0,69),
                 à 3 niveaux et plus 0,50 (84 ; 0,41 et 0,61) ;
                 logement collectif de 1 à 4 niveaux 0,55 (73 immeubles ; 0,46 et 0,76), de 5 niveaux et plus 0,60
                 (31 ; 0,35 et 0,71), deux médianes voisines (0,57 et 0,58) que l'arrondi sépare.
             Il remplace un 0,8 unique sans source (avant le 20/12/2026). L'emprise est le contour extérieur, murs et
             garage accolé compris, comme celle que lit Rayflect. Réserve sur les niveaux : le coefficient est mesuré
             avec `nb_niveau` de la BDNB, qui vient des fichiers fonciers (table `batiment_groupe_ffo_bat`), alors que
             Rayflect prend d'abord `nombre_d_etages` de la BD TOPO, puis ce `nb_niveau`, puis la hauteur partagée en
             étages de 3 m ; la définition de ces champs n'est pas relue (un comble aménagé compte-t-il ?). Sur les
             342 maisons du tirage, la hauteur / 3 m arrondie égale `nb_niveau` 178 fois, le dépasse 79 fois, lui est
             inférieure 85 fois ; classées par la hauteur, les médianes restent 0,80, 0,58 et 0,49. Le DPE compte ses
             propres niveaux, égaux à `nb_niveau` pour 156 maisons sur 239 (plus hauts 38 fois, plus bas 45). Le
             champ de la BD TOPO n'a pas été comparé. Le coefficient employé est dit dans le détail et dans ce qui est
             à demander ;
         baies = surface habitable / 6 (`BAIES_SUR_HABITABLE`) [S : arrêté du 26 octobre 2010 (RT2012), article 20,
             « la surface totale des baies, mesurée en tableau, est supérieure ou égale à 1/6 de la surface
             habitable », lu sur aida.ineris.fr le 20/12/2026 : un minimum du neuf, pris ici comme valeur par défaut]
     réparties sur les façades libres au prorata de leur aire brute, soit une même part sur chacune : part = baies /
     aire des façades libres, plafonnée à 1/3 (`PART_VITREE_PLAFOND`) [S : même article, au moins 1/3 de la façade
     disponible quand elle fait moins de la moitié de la surface habitable], et le plafond est dit. Sans façade
     libre, pas de vitrage. Ainsi une maison mitoyenne garde les baies de sa surface habitable sur ses façades
     libres. Repère [D] : médianes de baies / surface habitable sur un tirage de 400 DPE de la BDNB le 20/12/2026
     (`verification/part_vitree_bdnb.py`), 0,158 pour 199 maisons, 0,153 pour 100 appartements, 0,164 pour 98
     immeubles ; le critère posé avant ce tirage (une dispersion plus faible qu'avec la part de façade) n'y est pas
     tenu, voir le script ;
  4. sinon `PART_VITREE_SUPPOSEE` [H] : le tertiaire et le type inconnu. Aucune source française lue pour le
     tertiaire ; seul repère, américain : les bâtiments de référence du DOE (Deru et al., NREL/TP-5500-46861, 2011,
     tableau 13) vont de 0,21 (petit bureau) à 0,38 (grand bureau), les écoles 0,33 à 0,35, sans écart par époque.
Supposée (3 et 4), elle est toujours demandée. Le nombre de niveaux, quand aucune base ne le dit, vient de la hauteur
et de `HAUTEUR_D_ETAGE_SUPPOSEE_M` [H].

CE QUI N'EST PAS FAIT. Les baies réelles (leur nombre, leur place) : le vitrage de chaque façade est réparti
en baies régulières par le lecteur du bâtiment commun. Le toit, la teinte des murs, l'usage tertiaire précis,
le système de chauffage, les parties non chauffées : à demander. Un bâtiment en plusieurs morceaux : seul le
plus grand est repris. Un contour à cours intérieures : seul le contour extérieur est repris, et c'est dit.

LE MÊME CHEMIN POUR UN FICHIER. `decrire` fait le bâtiment commun d'un contour et de ses attributs, d'où qu'ils
viennent (`Origine`) : `construire` lui passe le bâtiment de la BD TOPO choisi pour l'adresse, `io/depuis_geojson`
celui d'une emprise GeoJSON, sans réseau.

DANS L'ÉTUDE, LE LIEU EST CELUI DU BÂTIMENT. Le bâtiment commun porte sa position (le centre du contour), que
`lieu.choisir` prend avant le point de l'adresse : mesuré le 09/12/2026, ce point est à 100 m du bâtiment à Mérignac,
et les voisins posés autour de lui n'étaient pas calés (`environnement.caler`, 40 m de recherche).

Ce module envoie aux services l'adresse donnée, sa clé d'interopérabilité, des coordonnées et l'identifiant BDNB du
groupe de bâtiments. Rien d'autre ne sort. Les réponses sont gardées dans le cache (`cache.dossier("adresses")`),
hors du dépôt.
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
from rayflect.io.confiance import BASES, VALEURS_CLES, _valeurs, completude, note as note_de_confiance  # noqa: F401
from rayflect.io.releve import secteur

RNB = "https://rnb-api.beta.gouv.fr/api/alpha/buildings/"
BDNB = "https://api.bdnb.io/v1/bdnb/donnees/batiment_groupe_complet/adresse"
CHAMPS_BDNB = ("batiment_groupe_id", "annee_construction", "nb_niveau", "hauteur_mean", "usage_niveau_1_txt",
               "type_vitrage", "pourcentage_surface_baie_vitree_exterieur", "type_energie_chauffage",
               "s_geom_groupe", "cle_interop_adr_principale_ban")
BDNB_DPE = "https://api.bdnb.io/v1/bdnb/donnees/batiment_groupe_dpe_representatif_logement"
CHAMPS_DPE = ("batiment_groupe_id", "periode_construction_dpe", "annee_construction_dpe", "type_dpe", "type_batiment_dpe",
              "pourcentage_surface_baie_vitree_exterieur")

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

PART_VITREE_SUPPOSEE = 0.20         # [H] sans source : part du mur en verre, à demander (tertiaire, type inconnu)
# Le logement sans part lue : les baies valent 1/6 de la surface habitable, réparties sur les façades libres. Voir
# l'en-tête, « LA PART VITRÉE », étape 3.
# Surface habitable / (emprise × niveaux), par type de logement et à partir de combien de niveaux : (coefficient,
# marque, source). [S] médianes arrondies à 0,05 d'un tirage de la BDNB le 20/12/2026 (`verification/part_vitree_bdnb.py`,
# partie 4) : surface habitable du DPE / (`s_geom_groupe` × `nb_niveau` de la BDNB), groupes d'un seul polygone, un
# seul logement pour une maison. Le critère posé avant le calcul (30 bâtiments par classe) est tenu partout. Médianes
# et quartiles : maisons à 1 niveau 0,780 (0,659 et 0,953), à 2 niveaux 0,571 (0,468 et 0,685), à 3 et plus 0,485
# (0,412 et 0,612) ; collectif de 1 à 4 niveaux 0,573 (0,459 et 0,759), de 5 et plus 0,583 (0,345 et 0,708). La source
# reste courte : ce qui est à demander est coupé à 500 caractères.
_TIRAGE = "BDNB 20/12/2026, script part_vitree_bdnb.py"
HABITABLE_SUR_EMPRISE: Dict[str, Dict[int, Tuple[float, str, str]]] = {
    "maison": {1: (0.80, "S", f"médiane de 109 maisons à 1 niveau, {_TIRAGE}"),
               2: (0.55, "S", f"médiane de 144 maisons à 2 niveaux, {_TIRAGE}"),
               3: (0.50, "S", f"médiane de 84 maisons à 3 niveaux et plus, {_TIRAGE}")},
    "logement collectif": {1: (0.55, "S", f"médiane de 73 immeubles de 1 à 4 niveaux, {_TIRAGE}"),
                           5: (0.60, "S", f"médiane de 31 immeubles de 5 niveaux et plus, {_TIRAGE}")},
}
BAIES_SUR_HABITABLE = 1 / 6         # [S] arrêté du 26 octobre 2010 (RT2012), article 20 : un minimum du neuf
PART_VITREE_PLAFOND = 1 / 3         # [S] même article : au moins 1/3 de la façade disponible quand elle est petite
REGLE_DU_SIXIEME = "arrêté du 26 octobre 2010 (RT2012), article 20, lu le 20/12/2026 ; un minimum du neuf, pris par défaut"
# [H] Hors de ces bornes, la part vitrée d'un DPE est jugée fausse et n'est pas reprise : les bornes du banc des
# consommations mesurées (`verification/consommations_mesurees.py`, PART_VITREE_LUE). Le tirage en a vu dehors (de
# 0,029 à 0,784 sur 160 DPE).
PART_VITREE_LUE_BORNES = (0.05, 0.60)
# Le type de logement d'un DPE (`type_batiment_dpe`), et les valeurs de la clé building d'OpenStreetMap qui le disent.
TYPES_DPE = {"maison": "maison", "appartement": "logement collectif", "immeuble": "logement collectif"}
POUR = {"maison": "une maison", "logement collectif": "un logement collectif"}
TYPES_OSM = {"house": "maison", "detached": "maison", "semidetached_house": "maison", "terrace": "maison",
             "bungalow": "maison", "apartments": "logement collectif"}
HAUTEUR_D_ETAGE_SUPPOSEE_M = 3.0    # [H] comme `environnement.HAUTEUR_PAR_ETAGE_M`
DISTANCE_MAX_M = 25.0               # [H] sans le RNB, un bâtiment plus loin du point n'est pas celui de l'adresse
MARGE_M = 40.0                      # [H] la carte s'étend autour des candidats, pour voir leurs mitoyens
SIMPLIFICATION_M = 0.5              # [H] les décrochements plus petits sont lissés
LONGUEUR_DE_FACADE_MIN_M = 2.0      # [H] un côté plus court reste un mur, sans façade ni baie
TOLERANCE_MITOYEN_M = 0.5           # [H] un voisin à moins de 0,5 m touche le mur
PART_MITOYENNE_MIN = 0.8            # [H] un mur touché sur 80 % de sa longueur est dit mitoyen
# [H] Des valeurs courantes de la clé building d'OpenStreetMap qui disent un logement (page Key:building du wiki
# d'OpenStreetMap, non relue pour ce choix) ; les autres (yes, office, school...) ne sont pas traduites : l'usage
# se demande.
USAGES_LOGEMENT_OSM = ("residential", "apartments", "house", "detached", "semidetached_house", "terrace", "bungalow")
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
    dpe: Optional[list] = None                            # le DPE représentatif des logements du groupe de la BDNB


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
        groupe = next((g for g in reponses.bdnb or [] if isinstance(g, dict) and g.get("batiment_groupe_id")), None)
        if groupe:
            try:
                reponses.dpe = _obtenir(f"{BDNB_DPE}?" + urllib.parse.urlencode(
                    {"batiment_groupe_id": f"eq.{groupe['batiment_groupe_id']}", "select": ",".join(CHAMPS_DPE),
                     "limit": "10"}), delai_s, rafraichir)
            except (OSError, ValueError) as erreur:
                reponses.pannes.append(f"BDNB, DPE : {_panne(erreur)} ; la période de construction n'est pas recoupée "
                                       f"par un DPE")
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
    trous: int = 0                                 # les cours du morceau retenu, que le contour extérieur couvre


def _morceaux_et_trous(geometrie: dict) -> List[Tuple[List[Tuple[float, float]], int]]:
    """Le contour extérieur de chaque morceau, sans répéter le premier point, et le nombre de ses trous (cours)."""
    coords = geometrie.get("coordinates") or []
    polygones = [coords] if geometrie.get("type") == "Polygon" else coords
    rendus = []
    for polygone in polygones:
        if polygone and len(polygone[0]) >= 4:
            anneau = [(float(p[0]), float(p[1])) for p in polygone[0]]
            rendus.append((anneau[:-1] if anneau[0] == anneau[-1] else anneau, len(polygone) - 1))
    return rendus


def _ids_rnb(texte: Any) -> List[str]:
    return [m for m in re.split(r"[^0-9A-Za-z]+", str(texte or "")) if len(m) == 12]


def _candidats(bdtopo: dict, lat0: float, lon0: float) -> List[Candidat]:
    from shapely.geometry import Point, Polygon

    rendus = []
    for element in bdtopo.get("features") or []:
        proprietes = element.get("properties") or {}
        morceaux = _morceaux_et_trous(element.get("geometry") or {})
        if not morceaux:
            continue
        en_metres = [Polygon([vers_metres(la, lo, lat0, lon0) for lo, la in a]).buffer(0) for a, _t in morceaux]
        rang = max(range(len(morceaux)), key=lambda k: en_metres[k].area)
        rnb = _ids_rnb(proprietes.get("identifiants_rnb"))
        rendus.append(Candidat(str(proprietes.get("cleabs") or element.get("id")), rnb[0] if rnb else None, proprietes,
                               morceaux[rang][0], len(morceaux), round(sum(p.area for p in en_metres), 1),
                               round(min(p.distance(Point(0.0, 0.0)) for p in en_metres), 1), morceaux[rang][1]))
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


def periodes_du_dpe(periode_dpe: Any, annee_dpe: Any = None) -> Tuple[str, List[str]]:
    """(ce que dit le DPE, les périodes de `hypotheses` qu'il permet) ; ([] si le DPE ne dit rien de lisible).

    Une année du DPE l'emporte sur sa période. « 1978-1982 » permet les périodes des années 1978 à 1982 ; « avant
    1948 », celles d'avant 1948 ; « après 2021 », celles d'après 2021 (valeurs lues dans l'API de la BDNB le
    10/12/2026 : avant 1948, 1948-1974, 1978-1982, 1983-1988, 1989-2000, 2006-2012, 2013-2021, après 2021)."""
    annee = _annee(annee_dpe)
    if annee is not None:
        return f"{annee}", [periode(annee)]
    texte = str(periode_dpe or "").strip()
    bornes = [int(x) for x in re.findall(r"\d{4}", texte)]
    if len(bornes) == 2 and bornes[0] <= bornes[1]:
        debut, fin = bornes
    elif len(bornes) == 1 and texte.lower().startswith("avant"):
        debut, fin = 1000, bornes[0] - 1
    elif len(bornes) == 1 and texte.lower().startswith(("après", "apres")):
        debut, fin = bornes[0] + 1, 2100
    else:
        return texte, []
    return texte, list(dict.fromkeys(periode(a) for a in range(debut, fin + 1)))


def _nombre(x: Any) -> Optional[float]:
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) else None


def _annee(texte: Any) -> Optional[int]:
    trouve = re.match(r"^(\d{4})", str(texte or ""))
    return int(trouve.group(1)) if trouve and 1000 <= int(trouve.group(1)) <= 2100 else None


def type_de_logement(p: Dict[str, Any], lignes_dpe: Optional[list] = None) -> Tuple[Optional[str], str]:
    """(« maison », « logement collectif » ou None, d'où vient ce type). Le bâtiment avant son groupe : le nombre de
    logements du bâtiment, la clé building d'OpenStreetMap d'un fichier, puis le type du DPE du groupe de la BDNB."""
    logements = _nombre(p.get("nombre_de_logements"))
    if logements is not None and logements >= 1:
        return ("maison" if logements < 2 else "logement collectif"), f"{int(logements)} logement(s) pour le bâtiment"
    osm = str(p.get("usage_1") or "").strip().lower()
    if osm in TYPES_OSM:
        return TYPES_OSM[osm], f"building « {osm} »"
    for ligne in lignes_dpe or []:
        dit = str((ligne or {}).get("type_batiment_dpe") or "").strip().lower() if isinstance(ligne, dict) else ""
        if dit in TYPES_DPE:
            return TYPES_DPE[dit], f"DPE du groupe de la BDNB de type « {dit} »"
    return None, ""


def part_vitree_du_releve(p: Dict[str, Any], groupe: Optional[dict], lignes_dpe: Optional[list],
                          taire: str) -> Tuple[Optional[float], str, str, List[str]]:
    """(part vitrée, provenance, détail, ce qui est à demander) sans part donnée : lue dans le DPE du groupe de la
    BDNB, sinon `PART_VITREE_SUPPOSEE` pour le tertiaire et le type inconnu (voir l'en-tête, « LA PART VITRÉE »).
    Pour un logement dont le type se lit, la part ne se décide qu'avec les façades libres : elle vaut None, et le
    détail dit pour qui (« une maison (building « house ») ») ; `part_vitree_du_logement` la calcule ensuite.
    `taire` : « aucune base ne la dit », ou ce qu'en dit le fichier."""
    champ = "pourcentage_surface_baie_vitree_exterieur"
    sources = [(ligne.get(champ), f"DPE représentatif des logements du groupe {ligne.get('batiment_groupe_id') or ''} "
                                  f"de la BDNB") for ligne in lignes_dpe or [] if isinstance(ligne, dict)]
    if groupe:
        sources.append((groupe.get(champ), f"groupe {groupe.get('batiment_groupe_id')} de la BDNB (d'un DPE)"))
    manques: List[str] = []
    bas, haut = PART_VITREE_LUE_BORNES
    for brut, source in sources:
        lue = _nombre(brut)
        if lue is None:
            continue
        if bas <= lue <= haut:
            detail = (f"part vitrée {lue:.3f} lue : {champ} du {source}, baies / (murs extérieurs + baies + portes)")
            manques.append(f"part vitrée : {lue:.3f} lue dans le {source} et appliquée à chaque façade libre ; c'est la "
                           f"part d'un logement ou de l'immeuble du groupe, pas forcément de ce bâtiment : à confirmer "
                           f"(--part-vitree)")
            return lue, "bdnb", detail, manques
        manques.append(f"part vitrée : le {source} donne {champ} = {lue:.3f}, hors des bornes plausibles {bas:g} à "
                       f"{haut:g} [H] : non reprise")
        break
    if not any(_nombre(brut) is not None for brut, _s in sources) and lignes_dpe:
        manques.append("part vitrée : le DPE du groupe de la BDNB ne la dit pas")
    type_, d_ou = type_de_logement(p, lignes_dpe)
    if type_:
        return None, "supposee", f"{POUR[type_]} ({d_ou})", manques
    manques.append(f"part vitrée : {PART_VITREE_SUPPOSEE:g} supposée sur chaque façade libre, {taire}, ni le type de "
                   f"logement ; à donner (--part-vitree), ou à relever")
    return PART_VITREE_SUPPOSEE, "supposee", f"part vitrée de {PART_VITREE_SUPPOSEE:g} supposée [H], {taire}", manques


def habitable_sur_emprise(type_: str, niveaux: int) -> Tuple[float, str, str]:
    """(coefficient, marque, source) de surface habitable / (emprise × niveaux) pour un type de logement (« maison »,
    « logement collectif ») et un nombre de niveaux : la ligne de `HABITABLE_SUR_EMPRISE` du plus grand nombre de
    niveaux qui ne dépasse pas celui-ci."""
    table = HABITABLE_SUR_EMPRISE[type_]
    return table[max(k for k in table if k <= max(1, niveaux))]


def part_vitree_du_logement(pour: str, aire_emprise_m2: float, niveaux: int, aire_libre_m2: float,
                            type_: str = "maison") -> Tuple[float, str, List[str]]:
    """(part vitrée, détail, ce qui est à demander) d'un logement sans part lue (en-tête, « LA PART VITRÉE »,
    étape 3) : baies = `BAIES_SUR_HABITABLE` de la surface habitable estimée (emprise × niveaux × le coefficient de
    `HABITABLE_SUR_EMPRISE` du type et du nombre de niveaux), réparties sur les façades libres au prorata de leur aire
    brute, soit une même part sur chacune, plafonnée à `PART_VITREE_PLAFOND`. `pour` : « une maison (building
    « house ») » ; `type_` : « maison » ou « logement collectif »."""
    coefficient, marque, source = habitable_sur_emprise(type_, niveaux)
    habitable = aire_emprise_m2 * niveaux * coefficient
    baies = habitable * BAIES_SUR_HABITABLE
    estimee = (f"surface habitable estimée à {habitable:.1f} m² = emprise {aire_emprise_m2:.1f} m² × {niveaux} "
               f"niveau(x) × {coefficient:g} [{marque} : {source}]")
    if aire_libre_m2 <= 0:
        return 0.0, "", [f"part vitrée : aucune façade libre pour {pour}, aucun vitrage posé ; {estimee}"]
    part = baies / aire_libre_m2
    # Le détail d'une valeur est coupé à 300 caractères (`_v`) : la source entière est dans ce qui est à demander.
    detail = (f"part vitrée de {min(part, PART_VITREE_PLAFOND):.3f} supposée pour {pour} : baies 1/6 [S : RT2012, art. "
              f"20] de {habitable:.1f} m² habitables (emprise × {niveaux} × {coefficient:g} [{marque}]), "
              f"{baies:.1f} m² sur {aire_libre_m2:.1f} m² de façades libres")
    manques = [f"part vitrée : {min(part, PART_VITREE_PLAFOND):.3f} supposée sur chaque façade libre, pour {pour} : "
               f"baies = 1/6 de la surface habitable [S : {REGLE_DU_SIXIEME}], {estimee} ; à donner (--part-vitree), "
               f"ou à relever"]
    if part > PART_VITREE_PLAFOND:
        detail += ", plafonnée à 1/3"
        manques.append(f"part vitrée : plafonnée à 1/3 de chaque façade libre [S : même article 20, 1/3 de la façade "
                       f"disponible quand elle est petite] ; la règle du 1/6 donnait {part:.3f}, soit {baies:.1f} m² de "
                       f"baies ramenés à {PART_VITREE_PLAFOND * aire_libre_m2:.1f} m² sur {aire_libre_m2:.1f} m² de "
                       f"façades libres : à vérifier")
        part = PART_VITREE_PLAFOND
    return part, detail, manques


def _version() -> str:
    try:
        from importlib.metadata import version

        return version("rayflect")
    except Exception:   # noqa: BLE001 : un paquet non installé n'a pas de version, ce n'est pas une erreur
        return "inconnue"


@dataclass
class Origine:
    """D'où viennent le contour et les attributs du bâtiment retenu : la BD TOPO du relevé par adresse (par défaut),
    ou un fichier (`io/depuis_geojson`). Les règles sont les mêmes ; seuls les mots et la provenance changent."""
    provenance: str = "bd_topo"
    nom: str = "BD TOPO"                    # « BD TOPO, objet X »
    le: str = "la BD TOPO"
    de_la: str = "de la BD TOPO"
    objet: str = "objet"
    mot: str = "champ"                      # « champ hauteur », « attribut height »
    champs: Dict[str, str] = field(default_factory=dict)       # nom de la BD TOPO -> nom lu dans la source
    a_ajouter: Dict[str, str] = field(default_factory=dict)    # nom de la BD TOPO -> noms acceptés, pour le demander
    voisins_connus: bool = True             # la carte autour du bâtiment est connue : ses murs mitoyens se déduisent

    @property
    def par_adresse(self) -> bool:
        return self.provenance == "bd_topo"

    def de(self, c: Candidat) -> str:
        return f"{self.nom}, {self.objet} {c.cleabs}"

    def champ(self, nom: str) -> str:
        """« champ hauteur » (BD TOPO), « attribut height » (fichier)."""
        return f"{self.mot} {self.champs.get(nom, nom)}"

    def nomme(self, nom: str) -> str:
        """« usage_1 » (BD TOPO), « attribut building » (fichier)."""
        return nom if self.par_adresse else self.champ(nom)

    def muet(self, pronom: str) -> str:
        """« ni la BD TOPO ni la BDNB ne la disent », « le fichier x ne la dit pas »."""
        return f"ni {self.le} ni la BDNB ne {pronom} disent" if self.par_adresse else f"{self.le} ne {pronom} dit pas"

    def taire(self, pronom: str) -> str:
        """« aucune base ne la dit », « le fichier x ne la dit pas »."""
        return f"aucune base ne {pronom} dit" if self.par_adresse else f"{self.le} ne {pronom} dit pas"

    def ajout(self, nom: str) -> str:
        noms = self.a_ajouter.get(nom)
        return f", ou l'ajouter au fichier (attribut {noms})" if noms else ""


BD_TOPO = Origine()


def construire(reponses: Reponses, part_vitree: Optional[float] = None, batiment: Optional[str] = None,
               le: Optional[str] = None) -> Dict[str, Any]:
    """Le bâtiment commun de l'adresse, depuis les réponses déjà obtenues : aucun réseau ici."""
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
    ailleurs = lieux._autre_commune(reponses.adresse, proprietes)
    if ailleurs is not None:
        manques.append(f"LIEU À VÉRIFIER : l'adresse trouvée est à {ailleurs}, dont le nom n'est pas dans « "
                       f"{reponses.adresse} »")

    retenu, autres, regle, carte = choisir(reponses, batiment)
    if len((reponses.bdtopo or {}).get("features") or []) >= NOMBRE_MAX_BDTOPO:
        manques.append(f"la BD TOPO a rendu {NOMBRE_MAX_BDTOPO} bâtiments, sa limite : la carte est peut-être tronquée, "
                       f"des murs mitoyens peuvent manquer")
    manques.append(f"bâtiment retenu : {_nom(retenu)}, {regle} ; à confirmer")
    if autres:
        manques.append(f"{len(autres)} autre(s) bâtiment(s) à cette adresse, non repris : "
                       + " ; ".join(_nom(c) for c in sorted(autres, key=lambda c: -c.aire_m2)[:8])
                       + ". Pour en choisir un : --batiment <identifiant>")
    nom = str(proprietes.get("label") or reponses.adresse)[:200]
    lieu = {"adresse": nom, "commune": str(proprietes.get("city") or "")[:120] or None, "pays": "FR"}
    return decrire(retenu, carte, BD_TOPO, manques, nom=nom, lieu=lieu, part_vitree=part_vitree, le=le,
                   groupes=reponses.bdnb, dpe=reponses.dpe)


def decrire(retenu: Candidat, carte: Sequence[Candidat], origine: Origine, manques: List[str], *, nom: str,
            lieu: Dict[str, Any], part_vitree: Optional[float] = None, le: Optional[str] = None,
            groupes: Optional[list] = None, dpe: Optional[list] = None) -> Dict[str, Any]:
    """Le bâtiment commun du bâtiment retenu, que son contour vienne de la BD TOPO (relevé par adresse) ou d'un
    fichier (`io/depuis_geojson`) : le même chemin pour les 2. `carte` porte aussi les bâtiments voisins, dont les
    contours disent les murs mitoyens ; `groupes` et `dpe` sont les réponses de la BDNB, s'il y en a."""
    from shapely.geometry import LineString, Polygon
    from shapely.geometry.polygon import orient
    from shapely.ops import unary_union

    if part_vitree is not None and not 0.0 <= part_vitree <= 0.95:
        raise AdresseNonReconstruite(f"part vitrée {part_vitree} : elle va de 0 à 0,95")
    manques = list(manques)
    desaccords: List[str] = []
    o = origine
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
    bd = o.de(retenu)

    bc: Dict[str, Any] = {
        "schema": commun.FORMAT, "version": commun.VERSION, "empreinte_schema": commun.EMPREINTE_LUE,
        "id": f"rayflect-{retenu.rnb_id or retenu.cleabs}"[:200],
        "nom": nom[:200],
        "ecrit_par": {"outil": "rayflect", "version": _version()[:80], "le": le or date.today().isoformat()},
        "source_geometrie": {"type": "contour_public",
                             "fichier": (f"BD TOPO {retenu.cleabs}" if o.par_adresse else bd)[:300]},
    }
    identifiants: Dict[str, str] = {}
    cleabs = retenu.cleabs if o.par_adresse else str(p.get("cleabs") or "")
    if cleabs:
        identifiants["cleabs_bdtopo"] = cleabs[:40]
    if retenu.rnb_id:
        identifiants["rnb_id"] = retenu.rnb_id
    bc["lieu"] = {"position": _v({"latitude": round(lat_c, 7), "longitude": round(lon_c, 7)}, "deduite",
                                 f"centre du contour {bd}")}
    bc["lieu"].update({k: v for k, v in lieu.items() if v})
    if identifiants:
        bc["lieu"]["identifiants"] = identifiants
    sol = _nombre(p.get("altitude_minimale_sol"))
    if sol is not None:
        bc["lieu"]["altitude_m"] = _v(round(sol, 1), o.provenance, f"{o.nomme('altitude_minimale_sol')}, {bd}")
    bc["repere"] = {"axes": "x_droite_y_haut", "unite": "m",
                    "nord_deg": _v(0, "deduite", "plan local est-nord autour du centre du contour : y vers le nord vrai"),
                    "origine": {"latitude": round(lat_c, 7), "longitude": round(lon_c, 7)}}
    bc["emprise_m"] = _v([list(q) for q in anneau], o.provenance,
                         f"contour {bd}, lissé à {SIMPLIFICATION_M:g} m" + (
                             f" ; le plus grand de ses {retenu.morceaux} morceaux" if retenu.morceaux > 1 else ""))
    bc["aire_emprise_m2"] = _v(round(forme.area, 1), "deduite", "aire du contour lissé")
    if retenu.morceaux > 1:
        manques.append(f"le contour {o.de_la} a {retenu.morceaux} morceaux : seul le plus grand est repris")
    if retenu.trous:
        manques.append(f"le contour {o.de_la} a {retenu.trous} cour(s) intérieure(s) : seul le contour extérieur est "
                       f"repris, les cours sont comptées dans l'emprise et leurs murs n'ont ni façade ni baie")

    # LA BDNB : un groupe de bâtiments, lu à défaut de la BD TOPO
    groupe = next((g for g in groupes or [] if isinstance(g, dict)), None)
    de_bdnb = (f"groupe {groupe.get('batiment_groupe_id')} de la BDNB, rattaché à l'adresse, qui peut compter plusieurs "
               f"bâtiments") if groupe else ""
    if groupe:
        bc["lieu"].setdefault("identifiants", {})["bdnb_id"] = str(groupe.get("batiment_groupe_id"))[:60]
        if len(groupes or []) > 1:
            manques.append(f"la BDNB rattache {len(groupes)} groupes de bâtiments à l'adresse : seul le premier "
                           f"est lu")
    elif groupes is not None:
        manques.append("la BDNB ne connaît pas cette adresse")

    # HAUTEUR ET NIVEAUX
    hauteur = _nombre(p.get("hauteur"))
    if hauteur and hauteur > 0:
        bc["hauteur_m"] = _v(round(hauteur, 2), o.provenance, f"{o.champ('hauteur')}, {bd}")
    elif groupe and (_nombre(groupe.get("hauteur_mean")) or 0) > 0:
        hauteur = float(groupe["hauteur_mean"])
        bc["hauteur_m"] = _v(round(hauteur, 2), "bdnb", f"hauteur_mean, moyenne du {de_bdnb}")
        manques.append("hauteur : la BD TOPO ne la dit pas ; celle de la BDNB est une moyenne de groupe, à mesurer")
    else:
        hauteur = None
        manques.append(f"hauteur : {o.muet('la')} ; à mesurer{o.ajout('hauteur')}")
    etages = _nombre(p.get("nombre_d_etages"))
    if etages and etages >= 1:
        bc["nombre_de_niveaux"] = _v(int(round(etages)), o.provenance, f"{o.champ('nombre_d_etages')}, {bd}")
    elif groupe and (_nombre(groupe.get("nb_niveau")) or 0) >= 1:
        bc["nombre_de_niveaux"] = _v(int(round(groupe["nb_niveau"])), "bdnb", f"nb_niveau du {de_bdnb}")
        manques.append("nombre de niveaux : la BD TOPO ne le dit pas ; celui de la BDNB vaut pour le groupe, à compter")
    elif hauteur:
        n = max(1, int(round(hauteur / HAUTEUR_D_ETAGE_SUPPOSEE_M)))
        bc["nombre_de_niveaux"] = _v(n, "supposee", f"hauteur {hauteur:g} m partagée en étages de "
                                                    f"{HAUTEUR_D_ETAGE_SUPPOSEE_M:g} m supposés")
        if not o.par_adresse:
            manques.append(f"nombre de niveaux : {o.le} ne le dit pas ; {n} supposé(s) depuis la hauteur, à compter"
                           f"{o.ajout('nombre_d_etages')}")
    else:
        bc["nombre_de_niveaux"] = _v(1, "supposee", "aucune base ne dit ni la hauteur ni les niveaux" if o.par_adresse
                                     else f"{o.le} ne dit ni la hauteur ni les niveaux")
        if not o.par_adresse:
            manques.append(f"nombre de niveaux : {o.le} ne le dit pas ; 1 supposé, à compter{o.ajout('nombre_d_etages')}")
    niveaux_bdnb = _nombre(groupe.get("nb_niveau")) if groupe else None
    if etages and niveaux_bdnb and int(round(niveaux_bdnb)) != int(round(etages)):
        desaccords.append(f"niveaux : la BD TOPO dit {int(etages)}, la BDNB {int(groupe['nb_niveau'])} pour son groupe ; "
                          f"la BD TOPO est prise")

    # LES FAÇADES : une par côté du contour, mitoyenne quand un voisin la longe
    if part_vitree is not None:
        part, origine_part = float(part_vitree), "saisie"
        detail_part = f"part vitrée donnée, {part:g}"
        dits_part: List[str] = []
    else:
        part, origine_part, detail_part, dits_part = part_vitree_du_releve(p, groupe, dpe, o.taire("la"))
    hauteur_des_murs = hauteur or HAUTEUR_D_ETAGE_SUPPOSEE_M * bc["nombre_de_niveaux"]["valeur"]
    # 1re passe : les côtés et leur mitoyenneté ; la 2e pose le vitrage, qui peut dépendre de l'aire des façades libres.
    facades, libres, mitoyen_total = [], [], 0.0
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
            facade["mitoyenne"] = _v(True, "deduite", f"un bâtiment {o.de_la} longe {partage:.1f} m sur "
                                                      f"{longueur:.1f} m")
        else:
            if not o.voisins_connus:
                facade["mitoyenne"] = _v(False, "supposee", f"{o.le} ne porte pas les bâtiments voisins")
            else:
                facade["mitoyenne"] = _v(False, "deduite", f"aucun bâtiment {o.de_la} ne longe ce côté" if partage < 0.1
                                         else f"un bâtiment {o.de_la} ne longe que {partage:.1f} m sur {longueur:.1f} m")
            if partage >= 1.0:
                manques.append(f"façade f{k} : mitoyenne sur {partage:.1f} m de ses {longueur:.1f} m ; prise libre, "
                               f"avec son vitrage entier")
            libres.append((facade, longueur))
        facades.append(facade)
    if part is None:            # un logement sans part lue : 1/6 de la surface habitable sur les façades libres
        type_logement, _d = type_de_logement(p, dpe)
        part, detail_part, dits = part_vitree_du_logement(
            detail_part, forme.area, bc["nombre_de_niveaux"]["valeur"], sum(lg for _f, lg in libres) * hauteur_des_murs,
            type_logement or "maison")
        dits_part += dits
    for facade, longueur in libres:
        facade["vitrage_m2"] = _v(round(part * longueur * hauteur_des_murs, 2), origine_part,
                                  f"{detail_part}, fois {longueur:.1f} m fois {hauteur_des_murs:g} m de haut")
    bc["facades"] = facades
    if o.voisins_connus:
        bc["longueur_mitoyenne_m"] = _v(round(mitoyen_total, 1), "deduite", f"côtés longés à moins de "
                                        f"{TOLERANCE_MITOYEN_M:g} m par un autre bâtiment {o.de_la}")
    else:
        bc["longueur_mitoyenne_m"] = _v(0.0, "supposee", f"{o.le} ne porte pas les bâtiments voisins")
        manques.append(f"murs mitoyens : {o.le} ne porte que ce bâtiment, ses voisins ne sont pas connus ; chaque mur "
                       f"est pris libre. À donner (mitoyennes dans l'étude), ou donner un fichier qui porte aussi les "
                       f"voisins et désigner le bâtiment par --batiment")
    manques += dits_part

    # PÉRIODE, VITRAGE, USAGE : ce qui décrit l'étude ; le lecteur propose la ligne à écrire
    enveloppe: Dict[str, Any] = {}
    an_bd, an_bdnb = _annee(p.get("date_d_apparition")), _annee(groupe.get("annee_construction") if groupe else None)
    if an_bd is not None:
        enveloppe["annee_construction"] = _v(an_bd, o.provenance, f"{o.champ('date_d_apparition')}, {bd}")
    elif an_bdnb is not None:
        enveloppe["annee_construction"] = _v(an_bdnb, "bdnb", f"annee_construction du {de_bdnb}")
    else:
        manques.append(f"année de construction : {o.muet('la')} ; la période est à donner"
                       f"{o.ajout('date_d_apparition')}")
    if an_bd is not None and an_bdnb is not None and periode(an_bd) != periode(an_bdnb):
        desaccords.append(f"année de construction : {an_bd} pour la BD TOPO, {an_bdnb} pour le groupe de la BDNB ; la BD "
                          f"TOPO est prise")
    if "annee_construction" in enveloppe:
        annee = enveloppe["annee_construction"]["valeur"]
        enveloppe["periode"] = _v(periode(annee), "deduite", f"de l'année {annee}")
    # LE DPE RECOUPE L'ANNÉE : la période qu'il permet, comparée à celle tirée de l'année retenue
    dpe = next((d for d in dpe or [] if isinstance(d, dict)
                and (d.get("periode_construction_dpe") or d.get("annee_construction_dpe"))), None)
    if dpe:
        dit, permises = periodes_du_dpe(dpe.get("periode_construction_dpe"), dpe.get("annee_construction_dpe"))
        du_dpe = f"le DPE représentatif des logements du groupe {dpe.get('batiment_groupe_id') or ''} de la BDNB dit {dit}"
        if "annee_construction" not in enveloppe:
            manques.append(f"année de construction : {du_dpe}, sans année lue ailleurs ; la période est à donner")
        elif permises and enveloppe["periode"]["valeur"] not in permises:
            annee, origine = enveloppe["annee_construction"]["valeur"], LUES[enveloppe["annee_construction"]["provenance"]]
            desaccords.append(f"année de construction : {annee} pour la {origine}, soit la période "
                              f"{enveloppe['periode']['valeur']} ; {du_dpe}, soit {' ou '.join(permises)} ; l'année de la "
                              f"{origine} est prise")
            manques.append(f"PÉRIODE DE CONSTRUCTION À CONFIRMER : {annee} pour la {origine} (période "
                           f"{enveloppe['periode']['valeur']}), mais {du_dpe} ({' ou '.join(permises)}). Elle fixe le U "
                           f"des murs, celui du toit et l'étanchéité par défaut : la donner dans l'étude (periode = ...)")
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
    if usage_bd.lower().startswith("résidentiel") or usage_bd.lower() in USAGES_LOGEMENT_OSM:
        bc["usage"] = _v("logement", o.provenance, f"{o.nomme('usage_1')} « {usage_bd} », {bd}", confirmee=False)
    else:
        dits = [f"{o.le} dit « {usage_bd} »" if usage_bd else "", f"la BDNB « {usage_bdnb} »" if usage_bdnb else ""]
        manques.append("usage : " + (" ; ".join(d for d in dits if d) or o.taire("le"))
                       + f" ; à donner dans l'étude (usage){o.ajout('usage_1')}")
    if groupe and groupe.get("type_energie_chauffage"):
        manques.append(f"chauffage : la BDNB dit l'énergie « {groupe['type_energie_chauffage']} » (d'un DPE du groupe), "
                       f"pas le générateur ; à donner dans [energie]")
    absents = "ne sont dans aucune de ces bases" if o.par_adresse else f"ne sont pas dans {o.le}"
    manques += [f"toit : genre, pente et teinte {absents} ; toit plat pris par le calcul",
                f"baies : leur nombre et leur place {absents} ; le vitrage de chaque façade est "
                "réparti en baies régulières",
                "parties non chauffées, teinte des murs, climatisation : à demander"]
    bc["manques"] = [m[:500] for m in dict.fromkeys(manques)]
    if desaccords:
        bc["desaccords"] = [d[:500] for d in desaccords]
    return bc


# ════════════════════════════════════════════════════════════════════════════
#  LE COMPTE RENDU
# ════════════════════════════════════════════════════════════════════════════
# Les provenances lues dans une source, et leur nom dans le compte rendu. « autre_source » : un attribut d'un fichier
# (`io/depuis_geojson`), que ce module n'écrit pas autrement.
LUES = {"bd_topo": "BD TOPO", "rnb": "RNB", "bdnb": "BDNB", "saisie": "donnée", "autre_source": "fichier"}


def _court(valeur: Any) -> str:
    if isinstance(valeur, list):
        return f"{len(valeur)} points"
    if isinstance(valeur, dict):
        return ", ".join(f"{k} {v}" for k, v in valeur.items())
    return str(valeur)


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


def phrase_de_note(bc: Dict[str, Any]) -> str:
    """« 53/100 ; perd 27 points : année de construction (valeur contredite par 2 sources) ; ... » (`io/confiance`)."""
    rendu = note_de_confiance(bc)
    return f"{rendu['note']}/{rendu['sur']} ; {rendu['raison']}"


def compte_rendu(bc: Dict[str, Any], reponses: Optional[Reponses] = None,
                 donnees: Optional[Sequence[str]] = None) -> str:
    """Ce qui est lu [S], déduit [D], supposé [H], ce qui manque, et d'où viennent les données. `donnees` remplace
    la liste des services interrogés quand le bâtiment vient d'un fichier (`io/depuis_geojson`)."""
    lues, deduites, supposees = [], [], []
    for chemin, champ in _valeurs(bc):
        if chemin.startswith("facades[") and not chemin.endswith(("mitoyenne", "vitrage_m2")):
            continue
        ligne = f"  {chemin} = {_court(champ['valeur'])}" + (f" ({champ['detail']})" if champ.get("detail") else "")
        provenance = champ["provenance"]
        (lues if provenance in LUES else supposees if provenance == "supposee" else deduites).append(
            ligne + (f" [{LUES[provenance]}]" if provenance in LUES else ""))
    identifiants = bc["lieu"].get("identifiants", {})
    lignes = [f"{bc['nom']} : bâtiment {identifiants.get('rnb_id') or identifiants.get('cleabs_bdtopo') or bc['id']}",
              f"CONFIANCE : {phrase_de_note(bc)}", f"COMPLÉTUDE : {phrase_de_completude(bc)}", "LU [S]"]
    lignes += lues + ["DÉDUIT [D]"] + deduites
    lignes += ["SUPPOSÉ [H]"] + (supposees or ["  rien"])
    lignes += ["À DEMANDER"] + [f"  {m}" for m in bc.get("manques", [])]
    if bc.get("desaccords"):
        lignes += ["DÉSACCORDS ENTRE SOURCES"] + [f"  {d}" for d in bc["desaccords"]]
    if donnees is not None:
        lignes.append(f"DONNÉES (lues le {bc['ecrit_par']['le']})")
        lignes += [f"  {d}" for d in donnees]
        return "\n".join(lignes)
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

    if not arguments.adresse:
        print("RELEVÉ NON FAIT : donner une maquette, des plans, une emprise GeoJSON, ou --adresse", file=sys.stderr)
        return 1
    try:
        bc, reponses = depuis_adresse(arguments.adresse, arguments.part_vitree, arguments.batiment)
    except AdresseNonReconstruite as erreur:
        print(f"BÂTIMENT NON RECONSTRUIT : {erreur}", file=sys.stderr)
        return 1
    return ecrire(bc, Path(arguments.sortie or "batiment.json").resolve(), compte_rendu(bc, reponses))


def ecrire(bc: Dict[str, Any], sortie, compte: str) -> int:
    """Relit le bâtiment commun comme une étude le lira, l'écrit dans `sortie`, et dit le compte rendu."""
    import sys

    from rayflect.io import releve

    try:
        relu = commun.depuis(bc, sortie.name)
    except commun.BatimentNonLu as erreur:
        print(f"BÂTIMENT NON RECONSTRUIT : {erreur}", file=sys.stderr)
        return 1
    sortie.write_text(json.dumps(bc, indent=1, ensure_ascii=False), encoding="utf-8")
    print(compte)
    print()
    print(releve.resume(relu))
    position = bc["lieu"]["position"]["valeur"]
    print()
    print(f"bâtiment commun écrit dans {sortie} ; une étude le joue par maquette = \"{sortie.name}\" ; son lieu "
          f"est la position du bâtiment ({position['latitude']}, {position['longitude']}), prise avant une adresse")
    return 0

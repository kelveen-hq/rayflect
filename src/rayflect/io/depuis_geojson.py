"""Un bâtiment depuis une emprise GeoJSON : un polygone et ses attributs vers un bâtiment commun, version 1.

    rayflect releve emprise.geojson --sortie batiment.json

écrit le même bâtiment commun que `rayflect releve --adresse` (`io/depuis_adresse`), PAR LE MÊME CHEMIN
(`depuis_adresse.decrire`) : le même repère, le même lissage du contour, les mêmes façades, la même part vitrée
supposée et demandée, la même note de confiance. Seules changent la provenance des valeurs lues et les phrases qui
nomment la source. Aucun service n'est interrogé : le fichier se lit hors ligne.

LE FICHIER. Un GeoJSON (RFC 7946) : une FeatureCollection, une Feature, ou une géométrie seule ; ses coordonnées sont
en WGS 84, longitude puis latitude, en degrés. Un fichier qui annonce un autre système (le membre `crs`, d'avant la
RFC 7946) ou dont les coordonnées sortent des bornes des degrés (des mètres en Lambert 93, par exemple) est refusé :
il se reprojette en WGS 84 (EPSG:4326) avant. Les coordonnées passent par la projection du relevé par adresse
(`environnement.vers_metres`, un plan est-nord autour du centre du contour), pas par une autre.

LES GÉOMÉTRIES. Un Polygon, ou un MultiPolygon : en plusieurs morceaux, seul le plus grand est repris, et c'est dit,
comme pour un contour de la BD TOPO. Les trous (cours intérieures) : seul le contour extérieur est repris, comme par
adresse, et c'est dit. Les entités sans polygone (points, lignes) sont écartées, et c'est dit.

PLUSIEURS BÂTIMENTS. Un fichier qui en porte plusieurs est refusé, avec leurs identifiants, tant que `--batiment`
n'en désigne pas un (par son identifiant ou son rang, à partir de 0). Les autres servent alors, comme la carte de la
BD TOPO autour d'une adresse, à dire les murs mitoyens. Un fichier d'un seul bâtiment ne dit rien de ses voisins :
ses murs sont pris libres, supposés, et c'est demandé. Les voisins qui font de l'ombre restent l'affaire de
`voisins = true` dans l'étude.

LES ATTRIBUTS (`NOMS`). Aucune norme ne les nomme. Sont lus, dans cet ordre, sans tenir compte de la casse :
  - la hauteur : `hauteur` (BD TOPO), `height` (OpenStreetMap) ;
  - les niveaux : `nombre_d_etages` (BD TOPO), `building:levels` (OpenStreetMap), `nb_niveau` (BDNB) ;
  - l'année de construction : `date_d_apparition` (BD TOPO), `start_date` (OpenStreetMap), `annee_construction` (BDNB) ;
  - l'usage : `usage_1` (BD TOPO), `building` (OpenStreetMap), `usage_niveau_1_txt` (BDNB) ; seul un logement est
    reconnu, comme par adresse ; un autre usage se demande ;
  - l'altitude du sol : `altitude_minimale_sol` (BD TOPO) ;
  - le nombre de logements : `nombre_de_logements` (BD TOPO), `building:flats` (OpenStreetMap). Avec la clé `building`
    (une maison, des appartements), il dit le type de logement : un logement reçoit des baies de 1/6 de sa surface
    habitable estimée, réparties sur ses façades libres (`depuis_adresse`, « LA PART VITRÉE ») ; la part vitrée
    elle-même ne se lit pas dans un fichier, elle se donne (`--part-vitree`).
Une hauteur s'écrit en nombre, ou en texte (« 12 », « 12,5 », « 12 m ») ; ce qui ne se lit pas est dit, pas deviné.
2 attributs qui disent la même chose et se contredisent vont dans les désaccords : le premier est pris, la note baisse.
Ce qui manque va dans ce qui est à demander, avec les noms d'attributs à ajouter au fichier.

LA PROVENANCE. Une valeur lue dans le fichier a la provenance « autre_source », que le format du bâtiment commun
définit (« detail la nomme ») : le détail dit le fichier, l'entité et l'attribut. Ni « bd_topo » (le fichier peut venir
d'ailleurs, ou avoir été retouché), ni « saisie » (personne ne l'a tapée), ni une provenance nouvelle (le format n'est pas
élargi). Pour la complétude et la note de confiance (`io/confiance`), elle compte comme une valeur DONNÉE, pas lue dans
une base : celui qui apporte le fichier en répond, comme d'une valeur tapée. Le crédit est le même (1).
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from rayflect.io import depuis_adresse as da

# Le nom que lit le relevé par adresse (BD TOPO) -> les noms acceptés dans un fichier, dans l'ordre (voir l'en-tête).
NOMS: Dict[str, Tuple[str, ...]] = {
    "hauteur": ("hauteur", "height"),
    "nombre_d_etages": ("nombre_d_etages", "building:levels", "nb_niveau"),
    "date_d_apparition": ("date_d_apparition", "start_date", "annee_construction"),
    "usage_1": ("usage_1", "building", "usage_niveau_1_txt"),
    "altitude_minimale_sol": ("altitude_minimale_sol",),
    "nombre_de_logements": ("nombre_de_logements", "building:flats"),
}
# Le nom de la valeur clé (`io/confiance.VALEURS_CLES`) qu'un désaccord entre 2 attributs fait baisser.
VALEUR_CLE = {"hauteur": "hauteur", "nombre_d_etages": "niveaux", "date_d_apparition": "année de construction"}
IDENTIFIANTS = ("cleabs", "@id", "id", "osm_id")     # l'identifiant d'une entité, après celui de la Feature
TYPES_GEOJSON = ("FeatureCollection", "Feature", "Polygon", "MultiPolygon")
WGS84 = re.compile(r"(CRS84|EPSG:+4326)$", re.IGNORECASE)
NOMBRE_AFFICHE = 10                                  # les identifiants listés quand il faut en choisir un


class EmpriseNonLue(ValueError):
    """Le fichier ne donne pas un bâtiment : le message dit pourquoi et quoi faire."""


def est_un_geojson(chemin) -> bool:
    """Un fichier .geojson, ou un .json dont le type est celui d'un GeoJSON (un bâtiment commun n'en a pas)."""
    chemin = Path(chemin)
    if chemin.suffix.lower() == ".geojson":
        return True
    if chemin.suffix.lower() != ".json" or not chemin.is_file():
        return False
    try:
        donnees = json.loads(chemin.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return False
    return isinstance(donnees, dict) and donnees.get("type") in TYPES_GEOJSON and "schema" not in donnees


def _nombre(x: Any, negatif: bool = False) -> Optional[float]:
    """Un nombre écrit en nombre ou en texte (« 12 », « 12,5 », « 12 m ») ; None sinon."""
    if isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        return float(x) if math.isfinite(x) else None
    trouve = re.fullmatch(r"\s*(-?\d+(?:[.,]\d+)?)\s*(?:m)?\s*", str(x))
    if not trouve or (trouve.group(1).startswith("-") and not negatif):
        return None
    return float(trouve.group(1).replace(",", "."))


def _lire(cible: str, brut: Any) -> Any:
    """La valeur d'un attribut, au sens que le relevé par adresse donne au champ de la BD TOPO ; None si illisible."""
    if cible == "hauteur":
        valeur = _nombre(brut)
        return valeur if valeur and valeur > 0 else None
    if cible in ("nombre_d_etages", "nombre_de_logements"):
        valeur = _nombre(brut)
        return int(round(valeur)) if valeur and valeur >= 1 else None
    if cible == "date_d_apparition":
        annee = da._annee(brut)
        return str(annee) if annee is not None else None
    if cible == "altitude_minimale_sol":
        return _nombre(brut, negatif=True)
    texte = str(brut).strip()
    return texte[:120] or None


def _differents(cible: str, a: Any, b: Any) -> bool:
    if cible == "hauteur":
        return abs(a - b) > 0.05
    if cible == "date_d_apparition":
        return da.periode(int(a)) != da.periode(int(b))
    return cible in VALEUR_CLE and a != b


def attributs(proprietes: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, str], List[str], List[str]]:
    """(les valeurs aux noms de la BD TOPO, le nom lu pour chacune, ce qui ne se lit pas, les désaccords)."""
    par_nom = {str(k).lower(): (str(k), v) for k, v in proprietes.items()}
    valeurs: Dict[str, Any] = {}
    lus: Dict[str, str] = {}
    illisibles: List[str] = []
    desaccords: List[str] = []
    for cible, noms in NOMS.items():
        trouves = []
        for nom in noms:
            nom_lu, brut = par_nom.get(nom, (nom, None))
            if brut is None or brut == "":
                continue
            valeur = _lire(cible, brut)
            if valeur is None:
                illisibles.append(f"attribut {nom_lu} « {str(brut)[:60]} » : illisible, non repris")
            else:
                trouves.append((nom_lu, valeur))
        if not trouves:
            continue
        (lus[cible], valeurs[cible]), autres = trouves[0], trouves[1:]
        for nom_lu, valeur in autres:
            if _differents(cible, valeurs[cible], valeur):
                desaccords.append(f"{VALEUR_CLE[cible]} : attribut {lus[cible]} {valeurs[cible]}, attribut {nom_lu} "
                                  f"{valeur} ; l'attribut {lus[cible]} est pris")
    return valeurs, lus, illisibles, desaccords


def entites(donnees: Any, nom: str) -> List[Dict[str, Any]]:
    """Les entités d'un GeoJSON, contrôlées : en WGS 84 et en degrés. Lève `EmpriseNonLue` en disant pourquoi."""
    if not isinstance(donnees, dict) or donnees.get("type") not in TYPES_GEOJSON:
        raise EmpriseNonLue(f"{nom} n'est pas un GeoJSON de polygones : son type doit être FeatureCollection, Feature, "
                            f"Polygon ou MultiPolygon")
    crs = donnees.get("crs")
    if crs is not None:
        dit = str(((crs.get("properties") or {}).get("name") if isinstance(crs, dict) else crs) or crs)
        if not WGS84.search(dit.strip()):
            raise EmpriseNonLue(f"{nom} annonce le système de coordonnées « {dit[:80]} » (membre crs, d'avant la RFC 7946) : "
                                f"un GeoJSON se lit en WGS 84, longitude puis latitude ; le reprojeter en WGS 84 "
                                f"(EPSG:4326)")
    if donnees["type"] == "FeatureCollection":
        brutes = [f for f in donnees.get("features") or [] if isinstance(f, dict)]
    elif donnees["type"] == "Feature":
        brutes = [donnees]
    else:
        brutes = [{"type": "Feature", "geometry": donnees, "properties": {}}]
    rendues = []
    for element in brutes:
        geometrie = element.get("geometry") or {}
        if geometrie.get("type") not in ("Polygon", "MultiPolygon"):
            continue
        for lon, lat in _points(geometrie, nom):
            if not (-180.0 <= lon <= 180.0 and -90.0 <= lat <= 90.0):
                raise EmpriseNonLue(f"{nom} : le point ({lon:g}, {lat:g}) n'est pas en degrés (longitude de -180 à 180, "
                                    f"latitude de -90 à 90) ; des mètres, en Lambert 93 par exemple ? Le reprojeter en "
                                    f"WGS 84 (EPSG:4326), longitude puis latitude")
        rendues.append(element)
    if not rendues:
        raise EmpriseNonLue(f"{nom} ne porte aucun polygone (Polygon ou MultiPolygon) : une emprise de bâtiment est "
                            f"attendue")
    return rendues


def _points(geometrie: Dict[str, Any], nom: str) -> List[Tuple[float, float]]:
    coords = geometrie.get("coordinates") or []
    polygones = [coords] if geometrie.get("type") == "Polygon" else coords
    try:
        return [(float(p[0]), float(p[1])) for polygone in polygones for anneau in polygone for p in anneau]
    except (TypeError, ValueError, IndexError) as erreur:
        raise EmpriseNonLue(f"{nom} : des coordonnées illisibles ({erreur})") from erreur


def _identifiant(element: Dict[str, Any], rang: int) -> str:
    proprietes = element.get("properties") or {}
    for valeur in [proprietes.get("cleabs"), element.get("id")] + [proprietes.get(c) for c in IDENTIFIANTS[1:]]:
        if valeur not in (None, ""):
            return str(valeur)[:60]
    return str(rang)


def construire(donnees: Any, nom: str = "emprise.geojson", batiment: Optional[str] = None,
               part_vitree: Optional[float] = None, le: Optional[str] = None) -> Dict[str, Any]:
    """Le bâtiment commun d'un GeoJSON déjà lu : aucun réseau ici."""
    if part_vitree is not None and not 0.0 <= part_vitree <= 0.95:
        raise EmpriseNonLue(f"part vitrée {part_vitree} : elle va de 0 à 0,95")
    trouvees = entites(donnees, nom)
    points = [p for e in trouvees for p in _points(e["geometry"], nom)]
    lon0, lat0 = sum(p[0] for p in points) / len(points), sum(p[1] for p in points) / len(points)
    lues: List[Tuple[int, da.Candidat, List[str], Dict[str, str], List[str]]] = []
    for rang, element in enumerate(trouvees):
        proprietes = element.get("properties") or {}
        valeurs, noms, illisibles, desaccords = attributs(proprietes)
        if proprietes.get("cleabs"):
            valeurs["cleabs"] = str(proprietes["cleabs"])
        rnb = proprietes.get("identifiants_rnb") or proprietes.get("rnb_id")
        if rnb:
            valeurs["identifiants_rnb"] = rnb
        rendu = da._candidats({"features": [{"id": _identifiant(element, rang), "geometry": element["geometry"],
                                             "properties": valeurs}]}, lat0, lon0)
        if rendu:
            lues.append((rang, rendu[0], illisibles, noms, desaccords))
    if not lues:
        raise EmpriseNonLue(f"{nom} : aucun polygone n'a au moins 3 sommets")
    carte = [c for _r, c, _i, _n, _d in lues]
    manques: List[str] = []
    if len(trouvees) > len(lues):
        manques.append(f"{len(trouvees) - len(lues)} polygone(s) de moins de 3 sommets, écarté(s)")
    if batiment is None and len(lues) > 1:
        liste = ", ".join(f"{c.cleabs} ({c.aire_m2:.0f} m²)" for c in sorted(carte, key=lambda c: -c.aire_m2)[:NOMBRE_AFFICHE])
        raise EmpriseNonLue(f"{nom} porte {len(lues)} bâtiments : en désigner un par --batiment <identifiant ou rang, à "
                            f"partir de 0> ; les autres servent alors à dire ses murs mitoyens. Identifiants, du plus "
                            f"grand au plus petit : {liste}"
                            + (" ..." if len(carte) > NOMBRE_AFFICHE else ""))
    if batiment is None:
        choisie, regle = lues[0], "la seule entité du fichier"
    else:
        choisie = next((x for x in lues if batiment in (x[1].cleabs, x[1].rnb_id)), None) or next(
            (x for x in lues if batiment.strip() == str(x[0])), None)
        if choisie is None:
            raise EmpriseNonLue(f"le bâtiment {batiment} n'est pas dans {nom} ; identifiants : "
                                + ", ".join(c.cleabs for c in carte[:NOMBRE_AFFICHE]))
        regle = "désignée par --batiment"
    rang, retenu, illisibles, noms, desaccords = choisie
    manques.append(f"bâtiment retenu : entité {retenu.cleabs} du fichier {nom} ({retenu.aire_m2:.0f} m²), {regle}"
                   + (f" ; les {len(carte) - 1} autres ne servent qu'à dire les murs mitoyens" if len(carte) > 1 else ""))
    manques += illisibles
    origine = da.Origine(provenance="autre_source", nom=f"fichier {nom}", le=f"le fichier {nom}", de_la=f"du fichier {nom}",
                         objet="entité", mot="attribut", champs=noms, voisins_connus=len(carte) > 1,
                         a_ajouter={k: " ou ".join(v) for k, v in NOMS.items()
                                    if k not in ("altitude_minimale_sol", "nombre_de_logements")})
    proprietes = trouvees[rang].get("properties") or {}
    appel = str(proprietes.get("nom") or proprietes.get("name") or f"{nom}, entité {retenu.cleabs}")
    bc = da.decrire(retenu, carte, origine, manques, nom=appel, lieu={}, part_vitree=part_vitree, le=le)
    if desaccords:
        bc["desaccords"] = bc.get("desaccords", []) + [d[:500] for d in desaccords]
    return bc


def lire(chemin, batiment: Optional[str] = None, part_vitree: Optional[float] = None) -> Dict[str, Any]:
    """Le bâtiment commun d'un fichier GeoJSON. Lève `EmpriseNonLue` en disant pourquoi."""
    chemin = Path(chemin)
    try:
        donnees = json.loads(chemin.read_text(encoding="utf-8-sig"))
    except OSError as erreur:
        raise EmpriseNonLue(f"fichier illisible : {erreur}") from erreur
    except ValueError as erreur:
        raise EmpriseNonLue(f"{chemin.name} n'est pas du JSON valide : {erreur}") from erreur
    return construire(donnees, chemin.name, batiment, part_vitree)


def donnees(nom: str) -> List[str]:
    """La fin du compte rendu : d'où viennent les données."""
    return [f"fichier {nom}, lu tel quel : aucun service n'a été interrogé ; ses données ont la licence de la base "
            f"dont il vient, à citer par qui les diffuse"]


def commande(arguments) -> int:
    """`rayflect releve emprise.geojson` : écrit le bâtiment commun, le relit comme une étude le lira, et le dit."""
    import sys

    fichiers: Sequence[str] = arguments.maquette
    if arguments.adresse or len(fichiers) != 1:
        print("RELEVÉ NON FAIT : une seule emprise GeoJSON à la fois, sans --adresse", file=sys.stderr)
        return 1
    chemin = Path(fichiers[0]).resolve()
    sortie = Path(arguments.sortie or "batiment.json").resolve()
    if sortie == chemin:
        print(f"RELEVÉ NON FAIT : le bâtiment commun écraserait {chemin.name} ; donner --sortie", file=sys.stderr)
        return 1
    try:
        bc = lire(chemin, arguments.batiment, arguments.part_vitree)
    except (EmpriseNonLue, da.AdresseNonReconstruite) as erreur:
        print(f"BÂTIMENT NON RECONSTRUIT : {erreur}", file=sys.stderr)
        return 1
    return da.ecrire(bc, sortie, da.compte_rendu(bc, donnees=donnees(chemin.name)))

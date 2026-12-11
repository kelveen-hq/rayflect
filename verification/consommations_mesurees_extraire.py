"""Calculé contre mesuré, étape 1 : les bâtiments et leurs compteurs, tirés de l'export CSV de la BDNB.

Les règles sont celles de `verification/consommations_mesurees/LISEZMOI.md` (parties 2 et 3), écrites avant le premier
calcul. Ce script les applique à la lettre et écrit `verification/consommations_mesurees/banc.json`.

La source est l'export public de la Base de données nationale des bâtiments, département par département, au format
CSV (millésime 2026-02-a : `open_data_millesime_2026-02-a_dep33_csv.zip`, Licence Ouverte v2.0 d'Etalab). Il se
télécharge sur le site de la BDNB ; il n'est pas dans le dépôt (près de 900 Mo). Rien n'est envoyé à aucun service.

AUCUNE DONNÉE PERSONNELLE n'est gardée : ni adresse, ni propriétaire, ni SIREN, ni numéro de DPE, ni contour. Le point
de calcul est celui de la commune, arrondi au 0,05°.

Usage :
    python verification/consommations_mesurees_extraire.py <export_csv_de_la_bdnb.zip> [banc.json]
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import sys
import zipfile
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Tuple

ICI = Path(__file__).resolve().parent
BANC = ICI / "consommations_mesurees" / "banc.json"

# ── Les règles (LISEZMOI, partie 2), une seule fois ────────────────────────────────────────────────────────────────
PAR_CLASSE_AU_PLUS = 15
COMPACITE_MIN = 0.70                  # [H] contour / plus petit rectangle englobant : en dessous, un pavé ne le décrit plus
COTES_EXPOSES_MIN = 2
ANS_APRES_CONSTRUCTION = 2
LOGEMENTS_MIN = 8
NIVEAUX_LOGEMENT = (2, 12)
EMPRISE_LOGEMENT_M2 = (100.0, 4000.0)
ETAGE_LOGEMENT_M = (2.4, 4.5)
PDL_CHAUFFERIE = (1.0, 3.0)
PERIMETRE_SUR_DPE = (1.0 / 3.0, 3.0)
HABITABLE_SUR_PLANCHER = (0.4, 1.0)
PART_HABITABLE_PAR_DEFAUT = 0.8      # [H]
NIVEAUX_BUREAU = (1, 10)
EMPRISE_BUREAU_M2 = (100.0, 5000.0)
ETAGE_BUREAU_M = (2.4, 5.0)
HAUTEUR_DE_PLAIN_PIED_MAX_M = 8.0
ANNEES_DE_FACTURES = (2016, 2025)
SURFACE_DPE_SUR_PLANCHER = (0.5, 1.5)
SHON_SUR_SURFACE_UTILE = 1.1         # [S] dictionnaire de la BDNB, colonne shon : « surface chauffée = surface utile × 1,1 »
ERP_DE_BUREAUX = ("w :", "locaux d'entreprise", "ghw")
# Partie 3
MITOYEN_A_M = 1.0                    # [H] un voisin à moins de 1 m touche : la précision des contours
PART_MITOYENNE = 0.5                 # [H] un côté est mitoyen quand la moitié de son contour touche un voisin
PAS_DU_POINT_DEG = 0.05

LICENCE = {
    "donnees": "Base de données nationale des bâtiments (BDNB), millésime 2026-02-a, département 33, export CSV",
    "licence": "Licence Ouverte v2.0 d'Etalab (https://www.etalab.gouv.fr/licence-ouverte-open-licence/)",
    "attribution": ("BDNB (CSTB) ; données locales de l'énergie du SDES ; DPE de l'ADEME ; fichiers fonciers retraités "
                    "et BD TOPO de l'IGN, tels que publiés dans la BDNB"),
    "meteo": ("non incluse : réanalyse ERA5 (Copernicus) par Open-Meteo, CC BY 4.0, téléchargée au calcul par "
              "rayflect.io.climats"),
    "donnees_personnelles": "aucune : identifiant BDNB du groupe de bâtiments et commune ; point de la commune arrondi au 0,05°",
}


def fl(x) -> Optional[float]:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def ordre(identifiant: str) -> str:
    """L'ordre de tirage : l'empreinte de l'identifiant, jamais un choix à la main."""
    return hashlib.sha256(identifiant.encode("utf-8")).hexdigest()


def lambert93_vers_wgs84(x: float, y: float) -> Tuple[float, float]:
    """(latitude, longitude) en degrés d'un point en Lambert-93 [S : IGN, note NT/G 71, projection conique conforme]."""
    n, c, xs, ys = 0.7256077650, 11754255.426, 700000.0, 12655612.050
    e, lambda0 = 0.08181919106, math.radians(3.0)
    dx, dy = x - xs, y - ys
    r = math.hypot(dx, dy)
    gamma = math.atan(dx / -dy)
    longitude = lambda0 + gamma / n
    latitude_iso = -math.log(r / c) / n
    phi = 2 * math.atan(math.exp(latitude_iso)) - math.pi / 2
    for _ in range(20):
        phi = 2 * math.atan(((1 + e * math.sin(phi)) / (1 - e * math.sin(phi))) ** (e / 2) * math.exp(latitude_iso)) - math.pi / 2
    return math.degrees(phi), math.degrees(longitude)


def arrondi(x: float) -> float:
    return round(round(x / PAS_DU_POINT_DEG) * PAS_DU_POINT_DEG, 2)


# ── La géométrie : un pavé tiré du contour ─────────────────────────────────────────────────────────────────────────
def _azimut(nx: float, ny: float) -> float:
    return math.degrees(math.atan2(nx, ny)) % 360.0


def _ecart(a: float, b: float) -> float:
    return abs((a - b + 180.0) % 360.0 - 180.0)


def pave(contour, voisins, emprise_m2: float) -> Optional[dict]:
    """Le pavé de Rayflect tiré d'un contour : longueur, largeur, azimut de l'avant, mitoyennetés, compacité.

    `contour` : polygone shapely en Lambert-93 ; `voisins` : la géométrie réunie des groupes voisins (ou None).
    """
    from shapely.geometry import LineString
    from shapely.geometry.polygon import orient

    rectangle = orient(contour.minimum_rotated_rectangle, 1.0)
    if rectangle.area <= 0:
        return None
    sommets = list(rectangle.exterior.coords)[:4]
    cotes = []                                  # (longueur, azimut de la normale sortante)
    for k in range(4):
        (xa, ya), (xb, yb) = sommets[k], sommets[(k + 1) % 4]
        cotes.append((math.hypot(xb - xa, yb - ya), _azimut(yb - ya, -(xb - xa))))
    grand = max(c[0] for c in cotes)
    petit = min(c[0] for c in cotes)
    longs = [az for lg, az in cotes if lg >= grand - 1e-6] if grand - petit > 1e-6 else [az for _lg, az in cotes]
    avant = next((az for az in longs if 90.0 <= az < 270.0), longs[0])
    echelle = math.sqrt(emprise_m2 / (grand * petit))
    # Les 4 côtés du pavé, dans l'ordre de Rayflect : avant, puis tous les 90° (le sens est vérifié par le secteur).
    regards = [(avant + 90.0 * k) % 360.0 for k in range(4)]
    touche, total = [0.0] * 4, [0.0] * 4
    anneau = orient(contour, 1.0).exterior.coords
    proche = voisins.buffer(MITOYEN_A_M) if voisins is not None and not voisins.is_empty else None
    for (xa, ya), (xb, yb) in zip(anneau[:-1], anneau[1:]):
        longueur = math.hypot(xb - xa, yb - ya)
        if longueur < 0.01:
            continue
        az = _azimut(yb - ya, -(xb - xa))
        rang = min(range(4), key=lambda i: _ecart(az, regards[i]))
        total[rang] += longueur
        if proche is not None:
            touche[rang] += LineString([(xa, ya), (xb, yb)]).intersection(proche).length
    parts = [touche[i] / total[i] if total[i] > 0 else 0.0 for i in range(4)]
    return {"compacite": contour.area / rectangle.area, "longueur_m": grand * echelle, "largeur_m": petit * echelle,
            "azimut_avant_deg": avant, "regards_deg": regards, "parts_mitoyennes": parts,
            "longueur_des_cotes_m": [grand * echelle, petit * echelle, grand * echelle, petit * echelle]}


# ── La lecture de l'export ─────────────────────────────────────────────────────────────────────────────────────────
class Export:
    def __init__(self, chemin: Path):
        self.z = zipfile.ZipFile(chemin)
        self.nom = Path(chemin).name

    def lire(self, table: str):
        with self.z.open(f"csv/{table}.csv") as f:
            yield from csv.DictReader(io.TextIOWrapper(f, encoding="utf-8", newline=""), delimiter=";")


def _plus_grand(geometrie):
    if geometrie.geom_type == "MultiPolygon":
        return max(geometrie.geoms, key=lambda g: g.area)
    return geometrie


def candidats(export: Export) -> Tuple[Dict[str, list], dict, dict]:
    """Les candidats de chaque classe par les règles du compteur, avant la géométrie ; et ce qui a été écarté."""
    csv.field_size_limit(10 ** 8)
    gaz: Dict[str, list] = defaultdict(list)
    for r in export.lire("batiment_groupe_dle_gaz_multimillesime"):
        gaz[r["batiment_groupe_id"]].append(r)
    dpe_logement = {r["batiment_groupe_id"]: r for r in export.lire("batiment_groupe_dpe_representatif_logement")
                    if r["batiment_groupe_id"] in gaz}
    tertiaire: Dict[str, list] = defaultdict(list)
    for r in export.lire("batiment_groupe_dpe_tertiaire"):
        if r["methode_application_dpe_tertiaire"] == "dpe tertiaire facture":
            tertiaire[r["batiment_groupe_id"]].append(r)
    utiles = set(dpe_logement) | set(tertiaire)
    ffo = {r["batiment_groupe_id"]: r for r in export.lire("batiment_groupe_ffo_bat") if r["batiment_groupe_id"] in utiles}
    hauteur = {r["batiment_groupe_id"]: fl(r["hauteur_mean"]) for r in export.lire("batiment_groupe_bdtopo_bat")
               if r["batiment_groupe_id"] in utiles}
    ecartes: Dict[str, int] = defaultdict(int)
    pris: Dict[str, list] = {"logement": [], "bureau": []}

    for gid, rep in dpe_logement.items():
        if rep["type_installation_chauffage"] != "collectif" or rep["type_energie_chauffage"] != "gaz":
            continue
        f = ffo.get(gid) or {}
        niveaux, annee, logements = fl(f.get("nb_niveau")), fl(f.get("annee_construction")), fl(f.get("nb_log"))
        h = hauteur.get(gid)
        if f.get("usage_niveau_1_txt") != "Résidentiel collectif":
            ecartes["logement : usage BDNB autre que résidentiel collectif"] += 1
            continue
        if not (niveaux and annee and h):
            ecartes["logement : niveaux, année ou hauteur inconnus"] += 1
            continue
        if (logements or 0) < LOGEMENTS_MIN or not NIVEAUX_LOGEMENT[0] <= niveaux <= NIVEAUX_LOGEMENT[1] \
                or not ETAGE_LOGEMENT_M[0] <= h / niveaux <= ETAGE_LOGEMENT_M[1]:
            ecartes["logement : logements, niveaux ou étage hors des règles"] += 1
            continue
        millesimes = [m for m in gaz[gid] if PDL_CHAUFFERIE[0] <= (fl(m["nb_pdl_res"]) or 0) <= PDL_CHAUFFERIE[1]
                      and (fl(m["conso_res"]) or 0) > 0 and int(m["millesime"]) >= annee + ANS_APRES_CONSTRUCTION]
        if not millesimes:
            ecartes["logement : aucun millésime de chaufferie (1 à 3 points de livraison, 2 ans après la construction)"] += 1
            continue
        pris["logement"].append((gid, {"ffo": f, "hauteur": h, "dpe": rep,
                                       "compteur": max(millesimes, key=lambda m: int(m["millesime"]))}))

    for gid, dpes in tertiaire.items():
        f = ffo.get(gid) or {}
        bons = []
        for d in dpes:
            erp = (d["type_erp_dpe_tertiaire"] or "").lower().replace("’", "'")
            if any(erp.startswith(x) for x in ERP_DE_BUREAUX) and "gaz" in (d["type_energie_chauffage"] or "").lower() \
                    and (fl(d["conso_gaz"]) or 0) > 0:
                bons.append(d)
        if not bons:
            continue
        if not (f.get("usage_niveau_1_txt") or "").startswith("Tertiaire"):
            ecartes["bureau : usage BDNB autre que tertiaire"] += 1
            continue
        niveaux, h = fl(f.get("nb_niveau")), hauteur.get(gid)
        annee = fl(f.get("annee_construction")) or fl(bons[0]["annee_construction_dpe"])
        if not (niveaux and annee and h):
            ecartes["bureau : niveaux, année ou hauteur inconnus"] += 1
            continue
        etage_ok = ETAGE_BUREAU_M[0] <= h / niveaux <= ETAGE_BUREAU_M[1] or (niveaux == 1 and h <= HAUTEUR_DE_PLAIN_PIED_MAX_M)
        if not NIVEAUX_BUREAU[0] <= niveaux <= NIVEAUX_BUREAU[1] or not etage_ok:
            ecartes["bureau : niveaux ou étage hors des règles"] += 1
            continue
        pris["bureau"].append((gid, {"ffo": f, "hauteur": h, "annee": annee, "dpes": bons}))
    return pris, gaz, ecartes


def extraire(chemin_export: Path) -> dict:
    from shapely import wkt
    from shapely.ops import unary_union
    from shapely.strtree import STRtree

    export = Export(chemin_export)
    pris, _gaz, ecartes = candidats(export)
    voulus = {gid for liste in pris.values() for gid, _ in liste}
    # Les contours : ceux des candidats, et tous ceux de leurs communes (les voisins, et le point de la commune).
    commune_de: Dict[str, str] = {}
    nom_de: Dict[str, str] = {}
    lignes = []
    for r in export.lire("batiment_groupe"):
        lignes.append((r["batiment_groupe_id"], r["code_commune_insee"], r["libelle_commune_insee"], r["s_geom_groupe"],
                       r["geom_groupe"]))
        if r["batiment_groupe_id"] in voulus:
            commune_de[r["batiment_groupe_id"]] = r["code_commune_insee"]
    communes = set(commune_de.values())
    contours: Dict[str, object] = {}
    emprise: Dict[str, float] = {}
    centres: Dict[str, List[Tuple[float, float]]] = defaultdict(list)
    for gid, code, nom, surface, geometrie in lignes:
        if code not in communes or not geometrie:
            continue
        nom_de[code] = nom
        forme = wkt.loads(geometrie)
        contours[gid] = forme
        emprise[gid] = fl(surface) or forme.area
        c = forme.centroid
        centres[code].append((c.x, c.y))
    del lignes
    point_de: Dict[str, Tuple[float, float]] = {}
    for code, points in centres.items():
        lat, lon = lambert93_vers_wgs84(sum(p[0] for p in points) / len(points), sum(p[1] for p in points) / len(points))
        point_de[code] = (arrondi(lat), arrondi(lon))
    ids = list(contours)
    arbre = STRtree([contours[g] for g in ids])

    from rayflect.io.releve import secteur

    def le_pave(gid: str) -> Optional[dict]:
        if gid not in contours:
            return None
        moi = _plus_grand(contours[gid])
        proches = [contours[ids[i]] for i in arbre.query(moi.buffer(2.0)) if ids[i] != gid]
        p = pave(moi, unary_union(proches) if proches else None, emprise[gid])
        if p is not None:
            p["secteurs"] = [secteur(az) for az in p["regards_deg"]]
        return p

    banc, refus = [], defaultdict(int, ecartes)
    ecartes_perimetre = []
    for classe, liste in pris.items():
        retenus = 0
        bornes = EMPRISE_LOGEMENT_M2 if classe == "logement" else EMPRISE_BUREAU_M2
        for gid, info in sorted(liste, key=lambda e: ordre(e[0])):
            if retenus >= PAR_CLASSE_AU_PLUS:
                refus[f"{classe} : non tirés, la classe a ses {PAR_CLASSE_AU_PLUS} bâtiments"] += 1
                continue
            f, h = info["ffo"], info["hauteur"]
            niveaux = int(fl(f["nb_niveau"]))
            if gid not in emprise or not bornes[0] <= emprise[gid] <= bornes[1]:
                refus[f"{classe} : emprise absente ou hors de {bornes[0]:g} à {bornes[1]:g} m²"] += 1
                continue
            p = le_pave(gid)
            if p is None:
                refus[f"{classe} : contour illisible"] += 1
                continue
            if p["compacite"] < COMPACITE_MIN:
                refus[f"{classe} : contour trop loin d'un rectangle"] += 1
                continue
            mitoyens = [p["secteurs"][i] for i in range(4) if p["parts_mitoyennes"][i] >= PART_MITOYENNE]
            if 4 - len(mitoyens) < COTES_EXPOSES_MIN:
                refus[f"{classe} : moins de 2 côtés exposés"] += 1
                continue
            plancher = emprise[gid] * niveaux
            if classe == "logement":
                fiche = _logement(info, plancher)
                if fiche is None:
                    refus["logement : périmètre du compteur hors de 1/3 à 3 fois le DPE"] += 1
                    ecartes_perimetre.append({"id": gid, "commune": commune_de[gid],
                                              "releve_sur_dpe": _controle(info, plancher)})
                    continue
            else:
                fiche = _bureau(info, plancher)
                if fiche is None:
                    refus["bureau : aucun DPE sur factures valable (année, surface)"] += 1
                    continue
            annee = int(info.get("annee") or fl(f["annee_construction"]))
            du_dpe = periode_du_dpe(classe, info, annee)
            banc.append({"id": gid, "classe": classe, "commune": commune_de[gid], "commune_nom": nom_de[commune_de[gid]],
                         "point": list(point_de[commune_de[gid]]), "annee_construction": annee, "niveaux": niveaux,
                         "emprise_m2": round(emprise[gid], 1), "hauteur_m": round(h, 2),
                         "logements": int(fl(f.get("nb_log")) or 0), **fiche,
                         "pave": {"longueur_m": round(p["longueur_m"], 2), "largeur_m": round(p["largeur_m"], 2),
                                  "azimut_avant_deg": round(p["azimut_avant_deg"], 1), "compacite": round(p["compacite"], 2),
                                  "secteurs": p["secteurs"],
                                  "parts_mitoyennes": [round(x, 2) for x in p["parts_mitoyennes"]],
                                  "mitoyennes": mitoyens},
                         **({"periode_du_dpe": du_dpe} if du_dpe else {})})
            retenus += 1
    banc.sort(key=lambda b: (b["classe"] != "logement", b["id"]))
    return {"banc": "consommations mesurées", "methode": "verification/consommations_mesurees/LISEZMOI.md",
            "source": export.nom, **LICENCE, **_departement_de(export.nom), "provenances": PROVENANCES,
            "ecartes": dict(sorted(refus.items())),
            "ecartes_pour_perimetre": ecartes_perimetre, "batiments": banc}


def _departement_de(nom_de_l_export: str) -> dict:
    """Le département dit par le nom de l'export (`..._dep44_csv.zip`) ; la Gironde (33) est celle du premier banc."""
    import re

    trouve = re.search(r"_dep(\w+?)_csv", nom_de_l_export)
    if not trouve or trouve.group(1) == "33":
        return {}
    return {"donnees": LICENCE["donnees"].replace("département 33", f"département {trouve.group(1)}")}


# Ce que dit chaque clé d'un bâtiment, et d'où elle vient : écrit une fois pour toutes.
PROVENANCES = {
    "id": "[S] identifiant BDNB du groupe de bâtiments",
    "classe": "[D] logement (chaufferie gaz) ou bureau (gaz sur factures), par les règles du LISEZMOI, partie 2",
    "type_erp": "[S] type d'établissement du DPE tertiaire",
    "commune, commune_nom": "[S] code et nom INSEE de la commune, table batiment_groupe",
    "point": "[D] point moyen des bâtiments de la commune dans la BDNB (Lambert-93 vers WGS84), arrondi au 0,05°",
    "annee_construction": "[S] fichiers fonciers retraités (batiment_groupe_ffo_bat), sinon année du DPE tertiaire",
    "niveaux, logements": "[S] fichiers fonciers retraités (batiment_groupe_ffo_bat)",
    "emprise_m2": "[S] surface du contour (s_geom_groupe)",
    "hauteur_m": "[S] hauteur moyenne de la BD TOPO (batiment_groupe_bdtopo_bat)",
    "compteur (logement)": ("[S] données locales de l'énergie du SDES (batiment_groupe_dle_gaz_multimillesime) : gaz "
                            "résidentiel du groupe, en kWh PCS [C : les gestionnaires de réseau comptent au PCS]"),
    "compteur (bureau)": ("[S] DPE tertiaire sur factures de l'ADEME (batiment_groupe_dpe_tertiaire) : gaz de la dernière "
                          "année, en kWh d'énergie finale sans dire PCS ou PCI ; surface : SHON [S], sinon surface utile "
                          "× 1,1 [D]"),
    "eau_chaude": "[S] énergie et installation de l'eau chaude, DPE représentatif ou DPE tertiaire",
    "eau_chaude_au_gaz": "[D] vrai quand l'eau chaude est au gaz et, pour un logement, collective : sur le même compteur",
    "dpe": ("[S] DPE représentatif des logements : part vitrée (pourcentage_surface_baie_vitree_exterieur), générateur, "
            "consommation 5 usages en énergie finale ; surface habitable [S], ou 0,8 × plancher [H] ; "
            "releve_sur_dpe [D] : le contrôle de périmètre"),
    "periode_du_dpe": ("[S] ce que dit le DPE de l'année de construction : année (annee_construction_dpe), sinon période "
                       "(periode_construction_dpe, DPE représentatif des logements) ; periodes [D] : les périodes de "
                       "Rayflect qu'il permet ; desaccord [D] : vrai quand la période de annee_construction n'en est pas "
                       "(rayflect.io.depuis_adresse.periodes_du_dpe). L'année retenue reste celle des fichiers fonciers"),
    "pave": ("[D] du contour (table batiment_groupe) : proportions du plus petit rectangle englobant à l'aire de l'emprise, "
             "azimut de l'avant (Lambert-93), compacité ; parts_mitoyennes : part du contour de chaque côté qui touche "
             "un voisin à 1 m près ; mitoyennes : celles d'au moins 0,5 [H : seuils]"),
}


def periode_du_dpe(classe: str, info: dict, annee: int) -> Optional[dict]:
    """Ce que le DPE dit de la construction, et s'il contredit l'année retenue (la même règle que le relevé par
    adresse) ; None quand le DPE n'en dit rien."""
    from rayflect.io.depuis_adresse import periode, periodes_du_dpe

    if classe == "logement":
        dpe = info["dpe"]
    else:                               # le DPE tertiaire le plus récent qui dit une année
        dpes = sorted(info["dpes"], key=lambda d: d.get("date_etablissement_dpe") or d.get("date_reception_dpe") or "")
        dpe = next((d for d in reversed(dpes) if fl(d.get("annee_construction_dpe"))), {})
    an_dpe = fl(dpe.get("annee_construction_dpe"))
    dit, permises = periodes_du_dpe(dpe.get("periode_construction_dpe"), int(an_dpe) if an_dpe else None)
    if not permises:
        return None
    return {"dit": dit, "periodes": permises, "desaccord": periode(annee) not in permises}


def _surface_habitable(dpe: dict, plancher: float) -> Tuple[float, str]:
    sh = fl(dpe.get("surface_habitable_immeuble"))
    if sh and HABITABLE_SUR_PLANCHER[0] <= sh / plancher <= HABITABLE_SUR_PLANCHER[1]:
        return sh, "dpe"
    return PART_HABITABLE_PAR_DEFAUT * plancher, "0,8 × plancher [H]"


def _controle(info: dict, plancher: float) -> Optional[float]:
    sh, _ = _surface_habitable(info["dpe"], plancher)
    ef5 = fl(info["dpe"].get("conso_5_usages_ef_m2"))
    return round(fl(info["compteur"]["conso_res"]) / sh / ef5, 2) if ef5 else None


def _logement(info: dict, plancher: float) -> Optional[dict]:
    rapport = _controle(info, plancher)
    if rapport is None or not PERIMETRE_SUR_DPE[0] <= rapport <= PERIMETRE_SUR_DPE[1]:
        return None
    dpe, m = info["dpe"], info["compteur"]
    sh, origine_sh = _surface_habitable(dpe, plancher)
    part = fl(dpe.get("pourcentage_surface_baie_vitree_exterieur"))
    return {
        "compteur": {"annee": int(m["millesime"]), "kwh": round(fl(m["conso_res"])),
                     "points_de_livraison": round(fl(m["nb_pdl_res"]), 2)},
        "eau_chaude": f"{dpe.get('type_installation_ecs') or '?'}, {dpe.get('type_energie_ecs') or '?'}",
        "eau_chaude_au_gaz": dpe.get("type_energie_ecs") == "gaz" and dpe.get("type_installation_ecs") == "collectif",
        "dpe": {"part_vitree": None if part is None else round(part, 3),
                "generateur": dpe.get("type_generateur_chauffage") or None,
                "surface_habitable_m2": round(sh), "surface_habitable": origine_sh,
                "ef5_kwh_m2": fl(dpe.get("conso_5_usages_ef_m2")), "releve_sur_dpe": rapport},
    }


def _bureau(info: dict, plancher: float) -> Optional[dict]:
    garde = []
    for d in info["dpes"]:
        an = fl(d["derniere_annee_consommation"])
        if not an or not ANNEES_DE_FACTURES[0] <= an <= ANNEES_DE_FACTURES[1] or an < info["annee"] + ANS_APRES_CONSTRUCTION:
            continue
        shon, su = fl(d["shon"]), fl(d["surface_utile"])
        surface, origine = (shon, "shon") if shon else (
            (su * SHON_SUR_SURFACE_UTILE, "surface utile × 1,1") if su else (None, None))
        if not surface or not SURFACE_DPE_SUR_PLANCHER[0] <= surface / plancher <= SURFACE_DPE_SUR_PLANCHER[1]:
            continue
        garde.append((d["date_etablissement_dpe"] or d["date_reception_dpe"] or "", d, surface, origine))
    if not garde:
        return None
    _date, d, surface, origine = max(garde, key=lambda g: g[0])
    return {
        "compteur": {"annee": int(fl(d["derniere_annee_consommation"])), "kwh": round(fl(d["conso_gaz"])),
                     "surface_m2": round(surface, 1), "surface": origine},
        "eau_chaude": d["type_energie_ecs"] or "?",
        "eau_chaude_au_gaz": "gaz" in (d["type_energie_ecs"] or "").lower(),
        "type_erp": d["type_erp_dpe_tertiaire"],
    }


def ecrire(rendu: dict) -> str:
    """Le banc en JSON, un bâtiment par ligne : lisible, et petit."""
    tete = {c: v for c, v in rendu.items() if c != "batiments"}
    texte = json.dumps(tete, ensure_ascii=False, indent=1)[:-2]
    lignes = ",\n  ".join(json.dumps(b, ensure_ascii=False) for b in rendu["batiments"])
    return f'{texte},\n "batiments": [\n  {lignes}\n ]\n}}\n'


def main(argv: List[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    sortie = Path(argv[2]) if len(argv) > 2 else BANC
    rendu = extraire(Path(argv[1]))
    sortie.parent.mkdir(parents=True, exist_ok=True)
    sortie.write_text(ecrire(rendu), encoding="utf-8")
    for classe in ("logement", "bureau"):
        print(f"{classe} : {sum(1 for b in rendu['batiments'] if b['classe'] == classe)} bâtiments")
    contredits = [b["id"] for b in rendu["batiments"] if (b.get("periode_du_dpe") or {}).get("desaccord")]
    print(f"  année de construction contredite par le DPE : {len(contredits)} ({', '.join(contredits) or 'aucun'})")
    for raison, n in rendu["ecartes"].items():
        print(f"  écartés, {raison} : {n}")
    print(f"-> {sortie}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

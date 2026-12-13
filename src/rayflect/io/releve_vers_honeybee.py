"""Du relevé d'une maquette à un bâtiment calculable par EnergyPlus (un modèle Honeybee).

Le bâtiment reconstruit est volontairement simple : UN volume par niveau, obtenu en extrudant l'emprise du
niveau sur sa hauteur, et chaque baie reposée sur le mur extérieur le plus proche qui regarde du même côté.
Les cloisons, les locaux et la forme du toit ne sont pas repris.

Tout est tourné pour que l'axe Y soit le nord vrai : l'azimut d'un mur du modèle est alors directement
comparable à l'azimut relevé de la baie qu'il porte.

Le plancher entre 2 niveaux superposés est une paroi partagée par leurs zones : la chaleur le traverse (ticket 30 ;
`coupler_les_niveaux` faux rend l'ancien calcul, où il ne devient une paroi entre 2 zones que si l'un des 2 niveaux
n'est pas chauffé). Un mur qui suit un mur mitoyen du relevé n'échange pas avec le
dehors (paroi sans échange : le voisin est supposé chauffé comme le bâtiment) et ne reçoit pas de baie.

Ce qui n'a pas pu être repris est rendu dans le compte rendu, jamais passé sous silence.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import List

from honeybee.aperture import Aperture
from honeybee.boundarycondition import boundary_conditions
from honeybee.facetype import face_types
from honeybee.model import Model
from honeybee.room import Room
from ladybug_geometry.geometry3d import Face3D, Point3D, Polyface3D, Vector3D
from shapely.geometry import LineString, Point as ShapelyPoint, Polygon as ShapelyPolygon
from shapely.ops import nearest_points, polygonize, unary_union

from .releve import Baie, Releve

# LA PROFONDEUR D'UNE ZONE DE FAÇADE. Aucune méthode européenne lue ne fixe la profondeur d'une zone THERMIQUE
# de façade : NCM (Royaume-Uni) et Th-BCE (France) définissent la zone thermique par l'usage et les systèmes.
# La seule valeur chiffrée est américaine. Ce que l'Europe fixe, c'est la profondeur de la zone ÉCLAIRÉE PAR
# LE JOUR, et c'est elle qu'on retient par défaut : c'est aussi la bande où le soleil pèse sur la pièce.
PROFONDEUR_DE_FACADE_M = 4.5    # [S] ASHRAE 90.1, annexe G, table G3.1 : 15 pieds (4,57 m), zone thermique
PLAN_DE_TRAVAIL_M = 0.8         # [S] hauteur du plan de travail des exemples officiels (fiche RT2012, guide dena)
REPERES_DE_PROFONDEUR = {
    "Europe, France, Allemagne, Luxembourg": "2,5 × (hauteur du linteau − hauteur du plan de travail) : "
                                             "EN 15193-1 annexe F, Th-BCE 2020 § 7.1.3, DIN V 18599-4 ; "
                                             "zone d'éclairage naturel",
    "Royaume-Uni, Irlande": "6 m de la façade : NCM Modelling Guide § 203, manuel SBEM ; zone d'éclairage naturel",
    "Espagne": "5 m d'une fenêtre : CTE DB-HE, HE3 § 3.4 ; obligation de régulation de l'éclairage",
    "Belgique (Wallonie)": "0,5 + 3 × (hauteur vitrée utile × transmission lumineuse) : méthode PEN 2026 ; "
                           "zone d'éclairage naturel",
    "États-Unis": "15 pieds, soit 4,57 m : ASHRAE 90.1 annexe G ; zone thermique",
}


def profondeur_selon_le_linteau(hauteur_du_linteau_m: float, plan_de_travail_m: float = PLAN_DE_TRAVAIL_M) -> float:
    """La profondeur éclairée par le jour : 2,5 fois la hauteur du linteau au-dessus du plan de travail.

    [S] EN 15193-1:2017 annexe F ; Th-BCE 2020, fiche éclairage, § 7.1.3 ; DIN V 18599-4 § 5.2.2.
    """
    return max(0.0, 2.5 * (hauteur_du_linteau_m - plan_de_travail_m))


def profondeur_du_releve(releve: Releve):
    """La profondeur de façade tirée des baies du relevé : règle du linteau sur le linteau médian. None sans baie."""
    linteaux = sorted(b.allege_m + b.hauteur_m for b in releve.baies
                      if b.mur_exterieur is not False and b.inclinaison_deg > 60.0 and b.allege_m is not None)
    if not linteaux:
        return None
    return round(profondeur_selon_le_linteau(linteaux[len(linteaux) // 2]), 2)
AIRE_MINIMALE_D_UNE_ZONE_M2 = 15.0   # [H] en dessous, une bande de façade est rattachée à sa voisine
PART_MINIMALE_DU_NOYAU = 0.10   # [H] en dessous, le plateau est trop étroit pour qu'un noyau ait un sens
ECART_AU_MUR_MAX_M = 1.0        # une baie à plus d'un mètre de tout mur du volume n'est pas reposée
ACCORD_DES_NORMALES_MIN = 0.90  # cosinus : le mur et la baie regardent à moins de 26° l'un de l'autre
MARGE_M = 0.05                  # une baie ne touche pas le bord de son mur
TOLERANCE_MITOYENNE_M = 0.15    # un mur suit un mur mitoyen s'il en reste à moins de 15 cm...
PART_MITOYENNE_MIN = 0.80       # ...sur au moins 80 % de sa longueur


@dataclass
class CompteRendu:
    niveaux_repris: List[str] = field(default_factory=list)
    niveaux_ecartes: List[str] = field(default_factory=list)
    baies_reposees: int = 0
    aire_reposee_m2: float = 0.0
    aire_relevee_m2: float = 0.0
    baies_ecartees: List[str] = field(default_factory=list)
    ecart_azimut_max_deg: float = 0.0
    emprise_m: List[tuple] = field(default_factory=list)    # contour du niveau le plus bas, repère du modèle
    z_du_sol_m: float = 0.0
    zones: int = 0
    etiquettes: dict = field(default_factory=dict)          # par zone : (rang du niveau, nom du niveau, côté)
    profondeur_de_facade: str = "un seul volume par niveau"
    non_chauffees: List[str] = field(default_factory=list)  # les zones des niveaux non chauffés
    murs_mitoyens: int = 0
    aire_mitoyenne_m2: float = 0.0
    aire_entre_niveaux_m2: float = 0.0                      # plafonds et planchers de 2 niveaux voisins superposés
    aire_reliee_entre_niveaux_m2: float = 0.0               # dont reliés par une paroi partagée
    planchers_non_relies: List[str] = field(default_factory=list)


def _nom(texte: str) -> str:
    return re.sub(r"[^A-Za-z0-9_]", "_", texte)[:40] or "x"


def _tourner(x: float, y: float, angle_deg: float) -> tuple:
    a = math.radians(angle_deg)
    return (x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a))


def _hauteur(niveau, altitudes) -> float:
    """La hauteur du volume : jusqu'au plafond des locaux, ou jusqu'au prochain repère de niveau s'il est plus bas."""
    au_dessus = [a for a in altitudes if a > niveau.plancher_m + 2.0]
    plafond = min([niveau.plafond_m] + ([min(au_dessus)] if au_dessus else []))
    return plafond - niveau.plancher_m


def _decouper(sol: Face3D, profondeur_m):
    """Le plancher d'un niveau, entier ou découpé en zones de façade et noyau : (suffixe du nom, plancher).

    Le noyau est le plateau rétréci de `profondeur_m` sur tout son pourtour. La couronne qui reste est coupée
    à chaque angle du contour, par un trait qui va de l'angle au point le plus proche du noyau : cela donne une
    bande par pan de façade. Les bandes voisines qui regardent du même côté sont ensuite réunies.
    Un plateau trop étroit pour avoir un noyau reste d'un seul tenant.
    """
    if not profondeur_m:
        return [("", sol)]
    z = sol.vertices[0].z
    contour = ShapelyPolygon([(v.x, v.y) for v in sol.vertices]).simplify(0.10)
    if not contour.is_valid:
        contour = contour.buffer(0)
    coeur = contour.buffer(-profondeur_m, join_style=2)
    if coeur.is_empty or coeur.area < PART_MINIMALE_DU_NOYAU * contour.area:
        return [("", sol)]
    noyaux = [g for g in (coeur.geoms if hasattr(coeur, "geoms") else [coeur]) if g.area >= 1.0]
    couronne = contour.difference(coeur)
    traits = []
    for x, y in list(contour.exterior.coords)[:-1]:
        cible = nearest_points(ShapelyPoint(x, y), coeur.boundary)[1]
        dx, dy = cible.x - x, cible.y - y
        longueur = math.hypot(dx, dy)
        if longueur < 1e-6:
            continue
        ux, uy = dx / longueur, dy / longueur          # le trait dépasse d'un centimètre de chaque côté
        traits.append(LineString([(x - 0.01 * ux, y - 0.01 * uy), (cible.x + 0.01 * ux, cible.y + 0.01 * uy)]))
    dedans = couronne.buffer(1e-6)
    bandes = [m for m in polygonize(unary_union([couronne.boundary] + traits))
              if m.area > 0.01 and dedans.contains(m.representative_point())]

    # LES BANDES QUI REGARDENT DU MÊME CÔTÉ SONT RÉUNIES quand elles se touchent. Un contour réel a beaucoup
    # de petits pans : sans cela, un plateau de 15 pans donne 15 zones par niveau, et le calcul d'un immeuble
    # de 10 niveaux passe de quelques secondes à près de 10 minutes.
    # Une bande minuscule (un pan coupé, un petit décroché) ne mérite pas sa zone : elle rejoint la voisine
    # avec laquelle elle partage le plus long bord.
    bandes.sort(key=lambda b: b.area)
    while len(bandes) > 1 and bandes[0].area < AIRE_MINIMALE_D_UNE_ZONE_M2:
        petite = bandes.pop(0)
        voisine = max(range(len(bandes)), key=lambda k: petite.boundary.intersection(bandes[k].boundary).length)
        if petite.boundary.intersection(bandes[voisine].boundary).length <= 0:
            bandes.append(petite)       # isolée : on la garde, et on arrête pour ne pas tourner en rond
            break
        bandes[voisine] = bandes[voisine].union(petite)
        bandes.sort(key=lambda b: b.area)
    bord = contour.exterior
    par_cote = {}
    for bande in bandes:
        par_cote.setdefault(_cote(bande, bord), []).append(bande)
    zones = []
    for cote, formes in sorted(par_cote.items()):
        reunion = unary_union(formes)
        for k, morceau in enumerate(reunion.geoms if hasattr(reunion, "geoms") else [reunion]):
            if morceau.area >= 1.0 and not morceau.interiors:
                zones.append((f"_facade_{cote}_{k}", _plancher(list(morceau.simplify(0.001).exterior.coords)[:-1], z)))
    for k, noyau in enumerate(noyaux):
        if not noyau.interiors:
            zones.append((f"_noyau_{k}", _plancher(list(noyau.exterior.coords)[:-1], z)))
    # Garde-fou : un découpage qui perd ou invente du plancher est refusé, le plateau reste d'un seul tenant.
    if abs(sum(plancher.area for _s, plancher in zones) - contour.area) > 0.02 * contour.area:
        return [("", sol)]
    return zones



def _plancher(points, z: float) -> Face3D:
    plancher = Face3D([Point3D(x, y, z) for x, y in points])
    return plancher if plancher.normal.z > 0 else plancher.flip()


def _cote(forme, bord) -> str:
    """Le côté que regarde une bande de façade : celui vers lequel est tourné son plus long mur extérieur."""
    commun = forme.boundary.intersection(bord.buffer(0.02))
    segments = []
    for ligne in (commun.geoms if hasattr(commun, "geoms") else [commun]):
        points = list(getattr(ligne, "coords", []))
        segments.extend(zip(points, points[1:]))
    if not segments:
        return "N"
    (x1, y1), (x2, y2) = max(segments, key=lambda s: math.hypot(s[1][0] - s[0][0], s[1][1] - s[0][1]))
    nx, ny = (y2 - y1), -(x2 - x1)                      # une des 2 normales du mur
    milieu = ((x1 + x2) / 2.0, (y1 + y2) / 2.0)
    if nx * (milieu[0] - forme.centroid.x) + ny * (milieu[1] - forme.centroid.y) < 0:
        nx, ny = -nx, -ny                               # la bonne est celle qui s'éloigne de la bande
    azimut = math.degrees(math.atan2(nx, ny)) % 360.0
    return ("N", "NE", "E", "SE", "S", "SO", "O", "NO")[int(((azimut + 22.5) % 360.0) // 45.0)]



def convertir(releve: Releve, nom: str = "batiment", profondeur_facade_m=None, cloisons: bool = False,
              coupler_les_niveaux: bool = True) -> tuple:
    """(modèle Honeybee, compte rendu).

    `profondeur_facade_m` : None donne un seul volume par niveau ; « linteau » applique la règle européenne
    aux baies du relevé. Une profondeur en mètres (PROFONDEUR_DE_FACADE_M est
    l'usage) découpe chaque plateau assez grand en zones de façade et noyau.
    `cloisons` : faux, les zones d'un plateau communiquent par l'air ; vrai, elles sont séparées par des murs.
    """
    rendu = CompteRendu()
    if profondeur_facade_m == "linteau":
        tiree = profondeur_du_releve(releve)
        profondeur_facade_m = tiree if tiree else PROFONDEUR_DE_FACADE_M
        rendu.profondeur_de_facade = (
            f"{profondeur_facade_m} m, règle européenne du linteau (2,5 fois sa hauteur au-dessus du plan de travail)"
            if tiree else f"{profondeur_facade_m} m, valeur américaine faute de baies relevées")
    elif profondeur_facade_m:
        rendu.profondeur_de_facade = f"{profondeur_facade_m} m, donnée par l'appelant"
    angle = releve.nord_deg                 # tourner de cet angle, sens trigonométrique, amène le nord sur Y
    altitudes = [n.altitude_m for n in releve.niveaux]
    retenus = []
    for niveau in releve.niveaux:
        if not niveau.emprise_m:
            if niveau.n_baies:
                rendu.niveaux_ecartes.append(f"{niveau.nom} : pas de local, donc pas d'emprise")
            continue
        hauteur = _hauteur(niveau, altitudes)
        if niveau.plancher_m + hauteur <= 0.3:
            rendu.niveaux_ecartes.append(f"{niveau.nom} : enterré, écarté du calcul solaire")
            continue
        retenus.append((niveau, hauteur))

    # LES COMBLES. Un dernier niveau sans aucune baie n'est pas un étage de bureaux ou de logements : ce sont
    # des combles ou des locaux techniques. Le calculer comme un étage occupé, sans fenêtre pour l'aérer, en
    # fait une étuve qui n'existe pas. On le retire : l'étage du dessous reçoit le toit, ce qui est la façon
    # courante de traiter des combles perdus. La question est posée à l'utilisateur, pas tranchée en silence.
    def a_des_baies(niveau, hauteur) -> bool:
        return any(b.mur_exterieur is not False and b.inclinaison_deg > 60.0
                   and niveau.plancher_m <= (b.z_bas_m + b.z_haut_m) / 2.0 <= niveau.plancher_m + hauteur
                   for b in releve.baies)

    if releve.baies:
        # Des combles sous un toit en pente donné ([batiment.toit]) sont chauffés : ils restent, baies ou non.
        while len(retenus) > 1 and retenus[-1][0].toit is None and not a_des_baies(*retenus[-1]):
            niveau = retenus.pop()[0]
            rendu.niveaux_ecartes.append(
                f"{niveau.nom} : aucune baie, traité comme des combles non occupés ; l'étage du dessous reçoit "
                f"le toit (à confirmer)")

    pieces = []
    for rang, (niveau, hauteur) in enumerate(retenus):
        sol = Face3D([Point3D(*_tourner(x, y, angle), niveau.plancher_m) for x, y in niveau.emprise_m])
        if sol.normal.z < 0:
            sol = sol.flip()
        base = f"{_nom(nom)}_{rang}_{_nom(niveau.nom)}"
        du_niveau = []
        # Des combles sous un toit à 2 pans : un seul volume, le prisme des pignons (pas de zones de façade).
        decoupes = [("", sol)] if niveau.toit is not None else _decouper(sol, profondeur_facade_m)
        for suffixe, plancher in decoupes:
            volume = (_combles(niveau, angle) if niveau.toit is not None
                      else Polyface3D.from_offset_face(plancher, hauteur))
            piece = Room.from_polyface3d(f"{base}{suffixe}", volume)
            for face in piece.faces:
                if face.type.name == "Floor":
                    face.boundary_condition = boundary_conditions.ground if rang == 0 else boundary_conditions.adiabatic
                elif face.type.name == "RoofCeiling" and rang < len(retenus) - 1:
                    face.boundary_condition = boundary_conditions.adiabatic
            du_niveau.append(piece)
            cote = ("noyau" if suffixe.startswith("_noyau") else
                    "façade " + suffixe.split("_")[2] if suffixe.startswith("_facade") else "entier")
            rendu.etiquettes[piece.identifier] = (rang, niveau.nom, cote)
        if len(du_niveau) > 1:
            # Les zones d'un même plateau se touchent : leurs murs communs deviennent des limites entre zones.
            # Sans cloisons, ce sont des limites d'air : l'air et la chaleur passent, comme dans un plateau ouvert.
            du_niveau = list(Room.intersect_adjacency(du_niveau, 0.01, 1) or du_niveau)
            Room.solve_adjacency(du_niveau, 0.01)
            if not cloisons:
                for piece in du_niveau:
                    for face in piece.faces:
                        if face.type.name == "Wall" and face.boundary_condition.name == "Surface":
                            face.type = face_types.air_boundary
        if rang == 0:
            rendu.emprise_m = [(round(p.x, 3), round(p.y, 3)) for p in sol.vertices]
            rendu.z_du_sol_m = niveau.plancher_m
        pieces.extend((piece, niveau, hauteur) for piece in du_niveau)
        if not niveau.chauffe:
            rendu.non_chauffees += [piece.identifier for piece in du_niveau]
        rendu.zones += len(du_niveau)
        rendu.niveaux_repris.append(f"{niveau.nom} : {niveau.aire_emprise_m2} m², {hauteur:.2f} m de haut, "
                                    f"{len(du_niveau)} zone(s)")

    _relier_les_niveaux(pieces, rendu, coupler_les_niveaux)
    _rendre_mitoyens(releve, pieces, angle, rendu)

    numero = 0
    for baie in releve.baies:
        if baie.mur_exterieur is False:
            continue
        rendu.aire_relevee_m2 += baie.aire_m2
        if baie.inclinaison_deg <= 60.0:
            pose = _poser_dans_le_toit(baie, pieces, angle) if baie.coins_m is not None else None
            if pose is None:
                rendu.baies_ecartees.append(f"{baie.nom or baie.identifiant} : fenêtre de toit, non reprise")
                continue
        else:
            pose = _poser(baie, pieces, angle)
        if pose is None:
            rendu.baies_ecartees.append(f"{baie.nom or baie.identifiant} : aucun mur du volume ne lui correspond")
            continue
        face, rectangle, ecart = pose
        numero += 1
        ouverture = Aperture(f"baie_{numero}", rectangle)
        if baie.donnee:
            # Une baie donnée une par une : son nom la vise (les protections par baie), son vitrage propre la suit.
            ouverture.user_data = {"baie": baie.nom, "u_vitrage": baie.u_vitrage, "g_vitrage": baie.g_vitrage}
        face.add_aperture(ouverture)
        rendu.baies_reposees += 1
        rendu.aire_reposee_m2 += rectangle.area
        rendu.ecart_azimut_max_deg = max(rendu.ecart_azimut_max_deg, ecart)
    rendu.aire_reposee_m2 = round(rendu.aire_reposee_m2, 2)
    rendu.aire_relevee_m2 = round(rendu.aire_relevee_m2, 2)
    rendu.ecart_azimut_max_deg = round(rendu.ecart_azimut_max_deg, 1)
    for piece, _n, _h in pieces:
        # Le rang du niveau, lu par les protections posées par niveau (rayflect.protections_solaires.niveau_de).
        piece.user_data = {**(piece.user_data or {}), "niveau": rendu.etiquettes.get(piece.identifier, (None,))[0]}
    modele = Model(_nom(nom), rooms=[p for p, _n, _h in pieces])
    if modele.rooms and modele.check_degenerate_rooms(0.01, raise_exception=False):
        modele.remove_degenerate_geometry(0.01)
    return modele, rendu


def _combles(niveau, angle: float) -> Polyface3D:
    """Le volume des combles sous un toit à 2 pans : la coupe perpendiculaire au faîtage (un pentagone, un triangle
    sans mur d'égout), tirée le long du faîtage sur toute l'emprise. L'emprise est le rectangle du relevé par
    chiffres, posé sur les axes."""
    toit = niveau.toit
    xs = [x for x, _y in niveau.emprise_m]
    ys = [y for _x, y in niveau.emprise_m]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    z0, e, f = niveau.plancher_m, toit["egout_m"], toit["faite_m"]
    if toit["faitage"] == "x":                      # la coupe dans le plan x = x0, tirée vers +x
        bas, haut, profil = (x0, y0), (x0, y1), lambda a, b: (x0, a, b)
        demi, longueur, tirer = (y0 + y1) / 2.0, x1 - x0, (1.0, 0.0)
    else:                                           # la coupe dans le plan y = y0, tirée vers +y
        bas, haut, profil = (x0, y0), (x1, y0), lambda a, b: (a, y0, b)
        demi, longueur, tirer = (x0 + x1) / 2.0, y1 - y0, (0.0, 1.0)
    a0, a1 = (bas[1], haut[1]) if toit["faitage"] == "x" else (bas[0], haut[0])
    coupe = [(a0, z0), (a1, z0)] + ([(a1, z0 + e)] if e > 0 else []) + [(demi, z0 + f)] + ([(a0, z0 + e)] if e > 0 else [])
    points = []
    for a, z in coupe:
        x, y, z = profil(a, z)
        points.append(Point3D(*_tourner(x, y, angle), z))
    face = Face3D(points)
    tx, ty = _tourner(*tirer, angle)
    if face.normal.x * tx + face.normal.y * ty < 0:
        face = face.flip()
    return Polyface3D.from_offset_face(face, longueur)


def _poser_dans_le_toit(baie: Baie, pieces, angle: float):
    """Le pan de toit qui porte un châssis de toit donné (ses coins), et son rectangle ; ou None."""
    coins = [Point3D(*_tourner(x, y, angle), z) for x, y, z in baie.coins_m]
    rectangle = Face3D(coins)
    z_milieu = sum(c.z for c in coins) / 4.0
    for piece, niveau, hauteur in pieces:
        if not (niveau.plancher_m <= z_milieu <= niveau.plancher_m + hauteur):
            continue
        for face in piece.faces:
            if face.type.name != "RoofCeiling" or face.boundary_condition.name != "Outdoors":
                continue
            if face.normal.angle(rectangle.normal) > math.radians(1.0):
                continue
            if abs((rectangle.center - face.geometry.center).dot(face.normal)) > 0.01:
                continue
            return face, rectangle, 0.0
    return None


# L'épaisseur de dalle qu'une maquette laisse entre le plafond d'un niveau et le plancher du suivant (le volume d'un
# niveau va jusqu'au plafond de ses locaux) : jusqu'à 0,5 m [H], les 2 niveaux se touchent quand même par leur dalle.
DALLE_MAX_M = 0.5
# Les manières de relier une paire de niveaux, dans l'ordre essayé : (couper, nettoyer, rayon) de _relier_la_paire. La
# coupe de Honeybee d'abord (elle suffit aux maquettes dont les étages se superposent bien), puis en nettoyant ses
# éclats, puis sans coupe, puis la coupe morceau par morceau de Rayflect, le bord cédé autour d'un éclat du plus petit
# au plus grand. La première qui relie toute l'aire commune est gardée ; sinon, parmi celles qui laissent un modèle
# valide, celle qui relie le plus. Les rayons [H] : 5 cm suffit au décroché des logements de Tallinn (0,5 m² laissés
# sans échange sur 2 paires, au lieu de 1 935), il faut 25 cm aux bords presque confondus des bureaux (mesuré le 13/12/2026).
RAYONS_D_ECLAT_M = (0.05, 0.25, 1.0)
MANIERES_DE_RELIER = ((True, False, 0.0), (True, True, 0.0), (False, False, 0.0)) + tuple(
    ("morceaux", False, r) for r in RAYONS_D_ECLAT_M)


def _relier_les_niveaux(pieces, rendu: CompteRendu, coupler_les_chauffes: bool = True) -> None:
    """Le plancher entre 2 niveaux voisins devient une paroi partagée par leurs zones : la chaleur passe de l'un à
    l'autre par conduction. `coupler_les_chauffes` faux : seulement quand l'un des 2 n'est pas chauffé, l'ancien
    calcul (le plancher entre 2 niveaux chauffés reste adiabatique de chaque côté).

    UN MODÈLE VALIDE D'ABORD. Apparier 2 niveaux d'emprises différentes coupe leurs planchers l'un par l'autre ; sur
    une maquette réelle, la coupe peut laisser des éclats (faces dégénérées, volumes qui ne ferment plus) ou 2 faces
    appariées aux contours différents. Chaque paire de niveaux est donc reliée sur une copie, contrôlée
    (Model.check_all), et gardée seulement si elle est saine : en coupant les planchers, puis en coupant et en
    nettoyant ce que la coupe laisse, puis sans coupe (seules les faces qui se superposent entières sont reliées),
    puis morceau par morceau (_couper_par_morceaux : la partie commune posée telle quelle des 2 côtés, le bord des
    éclats laissé sans échange), sinon pas du tout, le plancher restant adiabatique. Ce qui n'est pas relié se
    dit dans le compte rendu (`planchers_non_relies`), avec son aire et sa raison."""
    if not coupler_les_chauffes and not rendu.non_chauffees:
        return
    niveaux = []
    for piece, niveau, _h in pieces:
        if not niveaux or niveaux[-1][0] is not niveau:
            niveaux.append((niveau, []))
        niveaux[-1][1].append(piece)
    for (bas, du_bas), (haut, du_haut) in zip(niveaux, niveaux[1:]):
        if bas.chauffe and haut.chauffe and not coupler_les_chauffes:
            continue
        commune = _aire_commune(du_bas, du_haut)
        if commune <= 0.01:
            continue
        tous = [p for _n, du in niveaux for p in du]
        avant = _controle(tous)
        retenues, reliee = None, 0.0
        for couper, nettoyer, rayon in MANIERES_DE_RELIER:
            copies = _relier_la_paire(du_bas, du_haut, couper, nettoyer, bas is niveaux[0][0], haut is niveaux[-1][0],
                                      rayon)
            if not _saines(copies, du_bas + du_haut, tous, avant):
                continue
            aire = _aire_reliee(copies[len(du_bas):])
            if retenues is None or aire > reliee + 0.5:
                retenues, reliee = copies, aire
            if reliee >= commune - 0.5:
                break                       # toute l'aire commune est reliée : inutile d'essayer la suivante
        if retenues is not None:
            for ancienne, nouvelle in zip(du_bas + du_haut, retenues):
                for liste in (du_bas, du_haut):
                    if ancienne in liste:
                        liste[liste.index(ancienne)] = nouvelle
                k = next(k for k, (piece, _n, _h) in enumerate(pieces) if piece is ancienne)
                pieces[k] = (nouvelle,) + tuple(pieces[k][1:])
        rendu.aire_entre_niveaux_m2 += commune
        rendu.aire_reliee_entre_niveaux_m2 += min(reliee, commune)
        if reliee < commune - 0.5:
            pourquoi = ("apparier les 2 niveaux aurait rendu un modèle invalide" if reliee <= 0.0 else
                        "le reste est relié ; là où les contours des 2 niveaux se croisent presque, la coupe laisse des "
                        "éclats que Honeybee refuse, et leur bord reste sans échange pour garder un modèle valide")
            rendu.planchers_non_relies.append(
                f"{bas.nom} / {haut.nom} : {commune - reliee:.0f} m² de plancher sur {commune:.0f} restent sans échange "
                f"(adiabatiques) : {pourquoi}")


def _aire_reliee(du_haut) -> float:
    return sum(f.area for p in du_haut for f in p.faces if f.type.name == "Floor" and f.boundary_condition.name == "Surface")


def _aire_commune(du_bas, du_haut) -> float:
    """L'aire où le plafond du niveau du dessous et le plancher de celui du dessus se superposent, en plan."""
    def plan(pieces, type_):
        polygones = [ShapelyPolygon([(v.x, v.y) for v in f.geometry.boundary]) for p in pieces for f in p.faces
                     if f.type.name == type_]
        return unary_union([q.buffer(0) for q in polygones if q.area > 0])
    return plan(du_bas, "RoofCeiling").intersection(plan(du_haut, "Floor")).area


def _relier_la_paire(du_bas, du_haut, couper, nettoyer: bool, tout_en_bas: bool, tout_en_haut: bool,
                     rayon: float = RAYONS_D_ECLAT_M[0]) -> list:
    """Les copies des zones des 2 niveaux, leurs planchers et plafonds qui se regardent appariés. `nettoyer` : après
    la coupe, retirer les sommets alignés et les éclats qu'elle laisse, pour que 2 faces appariées aient le même
    contour."""
    bas = [p.duplicate() for p in du_bas]
    haut = [p.duplicate() for p in du_haut]
    paire = bas + haut
    # Une maquette laisse l'épaisseur de la dalle entre les 2 volumes : le niveau du dessus descend le temps de
    # trouver les faces qui se regardent, puis remonte. Le plafond et le plancher appariés gardent la même aire.
    plafond = max((f.geometry.max.z for p in bas for f in p.faces if f.type.name == "RoofCeiling"), default=0.0)
    plancher = min((f.geometry.min.z for p in haut for f in p.faces if f.type.name == "Floor"), default=0.0)
    dalle = plancher - plafond if 0.01 < plancher - plafond <= DALLE_MAX_M else 0.0
    for piece in haut if dalle else ():
        piece.move(Vector3D(0.0, 0.0, -dalle))
    if couper == "morceaux":
        _couper_par_morceaux(bas, haut, rayon)
    elif couper:
        Room.intersect_adjacency(paire, 0.01, 1)
    if nettoyer:
        for piece in paire:
            # Les éclats de la coupe : moins de 0,01 m² une fois les sommets alignés retirés (Face.check_degenerate).
            # Honeybee n'a pas de méthode publique pour retirer une face ; il fait de même (Room.clean_envelope).
            piece._faces = tuple(f for f in piece.faces if not f.check_degenerate(0.01, raise_exception=False))
            piece.remove_colinear_vertices_envelope(0.01, delete_degenerate=True)
    for piece in paire:
        for face in piece.faces:
            # Les planchers et plafonds entre niveaux ont été mis sans échange : on les rouvre pour la paire.
            if face.type.name in ("Floor", "RoofCeiling") and face.boundary_condition.name == "Adiabatic":
                face.boundary_condition = boundary_conditions.outdoors
    if couper != "morceaux":
        Room.solve_adjacency(paire, 0.01)
    if nettoyer:
        # 2 faces appariées dont les contours diffèrent (un sommet de l'une à quelques centimètres du bord de
        # l'autre) : Honeybee les refuse ; elles restent sans échange, le reste de la paire est relié.
        faces = {f.identifier: f for p in paire for f in p.faces}
        for face in faces.values():
            if face.boundary_condition.name != "Surface" or face.type.name not in ("Floor", "RoofCeiling"):
                continue
            autre = faces.get(face.boundary_condition.boundary_condition_object)
            if autre is None:
                continue                    # reliée à un autre niveau, par la paire d'avant
            if not _memes_contours(face, autre):
                face.boundary_condition = boundary_conditions.outdoors
                autre.boundary_condition = boundary_conditions.outdoors
    for piece in paire:
        for face in piece.faces:
            if face.type.name in ("Floor", "RoofCeiling") and face.boundary_condition.name == "Outdoors":
                # Ce qui ne touche pas l'autre niveau (un décroché) reste comme avant.
                plus_bas = piece in bas
                if face.type.name == "Floor" and plus_bas and tout_en_bas:
                    face.boundary_condition = boundary_conditions.ground
                elif not (face.type.name == "RoofCeiling" and not plus_bas and tout_en_haut):
                    face.boundary_condition = boundary_conditions.adiabatic
    for piece in haut if dalle else ():
        piece.move(Vector3D(0.0, 0.0, dalle))
    return paire


def _couper_par_morceaux(bas, haut, rayon_d_eclat_m: float, tolerance: float = 0.01) -> None:
    """Les plafonds des zones du dessous et les planchers des zones du dessus, coupés en plan par leur partie commune,
    morceau par morceau ; chaque morceau commun est UNE géométrie posée des 2 côtés, puis apparié.

    Pourquoi : la coupe de Honeybee (Room.intersect_adjacency) coupe chaque face de son côté. Quand 2 contours
    presque identiques diffèrent de quelques centimètres (un décroché de 7 cm à un seul étage des logements de
    Tallinn, 2 bords presque parallèles à 10 cm l'un de l'autre dans les bureaux de Tallinn), elle laisse 2 faces de même
    aire mais de 16 et 17 sommets, que Model.check_all refuse (mesuré le 13/12/2026). Ici, le morceau commun est
    calculé une fois et ses sommets sont les mêmes des 2 côtés ; le reste de chaque face (ce qui ne se superpose
    pas) reste une face à part. Un morceau troué est recoupé : EnergyPlus ne connaît pas les faces trouées."""
    def horizontales(pieces, type_):
        return [(p, f) for p in pieces for f in p.faces if f.type.name == type_ and not f.geometry.has_holes
                and abs(abs(f.normal.z) - 1.0) < 1e-3]

    def plan(face):
        return ShapelyPolygon([(v.x, v.y) for v in face.geometry.boundary]).buffer(0)

    plafonds, planchers = horizontales(bas, "RoofCeiling"), horizontales(haut, "Floor")
    plans = {id(f): plan(f) for _p, f in plafonds + planchers}
    communs = []                            # [contour en plan, plafond, plancher]
    for _pc, c in plafonds:
        for _pf, f in planchers:
            if abs(f.geometry.min.z - c.geometry.min.z) <= tolerance:
                communs += [(m, c, f) for m in _morceaux_sans_trou(plans[id(c)].intersection(plans[id(f)]))]

    def restes(face):
        pris = [m for m, c, f in communs if face is c or face is f]
        return _morceaux_sans_trou(plans[id(face)].difference(unary_union(pris))) if pris else []

    # LES ÉCLATS. Là où 2 bords presque parallèles se croisent, le reste d'une face (ce qui ne se superpose pas)
    # laisse un éclat de moins de 0,01 m², que Honeybee refuse (Face.check_degenerate) et qu'on ne peut pas retirer
    # sans ouvrir le volume. Le morceau commun qui le touche lui cède alors un bord de `rayon_d_eclat_m` : l'éclat et ce
    # bord forment une face assez grande, laissée sans échange ; le reste du morceau commun est relié.
    for _tour in range(20):
        communs = [(m, c, f) for m, c, f in communs if _face_horizontale(m, c.geometry.min.z, True, tolerance)]
        eclats = [(e, face) for _p, face in plafonds + planchers for e in restes(face)
                  if _face_horizontale(e, face.geometry.min.z, True, tolerance) is None]
        if not eclats:
            break
        for eclat, face in eclats:
            touches = [(m.intersection(eclat.buffer(tolerance)).area, k) for k, (m, c, f) in enumerate(communs)
                       if face is c or face is f]
            touches = [t for t in touches if t[0] > 0]
            if not touches:
                continue
            k = max(touches)[1]
            m, c, f = communs[k]
            communs[k:k + 1] = [(p, c, f) for p in _morceaux_sans_trou(
                m.difference(eclat.buffer(rayon_d_eclat_m, join_style=2)))]
    nouvelles = {}                          # identifiant de la face coupée : ses morceaux
    paires = []
    for morceau, c, f in communs:
        dessus = _face_horizontale(morceau, c.geometry.min.z, vers_le_haut=True, tolerance=tolerance)
        n_c, n_f = len(nouvelles.setdefault(c.identifier, [])), len(nouvelles.setdefault(f.identifier, []))
        a = _face_comme(c, f"{c.identifier}_m{n_c}", dessus)
        b = _face_comme(f, f"{f.identifier}_m{n_f}", dessus.flip())
        nouvelles[c.identifier].append(a)
        nouvelles[f.identifier].append(b)
        paires.append((a, b))
    for liste, vers_le_haut in ((plafonds, True), (planchers, False)):
        for _p, face in liste:
            for morceau in restes(face):
                geometrie = _face_horizontale(morceau, face.geometry.min.z, vers_le_haut, tolerance)
                if geometrie is not None:   # un éclat qui reste : le modèle sera refusé, la paire reliée autrement
                    liste_de = nouvelles[face.identifier]
                    liste_de.append(_face_comme(face, f"{face.identifier}_m{len(liste_de)}", geometrie))
    for piece in list(bas) + list(haut):
        if not any(f.identifier in nouvelles for f in piece.faces):
            continue
        faces = []
        for face in piece.faces:
            faces.extend(nouvelles.get(face.identifier, [face]))
        for face in faces:
            face._parent = piece
        # Comme Room.coplanar_split, que Honeybee n'expose pas pour une coupe donnée : les faces et le volume refaits.
        piece._faces = tuple(faces)
        volume = Polyface3D.from_faces(tuple(f.geometry for f in faces), tolerance)
        piece._geometry = volume if volume.is_solid else volume.merge_overlapping_edges(tolerance)
    for a, b in paires:
        a.set_adjacency(b, tolerance)


def _morceaux_sans_trou(forme) -> list:
    """Les polygones d'une forme (polygone, multipolygone, collection), chacun sans trou : un polygone troué est
    coupé en 2 par une verticale qui passe dans son premier trou, jusqu'à n'en plus avoir."""
    from shapely.geometry import box

    polygones = [g for g in getattr(forme, "geoms", [forme]) if g.geom_type == "Polygon" and g.area > 0]
    polygones += [p for g in getattr(forme, "geoms", []) if g.geom_type in ("MultiPolygon", "GeometryCollection")
                  for p in _morceaux_sans_trou(g)]
    rendu = []
    for p in polygones:
        if not p.interiors:
            rendu.append(p)
            continue
        x = ShapelyPolygon(p.interiors[0]).representative_point().x
        x0, y0, x1, y1 = p.bounds
        for moitie in (box(x0 - 1.0, y0 - 1.0, x, y1 + 1.0), box(x, y0 - 1.0, x1 + 1.0, y1 + 1.0)):
            rendu.extend(_morceaux_sans_trou(p.intersection(moitie)))
    return rendu


def _face_horizontale(morceau, z: float, vers_le_haut: bool, tolerance: float):
    """Le Face3D d'un polygone en plan posé à la hauteur z, tourné vers le haut ou vers le bas ; None s'il est
    dégénéré : moins de `tolerance` m² une fois les sommets alignés retirés (Face.check_degenerate)."""
    try:
        face = Face3D([Point3D(x, y, z) for x, y in list(morceau.exterior.coords)[:-1]]).remove_colinear_vertices(
            tolerance)
    except AssertionError:
        return None
    if face.area <= tolerance:
        return None
    return face if (face.normal.z > 0) == vers_le_haut else face.flip()


def _face_comme(modele, identifiant: str, geometrie: Face3D):
    """Une face neuve de la géométrie donnée, du type, de la limite et des propriétés de `modele`."""
    from honeybee.face import Face

    face = Face(identifiant, geometrie, modele.type, boundary_conditions.outdoors)
    face._display_name = modele._display_name
    face._user_data = None if modele.user_data is None else dict(modele.user_data)
    face._properties._duplicate_extension_attr(modele._properties)
    return face


def _memes_contours(a, b) -> bool:
    """2 faces de même aire et de même nombre de sommets distincts, comme Model.check_matching_adjacent_areas."""
    try:
        return (len(a.geometry.remove_colinear_vertices(0.01)) == len(b.geometry.remove_colinear_vertices(0.01))
                and abs(a.area - b.area) <= max(0.04, 0.02 * max(a.geometry.max.x - a.geometry.min.x,
                                                                  a.geometry.max.y - a.geometry.min.y)))
    except AssertionError:                  # une face dégénérée
        return False


def _controle(pieces) -> str:
    """Ce que Honeybee reproche au modèle de ces zones ('' s'il est valide) : volumes fermés, faces planes et non
    dégénérées, faces appariées de même aire et de même contour (Model.check_all) ; et chaque face appariée désignée
    en retour par la sienne, ce que Model.check_all ne regarde pas et qu'EnergyPlus exige."""
    faces = {f.identifier: f for p in pieces for f in p.faces}
    orphelines = [f.identifier for f in faces.values() if f.boundary_condition.name == "Surface" and (
        faces.get(f.boundary_condition.boundary_condition_object) is None
        or faces[f.boundary_condition.boundary_condition_object].boundary_condition.name != "Surface"
        or faces[f.boundary_condition.boundary_condition_object].boundary_condition.boundary_condition_object
        != f.identifier)]
    rendu = Model("controle", rooms=list(pieces), tolerance=0.01, angle_tolerance=1.0).check_all(raise_exception=False)
    return rendu + "".join(f"\nface {nom} : appariée à une face qui ne la désigne pas" for nom in orphelines)


def _saines(copies, originaux, tous, avant: str) -> bool:
    """Les copies reliées n'ajoutent aucun défaut au modèle des zones d'origine."""
    remplacees = {id(o): c for o, c in zip(originaux, copies)}
    apres = _controle([remplacees.get(id(p), p) for p in tous])
    return apres in ("", avant)


def _rendre_mitoyens(releve: Releve, pieces, angle: float, rendu: CompteRendu) -> None:
    """Les murs du volume qui suivent un mur mitoyen du relevé n'échangent plus avec le dehors."""
    if not releve.mitoyens_m:
        return
    traits = [LineString([_tourner(*a, angle), _tourner(*b, angle)]) for a, b in releve.mitoyens_m]
    for piece, _niveau, _h in pieces:
        for face in piece.faces:
            if face.type.name != "Wall" or face.boundary_condition.name != "Outdoors":
                continue
            bas = min(v.z for v in face.geometry.vertices)
            pied = [(v.x, v.y) for v in face.geometry.vertices if abs(v.z - bas) < 1e-6]
            if len(pied) != 2:
                continue
            mur = LineString(pied)
            if mur.length < 1e-6:
                continue
            for trait in traits:
                if mur.buffer(TOLERANCE_MITOYENNE_M).intersection(trait).length >= PART_MITOYENNE_MIN * mur.length:
                    face.boundary_condition = boundary_conditions.adiabatic
                    rendu.murs_mitoyens += 1
                    rendu.aire_mitoyenne_m2 = round(rendu.aire_mitoyenne_m2 + face.area, 2)
                    break


def _poser(baie: Baie, pieces, angle: float):
    """Le mur qui porte la baie et son rectangle dans le plan de ce mur, ou None."""
    cx, cy = _tourner(baie.centre_m[0], baie.centre_m[1], angle)
    nx, ny = _tourner(baie.normale_xy[0], baie.normale_xy[1], angle)
    norme = math.hypot(nx, ny)
    nx, ny = nx / norme, ny / norme
    z_milieu = (baie.z_bas_m + baie.z_haut_m) / 2.0
    meilleur = None
    for piece, niveau, hauteur in pieces:
        if not (niveau.plancher_m <= z_milieu <= niveau.plancher_m + hauteur):
            continue
        for face in piece.faces:
            if face.type.name != "Wall" or face.boundary_condition.name != "Outdoors":
                continue
            m = face.normal
            if m.x * nx + m.y * ny < ACCORD_DES_NORMALES_MIN:
                continue
            p0 = face.geometry.vertices[0]
            distance = (cx - p0.x) * m.x + (cy - p0.y) * m.y
            if abs(distance) > ECART_AU_MUR_MAX_M:
                continue
            ux, uy = -m.y, m.x                               # le long du mur, vu de dehors : de gauche à droite
            le_long = [v.x * ux + v.y * uy for v in face.geometry.vertices]
            hauts = [v.z for v in face.geometry.vertices]
            s = cx * ux + cy * uy
            gauche = max(s - baie.largeur_m / 2.0, min(le_long) + MARGE_M)
            droite = min(s + baie.largeur_m / 2.0, max(le_long) - MARGE_M)
            bas = max(baie.z_bas_m, min(hauts) + MARGE_M)
            haut = min(baie.z_haut_m, max(hauts) - MARGE_M)
            if droite - gauche < 0.2 or haut - bas < 0.2:
                continue
            if meilleur is None or abs(distance) < meilleur[0]:
                # Un point du plan du mur : p0 ; on s'y déplace le long de u.
                base = p0.x * m.x + p0.y * m.y

                def point(t, z, _m=m, _base=base, _ux=ux, _uy=uy):
                    return Point3D(_base * _m.x + t * _ux, _base * _m.y + t * _uy, z)
                rectangle = Face3D([point(gauche, bas), point(droite, bas), point(droite, haut), point(gauche, haut)])
                ecart = abs((face.azimuth - (baie.azimut_deg or 0.0) + 180.0) % 360.0 - 180.0)
                meilleur = (abs(distance), face, rectangle, ecart)
    if meilleur is None:
        return None
    return meilleur[1], meilleur[2], meilleur[3]

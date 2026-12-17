"""Géométrie des masques : EnergyPlus ne sait ombrer juste qu'avec des faces convexes.

Devant une face qui projette une ombre et qui n'est pas convexe (un toit en L, un mur percé de baies),
EnergyPlus écrit une erreur grave : « casting surfaces [...] non-convex. Shadowing values may be inaccurate »
(Engineering Reference, « Shading Module » : le calcul des ombres par découpe de polygones suppose des
polygones convexes) [S]. Une telle face se découpe donc ici en morceaux convexes, de même aire au total.
"""

from __future__ import annotations

from typing import List

TOLERANCE_M = 0.001
AIRE_MINIMALE_M2 = 1e-4


def est_convexe(points) -> bool:
    """Vrai si le contour (points 2D (x, y), sans répéter le premier) est un polygone strictement convexe.

    Les points répétés et les points alignés sont d'abord retirés : un contour qui repasse par un même point (vu le
    16/12/2026 : D, A, B, C, D) est jugé sur ce qu'EnergyPlus en garde, pas sur la liste brute."""
    propres = []
    for p in points:
        if not propres or abs(p[0] - propres[-1][0]) + abs(p[1] - propres[-1][1]) > TOLERANCE_M:
            propres.append(p)
    while len(propres) > 1 and abs(propres[0][0] - propres[-1][0]) + abs(propres[0][1] - propres[-1][1]) <= TOLERANCE_M:
        propres.pop()
    if len(propres) < 3:
        return False
    signes = set()
    n = len(propres)
    for i in range(n):
        a, b, c = propres[i - 1], propres[i], propres[(i + 1) % n]
        croix = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
        if abs(croix) > 1e-9:
            signes.add(croix > 0)
    return len(signes) == 1


def convexes(face) -> List:
    """La face (Face3D, trouée ou non), découpée en morceaux convexes, sans trou ni recouvrement, de même aire au total.

    Une face déjà convexe et sans trou est rendue telle quelle. Sinon, la face est découpée en BANDES, d'un sommet au
    suivant dans le sens de la pente : aucune bande n'a de sommet en son milieu, chacun de ses morceaux est donc un
    trapèze, convexe. Puis 2 morceaux voisins sont réunis tant que leur réunion reste convexe : un mur percé de baies
    donne ainsi quelques quadrilatères.

    POURQUOI PAS LES TRIANGLES (la méthode jusqu'au 16/12/2026) : le mur était d'abord coupé à travers ses baies
    (`split_through_holes` de ladybug), qui rend parfois un morceau dégénéré, un contour qui repasse par un même
    point et recouvre un autre morceau ; jugé convexe, il passait tel quel, et EnergyPlus le refusait (logement de
    3 niveaux, mur nord à 7 baies). Les bandes partent de la face trouée elle-même et ne dépendent d'aucune coupe.
    """
    from ladybug_geometry.geometry2d import Point2D
    from ladybug_geometry.geometry3d import Face3D
    from shapely.geometry import Polygon, box
    from shapely.geometry.polygon import orient

    plan = face.plane
    contour = [(p.x, p.y) for p in (plan.xyz_to_xy(v) for v in face.boundary)]
    if not face.has_holes and est_convexe(contour):
        return [face]
    # Les points arrondis au micromètre : une bande doit s'arrêter EXACTEMENT sur les sommets, sinon un liseré de
    # 1e-7 m relie 2 morceaux de part et d'autre d'une baie et l'enveloppe convexe recouvre la baie.
    def arrondi(anneau):
        return [(round(x, 6), round(y, 6)) for x, y in anneau]
    contour = arrondi(contour)
    trous = [arrondi([(p.x, p.y) for p in (plan.xyz_to_xy(v) for v in trou)]) for trou in (face.holes or [])]
    entier = Polygon(contour, trous).buffer(0)
    gauche, bas, droite, haut = entier.bounds
    niveaux = sorted({y for anneau in [contour] + trous for _x, y in anneau})
    morceaux = []
    for y0, y1 in zip(niveaux, niveaux[1:]):
        if y1 - y0 < TOLERANCE_M:
            continue
        bande = entier.intersection(box(gauche - 1.0, y0, droite + 1.0, y1))
        for partie in getattr(bande, "geoms", [bande]):
            if partie.geom_type == "Polygon" and partie.area > AIRE_MINIMALE_M2:
                if partie.convex_hull.area - partie.area > 1e-6 * max(partie.area, 1.0):
                    raise ValueError("geometrie.convexes : une bande n'a pas donné un trapèze")
                morceaux.append(partie.convex_hull)
    reuni = True
    while reuni:
        reuni = False
        for i in range(len(morceaux)):
            for j in range(i + 1, len(morceaux)):
                # 2 morceaux qui ne se touchent que par un point ne partagent pas de côté : on ne les réunit pas.
                if morceaux[i].intersection(morceaux[j]).length < TOLERANCE_M:
                    continue
                ensemble = morceaux[i].union(morceaux[j])
                if ensemble.geom_type != "Polygon" or ensemble.interiors:
                    continue
                enveloppe = ensemble.convex_hull
                if enveloppe.area - ensemble.area <= 1e-6 * max(ensemble.area, 1.0):
                    morceaux[i] = enveloppe            # l'enveloppe retire aussi les points alignés
                    del morceaux[j]
                    reuni = True
                    break
            if reuni:
                break
    faces = []
    for polygone in morceaux:
        points = list(orient(polygone, 1.0).exterior.coords)[:-1]
        faces.append(Face3D([plan.xy_to_xyz(Point2D(x, y)) for x, y in points]))
    return faces

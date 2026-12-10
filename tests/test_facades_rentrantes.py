"""Les façades d'un contour en L ou en U regardent vers le dehors, leurs baies aussi. Sans calcul.

Avant le 09/12/2026, le lecteur du bâtiment commun orientait un trait de façade en s'éloignant du centre de
l'emprise : les côtés d'un angle rentrant étaient retournés vers le bâtiment. Les contours sont fictifs.
"""

import math
import random

import pytest

from rayflect.io import lecture_batiment_commun as commun

pytest.importorskip("shapely")
from shapely.geometry import MultiPoint, Point, Polygon  # noqa: E402

EN_L = [(0, 0), (30, 0), (30, 6), (6, 6), (6, 30), (0, 30)]
EN_U = [(0, 0), (30, 0), (30, 20), (22, 20), (22, 6), (8, 6), (8, 20), (0, 20)]


def _v(valeur, provenance="saisie"):
    return {"valeur": valeur, "provenance": provenance}


def batiment(contour, a_l_envers=False) -> dict:
    """Une façade par côté, vitrée ; `a_l_envers` : chaque trait est donné de droite à gauche."""
    facades = []
    horaire = Polygon(contour).exterior.is_ccw is False
    for k, (a, b) in enumerate(zip(contour, contour[1:] + contour[:1])):
        trait = [list(b), list(a)] if a_l_envers else [list(a), list(b)]
        # Le dehors est à droite du parcours d'un contour tourné dans le sens direct, à gauche sinon.
        azimut = (math.degrees(math.atan2(b[1] - a[1], -(b[0] - a[0]))) + (180.0 if horaire else 0.0)) % 360.0
        facades.append({"id": f"c{k}", "azimut_deg": _v(round(azimut, 1) % 360.0, "deduite"), "segment_m": trait,
                        "vitrage_m2": _v(round(0.2 * math.dist(a, b) * 3.0, 2))})
    return {"schema": "batiment_commun", "version": 1, "id": "essai", "ecrit_par": {"outil": "rayflect"},
            "repere": {"axes": "x_droite_y_haut", "unite": "m", "nord_deg": _v(0)},
            "emprise_m": _v([list(p) for p in contour]), "nombre_de_niveaux": _v(1), "hauteur_d_etage_m": _v(3.0),
            "facades": facades}


@pytest.mark.parametrize("contour", [EN_L, EN_U, list(reversed(EN_L)), list(reversed(EN_U))],
                         ids=["L", "U", "L horaire", "U horaire"])
@pytest.mark.parametrize("a_l_envers", [False, True], ids=["traits dans le sens", "traits à l'envers"])
def test_toutes_les_normales_et_les_baies_sortent(contour, a_l_envers):
    releve = commun.depuis(batiment(contour, a_l_envers), "essai.json")
    forme = Polygon(contour)
    assert {b.mur for b in releve.baies} == {f"c{k}" for k in range(len(contour))}
    for baie in releve.baies:
        x, y, _z = baie.centre_m
        assert forme.distance(Point(x, y)) < 1e-6, baie.identifiant          # la baie est sur le mur
        assert not forme.contains(Point(x + 0.5 * baie.normale_xy[0], y + 0.5 * baie.normale_xy[1])), baie.identifiant
        assert forme.contains(Point(x - 0.5 * baie.normale_xy[0], y - 0.5 * baie.normale_xy[1])), baie.identifiant
    # L'azimut annoncé et celui du trait concordent : aucune façade n'est dite contredite.
    assert not any("annoncée vers" in m for m in releve.manques)


def _normale_par_le_centre(a, b, emprise):
    """La règle d'avant le 09/12/2026, gardée ici comme référence pour les contours convexes."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    longueur = math.hypot(dx, dy) or 1.0
    n = (dy / longueur, -dx / longueur)
    cx = sum(p[0] for p in emprise) / len(emprise)
    cy = sum(p[1] for p in emprise) / len(emprise)
    milieu = ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
    if n[0] * (milieu[0] - cx) + n[1] * (milieu[1] - cy) < 0:
        n = (-n[0], -n[1])
    return n


def test_un_contour_convexe_garde_ses_normales_au_bit_pres():
    hasard = random.Random(9122026)
    contours = [[(0.0, 0.0), (24.0, 0.0), (24.0, 12.0), (0.0, 12.0)]]
    for _ in range(50):
        nuage = MultiPoint([(hasard.uniform(-40, 40), hasard.uniform(-40, 40)) for _ in range(12)]).convex_hull
        contours.append(list(nuage.exterior.coords)[:-1])
    for contour in contours:
        for sens in (contour, list(reversed(contour))):
            for a, b in zip(sens, sens[1:] + sens[:1]):
                for trait in ((a, b), (b, a)):
                    assert commun._normale_d_un_trait(*trait, sens) == _normale_par_le_centre(*trait, sens)

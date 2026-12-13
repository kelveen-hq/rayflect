"""Des maquettes de bâtiments réels, quand elles sont sur le poste : ce que la campagne du 15/11/2026 a obtenu.

Chacune a révélé un défaut que les maquettes de démonstration ne montraient pas. Les nombres attendus sont
ceux obtenus après correction : un essai qui baisse signale une régression.
"""

from pathlib import Path

import pytest

pytest.importorskip("ifcopenshell")
pytest.importorskip("honeybee_energy")
from rayflect.io import lecture_ifc, releve_vers_honeybee as conversion  # noqa: E402

EXEMPLES = Path(__file__).resolve().parents[1] / "prototype" / "ifc_exemples"

# fichier : (volumes d'un seul tenant, baies reposées, part minimale de l'aire vitrée reposée)
ATTENDU = {
    "DigitalHub-bureaux-Aix": (2, 47, 0.99),            # bureaux, Revit 2019 ; un étage à −0,15 m passait pour enterré
    "Esplanades-logements-Tallinn": (5, 294, 0.98),     # logements, Archicad 22 ; géométrie posée 14 m au-dessus du zéro
    "TalTech-bureaux-Tallinn": (4, 57, 0.85),           # bureaux, Revit 2023 ; géométrie posée 29 m sous le zéro
    "Zenodo-gabarit-francais": (2, 44, 0.60),           # Revit 2021 français ; aucun local, murs du rez-de-chaussée ouverts
}


@pytest.fixture(scope="module", params=list(ATTENDU))
def cas(request):
    chemin = EXEMPLES / f"{request.param}.ifc"
    if not chemin.exists():
        pytest.skip("maquette absente du poste")
    return request.param, lecture_ifc.lire(chemin)


def test_la_maquette_donne_un_batiment_valide(cas):
    nom, releve = cas
    volumes, baies, part = ATTENDU[nom]
    modele, rendu = conversion.convertir(releve, nom)
    assert len(modele.rooms) == volumes
    assert rendu.baies_reposees >= baies
    assert rendu.aire_reposee_m2 >= part * rendu.aire_relevee_m2
    assert rendu.ecart_azimut_max_deg < 3.0
    assert modele.check_all(raise_exception=False) == ""


def test_la_maquette_se_decoupe_en_zones_valides(cas):
    nom, releve = cas
    modele, rendu = conversion.convertir(releve, nom, "linteau")
    assert rendu.baies_reposees >= ATTENDU[nom][1]
    assert modele.check_all(raise_exception=False) == ""
    assert "règle européenne" in rendu.profondeur_de_facade
    for piece in modele.rooms:
        if "_noyau_" in piece.identifier:
            assert sum(f.area for f in piece.faces
                       if f.type.name == "Wall" and f.boundary_condition.name == "Outdoors") == pytest.approx(0, abs=0.01)


def test_aucun_etage_hors_sol_n_est_pris_pour_un_sous_sol(cas):
    """L'altitude déclarée d'un niveau et celle de sa géométrie ne partent pas du même zéro."""
    nom, releve = cas
    _modele, rendu = conversion.convertir(releve, nom)
    enterres = [ligne for ligne in rendu.niveaux_ecartes if "enterré" in ligne]
    hors_sol = [n for n in releve.niveaux if n.altitude_m >= -0.5 and n.emprise_m and n.n_baies]
    assert all(not any(n.nom in ligne for ligne in enterres) for n in hors_sol)


def test_les_baies_sont_a_la_hauteur_de_leur_niveau(cas):
    _nom, releve = cas
    alleges = [b.allege_m for b in releve.baies if b.allege_m is not None and b.inclinaison_deg > 60]
    assert alleges and sorted(alleges)[len(alleges) // 2] < 3.0       # et non 14 m ou −29 m


# Le plancher entre 2 niveaux (ticket 30), sur les 6 maquettes du poste : (aire commune en m², aire laissée sans
# échange au plus, en m²), la même avec ou sans zones de façade. Avant la coupe morceau par morceau (13/12/2026), 1 935
# m² restaient sans échange sur les logements de Tallinn (50 %) et 1 187 sur les bureaux (34 % reliés sans zones).
# Ce qui reste : le bord des éclats que la coupe laisse là où 2 contours presque confondus se croisent.
PLANCHERS = {
    "AC11-Institute-Var-2-IFC": (998.6, 0.5),
    "AC20-FZK-Haus": (113.5, 0.5),
    "DigitalHub-bureaux-Aix": (1238.9, 0.5),
    "Esplanades-logements-Tallinn": (3869.8, 1.0),
    "TalTech-bureaux-Tallinn": (1788.0, 6.0),
    "Zenodo-gabarit-francais": (519.5, 0.5),
}


@pytest.mark.parametrize("profondeur", [None, "linteau"], ids=["sans_zones", "zones"])
@pytest.mark.parametrize("nom", list(PLANCHERS))
def test_le_plancher_entre_niveaux_est_relie_presque_partout(nom, profondeur):
    chemin = EXEMPLES / f"{nom}.ifc"
    if not chemin.exists():
        pytest.skip("maquette absente du poste")
    commune, non_reliee_max = PLANCHERS[nom]
    modele, rendu = conversion.convertir(lecture_ifc.lire(chemin), nom, profondeur)
    assert modele.check_all(raise_exception=False) == ""
    assert conversion._controle(modele.rooms) == ""
    assert rendu.aire_entre_niveaux_m2 == pytest.approx(commune, abs=1.0)
    assert rendu.aire_entre_niveaux_m2 - rendu.aire_reliee_entre_niveaux_m2 <= non_reliee_max
    for ligne in rendu.planchers_non_relies:            # ce qui reste se dit, avec sa raison
        assert "le reste est relié" in ligne and "éclats" in ligne

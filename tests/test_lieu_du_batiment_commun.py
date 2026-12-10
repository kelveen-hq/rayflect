"""Le lieu d'une étude dont le bâtiment est un bâtiment commun : sa position passe avant le point de l'adresse.

Mesuré le 09/12/2026 sur l'hôtel de ville de Mérignac : le point de l'adresse est à 100 m du bâtiment, le calage
des voisins (40 m de recherche) échouait, et le bâtiment pouvait devenir son propre masque. Aucun réseau : les
réponses sont rejouées (`adresse_hotel_de_ville_merignac.json`).
"""

import copy
from types import SimpleNamespace

import pytest

pytest.importorskip("shapely")
from rayflect import environnement as env, lieu  # noqa: E402
from rayflect.io import depuis_adresse as da, lecture_batiment_commun as commun  # noqa: E402
from test_depuis_adresse import merignac  # noqa: E402


@pytest.fixture()
def rejoue(monkeypatch):
    enregistre = merignac()
    monkeypatch.setattr(lieu, "_demander", lambda adresse, delai_s: enregistre.geocodage)
    return enregistre


def _releve(enregistre):
    return commun.depuis(da.construire(enregistre, le="2026-12-09"), "batiment.json")


def test_la_position_du_batiment_commun_passe_avant_l_adresse(rejoue):
    releve = _releve(rejoue)
    trouve = lieu.choisir(rejoue.adresse, None, releve)
    assert (trouve.latitude, trouve.longitude) == (releve.latitude, releve.longitude)
    assert trouve.origine == "bâtiment commun" and trouve.commune == "Mérignac" and trouve.departement == "33"
    assert lieu.distance_m((trouve.latitude, trouve.longitude), (44.846177, -0.656229)) > 90.0


def test_des_coordonnees_donnees_passent_encore_avant(rejoue):
    trouve = lieu.choisir(None, (44.0, -0.5), _releve(rejoue))
    assert (trouve.latitude, trouve.longitude, trouve.origine) == (44.0, -0.5, "coordonnées")


def test_une_position_supposee_ne_passe_pas_avant_l_adresse(rejoue):
    bc = da.construire(rejoue, le="2026-12-09")
    bc["lieu"]["position"]["provenance"] = "supposee"
    trouve = lieu.choisir(rejoue.adresse, None, commun.depuis(bc, "batiment.json"))
    assert (trouve.latitude, trouve.longitude, trouve.origine) == (44.846177, -0.656229, "adresse")


def test_sans_batiment_commun_rien_ne_change(rejoue):
    """Une maquette IFC ou DXF : l'adresse passe toujours avant sa position écrite, comme avant."""
    maquette = SimpleNamespace(latitude=44.8452, longitude=-0.6572)
    trouve = lieu.choisir(rejoue.adresse, None, maquette)
    assert (trouve.latitude, trouve.longitude, trouve.origine) == (44.846177, -0.656229, "adresse")
    seule = lieu.choisir(None, None, maquette)
    assert seule.origine == "maquette" and "lieu non confirmé" in seule.remarques[0]


def test_le_batiment_etudie_n_est_jamais_son_propre_masque(rejoue):
    releve = _releve(rejoue)
    trouve = lieu.choisir(rejoue.adresse, None, releve)
    emprise = releve.niveaux[0].emprise_m
    tous, _manques = env.lire(rejoue.bdtopo, trouve.latitude, trouve.longitude)
    calage = env.caler(emprise, tous)
    assert calage.sur and calage.decalage_m == (0.0, 0.0)          # le bâtiment est là où le bâtiment commun le dit
    assert calage.recouvrement > 0.95
    _gardes, bilan = env.filtrer(tous, emprise)
    assert bilan["lui_meme"] == 1
    # Depuis le point de l'adresse, le calage échoue : le contour du bâtiment, à 100 m, est alors écarté par sa forme.
    loin, _ = env.lire(rejoue.bdtopo, 44.846177, -0.656229)
    assert not env.caler(emprise, loin).sur
    restants, doubles = env.sans_son_double(emprise, loin)
    assert doubles == [calage.batiment] and len(restants) == len(loin) - 1


def test_une_rue_de_maisons_identiques_ne_perd_qu_un_masque():
    carre = [(0.0, 0.0), (8.0, 0.0), (8.0, 10.0), (0.0, 10.0)]
    rue = [env.Voisin(f"maison_{k}", tuple((x + 100.0 + 9.0 * k, y) for x, y in carre), 7.0) for k in range(5)]
    restants, doubles = env.sans_son_double(carre, rue)
    assert len(doubles) == 1 and len(restants) == 4
    autre = [env.Voisin("long", ((0, 0), (30, 0), (30, 4), (0, 4)), 7.0)]
    assert env.sans_son_double(carre, copy.deepcopy(autre)) == (autre, [])

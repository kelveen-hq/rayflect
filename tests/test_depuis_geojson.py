"""Un bâtiment depuis une emprise GeoJSON (ticket 18). Aucun essai ne sort sur le réseau.

Les emprises viennent de la réponse enregistrée de la BD TOPO autour de l'hôtel de ville de Mérignac
(`adresse_hotel_de_ville_merignac.json`, déjà rejouée par `test_depuis_adresse.py`) : la BD TOPO rend du GeoJSON en
WGS 84, longitude puis latitude. Les autres cas sont fictifs et écrits ici.
"""

import copy
import json
import math
import urllib.error

import pytest

pytest.importorskip("shapely")
from rayflect import cli  # noqa: E402
from rayflect.io import (  # noqa: E402
    confiance, depuis_adresse as da, depuis_geojson as dg, lecture_batiment_commun as commun,
)
from test_depuis_adresse import ENREGISTRE, _carre, merignac  # noqa: E402

RETENU = "BATIMENT0000000256056466"      # le bâtiment que le relevé par adresse retient à Mérignac (RNB 55K46P63QW8S)
LE = "2026-12-10"


def _bdtopo() -> dict:
    return copy.deepcopy(json.loads(ENREGISTRE.read_text(encoding="utf-8"))["bdtopo"])


def _emprise(proprietes=None) -> dict:
    """Le contour du bâtiment retenu à Mérignac, seul, avec des attributs à la façon d'OpenStreetMap."""
    element = next(f for f in _bdtopo()["features"] if f["properties"]["cleabs"] == RETENU)
    return {"type": "Feature", "geometry": element["geometry"],
            "properties": {"height": "11.9", "building:levels": "3", "start_date": "2017"} if proprietes is None
            else proprietes}


def _adresse_sans_part_lue() -> dict:
    """Le relevé par adresse de Mérignac, sans la part vitrée du DPE de la BDNB (ticket 9) : un fichier ne la porte
    pas, le relevé le plus proche du fichier est celui dont la part vitrée est supposée de même."""
    reponses = merignac()
    for ligne in (reponses.bdnb or []) + (reponses.dpe or []):
        ligne.pop("pourcentage_surface_baie_vitree_exterieur", None)
        ligne.pop("type_batiment_dpe", None)
    return da.construire(reponses, le=LE)


def _provenances(bc) -> dict:
    return {chemin: (champ["valeur"], champ["provenance"]) for chemin, champ in confiance._valeurs(bc)}


# ── Le même bâtiment commun que par l'adresse ──────────────────────────────────

def test_un_polygone_avec_hauteur_et_niveaux_donne_le_meme_batiment_commun_que_l_adresse():
    """« Le même » : chaque valeur du bâtiment commun est égale, au bit près (contour, aire, repère, position,
    hauteur, niveaux, année et période, chaque façade avec son trait, son azimut, sa longueur, son vitrage), et les 2
    se relisent en un même relevé. Ce qui diffère par nature, et seulement cela :
      - la provenance des valeurs lues : « autre_source » (le fichier), au lieu de « bd_topo » ou « bdnb » ;
      - ce que seule une base dit : l'altitude du sol (BD TOPO), le vitrage d'un DPE (BDNB), l'adresse, la commune,
        le pays et les identifiants ; le recoupement de l'année par le DPE (les désaccords) ; la part vitrée et le type
        de logement d'un DPE (ticket 9), retirés ici de la réponse de la BDNB ;
      - la mitoyenneté : supposée (un fichier d'un seul bâtiment ne dit pas ses voisins), déduite par adresse ; sa
        valeur est la même ici, aucun mur n'étant mitoyen ;
      - l'identifiant, le nom, la source de la géométrie, ce qui est à demander, les détails."""
    adresse = _adresse_sans_part_lue()
    fichier = dg.construire(_emprise(), "emprise.geojson", le=LE)
    par_adresse, par_fichier = _provenances(adresse), _provenances(fichier)
    seulement_par_adresse = {"lieu.altitude_m", "enveloppe.vitrage"}
    assert set(par_adresse) - set(par_fichier) == seulement_par_adresse and set(par_fichier) <= set(par_adresse)
    for chemin, (valeur, provenance) in par_fichier.items():
        assert valeur == par_adresse[chemin][0], chemin
        attendue = {"bd_topo": "autre_source", "bdnb": "autre_source"}.get(par_adresse[chemin][1], par_adresse[chemin][1])
        if chemin == "longueur_mitoyenne_m" or chemin.endswith(".mitoyenne"):
            attendue = "supposee"
        assert provenance == attendue, chemin
    # Hors des valeurs : les mêmes clés de premier niveau et les mêmes façades, la même empreinte du format.
    assert set(adresse) - set(fichier) == {"desaccords"} and set(fichier) <= set(adresse)
    assert [f["segment_m"] for f in fichier["facades"]] == [f["segment_m"] for f in adresse["facades"]]
    assert [f["secteur"] for f in fichier["facades"]] == [f["secteur"] for f in adresse["facades"]]
    assert (fichier["repere"], fichier["ecrit_par"]) == (adresse["repere"], adresse["ecrit_par"])
    assert set(adresse["lieu"]) - set(fichier["lieu"]) == {"adresse", "commune", "pays", "identifiants", "altitude_m"}
    # Le même relevé pour l'étude.
    a, f = commun.depuis(adresse, "a.json"), commun.depuis(fichier, "f.json")
    assert [(n.plancher_m, n.plafond_m, n.emprise_m) for n in f.niveaux] == [(n.plancher_m, n.plafond_m, n.emprise_m)
                                                                             for n in a.niveaux]
    assert [(b.centre_m, b.aire_m2, b.azimut_deg) for b in f.baies] == [(b.centre_m, b.aire_m2, b.azimut_deg)
                                                                        for b in a.baies]
    assert (f.latitude, f.longitude) == (a.latitude, a.longitude)


def test_un_fichier_de_plusieurs_batiments_dit_ses_murs_mitoyens_comme_la_carte_de_l_adresse():
    """Toute la carte de la BD TOPO enregistrée, le bâtiment désigné par --batiment : la mitoyenneté est déduite des
    autres entités, comme par adresse, et vaut la même chose."""
    carte = _bdtopo()
    for element in carte["features"]:
        if element["properties"]["cleabs"] == RETENU:
            element["properties"]["nombre_d_etages"] = 3            # par adresse, la BDNB le dit
            element["properties"]["annee_construction"] = 2017      # de même
    with pytest.raises(dg.EmpriseNonLue, match="porte 44 bâtiments : en désigner un par --batiment") as refus:
        dg.construire(carte, "carte.geojson")
    assert f"Identifiants, du plus grand au plus petit : {RETENU} (1390 m²), " in str(refus.value)
    adresse = _adresse_sans_part_lue()
    for designe in (RETENU, "55K46P63QW8S"):
        fichier = dg.construire(carte, "carte.geojson", batiment=designe, le=LE)
        par_adresse, par_fichier = _provenances(adresse), _provenances(fichier)
        for chemin, (valeur, provenance) in par_fichier.items():
            assert valeur == par_adresse[chemin][0], chemin
            assert provenance == {"bd_topo": "autre_source", "bdnb": "autre_source"}.get(par_adresse[chemin][1],
                                                                                          par_adresse[chemin][1]), chemin
        # Les noms de la BD TOPO sont lus, ses identifiants gardés, son altitude du sol aussi.
        assert fichier["lieu"]["identifiants"] == {"cleabs_bdtopo": RETENU, "rnb_id": "55K46P63QW8S"}
        assert fichier["lieu"]["altitude_m"]["valeur"] == adresse["lieu"]["altitude_m"]["valeur"]
        assert any("43 autres ne servent qu'à dire les murs mitoyens" in m for m in fichier["manques"])
    with pytest.raises(dg.EmpriseNonLue, match="INCONNU n'est pas dans carte.geojson"):
        dg.construire(carte, "carte.geojson", batiment="INCONNU")


def test_un_mur_colle_a_une_autre_entite_du_fichier_est_mitoyen():
    deux = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "id": "a", "geometry": {"type": "Polygon", "coordinates": _carre(-5, -5, 10)},
         "properties": {"hauteur": 6.0, "nombre_d_etages": 2}},
        {"type": "Feature", "id": "b", "geometry": {"type": "Polygon", "coordinates": _carre(5, -5, 10)},
         "properties": {"hauteur": 9.0}}]}
    bc = dg.construire(deux, "deux.geojson", batiment="0", le=LE)        # le rang suffit
    par_secteur = {f["secteur"]: f for f in bc["facades"]}
    assert par_secteur["E"]["mitoyenne"] == {"valeur": True, "provenance": "deduite",
                                             "detail": "un bâtiment du fichier deux.geojson longe 10.0 m sur 10.0 m"}
    assert "vitrage_m2" not in par_secteur["E"]
    assert bc["longueur_mitoyenne_m"]["valeur"] == pytest.approx(10.0, abs=0.2)
    assert len(commun.depuis(bc, "essai.json").mitoyens_m) == 1


# ── Le vitrage d'un logement sans part lue : 1/6 de la surface habitable ───────

def _rectangle(x0, y0, lx, ly):
    """Un rectangle de `lx` m (est-ouest) sur `ly` m (nord-sud), coin sud-ouest à (x0, y0) m, en degrés."""
    ky = 111_194.9
    kx = ky * math.cos(math.radians(44.0))
    coins = [(x0, y0), (x0 + lx, y0), (x0 + lx, y0 + ly), (x0, y0 + ly), (x0, y0)]
    return {"type": "Polygon", "coordinates": [[[-0.5 + x / kx, 44.0 + y / ky] for x, y in coins]]}


def _maison(lx, ly, niveaux, voisins=()):
    entites = [{"type": "Feature", "id": "m", "geometry": _rectangle(0, 0, lx, ly),
                "properties": {"height": 3.0 * niveaux, "building:levels": niveaux, "building": "house"}}]
    entites += [{"type": "Feature", "id": f"v{i}", "geometry": _rectangle(*v), "properties": {"height": 6.0}}
                for i, v in enumerate(voisins)]
    return {"type": "FeatureCollection", "features": entites}


def _vitrage(bc) -> float:
    return sum(f["vitrage_m2"]["valeur"] for f in bc["facades"] if "vitrage_m2" in f)


def test_une_maison_mitoyenne_garde_le_vitrage_de_sa_surface_habitable():
    """6 × 10 m, R+1 : 60 × 2 × 0,55 = 66 m² habitables, 11 m² de baies, isolée ou mitoyenne de ses 2 longs côtés
    (le 20/12/2026, avec 0,8 : 16 m² ; avant : 0,14 de chaque façade libre, 26,9 m² isolée et 10,1 m² mitoyenne)."""
    isolee = dg.construire(_maison(6, 10, 2), "m.geojson", batiment="m", le=LE)
    mitoyenne = dg.construire(_maison(6, 10, 2, voisins=[(-6, 0, 6, 10), (6, 0, 6, 10)]), "m.geojson",
                              batiment="m", le=LE)
    assert sorted(f["secteur"] for f in mitoyenne["facades"] if f["mitoyenne"]["valeur"]) == ["E", "O"]
    assert _vitrage(isolee) == pytest.approx(11.0, abs=0.02) and _vitrage(mitoyenne) == pytest.approx(11.0, abs=0.02)
    # La même aire de baies, sur moins de façade : 11 / 192 = 0,057 isolée, 11 / 72 = 0,153 mitoyenne.
    assert any(m.startswith("part vitrée : 0.057 supposée") for m in isolee["manques"])
    assert any(m.startswith("part vitrée : 0.153 supposée") for m in mitoyenne["manques"])


def test_le_plafond_d_un_tiers_de_la_facade_joue_et_se_dit():
    """20 × 20 m, R+2, mitoyenne de 3 côtés : 20 × 20 × 3 × 0,50 = 600 m² habitables, 100 m² de baies pour 180 m² de
    façade libre (0,556) : la part est plafonnée à 1/3, 60 m²."""
    voisins = [(-20, 0, 20, 20), (20, 0, 20, 20), (0, 20, 20, 20)]
    bc = dg.construire(_maison(20, 20, 3, voisins=voisins), "m.geojson", batiment="m", le=LE)
    assert [f["secteur"] for f in bc["facades"] if "vitrage_m2" in f] == ["S"]
    assert _vitrage(bc) == pytest.approx(60.0, abs=0.02)
    plafond = [m for m in bc["manques"] if m.startswith("part vitrée : plafonnée à 1/3")]
    assert len(plafond) == 1 and "la règle du 1/6 donnait 0.556, soit 100.0 m² de baies ramenés à 60.0 m²" in plafond[0]
    # Sans façade libre, pas de vitrage, et c'est dit.
    voisins.append((0, -20, 20, 20))
    enclose = dg.construire(_maison(20, 20, 3, voisins=voisins), "m.geojson", batiment="m", le=LE)
    assert _vitrage(enclose) == 0
    assert any(m.startswith("part vitrée : aucune façade libre pour une maison") for m in enclose["manques"])


@pytest.mark.parametrize("building, niveaux, coefficient", [
    ("house", 1, 0.80), ("house", 2, 0.55), ("house", 3, 0.50), ("house", 4, 0.50),
    ("apartments", 4, 0.55), ("apartments", 5, 0.60)])
def test_le_vitrage_d_un_logement_isole_suit_sa_classe_de_niveaux(building, niveaux, coefficient):
    """10 × 10 m isolé, 3 m par niveau : baies = 100 × niveaux × coefficient / 6, sans plafond (au plus 50 m² de baies
    pour 600 m² de façade)."""
    bc = dg.construire(_maison(10, 10, niveaux) if building == "house" else {"type": "FeatureCollection", "features": [
        {"type": "Feature", "id": "m", "geometry": _rectangle(0, 0, 10, 10),
         "properties": {"height": 3.0 * niveaux, "building:levels": niveaux, "building": building}}]},
        "m.geojson", batiment="m", le=LE)
    assert _vitrage(bc) == pytest.approx(100.0 * niveaux * coefficient / 6, abs=0.02)
    dit = next(m for m in bc["manques"] if m.startswith("part vitrée : ") and "supposée sur chaque" in m)
    assert f"× {niveaux} niveau(x) × {coefficient:g} [S : médiane" in dit
    assert not any("plafonnée" in m for m in bc["manques"])


# ── Les attributs ──────────────────────────────────────────────────────────────

def test_les_attributs_portent_leur_provenance_et_leur_nom():
    bc = dg.construire(_emprise({"HEIGHT": 12, "building:levels": 4, "start_date": "1965-05",
                                 "building": "apartments"}), "osm.geojson", le=LE)
    assert bc["hauteur_m"] == {"valeur": 12.0, "provenance": "autre_source",
                               "detail": "attribut HEIGHT, fichier osm.geojson, entité 0"}
    assert bc["nombre_de_niveaux"]["detail"].startswith("attribut building:levels")
    # Des appartements : la part vitrée supposée d'un logement collectif, 1/6 de la surface habitable estimée (1390 m²
    # × 4 × 0,55 = 3058 m², 510 m² de baies) sur 1956 m² de façade libre : 0,261. Avec l'ancien 0,8 (741 m²), elle
    # était plafonnée à 1/3, le bâtiment étant profond ; elle ne l'est plus.
    vitrage = next(f for f in bc["facades"] if "vitrage_m2" in f)["vitrage_m2"]
    assert vitrage["provenance"] == "supposee"
    assert "part vitrée de 0.261 supposée pour un logement collectif (building « apartments »)" in vitrage["detail"]
    assert "(emprise × 4 × 0.55 [S])" in vitrage["detail"] and "plafonnée" not in vitrage["detail"]
    assert not any(m.startswith("part vitrée : plafonnée à 1/3") for m in bc["manques"])
    assert bc["enveloppe"]["periode"]["valeur"] == "1949_1974"
    assert bc["usage"] == {"valeur": "logement", "provenance": "autre_source", "confirmee": False,
                           "detail": "attribut building « apartments », fichier osm.geojson, entité 0"}
    # Un attribut lu compte comme une valeur donnée, pas lue dans une base ; la note passe à l'étude.
    rangs = confiance.completude(bc)
    assert rangs["lue"] == [] and rangs["donnee"] == ["emprise", "hauteur", "niveaux", "année de construction", "usage"]
    assert rangs["supposee"] == ["vitrage", "mitoyenneté"]
    assert commun.depuis(bc, "osm.json").confiance == confiance.note(bc)
    assert "5 données (emprise, hauteur, niveaux, année de construction, usage)" in da.phrase_de_completude(bc)


def test_ce_qui_manque_se_demande_avec_les_noms_a_ajouter():
    bc = dg.construire(_emprise({"building": "yes"}), "nu.geojson", le=LE)
    assert "hauteur_m" not in bc and "enveloppe" not in bc and "usage" not in bc
    manques = "\n".join(bc["manques"])
    assert "hauteur : le fichier nu.geojson ne la dit pas ; à mesurer, ou l'ajouter au fichier (attribut hauteur ou height)" \
        in manques
    assert "année de construction : le fichier nu.geojson ne la dit pas ; la période est à donner, ou l'ajouter au " \
        "fichier (attribut date_d_apparition ou start_date ou annee_construction)" in manques
    assert "usage : le fichier nu.geojson dit « yes »" in manques
    assert "nombre de niveaux : le fichier nu.geojson ne le dit pas ; 1 supposé" in manques
    assert bc["nombre_de_niveaux"]["provenance"] == "supposee"
    # Avec la seule hauteur, les niveaux en sont tirés, supposés et demandés, comme par adresse.
    haut = dg.construire(_emprise({"height": "9 m"}), "haut.geojson", le=LE)
    assert (haut["nombre_de_niveaux"]["valeur"], haut["nombre_de_niveaux"]["provenance"]) == (3, "supposee")
    assert any(m.startswith("nombre de niveaux : le fichier haut.geojson ne le dit pas ; 3 supposé(s)")
               for m in haut["manques"])
    assert confiance.note(bc)["note"] < confiance.note(haut)["note"] < confiance.note(
        dg.construire(_emprise(), "emprise.geojson", le=LE))["note"]


def test_un_attribut_illisible_est_dit_et_2_attributs_qui_se_contredisent_font_baisser_la_note():
    illisible = dg.construire(_emprise({"height": "haut", "building:levels": "3;4"}), "e.geojson", le=LE)
    assert "hauteur_m" not in illisible
    assert "attribut height « haut » : illisible, non repris" in illisible["manques"]
    assert "attribut building:levels « 3;4 » : illisible, non repris" in illisible["manques"]
    d_accord = dg.construire(_emprise({"hauteur": 11.9, "height": "11.9", "nombre_d_etages": 3}), "e.geojson", le=LE)
    contre = dg.construire(_emprise({"hauteur": 11.9, "height": "15", "nombre_d_etages": 3}), "e.geojson", le=LE)
    assert "desaccords" not in d_accord
    assert contre["desaccords"] == ["hauteur : attribut hauteur 11.9, attribut height 15.0 ; l'attribut hauteur est pris"]
    assert contre["hauteur_m"]["valeur"] == 11.9
    assert confiance.note(contre)["note"] < confiance.note(d_accord)["note"]


# ── Les géométries et les coordonnées ──────────────────────────────────────────

def test_une_cour_et_des_morceaux_sont_dits_comme_par_adresse():
    ky = 111_194.9
    kx = ky * math.cos(math.radians(44.0))
    exterieur = _carre(-10, -10, 20)[0]
    cour = [[-0.5 + x / kx, 44.0 + y / ky] for x, y in [(-3, -3), (-3, 3), (3, 3), (3, -3), (-3, -3)]]
    bc = dg.construire({"type": "Polygon", "coordinates": [exterieur, cour]}, "cour.geojson", le=LE)
    assert bc["aire_emprise_m2"]["valeur"] == pytest.approx(400, rel=0.01)       # la cour est dans l'emprise, et c'est dit
    assert any(m.startswith("le contour du fichier cour.geojson a 1 cour(s) intérieure(s)") for m in bc["manques"])
    morceaux = dg.construire({"type": "MultiPolygon", "coordinates": [_carre(-10, -10, 20), _carre(30, 0, 5)]},
                             "morceaux.geojson", le=LE)
    assert morceaux["aire_emprise_m2"]["valeur"] == pytest.approx(400, rel=0.01)
    assert "le contour du fichier morceaux.geojson a 2 morceaux : seul le plus grand est repris" in morceaux["manques"]
    seul = dg.construire({"type": "MultiPolygon", "coordinates": [_carre(-10, -10, 20)]}, "seul.geojson", le=LE)
    assert not any("morceaux" in m for m in seul["manques"])


def test_des_coordonnees_qui_ne_sont_pas_des_degres_sont_refusees():
    lambert = {"type": "Polygon", "coordinates": [[[417000, 6420000], [417020, 6420000], [417020, 6420020],
                                                   [417000, 6420000]]]}
    with pytest.raises(dg.EmpriseNonLue, match="n'est pas en degrés .* Lambert 93"):
        dg.construire(lambert, "l93.geojson")
    ancien = {**_emprise(), "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:EPSG::2154"}}}
    with pytest.raises(dg.EmpriseNonLue, match="annonce le système de coordonnées .*EPSG::2154.* WGS 84"):
        dg.construire(ancien, "ancien.geojson")
    wgs84 = {**_emprise(), "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}}}
    assert dg.construire(wgs84, "wgs84.geojson", le=LE)["hauteur_m"]["valeur"] == 11.9
    with pytest.raises(dg.EmpriseNonLue, match="aucun polygone"):
        dg.construire({"type": "Feature", "geometry": {"type": "Point", "coordinates": [-0.65, 44.84]}}, "p.geojson")
    with pytest.raises(dg.EmpriseNonLue, match="n'est pas un GeoJSON de polygones"):
        dg.construire({"schema": "batiment_commun"}, "b.json")
    with pytest.raises(dg.EmpriseNonLue, match="de 0 à 0,95"):
        dg.construire(_emprise(), "e.geojson", part_vitree=1.2)


# ── La commande ────────────────────────────────────────────────────────────────

def test_la_commande_lit_le_fichier_sans_reseau(monkeypatch, tmp_path, capsys):
    def aucun_reseau(*_a, **_k):
        raise urllib.error.URLError("aucun appel réseau attendu")

    monkeypatch.setattr(da, "_obtenir", aucun_reseau)
    monkeypatch.setattr("urllib.request.urlopen", aucun_reseau)
    entree = tmp_path / "emprise.geojson"
    entree.write_text(json.dumps(_emprise()), encoding="utf-8")
    sortie = tmp_path / "batiment.json"
    assert cli.main(["releve", str(entree), "--sortie", str(sortie), "--part-vitree", "0.3"]) == 0
    texte = capsys.readouterr().out
    lignes = texte.split("\n")
    assert lignes[1].startswith("CONFIANCE : ") and lignes[2].startswith("COMPLÉTUDE : 0 valeurs clés sur 8 lues")
    lu = texte.split("DÉDUIT [D]")[0]
    assert "hauteur_m = 11.9 (attribut height, fichier emprise.geojson, entité 0) [fichier]" in lu
    assert "DONNÉES (lues le " in texte and "aucun service n'a été interrogé" in texte
    assert "Licence Ouverte" not in texte and chr(0x2014) not in texte
    assert "maquette = \"batiment.json\"" in texte
    relu = commun.lire(sortie)
    assert len(relu.niveaux) == 3 and relu.confiance is not None
    # Un GeoJSON nommé .json se reconnaît ; un bâtiment commun, non.
    autre = tmp_path / "emprise.json"
    autre.write_text(json.dumps(_emprise()), encoding="utf-8")
    assert dg.est_un_geojson(autre) and not dg.est_un_geojson(sortie)
    assert cli.main(["releve", str(autre), "--sortie", str(autre)]) == 1
    assert "écraserait emprise.json" in capsys.readouterr().err


def test_la_commande_refuse_un_fichier_de_plusieurs_batiments_en_disant_comment_choisir(tmp_path, capsys):
    entree = tmp_path / "carte.geojson"
    entree.write_text(json.dumps(_bdtopo()), encoding="utf-8")
    assert cli.main(["releve", str(entree), "--sortie", str(tmp_path / "b.json")]) == 1
    erreur = capsys.readouterr().err
    assert erreur.startswith("BÂTIMENT NON RECONSTRUIT : carte.geojson porte 44 bâtiments")
    assert "--batiment <identifiant ou rang" in erreur and "..." in erreur
    assert cli.main(["releve", str(entree), "--batiment", RETENU, "--sortie", str(tmp_path / "b.json")]) == 0

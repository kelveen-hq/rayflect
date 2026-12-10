"""Un bâtiment depuis une adresse. Aucun essai ne sort sur le réseau : les réponses sont rejouées.

`adresse_hotel_de_ville_merignac.json` : les réponses du géocodeur de l'IGN, du RNB, de la BD TOPO et de la BDNB
pour le numéro de l'hôtel de ville de Mérignac, demandées le 09/12/2026 et réduites aux champs lus. Un bâtiment
public ; aucune donnée personnelle. Les autres cas sont fictifs et écrits ici.
"""

import json
import math
import urllib.error
from pathlib import Path

import pytest

pytest.importorskip("shapely")
from rayflect import cli  # noqa: E402
from rayflect.io import depuis_adresse as da, lecture_batiment_commun as commun  # noqa: E402

ENREGISTRE = Path(__file__).with_name("adresse_hotel_de_ville_merignac.json")


def merignac() -> da.Reponses:
    brut = json.loads(ENREGISTRE.read_text(encoding="utf-8"))
    return da.Reponses(brut["adresse"], brut["geocodage"], brut["rnb"], brut["bdtopo"], brut["bdnb"])


def _carre(x0, y0, cote, lat0=44.0, lon0=-0.5):
    """Un carré de `cote` m dont le coin sud-ouest est à (x0, y0) m du point (lat0, lon0), en degrés."""
    ky = 111_194.9
    kx = ky * math.cos(math.radians(lat0))
    coins = [(x0, y0), (x0 + cote, y0), (x0 + cote, y0 + cote), (x0, y0 + cote), (x0, y0)]
    return [[[lon0 + x / kx, lat0 + y / ky] for x, y in coins]]


def fictif(type_="housenumber", score=0.9, rnb=None) -> da.Reponses:
    """Une adresse fictive au milieu d'un bâtiment de 10 m sur 10, collé à l'est à un autre de même taille."""
    geocodage = {"features": [{"geometry": {"type": "Point", "coordinates": [-0.5, 44.0]},
                               "properties": {"label": "1 rue d'Essai 33000 Essai", "score": score, "type": type_,
                                              "id": "00000_0000_00001", "city": "Essai", "postcode": "33000"}}]}
    bdtopo = {"features": [
        {"id": "a", "geometry": {"type": "Polygon", "coordinates": _carre(-5, -5, 10)},
         "properties": {"cleabs": "BATIMENT_A", "hauteur": 6.0, "nombre_d_etages": 2, "usage_1": "Résidentiel",
                        "date_d_apparition": "1965-01-01Z", "altitude_minimale_sol": 20.0}},
        {"id": "b", "geometry": {"type": "Polygon", "coordinates": _carre(5, -5, 10)},
         "properties": {"cleabs": "BATIMENT_B", "hauteur": 9.0, "nombre_d_etages": 3}},
    ]}
    return da.Reponses("1 rue d'Essai, Essai", geocodage, rnb, bdtopo, None)


# ── L'adresse enregistrée ──────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def batiment():
    return da.construire(merignac(), le="2026-12-09")


def test_le_plus_grand_des_batiments_de_l_adresse_est_retenu_et_les_autres_sont_dits(batiment):
    assert batiment["lieu"]["identifiants"]["rnb_id"] == "55K46P63QW8S"
    assert batiment["lieu"]["identifiants"]["cleabs_bdtopo"] == "BATIMENT0000000256056466"
    manques = " ".join(batiment["manques"])
    assert "le plus grand des 8 bâtiments" in manques
    assert "7 autre(s) bâtiment(s)" in manques and "X6CXS19SX8ZD" in manques and "--batiment" in manques


def test_chaque_valeur_dit_sa_source(batiment):
    assert batiment["hauteur_m"]["provenance"] == "bd_topo" and batiment["hauteur_m"]["valeur"] == pytest.approx(11.9)
    # La BD TOPO ne dit pas les étages de ce bâtiment : ceux du groupe de la BDNB sont pris, et c'est dit.
    assert (batiment["nombre_de_niveaux"]["valeur"], batiment["nombre_de_niveaux"]["provenance"]) == (3, "bdnb")
    assert "groupe" in batiment["nombre_de_niveaux"]["detail"]
    assert batiment["emprise_m"]["provenance"] == "bd_topo"
    assert batiment["enveloppe"]["annee_construction"]["provenance"] == "bdnb"
    assert batiment["enveloppe"]["periode"] == {"valeur": "2013_2020", "provenance": "deduite", "detail": "de l'année 2017"}
    assert batiment["aire_emprise_m2"]["valeur"] == pytest.approx(1390, abs=5)
    assert "usage" not in batiment                         # « Indifférencié » et « Tertiaire & Autres » : à demander
    assert any(m.startswith("usage : ") for m in batiment["manques"])


def test_la_part_vitree_est_supposee_et_dite_comme_telle(batiment):
    libres = [f for f in batiment["facades"] if not f["mitoyenne"]["valeur"]]
    assert libres and all(f["vitrage_m2"]["provenance"] == "supposee" for f in libres)
    for f in libres:
        assert f["vitrage_m2"]["valeur"] == pytest.approx(0.2 * f["longueur_m"]["valeur"] * 11.9, rel=1e-3)
    assert any("part vitrée : 0.2 supposée" in m for m in batiment["manques"])
    # Le champ de la BDNB, de définition non lue, est rapporté sans être repris.
    assert any("pourcentage_surface_baie_vitree_exterieur" in m and "pas reprise" in m for m in batiment["manques"])


def test_le_batiment_commun_est_lu_comme_une_etude_le_lira(batiment):
    releve = commun.depuis(batiment, "batiment.json")
    assert len(releve.niveaux) == 3
    assert releve.niveaux[-1].plafond_m == pytest.approx(11.9)
    assert releve.niveaux[0].aire_emprise_m2 == pytest.approx(batiment["aire_emprise_m2"]["valeur"], abs=0.5)
    assert releve.latitude == pytest.approx(44.8452, abs=1e-3) and releve.longitude == pytest.approx(-0.6572, abs=1e-3)
    vitrage = sum(f["vitrage_m2"]["valeur"] for f in batiment["facades"] if "vitrage_m2" in f)
    assert sum(b.aire_m2 for b in releve.baies) == pytest.approx(vitrage, rel=0.02)
    assert any("supposé" in m for m in releve.manques)


def test_l_azimut_de_chaque_facade_regarde_vers_le_dehors(batiment):
    from shapely.geometry import Point, Polygon

    forme = Polygon(batiment["emprise_m"]["valeur"])
    for f in batiment["facades"]:
        (ax, ay), (bx, by) = f["segment_m"]
        azimut = math.radians(f["azimut_deg"]["valeur"])
        dehors = Point((ax + bx) / 2 + math.sin(azimut), (ay + by) / 2 + math.cos(azimut))
        assert not forme.contains(dehors), f["id"]
        assert f["secteur"] == commun.secteur(f["azimut_deg"]["valeur"])


def test_un_autre_batiment_de_l_adresse_se_choisit_par_son_identifiant():
    choisi = da.construire(merignac(), batiment="X6CXS19SX8ZD", le="2026-12-09")
    assert choisi["hauteur_m"]["valeur"] == pytest.approx(4.9)
    assert choisi["nombre_de_niveaux"] == {"valeur": 1, "provenance": "bd_topo",
                                           "detail": "champ nombre_d_etages, BD TOPO, objet BATIMENT0000000256065163"}
    with pytest.raises(da.AdresseNonReconstruite, match="n'est pas sur la carte"):
        da.construire(merignac(), batiment="INCONNU", le="2026-12-09")


def test_une_part_vitree_donnee_remplace_la_supposee():
    donne = da.construire(merignac(), part_vitree=0.3, le="2026-12-09")
    libres = [f for f in donne["facades"] if "vitrage_m2" in f]
    assert all(f["vitrage_m2"]["provenance"] == "saisie" for f in libres)
    assert libres[0]["vitrage_m2"]["valeur"] == pytest.approx(0.3 * libres[0]["longueur_m"]["valeur"] * 11.9, rel=1e-3)
    assert not any(m.startswith("part vitrée") for m in donne["manques"])
    with pytest.raises(da.AdresseNonReconstruite, match="de 0 à 0,95"):
        da.construire(merignac(), part_vitree=1.2)


def test_le_compte_rendu_separe_lu_deduit_suppose_et_cite_les_licences(batiment):
    texte = da.compte_rendu(batiment)
    for titre in ("LU [S]", "DÉDUIT [D]", "SUPPOSÉ [H]", "À DEMANDER", "DONNÉES"):
        assert titre in texte
    assert texte.count("Licence Ouverte 2.0") == 4
    lu = texte.split("DÉDUIT")[0]
    assert "hauteur_m = 11.9" in lu and "[BD TOPO]" in lu and "[BDNB]" in lu
    assert "vitrage_m2" in texte.split("SUPPOSÉ [H]")[1].split("À DEMANDER")[0]
    assert chr(0x2014) not in texte


# ── Les cas fictifs ────────────────────────────────────────────────────────────

def test_un_mur_colle_a_un_voisin_est_mitoyen_et_sans_vitrage():
    bc = da.construire(fictif(), le="2026-12-09")
    assert bc["lieu"]["identifiants"]["cleabs_bdtopo"] == "BATIMENT_A"
    assert any("qui contient le point" in m for m in bc["manques"])
    par_secteur = {f["secteur"]: f for f in bc["facades"]}
    assert set(par_secteur) == {"N", "E", "S", "O"}
    assert par_secteur["E"]["mitoyenne"]["valeur"] is True and "vitrage_m2" not in par_secteur["E"]
    assert all(par_secteur[s]["mitoyenne"]["valeur"] is False for s in "NSO")
    assert bc["longueur_mitoyenne_m"]["valeur"] == pytest.approx(10.0, abs=0.2)
    assert bc["usage"]["valeur"] == "logement" and bc["usage"]["provenance"] == "bd_topo"
    assert bc["enveloppe"]["periode"]["valeur"] == "1949_1974"
    releve = commun.depuis(bc, "essai.json")
    assert len(releve.mitoyens_m) == 1 and len(releve.niveaux) == 2


def test_sans_numero_ou_mal_reconnue_l_adresse_est_refusee():
    with pytest.raises(da.AdresseNonReconstruite, match="à la rue seulement"):
        da.construire(fictif(type_="street"))
    with pytest.raises(da.AdresseNonReconstruite, match="ressemblance 30 %"):
        da.construire(fictif(score=0.3))
    with pytest.raises(da.AdresseNonReconstruite, match="non reconnue"):
        da.construire(da.Reponses("nulle part", {"features": []}))


def test_sans_batiment_proche_il_faut_le_designer():
    loin = fictif()
    for element in loin.bdtopo["features"]:
        element["geometry"]["coordinates"] = _carre(100, 100, 10) if element["id"] == "a" else _carre(110, 100, 10)
    with pytest.raises(da.AdresseNonReconstruite, match="aucun bâtiment de la BD TOPO à moins de 25 m"):
        da.construire(loin)


def test_un_service_muet_est_dit(monkeypatch):
    def geocodeur_en_panne(url, delai_s, rafraichir=False):
        raise urllib.error.URLError("timed out")

    monkeypatch.setattr(da, "_obtenir", geocodeur_en_panne)
    with pytest.raises(da.AdresseNonReconstruite, match="géocodeur de l'IGN ne répond pas \\(délai dépassé\\)"):
        da.interroger("1 rue d'Essai, Essai")

    enregistre = merignac()

    def sans_rnb_ni_bdnb(url, delai_s, rafraichir=False):
        if url.startswith(da.RNB):
            raise urllib.error.HTTPError(url, 503, "indisponible", {}, None)
        if url.startswith(da.BDNB):
            raise urllib.error.URLError("timed out")
        return enregistre.geocodage if "geocodage" in url else enregistre.bdtopo

    monkeypatch.setattr(da, "_obtenir", sans_rnb_ni_bdnb)
    reponses = da.interroger(enregistre.adresse)
    assert reponses.pannes == ["RNB : réponse HTTP 503 ; le bâtiment est cherché autour du point de l'adresse",
                               "BDNB : délai dépassé ; période et niveaux viennent de la seule BD TOPO"]
    bc = da.construire(reponses, le="2026-12-09")
    # Sans le RNB, le bâtiment le plus proche du point de l'adresse est pris, et ses pannes sont dans les manques.
    assert bc["lieu"]["identifiants"]["cleabs_bdtopo"] == "BATIMENT0000000256065163"
    assert bc["manques"][:2] == reponses.pannes


def test_seules_l_adresse_sa_cle_et_des_coordonnees_sortent(monkeypatch):
    demandes = []
    enregistre = merignac()

    def noter(url, delai_s, rafraichir=False):
        demandes.append(url)
        if "geocodage" in url:
            return enregistre.geocodage
        if url.startswith(da.RNB):
            return enregistre.rnb
        if url.startswith(da.BDNB):
            return enregistre.bdnb
        return enregistre.bdtopo

    monkeypatch.setattr(da, "_obtenir", noter)
    da.interroger(enregistre.adresse)
    assert len(demandes) == 4
    assert "cle_interop_ban=33281_1870_00060" in demandes[1]
    assert "cle_interop_adr=eq.33281_1870_00060" in demandes[2]
    assert "BBOX=" in demandes[3]


def test_la_commande_ecrit_le_batiment_commun(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(da, "interroger", lambda adresse, delai_s=30.0, rafraichir=False: merignac())
    sortie = tmp_path / "batiment.json"
    assert cli.main(["releve", "--adresse", "60 avenue du Maréchal de Lattre de Tassigny, 33700 Mérignac",
                     "--sortie", str(sortie)]) == 0
    texte = capsys.readouterr().out
    assert "LU [S]" in texte and "maquette = \"batiment.json\"" in texte
    assert "son lieu est la position du bâtiment (44.8452" in texte
    assert commun.lire(sortie).niveaux
    assert cli.main(["releve"]) == 1


def test_un_contour_en_l_garde_ses_baies_tournees_vers_le_dehors():
    """L'angle rentrant d'un L : le lecteur les retournait vers l'intérieur avant le 09/12/2026."""
    from shapely.geometry import Point, Polygon

    en_l = fictif()
    ky = 111_194.9
    kx = ky * math.cos(math.radians(44.0))
    coins = [(-5, -5), (25, -5), (25, 0), (0, 0), (0, 25), (-5, 25), (-5, -5)]
    en_l.bdtopo["features"] = [{"id": "l", "geometry": {"type": "Polygon", "coordinates": [
        [[-0.5 + x / kx, 44.0 + y / ky] for x, y in coins]]}, "properties": {"cleabs": "BATIMENT_L", "hauteur": 3.0}}]
    bc = da.construire(en_l, le="2026-12-09")
    releve = commun.depuis(bc, "essai.json")
    forme = Polygon(bc["emprise_m"]["valeur"])
    assert len({b.mur for b in releve.baies}) == 6
    for baie in releve.baies:
        x, y, _z = baie.centre_m
        assert not forme.contains(Point(x + 0.5 * baie.normale_xy[0], y + 0.5 * baie.normale_xy[1])), baie.mur
    assert not any("annoncée vers" in m for m in releve.manques)


def test_le_compte_rendu_dit_la_part_des_valeurs_cles_lues():
    bc = da.construire(merignac(), le="2026-12-09")
    phrase = ("4 valeurs clés sur 8 lues dans une base, 2 déduites de valeurs lues (position, mitoyenneté), "
              "2 supposées ou absentes (usage, vitrage)")
    assert da.phrase_de_completude(bc) == phrase
    assert f"COMPLÉTUDE : {phrase}" in da.compte_rendu(bc).split("\n")
    donne = da.construire(fictif(), part_vitree=0.3, le="2026-12-09")
    assert da.completude(donne) == {"lue": ["emprise", "hauteur", "niveaux", "année de construction", "usage"],
                                    "donnee": ["vitrage"], "deduite": ["position", "mitoyenneté"], "supposee": []}

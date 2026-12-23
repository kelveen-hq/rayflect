"""Un bâtiment depuis une adresse. Aucun essai ne sort sur le réseau : les réponses sont rejouées.

`adresse_hotel_de_ville_merignac.json` : les réponses du géocodeur de l'IGN, du RNB, de la BD TOPO et de la BDNB
pour le numéro de l'hôtel de ville de Mérignac, demandées le 09/12/2026 et réduites aux champs lus, et le DPE
représentatif des logements de son groupe dans la BDNB, demandé le 10/12/2026 (ses champs `type_batiment_dpe` et
`pourcentage_surface_baie_vitree_exterieur`, « immeuble » et 0,18454..., ajoutés le même jour pour le ticket 9, lus
dans la même API). Un bâtiment public ; aucune donnée personnelle. Les autres cas sont fictifs et écrits ici.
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
    return da.Reponses(brut["adresse"], brut["geocodage"], brut["rnb"], brut["bdtopo"], brut["bdnb"], dpe=brut["bdnb_dpe"])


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


def test_la_part_vitree_du_dpe_est_lue_et_sa_reserve_dite(batiment):
    """Ticket 9 : la part vitrée du DPE représentatif du groupe (0,18454, un immeuble) remplace les 0,2 supposés."""
    libres = [f for f in batiment["facades"] if not f["mitoyenne"]["valeur"]]
    assert libres and all(f["vitrage_m2"]["provenance"] == "bdnb" for f in libres)
    for f in libres:
        assert f["vitrage_m2"]["valeur"] == pytest.approx(0.18454 * f["longueur_m"]["valeur"] * 11.9, rel=1e-3)
        assert "DPE représentatif des logements du groupe bdnb-bg-MWR1-S7KY-8JEU" in f["vitrage_m2"]["detail"]
        assert "baies / (murs extérieurs + baies + portes)" in f["vitrage_m2"]["detail"]
    dite = [m for m in batiment["manques"] if m.startswith("part vitrée : 0.185 lue dans le DPE")]
    assert len(dite) == 1 and "pas forcément de ce bâtiment : à confirmer" in dite[0]
    assert not any("supposée" in m for m in batiment["manques"] if m.startswith("part vitrée"))


def test_le_batiment_commun_est_lu_comme_une_etude_le_lira(batiment):
    releve = commun.depuis(batiment, "batiment.json")
    assert len(releve.niveaux) == 3
    assert releve.niveaux[-1].plafond_m == pytest.approx(11.9)
    assert releve.niveaux[0].aire_emprise_m2 == pytest.approx(batiment["aire_emprise_m2"]["valeur"], abs=0.5)
    assert releve.latitude == pytest.approx(44.8452, abs=1e-3) and releve.longitude == pytest.approx(-0.6572, abs=1e-3)
    vitrage = sum(f["vitrage_m2"]["valeur"] for f in batiment["facades"] if "vitrage_m2" in f)
    assert sum(b.aire_m2 for b in releve.baies) == pytest.approx(vitrage, rel=0.02)
    # La part vitrée lue reste à confirmer, et le lecteur le redit (avant le ticket 9 : « supposé »).
    assert any(m.startswith("part vitrée : 0.185 lue") and "à confirmer" in m for m in releve.manques)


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
    assert "vitrage_m2" in lu and "vitrage_m2" not in texte.split("SUPPOSÉ [H]")[1].split("À DEMANDER")[0]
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
        if url.startswith(da.BDNB_DPE):
            return enregistre.dpe
        return enregistre.bdtopo

    monkeypatch.setattr(da, "_obtenir", noter)
    reponses = da.interroger(enregistre.adresse)
    assert len(demandes) == 5
    assert "cle_interop_ban=33281_1870_00060" in demandes[1]
    assert "cle_interop_adr=eq.33281_1870_00060" in demandes[2]
    assert demandes[3].startswith(da.BDNB_DPE) and "batiment_groupe_id=eq.bdnb-bg-MWR1-S7KY-8JEU" in demandes[3]
    assert "BBOX=" in demandes[4]
    assert reponses.dpe == enregistre.dpe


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
    phrase = ("5 valeurs clés sur 8 lues dans une base, 2 déduites de valeurs lues (position, mitoyenneté), "
              "1 supposées ou absentes (usage)")
    assert da.phrase_de_completude(bc) == phrase
    assert f"COMPLÉTUDE : {phrase}" in da.compte_rendu(bc).split("\n")
    donne = da.construire(fictif(), part_vitree=0.3, le="2026-12-09")
    assert da.completude(donne) == {"lue": ["emprise", "hauteur", "niveaux", "année de construction", "usage"],
                                    "donnee": ["vitrage"], "deduite": ["position", "mitoyenneté"], "supposee": []}


# ── Ticket 8 : la période de construction, recoupée par le DPE ──────────────────

def avec_bdnb(annee_bdnb=None, date_bd_topo=None, dpe=None) -> da.Reponses:
    """Le cas fictif, avec une réponse simulée de la BDNB (son groupe et son DPE représentatif des logements)."""
    reponses = fictif()
    proprietes = reponses.bdtopo["features"][0]["properties"]
    proprietes.pop("date_d_apparition")
    if date_bd_topo:
        proprietes["date_d_apparition"] = date_bd_topo
    reponses.bdnb = [{"batiment_groupe_id": "bdnb-bg-ESSA-IESS-AIES", "annee_construction": annee_bdnb}]
    reponses.dpe = [{"batiment_groupe_id": "bdnb-bg-ESSA-IESS-AIES", **(dpe or {})}]
    return reponses


def test_les_3_desaccords_du_banc_sont_reconnus():
    """Les 3 immeubles du banc des consommations mesurées dont l'année contredit le DPE (LISEZMOI, 10/12/2026)."""
    assert da.periodes_du_dpe("1948-1974") == ("1948-1974", ["avant_1948", "1949_1974"])
    assert da.periode(2009) not in da.periodes_du_dpe("1948-1974", 1972)[1]          # LVTH
    assert da.periode(1900) not in da.periodes_du_dpe(None, 1971)[1]                 # C79T
    assert da.periode(1916) not in da.periodes_du_dpe("1978-1982")[1]                # KZ2J
    assert da.periodes_du_dpe("avant 1948")[1] == ["avant_1948"]
    assert da.periodes_du_dpe("après 2021")[1] == ["2021_et_apres"]
    assert da.periodes_du_dpe("inconnue") == ("inconnue", [])


def test_une_annee_que_le_dpe_contredit_est_a_demander_et_dite_en_desaccord():
    bc = da.construire(avec_bdnb(annee_bdnb=2009, dpe={"periode_construction_dpe": "1948-1974"}), le="2026-12-10")
    assert bc["enveloppe"]["annee_construction"] == {
        "valeur": 2009, "provenance": "bdnb", "detail": bc["enveloppe"]["annee_construction"]["detail"]}
    a_demander = [m for m in bc["manques"] if m.startswith("PÉRIODE DE CONSTRUCTION À CONFIRMER")]
    assert len(a_demander) == 1
    assert "2009 pour la BDNB (période 2006_2012)" in a_demander[0] and "dit 1948-1974" in a_demander[0]
    assert "periode = " in a_demander[0]
    assert len(bc["desaccords"]) == 1 and bc["desaccords"][0].startswith("année de construction : 2009 pour la BDNB")
    texte = da.compte_rendu(bc)
    assert "PÉRIODE DE CONSTRUCTION À CONFIRMER" in texte.split("À DEMANDER")[1].split("DÉSACCORDS")[0]
    assert "dit 1948-1974, soit avant_1948 ou 1949_1974" in texte.split("DÉSACCORDS ENTRE SOURCES")[1]
    # L'année de la BD TOPO est recoupée de même.
    bd = da.construire(avec_bdnb(date_bd_topo="1965-01-01Z", dpe={"annee_construction_dpe": 2010}), le="2026-12-10")
    assert any("1965 pour la BD TOPO (période 1949_1974)" in m and "dit 2010" in m for m in bd["manques"])


def test_un_dpe_d_accord_ou_muet_ne_dit_rien_de_plus():
    d_accord = da.construire(avec_bdnb(annee_bdnb=2009, dpe={"periode_construction_dpe": "2006-2012"}), le="2026-12-10")
    muet = da.construire(avec_bdnb(annee_bdnb=2009), le="2026-12-10")
    for bc in (d_accord, muet):
        assert "desaccords" not in bc and not any("PÉRIODE" in m for m in bc["manques"])
    seul = da.construire(avec_bdnb(dpe={"periode_construction_dpe": "1978-1982"}), le="2026-12-10")
    assert any(m.startswith("année de construction : le DPE") and "1978-1982" in m for m in seul["manques"])


def test_a_merignac_le_dpe_contredit_l_annee_de_la_bdnb():
    """Mesuré le 10/12/2026 : 2017 pour le groupe de la BDNB, période 1948-1974 pour son DPE."""
    bc = da.construire(merignac(), le="2026-12-10")
    assert any(m.startswith("PÉRIODE DE CONSTRUCTION À CONFIRMER : 2017 pour la BDNB (période 2013_2020)")
               and "1948-1974" in m for m in bc["manques"])


# ── Ticket 17 : la note de confiance ────────────────────────────────────────────

def _pauvre() -> da.Reponses:
    """Le cas fictif sans RNB ni BDNB, et une BD TOPO qui ne dit que les contours."""
    reponses = fictif()
    for element in reponses.bdtopo["features"]:
        element["properties"] = {"cleabs": element["properties"]["cleabs"]}
    return reponses


def test_un_releve_complet_et_un_releve_pauvre_ont_des_notes_nettement_ecartees():
    complet = da.construire(fictif(), part_vitree=0.3, le="2026-12-10")
    pauvre = da.construire(_pauvre(), le="2026-12-10")
    n_complet, n_pauvre = da.note_de_confiance(complet), da.note_de_confiance(pauvre)
    # Poids sur le chauffage ou la surchauffe : 99 et 15 (99 et 16 avant le plancher bas du 19/12/2026 ; 99 et 18 sur
    # le chauffage seul ; 98 et 30 avec les 6 poids supposés d'avant la mesure).
    assert (n_complet["note"], n_pauvre["note"]) == (99, 15)
    # La raison dit en clair ce qui fait perdre des points, le plus lourd d'abord.
    assert n_pauvre["raison"].startswith("perd 25 points : usage (valeur supposée ou absente) ; "
                                         "23 points : année de construction (valeur supposée ou absente) ; "
                                         "18 points : hauteur (valeur supposée ou absente)")
    assert "sur le chauffage ou la surchauffe" in n_pauvre["raison"]
    for nom in ("hauteur", "niveaux", "usage", "vitrage"):
        assert f"{nom} (valeur supposée ou absente)" in n_pauvre["raison"]
    assert "année de construction" not in n_complet["raison"].split(". Pondérée")[0]
    assert "mesuré [D : verification/poids_des_hypotheses.py" in n_complet["raison"] and "[H]" not in n_complet["raison"]
    # La note est en tête du compte rendu, avant la complétude.
    lignes = da.compte_rendu(pauvre).split("\n")
    assert lignes[1] == f"CONFIANCE : {n_pauvre['note']}/100 ; {n_pauvre['raison']}"
    assert lignes[2].startswith("COMPLÉTUDE : ")
    assert chr(0x2014) not in da.compte_rendu(complet)


def test_deux_sources_qui_se_contredisent_font_baisser_la_note():
    d_accord = da.construire(avec_bdnb(annee_bdnb=2009, dpe={"periode_construction_dpe": "2006-2012"}), le="2026-12-10")
    contredit = da.construire(avec_bdnb(annee_bdnb=2009, dpe={"periode_construction_dpe": "1948-1974"}), le="2026-12-10")
    n_accord, n_contre = da.note_de_confiance(d_accord), da.note_de_confiance(contredit)
    assert n_accord["note"] - n_contre["note"] >= 20
    assert "année de construction (valeur contredite par 2 sources)" in n_contre["raison"]
    annee = next(v for v in n_contre["valeurs"] if v["nom"] == "année de construction")
    assert annee["contredite"] is True and annee["credit"] == 0 and annee["poids_source"].startswith("[D")
    # Mérignac : 74 sans le DPE, 51 avec lui (78 et 53 avant les poids remesurés le 19/12/2026) ; 74 et 49 avant le
    # ticket 9, la part vitrée supposée (85 et 56 sur le chauffage seul). Sans le DPE, la part vitrée vient du champ
    # du groupe de la BDNB, de même valeur.
    sans_dpe = merignac()
    sans_dpe.dpe = None
    assert da.note_de_confiance(da.construire(sans_dpe, le="2026-12-10"))["note"] == 74
    assert da.note_de_confiance(da.construire(merignac(), le="2026-12-10"))["note"] == 51


def test_la_note_passe_au_releve_que_l_etude_ecrit_dans_ses_resultats(batiment):
    from rayflect import resultats

    releve = commun.depuis(batiment, "batiment.json")
    assert releve.confiance == da.note_de_confiance(batiment)
    schema = resultats.lire_le_schema()
    trouvees = []
    resultats._controler(releve.confiance, schema["properties"]["confiance_du_releve"], schema, "c", trouvees)
    assert trouvees == []
    # Un autre bâtiment commun (pas relevé par adresse) n'a pas de note : ses valeurs clés peuvent être ailleurs.
    autre = json.loads(json.dumps(batiment))
    autre["ecrit_par"]["outil"] = "autre"
    assert commun.depuis(autre, "autre.json").confiance is None


# ── Ticket 9 : la part vitrée, lue dans le DPE ou supposée selon le type ────────

def _avec_part(part=None, type_dpe=None, sur_le_groupe=None) -> da.Reponses:
    """Le cas fictif (un logement de 10 × 10 m, mitoyen à l'est), avec un DPE qui dit (ou non) sa part vitrée."""
    dpe = {"periode_construction_dpe": "1948-1974"}
    if part is not None:
        dpe["pourcentage_surface_baie_vitree_exterieur"] = part
    if type_dpe:
        dpe["type_batiment_dpe"] = type_dpe
    reponses = avec_bdnb(date_bd_topo="1965-01-01Z", dpe=dpe)
    if sur_le_groupe is not None:
        reponses.bdnb[0]["pourcentage_surface_baie_vitree_exterieur"] = sur_le_groupe
    return reponses


def test_une_part_vitree_lue_compte_comme_lue_dans_la_note():
    suppose = da.construire(_avec_part(), le="2026-12-10")
    lue = da.construire(_avec_part(0.25), le="2026-12-10")
    libres = [f for f in lue["facades"] if "vitrage_m2" in f]
    assert all(f["vitrage_m2"]["provenance"] == "bdnb" for f in libres)
    assert libres[0]["vitrage_m2"]["valeur"] == pytest.approx(0.25 * 10.0 * 6.0, rel=1e-3)
    assert "vitrage" in da.completude(lue)["lue"] and "vitrage" in da.completude(suppose)["supposee"]
    # 94 le vitrage supposé, 99 lu (la position et la mitoyenneté restent déduites).
    assert (da.note_de_confiance(suppose)["note"], da.note_de_confiance(lue)["note"]) == (94, 99)
    # Une part donnée l'emporte sur celle du DPE.
    donne = da.construire(_avec_part(0.25), part_vitree=0.4, le="2026-12-10")
    assert {f["vitrage_m2"]["provenance"] for f in donne["facades"] if "vitrage_m2" in f} == {"saisie"}


@pytest.mark.parametrize("part", [0.0, 0.013, 0.955, "0,2", None])
def test_une_part_vitree_absente_nulle_ou_hors_bornes_n_est_pas_lue_et_c_est_dit(part):
    bc = da.construire(_avec_part(part), le="2026-12-10")
    assert {f["vitrage_m2"]["provenance"] for f in bc["facades"] if "vitrage_m2" in f} == {"supposee"}
    dits = [m for m in bc["manques"] if m.startswith("part vitrée : ")]
    if isinstance(part, float):
        assert any(f"= {part:.3f}, hors des bornes plausibles 0.05 à 0.6 [H] : non reprise" in m for m in dits)
    else:
        assert "part vitrée : le DPE du groupe de la BDNB ne la dit pas" in dits
    assert any("supposée sur chaque façade libre" in m and "à donner (--part-vitree)" in m for m in dits)


def test_le_champ_du_groupe_sert_quand_le_dpe_ne_dit_pas_la_part():
    bc = da.construire(_avec_part(sur_le_groupe=0.3), le="2026-12-10")
    libre = next(f for f in bc["facades"] if "vitrage_m2" in f)
    assert libre["vitrage_m2"]["provenance"] == "bdnb" and "groupe bdnb-bg-ESSA-IESS-AIES" in libre["vitrage_m2"]["detail"]


def _vitrage_total(bc) -> float:
    return sum(f["vitrage_m2"]["valeur"] for f in bc["facades"] if "vitrage_m2" in f)


def test_sans_part_lue_un_logement_recoit_le_sixieme_de_sa_surface_habitable():
    """Le cas fictif : 10 × 10 m, 2 niveaux, 6 m de haut, mitoyen à l'est. Surface habitable estimée 100 × 2 × 0,55 =
    110 m² (logement collectif de 1 à 4 niveaux, comme une maison à 2 niveaux), baies 110 / 6 = 18,3 m² sur 3 façades
    libres de 60 m² : une part de 0,102 sur chacune, 6,11 m² (avant le 20/12/2026, × 0,8 : 26,7 m²)."""
    # Le type du DPE du groupe : un immeuble est un logement collectif.
    collectif = da.construire(_avec_part(type_dpe="immeuble"), le="2026-12-10")
    libres = [f for f in collectif["facades"] if "vitrage_m2" in f]
    assert len(libres) == 3 and {f["vitrage_m2"]["provenance"] for f in libres} == {"supposee"}
    assert libres[0]["vitrage_m2"]["valeur"] == pytest.approx(110 / 6 / 180 * 60, abs=0.01)
    assert _vitrage_total(collectif) == pytest.approx(110 / 6, abs=0.02)
    detail = libres[0]["vitrage_m2"]["detail"]
    assert ("baies 1/6 [S : RT2012, art. 20] de 110.0 m² habitables (emprise × 2 × 0.55 [S]), 18.3 m² sur 180.0 m² de "
            "façades libres, fois 10.0 m fois 6 m de haut") in detail and len(detail) < 300
    dit = [m for m in collectif["manques"] if m.startswith("part vitrée : 0.102 supposée sur chaque façade libre, "
                                                           "pour un logement collectif")]
    assert len(dit) == 1 and "à donner (--part-vitree)" in dit[0]
    assert "[S : arrêté du 26 octobre 2010 (RT2012), article 20, lu le 20/12/2026" in dit[0]
    assert ("surface habitable estimée à 110.0 m² = emprise 100.0 m² × 2 niveau(x) × 0.55 [S : médiane de 73 immeubles "
            "de 1 à 4 niveaux, BDNB 20/12/2026, script part_vitree_bdnb.py] ; à donner") in dit[0]
    assert not any("plafonnée" in m for m in collectif["manques"])
    # Le nombre de logements du bâtiment (BD TOPO) passe avant le type du DPE de son groupe ; une maison à 2 niveaux a
    # le même coefficient, 0,55, mais le sien.
    maison = _avec_part(type_dpe="immeuble")
    maison.bdtopo["features"][0]["properties"]["nombre_de_logements"] = 1
    bc = da.construire(maison, le="2026-12-10")
    assert _vitrage_total(bc) == pytest.approx(_vitrage_total(collectif))
    assert any("pour une maison (1 logement(s) pour le bâtiment)" in m and "144 maisons à 2 niveaux" in m
               for m in bc["manques"])


@pytest.mark.parametrize("type_, niveaux, coefficient, effectif", [
    ("maison", 1, 0.80, "109 maisons à 1 niveau"), ("maison", 2, 0.55, "144 maisons à 2 niveaux"),
    ("maison", 3, 0.50, "84 maisons à 3 niveaux et plus"), ("maison", 7, 0.50, "84 maisons à 3 niveaux et plus"),
    ("logement collectif", 1, 0.55, "73 immeubles de 1 à 4 niveaux"),
    ("logement collectif", 4, 0.55, "73 immeubles de 1 à 4 niveaux"),
    ("logement collectif", 5, 0.60, "31 immeubles de 5 niveaux et plus"),
    ("logement collectif", 12, 0.60, "31 immeubles de 5 niveaux et plus")])
def test_le_coefficient_habitable_sur_emprise_suit_le_type_et_les_niveaux(type_, niveaux, coefficient, effectif):
    """Une classe de niveaux, un coefficient mesuré [S] (`verification/part_vitree_bdnb.py`, partie 4), et sa source."""
    valeur, marque, source = da.habitable_sur_emprise(type_, niveaux)
    assert (valeur, marque) == (coefficient, "S") and effectif in source and "20/12/2026" in source
    part, detail, dits = da.part_vitree_du_logement("essai", 100.0, niveaux, 10_000.0, type_)
    assert part == pytest.approx(100.0 * niveaux * coefficient / 6 / 10_000.0)
    assert f"(emprise × {niveaux} × {coefficient:g} [S])" in detail
    assert f"× {niveaux} niveau(x) × {coefficient:g} [S : médiane" in dits[0] and effectif in dits[0]


def test_hors_logement_la_part_lue_la_part_donnee_et_le_tertiaire_ne_changent_pas():
    # Ni DPE ni nombre de logements (le tertiaire, ou un type inconnu) : 0,2 [H] de chaque façade, comme avant.
    tertiaire = da.construire(fictif(), le="2026-12-10")
    libre = next(f for f in tertiaire["facades"] if "vitrage_m2" in f)
    assert "part vitrée de 0.2 supposée [H]" in libre["vitrage_m2"]["detail"]
    assert libre["vitrage_m2"]["valeur"] == pytest.approx(0.2 * 10.0 * 6.0)
    # Une part lue dans le DPE d'une maison s'applique telle quelle, sans la surface habitable.
    lue = _avec_part(0.25, type_dpe="maison")
    bc = da.construire(lue, le="2026-12-10")
    assert [f["vitrage_m2"]["valeur"] for f in bc["facades"] if "vitrage_m2" in f] == [pytest.approx(0.25 * 60.0)] * 3
    assert not any("surface habitable" in m for m in bc["manques"])
    # Une part donnée aussi, même pour une maison.
    donne = da.construire(_avec_part(type_dpe="maison"), part_vitree=0.3, le="2026-12-10")
    assert [f["vitrage_m2"]["valeur"] for f in donne["facades"] if "vitrage_m2" in f] == [pytest.approx(0.3 * 60.0)] * 3
    assert {f["vitrage_m2"]["provenance"] for f in donne["facades"] if "vitrage_m2" in f} == {"saisie"}

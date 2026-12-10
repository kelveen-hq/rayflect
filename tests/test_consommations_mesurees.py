"""Le banc « calculé contre mesuré » : sa forme, ses provenances, sa méthode ; sans EnergyPlus.

Le calcul lui-même se joue par `python verification/consommations_mesurees.py` (une heure environ). Ces essais gardent
ce qui doit tenir quoi qu'il rende : un banc assez grand, sans donnée personnelle, sous licence dite, dont chaque fiche
se lit par Rayflect, et un jugement qui applique le critère écrit dans le LISEZMOI avant le premier calcul.
"""

import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "verification"))

import consommations_mesurees as C  # noqa: E402

from rayflect import energie, etude  # noqa: E402

BANC = C.lire_banc()
CLES_INTERDITES = ("adresse", "proprietaire", "propriétaire", "siren", "siret", "identifiant_dpe", "numero_dpe", "geom",
                   "contour", "parcelle", "nom_")
ORIGINES = ("[S]", "[D]", "[H]", "[C]", "[défaut]")


def _cles(x):
    if isinstance(x, dict):
        for cle, valeur in x.items():
            yield cle
            yield from _cles(valeur)
    elif isinstance(x, list):
        for valeur in x:
            yield from _cles(valeur)


def test_le_banc_a_au_moins_10_batiments_dans_ses_2_classes():
    batiments = BANC["batiments"]
    assert len(batiments) >= 10
    assert len({b["id"] for b in batiments}) == len(batiments)
    for classe in ("logement", "bureau"):
        assert 1 <= sum(b["classe"] == classe for b in batiments) <= 15, classe
    assert all(b["id"].startswith("bdnb-bg-") for b in batiments)


def test_le_banc_dit_sa_licence_et_reste_un_extrait():
    assert "Licence Ouverte v2.0" in BANC["licence"]
    assert "CC BY 4.0" in BANC["meteo"]
    assert "BDNB" in BANC["attribution"] and "SDES" in BANC["attribution"] and "ADEME" in BANC["attribution"]
    assert (C.FICHIER_BANC.stat().st_size) < 40_000


def test_le_banc_ne_porte_aucune_donnee_personnelle():
    for cle in _cles(BANC["batiments"]):
        assert not any(m in cle.lower() for m in CLES_INTERDITES), cle
    for b in BANC["batiments"]:
        for valeur in b["point"]:
            assert abs(valeur * 20 - round(valeur * 20)) < 1e-9, (b["id"], b["point"])


def test_chaque_cle_d_un_batiment_dit_son_origine():
    dites = " ".join(BANC["provenances"])
    for b in BANC["batiments"]:
        for cle in b:
            assert cle in dites, cle
    assert all(any(o in texte for o in ORIGINES) for texte in BANC["provenances"].values())


@pytest.mark.parametrize("b", BANC["batiments"], ids=[b["id"] for b in BANC["batiments"]])
def test_chaque_fiche_se_lit_par_rayflect_sans_vitrage_sur_un_mur_mitoyen(b, tmp_path):
    texte, provenances = C.fiche(b)
    (tmp_path / "etude.toml").write_text(texte, encoding="utf-8")
    lue = etude.lire(tmp_path / "etude.toml")
    assert lue.climat == b["compteur"]["annee"]
    releve = etude.relever(lue)
    assert len(releve.niveaux) == b["niveaux"]
    assert not {baie.secteur for baie in releve.baies} & set(b["pave"]["mitoyennes"])
    assert set(b["pave"]["mitoyennes"]) <= set(b["pave"]["secteurs"])
    assert math.isclose(b["pave"]["longueur_m"] * b["pave"]["largeur_m"], b["emprise_m2"], rel_tol=0.01)
    assert all(any(o in ligne for o in ORIGINES) for ligne in provenances[:-1])


def _logement(eau_chaude_au_gaz=True):
    return {"id": "x", "classe": "logement", "commune_nom": "c", "annee_construction": 1970, "logements": 20,
            "compteur": {"annee": 2020, "kwh": 200_000.0}, "eau_chaude_au_gaz": eau_chaude_au_gaz,
            "dpe": {"surface_habitable_m2": 1_400.0, "generateur": "chaudiere gaz standard"},
            "niveaux": 4, "pave": {"longueur_m": 25.0, "largeur_m": 16.0}}


def test_la_part_chauffage_d_une_chaufferie_retire_l_eau_chaude_au_m2_habitable():
    h = C.part_chauffage(_logement())
    assert h["central"] == pytest.approx(200_000 - 25 * 1_400)
    assert h["bas"] == pytest.approx(200_000 - 40 * 1_400)
    assert h["haut"] == pytest.approx(200_000 - 15 * 1_400)
    h = C.part_chauffage(_logement(eau_chaude_au_gaz=False))
    assert h["bas"] == h["central"] == h["haut"] == 200_000


def test_la_part_chauffage_d_un_bureau_borne_l_unite_des_factures_et_l_eau_chaude():
    b = {"classe": "bureau", "compteur": {"annee": 2022, "kwh": 50_000.0, "surface_m2": 500.0}, "eau_chaude_au_gaz": True}
    h = C.part_chauffage(b)
    assert h["central"] == pytest.approx((1.055 * 50_000 - 3 * 500) / 500)
    assert h["bas"] == pytest.approx((1.00 * 50_000 - 8 * 500) / 500)
    assert h["haut"] == pytest.approx(1.11 * 50_000 / 500)


def test_le_calcule_est_le_gaz_achete_par_rayflect_en_pcs():
    b = _logement()
    e = C.gaz_calcule(b, 100_000.0)
    assert e == pytest.approx(100_000 / energie.SYSTEMES_DE_CHAUFFAGE["gaz_ancien"][1] * energie.PCS_SUR_PCI_DU_GAZ)
    ligne = C.comparer(b, 100_000.0)
    assert ligne["rapport"] == pytest.approx(e / 165_000)


def _ligne(classe, r, fourchette=False):
    return {"classe": classe, "rapport": r, "dans_le_critere": 2 / 3 <= r <= 1.5, "dans_la_fourchette": fourchette}


def test_le_jugement_applique_le_critere_ecrit_avant_le_calcul():
    lignes = [_ligne("logement", 1.0)] * 6 + [_ligne("bureau", 0.4)] * 5
    v = C.juger(lignes)
    assert v["ensemble"]["n"] == 11 and v["ensemble"]["jugee"]
    assert v["ensemble"]["mediane"] == pytest.approx(1.0) and v["ensemble"]["C1"]
    assert v["ensemble"]["part_dans_le_critere"] == pytest.approx(6 / 11) and v["ensemble"]["C2"]
    assert not v["logement"]["jugee"] and not v["bureau"]["C1"]
    # Une médiane juste par compensation ne suffit pas : C2 demande la moitié des bâtiments à ×1,5.
    v = C.juger([_ligne("bureau", 0.4)] * 5 + [_ligne("bureau", 1.0)] + [_ligne("bureau", 2.6)] * 5)
    assert v["ensemble"]["C1"] and not v["ensemble"]["C2"] and not v["ensemble"]["tient"]
    assert v["ensemble"]["part_entre_x05_et_x2"] == pytest.approx(1 / 11)


# Les variantes (verification/consommations_mesurees_variantes.py) : le plan écrit dans la partie 7 du LISEZMOI.

import consommations_mesurees_variantes as V  # noqa: E402

SOUS_BANC = V.sous_banc(BANC["batiments"])


def test_le_sous_banc_suit_sa_regle_5_logements_5_bureaux_des_2_periodes():
    assert len(SOUS_BANC) == 10
    for classe in ("logement", "bureau"):
        dans = [b for b in SOUS_BANC if b["classe"] == classe]
        assert len(dans) == 5
        assert sorted(sum(V.recent(b) == g for b in dans) for g in (False, True)) == [2, 3]
    # les plus petits planchers de chaque groupe : aucun bâtiment laissé de côté n'est plus petit qu'un bâtiment choisi
    for classe, est_recent in V.GROUPES:
        choisis = [b for b in SOUS_BANC if b["classe"] == classe and V.recent(b) == est_recent]
        restes = [b for b in BANC["batiments"] if b["classe"] == classe and V.recent(b) == est_recent and b not in choisis]
        assert max(C.plancher_calcule(b) for b in choisis) <= min(C.plancher_calcule(b) for b in restes)


@pytest.mark.parametrize("variante", V.VARIANTES_JOUEES)
def test_chaque_variante_passe_par_des_cles_d_etude_que_rayflect_lit(variante, tmp_path):
    for b in SOUS_BANC:
        texte, dits = V.fiche(b, variante)
        chemin = tmp_path / f"{b['id']}.toml"
        chemin.write_text(texte, encoding="utf-8")
        e = etude.lire(chemin)
        tables, _ = V.reglages(b, variante)
        for cle, valeur in tables.get("usage_regle", {}).items():
            assert e.reglages_d_usage[cle] == pytest.approx(valeur)
        for cle, valeur in tables.get("parois", {}).items():
            assert getattr(e.parois, cle) == pytest.approx(valeur)
        assert dits[-1].startswith(variante if variante not in V.ENSEMBLES else "")
        if "g" in V.lettres_de(variante):
            assert e.ponts_thermiques is not None
            assert e.ponts_thermiques.logements == (b["logements"] if b["classe"] == "logement" else None)
        else:
            assert e.ponts_thermiques is None


def test_le_n50_de_c_redonne_la_permeabilite_de_rayflect_a_periode_egale():
    """La traduction Q4Pa vers n50 de la variante c, appliquée à la période du bâtiment lui-même, rend le débit de fuite
    par m² de paroi exposée que Rayflect pose par défaut (rayflect.hypotheses)."""
    from rayflect import hypotheses

    b = next(b for b in SOUS_BANC if b["annee_construction"] < 1948)        # avant 1948 garde sa propre période
    n50, _ = V.n50_de_la_periode_precedente(b)
    p = b["pave"]
    murs = sum((p["longueur_m"] if k % 2 == 0 else p["largeur_m"]) * b["hauteur_m"]
               for k, s in enumerate(p["secteurs"]) if s not in p["mitoyennes"])
    toit = p["longueur_m"] * p["largeur_m"]
    par_m2 = hypotheses.COEFFICIENT_DE_PROTECTION_E * n50 * toit * b["hauteur_m"] / 3600.0 / (murs + toit)
    assert par_m2 == pytest.approx(hypotheses.debit_de_fuite_m3_s_par_m2(hypotheses.Q4PA_PAR_PERIODE["avant_1948"]),
                                   rel=1e-3)


def test_e_divise_le_gaz_des_chaufferies_par_les_rendements_lus_de_la_3cl():
    logement = next(b for b in SOUS_BANC if b["classe"] == "logement" and V.recent(b))
    ancien = next(b for b in SOUS_BANC if b["classe"] == "logement" and not V.recent(b))
    bureau = next(b for b in SOUS_BANC if b["classe"] == "bureau")
    assert V.facteur_e(logement) == pytest.approx(0.95 * 0.90 * 0.95)
    assert V.facteur_e(ancien) == pytest.approx(0.95 * 0.85 * 0.90)
    assert V.facteur_e(bureau) == 1.0
    assert V.gaz(logement, 10000.0, "e") == pytest.approx(C.gaz_calcule(logement, 10000.0) / V.facteur_e(logement))
    assert V.gaz(logement, 10000.0, "b") == pytest.approx(C.gaz_calcule(logement, 10000.0))

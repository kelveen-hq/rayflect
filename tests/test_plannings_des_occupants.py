"""Les plannings des occupants faits d'une seule façon : la plage horaire et le fichier de 8 760 heures, communs aux
ouvrants assidus (rayflect.aeration) et aux appareils (rayflect.appareils), dans rayflect.horloge. Aucun calcul n'est
lancé ici."""

import hashlib
from datetime import date

import pytest

pytest.importorskip("honeybee_energy")
from honeybee.model import Model  # noqa: E402
from honeybee.room import Room  # noqa: E402

from rayflect import aeration, appareils, horloge as horloges, hypotheses as hyp  # noqa: E402

BUREAU = hyp.USAGES["bureau"]
LUNDI = date(2022, 9, 12)


@pytest.mark.parametrize("heure, heures, attendu", [
    (10, (8, 18), LUNDI), (18, (8, 18), None), (7, (8, 18), None),
    (23, (22, 6), LUNDI), (3, (22, 6), date(2022, 9, 11)), (12, (22, 6), None),     # la nuit compte au soir
    (0, (0, 24), LUNDI), (23, (0, 24), LUNDI),
    (5, (24, 6), date(2022, 9, 11)), (12, (24, 6), None),
])
def test_une_plage_qui_passe_minuit_compte_au_soir_ou_elle_commence(heure, heures, attendu):
    assert horloges.jour_de_la_plage(LUNDI, heure, heures) == attendu
    # Les ouvrants comptent la même nuit, par son numéro de jour.
    assert aeration.unite(LUNDI, heure, heures) == (None if attendu is None else attendu.toordinal())


def _empreinte(texte: str, fichier) -> str:
    # Fins de ligne ramenées à LF : le fichier s'écrit en CRLF sous Windows et en LF ailleurs, EnergyPlus lit les 2.
    return hashlib.sha256(texte.encode() + fichier.read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:16]


def test_les_plannings_sont_ceux_d_avant_la_mise_en_commun(tmp_path):
    # Empreintes du texte d'EnergyPlus et du fichier, relevées le 09/12/2026 avec les 2 façons d'avant (une dans
    # aeration, une dans appareils) : la mise en commun rend les mêmes octets, donc les mêmes chiffres.
    paris = horloges.de_l_etude("legale", True, None, "33", 1.0, BUREAU, 2022)     # heure d'été et jours fériés
    for nom, ouvrants, attendue in (
            ("nuit", aeration.Ouvrants(heures=(18, 8), aussi_en_occupation=True, assiduite=0.5), "8d78773b7ee5d74a"),
            ("jours", aeration.Ouvrants(assiduite=0.2857), "ee353f9b0b86fdb9")):
        texte, _dit = aeration._planning_assidu(ouvrants, BUREAU, paris, tmp_path / nom)
        assert _empreinte(texte, tmp_path / nom / "ouvrants_assidus.csv") == attendue, nom
    for nom, appareil, attendue in (
            ("four", appareils.Appareil(puissance_w=2000.0, heures=(8, 18)), "e751bc3a16ea4cbe"),
            ("veille", appareils.Appareil(puissance_w=500.0, heures=(22, 6), jours="ouvres", mois=(11, 2)),
             "881fe1f47e4d9dab")):
        modele = Model("m", rooms=[Room.from_box("p", 5, 4, 3)])
        texte = appareils.poser(modele, appareil, {"dossier": tmp_path / nom, "horloge": paris})
        assert _empreinte(texte, tmp_path / nom / "appareil_1.csv") == attendue, nom


def test_le_fichier_est_nomme_sans_son_chemin(tmp_path):
    dossier = tmp_path / "Étude d'été"
    texte = horloges.planning_des_occupants([0, 1] * 4380, dossier, "p_marche", "p_fraction", "marche", fichier="p")
    assert "p_marche, p_fraction, p.csv, 1, 1, 8760, Comma, No, 60;" in texte and "Étude" not in texte
    assert (dossier / "p.csv").read_text(encoding="utf-8").splitlines()[:3] == ["marche", "0", "1"]

"""L'air qui passe d'un niveau à l'autre ([[air_entre_niveaux]], ticket 26, rayflect.air_entre_niveaux) : la
corrélation de Cooper (1989), ses paliers dans EnergyPlus, la lecture de l'étude et ses refus. Sans EnergyPlus."""

import math

import pytest

from rayflect import air_entre_niveaux as an

pytest.importorskip("honeybee_energy")
from rayflect import etude  # noqa: E402


def test_la_correlation_de_cooper_a_la_main():
    # Une ouverture carrée de 1 m, 1 K d'écart : 0,055 × (9,81 × 1 / 293,15 × 1⁵)^½ m³/s.
    attendu = 0.055 * math.sqrt(9.81 / 293.15) * 3600.0
    assert an.debit_d_echange_m3_h(1.0, 1.0) == pytest.approx(attendu)
    assert attendu == pytest.approx(36.2, abs=0.1)


def test_le_debit_suit_la_racine_de_l_ecart_et_la_puissance_5_demis_du_diametre():
    assert an.debit_d_echange_m3_h(4.0, 1.0) == pytest.approx(2 * an.debit_d_echange_m3_h(1.0, 1.0))
    assert an.debit_d_echange_m3_h(1.0, 2.0) == pytest.approx(2 ** 2.5 * an.debit_d_echange_m3_h(1.0, 1.0))


def test_rien_quand_le_dessous_est_plus_froid():
    assert an.debit_d_echange_m3_h(0.0, 1.0) == 0.0
    assert an.debit_d_echange_m3_h(-2.0, 1.0) == 0.0


def test_une_tremie_rectangulaire_prend_son_diametre_hydraulique():
    assert an.diametre_hydraulique(0.57, 1.39) == pytest.approx(4 * 0.57 * 1.39 / (2 * (0.57 + 1.39)))
    assert an.debit_d_echange_m3_h(1.0, 0.57, 1.39) == pytest.approx(
        an.debit_d_echange_m3_h(1.0, an.diametre_hydraulique(0.57, 1.39)))


def test_la_trappe_du_cas_laisse_passer_8_m3_h_a_0_155_k():
    # La trappe des maisons jumelles, 1,39 × 0,57 m [S : spécification §3.4.2] ; l'écart mesuré en chauffe constante.
    assert an.debit_d_echange_m3_h(0.155, 0.57, 1.39) == pytest.approx(8.4, abs=0.1)


def test_les_paliers_suivent_la_correlation_a_11_pour_cent_pres():
    marches = an.paliers(0.57, 1.39)
    assert marches[0][0] == pytest.approx(an.PALIER_MIN_K) and marches[-1][0] < an.PALIER_MAX_K
    assert all(debit > 0 for _e, debit in marches)
    for ecart in (0.03, 0.155, 0.5, 1.0, 2.7, 8.0):
        en_marches = sum(d for seuil, d in marches if ecart >= seuil)
        assert en_marches == pytest.approx(an.debit_d_echange_m3_h(ecart, 0.57, 1.39), rel=0.11)
    assert sum(d for seuil, d in marches if 0.01 >= seuil) == 0.0


def test_le_texte_d_energyplus():
    tremie, donne = an.lire([{"niveaux": [0, 1], "largeur_m": 0.57, "longueur_m": 1.39},
                             {"niveaux": [1, 2], "debit_m3_h": 360.0}])
    rangs = {"bas": 0, "milieu": 1, "haut": 2}
    texte = an.texte([tremie, donne], rangs)
    lignes = [ligne for ligne in texte.splitlines() if ligne.startswith("ZoneCrossMixing")]
    assert len(lignes) == len(an.paliers(0.57, 1.39)) + 1
    # Une marche : reçue par le haut, venue du bas, seulement quand le bas est plus chaud de son palier.
    champs = lignes[0].rstrip(";").split(",")
    assert champs[2] == "milieu" and champs[9] == "bas" and float(champs[10]) == pytest.approx(an.PALIER_MIN_K)
    # Le débit donné : 0,1 m³/s, sans condition d'écart.
    champs = lignes[-1].rstrip(";").split(",")
    assert champs[2] == "haut" and champs[9] == "milieu" and float(champs[5]) == pytest.approx(0.1)
    assert float(champs[10]) == 0.0
    assert an.texte([], rangs) == ""


@pytest.mark.parametrize("fiche, attendu", [
    ({"niveaux": [0, 2], "debit_m3_h": 100}, "voisins"),
    ({"niveaux": [1, 0], "debit_m3_h": 100}, "voisins"),
    ({"niveaux": [0, 1]}, "l'un ou l'autre"),
    ({"niveaux": [0, 1], "debit_m3_h": 100, "aire_m2": 1.0}, "l'un ou l'autre"),
    ({"niveaux": [0, 1], "largeur_m": 1.0}, "vont ensemble"),
    ({"niveaux": [0, 1], "aire_m2": 1.0, "largeur_m": 1.0}, "pas les 2"),
    ({"niveaux": [0, 1], "debit_m3_h": -5}, "positif"),
    ({"niveaux": [0, 1], "debit_m3_h": 100, "profondeur_m": 0.4}, "profondeur_m"),
    ({"niveaux": [0, 1], "debit": 100}, "clés inconnues"),
])
def test_une_fiche_mal_donnee_dit_ce_qui_ne_va_pas(fiche, attendu):
    with pytest.raises(ValueError, match=attendu):
        an.lire([fiche])


def test_une_aire_seule_est_une_tremie_carree():
    (tremie,) = an.lire([{"niveaux": [0, 1], "aire_m2": 4.0, "profondeur_m": 0.3}])
    assert tremie.largeur_m == tremie.longueur_m == pytest.approx(2.0)
    assert any("profondeur" in d for d in tremie.en_clair())


def test_un_niveau_absent_ou_decoupe_est_refuse():
    (tremie,) = an.lire([{"niveaux": [1, 2], "debit_m3_h": 100}])
    with pytest.raises(ValueError, match="pas de niveau 2"):
        an.texte([tremie], {"a": 0, "b": 1})
    with pytest.raises(ValueError, match="2 zones"):
        an.texte([tremie], {"a": 1, "a2": 1, "b": 2})


ETUDE = '''usage = "logement"
periode = "1975_1988"
[batiment]
longueur_m = 20.0
largeur_m = 10.0
niveaux = 2
vitrage_m2 = { S = 12.0, N = 8.0 }
{air}
[[scenario]]
nom = "tel quel"
'''


def test_l_etude_lit_la_cle_et_refuse_ce_qui_ne_va_pas(tmp_path):
    fichier = tmp_path / "e.toml"
    fichier.write_text(ETUDE.replace("{air}", "[[air_entre_niveaux]]\nniveaux = [0, 1]\naire_m2 = 1.0\n"),
                       encoding="utf-8")
    lue = etude.lire(fichier)
    assert len(lue.air_entre_niveaux) == 1 and lue.air_entre_niveaux[0].en_tremie
    fichier.write_text(ETUDE.replace("{air}", "[[air_entre_niveaux]]\nniveaux = [0, 1]\n"), encoding="utf-8")
    with pytest.raises(etude.EtudeInvalide, match="air_entre_niveaux"):
        etude.lire(fichier)
    fichier.write_text(ETUDE.replace("{air}", ""), encoding="utf-8")
    assert etude.lire(fichier).air_entre_niveaux == ()

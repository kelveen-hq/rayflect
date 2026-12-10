"""La climatisation en occupation seule (`[usage_regle] froid_reduit_c`) et la récupération de `[ventilation]`.

Sans la clé, rien ne change : la consigne de froid est tenue à toute heure, et le compte rendu le dit. Avec elle, la
consigne monte hors occupation, aux heures des occupants (jours fériés compris ; l'heure d'été, EnergyPlus la joue :
tests/test_climatisation_en_occupation_energyplus.py). La valeur de la RE2020 (30 °C) est un repère nommé.
"""

import pytest

from rayflect import etude, horloge as horloges, hypotheses as hyp
from rayflect.config import calendrier


def _ecrire(tmp_path, texte, nom="etude.toml"):
    fichier = tmp_path / nom
    fichier.write_text(texte, encoding="utf-8")
    return fichier


BATIMENT = """
[batiment]
longueur_m = 10.0
largeur_m = 8.0
niveaux = 1
hauteur_d_etage_m = 3.0
vitrage_m2 = { S = 6.0 }
"""


# --- La clé et ses bornes -----------------------------------------------------------------------------------

def test_sans_la_cle_la_consigne_de_froid_tient_a_toute_heure():
    assert hyp.Hypotheses("bureau", climatisation=True).le_froid_hors_occupation() == (None, "")


def test_le_repere_de_la_re2020_vaut_30_degres_avec_sa_page():
    for usage, page in (("bureau", 24), ("enseignement", 24), ("logement", 24), ("sante", 25), ("activite", 25)):
        valeur, origine = hyp.froid_reduit_retenu(usage, {"froid_reduit_c": "re2020"})
        assert valeur == 30.0
        assert f"p. {page}" in origine and "[S]" in origine


def test_les_consignes_de_la_re2020_lues_sur_le_tableau():
    # Lues sur le PDF de la méthode Th-BCE 2020, p. 24 et 25, rendu en image (rayflect.hypotheses).
    assert hyp.CONSIGNES_DE_LA_RE2020["bureau"] == ((19.0, 16.0, 7.0, 26.0, 30.0, 30.0), 24)
    assert hyp.CONSIGNES_DE_LA_RE2020["sante"] == ((21.0, 18.0, 7.0, 26.0, 30.0, 30.0), 25)
    assert hyp.CONSIGNES_DE_LA_RE2020["activite"] == ((15.0, 7.0, 7.0, 26.0, 30.0, 30.0), 25)


@pytest.mark.parametrize("reglages, attendu", [
    ({"froid_reduit_c": 24.0}, "de la consigne de froid"),
    ({"froid_reduit_c": 27.0, "froid_c": 28.0}, "de la consigne de froid"),
    ({"froid_reduit_c": 60.0}, "aucun froid hors occupation"),
    ({"froid_reduit_c": True}, "ni une consigne"),
    ({"froid_reduit_c": "rt2012"}, "ni une consigne"),
])
def test_une_consigne_hors_occupation_impossible_est_refusee(reglages, attendu):
    with pytest.raises(ValueError, match=attendu):
        hyp.usage_regle("bureau", reglages)


def test_la_cle_sans_climatisation_est_refusee(tmp_path):
    texte = 'usage = "bureau"\n[usage_regle]\nfroid_reduit_c = 30.0\n' + BATIMENT
    with pytest.raises(etude.EtudeInvalide, match="demande climatisation = true"):
        etude.lire(_ecrire(tmp_path, texte))
    lue = etude.lire(_ecrire(tmp_path, "climatisation = true\n" + texte))
    assert lue.reglages_d_usage["froid_reduit_c"] == 30.0


# --- Le planning de la consigne --------------------------------------------------------------------------

def _froid(choix):
    from honeybee.model import Model
    from honeybee.room import Room

    modele = Model("m", rooms=[Room.from_box("salle", 8, 6, 3)])
    hyp.appliquer(modele, choix)
    return modele.rooms[0].properties.energy.setpoint.cooling_schedule


def test_sans_la_cle_le_planning_de_froid_est_celui_d_avant():
    pytest.importorskip("honeybee_energy")
    froid = _froid(hyp.Hypotheses("bureau", climatisation=True))
    assert froid.identifier == "froid" and froid.is_constant and set(froid.values()) == {26.0}
    assert set(_froid(hyp.Hypotheses("bureau")).values()) == {hyp.FROID_HORS_D_ATTEINTE_C}


def test_la_consigne_monte_hors_occupation_week_end_et_feries_compris():
    pytest.importorskip("honeybee_energy")
    feries = tuple(sorted(calendrier.jours_feries(horloges.ANNEE_DE_CONVENTION)))
    horloge = horloges.Horloge("normale", feries=feries)
    choix = hyp.Hypotheses("bureau", climatisation=True, reglages_d_usage=(("froid_reduit_c", "re2020"),),
                           feries=horloge.feries_du_planning())
    froid = _froid(choix)
    valeurs = froid.values()                    # l'année 2017 de Honeybee, qui commence un dimanche
    attendu = [26.0 if occupe else 30.0 for occupe in horloges.occupees(choix.l_usage(), horloge)]
    assert valeurs == attendu
    assert valeurs[24 * 1 + 9] == 26.0          # lundi 2 janvier à 9 h
    assert valeurs[24 * 1 + 3] == 30.0          # la nuit
    assert valeurs[9] == 30.0                   # dimanche 1er janvier
    assert valeurs[24 * 120 + 9] == 30.0        # 1er mai, un lundi férié
    assert list(froid.winter_designday_schedule.values) == [26.0]      # au jour de base, comme sans la clé


def test_aucun_froid_hors_occupation_se_dit_et_se_pose():
    pytest.importorskip("honeybee_energy")
    choix = hyp.Hypotheses("bureau", climatisation=True, reglages_d_usage=(("froid_reduit_c", 50.0),))
    assert sorted(set(_froid(choix).values())) == [26.0, 50.0]
    assert any("aucun froid hors occupation" in ligne for ligne in choix.justification())


# --- Ce que le compte rendu en dit -------------------------------------------------------------------------

def test_sans_la_cle_le_compte_rendu_dit_a_toute_heure_et_renvoie_a_la_cle():
    lignes = hyp.Hypotheses("bureau", climatisation=True).justification()
    consignes = next(ligne for ligne in lignes if ligne.startswith("chauffage à"))
    assert ", climatisation à 26.0 °C, à toute heure [H] : " in consignes
    a_savoir = lignes[lignes.index(consignes) + 1]
    assert a_savoir.startswith("à savoir : la climatisation tient 26 °C à toute heure, nuit et week-end compris ; "
                               "le calcul réglementaire ne climatise qu'en occupation")
    assert "froid_reduit_c" in a_savoir and "p. 24" in a_savoir


def test_sans_climatisation_rien_n_est_ajoute():
    lignes = hyp.Hypotheses("bureau").justification()
    assert not any("froid_reduit_c" in ligne for ligne in lignes)


def test_avec_la_cle_le_compte_rendu_dit_en_occupation_seule():
    lignes = hyp.Hypotheses("bureau", climatisation=True,
                            reglages_d_usage=(("froid_reduit_c", "re2020"),)).justification()
    consignes = next(ligne for ligne in lignes if ligne.startswith("chauffage à"))
    assert "climatisation à 26.0 °C en occupation seule, 30 °C hors occupation ([S] RE2020" in consignes
    assert not any(ligne.startswith("à savoir : la climatisation") for ligne in lignes)


def test_un_usage_occupe_a_toute_heure_le_dit():
    lignes = hyp.Hypotheses("sante", climatisation=True).justification()
    assert any("occupé à toute heure dans Rayflect" in ligne for ligne in lignes)


def test_la_puissance_dit_la_relance_avec_la_cle_seulement():
    from rayflect import puissance

    base = puissance.Base(-5.0, "donnée")
    assert puissance.expliquer(base, True) == puissance.expliquer(base, True, "air", None)
    assert any("relance" in ligne for ligne in puissance.expliquer(base, True, "air", 30.0))


# --- [ventilation] recuperation, et les clés inconnues ------------------------------------------------------

def test_la_recuperation_de_l_etude_est_lue_et_posee(tmp_path):
    lue = etude.lire(_ecrire(tmp_path, "[ventilation]\ndouble_flux = true\nrecuperation = 0.5\n" + BATIMENT))
    assert lue.la_vmc().recuperation == 0.5
    assert "échangeur à 50 % (donné dans l'étude" in lue.dire_la_vmc()
    pytest.importorskip("honeybee_energy")
    from honeybee.model import Model
    from honeybee.room import Room
    from rayflect import ventilation

    modele = Model("m", rooms=[Room.from_box("salle", 8, 6, 3)])
    hyp.appliquer(modele, hyp.Hypotheses("bureau"))
    ventilation.poser(modele, lue.la_vmc())
    assert modele.rooms[0].properties.energy.hvac.sensible_heat_recovery == 0.5


def test_sans_recuperation_le_double_flux_garde_73_pour_cent(tmp_path):
    lue = etude.lire(_ecrire(tmp_path, "[ventilation]\ndouble_flux = true\n" + BATIMENT))
    assert lue.la_vmc().recuperation == 0.73
    assert "règlement (UE) n° 1253/2014" in lue.dire_la_vmc()
    assert etude.lire(_ecrire(tmp_path, BATIMENT)).dire_la_vmc() is None


@pytest.mark.parametrize("table, attendu", [
    ("[ventilation]\nrecuperation = 0.5\n", "ne vaut que pour un double flux"),
    ("[ventilation]\ndouble_flux = true\nrecuperation = 1.2\n", "entre 0 et 1"),
    ("[ventilation]\ndouble_flux = true\nrecuperation = \"haute\"\n", "une part"),
    ("[ventilation]\ndouble_flux = true\nrecuperaton = 0.5\n", r"\[ventilation\] : clés inconnues : recuperaton"),
    ("[ventilation]\nsurventilation_vol_h = 6.0\n", "élément « ventilation » de scénario"),
    ("[lieu]\nlatitude = 44.8\nlongitude = -0.6\naltitude = 20\n", r"\[lieu\] : clés inconnues : altitude"),
])
def test_une_cle_de_l_etude_mal_ecrite_est_refusee(tmp_path, table, attendu):
    with pytest.raises(etude.EtudeInvalide, match=attendu):
        etude.lire(_ecrire(tmp_path, table + BATIMENT))

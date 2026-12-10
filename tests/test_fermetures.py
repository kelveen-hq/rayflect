"""Les fermetures existantes, les stores en toile et le pont thermique des balcons, sans EnergyPlus.

Ce que le code doit tenir : les valeurs lues (3CL, Th-bât), les clés refusées, les plannings des occupants, la pose sur
le modèle, et rien de changé quand rien n'est demandé.
"""

from datetime import date

import pytest

pytest.importorskip("honeybee_energy")
from honeybee.model import Model  # noqa: E402
from honeybee.room import Room  # noqa: E402
from honeybee_energy.construction.window import WindowConstruction  # noqa: E402
from honeybee_energy.material.glazing import EnergyWindowMaterialSimpleGlazSys  # noqa: E402

from rayflect import etude, fermetures as f, horloge as horloges, protections_solaires as ps  # noqa: E402
from rayflect import hypotheses as hyp  # noqa: E402


def _modele(uw=2.6, g=0.48):
    piece = Room.from_box("salle", 8, 6, 3)
    for face in piece.faces:
        if face.type.name == "Wall":
            face.apertures_by_ratio(0.4)
    modele = Model("essai", rooms=[piece])
    vitrage = WindowConstruction("vitrage", [EnergyWindowMaterialSimpleGlazSys("verre", uw, g)])
    for baie in modele.apertures:
        baie.properties.energy.construction = vitrage
    return modele


# Le tableau des Ujn de la 3CL (§3.3.3, p. 29-30), quelques lignes : Uw, puis Ujn pour ΔR = 0,08 ; 0,15 ; 0,19 ; 0,25.
UJN_3CL = {0.8: (0.8, 0.8, 0.7, 0.7), 1.4: (1.3, 1.3, 1.3, 1.2), 2.6: (2.4, 2.3, 2.2, 2.1), 4.0: (3.5, 3.3, 3.1, 3.0),
           5.8: (4.9, 4.5, 4.3, 4.1)}


@pytest.mark.parametrize("uw", sorted(UJN_3CL))
def test_uws_redonne_le_tableau_ujn_de_la_3cl(uw):
    # Ujn = (Uw + Uws) / 2 avec Uws = 1 / (1/Uw + ΔR) : la formule de Th-bât redonne le tableau de la 3CL à l'arrondi.
    # SAUF LA COLONNE TITRÉE 0,15 : elle est calculée avec 0,14 (mesuré le 09/12/2026 sur les 59 lignes du tableau : à
    # 0,15, 17 lignes sortent de l'arrondi ; à 0,14, aucune), la valeur des règles Th-U Ex (fascicule 3/5, tableau X).
    # Le ΔR du volet roulant en aluminium reste celui du tableau des fermetures de la 3CL, 0,15.
    for delta_r, attendu in zip((0.08, 0.14, 0.19, 0.25), UJN_3CL[uw]):
        assert f.ujn(uw, delta_r) == pytest.approx(attendu, abs=0.051)


def test_les_valeurs_lues():
    assert f.TYPES_DE_FERMETURE["volet_roulant_pvc"].delta_r == 0.19
    assert f.TYPES_DE_FERMETURE["volet_roulant_alu"].delta_r == 0.15
    assert f.TYPES_DE_FERMETURE["volet_roulant_pvc_epais"].delta_r == 0.25
    assert f.TYPES_DE_FERMETURE["persienne_a_ajours"].delta_r == 0.08
    assert f.COULEURS == {"clair": 0.4, "moyen": 0.6, "sombre": 0.8, "noir": 1.0}
    assert f.u_ferme(2.6, 0.19) == pytest.approx(1.7403, abs=1e-4)


def test_le_facteur_solaire_d_un_volet_plein_est_ce_que_le_tablier_rend_par_conduction():
    # α × U × Rse : 0,6 × 1,742 × 0,04.
    assert f.facteur_solaire_ferme(0.48, f.u_ferme(2.6, 0.19), 0.0, 0.6) == pytest.approx(0.0418, abs=1e-4)
    # Un store intérieur garde dans la pièce ce qu'il absorbe : bien moins efficace qu'un volet extérieur.
    assert f.facteur_solaire_ferme(0.48, 2.6, 0.1, 0.4, interieur=True) == pytest.approx(0.24)


@pytest.mark.parametrize("fiche, morceau", [
    ({"fermeture": "inconnue"}, "fermeture"),
    ({"fermeture": "volet_roulant_pvc", "couleur": "rose"}, "couleur"),
    ({"fermeture": "volet_roulant_pvc", "classe_de_permeabilite": 2, "r_propre": 0.1}, "4 ou 5"),
    ({"fermeture": "volet_roulant_pvc", "classe_de_permeabilite": 4}, "r_propre"),
    ({"fermeture": "volet_roulant_pvc", "delta_r": 0.2, "classe_de_permeabilite": 4, "r_propre": 0.1}, "l'un ou l'autre"),
    ({"fermeture": "volet_roulant_pvc", "assiduite": "renoptim_journees_nuit_ouverte"}, "aucune entrée"),
    ({"fermeture": "volet_roulant_pvc", "part_des_occupants": "renoptim_nuit_ete_classique"}, "part"),
    ({"fermeture": "volet_roulant_pvc", "le_jour": "toujours"}, "mois"),
    ({"fermeture": "volet_roulant_pvc", "heures_de_nuit": [21, 21]}, "heures_de_nuit"),
    ({"fermeture": "volet_roulant_pvc", "orientations": ["SUD"]}, "orientations"),
])
def test_les_fiches_fautives_sont_refusees(fiche, morceau):
    with pytest.raises(ValueError, match=morceau):
        f.Fermeture(**fiche)


def test_une_cle_inconnue_est_refusee():
    with pytest.raises(etude.EtudeInvalide, match="n'a pas de paramètre"):
        etude.element({"type": "fermeture", "fermeture": "volet_roulant_pvc", "fermes_la_nuit": True})
    with pytest.raises(etude.EtudeInvalide, match="n'a pas de paramètre"):
        etude.element({"type": "store_toile", "couleur": "rouge"})
    with pytest.raises(etude.EtudeInvalide, match="n'a pas de paramètre"):
        etude.element({"type": "balcon", "psi": 0.5})


def test_la_classe_de_permeabilite():
    fermeture = f.Fermeture("volet_roulant_pvc", classe_de_permeabilite=5, r_propre=0.10)
    assert fermeture.resistance()[0] == pytest.approx(0.95 * 0.10 + 0.17)


def test_fermes_chaque_nuit_de_21_h_a_7_h():
    valeurs = f.etats(f.Fermeture("volet_roulant_pvc"))
    assert len(valeurs) == 8760 and sum(valeurs) == 365 * 10
    assert valeurs[10 * 24 + 22] == 1 and valeurs[10 * 24 + 12] == 0 and valeurs[10 * 24 + 6] == 1


def test_l_heure_des_occupants_suit_l_heure_d_ete():
    horloge = horloges.Horloge("legale", ete=(date(2017, 3, 26), date(2017, 10, 28)))
    valeurs = f.etats(f.Fermeture("volet_roulant_pvc"), horloge)
    juillet = 190 * 24
    # 21 h à la montre, en juillet, est 20 h à l'heure normale.
    assert valeurs[juillet + 20] == 1 and valeurs[juillet + 19] == 0


def test_l_assiduite_et_la_chaleur():
    moitie = f.etats(f.Fermeture("volet_roulant_pvc", assiduite=0.5))
    assert sum(moitie) == pytest.approx(365 * 10 / 2, abs=10)
    chaud = [30.0 if 4000 <= k < 4100 else 10.0 for k in range(8760)]
    jour = f.etats(f.Fermeture("volet_roulant_pvc", la_nuit=False, le_jour="chaleur"), t_exterieure_c=chaud)
    assert 0 < sum(jour) <= 100
    assert all(chaud[k] > 25 for k, v in enumerate(jour) if v)


def test_la_pose_d_une_fermeture():
    modele = _modele()
    contexte = {}
    f.poser_fermeture(modele, f.Fermeture("volet_roulant_pvc"), contexte)
    constructions = {b.properties.energy.construction for b in modele.apertures}
    (dynamique,) = constructions
    assert dynamique.is_dynamic
    ouverte, fermee = dynamique.constructions
    assert ouverte.materials[0].u_factor == 2.6
    assert fermee.materials[0].u_factor == pytest.approx(1.7403, abs=1e-3)
    assert fermee.materials[0].shgc == pytest.approx(0.0418, abs=1e-3)
    assert "ΔR = 0.19" in contexte["a_dire"][0]
    assert "EnergyManagementSystem:Actuator" in modele.to.idf(modele)


def test_la_part_des_occupants_se_joue_en_baies_entieres():
    modele = _modele()
    contexte = {}
    f.poser_fermeture(modele, f.Fermeture("volet_roulant_pvc", part_des_occupants="renoptim_protections_canicule"),
                      contexte)
    equipees = [b for b in modele.apertures if getattr(b.properties.energy.construction, "is_dynamic", False)]
    assert len(equipees) == 1                           # arrondi(4 × 0,35)
    assert any("1 baies manœuvrées sur 4" in d for d in contexte["a_dire"])
    assert any("RENOPTIM" in d or "renoptim" in d for d in contexte["a_dire"])


def test_jamais_fermee_ne_change_rien():
    modele = _modele()
    avant = modele.to.idf(modele)
    f.poser_fermeture(modele, f.Fermeture("volet_roulant_pvc", la_nuit=False), {})
    assert modele.to.idf(modele) == avant


def test_une_seule_protection_devant_la_vitre():
    modele = _modele()
    f.poser_fermeture(modele, f.Fermeture("volet_roulant_pvc"), {})
    with pytest.raises(ValueError, match="une seule"):
        ps.poser(modele, ps.BSO("chaleur"))
    with pytest.raises(ValueError, match="une seule"):
        f.poser_store(modele, f.StoreToile(pose="vertical", deploiement="saison"), {})
    autre = _modele()
    ps.poser(autre, ps.BSO("chaleur", orientations=None))
    with pytest.raises(ValueError, match="une seule"):
        f.poser_fermeture(autre, f.Fermeture("volet_roulant_pvc"), {})


def test_le_store_banne_est_une_ombre_qui_laisse_passer_la_toile():
    modele = _modele()
    contexte = {}
    f.poser_store(modele, f.StoreToile(deploiement="saison", orientations=("S",)), contexte)
    (baie,) = [b for b in modele.apertures if b.outdoor_shades]
    (ombre,) = baie.outdoor_shades
    valeurs = ombre.properties.energy.transmittance_schedule.values
    assert valeurs[20 * 24] == 1.0 and valeurs[200 * 24] == pytest.approx(0.1)
    assert ombre.properties.energy.construction.solar_reflectance == 0.5


def test_la_toile_se_donne_entiere():
    with pytest.raises(ValueError, match="ensemble"):
        f.StoreToile(transmission_solaire=0.05)
    assert f.StoreToile(transmission_solaire=0.05, reflexion_solaire=0.6).optique()[:2] == (0.05, 0.6)


# ─────────────────────────────────────────── Le pont thermique des balcons ───────────────────────────────────────────

def _modele_aux_murs():
    modele = _modele()
    mur = hyp._paroi("mur", 2.5, "interieure")
    for face in modele.faces:
        if face.type.name == "Wall":
            face.properties.energy.construction = mur
    return modele, mur


def test_un_balcon_sans_pont_thermique_ne_change_pas_les_murs():
    modele, mur = _modele_aux_murs()
    ps.poser(modele, ps.Balcon(orientations=("S",)), {})
    assert {f_.properties.energy.construction.identifier for f_ in modele.faces if f_.type.name == "Wall"} == {"mur"}


def test_le_pont_thermique_du_balcon_grandit_le_u_du_mur():
    modele, mur = _modele_aux_murs()
    contexte = {}
    ps.poser(modele, ps.Balcon(orientations=("S",), isolation_du_mur="non_isole"), contexte)
    (sud,) = [f_ for f_ in modele.faces if f_.type.name == "Wall" and f_.apertures and ps.secteur(f_.azimuth) == "S"]
    opaque = sud.area - sum(b.area for b in sud.apertures)
    attendu = mur.u_factor + 0.86 * 8.0 / opaque
    assert sud.properties.energy.construction.u_factor == pytest.approx(attendu, rel=1e-3)
    assert any("ψ = 0.86" in d for d in contexte["a_dire"])
    autres = [f_ for f_ in modele.faces if f_.type.name == "Wall" and f_ is not sud]
    assert all(f_.properties.energy.construction.identifier == "mur" for f_ in autres)


def test_le_balcon_refuse_l_ite_et_les_2_cles():
    with pytest.raises(ValueError, match="donner psi_w_m_k"):
        ps.Balcon(isolation_du_mur="ite")
    with pytest.raises(ValueError, match="l'un ou l'autre"):
        ps.Balcon(psi_w_m_k=0.5, isolation_du_mur="iti")

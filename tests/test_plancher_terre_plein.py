"""Le plancher bas sur terre-plein par défaut (19/12/2026) : le Ue de la 3CL contre la loi air_amorti, sans [sol] ni
local. Le tableau, sa lecture (interpolation, bornes), le périmètre exposé, la pose, et le fichier d'EnergyPlus
d'une étude qui donne [sol], inchangé. Sans calcul. Le pourquoi : verification/plancher_bas/LISEZMOI.md."""

import sys
from pathlib import Path

import pytest

pytest.importorskip("honeybee_energy")
from honeybee.boundarycondition import boundary_conditions  # noqa: E402
from honeybee.model import Model  # noqa: E402
from honeybee.room import Room  # noqa: E402

from rayflect import etude, exterieur, hypotheses as hyp, lieu as lieux  # noqa: E402


# --- Le tableau ------------------------------------------------------------------------------------------------------
def test_une_case_du_tableau_se_lit_telle_quelle():
    # [S] 3CL-DPE 2021, §3.2.2, p. 18 : avant 2001, Upb 0,85 et 2S/P 4 → 0,45 ; à partir de 2001, Upb 0,46 et 2S/P 10
    # → 0,22. 2S/P 4 : 80 m² et 40 m de périmètre ; 10 : 100 m² et 20 m.
    assert hyp.ue_terre_plein(0.85, 80, 40, "1975_1988").ue == pytest.approx(0.45)
    assert hyp.ue_terre_plein(0.46, 100, 20, "2006_2012").ue == pytest.approx(0.22)
    assert hyp.ue_terre_plein(0.46, 100, 20, "2006_2012").tableau == "à partir de 2001"
    assert hyp.ue_terre_plein(0.46, 100, 20, "1989_2000").tableau == "avant 2001"


def test_entre_2_colonnes_et_entre_2_lignes_le_ue_est_interpole_en_droite():
    # Upb 0,86 entre 0,85 et 1,5 ; 2S/P 80 × 2 / 36 = 4,4 arrondi à 4 [S : « arrondi à l'entier le plus proche »].
    lu = hyp.ue_terre_plein(0.86, 80, 36, "1975_1988")
    assert lu.deux_s_sur_p == 4 and lu.remarques == ()
    assert lu.ue == pytest.approx(0.45 + (0.55 - 0.45) * (0.86 - 0.85) / (1.5 - 0.85), abs=1e-4)
    # 2S/P 11, absent du tableau : à mi-chemin des lignes 10 et 12.
    onze = hyp.ue_terre_plein(0.85, 110, 20, "1975_1988")
    assert onze.deux_s_sur_p == 11 and onze.ue == pytest.approx((0.3 + 0.27) / 2)


def test_hors_des_lignes_le_tableau_est_borne_et_le_dit():
    grand = hyp.ue_terre_plein(0.85, 2000, 100, "1975_1988")            # 2S/P 40
    assert grand.deux_s_sur_p == 20 and grand.ue == pytest.approx(0.19) and "ligne 20" in grand.remarques[0]
    petit = hyp.ue_terre_plein(0.85, 10, 20, "1975_1988")               # 2S/P 1
    assert petit.deux_s_sur_p == 3 and petit.ue == pytest.approx(0.49) and "ligne 3" in petit.remarques[0]
    # Tout mitoyen : pas de périmètre exposé, la ligne 20 sans remarque.
    mitoyen = hyp.ue_terre_plein(0.85, 80, 0, "1975_1988")
    assert mitoyen.deux_s_sur_p == 20 and mitoyen.ue == pytest.approx(0.19)


def test_hors_des_colonnes_le_ue_est_extrapole_et_le_dit_sans_depasser_upb():
    isole = hyp.ue_terre_plein(0.2, 80, 40, "2013_2020")                # sous la colonne 0,46
    assert "extrapolé" in isole.remarques[0] and 0 < isole.ue <= 0.2
    # Upb 0,1, extrapolé en droite depuis 0,59 et 0,46 (ligne 4 : 0,33 et 0,28) : 0,28 − 0,05 × 0,36 / 0,13 ≈ 0,14,
    # plus que Upb : Ue = Upb, dit.
    tres_isole = hyp.ue_terre_plein(0.1, 80, 40, "2013_2020")
    assert tres_isole.ue == 0.1 and any("Ue = Upb" in r for r in tres_isole.remarques)
    assert hyp.ue_terre_plein(4.0, 80, 40, "avant_1948").ue < 4.0


@pytest.mark.parametrize("upb, aire, perimetre", [(0, 80, 36), (0.8, 0, 36), (0.8, 80, -1)])
def test_un_upb_ou_une_aire_qui_ne_sont_pas_positifs_sont_refuses(upb, aire, perimetre):
    with pytest.raises(ValueError, match="Ue"):
        hyp.ue_terre_plein(upb, aire, perimetre, "1975_1988")


# --- Le périmètre et la pose ---------------------------------------------------------------------------------------
def _salle(*rangs_mitoyens, choix=None):
    piece = Room.from_box("salle", 10, 8, 3)
    for rang in rangs_mitoyens:                        # 1 à 4 : les murs
        piece.faces[rang].boundary_condition = boundary_conditions.adiabatic
    modele = Model("m", rooms=[piece])
    hyp.appliquer(modele, choix or hyp.Hypotheses())
    return modele


def test_le_perimetre_expose_retire_les_murs_mitoyens():
    seule = exterieur.poser_le_terre_plein(_salle(), "1975_1988")
    assert seule.aire_m2 == pytest.approx(80) and seule.perimetre_expose_m == pytest.approx(36)
    mitoyenne = exterieur.poser_le_terre_plein(_salle(1, 3), "1975_1988")     # 2 murs de 8 m ou de 10 m
    assert mitoyenne.perimetre_expose_m in (pytest.approx(16), pytest.approx(20))
    assert mitoyenne.ue.ue < seule.ue.ue                    # moins de bord, moins de pertes


def _salle_et_garage():
    from ladybug_geometry.geometry3d import Point3D

    modele = Model("m", rooms=[Room.from_box("salle", 10, 8, 3),
                               Room.from_box("garage", 4, 8, 3, origin=Point3D(10, 0, 0))])
    modele.solve_adjacency()
    hyp.appliquer(modele, hyp.Hypotheses())
    return modele


def test_un_mur_sur_une_piece_non_chauffee_compte_dans_le_perimetre():
    tout = exterieur.poser_le_terre_plein(_salle_et_garage(), "1975_1988")
    assert tout.aire_m2 == pytest.approx(80 + 32) and tout.perimetre_expose_m == pytest.approx(28 + 16)
    # Le garage non chauffé : S et P de la salle seule, son mur sur le garage compris (3CL : « ou un local non
    # chauffé ») ; le Ue qui en sort vaut aussi pour le plancher du garage.
    modele = _salle_et_garage()
    salle = exterieur.poser_le_terre_plein(modele, "1975_1988", ("garage",))
    assert salle.aire_m2 == pytest.approx(80) and salle.perimetre_expose_m == pytest.approx(36)
    assert {f.properties.energy.construction.identifier for f in modele.faces if f.type.name == "Floor"} \
        == {"plancher_terre_plein"}


def test_la_pose_porte_le_plancher_a_son_ue_par_une_couche_cote_sol():
    modele = _salle()
    plancher = next(f for f in modele.faces if f.type.name == "Floor")
    upb = 1 / (plancher.properties.energy.construction.r_value + hyp.R_SURFACES)
    assert upb == pytest.approx(hyp.parois_de_la_periode("1975_1988", "H2")["u_plancher"], abs=0.01)
    pose = exterieur.poser_le_terre_plein(modele, "1975_1988")
    construction = plancher.properties.energy.construction
    assert construction.identifier == "plancher_terre_plein" and pose.constructions == ("plancher",)
    assert construction.materials[0].identifier == "sol_terre_plein_plancher"         # côté sol : la 1re couche
    assert 1 / (construction.r_value + hyp.R_SURFACES) == pytest.approx(pose.ue.ue, abs=1e-4)
    assert pose.ue.upb == pytest.approx(upb)
    # Le toit et les murs n'ont pas bougé.
    assert {f.properties.energy.construction.identifier for f in modele.faces if f.type.name != "Floor"} \
        == {f.properties.energy.construction.identifier for f in _salle().faces if f.type.name != "Floor"}


def test_u_plancher_donne_est_un_upb_qui_passe_par_le_tableau():
    choix = hyp.Hypotheses(parois=hyp.Parois(u_plancher=0.4))
    pose = exterieur.poser_le_terre_plein(_salle(choix=choix), "1975_1988")
    assert pose.ue.upb == pytest.approx(0.4) and pose.ue.ue == pytest.approx(hyp.ue_terre_plein(0.4, 80, 36,
                                                                                              "1975_1988").ue)


def test_sans_plancher_sur_le_sol_rien_n_est_pose():
    modele = _salle()
    exterieur.poser_le_local(modele)
    assert exterieur.poser_le_terre_plein(modele, "1975_1988") is None


def test_le_compte_rendu_dit_le_ue_sa_source_et_l_ancien_calcul():
    ligne = exterieur.dire_le_terre_plein(exterieur.poser_le_terre_plein(_salle(), "1975_1988"))
    assert "Ue 0,45" in ligne and "Upb 0,86" in ligne and "2S/P 4" in ligne and "avant 2001" in ligne
    assert "§3.2.2" in ligne and "p. 18" in ligne and '[sol] loi = "constante"' in ligne


# --- L'étude : le défaut, et [sol] donné qui garde son fichier -----------------------------------------------------
ETUDE = '''usage = "logement"
periode = "1975_1988"
ombres_tous_les_n_jours = 30
[lieu]
meteo = '{meteo}'
[batiment]
longueur_m = 10.0
largeur_m = 8.0
niveaux = 1
hauteur_d_etage_m = 2.5
vitrage_m2 = {{ S = 8.0, N = 3.0 }}
{sol}
[[scenario]]
nom = "tel quel"
'''


@pytest.fixture(scope="module")
def denver():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "verification"))
    import reference

    try:
        return reference.meteo_de_denver()
    except reference.ReferenceIndisponible as erreur:
        pytest.skip(f"météo de référence indisponible : {erreur}")


def _idf(dossier, meteo, sol, monkeypatch):
    monkeypatch.setattr(lieux, "completer", lambda lieu, *a, **k: lieu)          # rien n'est demandé au réseau
    fichier = dossier / "etude.toml"
    fichier.write_text(ETUDE.format(meteo=meteo, sol=sol), encoding="utf-8")
    lue = etude.lire(fichier)
    cadre = etude._cadrer(lue, dossier / "sortie", lambda _texte: None)
    contexte = {"epw": cadre.epw, "usage": lue.usage, "chemin_epw": cadre.chemin_epw, "dire": lambda _texte: None,
                "horloge": cadre.horloge}
    pret = etude._ecrire(cadre, lue.scenarios[0], contexte)
    return pret.idf.read_text(encoding="utf-8"), contexte


def test_sans_sol_l_etude_pose_le_ue_contre_l_air_amorti(tmp_path, denver, monkeypatch):
    texte, contexte = _idf(tmp_path, denver, "", monkeypatch)
    assert "plancher_terre_plein" in texte and "sol_terre_plein_plancher" in texte
    assert contexte["terre_plein"]["tel quel"].ue.ue < contexte["terre_plein"]["tel quel"].ue.upb
    amorti = exterieur.sol(etude._cadrer(etude.lire(tmp_path / "etude.toml"), tmp_path / "s2",
                                         lambda _t: None).epw, loi="air_amorti")
    assert ", ".join(f"{t:.1f}" for t in amorti.temperatures_c) in texte


@pytest.mark.parametrize("sol", ['[sol]\nloi = "constante"', '[sol]\nloi = "air_amorti"',
                                 '[sol]\ntemperatures_c = [10, 10, 11, 13, 15, 17, 18, 18, 17, 15, 12, 11]',
                                 '[local_sous_le_plancher]\ntemperature_c = 12'])
def test_sol_ou_local_donne_garde_exactement_le_fichier_d_avant(tmp_path, denver, monkeypatch, sol):
    """Le fichier d'une étude qui donne [sol] ou un local est celui d'avant le 19/12/2026 : le terre-plein n'est pas
    appelé, et le même fichier s'écrit quand on le retire. Relevé du 19/12/2026 : ces fichiers, écrits par le code
    d'avant (6514ed5) et par celui-ci à graine de hachage égale, sont identiques octet pour octet."""
    avec, contexte = _idf(tmp_path, denver, sol, monkeypatch)
    assert "terre_plein" not in contexte and "terre_plein" not in avec

    def jamais(*_a, **_k):
        raise AssertionError("le terre-plein ne doit pas être posé quand [sol] ou un local est donné")

    monkeypatch.setattr(exterieur, "poser_le_terre_plein", jamais)
    sans, _contexte = _idf(tmp_path, denver, sol, monkeypatch)
    assert sans == avec


def test_sol_constant_rend_l_ancien_defaut(tmp_path, denver, monkeypatch):
    """`[sol] loi = "constante"` : Upb contre 18 °C, le défaut d'avant le 19/12/2026."""
    ancien, _c = _idf(tmp_path, denver, '[sol]\nloi = "constante"', monkeypatch)
    assert ancien.count("18.0") >= 12 and "terre_plein" not in ancien
    monkeypatch.setattr(exterieur, "poser_le_terre_plein", lambda *_a, **_k: None)
    monkeypatch.setattr(exterieur, "sol_par_defaut", lambda epw: exterieur.sol(epw))
    neutralise, _c = _idf(tmp_path, denver, "", monkeypatch)
    assert neutralise == ancien

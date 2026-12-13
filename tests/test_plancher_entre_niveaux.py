"""Le plancher entre 2 niveaux chauffés (ticket 30, rayflect.io.releve_vers_honeybee, rayflect.hypotheses) : une paroi
partagée par les 2 zones, par où la chaleur passe, au lieu de 2 demi-planchers adiabatiques. Ce qu'il change et ce
qu'il ne change pas : le découpage en zones, les combles sous un toit en pente, les niveaux non chauffés, l'écart de
dalle d'une maquette, les ponts thermiques, un plancher donné par ses couches ; et la maison des maisons jumelles, dont
le plafond du rez-de-chaussée vaut celui du modèle du script (43,4 W/K) avec les couches du classeur. Sans EnergyPlus.
"""

import math
import sys
from pathlib import Path

import pytest

pytest.importorskip("honeybee_energy")
from rayflect import etude, hypotheses as hyp, ponts_thermiques as ponts  # noqa: E402
from rayflect.io import releve_par_chiffres as rc, releve_vers_honeybee as rh  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "verification"))
import maisons_jumelles as mj  # noqa: E402
import maisons_jumelles_phases as phases  # noqa: E402

BOITE = dict(longueur_m=20.0, largeur_m=10.0, niveaux=2, hauteur_d_etage_m=3.0, vitrage_m2={"S": 12.0, "N": 8.0})


def _modele(coupler=True, profondeur=None, parois=None, **chiffres):
    releve = rc.lire(**{**BOITE, **chiffres})
    modele, rendu = rh.convertir(releve, profondeur_facade_m=profondeur, coupler_les_niveaux=coupler)
    rangs = {piece: e[0] for piece, e in rendu.etiquettes.items()}
    hyp.appliquer(modele, hyp.Hypotheses(usage="logement", periode="1975_1988", parois=parois or hyp.Parois()), rangs)
    return modele, rendu, rangs


def _entre(modele, rangs, rang_bas):
    """Les faces entre le niveau rang_bas et le suivant : (plafonds du bas, planchers du haut)."""
    plafonds = [f for p in modele.rooms if rangs[p.identifier] == rang_bas for f in p.faces if f.type.name == "RoofCeiling"
                and f.boundary_condition.name != "Outdoors"]
    planchers = [f for p in modele.rooms if rangs[p.identifier] == rang_bas + 1 for f in p.faces
                 if f.type.name == "Floor"]
    return plafonds, planchers


def _u_fois_aire(faces) -> float:
    return sum(f.area / (0.20 + f.properties.energy.construction.r_value) for f in faces)


# --- Le couplage -------------------------------------------------------------------------------------------------

def test_2_niveaux_chauffes_partagent_leur_plancher():
    modele, _, rangs = _modele()
    plafonds, planchers = _entre(modele, rangs, 0)
    assert [f.boundary_condition.name for f in plafonds + planchers] == ["Surface"] * 2
    assert plafonds[0].boundary_condition.boundary_condition_object == planchers[0].identifier
    haut, bas = planchers[0].properties.energy.construction, plafonds[0].properties.energy.construction
    assert haut.identifier == bas.identifier == "plancher_intermediaire"
    assert sum(f.area for f in planchers) == pytest.approx(200.0)
    assert not [f for f in modele.faces if f.boundary_condition.name == "Adiabatic"]


def test_l_ancien_calcul_reste_a_portee_de_cle():
    modele, _, rangs = _modele(coupler=False)
    plafonds, planchers = _entre(modele, rangs, 0)
    assert [f.boundary_condition.name for f in plafonds + planchers] == ["Adiabatic"] * 2
    # Les 2 demi-planchers d'avant : le toit sous le plafond, le plancher bas sur le sol, chacun avec sa masse.
    assert plafonds[0].properties.energy.construction.identifier == "toit"
    assert planchers[0].properties.energy.construction.identifier == "plancher"


def test_la_cle_de_l_etude_se_lit_et_refuse_ce_qui_n_est_pas_un_booleen(tmp_path):
    base = ('usage = "logement"\n{cle}\n[batiment]\nlongueur_m = 20.0\nlargeur_m = 10.0\nniveaux = 2\n'
            '[lieu]\nlatitude = 44.8\nlongitude = -0.6\n[[scenario]]\nnom = "tel quel"\n')
    fichier = tmp_path / "e.toml"
    fichier.write_text(base.format(cle=""), encoding="utf-8")
    assert etude.lire(fichier).planchers_adiabatiques is False
    fichier.write_text(base.format(cle="planchers_adiabatiques = true"), encoding="utf-8")
    assert etude.lire(fichier).planchers_adiabatiques is True
    fichier.write_text(base.format(cle='planchers_adiabatiques = "false"'), encoding="utf-8")
    with pytest.raises(etude.EtudeInvalide, match="planchers_adiabatiques"):
        etude.lire(fichier)


def test_3_niveaux_dont_un_non_chauffe_au_milieu():
    modele, rendu, rangs = _modele(niveaux=3, niveaux_non_chauffes=[1])
    for rang in (0, 1):
        plafonds, planchers = _entre(modele, rangs, rang)
        assert {f.boundary_condition.name for f in plafonds + planchers} == {"Surface"}
    assert len(rendu.non_chauffees) == 1


def test_les_zones_de_facade_et_noyau_se_partagent_le_plancher_morceau_par_morceau():
    modele, _, rangs = _modele(longueur_m=40.0, largeur_m=20.0, profondeur=4.5)
    plafonds, planchers = _entre(modele, rangs, 0)
    assert len(planchers) > 1 and {f.boundary_condition.name for f in plafonds + planchers} == {"Surface"}
    assert sum(f.area for f in planchers) == pytest.approx(800.0) == pytest.approx(sum(f.area for f in plafonds))
    noms = {f.identifier for f in planchers}
    assert {f.boundary_condition.boundary_condition_object for f in plafonds} == noms


def test_les_combles_sous_un_toit_en_pente_touchent_le_rez_de_chaussee():
    modele, _, rangs = _modele(toit={"pente_deg": 30.0, "hauteur_d_egout_m": 0.6},
                               baie=[{"orientation": "S", "niveau": 1, "largeur_m": 1.0, "hauteur_m": 0.4,
                                      "allege_m": 0.1}], vitrage_m2={"N": 8.0})
    plafonds, planchers = _entre(modele, rangs, 0)
    assert {f.boundary_condition.name for f in plafonds + planchers} == {"Surface"}
    assert sum(f.area for f in planchers) == pytest.approx(200.0)


def test_mitoyen_le_plancher_reste_partage():
    modele, _, rangs = _modele(mitoyennes=["E"])
    plafonds, planchers = _entre(modele, rangs, 0)
    assert {f.boundary_condition.name for f in plafonds + planchers} == {"Surface"}


def test_l_epaisseur_de_dalle_d_une_maquette_ne_coupe_pas_le_lien():
    """Une maquette arrête le volume d'un niveau au plafond de ses locaux : la dalle laisse un vide entre les 2
    volumes. Le lien se fait quand même, et chaque volume garde sa place et sa hauteur."""
    releve = rc.lire(**BOITE)
    niveaux = list(releve.niveaux)
    import dataclasses
    niveaux[0] = dataclasses.replace(niveaux[0], plafond_m=niveaux[0].plancher_m + 2.8)    # 20 cm de dalle
    modele, _ = rh.convertir(dataclasses.replace(releve, niveaux=niveaux))
    bas, haut = sorted(modele.rooms, key=lambda p: p.geometry.min.z)
    assert bas.geometry.max.z == pytest.approx(2.8) and haut.geometry.min.z == pytest.approx(3.0)
    plafond = next(f for f in bas.faces if f.type.name == "RoofCeiling")
    plancher = next(f for f in haut.faces if f.type.name == "Floor")
    assert plafond.boundary_condition.name == plancher.boundary_condition.name == "Surface"
    assert plafond.geometry.min.z == pytest.approx(2.8) and plancher.geometry.min.z == pytest.approx(3.0)


def test_les_ponts_thermiques_ne_bougent_pas():
    avec, _, _ = _modele(niveaux=3)
    sans, _, _ = _modele(niveaux=3, coupler=False)
    assert ponts.lineaires(avec) == ponts.lineaires(sans)


def test_le_compte_rendu_dit_la_dalle_et_son_u():
    modele, _, _ = _modele()
    ligne, = hyp.dire_les_planchers_intermediaires(modele, hyp.Parois())
    assert "200 m²" in ligne and "béton armé de 20 cm [H]" in ligne and "U 3,33 W/m².K" in ligne
    assert "Th-bât" in ligne and "2400 kg/m³ [H]" in ligne
    sans, _, _ = _modele(coupler=False)
    assert hyp.dire_les_planchers_intermediaires(sans, hyp.Parois()) == []
    assert hyp.u_du_plancher_intermediaire() == pytest.approx(1.0 / (0.2 + 0.2 / 2.0))


def test_la_dalle_par_defaut_est_le_beton_arme_de_th_bat():
    """[S] Th-bât 2026, Matériaux, p. 35-36 : béton plein armé à moins de 1 % d'acier, λ 2 W/m.K, Cp 1 000 J/kg.K ;
    ρ dans la classe 2 300 à 2 600 kg/m³ [H] ; 20 cm [H], dans la classe « 15 cm ou plus » du tableau 96 (Inertie)."""
    e = hyp.PLANCHER_INTERMEDIAIRE
    assert (e["epaisseur"], e["k"], e["cp"]) == (0.20, 2.0, 1000.0) and 2300.0 < e["rho"] <= 2600.0
    assert e["epaisseur"] >= 0.15
    modele, _, rangs = _modele()
    plafonds, _ = _entre(modele, rangs, 0)
    dalle, = plafonds[0].properties.energy.construction.materials
    assert (dalle.thickness, dalle.conductivity, dalle.density, dalle.specific_heat) == (0.20, 2.0, 2400.0, 1000.0)


# --- Un plancher donné -------------------------------------------------------------------------------------------

COUCHES = [{"nom": "chape", "epaisseur_m": 0.05, "conductivite_w_m_k": 1.4, "masse_volumique_kg_m3": 2000.0,
            "chaleur_massique_j_kg_k": 1000.0},
           {"nom": "isolant", "epaisseur_m": 0.04, "conductivite_w_m_k": 0.04, "masse_volumique_kg_m3": 30.0,
            "chaleur_massique_j_kg_k": 1400.0},
           {"nom": "dalle", "epaisseur_m": 0.20, "conductivite_w_m_k": 1.65, "masse_volumique_kg_m3": 2300.0,
            "chaleur_massique_j_kg_k": 1000.0}]


def test_un_plancher_donne_par_ses_couches_du_haut_vers_le_bas():
    donne = hyp.ParoiDonnee("plancher_intermediaire", nom="chape sur isolant", couches=COUCHES)
    r = 0.05 / 1.4 + 0.04 / 0.04 + 0.20 / 1.65
    assert donne.u_recalcule() == pytest.approx(1.0 / (0.20 + r))            # Rsi 0,10 des 2 côtés
    assert "du haut vers le bas" in donne.en_clair()
    modele, _, rangs = _modele(parois=hyp.Parois(paroi=(donne,)))
    plafonds, planchers = _entre(modele, rangs, 0)
    vu_d_en_haut = [m.identifier for m in planchers[0].properties.energy.construction.materials]
    vu_d_en_bas = [m.identifier for m in plafonds[0].properties.energy.construction.materials]
    assert vu_d_en_haut == list(reversed(vu_d_en_bas))
    assert "chape" in vu_d_en_haut[-1] and "dalle" in vu_d_en_haut[0]       # Honeybee : du dehors (dessous) au dedans
    assert _u_fois_aire(planchers) == pytest.approx(donne.u_recalcule() * 200.0, rel=1e-6)
    ligne, = hyp.dire_les_planchers_intermediaires(modele, hyp.Parois(paroi=(donne,)))
    assert "donné par [[parois.paroi]]" in ligne


def test_un_plancher_donne_pour_un_seul_niveau():
    donne = hyp.ParoiDonnee("plancher_intermediaire", u=0.5, niveau=2)
    modele, _, rangs = _modele(niveaux=3, parois=hyp.Parois(paroi=(donne,)))
    sous_1 = _entre(modele, rangs, 0)[1][0].properties.energy.construction
    sous_2 = _entre(modele, rangs, 1)[1][0].properties.energy.construction
    assert sous_1.identifier == "plancher_intermediaire" and sous_2.identifier != sous_1.identifier
    assert 1.0 / (0.20 + sous_2.r_value) == pytest.approx(0.5, rel=1e-6)
    assert "sous le niveau 2" in donne.en_clair()


def test_un_plancher_intermediaire_n_a_pas_d_orientation():
    with pytest.raises(ValueError, match="orientation"):
        hyp.ParoiDonnee("plancher_intermediaire", u=1.0, orientations=["S"])


# --- La maison des maisons jumelles ------------------------------------------------------------------------------

def _chiffres_du_cas():
    plancher = {"rdc": 0.0, "combles": phases.Z1}
    orientation, rang = {"nord": "N", "sud": "S", "est": "E", "ouest": "O"}, {"rdc": 0, "combles": 1}
    baies = [{"nom": nom, "orientation": orientation[facade], "niveau": rang[niveau], "largeur_m": mj.BAIES[t][0],
              "hauteur_m": mj.BAIES[t][1], "allege_m": round(z0 - plancher[niveau], 4), "position_m": u0}
             for nom, t, facade, niveau, u0, z0 in phases.BAIES]
    return dict(longueur_m=phases.LX, largeur_m=phases.LY, niveaux=2, hauteurs_d_etage_m=[phases.Z1], baie=baies,
                toit={"pente_deg": math.degrees(mj.PENTE), "hauteur_d_egout_m": mj.H_EGOUT}, vitrage_m2=None,
                hauteur_d_etage_m=None)


def test_le_plafond_du_rez_de_chaussee_du_cas_est_partage_avec_les_combles():
    modele, _, rangs = _modele(**_chiffres_du_cas())
    plafonds, planchers = _entre(modele, rangs, 0)
    assert {f.boundary_condition.name for f in plafonds + planchers} == {"Surface"}
    assert sum(f.area for f in plafonds) == pytest.approx(phases.LX * phases.LY, rel=1e-6)
    # La dalle par défaut, 20 cm de béton armé nu (U 3,33) : 8,1 fois le plafond du cas, isolé de 5 cm de PSE sous un
    # plancher chauffant sec (U 0,41 du classeur). L'écart qu'apporte le défaut sur une maison de ce genre.
    assert _u_fois_aire(plafonds) == pytest.approx(hyp.u_du_plancher_intermediaire() * phases.LX * phases.LY)


@pytest.mark.skipif(not (mj.DOSSIER_DEFAUT / phases.CLASSEUR).is_file(), reason="le classeur du cas n'est pas là")
def test_avec_les_couches_du_classeur_le_plafond_vaut_celui_du_script():
    couches = phases.couches_du_classeur(mj.DOSSIER_DEFAUT / phases.CLASSEUR)[("ceiling", 0)]
    donne = hyp.ParoiDonnee("plancher_intermediaire", nom="plafond du classeur", couches=couches)
    modele, _, rangs = _modele(parois=hyp.Parois(paroi=(donne,)), **_chiffres_du_cas())
    plafonds, _ = _entre(modele, rangs, 0)
    assert donne.u_recalcule() == pytest.approx(0.41, abs=0.005)
    assert _u_fois_aire(plafonds) == pytest.approx(43.4, abs=0.05)          # le modèle du script, à la main


# --- Un modèle valide d'abord ------------------------------------------------------------------------------------

def _decale(emprise_haut):
    """Le pavé de 2 niveaux, le contour de l'étage remplacé (une maquette dont les étages diffèrent un peu)."""
    import dataclasses
    releve = rc.lire(**BOITE)
    niveaux = list(releve.niveaux)
    niveaux[1] = dataclasses.replace(niveaux[1], emprise_m=emprise_haut)
    return dataclasses.replace(releve, niveaux=niveaux)


def test_un_contour_a_quelques_centimetres_pres_donne_un_modele_valide():
    """L'étage a un sommet de plus, à 7 cm du bord du rez-de-chaussée, comme une maquette de Tallinn."""
    emprise = [tuple(p) for p in _decale(None).niveaux[0].emprise_m]
    bosse = ((emprise[0][0] + emprise[1][0]) / 2, emprise[0][1] - 0.07)
    modele, rendu = rh.convertir(_decale([emprise[0], bosse] + emprise[1:]))
    assert modele.check_all(raise_exception=False) == ""
    assert rendu.aire_entre_niveaux_m2 == pytest.approx(200.0, abs=0.1)


@pytest.mark.parametrize("emprise_haut", [
    [(0.0, 0.0), (19.93, 0.0), (20.0, 0.07), (20.0, 10.0), (0.0, 10.0)],                    # un coin coupé de 7 cm
    [(0.0, 0.0), (19.93, 0.0), (19.93, 0.17), (20.0, 0.13), (20.0, 10.0), (0.0, 10.0)],     # un coin décalé
], ids=["coin_coupe", "coin_decale"])
def test_2_contours_a_quelques_centimetres_se_relient_morceau_par_morceau(emprise_haut):
    """La coupe de Honeybee laisse ici 2 faces de même aire, de 4 et 5 sommets, que Model.check_all refuse : la paire
    restait entière sans échange avant la coupe morceau par morceau (mesuré le 13/12/2026)."""
    for manieres, part in ((rh.MANIERES_DE_RELIER[:3], 0.0), (rh.MANIERES_DE_RELIER, 0.999)):
        vraies, rh.MANIERES_DE_RELIER = rh.MANIERES_DE_RELIER, manieres
        try:
            modele, rendu = rh.convertir(_decale(emprise_haut))
        finally:
            rh.MANIERES_DE_RELIER = vraies
        assert modele.check_all(raise_exception=False) == ""
        assert rh._controle(modele.rooms) == ""
        assert rendu.aire_reliee_entre_niveaux_m2 >= part * rendu.aire_entre_niveaux_m2
        if part == 0.0:
            assert rendu.aire_reliee_entre_niveaux_m2 == 0.0


def test_un_morceau_troue_est_recoupe():
    """Un étage plus petit, au milieu du plafond : le reste du plafond est un anneau, recoupé en morceaux sans trou."""
    from shapely.geometry import Polygon
    anneau = Polygon([(0, 0), (20, 0), (20, 10), (0, 10)], [[(5, 3), (15, 3), (15, 7), (5, 7)]])
    morceaux = rh._morceaux_sans_trou(anneau)
    assert all(not m.interiors for m in morceaux) and sum(m.area for m in morceaux) == pytest.approx(anneau.area)
    modele, rendu = rh.convertir(_decale([(5.0, 3.0), (15.0, 3.0), (15.0, 7.0), (5.0, 7.0)]))
    assert modele.check_all(raise_exception=False) == ""
    assert rendu.aire_reliee_entre_niveaux_m2 == pytest.approx(40.0)


def test_une_paire_qui_rendrait_le_modele_invalide_reste_adiabatique_et_se_dit(monkeypatch):
    """Quand Honeybee refuse toute façon de relier la paire, elle reste comme avant le ticket 30 et l'aire est dite."""
    vrai = rh._controle
    monkeypatch.setattr(rh, "_controle", lambda pieces: vrai(pieces) or (
        "refusé" if any(f.boundary_condition.name == "Surface" for p in pieces for f in p.faces) else ""))
    modele, rendu = rh.convertir(rc.lire(**BOITE))
    assert modele.check_all(raise_exception=False) == ""
    assert {f.boundary_condition.name for f in modele.faces if f.type.name in ("Floor", "RoofCeiling")} == {
        "Ground", "Adiabatic", "Outdoors"}
    assert rendu.aire_reliee_entre_niveaux_m2 == 0.0 and rendu.aire_entre_niveaux_m2 == pytest.approx(200.0)
    assert rendu.planchers_non_relies == ["niveau 0 / niveau 1 : 200 m² de plancher sur 200 restent sans échange "
                                          "(adiabatiques) : apparier les 2 niveaux aurait rendu un modèle invalide"]


def test_un_etage_plus_petit_se_relie_sur_sa_part_et_le_reste_du_plafond_reste_adiabatique():
    modele, rendu = rh.convertir(_decale([(0.0, 0.0), (12.0, 0.0), (12.0, 10.0), (0.0, 10.0)]))
    assert modele.check_all(raise_exception=False) == ""
    assert rendu.aire_reliee_entre_niveaux_m2 == pytest.approx(rendu.aire_entre_niveaux_m2) == pytest.approx(120.0)
    assert rendu.planchers_non_relies == []


def test_nettoyer_une_paire_ne_defait_pas_le_lien_avec_le_niveau_d_en_dessous():
    """Le niveau du milieu, relié en dessous par la paire d'avant : relier la paire du dessus en nettoyant ne touche
    pas à son plancher (sinon EnergyPlus refuse un plafond apparié à un plancher adiabatique)."""
    modele, rendu = rh.convertir(rc.lire(**{**BOITE, "niveaux": 3}))
    pieces = sorted(modele.rooms, key=lambda p: p.geometry.min.z)
    for piece in pieces[1:]:                    # défaire la paire du dessus, comme avant son appariement
        for face in piece.faces:
            if (face.type.name == "RoofCeiling" and piece is pieces[1]) or (face.type.name == "Floor"
                                                                              and piece is pieces[2]):
                face.boundary_condition = rh.boundary_conditions.adiabatic
    milieu, haut = rh._relier_la_paire([pieces[1]], [pieces[2]], True, True, False, True)
    sol_du_milieu = next(f for f in milieu.faces if f.type.name == "Floor")
    assert sol_du_milieu.boundary_condition.name == "Surface"
    assert rh._controle([pieces[0], milieu, haut]) == ""

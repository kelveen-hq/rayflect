"""Les protections paramétrables : elles se posent où on le demande et laissent un modèle valide."""

import math

import pytest

pytest.importorskip("honeybee_energy")
from honeybee.model import Model  # noqa: E402
from honeybee.room import Room  # noqa: E402

from rayflect import protections_solaires as ps  # noqa: E402


@pytest.fixture()
def salle():
    piece = Room.from_box("salle", 8, 6, 3)
    for face in piece.faces:
        if face.type.name == "Wall":
            face.apertures_by_ratio(0.4)
    return Model("essai", rooms=[piece])


@pytest.mark.parametrize("azimut, attendu", [(0, "N"), (90, "E"), (135, "SE"), (180, "S"), (270, "O"), (359, "N")])
def test_secteur(azimut, attendu):
    assert ps.secteur(azimut) == attendu


def test_la_casquette_par_defaut_ne_va_qu_au_sud(salle):
    assert ps.poser(salle, ps.Casquette()) == 1
    assert [ps.secteur(b.azimuth) for b in salle.apertures if b.outdoor_shades] == ["S"]


def test_les_lames_verticales_par_defaut_vont_a_l_est_et_a_l_ouest(salle):
    assert ps.poser(salle, ps.LamesVerticales()) == 2
    assert sorted(ps.secteur(b.azimuth) for b in salle.apertures if b.outdoor_shades) == ["E", "O"]


def test_un_entraxe_plus_serre_donne_plus_de_lames(salle):
    ps.poser(salle, ps.LamesVerticales(0.4, 0.4, orientations=("E",)))
    larges = len(salle.shades)
    autre = Model("autre", rooms=[Room.from_box("salle2", 8, 6, 3)])
    for face in autre.rooms[0].faces:
        if face.type.name == "Wall":
            face.apertures_by_ratio(0.4)
    ps.poser(autre, ps.LamesVerticales(0.4, 0.2, orientations=("E",)))
    assert len(autre.shades) > 1.8 * larges


def test_les_lames_saisonnieres_n_existent_que_pendant_leur_saison(salle):
    ps.poser(salle, ps.LamesSaisonnieres(orientations=("S",)))
    calendriers = {o.properties.energy.transmittance_schedule.identifier for o in salle.shades}
    assert calendriers == {"lames_saison_chaude_0501_0930"}
    planning = salle.shades[0].properties.energy.transmittance_schedule
    valeurs = planning.values()
    assert valeurs[200 * 24] == 0.0        # juillet : la lame est là, rien ne passe
    assert valeurs[20 * 24] == 1.0         # janvier : la lame est effacée, tout passe


def test_deux_positions_donnent_deux_jeux_de_lames(salle):
    ps.poser(salle, ps.LamesSaisonnieres(ps.LamesVerticales(0.6, 0.6), ps.LamesVerticales(0.6, 0.6, 60),
                                        orientations=("E",)))
    calendriers = {o.properties.energy.transmittance_schedule.identifier for o in salle.shades}
    assert calendriers == {"lames_saison_chaude_0501_0930", "lames_saison_froide_0501_0930"}


@pytest.mark.parametrize("pilotage, attendu", [("chaleur", "OnIfHighZoneAirTemperature"),
                                               ("soleil", "OnIfHighSolarOnWindow"), ("toujours", "AlwaysOn")])
def test_le_bso_prend_le_pilotage_demande(salle, pilotage, attendu):
    assert ps.poser(salle, ps.BSO(pilotage, orientations=None)) == 4
    assert {b.properties.energy.construction.control_type for b in salle.apertures} == {attendu}


@pytest.mark.parametrize("protection", [ps.Casquette(), ps.Joues(), ps.LamesHorizontales(), ps.LamesVerticales(),
                                        ps.LamesSaisonnieres(), ps.BSO()])
def test_le_modele_reste_valide(salle, protection):
    ps.poser(salle, protection)
    assert salle.check_all(raise_exception=False) == ""


def test_protection_inconnue(salle):
    with pytest.raises(TypeError):
        ps.poser(salle, object())


def test_les_lames_pilotees_sont_commandees_sur_la_temperature_de_la_piece(salle):
    fiche = ps.LamesPilotees(ps.LamesVerticales(0.60, 0.30, 45), 23.0, orientations=("E", "O"))
    assert ps.poser(salle, fiche) == 2
    equipees = [b for b in salle.apertures if ps.secteur(b.azimuth) in ("E", "O")]
    for baie in equipees:
        construction = baie.properties.energy.construction
        assert construction.control_type == "OnIfHighZoneAirTemperature"
        assert construction.setpoint == 23.0
        lame = construction.shade_material
        assert (lame.slat_orientation, lame.slat_width, lame.slat_separation) == ("Vertical", 0.60, 0.30)
        assert lame.slat_angle == 45.0
    assert not salle.shades                      # aucune géométrie fixe : la lame est un store d'EnergyPlus
    assert salle.check_all(raise_exception=False) == ""


def test_des_lames_pilotees_horizontales(salle):
    ps.poser(salle, ps.LamesPilotees(orientations=("S",)))
    sud = [b for b in salle.apertures if ps.secteur(b.azimuth) == "S"][0]
    assert sud.properties.energy.construction.shade_material.slat_orientation == "Horizontal"


# --- L'enveloppe : balcons, couleur du toit, photovoltaïque ---

def test_le_balcon_est_une_dalle_en_haut_du_mur(salle):
    assert ps.poser(salle, ps.Balcon(1.5, orientations=("S",))) == 1
    (dalle,) = salle.shades
    assert {round(p.z, 2) for p in dalle.geometry.vertices} == {3.0}
    assert dalle.geometry.area == pytest.approx(8.0 * 1.5)
    assert min(p.y for p in dalle.geometry.vertices) == pytest.approx(-1.5)     # il déborde vers le sud


def test_la_couleur_du_toit_change_son_absorption_et_rien_d_autre(salle):
    from rayflect import hypotheses as hyp
    hyp.appliquer(salle, hyp.Hypotheses())
    toit = next(f for f in salle.rooms[0].faces if f.type.name == "RoofCeiling")
    mur = next(f for f in salle.rooms[0].faces if f.type.name == "Wall")
    u_avant = toit.properties.energy.construction.u_factor
    assert ps.poser(salle, ps.Toit(ps.TOIT_CLAIR_NEUF)) == 1
    assert toit.properties.energy.construction.materials[0].solar_absorptance == ps.TOIT_CLAIR_NEUF
    assert toit.properties.energy.construction.u_factor == pytest.approx(u_avant)
    assert mur.properties.energy.construction.materials[0].solar_absorptance != ps.TOIT_CLAIR_NEUF


def test_le_vieillissement_d_un_toit_blanc():
    """Sleiman et al. 2011 : un revêtement de réflectance 0,80 neuf tombe à 0,656 après 3 ans."""
    assert ps.absorption_apres_3_ans(0.20) == pytest.approx(1.0 - 0.656, abs=0.001)
    assert ps.absorption_apres_3_ans(0.20) == pytest.approx(ps.TOIT_CLAIR_VIEILLI, abs=0.01)
    assert ps.TOIT_CLAIR_NEUF < ps.TOIT_CLAIR_VIEILLI < ps.TOIT_COURANT < ps.TOIT_SOMBRE < ps.TOIT_NOIR


def test_sans_cle_nouvelle_le_toit_pose_ce_qu_il_posait(salle):
    """Le défaut et le nom écrit dans le fichier restent ceux d'avant : un scénario « toit » existant ne bouge pas."""
    from rayflect import hypotheses as hyp
    hyp.appliquer(salle, hyp.Hypotheses())
    toit = next(f for f in salle.rooms[0].faces if f.type.name == "RoofCeiling")
    avant = toit.properties.energy.construction.identifier
    ps.poser(salle, ps.Toit())
    construction = toit.properties.energy.construction
    assert construction.identifier == f"{avant}_absorption_35"
    assert construction.materials[0].solar_absorptance == ps.TOIT_CLAIR_VIEILLI
    assert construction.materials[0].thermal_absorptance == ps.EMISSIVITE_PAR_DEFAUT == 0.9


def test_l_emissivite_du_toit_se_regle_et_rien_d_autre(salle):
    from rayflect import hypotheses as hyp
    hyp.appliquer(salle, hyp.Hypotheses())
    toit = next(f for f in salle.rooms[0].faces if f.type.name == "RoofCeiling")
    u_avant = toit.properties.energy.construction.u_factor
    ps.poser(salle, ps.Toit(0.2, emissivite=0.25))
    dehors = toit.properties.energy.construction.materials[0]
    assert (dehors.solar_absorptance, dehors.thermal_absorptance) == (0.2, 0.25)
    assert toit.properties.energy.construction.identifier.endswith("_absorption_20_emissivite_25")
    assert toit.properties.energy.construction.u_factor == pytest.approx(u_avant)


def test_les_3_etats_d_un_toit_clair():
    assert ps.Toit(etat="neuf").absorption == ps.TOIT_CLAIR_NEUF
    assert ps.Toit(etat="vieilli").absorption == pytest.approx(ps.absorption_apres_3_ans(ps.TOIT_CLAIR_NEUF), abs=1e-3)
    assert ps.Toit(etat="vieilli", absorption_neuve=0.1).absorption == pytest.approx(1 - (0.2 + 0.76 * 0.7), abs=1e-3)
    # Entretenu : sans mesure après nettoyage, la borne haute (l'absorption neuve), et le compte rendu le dit.
    assert ps.Toit(etat="entretenu", absorption_neuve=0.1).absorption == 0.1
    assert ps.Toit(etat="entretenu", absorption_neuve=0.1, absorption_solaire=0.18).absorption == 0.18
    assert any("BORNE HAUTE" in ligne for ligne in ps.Toit(etat="entretenu").en_clair(0.7, 0.9))
    assert ps.Toit().absorption == ps.TOIT_CLAIR_VIEILLI and ps.Toit(0.5).absorption == 0.5


@pytest.mark.parametrize("cles", [dict(emissivite=1.0), dict(emissivite=0.0), dict(emissivite=True),
                                  dict(etat="propre"), dict(absorption_neuve=0.2),
                                  dict(etat="vieilli", absorption_solaire=0.3), dict(etat="neuf", absorption_neuve=1.5)])
def test_les_cles_du_toit_se_verifient(cles):
    with pytest.raises(ValueError):
        ps.Toit(**cles)


def test_une_absorption_impossible_est_refusee():
    with pytest.raises(ValueError):
        ps.Toit(0.0)
    with pytest.raises(ValueError):
        ps.PhotovoltaiqueEnToiture(couverture=1.5)


def test_le_photovoltaique_couvre_la_part_demandee_du_toit(salle):
    assert ps.poser(salle, ps.PhotovoltaiqueEnToiture(couverture=0.5, hauteur_m=0.3)) == 1
    (panneau,) = salle.shades
    assert panneau.geometry.area == pytest.approx(0.5 * 48.0, rel=0.01)
    assert {round(p.z, 2) for p in panneau.geometry.vertices} == {3.3}
    assert panneau.geometry.normal.z > 0
    assert panneau.properties.energy.pv_properties.rated_efficiency == 0.20
    assert salle.check_all(raise_exception=False) == ""


def _toit_de_30_par_12():
    return Model("bureaux", rooms=[Room.from_box("plateau", 30, 12, 6)])


def test_sans_les_nouvelles_cles_le_photovoltaique_reste_une_nappe_a_plat():
    modele = _toit_de_30_par_12()
    assert ps.poser(modele, ps.PhotovoltaiqueEnToiture()) == 1
    (nappe,) = modele.shades
    assert nappe.identifier == "photovoltaique_0"
    assert nappe.geometry.normal.z == pytest.approx(1.0)
    assert ps.puissance_crete_kw(modele) == pytest.approx(180 * 0.9 * 0.2)       # 32,4 kWc


def test_des_rangees_au_sud_inclinees_a_30_degres():
    modele = _toit_de_30_par_12()
    pv = ps.PhotovoltaiqueEnToiture(inclinaison_deg=30)
    rangees = ps.poser(modele, pv)
    # 11 m de toit utile du sud au nord, entraxe 1 m / 0,5 = 2 m, emprise d'une rangée 0,87 m : 6 rangées de 29 m.
    assert rangees == 6
    for rangee in modele.shades:
        n = rangee.geometry.normal
        assert n.z == pytest.approx(math.cos(math.radians(30)), abs=1e-6)
        assert n.y == pytest.approx(-0.5, abs=1e-6) and n.x == pytest.approx(0.0, abs=1e-6)     # vers le sud
        assert rangee.area == pytest.approx(29.0 * 1.0)
        assert min(p.z for p in rangee.vertices) == pytest.approx(6.3)
        assert max(p.z for p in rangee.vertices) == pytest.approx(6.8)
    sud = sorted(min(p.y for p in r.vertices) for r in modele.shades)
    assert [b - a for a, b in zip(sud, sud[1:])] == pytest.approx([2.0] * 5)      # l'entraxe
    assert modele.check_all(raise_exception=False) == ""


def test_des_rangees_est_ouest_ont_2_pans_dos_a_dos():
    modele = _toit_de_30_par_12()
    ps.poser(modele, ps.PhotovoltaiqueEnToiture(inclinaison_deg=10, est_ouest=True, couverture=0.9))
    est = [r for r in modele.shades if r.geometry.normal.x > 0]
    ouest = [r for r in modele.shades if r.geometry.normal.x < 0]
    assert len(est) == len(ouest) > 0
    assert all(r.geometry.normal.x == pytest.approx(math.sin(math.radians(10)), abs=1e-6) for r in est)
    # Les bords hauts se rejoignent au faîte.
    faite_est = {round(p.x, 6) for p in est[0].vertices if p.z > 6.4}
    faite_ouest = {round(p.x, 6) for r in ouest for p in r.vertices if p.z > 6.4}
    assert faite_est <= faite_ouest


def test_un_toit_trop_petit_ne_recoit_aucune_rangee():
    modele = Model("abri", rooms=[Room.from_box("abri", 2, 1, 3)])
    assert ps.poser(modele, ps.PhotovoltaiqueEnToiture(inclinaison_deg=30)) == 0


@pytest.mark.parametrize("cles", [dict(azimut_deg=180), dict(est_ouest=True), dict(retrait_m=1.0),
                                  dict(inclinaison_deg=75), dict(inclinaison_deg=30, azimut_deg=400)])
def test_les_cles_des_rangees_se_verifient(cles):
    with pytest.raises(ValueError):
        ps.PhotovoltaiqueEnToiture(**cles)

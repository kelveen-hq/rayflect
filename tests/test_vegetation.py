"""La végétation : le feuillage mesurable, son calendrier, les arbres, la pergola, la plante grimpante."""

import math

import pytest

from rayflect import vegetation as veg


def test_la_transparence_suit_la_loi_de_beer_lambert():
    assert veg.transparence_depuis_l_indice(0.0) == 1.0
    assert veg.transparence_depuis_l_indice(2.0) == pytest.approx(math.exp(-veg.EXTINCTION * 2.0))
    assert veg.transparence_depuis_l_indice(2.0, extinction=0.5) == pytest.approx(math.exp(-1.0))
    assert veg.transparence_depuis_l_indice(4.0) < veg.transparence_depuis_l_indice(2.0)


def test_les_branches_comptent_l_hiver():
    feuillage = veg.Feuillage("essai", indice_foliaire=4.0, indice_de_bois=0.8)
    assert feuillage.transparence_sans_feuilles == pytest.approx(math.exp(-veg.EXTINCTION * 0.8))
    assert feuillage.transparence_en_feuilles == pytest.approx(math.exp(-veg.EXTINCTION * 4.8))


def test_un_indice_negatif_est_refuse():
    with pytest.raises(ValueError):
        veg.Feuillage("essai", -1.0)


def test_les_feuilles_sortent_et_tombent_progressivement():
    feuillage = veg.ARBRE_CADUC_DENSE
    annee = feuillage.transparences_de_l_annee()
    assert len(annee) == 365
    assert annee[10] == pytest.approx(feuillage.transparence_sans_feuilles)         # janvier
    assert annee[200] == pytest.approx(feuillage.transparence_en_feuilles)          # juillet
    sortie = annee[104:104 + feuillage.jours_de_feuillaison]                        # à partir du 15 avril
    assert all(a > b for a, b in zip(sortie, sortie[1:]))                           # de plus en plus sombre
    chute = annee[304 - feuillage.jours_de_chute:304]
    assert all(a < b for a, b in zip(chute, chute[1:]))                             # de plus en plus clair


def test_un_feuillage_persistant_ne_change_pas():
    assert len(set(veg.LIERRE.transparences_de_l_annee())) == 1


def test_le_catalogue_est_coherent():
    for feuillage in veg.CATALOGUE:
        assert 0.0 < feuillage.transparence_en_feuilles < feuillage.transparence_sans_feuilles <= 1.0
    assert veg.ARBRE_CADUC_DENSE.transparence_en_feuilles < veg.ARBRE_CADUC_CLAIR.transparence_en_feuilles


def test_le_tilleul_du_catalogue_retrouve_les_transparences_mesurees():
    """Konarska et al. 2014 : 1,3 à 5,3 % en feuilles, 40 à 52 % sans ; Larsson 2011 : 0,56 pour le tilleul nu."""
    assert 0.013 <= veg.ARBRE_CADUC_DENSE.transparence_en_feuilles <= 0.053
    assert 0.40 <= veg.ARBRE_CADUC_DENSE.transparence_sans_feuilles <= 0.59


def test_le_pin_du_catalogue_retrouve_la_transparence_mesuree():
    assert veg.ARBRE_PERSISTANT.transparence_en_feuilles == pytest.approx(0.22, abs=0.01)     # Larsson 2011


def test_un_arbre_impossible_est_refuse():
    with pytest.raises(ValueError):
        veg.Arbre(0, 0, hauteur_m=5, tronc_m=6)
    with pytest.raises(ValueError):
        veg.Arbre(0, 0, diametre_m=0)


def test_un_alignement_espace_ses_arbres():
    rangee = veg.alignement((0, -6), (16, -6), 8.0)
    assert [(a.est_m, a.nord_m) for a in rangee] == [(0.0, -6.0), (8.0, -6.0), (16.0, -6.0)]
    assert len(veg.alignement((0, 0), (0, 0))) == 1


def test_la_couronne_est_un_prisme_ferme_a_la_bonne_hauteur():
    pytest.importorskip("honeybee_energy")
    ombres = veg.masques([veg.Arbre(10, -6, hauteur_m=12, diametre_m=8, tronc_m=3)], z_du_sol_m=1.0)
    assert len(ombres) == veg.PANS + 2
    hauteurs = [p.z for o in ombres for p in o.geometry.vertices]
    assert (min(hauteurs), max(hauteurs)) == pytest.approx((4.0, 13.0))
    assert {round(math.hypot(p.x - 10, p.y + 6), 3) for o in ombres for p in o.geometry.vertices} == {4.0}


def test_une_face_de_couronne_porte_la_racine_de_la_transparence():
    """Un rayon traverse 2 faces : 2 fois la racine redonne la transparence de la couronne."""
    pytest.importorskip("honeybee_energy")
    feuillage = veg.Feuillage("essai", indice_foliaire=math.log(1 / 0.25) / veg.EXTINCTION)        # 25 % en feuilles
    ombre = veg.masques([veg.Arbre(0, 0, feuillage=feuillage)])[0]
    valeurs = ombre.properties.energy.transmittance_schedule.values()
    assert valeurs[200 * 24] == pytest.approx(0.5)      # juillet : 0,5 × 0,5 = 0,25
    assert valeurs[10 * 24] == pytest.approx(1.0)       # janvier : pas de bois, tout passe


def test_les_arbres_identiques_partagent_leur_calendrier():
    pytest.importorskip("honeybee_energy")
    ombres = veg.masques(veg.alignement((0, -6), (16, -6)))
    assert len({id(o.properties.energy.transmittance_schedule) for o in ombres}) == 1


def _calendriers_des_ombres(modele) -> dict:
    """Les calendriers de transparence écrits dans le fichier d'EnergyPlus : nom, puis les valeurs qui le portent."""
    noms = {}
    for planning in modele.properties.energy.schedules:
        if planning.identifier.startswith(("feuillage_", "lames_saison_")):
            noms.setdefault(planning.identifier, []).append(tuple(planning.values()))
    return noms


def test_des_plantes_differentes_dans_un_scenario_ont_chacune_leur_calendrier(salle):
    """Un arbre et une pergola donnaient 2 calendriers « feuillage_0 » : EnergyPlus s'arrêtait."""
    salle.add_shades(veg.masques([veg.Arbre(4, -8)]))
    veg.poser(salle, veg.Pergola())
    veg.poser(salle, veg.Grimpante(feuillage=veg.LIERRE, orientations=("N",)))
    noms = _calendriers_des_ombres(salle)
    assert len(noms) == 3 and all(len(valeurs) == 1 for valeurs in noms.values())
    assert len({valeurs[0] for valeurs in noms.values()}) == 3


def test_2_plantes_du_meme_feuillage_partagent_un_calendrier(salle):
    veg.poser(salle, veg.Pergola(feuillage=veg.VIGNE_OU_GLYCINE))
    veg.poser(salle, veg.Grimpante(feuillage=veg.VIGNE_OU_GLYCINE, orientations=("N",)))
    noms = _calendriers_des_ombres(salle)
    assert len(noms) == 1 and all(len(valeurs) == 1 for valeurs in noms.values())


def test_2_jeux_de_lames_de_saison_aux_dates_differentes_ont_chacun_leur_calendrier(salle):
    from rayflect import protections_solaires as ps

    ps.poser(salle, ps.LamesSaisonnieres(orientations=("S",)))
    ps.poser(salle, ps.LamesSaisonnieres(orientations=("O",), debut_saison_chaude=(6, 1), fin_saison_chaude=(8, 31)))
    noms = _calendriers_des_ombres(salle)
    assert len(noms) >= 2 and all(len(valeurs) == 1 for valeurs in noms.values())


@pytest.fixture()
def salle():
    pytest.importorskip("honeybee_energy")
    from honeybee.model import Model
    from honeybee.room import Room
    piece = Room.from_box("salle", 8, 6, 3)
    for face in piece.faces:
        if face.type.name == "Wall":
            face.apertures_by_ratio(0.3)
    return Model("essai", rooms=[piece])


def test_la_pergola_ne_va_qu_au_sud_et_porte_la_transparence_entiere(salle):
    assert veg.poser(salle, veg.Pergola()) == 1
    (baie,) = [b for b in salle.apertures if b.outdoor_shades]
    assert veg._secteur(baie.azimuth) == "S"
    valeurs = baie.outdoor_shades[0].properties.energy.transmittance_schedule.values()
    assert valeurs[200 * 24] == pytest.approx(veg.VIGNE_OU_GLYCINE.transparence_en_feuilles, abs=0.03)
    assert salle.check_all(raise_exception=False) == ""


def test_la_plante_grimpante_couvre_les_murs_et_laisse_les_baies(salle):
    crees = veg.poser(salle, veg.Grimpante())
    assert crees >= 4
    aire_des_murs_pleins = sum(f.punched_geometry.area for f in salle.rooms[0].faces if f.type.name == "Wall")
    assert sum(o.geometry.area for o in salle.shades) == pytest.approx(aire_des_murs_pleins, rel=0.01)
    assert salle.check_all(raise_exception=False) == ""


def test_une_plante_inconnue_est_refusee(salle):
    with pytest.raises(TypeError):
        veg.poser(salle, object.__new__(type("Autre", (), {"feuillage": veg.LIERRE, "orientations": None})))


def test_avec_du_feuillage_les_ombres_gardent_la_methode_geometrique():
    """La méthode par la carte graphique rend opaque tout masque à demi transparent : mesuré dans EnergyPlus."""
    pytest.importorskip("honeybee_energy")
    from honeybee.model import Model
    from honeybee.room import Room
    from honeybee.shade import Shade
    from honeybee_energy.simulation.parameter import SimulationParameter
    from ladybug_geometry.geometry3d import Face3D, Point3D
    from rayflect import environnement as env

    mur = Shade("mur_voisin", Face3D([Point3D(0, -9, 0), Point3D(8, -9, 0), Point3D(8, -9, 9), Point3D(0, -9, 9)]),
                is_detached=True)
    opaque = Model("opaque", rooms=[Room.from_box("salle", 8, 6, 3)], orphaned_shades=[mur])
    arbore = Model("arbore", rooms=[Room.from_box("salle2", 8, 6, 3)], orphaned_shades=veg.masques([veg.Arbre(4, -6)]))
    assert env.regler_le_calcul_des_ombres(SimulationParameter(), opaque) == "PixelCounting"
    assert env.regler_le_calcul_des_ombres(SimulationParameter(), arbore) == "PolygonClipping"


@pytest.mark.parametrize("sans_reflets, attendu", [(True, "FullExterior"), (False, "FullExteriorWithReflections")])
def test_le_reglage_des_masques_transparents(sans_reflets, attendu):
    pytest.importorskip("honeybee_energy")
    from honeybee_energy.simulation.parameter import SimulationParameter
    from rayflect import environnement as env

    p = SimulationParameter()
    env.regler_pour_des_masques_transparents(p, sans_reflets=sans_reflets)
    assert p.shadow_calculation.solar_distribution == attendu
    assert p.shadow_calculation.calculation_method == "PolygonClipping"


def test_les_plantes_gardent_les_reflets_les_bannes_et_les_lames_de_saison_les_coupent():
    """Sans les reflets, le mur derrière une plante reçoit tout le soleil renvoyé par le sol : mesuré dans EnergyPlus."""
    pytest.importorskip("honeybee_energy")
    from rayflect import etude, fermetures
    from rayflect import protections_solaires as ps

    reglage = etude._reglage_des_masques
    for plante in (veg.Arbre(4, -6), veg.Pergola(), veg.Grimpante()):
        assert reglage([plante]) == (True, False, False), plante
    assert reglage([veg.MurVegetal()]) == (False, False, False)
    for efface in (fermetures.StoreToile(), ps.LamesSaisonnieres()):
        assert reglage([efface, ps.Casquette()]) == (True, True, True), efface
        for plante in (veg.Pergola(), veg.MurVegetal()):
            assert reglage([efface, plante]) == (True, True, False), (efface, plante)
    assert reglage([ps.Casquette(), ps.BSO(), fermetures.StoreToile(pose="vertical")]) == (False, False, False)


def _plan_du_mur(ombre):
    """Les points d'un masque vertical, dans le plan de son mur (le long du mur, hauteur)."""
    le_long_de_x = abs(ombre.geometry.normal.y) > 0.5
    return [((v.x if le_long_de_x else v.y), v.z) for v in ombre.geometry.vertices]


def test_le_mur_nord_du_logement_donne_des_masques_convexes_sans_recouvrement():
    """Le cas refusé par EnergyPlus le 16/12/2026 : 3 niveaux, 7 baies au nord. La coupe du mur à travers ses baies
    rendait un morceau qui repassait par un même point, non convexe et posé sur un autre morceau."""
    pytest.importorskip("honeybee_energy")
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    from rayflect import geometrie
    from rayflect.io import releve_par_chiffres, releve_vers_honeybee

    releve = releve_par_chiffres.lire(longueur_m=30.0, largeur_m=12.0, niveaux=3, hauteur_d_etage_m=3.0,
                                      vitrage_m2={"S": 60.0, "N": 40.0})
    releve = releve[0] if isinstance(releve, tuple) else releve
    for plante, poser in ((veg.Grimpante(), veg.poser), (veg.MurVegetal(), veg.poser_le_mur_vegetal)):
        modele, _ = releve_vers_honeybee.convertir(releve, "b", None, coupler_les_niveaux=True)
        poser(modele, plante)
        assert all(geometrie.est_convexe(_plan_du_mur(o)) for o in modele.shades)
        for face in modele.faces:
            if face.type.name != "Wall" or face.boundary_condition.name != "Outdoors":
                continue
            morceaux = [Polygon(_plan_du_mur(o)) for o in modele.shades if o.identifier.startswith(face.identifier + "_")]
            reunis = unary_union(morceaux)
            assert sum(m.area for m in morceaux) == pytest.approx(reunis.area, abs=1e-6)        # aucun recouvrement
            assert reunis.area == pytest.approx(face.punched_geometry.area, abs=1e-4)          # même aire
            le_long_de_x = abs(face.normal.y) > 0.5
            for baie in face.apertures:
                vitre = Polygon([((v.x if le_long_de_x else v.y), v.z) for v in baie.geometry.vertices])
                assert reunis.intersection(vitre).area < 1e-6                                    # baies dégagées


def test_un_contour_qui_repasse_par_un_meme_point_n_est_pas_convexe():
    pytest.importorskip("ladybug_geometry")
    from ladybug_geometry.geometry3d import Face3D, Point3D
    from rayflect import geometrie

    # Le morceau rendu par la coupe du mur nord : D, A, B, C, D (le mur est en y = 12,15).
    points = [(28.538, 1.0), (30.0, 3.0), (30.0, 0.0), (27.177, 1.0), (28.538, 1.0)]
    assert not geometrie.est_convexe(points)
    face = Face3D([Point3D(x, 12.15, z) for x, z in points])
    morceaux = geometrie.convexes(face)
    assert len(morceaux) >= 2
    assert all(geometrie.est_convexe([(v.x, v.z) for v in m.vertices]) for m in morceaux)
    assert sum(m.area for m in morceaux) == pytest.approx(2.193 + 0.6805, abs=0.01)


class _Serie:
    def __init__(self, valeurs):
        self.values = valeurs


class _Meteo:
    """Une météo d'essai : air à 20 °C, ciel à 5 °C (son rayonnement infrarouge), toute l'année."""
    def __init__(self):
        self.dry_bulb_temperature = _Serie([20.0] * 8760)
        self.horizontal_infrared_radiation_intensity = _Serie([5.67e-8 * 278.15 ** 4] * 8760)


def test_derriere_la_grimpante_le_mur_voit_les_feuilles_l_ete_et_le_ciel_par_les_branches_l_hiver():
    donnees = {"feuillage": [2.8, 0.9, False, [4, 25], [10, 31], 21, 30], "couvert": 1.0}
    vu = veg.ciel_derriere_la_grimpante(_Meteo(), donnees)
    nu = veg.ciel_derriere_la_grimpante(_Meteo(), {**donnees, "couvert": 0.0})
    ete, hiver = 200 * 24, 15 * 24
    # Mur nu : le ciel de l'équation d'EnergyPlus, √0,5 de ciel et le reste à l'air :
    # (0,707 × 278,15⁴ + 0,293 × 293,15⁴)^¼.
    assert nu[ete] == pytest.approx(((0.5 ** 0.5) * 278.15 ** 4 + (1 - 0.5 ** 0.5) * 293.15 ** 4) ** 0.25 - 273.15, abs=0.01)
    assert nu[hiver] == pytest.approx(nu[ete])
    # En pleines feuilles (transparence 0,075), le mur voit presque l'air ; nu l'hiver (0,53), la moitié de son ciel.
    assert 20.0 - vu[ete] < 0.1 * (20.0 - nu[ete])
    assert 0.4 * (20.0 - nu[ete]) < 20.0 - vu[hiver] < 0.6 * (20.0 - nu[ete])
    # Une plante qui ne couvre que la moitié du mur en cache moins.
    moitie = veg.ciel_derriere_la_grimpante(_Meteo(), {**donnees, "couvert": 0.5})
    assert vu[ete] > moitie[ete] > nu[ete]


def test_chaque_mur_couvert_d_une_grimpante_voit_le_feuillage_dans_energyplus(salle, tmp_path):
    veg.poser(salle, veg.Grimpante())
    murs = [f for f in salle.rooms[0].faces if f.type.name == "Wall"]
    assert all(f.user_data["grimpante"]["couvert"] == pytest.approx(1.0) for f in murs)
    texte = veg.texte_des_murs_vegetaux(salle, _Meteo(), tmp_path)
    assert texte.count("SurfaceProperty:LocalEnvironment") == len(murs)
    assert texte.count("SurfaceProperty:SurroundingSurfaces") == len(murs)
    assert "0.0, , 0.5000, , feuillage, 0.5000" in texte                  # ciel caché, sol gardé
    assert (tmp_path / "grimpante_0.csv").exists()


def test_une_grimpante_jeune_ne_couvre_qu_une_part_du_mur(salle):
    veg.poser(salle, veg.Grimpante(hauteur_couverte_m=1.5))
    (sud,) = [f for f in salle.rooms[0].faces if f.type.name == "Wall" and veg._secteur(f.azimuth) == "S"]
    assert 0.2 < sud.user_data["grimpante"]["couvert"] < 0.8


def test_un_mur_vegetal_garde_son_propre_environnement_devant_une_grimpante(salle, tmp_path):
    veg.poser(salle, veg.Grimpante())
    veg.poser_le_mur_vegetal(salle, veg.MurVegetal(orientations=("S",), arrose=False))
    murs = [f for f in salle.rooms[0].faces if f.type.name == "Wall"]
    texte = veg._texte_des_grimpantes(salle, _Meteo(), tmp_path)
    assert texte.count("SurfaceProperty:LocalEnvironment") == len(murs) - 1



def test_le_compte_rendu_dit_la_borne_de_la_fraicheur_non_comptee():
    assert veg.dire_la_fraicheur([veg.Grimpante()]) == [veg.BORNE_DES_FEUILLES]
    assert veg.dire_la_fraicheur([veg.Arbre(0.0, 5.0), veg.Arbre(8.0, 5.0), veg.Pergola()]) == [veg.BORNE_DE_L_AIR]
    assert veg.dire_la_fraicheur([veg.MurVegetal()]) == []
    assert "378" in veg.BORNE_DE_L_AIR and "8 °C.h" in veg.BORNE_DES_FEUILLES
    assert any("ciel" in ligne for ligne in veg.dire(veg.Grimpante()))


def test_le_compte_rendu_dit_le_soleil_d_hiver_cache_derriere_une_plante_nue():
    for caduc in (veg.Grimpante(), veg.Pergola(), veg.Arbre(0.0, 5.0)):
        assert veg.dire_l_hiver([caduc]) == [veg.HIVER_DERRIERE_LES_PLANTES]
    assert veg.dire_l_hiver([veg.Arbre(0.0, 5.0, feuillage=veg.ARBRE_PERSISTANT)]) == []
    assert veg.dire_l_hiver([veg.Grimpante(feuillage=veg.LIERRE), veg.MurVegetal()]) == []
    assert "940" in veg.HIVER_DERRIERE_LES_PLANTES

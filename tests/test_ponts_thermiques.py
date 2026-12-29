"""Les ponts thermiques de liaison (rayflect.ponts_thermiques) : les ψ de la 3CL, les longueurs lues sur la géométrie,
la pose dans le U des murs, la clé d'étude (comptés par défaut, `false` pour l'ancien calcul). Sans calcul ;
EnergyPlus les joue dans test_ponts_thermiques_energyplus.py.

Les ψ attendus sont recopiés de la version officielle consolidée d'octobre 2021 de la 3CL-DPE 2021 (§3.4, p. 35 à 37),
relue le 10/12/2026 : ils ne sont pas relus dans le module qu'on essaie.
"""

import pytest

pytest.importorskip("honeybee_energy")
from honeybee.boundarycondition import boundary_conditions as limites  # noqa: E402
from honeybee.model import Model  # noqa: E402
from honeybee.room import Room  # noqa: E402
from ladybug_geometry.geometry3d import Point3D  # noqa: E402

from rayflect import etude, hypotheses as hyp, ponts_thermiques as pt, protections_solaires as ps  # noqa: E402


@pytest.mark.parametrize("table, cles, attendu", [
    (pt.PLANCHER_BAS, ("non_isole", "non_isole"), 0.39), (pt.PLANCHER_BAS, ("iti", "ite"), 0.71),
    (pt.PLANCHER_BAS, ("ite", "iti"), 0.48), (pt.PLANCHER_BAS, ("itr", "ite"), 0.45),
    (pt.PLANCHER_INTERMEDIAIRE, ("iti",), 0.92), (pt.PLANCHER_INTERMEDIAIRE, ("ite",), 0.13),
    (pt.PLANCHER_HAUT, ("iti", "ite"), 0.75), (pt.PLANCHER_HAUT, ("non_isole", "iti"), 0.83),
    (pt.PLANCHER_HAUT, ("ite", "non_isole"), 0.55), (pt.REFEND, ("non_isole",), 0.73), (pt.REFEND, ("itr",), 0.20),
    (pt.MENUISERIE, (("ite", False), "nu_interieur"), (0.90, 0.80)),
    (pt.MENUISERIE, (("non_isole", False), "tunnel"), (0.31, 0.19)),
    (pt.MENUISERIE, (("iti", True), "nu_exterieur"), (0.22, 0.18)),
])
def test_les_psi_sont_ceux_de_la_3cl_officielle(table, cles, attendu):
    valeur = table
    for cle in cles:
        valeur = valeur[cle]
    assert valeur == attendu


def test_le_balcon_lit_la_meme_table():
    assert ps.PSI_PLANCHER_MUR_3CL == {"non_isole": 0.86, "iti": 0.92, "itr": 0.24}


@pytest.mark.parametrize("periode, murs, sur_le_sol, autre, haut", [
    ("avant_1948", "non_isole", "non_isole", "non_isole", "non_isole"),
    ("1949_1974", "non_isole", "non_isole", "non_isole", "non_isole"),
    ("1989_2000", "iti", "non_isole", "ite", "ite"),
    ("2006_2012", "iti", "ite", "ite", "ite"),
])
def test_l_isolation_inconnue_suit_la_periode_comme_la_3cl(periode, murs, sur_le_sol, autre, haut):
    types = pt.isolations(pt.PontsThermiques(), periode, hyp.Parois())
    assert [types[c][0] for c in ("murs", "plancher_bas_sur_le_sol", "plancher_bas_autre", "plancher_haut")] == \
        [murs, sur_le_sol, autre, haut]
    assert all("3CL p. 33" in origine for _valeur, origine in types.values())


def test_ce_que_l_etude_dit_passe_avant_la_periode():
    types = pt.isolations(pt.PontsThermiques(plancher_haut="iti"), "avant_1948",
                          hyp.Parois(isolation_des_murs="exterieure", isolant_du_plancher_cm=8))
    assert types["murs"] == ("ite", "[parois] isolation_des_murs")
    assert types["plancher_bas_sur_le_sol"][0] == "ite" and types["plancher_haut"] == ("iti", "donné")
    assert pt.isolations(pt.PontsThermiques(), "avant_1948", hyp.Parois(inertie="legere"))["murs"][0] == "itr"


def test_des_parois_legeres_ne_gardent_que_le_pont_des_menuiseries():
    types = pt.isolations(pt.PontsThermiques(), "2013_2020", hyp.Parois(inertie="legere"))
    psi = pt.coefficients(pt.PontsThermiques(), types, lourd=False)
    assert {cle: v for cle, (v, _o) in psi.items()} == {
        "plancher_bas_sur_le_sol": 0.0, "plancher_bas_autre": 0.0, "plancher_intermediaire": 0.0,
        "plancher_haut": 0.0, "refend": 0.0, "menuiserie": 0.2}


def test_la_menuiserie_par_defaut_est_une_hypothese_dite():
    types = pt.isolations(pt.PontsThermiques(), "1949_1974", hyp.Parois())
    valeur, origine = pt.coefficients(pt.PontsThermiques(), types, lourd=True)["menuiserie"]
    assert valeur == 0.31 and "en tunnel [H]" in origine and "dormant 5 cm [H]" in origine
    donne = pt.PontsThermiques(menuiseries="nu_interieur", dormant_cm=10, retour_d_isolant=False, murs="ite")
    valeur, origine = pt.coefficients(donne, pt.isolations(donne, "1949_1974", hyp.Parois()), lourd=True)["menuiserie"]
    assert valeur == 0.80 and "[H]" not in origine


def _immeuble(niveaux=2, mitoyen=False):
    """Des pièces de 10 × 6 × 3 m empilées : le sol sous la première, le dehors sur la dernière, une fenêtre de 2 m² au
    sud de chaque niveau, aux proportions du mur (10 × 3 réduit de √(2/30))."""
    pieces = []
    for n in range(niveaux):
        piece = Room.from_box(f"niveau_{n}", 10, 6, 3, origin=Point3D(0, 0, 3 * n))
        for face in piece.faces:
            if face.type.name == "Floor":
                face.boundary_condition = limites.ground if n == 0 else limites.adiabatic
            elif face.type.name == "RoofCeiling":
                face.boundary_condition = limites.outdoors if n == niveaux - 1 else limites.adiabatic
        sud = [f for f in piece.faces if f.type.name == "Wall" and abs(f.normal.y + 1) < 1e-6][0]
        sud.apertures_by_ratio(2.0 / sud.area)
        if mitoyen:
            est = [f for f in piece.faces if f.type.name == "Wall" and abs(f.normal.x - 1) < 1e-6][0]
            est.boundary_condition = limites.adiabatic
        pieces.append(piece)
    return Model("immeuble", rooms=pieces)


def test_les_longueurs_se_lisent_sur_la_geometrie():
    longueurs = pt.lineaires(_immeuble(3))
    bas, milieu, haut = (longueurs[f"niveau_{n}"] for n in range(3))
    assert bas["plancher_bas_sur_le_sol"] == pytest.approx(32.0) and bas["plancher_intermediaire"] == 0
    assert milieu["plancher_intermediaire"] == pytest.approx(32.0) and milieu["plancher_haut"] == 0
    assert haut["plancher_intermediaire"] == pytest.approx(32.0) and haut["plancher_haut"] == pytest.approx(32.0)
    assert all(c["menuiserie"] == pytest.approx(2 * (10 + 3) * (2 / 30) ** 0.5) for c in longueurs.values())
    assert bas["aire_opaque_m2"] == pytest.approx(32 * 3 - 2.0, rel=1e-3)


def test_un_mur_mitoyen_ne_porte_pas_de_pont():
    longueurs = pt.lineaires(_immeuble(2, mitoyen=True))
    assert longueurs["niveau_0"]["plancher_bas_sur_le_sol"] == pytest.approx(32.0 - 6.0)
    assert longueurs["niveau_1"]["plancher_haut"] == pytest.approx(32.0 - 6.0)


def test_le_refend_forfaitaire_de_la_3cl():
    # La hauteur sous plafond : 3 m d'un plancher au suivant, moins les 20 cm du plancher du modèle [H].
    longueur, hsp, niveaux = pt.refend_forfaitaire(_immeuble(3), logements=12)
    assert (hsp, niveaux) == (pytest.approx(2.8), 3)
    assert longueur == pytest.approx(2 * 2.8 * (12 - 3))
    assert pt.hauteur_sous_plafond(_immeuble(3)) == (pytest.approx(2.8), pytest.approx(3.0))
    assert pt.refend_forfaitaire(_immeuble(3), logements=2)[0] == 0.0


def test_la_pose_ajoute_psi_fois_l_au_u_fois_a_des_murs():
    modele = _immeuble(2)
    hyp.appliquer(modele, hyp.Hypotheses(usage="logement", periode="1949_1974"))
    avant = pt.deperditions_des_parois(modele)
    menuiseries_m = sum(c["menuiserie"] for c in pt.lineaires(modele).values())
    dit, decompte = pt.poser(modele, pt.PontsThermiques(logements=6), "1949_1974", hyp.Parois(), "logement")
    # Non isolé (avant 1975) : sol 0,39 ; intermédiaire 0,86 ; haut 0,30 ; refend 0,73 × 2 × 2,8 × (6 − 2) ; tunnel 0,31.
    a_la_main = 0.39 * 32 + 0.86 * 32 + 0.30 * 32 + 0.73 * 22.4 + 0.31 * menuiseries_m
    assert decompte["refend"] == pytest.approx(0.73 * 22.4)
    assert decompte["ponts"] == pytest.approx(a_la_main)
    assert pt.deperditions_des_parois(modele) == pytest.approx(avant + decompte["ponts"], rel=1e-3)
    assert decompte["parois"] == pytest.approx(avant)
    assert "W/K" in dit[0] and any("refend / mur : ψ = 0.73" in d for d in dit)


@pytest.mark.parametrize("periode, ratio, texte", [
    ("2013_2020", 0.28, "RT2012"), ("2021_et_apres", 0.33, "RE2020")])
def test_apres_2012_la_norme_borne_les_ponts(periode, ratio, texte):
    """RT2012 (art. 19 et 16) et RE2020 (art. 22, II), lus le 29/12/2026 : 0,6 W/m.K au plancher intermédiaire, puis
    0,28 ou 0,33 W/K par m² sur l'ensemble. ITI après 2001 : sol 0,71, intermédiaire 0,92, haut 0,75, menuiserie 0."""
    def pose(**dit_de_l_etude):
        modele = _immeuble(2)
        hyp.appliquer(modele, hyp.Hypotheses(usage="logement", periode=periode))
        avant = pt.deperditions_des_parois(modele)
        dit, decompte = pt.poser(modele, pt.PontsThermiques(**dit_de_l_etude), periode, hyp.Parois(), "logement")
        assert pt.deperditions_des_parois(modele) == pytest.approx(avant + decompte["ponts"], rel=1e-3)
        return dit, decompte
    dit, decompte = pose()
    somme = (0.71 + 0.6 + 0.75) * 32
    assert somme > ratio * 120 and decompte["ponts"] == pytest.approx(ratio * 120)      # 2 niveaux de 60 m²
    assert decompte["plancher_haut"] == pytest.approx(0.75 * 32 * ratio * 120 / somme)
    assert f"bornés par la {texte}" in dit[0] and "atteinte, les 66 W/K" in dit[-1]
    assert any("ψ = 0.6 W/m.K (plafond [S]" in d and "au lieu de 0,92" in d for d in dit)
    dit, decompte = pose(plafond_de_la_norme=False)                                      # la 3CL seule
    assert decompte["ponts"] == pytest.approx((0.71 + 0.92 + 0.75) * 32) and "bornés" not in dit[0]


def test_sous_la_limite_seul_le_plancher_intermediaire_est_borne():
    modele = Model("grand", rooms=[])
    for n in range(2):
        piece = Room.from_box(f"niveau_{n}", 40, 30, 3, origin=Point3D(0, 0, 3 * n))
        for face in piece.faces:
            if face.type.name == "Floor":
                face.boundary_condition = limites.ground if n == 0 else limites.adiabatic
            elif face.type.name == "RoofCeiling":
                face.boundary_condition = limites.outdoors if n == 1 else limites.adiabatic
        modele.add_room(piece)
    hyp.appliquer(modele, hyp.Hypotheses(usage="bureau", periode="2013_2020"))
    dit, decompte = pt.poser(modele, pt.PontsThermiques(), "2013_2020", hyp.Parois(), "bureau")
    assert decompte["ponts"] == pytest.approx((0.71 + 0.6 + 0.75) * 140) and dit[-1].endswith("non atteinte")


@pytest.mark.parametrize("periode", ["avant_1948", "1975_1988", "2001_2005", "2006_2012"])
def test_avant_2013_rien_n_est_borne(periode):
    assert pt.norme(pt.PontsThermiques(), periode) is None


def test_sans_logements_le_refend_n_est_pas_compte_et_le_dit():
    modele = _immeuble(2)
    hyp.appliquer(modele, hyp.Hypotheses(usage="logement", periode="1949_1974"))
    dit, decompte = pt.poser(modele, pt.PontsThermiques(), "1949_1974", hyp.Parois(), "logement")
    assert decompte["refend"] == 0 and "refends non comptés, faute du nombre de logements" in dit[0]
    assert "menuiseries en tunnel [H]" in dit[0]


def test_un_usage_non_residentiel_emprunte_les_psi_sans_refend():
    modele = _immeuble(2)
    hyp.appliquer(modele, hyp.Hypotheses(usage="bureau", periode="1949_1974"))
    dit, decompte = pt.poser(modele, pt.PontsThermiques(logements=6), "1949_1974", hyp.Parois(), "bureau")
    assert decompte["refend"] == 0 and decompte["plancher_intermediaire"] == pytest.approx(0.86 * 32)
    assert "empruntés aux logements pour un usage non résidentiel [H]" in dit[0]


def test_un_balcon_qui_porte_son_pont_l_emporte_sur_la_liaison_sous_sa_dalle():
    """Pas de double compte : la liaison plancher / mur sous la dalle d'un balcon qui porte son ψ n'est pas comptée."""
    sans = pt.lineaires(_immeuble(3))
    balcon = ps.Balcon(orientations=("S",), isolation_du_mur="non_isole")
    avec = pt.lineaires(_immeuble(3), balcons=[balcon])
    # Le haut du mur sud de chaque niveau porte le balcon : 2 liaisons intermédiaires et le plancher haut, 10 m chacune.
    assert sum(c["sous_balcon"] for c in avec.values()) == pytest.approx(30.0)
    for cle in ("plancher_intermediaire", "plancher_haut"):
        assert sum(c[cle] for c in avec.values()) == pytest.approx(sum(c[cle] for c in sans.values()) - (20 if cle ==
                                                                   "plancher_intermediaire" else 10))
    assert sum(c["plancher_bas_sur_le_sol"] for c in avec.values()) == pytest.approx(32.0)


@pytest.mark.parametrize("donnee, message", [
    ({"murs": "isole"}, "murs"), ({"dormant_cm": 7}, "5 ou 10"), ({"logements": 0}, "logements"),
    ({"plafond_de_la_norme": "non"}, "plafond_de_la_norme"),
    ({"psi": 0.5}, "clé inconnue"), ("oui", "true, false"),
])
def test_la_cle_refuse_ce_qu_elle_ne_connait_pas(donnee, message):
    with pytest.raises(ValueError, match=message):
        pt.lire(donnee)


def test_la_cle_d_etude(tmp_path):
    base = '''usage = "logement"
[batiment]
longueur_m = 10.0
largeur_m = 6.0
niveaux = 2
{ponts}
[[scenario]]
nom = "tel quel"
{element}
'''
    fichier = tmp_path / "e.toml"
    fichier.write_text(base.format(ponts="", element=""), encoding="utf-8")
    assert etude.lire(fichier).ponts_thermiques == pt.PontsThermiques()             # comptés par défaut
    fichier.write_text("ponts_thermiques = false\n" + base.format(ponts="", element=""), encoding="utf-8")
    assert etude.lire(fichier).ponts_thermiques is None                             # l'ancien calcul
    fichier.write_text(base.format(ponts="[ponts_thermiques]\nlogements = 4", element=""), encoding="utf-8")
    assert etude.lire(fichier).ponts_thermiques == pt.PontsThermiques(logements=4)
    fichier.write_text(base.format(ponts="[ponts_thermiques]\nmurs = 'beton'", element=""), encoding="utf-8")
    with pytest.raises(etude.EtudeInvalide, match="ponts_thermiques"):
        etude.lire(fichier)
    balcon = '[[scenario.element]]\ntype = "balcon"\nisolation_du_mur = "iti"'
    fichier.write_text(base.format(ponts="[ponts_thermiques]", element=balcon), encoding="utf-8")
    with pytest.raises(etude.EtudeInvalide, match="2 fois"):
        etude.lire(fichier)
    fichier.write_text(base.format(ponts="", element=balcon), encoding="utf-8")       # par défaut, le balcon l'emporte
    assert etude.lire(fichier).ponts_thermiques == pt.PontsThermiques()

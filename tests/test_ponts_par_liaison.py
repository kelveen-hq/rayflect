"""Les ponts thermiques donnés liaison par liaison (ticket 22, rayflect.ponts_thermiques) : la lecture de la liste et
ses refus, les règles de longueur lues sur le modèle, la pose par destination (dehors, sol, local), la borne d'une
somme négative, et le contrôle statique des maisons jumelles de Holzkirchen : leurs ponts, donnés tels que les écrit
verification/maisons_jumelles.py, rendent le même total par destination. Sans EnergyPlus."""

import sys
from pathlib import Path

import pytest

pytest.importorskip("honeybee_energy")
from honeybee.boundarycondition import boundary_conditions as limites  # noqa: E402
from honeybee.model import Model  # noqa: E402
from honeybee.room import Room  # noqa: E402
from ladybug_geometry.geometry3d import Point3D  # noqa: E402

from rayflect import etude, exterieur, hypotheses as hyp, ponts_thermiques as pt  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "verification"))
import maisons_jumelles as mj  # noqa: E402


def _immeuble(niveaux=2, sol=True):
    """Des pièces de 10 × 6 × 3 m empilées, le sol sous la première, le dehors sur la dernière, une fenêtre de 2 m² au
    sud de chaque niveau ; les constructions de la période 1975-1988."""
    pieces = []
    for n in range(niveaux):
        piece = Room.from_box(f"niveau_{n}", 10, 6, 3, origin=Point3D(0, 0, 3 * n))
        for face in piece.faces:
            if face.type.name == "Floor":
                face.boundary_condition = limites.ground if n == 0 and sol else limites.adiabatic
            elif face.type.name == "RoofCeiling":
                face.boundary_condition = limites.outdoors if n == niveaux - 1 else limites.adiabatic
        sud = [f for f in piece.faces if f.type.name == "Wall" and abs(f.normal.y + 1) < 1e-6][0]
        sud.apertures_by_ratio(2.0 / sud.area)
        pieces.append(piece)
    modele = Model("immeuble", rooms=pieces)
    hyp.appliquer(modele, hyp.Hypotheses(usage="logement", periode="1975_1988"))
    return modele


RANGS = {"niveau_0": 0, "niveau_1": 1}


def _liste(*liaisons, ponctuels=(), dimensions="exterieures"):
    return pt.PontsThermiques(dimensions=dimensions, liaisons=tuple(pt.Liaison(**x) for x in liaisons),
                              ponctuels=tuple(pt.Ponctuel(**x) for x in ponctuels))


# --- La lecture ---------------------------------------------------------------------------------------------

def test_la_liste_se_lit_dans_la_table_et_remplace_les_forfaits():
    lue = pt.lire({"dimensions": "exterieures",
                   "liaison": [{"nom": "angles", "psi_w_m_k": -0.095, "regle": "angles_sortants"},
                               {"nom": "cave", "psi_w_m_k": 0.044, "longueur_m": 30.8, "vers": "local"}],
                   "ponctuel": [{"nom": "poteaux", "chi_w_k": 0.656, "nombre": 4, "vers": "local"}]})
    assert lue.liste and lue.liaisons[1] == pt.Liaison("cave", 0.044, 30.8, None, "local")
    assert lue.ponctuels[0].nombre == 4 and not pt.lire(True).liste


@pytest.mark.parametrize("donnee, message", [
    ({"liaison": [{"nom": "a", "psi_w_m_k": 0.1, "longueur_m": 2}]}, "dimensions : None ; à dire"),
    ({"dimensions": "exterieures", "logements": 6, "liaison": [{"nom": "a", "psi_w_m_k": 0.1, "longueur_m": 2}]},
     "logements : ne servent qu'aux forfaits"),
    ({"dimensions": "exterieures"}, "ne sert qu'avec une liste"),
    ({"dimensions": "axe", "liaison": [{"nom": "a", "psi_w_m_k": 0.1, "longueur_m": 2}]}, "interieures ou exterieures"),
    ({"dimensions": "exterieures", "liaison": [{"nom": "a", "psi_w_m_k": 0.1}]}, "longueur_m .* ou regle"),
    ({"dimensions": "exterieures", "liaison": [{"nom": "a", "psi_w_m_k": 0.1, "longueur_m": 2, "regle": "menuiserie"}]},
     "l'une ou l'autre"),
    ({"dimensions": "exterieures", "liaison": [{"nom": "a", "psi_w_m_k": 0.1, "regle": "coins"}]}, "regle : « coins »"),
    ({"dimensions": "exterieures", "liaison": [{"nom": "a", "psi_w_m_k": 0.1, "longueur_m": 2, "vers": "cave"}]},
     "vers : « cave »"),
    ({"dimensions": "exterieures", "liaison": [{"nom": "a", "psi_w_m_k": 0.1, "longueur_m": 2, "niveau": 0}]},
     "restreignent une règle"),
    ({"dimensions": "exterieures", "liaison": [{"nom": "a", "psi_w_m_k": 0.1, "regle": "menuiserie",
                                                "orientations": ["Sud"]}]}, "orientations"),
    ({"dimensions": "exterieures", "liaison": [{"nom": "a", "psi": 0.1, "longueur_m": 2}]}, "clés inconnues : psi"),
    ({"dimensions": "exterieures", "ponctuel": [{"nom": "p", "chi_w_k": 0.5, "nombre": 0}]}, "nombre : 0"),
    ({"dimensions": "exterieures", "liaison": [{"nom": "a", "psi_w_m_k": 0.1, "longueur_m": 2}],
      "ponctuel": [{"nom": "a", "chi_w_k": 0.5}]}, "nom donné 2 fois : a"),
])
def test_une_liste_mal_donnee_dit_ce_qui_ne_va_pas(donnee, message):
    with pytest.raises(ValueError, match=message):
        pt.lire(donnee)


# --- Les règles de longueur ---------------------------------------------------------------------------------

def test_les_regles_mesurent_le_modele_niveau_par_niveau():
    modele = _immeuble(2)
    baie = (2.0 / 30.0) ** 0.5                                     # la fenêtre : 10 × 3 réduit de √(2/30)
    mesure = lambda regle, **k: pt.longueurs_par_regle(modele, regle, rangs=RANGS, **k)  # noqa: E731
    assert mesure("plancher_bas_sur_le_sol") == {"niveau_0": pytest.approx(32.0)}
    assert mesure("plancher_bas") == {"niveau_0": pytest.approx(32.0)}
    assert mesure("plancher_intermediaire") == {"niveau_1": pytest.approx(32.0)}
    assert mesure("plancher_haut") == {"niveau_1": pytest.approx(32.0)}
    assert mesure("angles_sortants") == {"niveau_0": pytest.approx(12.0), "niveau_1": pytest.approx(12.0)}
    assert mesure("angles_rentrants") == {}
    assert mesure("angles_sortants", niveau=1) == {"niveau_1": pytest.approx(12.0)}
    assert sum(mesure("pourtour_des_baies").values()) == pytest.approx(2 * 2 * (10 + 3) * baie)
    assert mesure("tableaux_des_baies", niveau=0)["niveau_0"] == pytest.approx(2 * 3 * baie)
    assert mesure("linteaux_des_baies", niveau=0)["niveau_0"] == pytest.approx(10 * baie)
    assert mesure("appuis_des_baies", niveau=0)["niveau_0"] == pytest.approx(10 * baie)
    assert mesure("pourtour_des_baies", orientations=("N",)) == {}
    # Avec les orientations, un angle compte si l'un de ses 2 murs y est : le mur sud en a 2 par niveau.
    assert sum(mesure("angles_sortants", orientations=("S",)).values()) == pytest.approx(12.0)
    # Les règles de la 3CL mesurent comme la 3CL.
    longueurs = pt.lineaires(modele)
    for regle in ("plancher_bas_sur_le_sol", "plancher_intermediaire", "plancher_haut", "menuiserie"):
        assert sum(mesure(regle).values()) == pytest.approx(sum(c[regle] for c in longueurs.values()))


def test_un_angle_rentrant_se_reconnait():
    from ladybug_geometry.geometry3d import Face3D, Polyface3D

    # Un L de 3 m de haut : 5 angles saillants, 1 rentrant.
    pied = Face3D([Point3D(x, y, 0) for x, y in ((0, 0), (10, 0), (10, 4), (4, 4), (4, 10), (0, 10))])
    piece = Room.from_polyface3d("l", Polyface3D.from_offset_face(pied, 3))
    for face in piece.faces:
        if face.type.name != "Wall":
            face.boundary_condition = limites.adiabatic
    modele = Model("l", rooms=[piece])
    assert sum(pt.longueurs_par_regle(modele, "angles_rentrants").values()) == pytest.approx(3.0)
    assert sum(pt.longueurs_par_regle(modele, "angles_sortants").values()) == pytest.approx(5 * 3.0)


# --- La pose --------------------------------------------------------------------------------------------------

def test_la_liste_qui_recopie_les_forfaits_pose_les_memes_murs():
    forfaits, liste = _immeuble(2), _immeuble(2)
    _dit, decompte = pt.poser(forfaits, pt.PontsThermiques(), "1975_1988", hyp.Parois(), "logement")
    psi = {cle: decompte[cle] / sum(c[cle] for c in pt.lineaires(_immeuble(2)).values())
           for cle in ("plancher_bas_sur_le_sol", "plancher_intermediaire", "plancher_haut") if decompte[cle]}
    ponts = _liste(*({"nom": cle, "psi_w_m_k": v, "regle": cle} for cle, v in psi.items()), dimensions="interieures")
    dit, rendu = pt.poser(liste, ponts, "1975_1988", hyp.Parois(), "logement", rangs=RANGS)
    assert rendu["dehors"] == pytest.approx(decompte["ponts"]) and rendu["parois"] == pytest.approx(decompte["parois"])
    for a, b in zip(forfaits.faces, liste.faces):
        assert a.properties.energy.construction.u_factor == pytest.approx(b.properties.energy.construction.u_factor)
    assert "forfaits de la 3CL ne sont pas comptés" in dit[0] and "dimensions intérieures" in dit[0]


def test_chaque_destination_recoit_sa_perte_dans_ses_parois():
    modele = _immeuble(2)
    avant = pt.deperditions_des_parois(modele)
    ponts = _liste({"nom": "angles", "psi_w_m_k": -0.1, "regle": "angles_sortants"},
                   {"nom": "pied", "psi_w_m_k": 0.5, "regle": "plancher_bas", "vers": "sol"},
                   {"nom": "acrotère", "psi_w_m_k": 0.4, "longueur_m": 32.0},
                   ponctuels=[{"nom": "poteaux", "chi_w_k": 0.6, "nombre": 4, "vers": "sol"}])
    dit, decompte = pt.poser_la_liste(modele, ponts, rangs=RANGS)
    assert decompte["dehors"] == pytest.approx(-0.1 * 24 + 0.4 * 32)
    assert decompte["sol"] == pytest.approx(0.5 * 32 + 2.4) and decompte["local"] == 0
    assert pt.deperditions_des_parois(modele) == pytest.approx(avant + decompte["ponts"], rel=1e-3)
    sol = [f for f in modele.faces if f.boundary_condition.name == "Ground"][0]
    assert sol.properties.energy.construction.identifier.endswith("_ponts_" + str(round(18.4 / 60 * 10000)))
    assert "vers le sol 18,4 W/K" in dit[0]
    assert any(d.startswith("  angles : ψ = -0,1 W/m.K × 24,00 m (règle angles_sortants") for d in dit)


def test_vers_le_local_la_perte_va_au_plancher_pose_sur_le_local():
    modele = _immeuble(1)
    assert len(exterieur.poser_le_local(modele)) == 1
    _dit, decompte = pt.poser_la_liste(modele, _liste({"nom": "pied", "psi_w_m_k": 0.05, "regle": "plancher_bas",
                                                       "vers": "local"}))
    plancher = [f for f in modele.faces if f.boundary_condition.name == "OtherSideTemperature"][0]
    assert decompte["local"] == pytest.approx(0.05 * 32) and "_ponts_" in plancher.properties.energy.construction.identifier
    with pytest.raises(ValueError, match="aucune paroi vers le sol"):
        pt.poser_la_liste(_immeuble(1, sol=False), _liste({"nom": "x", "psi_w_m_k": 0.1, "longueur_m": 2, "vers": "sol"}))


def test_une_regle_qui_ne_mesure_rien_est_refusee():
    with pytest.raises(ValueError, match="la règle « angles_rentrants » ne mesure rien"):
        pt.poser_la_liste(_immeuble(1), _liste({"nom": "x", "psi_w_m_k": 0.1, "regle": "angles_rentrants"}))


def test_une_somme_negative_baisse_le_u_jusqu_a_la_moitie_et_pas_au_dela():
    modele = _immeuble(1)
    murs = [f for f in modele.faces if f.boundary_condition.name == "Outdoors" and f.type.name == "Wall"]
    u, aire = murs[0].properties.energy.construction.u_factor, sum(pt._aire_opaque(f) for f in murs)
    pt.poser_la_liste(modele, _liste({"nom": "angles", "psi_w_m_k": -0.4 * u * aire / 12, "regle": "angles_sortants"}))
    assert murs[0].properties.energy.construction.u_factor == pytest.approx(0.6 * u, rel=1e-3)
    with pytest.raises(ValueError, match="ne retire pas plus de la moitié du U"):
        pt.poser_la_liste(_immeuble(1), _liste({"nom": "angles", "psi_w_m_k": -0.6 * u * aire / 12,
                                                "regle": "angles_sortants"}))


# --- Le contrôle statique des maisons jumelles ---------------------------------------------------------------

def _liste_des_maisons_jumelles():
    """Les ponts de mj.description() en liaisons : les ψ × longueurs tels quels, la pose des baies et de la porte
    en jambages, linteaux et appuis, depuis les constantes du module."""
    liaisons, ponctuels = [], []
    for groupe, libelle, q, unite, v, _source, cave in mj.description():
        vers = "local" if cave else "dehors"
        if groupe == "ponts ponctuels":
            ponctuels.append({"nom": libelle, "chi_w_k": v, "nombre": q, "vers": vers})
        elif groupe == "ponts linéiques" and unite == "m":
            liaisons.append({"nom": libelle, "psi_w_m_k": v, "longueur_m": q, "vers": vers})
    for facade, types in mj.BAIES_PAR_FACADE.items():
        if facade == "toit":
            continue
        jambage, linteau, appui = mj.PSI_POSE[facade]
        for k, t in enumerate(types):
            larg, h = mj.BAIES[t][:2]
            for morceau, psi, longueur in (("jambages", jambage, 2 * h), ("linteau", linteau, larg), ("appui", appui, larg)):
                liaisons.append({"nom": f"baie {k} type {t} {facade}, {morceau}", "psi_w_m_k": psi, "longueur_m": longueur})
    jambage, linteau, _ = mj.PSI_POSE["nord"]
    liaisons += [{"nom": "porte, jambages", "psi_w_m_k": jambage, "longueur_m": 2 * mj.PORTE[1]},
                 {"nom": "porte, linteau", "psi_w_m_k": linteau, "longueur_m": mj.PORTE[0]}]
    return _liste(*liaisons, ponctuels=ponctuels)


def test_les_ponts_des_maisons_jumelles_rendent_le_total_du_controle_statique_par_destination():
    leurs = {"dehors": 0.0, "local": 0.0}
    for groupe, _libelle, q, _unite, v, _source, cave in mj.description():
        if groupe.startswith("ponts"):
            leurs["local" if cave else "dehors"] += q * v
    modele = _immeuble(1)
    exterieur.poser_le_local(modele)
    dit, decompte = pt.poser_la_liste(modele, _liste_des_maisons_jumelles())
    assert decompte["dehors"] == pytest.approx(leurs["dehors"], abs=1e-9)
    assert decompte["local"] == pytest.approx(leurs["local"], abs=1e-9)
    assert decompte["sol"] == 0 and leurs["local"] > 10 and abs(leurs["dehors"]) > 0.1
    assert f"vers le local sous le plancher {leurs['local']:.1f}".replace(".", ",") in dit[0]


def test_l_etude_porte_la_liste_et_la_dit(tmp_path):
    fichier = tmp_path / "etude.toml"
    fichier.write_text('''usage = "logement"
[batiment]
longueur_m = 10.0
largeur_m = 6.0
[lieu]
latitude = 44.84
longitude = -0.57
[ponts_thermiques]
dimensions = "exterieures"
[[ponts_thermiques.liaison]]
nom = "angles sortants"
psi_w_m_k = -0.095
regle = "angles_sortants"
[[ponts_thermiques.ponctuel]]
nom = "poteaux"
chi_w_k = 0.656
nombre = 4
''', encoding="utf-8")
    lue = etude.lire(fichier)
    assert lue.ponts_thermiques.liste and lue.ponts_thermiques.liaisons[0].regle == "angles_sortants"
    fichier.write_text(fichier.read_text(encoding="utf-8").replace('dimensions = "exterieures"\n', ""), encoding="utf-8")
    with pytest.raises(etude.EtudeInvalide, match="dimensions"):
        etude.lire(fichier)

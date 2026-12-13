"""Le toit à 2 pans, les hauteurs par niveau et les châssis de toit d'un bâtiment décrit par ses chiffres (ticket 20,
rayflect.io.releve_par_chiffres, rayflect.io.releve_vers_honeybee) : la lecture et ses refus, le volume des combles,
ce qui en découle (ponts, protections, panneaux), et la maison des maisons jumelles de Holzkirchen décrite ainsi,
contre la géométrie de verification/maisons_jumelles_phases.py. Sans EnergyPlus."""

import math
import sys
from pathlib import Path

import pytest

pytest.importorskip("honeybee_energy")
from rayflect import etude, hypotheses as hyp, ponts_thermiques as ponts, protections_solaires as ps  # noqa: E402
from rayflect.io import releve_par_chiffres as rc, releve_vers_honeybee as rh  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "verification"))
import maisons_jumelles as mj  # noqa: E402
import maisons_jumelles_phases as phases  # noqa: E402

ORIENTATION = {"nord": "N", "sud": "S", "est": "E", "ouest": "O"}
RANG = {"rdc": 0, "combles": 1}
PENTE_DEG = math.degrees(mj.PENTE)


def _baies_du_cas():
    """Les 9 baies de façade du cas et son châssis de toit, en [[batiment.baie]]. Le script place le châssis à
    1,5 m de l'égout en projection horizontale : dans la pente, 1,5 / cos 30°."""
    plancher = {"rdc": 0.0, "combles": phases.Z1}
    baies = [{"nom": nom, "orientation": ORIENTATION[facade], "niveau": RANG[niveau], "largeur_m": mj.BAIES[t][0],
              "hauteur_m": mj.BAIES[t][1], "allege_m": round(z0 - plancher[niveau], 4), "position_m": u0}
             for nom, t, facade, niveau, u0, z0 in phases.BAIES]
    x0, y0 = phases.CHASSIS_DE_TOIT
    baies.append({"nom": "chassis de toit", "paroi": "toit", "orientation": "S", "largeur_m": mj.BAIES[4][1],
                  "hauteur_m": mj.BAIES[4][0], "allege_m": y0 / math.cos(mj.PENTE), "position_m": x0})
    return baies


def _chiffres_du_cas(**autres):
    chiffres = dict(longueur_m=phases.LX, largeur_m=phases.LY, niveaux=2, hauteurs_d_etage_m=[phases.Z1],
                    baie=_baies_du_cas(), toit={"pente_deg": PENTE_DEG, "hauteur_d_egout_m": mj.H_EGOUT})
    chiffres.update(autres)
    return chiffres


def _modele(**chiffres):
    modele, rendu = rh.convertir(rc.lire(**chiffres))
    hyp.appliquer(modele, hyp.Hypotheses(usage="logement", periode="1975_1988"))
    return modele, rendu


def _bilan(modele) -> dict:
    """Par niveau (0 en bas) : volume, aire de toit, aire de mur par orientation, aire vitrée (façades par
    orientation, « toit » pour les châssis), le tout sur les faces qui touchent le dehors."""
    rendu = {}
    for piece in modele.rooms:
        rang = 0 if piece.geometry.min.z < 1.0 else 1
        d = rendu.setdefault(rang, {"volume": 0.0, "toit": 0.0, "murs": {}, "baies": {}})
        d["volume"] += piece.volume
        for face in piece.faces:
            if face.boundary_condition.name != "Outdoors":
                continue
            cle = "toit" if face.type.name == "RoofCeiling" else ps.secteur(face.azimuth)
            if cle == "toit":
                d["toit"] += face.area
            else:
                d["murs"][cle] = d["murs"].get(cle, 0.0) + face.area
            for baie in face.apertures:
                d["baies"][cle] = d["baies"].get(cle, 0.0) + baie.area
    return rendu


def _description_du_cas() -> dict:
    """La même chose, tirée des cotes du cas (maisons_jumelles.py, [S] plans et coupe) : la boîte du rez-de-chaussée,
    les combles sous 2 pans à 30°, faîtage est-ouest, murs d'égout au nord et au sud, pignons à l'est et à l'ouest."""
    lx, ly, z1 = phases.LX, phases.LY, phases.Z1
    baies = {0: {}, 1: {}}
    for _nom, t, facade, niveau, _u, _z in phases.BAIES:
        b = baies[RANG[niveau]]
        b[ORIENTATION[facade]] = b.get(ORIENTATION[facade], 0.0) + mj.BAIES[t][0] * mj.BAIES[t][1]
    baies[1]["toit"] = mj.BAIES[4][0] * mj.BAIES[4][1]
    pignon = ly * mj.H_EGOUT + ly * mj.H_PIGNON / 2.0
    return {
        0: {"volume": lx * ly * z1, "toit": 0.0, "baies": baies[0],
            "murs": {"N": lx * z1, "S": lx * z1, "E": ly * z1, "O": ly * z1}},
        1: {"volume": lx * pignon, "toit": lx * ly / math.cos(mj.PENTE), "baies": baies[1],
            "murs": {"N": lx * mj.H_EGOUT, "S": lx * mj.H_EGOUT, "E": pignon, "O": pignon}},
    }


def _ecart(a: float, b: float) -> float:
    return abs(a - b) / b if b else abs(a)


# --- La maison des maisons jumelles ---------------------------------------------------------------------------

def test_la_maison_du_cas_se_decrit_avec_son_toit_a_30_degres_a_moins_de_2_pour_cent_des_plans():
    modele, rendu = _modele(**_chiffres_du_cas())
    assert rendu.baies_reposees == len(phases.BAIES) + 1 and not rendu.baies_ecartees
    trouve, attendu = _bilan(modele), _description_du_cas()
    assert trouve.keys() == attendu.keys()
    for rang in (0, 1):
        t, a = trouve[rang], attendu[rang]
        assert _ecart(t["volume"], a["volume"]) < 0.02, (rang, t["volume"], a["volume"])
        assert _ecart(t["toit"], a["toit"]) < 0.02, (rang, t["toit"], a["toit"])
        assert t["murs"].keys() == a["murs"].keys() and t["baies"].keys() == a["baies"].keys()
        for cle in a["murs"]:
            assert _ecart(t["murs"][cle], a["murs"][cle]) < 0.02, (rang, cle)
        for cle in a["baies"]:
            assert _ecart(t["baies"][cle], a["baies"][cle]) < 0.02, (rang, cle)
    # Les cotes : le faîte à H_FAITE au-dessus du plancher des combles, l'égout à H_EGOUT [S : coupe].
    combles = next(p for p in modele.rooms if p.geometry.min.z > 1.0)
    assert combles.geometry.max.z - phases.Z1 == pytest.approx(mj.H_FAITE, abs=1e-6)
    pans = [f for f in combles.faces if f.type.name == "RoofCeiling"]
    assert sorted(ps.secteur(f.azimuth) for f in pans) == ["N", "S"]
    assert all(f.tilt == pytest.approx(PENTE_DEG, abs=0.01) and f.geometry.min.z == pytest.approx(phases.ZE)
               for f in pans)


def test_le_chassis_de_toit_est_ou_le_script_le_pose():
    modele, _ = _modele(**_chiffres_du_cas())
    chassis = next(b for b in modele.apertures if (b.user_data or {}).get("baie") == "chassis de toit")
    assert chassis.parent.type.name == "RoofCeiling" and ps.secteur(chassis.azimuth) == "S"
    # Ses coins dans le script : x de 2,40 à 3,64 m, à 1,5 m puis 1,5 + 1,20 cos 30° de l'égout en plan.
    x0, y0 = phases.CHASSIS_DE_TOIT
    s0 = y0 / math.cos(mj.PENTE)
    xs = sorted(p.x for p in chassis.geometry.vertices)
    zs = sorted(p.z for p in chassis.geometry.vertices)
    assert xs[0] == pytest.approx(x0, abs=1e-6) and xs[-1] == pytest.approx(x0 + mj.BAIES[4][1], abs=1e-6)
    assert zs[0] == pytest.approx(phases.ZE + s0 * math.sin(mj.PENTE), abs=1e-6)
    assert zs[-1] == pytest.approx(phases.ZE + (s0 + mj.BAIES[4][0]) * math.sin(mj.PENTE), abs=1e-6)
    assert chassis.properties.energy.construction is not None


@pytest.mark.skipif(not mj.DOSSIER_DEFAUT.is_dir(), reason="les données du cas ne sont pas là")
def test_la_maison_du_cas_a_la_geometrie_du_modele_du_script():
    reference, _ = phases.construire(mj.DOSSIER_DEFAUT, "base")
    modele, _ = _modele(**_chiffres_du_cas())
    trouve, attendu = _bilan(modele), _bilan(reference)
    for rang in (0, 1):
        assert trouve[rang]["volume"] == pytest.approx(attendu[rang]["volume"], rel=1e-4)
        assert trouve[rang]["toit"] == pytest.approx(attendu[rang]["toit"], rel=1e-4)
        for cle, aire in attendu[rang]["murs"].items():
            assert trouve[rang]["murs"][cle] == pytest.approx(aire, rel=1e-4), (rang, cle)
        # La porte du script est une porte, pas une baie : _bilan ne compte que les baies.
        for cle, aire in attendu[rang]["baies"].items():
            assert trouve[rang]["baies"][cle] == pytest.approx(aire, rel=1e-4), (rang, cle)


# --- La lecture --------------------------------------------------------------------------------------------------

def test_sans_les_nouvelles_cles_le_releve_ne_change_pas():
    a = rc.lire(20.0, 10.0, niveaux=2, hauteur_d_etage_m=3.0, vitrage_m2={"S": 12.0})
    b = rc.lire(20.0, 10.0, niveaux=2, hauteurs_d_etage_m=[3.0, 3.0], vitrage_m2={"S": 12.0})
    assert a.niveaux == b.niveaux and a.baies == b.baies
    assert all(n.toit is None for n in a.niveaux)


def test_une_hauteur_par_niveau():
    releve = rc.lire(20.0, 10.0, niveaux=3, hauteurs_d_etage_m=[4.0, 3.0, 2.7], vitrage_m2={"S": 12.0})
    assert [(n.plancher_m, n.plafond_m) for n in releve.niveaux] == [(0.0, 4.0), (4.0, 7.0), (7.0, 9.7)]
    modele, _ = rh.convertir(releve)
    assert sum(p.volume for p in modele.rooms) == pytest.approx(200.0 * 9.7)


def test_une_pente_nulle_est_le_toit_plat_a_la_hauteur_d_egout():
    plat = rc.lire(20.0, 10.0, niveaux=2, hauteur_d_etage_m=3.0, vitrage_m2={"S": 12.0})
    nul = rc.lire(20.0, 10.0, niveaux=2, hauteurs_d_etage_m=[3.0], vitrage_m2={"S": 12.0},
                  toit={"pente_deg": 0, "hauteur_d_egout_m": 3.0})
    assert plat.niveaux == nul.niveaux and plat.baies == nul.baies


def test_une_pente_presque_nulle_tend_vers_le_toit_plat():
    modele, _ = rh.convertir(rc.lire(20.0, 10.0, niveaux=2, hauteurs_d_etage_m=[3.0], vitrage_m2={"S": 12.0},
                                     toit={"pente_deg": 0.5, "hauteur_d_egout_m": 3.0}))
    combles = next(p for p in modele.rooms if p.geometry.min.z > 1.0)
    assert combles.volume == pytest.approx(200.0 * (3.0 + 2.5 * math.tan(math.radians(0.5))))
    assert sum(f.area for f in combles.faces if f.type.name == "RoofCeiling") == pytest.approx(
        200.0 / math.cos(math.radians(0.5)))


def test_un_toit_sans_mur_d_egout_et_le_faitage_le_long_de_la_largeur():
    modele, _ = rh.convertir(rc.lire(12.0, 8.0, niveaux=2, hauteurs_d_etage_m=[3.0],
                                     toit={"pente_deg": 45, "faitage": "largeur"}))
    combles = next(p for p in modele.rooms if p.geometry.min.z > 1.0)
    assert combles.geometry.is_solid
    # Coupe triangulaire de 12 m de portée et 6 m de haut, tirée sur 8 m.
    assert combles.volume == pytest.approx(0.5 * 12.0 * 6.0 * 8.0)
    pans = [f for f in combles.faces if f.type.name == "RoofCeiling"]
    assert sorted(ps.secteur(f.azimuth) for f in pans) == ["E", "O"]
    murs = [f for f in combles.faces if f.type.name == "Wall"]
    assert len(murs) == 2 and all(len(f.geometry.vertices) == 3 for f in murs)


def test_les_combles_sans_baie_restent_chauffes():
    _, rendu = rh.convertir(rc.lire(20.0, 10.0, niveaux=2, hauteurs_d_etage_m=[3.0], vitrage_m2={"S": 12.0},
                                    toit={"pente_deg": 30, "hauteur_d_egout_m": 0.5}))
    assert rendu.zones == 2


def test_les_combles_peuvent_ne_pas_etre_chauffes():
    modele, rendu = rh.convertir(rc.lire(20.0, 10.0, niveaux=2, hauteurs_d_etage_m=[3.0], vitrage_m2={"S": 12.0},
                                         toit={"pente_deg": 30}, niveaux_non_chauffes=[1]))
    assert rendu.non_chauffees and all(p.geometry.is_solid for p in modele.rooms)


@pytest.mark.parametrize("autres, attendu", [
    ({"toit": {"pente_deg": 60}}, "pente_deg"),
    ({"toit": {"pente_deg": 30, "debord_m": 0.5}}, "débord"),
    ({"toit": {"pente_deg": 30, "faitage": "diagonale"}}, "faitage"),
    ({"toit": {"pente_deg": 30, "hauteur_d_egout_m": -1}}, "hauteur_d_egout_m"),
    ({"toit": {"pente_deg": 0}}, "pente nulle"),
    ({"toit": {"pente": 30}}, "clés inconnues"),
    ({"hauteurs_d_etage_m": [3.0, 3.0]}, "1 hauteurs attendues"),
    ({"hauteurs_d_etage_m": [3.0], "hauteur_d_etage_m": 3.0}, "l'un ou l'autre"),
])
def test_un_toit_mal_donne_dit_ce_qui_ne_va_pas(autres, attendu):
    chiffres = dict(longueur_m=20.0, largeur_m=10.0, niveaux=2, hauteurs_d_etage_m=[3.0], toit={"pente_deg": 30})
    chiffres.update(autres)
    with pytest.raises(rc.ChiffresInvalides, match=attendu):
        rc.lire(**chiffres)


@pytest.mark.parametrize("baie, attendu", [
    ({"paroi": "toit", "orientation": "E"}, "les pans regardent vers"),
    ({"paroi": "toit", "orientation": "S", "niveau": 0}, "au niveau des combles"),
    ({"paroi": "toit", "orientation": "S", "allege_m": 5.5}, "elle sort du mur"),
    ({"orientation": "E", "niveau": 1, "allege_m": 2.5}, "sous un mur qui ne fait que"),
    ({"orientation": "S", "niveau": 1, "allege_m": 0.2}, "sous un mur qui ne fait que"),
])
def test_une_baie_des_combles_mal_donnee_est_refusee(baie, attendu):
    fiche = {"nom": "b", "largeur_m": 1.0, "hauteur_m": 1.0, "position_m": 1.0}
    fiche.update(baie)
    with pytest.raises(rc.ChiffresInvalides, match=attendu):
        rc.lire(20.0, 10.0, niveaux=2, hauteurs_d_etage_m=[3.0], toit={"pente_deg": 30, "hauteur_d_egout_m": 0.6},
                baie=[fiche])


def test_une_baie_de_toit_sous_un_toit_plat_est_refusee():
    with pytest.raises(rc.ChiffresInvalides, match="toit est plat"):
        rc.lire(20.0, 10.0, niveaux=2, hauteurs_d_etage_m=[3.0], toit={"pente_deg": 0, "hauteur_d_egout_m": 3.0},
                baie=[{"nom": "b", "paroi": "toit", "orientation": "S", "largeur_m": 1.0, "hauteur_m": 1.0}])


# --- Ce qui en découle --------------------------------------------------------------------------------------------

def test_une_orientation_ne_vise_pas_le_chassis_de_toit_son_nom_oui():
    modele, _ = _modele(**_chiffres_du_cas())
    par_orientation = ps.visees(modele, ("S",))
    assert par_orientation and all(ps.est_en_facade(b) for b in par_orientation)
    assert [b.user_data["baie"] for b in ps.visees(modele, None, baies=("chassis de toit",))] == ["chassis de toit"]


@pytest.mark.parametrize("protection", [ps.Casquette(baies=("chassis de toit",)), ps.Joues(baies=("chassis de toit",))])
def test_une_casquette_ou_des_joues_devant_un_chassis_de_toit_sont_refusees(protection):
    modele, _ = _modele(**_chiffres_du_cas())
    with pytest.raises(ValueError, match="châssis de toit"):
        ps.poser(modele, protection)


def test_un_bso_se_pose_devant_un_chassis_de_toit():
    modele, _ = _modele(**_chiffres_du_cas())
    assert ps.poser(modele, ps.BSO(baies=("chassis de toit",))) == 1


def test_l_etude_refuse_une_casquette_sur_un_chassis_de_toit(tmp_path):
    texte = _etude_du_cas() + '\n[[scenario]]\nnom = "c"\n[[scenario.element]]\ntype = "casquette"\nbaies = ["chassis de toit"]\n'
    (tmp_path / "e.toml").write_text(texte, encoding="utf-8")
    with pytest.raises(etude.EtudeInvalide, match="châssis de toit"):
        etude.lire(tmp_path / "e.toml")


def test_les_panneaux_se_posent_sur_les_pans_choisis():
    modele, _ = _modele(**_chiffres_du_cas())
    assert ps.poser(modele, ps.PhotovoltaiqueEnToiture()) == 2
    modele, _ = _modele(**_chiffres_du_cas())
    assert ps.poser(modele, ps.PhotovoltaiqueEnToiture(orientations=("S",))) == 1
    panneau = modele.shades[-1]
    assert panneau.geometry.normal.z == pytest.approx(math.cos(mj.PENTE)) and panneau.geometry.normal.y < 0
    with pytest.raises(ValueError, match="aucun pan"):
        ps.poser(_modele(**_chiffres_du_cas())[0], ps.PhotovoltaiqueEnToiture(orientations=("E",)))


def test_les_ponts_d_un_toit_en_pente():
    modele, _ = _modele(**_chiffres_du_cas())
    combles = next(p for p in modele.rooms if p.geometry.min.z > 1.0).identifier
    # Le tour du toit contre les murs : l'égout, les 2 murs d'égout sur toute la longueur, et les rives, 4 rampants
    # de LY / 2 / cos 30° ; rives_du_toit isole ces dernières.
    rives = 4 * phases.LY / 2.0 / math.cos(mj.PENTE)
    assert ponts.longueurs_par_regle(modele, "rives_du_toit")[combles] == pytest.approx(rives, rel=1e-6)
    assert ponts.longueurs_par_regle(modele, "plancher_haut")[combles] == pytest.approx(2 * phases.LX + rives, rel=1e-6)
    assert ponts.lineaires(modele)[combles]["plancher_haut"] == pytest.approx(2 * phases.LX + rives, rel=1e-6)
    # Sous un toit plat, pas de rive.
    plat, _ = rh.convertir(rc.lire(20.0, 10.0, niveaux=2, hauteur_d_etage_m=3.0))
    assert not any(ponts.longueurs_par_regle(plat, "rives_du_toit").values())


def _etude_du_cas() -> str:
    lignes = ["usage = \"logement\"", "periode = \"1975_1988\"", "[batiment]",
              f"longueur_m = {phases.LX}", f"largeur_m = {phases.LY}", "niveaux = 2",
              f"hauteurs_d_etage_m = [{phases.Z1}]", "[batiment.toit]", f"pente_deg = {PENTE_DEG:.6f}",
              f"hauteur_d_egout_m = {mj.H_EGOUT:.6f}"]
    for b in _baies_du_cas():
        lignes.append("[[batiment.baie]]")
        lignes += [f"{c} = {v!r}" if not isinstance(v, str) else f'{c} = "{v}"' for c, v in b.items()]
    return "\n".join(lignes) + "\n"


def test_l_etude_du_cas_se_lit_et_donne_le_meme_modele(tmp_path):
    (tmp_path / "e.toml").write_text(_etude_du_cas() + '[[scenario]]\nnom = "tel quel"\n', encoding="utf-8")
    lue = etude.lire(tmp_path / "e.toml")
    modele, rendu = rh.convertir(etude.relever(lue))
    assert rendu.baies_reposees == len(phases.BAIES) + 1
    assert _bilan(modele)[1]["volume"] == pytest.approx(_description_du_cas()[1]["volume"], rel=1e-6)

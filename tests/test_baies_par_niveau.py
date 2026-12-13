"""Les baies données une par une ([[batiment.baie]], ticket 25, rayflect.io.releve_par_chiffres) et les protections
posées par niveau ou par baie (rayflect.protections_solaires.visees, rayflect.fermetures) : la lecture et ses refus,
la pose dans le modèle, le vitrage propre d'une baie, ce qui se combine avec les scénarios et les propositions, et
les baies des maisons jumelles de Holzkirchen, décrites ainsi, contre la liste de verification/maisons_jumelles_phases.py
(le châssis de toit : tests/test_toit_en_pente.py). Sans EnergyPlus ni données du cas."""

import sys
from pathlib import Path

import pytest

pytest.importorskip("honeybee_energy")
from rayflect import etude, fermetures as fe, hypotheses as hyp, propositions, protections_solaires as ps  # noqa: E402
from rayflect.io import releve_par_chiffres as rc, releve_vers_honeybee as rh  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "verification"))
import maisons_jumelles as mj  # noqa: E402
import maisons_jumelles_phases as phases  # noqa: E402

ORIENTATION = {"nord": "N", "sud": "S", "est": "E", "ouest": "O"}
RANG = {"rdc": 0, "combles": 1}


def _baies_du_cas():
    """Les baies des maisons jumelles en [[batiment.baie]] : la liste du script, ses tailles par type, l'allège
    comptée depuis le plancher du niveau (le rez-de-chaussée à 0, les combles au dessus de sa dalle haute, Z1)."""
    plancher = {"rdc": 0.0, "combles": phases.Z1}
    return [{"nom": nom, "orientation": ORIENTATION[facade], "niveau": RANG[niveau], "largeur_m": mj.BAIES[t][0],
             "hauteur_m": mj.BAIES[t][1], "allege_m": round(z0 - plancher[niveau], 4), "position_m": u0}
            for nom, t, facade, niveau, u0, z0 in phases.BAIES]


def _modele(baies, **autres):
    chiffres = dict(longueur_m=phases.LX, largeur_m=phases.LY, niveaux=2, hauteur_d_etage_m=phases.Z1, baie=baies)
    chiffres.update(autres)
    modele, rendu = rh.convertir(rc.lire(**chiffres))
    hyp.appliquer(modele, hyp.Hypotheses(usage="logement", periode="1975_1988"))
    return modele, rendu


def _aires(modele):
    aires = {}
    for b in modele.apertures:
        cle = (ps.secteur(b.azimuth), ps.niveau_de(b))
        aires[cle] = aires.get(cle, 0.0) + b.area
    return aires


# --- Les maisons jumelles ---------------------------------------------------------------------------------------

def test_les_baies_du_cas_se_posent_une_par_une_avec_leur_aire_par_orientation_et_par_niveau():
    modele, rendu = _modele(_baies_du_cas())
    attendu = {}
    for _nom, t, facade, niveau, _u, _z in phases.BAIES:
        cle = (ORIENTATION[facade], RANG[niveau])
        attendu[cle] = attendu.get(cle, 0.0) + mj.BAIES[t][0] * mj.BAIES[t][1]
    assert rendu.baies_reposees == len(phases.BAIES) and not rendu.baies_ecartees
    aires = _aires(modele)
    assert aires.keys() == attendu.keys()
    for cle, aire in attendu.items():
        assert aires[cle] == pytest.approx(aire, abs=0.005), cle
    # Le châssis de toit (type 4) n'est pas dans la liste des baies de façade : il attend le toit en pente.
    assert all(t != 4 for _n, t, *_r in phases.BAIES)


def test_la_baie_est_posee_a_sa_position_vue_du_dehors():
    modele, _r = _modele(_baies_du_cas())
    porte_fenetre = next(b for b in modele.apertures if b.user_data["baie"] == "sud_porte_fenetre")
    xs = [v.x for v in porte_fenetre.geometry.vertices]
    assert min(xs) == pytest.approx(0.468, abs=1e-6)                  # au sud, vu du dehors, la gauche est l'ouest
    assert min(v.z for v in porte_fenetre.geometry.vertices) == pytest.approx(phases.SOL_FINI_RDC, abs=1e-6)


def test_les_volets_baisses_a_l_ouest_du_rez_de_chaussee_laissent_la_baie_des_combles_ouverte():
    modele, _r = _modele(_baies_du_cas())
    volets = fe.Fermeture(fermeture="volet_roulant_pvc", orientations=("O",), niveaux=(0,), en_permanence=True)
    fe.poser_fermeture(modele, volets, {})
    etats = {b.user_data["baie"]: getattr(b.properties.energy.construction, "is_dynamic", False) for b in modele.apertures}
    fermees = {nom for nom, ferme in etats.items() if ferme}
    assert fermees == set(phases.VOLETS_BAISSES)
    assert not etats["ouest_enfant1"]


def test_par_le_nom_des_baies_aussi():
    modele, _r = _modele(_baies_du_cas())
    fe.poser_fermeture(modele, fe.Fermeture(fermeture="volet_roulant_pvc", baies=phases.VOLETS_BAISSES,
                                            en_permanence=True), {})
    assert {b.user_data["baie"] for b in modele.apertures
            if getattr(b.properties.energy.construction, "is_dynamic", False)} == set(phases.VOLETS_BAISSES)


def test_une_fermeture_en_permanence_est_fermee_a_toute_heure():
    volets = fe.Fermeture(fermeture="volet_roulant_pvc", en_permanence=True)
    assert fe.etats(volets) == [1] * 8760
    with pytest.raises(ValueError, match="en_permanence"):
        fe.Fermeture(fermeture="volet_roulant_pvc", en_permanence=True, assiduite=0.5)


# --- Les protections par niveau et par baie ---------------------------------------------------------------------

def test_une_casquette_par_niveau_ou_par_baie():
    modele, _r = _modele(_baies_du_cas())
    ps.poser(modele, ps.Casquette(0.5, orientations=("S",), niveaux=(0,)))
    ps.poser(modele, ps.Casquette(0.3, baies=("est_enfant2",)))         # une baie nommée, quelle que soit son orientation
    avec = {b.user_data["baie"] for b in modele.apertures if b.outdoor_shades}
    assert avec == {"sud_porte_fenetre", "sud_sejour", "sud_salle_a_manger", "est_enfant2"}


def test_une_protection_qui_ne_vise_aucune_baie_est_refusee():
    modele, _r = _modele(_baies_du_cas())
    with pytest.raises(ValueError, match="aucune baie ne correspond"):
        ps.poser(modele, ps.Casquette(0.5, orientations=("S",), niveaux=(1,)))
    with pytest.raises(ValueError, match="aucune baie sur"):
        fe.poser_fermeture(modele, fe.Fermeture(fermeture="volet_roulant_pvc", orientations=("N",), niveaux=(1,)), {})


def test_sans_niveaux_ni_baies_rien_ne_change_dans_la_selection():
    modele, _r = _modele([], vitrage_m2={"S": 12.0, "N": 8.0})
    assert len(ps.visees(modele, ("S",))) == 6
    assert len(ps.visees(modele, ("S",), niveaux=(1,))) == 3


# --- Le vitrage propre d'une baie --------------------------------------------------------------------------------

def test_une_baie_garde_son_vitrage_propre_et_les_autres_le_commun():
    baies = _baies_du_cas()
    baies[0] = {**baies[0], "u_vitrage": 1.1, "g_vitrage": 0.5}
    baies[1] = {**baies[1], "g_vitrage": 0.4}
    modele, _r = _modele(baies)
    par_nom = {b.user_data["baie"]: b.properties.energy.construction for b in modele.apertures}
    commun = hyp.parois_retenues("1975_1988", hyp.Parois(), None)
    verre = {nom: c.materials[0] for nom, c in par_nom.items()}       # le vitrage « simple système » : Uw et g donnés
    assert (verre["sud_porte_fenetre"].u_factor, verre["sud_porte_fenetre"].shgc) == (1.1, 0.5)
    assert (verre["sud_sejour"].u_factor, verre["sud_sejour"].shgc) == (commun["u_vitrage"][0], 0.4)
    assert par_nom["nord_chambre"].identifier == "vitrage"


# --- La lecture et ses refus -------------------------------------------------------------------------------------

def _lire(**baie):
    return rc.lire(10.0, 8.0, niveaux=2, hauteur_d_etage_m=3.0, baie=[{"orientation": "S", "niveau": 0, **baie}])


def test_une_baie_donnee_par_son_aire_prend_la_hauteur_commune():
    releve = _lire(aire_m2=2.8, nombre=2)
    assert [(b.nom, b.largeur_m, b.hauteur_m) for b in releve.baies] == [
        ("baie S niveau 0 1 1", 2.0, 1.4), ("baie S niveau 0 1 2", 2.0, 1.4)]


@pytest.mark.parametrize("baie, message", [
    ({"largeur_m": 1.0}, "donner largeur_m et hauteur_m, ou aire_m2"),
    ({"largeur_m": 1.0, "hauteur_m": 1.0, "aire_m2": 1.0}, "pas les 3"),
    ({"largeur_m": 1.0, "hauteur_m": 1.0, "orientation": "Sud"}, "orientation"),
    ({"largeur_m": 1.0, "hauteur_m": 1.0, "niveau": 2}, "un rang de 0 à 1"),
    ({"largeur_m": 1.0, "hauteur_m": 1.0, "paroi": "toit"}, "demande un toit en pente"),
    ({"largeur_m": 1.0, "hauteur_m": 1.0, "cadre": 0.2}, "clés inconnues : cadre"),
    ({"largeur_m": 1.0, "hauteur_m": 2.5, "allege_m": 0.8}, "ne tiennent pas dans un étage"),
    ({"largeur_m": 3.0, "hauteur_m": 1.0, "position_m": 8.0}, "elle sort du mur"),
    ({"largeur_m": 1.0, "hauteur_m": 1.0, "position_m": 1.0, "nombre": 2}, "une position vaut pour une baie"),
    ({"largeur_m": 1.0, "hauteur_m": 1.0, "g_vitrage": 1.2}, "inférieur à 1"),
])
def test_une_baie_mal_donnee_dit_ce_qui_ne_va_pas(baie, message):
    with pytest.raises(rc.ChiffresInvalides, match=message):
        _lire(**baie)


def test_2_baies_qui_se_chevauchent_ou_une_orientation_donnee_2_fois_sont_refusees():
    with pytest.raises(rc.ChiffresInvalides, match="se chevauchent"):
        rc.lire(10.0, 8.0, baie=[{"nom": "a", "orientation": "S", "largeur_m": 2, "hauteur_m": 1, "position_m": 1},
                                 {"nom": "b", "orientation": "S", "largeur_m": 2, "hauteur_m": 1, "position_m": 2.5}])
    with pytest.raises(rc.ChiffresInvalides, match="n'a qu'elles"):
        rc.lire(10.0, 8.0, vitrage_m2={"S": 4.0}, baie=[{"orientation": "S", "largeur_m": 1, "hauteur_m": 1}])
    with pytest.raises(rc.ChiffresInvalides, match="un nom par baie"):
        rc.lire(10.0, 8.0, baie=[{"nom": "a", "orientation": "S", "largeur_m": 1, "hauteur_m": 1},
                                 {"nom": "a", "orientation": "N", "largeur_m": 1, "hauteur_m": 1}])


# --- Dans une étude ----------------------------------------------------------------------------------------------

ETUDE = '''usage = "logement"
[batiment]
longueur_m = 10.0
largeur_m = 8.0
niveaux = 2
vitrage_m2 = { N = 4.0 }
[[batiment.baie]]
nom = "sejour"
orientation = "O"
niveau = 0
largeur_m = 1.2
hauteur_m = 1.5
u_vitrage = 1.3
[[batiment.baie]]
nom = "chambre"
orientation = "O"
niveau = 1
largeur_m = 1.2
hauteur_m = 1.5
'''


def _etude(tmp_path, scenarios=""):
    fichier = tmp_path / "etude.toml"
    fichier.write_text(ETUDE + scenarios, encoding="utf-8")
    return etude.lire(fichier)


def test_l_etude_lit_ses_baies_et_ses_volets_par_niveau(tmp_path):
    lue = _etude(tmp_path, '''[[scenario]]
nom = "volets"
[[scenario.element]]
type = "fermeture"
fermeture = "volet_roulant_pvc"
orientations = ["O"]
niveaux = [0]
en_permanence = true
''')
    volets = lue.scenarios[-1].elements[0]
    assert volets.niveaux == (0,) and volets.en_permanence
    assert [d[0] for d in lue.baies_donnees()] == ["sejour", "chambre"]


@pytest.mark.parametrize("scenario, message", [
    ('[[scenario.element]]\ntype = "casquette"\nbaies = ["salon"]\n', "aucune baie donnée ne s'appelle ainsi ; connues"),
    ('[[scenario.element]]\ntype = "facade"\norientations = ["O"]\nbaies_fois = 1.5\n', "les redessinerait"),
    ('[scenario.parois]\nvitrage = "triple"\n', "pas celui des baies qui donnent le leur"),
    ('[[scenario.element]]\ntype = "casquette"\nniveaux = [-1]\n', "une liste de rangs"),
    ('[[scenario.element]]\ntype = "bso"\npilotage = "occupants"\nniveaux = [0]\n', None),
])
def test_un_scenario_que_les_baies_donnees_ne_permettent_pas_est_refuse(tmp_path, scenario, message):
    if message is None:
        # Les BSO manœuvrés par les occupants se lisent, mais leur pose par niveau est refusée au calcul.
        lue = _etude(tmp_path, '[[scenario]]\nnom = "x"\n' + scenario)
        modele, _r = rh.convertir(rc.lire(**{k: v for k, v in lue.batiment.items()}))
        with pytest.raises(ValueError, match="par orientation seulement"):
            ps.poser(modele, lue.scenarios[-1].elements[0], {})
        return
    with pytest.raises(etude.EtudeInvalide, match=message):
        _etude(tmp_path, '[[scenario]]\nnom = "x"\n' + scenario)


def test_une_facade_sur_une_orientation_sans_baie_donnee_reste_permise(tmp_path):
    lue = _etude(tmp_path, '[[scenario]]\nnom = "x"\n[[scenario.element]]\ntype = "facade"\norientations = ["N"]\n'
                           'baies_fois = 1.5\n')
    assert lue.scenarios[-1].nom == "x"


def test_les_propositions_ecartent_le_vitrage_commun_quand_une_baie_a_le_sien(tmp_path):
    lue = _etude(tmp_path)
    ecartees = {m.cle: lue.conflits_des_baies(dict(m.parois), [etude.element(e) for e in m.elements])
                for m in propositions.PALETTE}
    assert ecartees["vitrage_controle_solaire"]
    assert not ecartees["casquettes_au_sud"] and not ecartees["isolation_exterieure"]

"""Les parois données par leurs couches ou par leur U, pour toutes les faces ou par orientation et par niveau
([[parois.paroi]], ticket 21, rayflect.hypotheses) : le U recalculé contre un calcul à la main, l'ordre des couches
dans EnergyPlus, la face qui prend quelle paroi, les absorptions, les refus et ce qui se combine avec les scénarios,
les ponts thermiques, le carbone et les propositions. Sans EnergyPlus."""

import pytest

pytest.importorskip("honeybee_energy")
from honeybee.boundarycondition import boundary_conditions as limites  # noqa: E402
from honeybee.model import Model  # noqa: E402
from honeybee.room import Room  # noqa: E402
from ladybug_geometry.geometry3d import Point3D  # noqa: E402

from rayflect import etude, hypotheses as hyp, propositions  # noqa: E402
from rayflect.protections_solaires import degrader  # noqa: E402

# Un mur de brique pleine isolé par l'extérieur, de l'intérieur vers le dehors [H : valeurs courantes, pour l'essai].
BRIQUE_ITE = [
    {"nom": "enduit plâtre", "epaisseur_m": 0.015, "conductivite_w_m_k": 0.57, "masse_volumique_kg_m3": 1150,
     "chaleur_massique_j_kg_k": 1000},
    {"nom": "brique pleine", "epaisseur_m": 0.24, "conductivite_w_m_k": 0.68, "masse_volumique_kg_m3": 1700,
     "chaleur_massique_j_kg_k": 1000},
    {"nom": "polystyrène", "epaisseur_m": 0.12, "conductivite_w_m_k": 0.035, "masse_volumique_kg_m3": 20,
     "chaleur_massique_j_kg_k": 1450},
    {"nom": "enduit", "epaisseur_m": 0.01, "conductivite_w_m_k": 1.0, "masse_volumique_kg_m3": 1800,
     "chaleur_massique_j_kg_k": 1000},
]
# À la main : R = 0,13 + 0,015/0,57 + 0,24/0,68 + 0,12/0,035 + 0,01/1 + 0,04
#             = 0,13 + 0,02632 + 0,35294 + 3,42857 + 0,01 + 0,04 = 3,98783 m².K/W, U = 0,2508 W/m².K
U_A_LA_MAIN = 1.0 / 3.98783


def _immeuble(parois: hyp.Parois, niveaux=2):
    """Des pièces de 10 × 6 × 3 m empilées, le sol sous la première, le toit sur la dernière, une fenêtre au sud."""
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
        pieces.append(piece)
    modele = Model("immeuble", rooms=pieces)
    hyp.appliquer(modele, hyp.Hypotheses(usage="logement", periode="1975_1988", parois=parois), RANGS)
    return modele


RANGS = {"niveau_0": 0, "niveau_1": 1}


def _murs(modele):
    """{(niveau, orientation): construction} des murs extérieurs."""
    rendu = {}
    for piece in modele.rooms:
        for face in piece.faces:
            if face.type.name == "Wall":
                rendu[(RANGS[piece.identifier], hyp._secteur(face.azimuth))] = face.properties.energy.construction
    return rendu


# --- Le U recalculé ------------------------------------------------------------------------------------------

def test_le_u_d_un_mur_de_brique_isole_par_l_exterieur_est_celui_du_calcul_a_la_main():
    paroi = hyp.ParoiDonnee("mur", nom="brique ITE", couches=BRIQUE_ITE, u_source=0.24)
    assert paroi.u_recalcule() == pytest.approx(U_A_LA_MAIN, abs=1e-5)
    assert (paroi.rsi, paroi.rse) == (0.13, 0.04)
    dit = paroi.en_clair()
    assert "U recalculé 0,251 W/m².K avec Rsi 0,13 et Rse 0,04" in dit
    assert "U de la source 0,24, écart +4,5 %" in dit


def test_les_resistances_superficielles_suivent_le_sens_du_flux_ou_se_donnent():
    couches = [BRIQUE_ITE[2]]
    r = 0.12 / 0.035
    assert hyp.ParoiDonnee("toit", couches=couches).u_recalcule() == pytest.approx(1 / (0.10 + r + 0.04))
    assert hyp.ParoiDonnee("plancher", couches=couches).u_recalcule() == pytest.approx(1 / (0.17 + r + 0.04))
    donnees = hyp.ParoiDonnee("mur", couches=couches, rsi_m2k_w=0.25, rse_m2k_w=0.0001)
    assert donnees.u_recalcule() == pytest.approx(1 / (0.25 + r + 0.0001))
    assert "(donnés)" in donnees.en_clair()


def test_une_lame_d_air_se_donne_par_sa_resistance():
    paroi = hyp.ParoiDonnee("mur", couches=[BRIQUE_ITE[1], {"nom": "lame d'air", "resistance_m2k_w": 0.17}])
    assert paroi.u_recalcule() == pytest.approx(1 / (0.13 + 0.24 / 0.68 + 0.17 + 0.04))
    construction = hyp.construction_par_couches("mur", paroi.couches)
    assert type(construction.materials[0]).__name__ == "EnergyMaterialNoMass"


def test_les_couches_des_maisons_jumelles_se_lisent_telles_quelles():
    """Les tuples (nom, épaisseur m, λ, ρ, c) de verification/maisons_jumelles_phases.py, de l'intérieur vers le
    dehors, donnent le même U que u_des_couches de ce script, avec les mêmes Rsi et Rse."""
    tuples = [(c["nom"], c["epaisseur_m"], c["conductivite_w_m_k"], c["masse_volumique_kg_m3"],
               c["chaleur_massique_j_kg_k"]) for c in BRIQUE_ITE]
    u_du_script = 1.0 / (0.13 + 0.04 + sum(d / k for _, d, k, _, _ in tuples))      # maisons_jumelles_phases.u_des_couches
    assert hyp.ParoiDonnee("mur", couches=tuples).u_recalcule() == pytest.approx(u_du_script)


# --- La construction d'EnergyPlus ---------------------------------------------------------------------------

def test_les_couches_passent_du_dehors_vers_le_dedans_avec_leurs_absorptions():
    construction = hyp.construction_par_couches("brique", hyp.ParoiDonnee("mur", couches=BRIQUE_ITE).couches,
                                                absorption_exterieure=0.23, absorption_interieure=0.17)
    noms = [m.identifier for m in construction.materials]
    assert noms == ["brique_3_enduit", "brique_2_polystyr_ne", "brique_1_brique_pleine", "brique_0_enduit_pl_tre"]
    assert construction.materials[0].solar_absorptance == 0.23
    assert construction.materials[-1].solar_absorptance == 0.17
    assert construction.materials[1].solar_absorptance == 0.7                  # le défaut, entre les 2 faces
    assert construction.r_value == pytest.approx(3.98783 - 0.17, abs=1e-4)      # sans les résistances superficielles


# --- Quelle face prend quelle paroi -------------------------------------------------------------------------

def test_sans_parois_donnees_rien_ne_change():
    avant = _murs(_immeuble(hyp.Parois()))
    assert {c.identifier for c in avant.values()} == {"mur"}


def test_la_paroi_la_plus_precise_l_emporte():
    parois = hyp.Parois(paroi=[
        {"quoi": "mur", "nom": "brique", "couches": BRIQUE_ITE},
        {"quoi": "mur", "nom": "nord", "orientations": ["N"], "u": 0.8},
        {"quoi": "mur", "nom": "étage", "niveau": 1, "u": 0.5},
        {"quoi": "mur", "nom": "nord de l'étage", "orientations": ["N"], "niveau": 1, "u": 0.2},
    ])
    murs = _murs(_immeuble(parois))
    assert murs[(0, "S")].identifier == "mur" and murs[(0, "S")].r_value == pytest.approx(3.98783 - 0.17, abs=1e-4)
    assert murs[(0, "N")].identifier == "mur_1"
    assert murs[(1, "S")].identifier == "mur_2"
    assert murs[(1, "N")].identifier == "mur_3"
    assert 1 / (murs[(1, "N")].r_value + hyp.R_SURFACES) == pytest.approx(0.2, abs=1e-3)


def test_2_parois_aussi_precises_sur_la_meme_face_sont_refusees():
    parois = hyp.Parois(paroi=[{"quoi": "mur", "orientations": ["N"], "u": 0.8},
                               {"quoi": "mur", "niveau": 0, "u": 0.5}])
    with pytest.raises(ValueError, match="visée par 2 parois aussi précises"):
        _immeuble(parois)


def test_le_toit_et_le_plancher_se_donnent_par_couches_aussi():
    parois = hyp.Parois(paroi=[{"quoi": "toit", "couches": BRIQUE_ITE[2:]},
                               {"quoi": "plancher", "couches": BRIQUE_ITE[:2]}])
    modele = _immeuble(parois)
    types = {f.type.name: f.properties.energy.construction for p in modele.rooms for f in p.faces
             if f.boundary_condition.name in ("Outdoors", "Ground") and f.type.name != "Wall"}
    assert types["RoofCeiling"].materials[0].identifier == "toit_1_enduit"
    assert types["Floor"].materials[-1].identifier == "plancher_0_enduit_pl_tre"


def test_l_absorption_interieure_touche_la_face_interieure_de_toutes_les_parois_opaques():
    modele = _immeuble(hyp.Parois(absorption_interieure=0.3, paroi=[{"quoi": "mur", "orientations": ["N"], "u": 0.8,
                                                                     "absorption_interieure": 0.5}]))
    for piece in modele.rooms:
        for face in piece.faces:
            attendu = 0.5 if face.type.name == "Wall" and hyp._secteur(face.azimuth) == "N" else 0.3
            assert face.properties.energy.construction.materials[-1].solar_absorptance == attendu


def test_les_parois_dites_dans_les_hypotheses():
    choix = hyp.Hypotheses(usage="logement", periode="1975_1988", parois=hyp.Parois(
        absorption_interieure=0.3, paroi=[{"quoi": "mur", "nom": "brique ITE", "couches": BRIQUE_ITE, "u_source": 0.24},
                                          {"quoi": "mur", "orientations": ["N"], "u": 0.8}]))
    texte = "\n".join(choix.justification())
    assert "mur : U = 0.251 W/m².K, couches données ([[parois.paroi]]), U recalculé" in texte
    assert "U recalculé 0,251 W/m².K avec Rsi 0,13 et Rse 0,04" in texte
    assert "mur (N) : U = 0,8 W/m².K, donné" in texte
    assert "absorption solaire des faces intérieures des parois opaques : 0.3" in texte
    assert "leur inertie est celle de leurs couches" in texte


# --- Les refus ----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("donnees, message", [
    ({"u_mur": 0.4, "paroi": [{"quoi": "mur", "u": 0.3}]}, "u_mur et une paroi « mur » commune"),
    ({"isolant_du_toit_cm": 10, "paroi": [{"quoi": "toit", "couches": BRIQUE_ITE}]}, "isolant_du_toit_cm"),
    ({"paroi": [{"quoi": "mur", "u": 0.3}, {"quoi": "mur", "u": 0.4}]}, "une seule paroi commune"),
    ({"paroi": [{"quoi": "mur", "niveau": 1, "u": 0.3}, {"quoi": "mur", "niveau": 1, "u": 0.4}]}, "les mêmes faces"),
    ({"paroi": [{"quoi": "toit", "orientations": ["S"], "u": 0.3}]}, "orientation ne vaut que pour un mur"),
    ({"paroi": [{"quoi": "mur", "orientations": ["Sud"], "u": 0.3}]}, "une liste parmi N, NE"),
    ({"paroi": [{"quoi": "fenetre", "u": 0.3}]}, "connus : mur, toit, plancher"),
    ({"paroi": [{"quoi": "mur"}]}, "donner u .* ou couches"),
    ({"paroi": [{"quoi": "mur", "u": 0.3, "couches": BRIQUE_ITE}]}, "l'un ou l'autre"),
    ({"paroi": [{"quoi": "mur", "u": 0.3, "u_source": 0.3}]}, "vont avec des couches"),
    ({"paroi": [{"quoi": "mur", "u": 0.3, "couche": []}]}, "clés inconnues : couche"),
    ({"paroi": [{"quoi": "mur", "couches": [{"nom": "brique", "epaisseur_m": 0.2}]}]}, "il manque conductivite_w_m_k"),
    ({"paroi": [{"quoi": "mur", "couches": [{**BRIQUE_ITE[1], "epaisseur_m": 24}]}]}, "en mètres"),
    ({"paroi": [{"quoi": "mur", "couches": [{**BRIQUE_ITE[1], "resistance_m2k_w": 0.2}]}]}, "pas les 2"),
    ({"paroi": [{"quoi": "mur", "couches": [{**BRIQUE_ITE[1], "conductivite_w_m_k": 0}]}]}, "un nombre positif"),
    ({"paroi": [{"quoi": "mur", "u": 0.3, "absorption_exterieure": 1.2}]}, "comprise entre 0 et 1"),
    ({"paroi": [{"quoi": "mur", "u": 0.3, "niveau": -1}]}, "0 pour le plus bas"),
])
def test_une_paroi_mal_donnee_dit_ce_qui_ne_va_pas(donnees, message):
    with pytest.raises(ValueError, match=message):
        hyp.Parois(**donnees)


def _etude(tmp_path, texte):
    fichier = tmp_path / "etude.toml"
    fichier.write_text('maquette = "a.ifc"\n' + texte, encoding="utf-8")
    return fichier


def test_la_table_de_l_etude_se_lit_et_se_refuse_avec_le_nom_de_la_section(tmp_path):
    lue = etude.lire(_etude(tmp_path, '''[parois]
absorption_interieure = 0.3
[[parois.paroi]]
quoi = "mur"
nom = "brique ITE"
u_source = 0.24
[[parois.paroi.couches]]
nom = "brique"
epaisseur_m = 0.24
conductivite_w_m_k = 0.68
masse_volumique_kg_m3 = 1700
chaleur_massique_j_kg_k = 1000
[[parois.paroi.couches]]
nom = "polystyrene"
epaisseur_m = 0.12
conductivite_w_m_k = 0.035
masse_volumique_kg_m3 = 20
chaleur_massique_j_kg_k = 1450
[[parois.paroi]]
quoi = "mur"
orientations = ["N", "NE"]
niveau = 0
u = 0.8
'''))
    assert [p.nom for p in lue.parois.paroi] == ["brique ITE", None]
    assert [c.nom for c in lue.parois.paroi[0].couches] == ["brique", "polystyrene"]
    assert lue.parois.paroi[1].orientations == ("N", "NE")
    with pytest.raises(etude.EtudeInvalide, match=r"\[parois\] : .*clés inconnues : couche"):
        etude.lire(_etude(tmp_path, '[parois]\n[[parois.paroi]]\nquoi = "mur"\ncouche = 1\n'))


def test_un_scenario_qui_isolerait_la_paroi_commune_sans_toucher_les_parois_donnees_est_refuse(tmp_path):
    with pytest.raises(etude.EtudeInvalide, match="isolant_des_murs_cm changerait la paroi « mur » commune"):
        etude.lire(_etude(tmp_path, '''[parois]
[[parois.paroi]]
quoi = "mur"
orientations = ["N"]
u = 0.8
[[scenario]]
nom = "isolé"
[scenario.parois]
isolant_des_murs_cm = 14
'''))
    # Un scénario qui donne sa propre liste remplace celle de l'étude : il est reçu.
    lue = etude.lire(_etude(tmp_path, '''[parois]
[[parois.paroi]]
quoi = "mur"
orientations = ["N"]
u = 0.8
[[scenario]]
nom = "isolé"
[scenario.parois]
isolant_des_murs_cm = 14
[[scenario.parois.paroi]]
quoi = "mur"
orientations = ["N"]
u = 0.3
'''))
    assert [s.nom for s in lue.scenarios][-1] == "isolé"


def test_la_teinte_commune_reste_permise_quand_aucune_paroi_donnee_n_a_la_sienne():
    parois = hyp.Parois(paroi=[{"quoi": "mur", "orientations": ["N"], "u": 0.8}])
    assert hyp.conflits_du_scenario(parois, {"absorption_des_murs": 0.4}) == []
    teintee = hyp.Parois(paroi=[{"quoi": "mur", "orientations": ["N"], "u": 0.8, "absorption_exterieure": 0.9}])
    assert hyp.conflits_du_scenario(teintee, {"absorption_des_murs": 0.4})


def test_les_propositions_ecartent_l_isolation_quand_les_murs_sont_donnes_par_couches():
    parois = hyp.Parois(paroi=[{"quoi": "mur", "couches": BRIQUE_ITE}])
    mesures = {m.cle: hyp.conflits_du_scenario(parois, dict(m.parois)) for m in propositions.PALETTE}
    assert mesures["isolation_exterieure"]
    assert not mesures["murs_clairs"] and not mesures["vitrage_controle_solaire"]


# --- Les ponts thermiques et le carbone ----------------------------------------------------------------------

def test_le_pont_thermique_va_dans_la_couche_la_plus_isolante_des_couches_donnees():
    construction = hyp.construction_par_couches("brique", hyp.ParoiDonnee("mur", couches=BRIQUE_ITE).couches)
    degradee = degrader(construction, 0.05, "pont")
    avant = {m.identifier: m.conductivity for m in construction.materials}
    apres = {m.identifier.removesuffix("_pont"): m.conductivity for m in degradee.materials}
    changees = [n for n in avant if avant[n] != apres[n]]
    assert changees == ["brique_2_polystyr_ne"]
    assert degradee.u_factor == pytest.approx(construction.u_factor + 0.05, abs=1e-6)


def _mur_creux():
    """Un mur creux non isolé (Loughborough, 18/12/2026) : 2 briques, une lame d'air de 0,18 m².K/W, du plâtre."""
    from honeybee_energy.construction.opaque import OpaqueConstruction
    from honeybee_energy.material.opaque import EnergyMaterial, EnergyMaterialNoMass
    return OpaqueConstruction("creux", [
        EnergyMaterial("brique_dehors", 0.1025, 0.77, 1700, 800),
        EnergyMaterialNoMass("lame", 0.18),
        EnergyMaterial("brique_dedans", 0.1025, 0.77, 1700, 800),
        EnergyMaterial("platre", 0.013, 0.57, 1300, 1000)])


def test_un_pont_plus_fort_que_la_lame_d_air_prend_le_reste_dans_les_briques():
    creux = _mur_creux()
    degradee = degrader(creux, 0.69, "pont", "des ponts thermiques")
    assert degradee.u_factor == pytest.approx(creux.u_factor + 0.69, abs=1e-6)
    r = {m.identifier.removesuffix("_pont"): m.r_value for m in degradee.materials}
    assert r["lame"] == pytest.approx(0.001)                 # la plus résistante vidée la première
    assert r["platre"] == pytest.approx(creux.materials[3].r_value)    # la moins résistante pas touchée
    assert r["brique_dehors"] < creux.materials[0].r_value          # la 2e, à égalité, par le premier rang
    assert r["brique_dedans"] == pytest.approx(creux.materials[2].r_value)


def test_quand_la_couche_la_plus_isolante_suffit_rien_ne_change():
    creux = _mur_creux()
    degradee = degrader(creux, 0.5, "pont")
    changees = [m.identifier for m, n in zip(creux.materials, degradee.materials) if m.r_value != n.r_value]
    assert changees == ["lame"]
    assert degradee.u_factor == pytest.approx(creux.u_factor + 0.5, abs=1e-6)


def test_un_pont_plus_fort_que_tout_le_mur_reste_refuse():
    with pytest.raises(ValueError, match="plus que la résistance des couches"):
        degrader(_mur_creux(), 50.0, "pont")


def test_l_isolant_ajoute_se_compte_face_par_face():
    avant = hyp.Parois(paroi=[{"quoi": "mur", "orientations": ["N"], "u": 0.8}])
    apres = hyp.Parois(paroi=[{"quoi": "mur", "orientations": ["N"], "u": 0.4}])
    modele = _immeuble(avant)
    u_avant = hyp.u_des_faces(modele, "1975_1988", avant, None, RANGS)
    u_apres = hyp.u_des_faces(modele, "1975_1988", apres, None, RANGS)
    nord = [f for p in modele.rooms for f in p.faces if f.type.name == "Wall" and hyp._secteur(f.azimuth) == "N"]
    assert sum(f.area for f in nord) == pytest.approx(60.0)
    assert etude._isolant_ajoute_par_face(modele, u_avant, u_apres) == pytest.approx((1 / 0.4 - 1 / 0.8) * 60.0)

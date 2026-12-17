"""La règle de la casquette au sud : un repère dit au compte rendu, jamais une correction. Sans EnergyPlus.

profondeur = (hauteur de la baie + au_dessus_m) / tan(90° - latitude + 23,44°) met la vitre entière à l'ombre à midi
solaire au solstice d'été, plein sud. La profondeur donnée est jouée telle quelle ; au-delà de la règle de plus de
25 %, le compte rendu le dit, une ligne par scénario. "regle" la calcule baie par baie.
"""

import math
import sys
from pathlib import Path

import pytest

pytest.importorskip("honeybee_energy")
from honeybee.model import Model  # noqa: E402
from honeybee.room import Room  # noqa: E402

from rayflect import etude, lieu as lieux, protections_solaires as ps  # noqa: E402

BORDEAUX, LILLE, MARSEILLE = 44.841, 50.63, 43.30


def _a_la_main(hauteur_m, latitude, au_dessus_m=0.0):
    """La règle refaite ici, sans le code : la hauteur du soleil à midi au solstice d'été, puis le triangle."""
    soleil = math.radians(90.0 - latitude + 23.44)
    return (hauteur_m + au_dessus_m) * math.cos(soleil) / math.sin(soleil)


def _salle(*hauteurs, murs=("S",)):
    """Une pièce de 8 × 6 × 3 m ; sur chaque mur demandé, une baie par hauteur donnée, de 1 m de large."""
    normales = {"S": (0, -1), "N": (0, 1), "E": (1, 0), "O": (-1, 0)}
    piece = Room.from_box("salle", 8, 6, 3)
    from honeybee.aperture import Aperture
    from ladybug_geometry.geometry3d import Face3D, Point3D

    for face in piece.faces:
        if face.type.name != "Wall":
            continue
        for mur in murs:
            nx, ny = normales[mur]
            if (round(face.normal.x), round(face.normal.y)) != (nx, ny):
                continue
            # Les baies au milieu du mur, l'une à côté de l'autre, l'appui à 0,9 m.
            centre = face.geometry.center
            le_long = (-ny, nx)
            for rang, hauteur in enumerate(hauteurs):
                x0 = centre.x + le_long[0] * (rang * 1.5 - 1.0)
                y0 = centre.y + le_long[1] * (rang * 1.5 - 1.0)
                x1, y1 = x0 + le_long[0], y0 + le_long[1]
                vitre = Face3D([Point3D(x0, y0, 0.9), Point3D(x1, y1, 0.9), Point3D(x1, y1, 0.9 + hauteur),
                                Point3D(x0, y0, 0.9 + hauteur)])
                if vitre.normal.dot(face.normal) < 0:
                    vitre = vitre.flip()
                face.add_aperture(Aperture(f"baie_{mur}_{rang}", vitre))
    return Model("essai", rooms=[piece])


def _profondeur(baie):
    """Jusqu'où la casquette d'une baie sort de sa vitre, le long de la normale (m)."""
    (ombre,) = baie.outdoor_shades
    plan = baie.geometry.center
    return max((p - plan).dot(baie.normal) for p in ombre.geometry.vertices)


# ─────────────────────────────── la règle ───────────────────────────────

def test_la_regle_a_bordeaux_lille_et_marseille():
    assert ps.hauteur_du_soleil_au_solstice(BORDEAUX) == pytest.approx(68.6, abs=0.01)
    assert round(ps.profondeur_selon_la_regle(1.40, BORDEAUX), 2) == 0.55
    for latitude in (BORDEAUX, LILLE, MARSEILLE):
        assert ps.profondeur_selon_la_regle(1.40, latitude) == pytest.approx(_a_la_main(1.40, latitude), abs=1e-9)
    # Plus au nord, le soleil d'été est plus bas : la casquette de la règle s'allonge.
    assert round(ps.profondeur_selon_la_regle(1.40, LILLE), 2) == 0.72
    assert round(ps.profondeur_selon_la_regle(1.40, MARSEILLE), 2) == 0.51


def test_la_regle_compte_l_ecart_au_dessus_de_la_baie():
    assert ps.profondeur_selon_la_regle(1.40, BORDEAUX, 0.3) == pytest.approx(_a_la_main(1.70, BORDEAUX), abs=1e-9)


@pytest.mark.parametrize("latitude", [None, 20.0, 23.44, -33.9])
def test_la_regle_hors_de_sa_zone_est_refusee(latitude):
    with pytest.raises(ValueError):
        ps.profondeur_selon_la_regle(1.40, latitude)


# ─────────────────────────────── le signalement ───────────────────────────────

def test_a_1_m_le_compte_rendu_le_dit_et_la_casquette_reste_de_1_m():
    modele, contexte = _salle(1.40), {"latitude": BORDEAUX}
    assert ps.poser(modele, ps.Casquette(1.0), contexte) == 1
    (ligne,) = ps.dire_les_casquettes(contexte["casquettes_posees"])
    assert "1 m, jouée telle quelle" in ligne and "0.55 m (baies de 1.4 m)" in ligne
    assert "plus de 25 %" in ligne and "pas un optimum" in ligne and "plusieurs profondeurs" in ligne
    assert "mi-saison" in ligne and "chauffage" in ligne
    # La règle informe, elle ne corrige rien : la casquette posée garde ses 1 m.
    (baie,) = modele.apertures
    assert _profondeur(baie) == pytest.approx(1.0, abs=1e-6)


def test_a_0_60_m_rien_n_est_dit():
    modele, contexte = _salle(1.40), {"latitude": BORDEAUX}
    ps.poser(modele, ps.Casquette(0.60), contexte)
    assert ps.dire_les_casquettes(contexte["casquettes_posees"]) == []
    assert _profondeur(modele.apertures[0]) == pytest.approx(0.60, abs=1e-6)


def test_le_seuil_est_a_25_pour_cent_au_dela_de_la_regle():
    regle = ps.profondeur_selon_la_regle(1.40, BORDEAUX)
    for profondeur, dit in ((regle * 1.24, False), (regle * 1.26, True)):
        modele, contexte = _salle(1.40), {"latitude": BORDEAUX}
        ps.poser(modele, ps.Casquette(profondeur), contexte)
        assert bool(ps.dire_les_casquettes(contexte["casquettes_posees"])) is dit, profondeur


def test_une_seule_ligne_pour_plusieurs_baies_et_plusieurs_hauteurs():
    modele, contexte = _salle(1.40, 1.80, 1.40), {"latitude": BORDEAUX}
    ps.poser(modele, ps.Casquette(1.2, niveaux=None), contexte)
    ps.poser(modele, ps.Casquette(1.2, baies=None, inclinaison_deg=0.0), contexte)     # une 2e pose, même scénario
    lignes = ps.dire_les_casquettes(contexte["casquettes_posees"])
    assert len(lignes) == 1
    assert "0.55 m (baies de 1.4 m)" in lignes[0] and "0.71 m (baies de 1.8 m)" in lignes[0]


def test_seules_les_baies_au_sud_sont_comparees_a_la_regle():
    modele, contexte = _salle(1.40, murs=("E", "O")), {"latitude": BORDEAUX}
    ps.poser(modele, ps.Casquette(1.5, orientations=("E", "O")), contexte)
    assert ps.dire_les_casquettes(contexte["casquettes_posees"]) == []


def test_une_etude_sans_lieu_pose_comme_avant_et_ne_dit_rien():
    avant, apres = _salle(1.40), _salle(1.40)
    for baie in avant.apertures:
        baie.overhang(1.0, 0.0)
    contexte = {}
    ps.poser(apres, ps.Casquette(1.0), contexte)
    ps.poser(_salle(1.40), ps.Casquette(1.0))                   # sans contexte du tout
    assert ps.dire_les_casquettes(contexte["casquettes_posees"]) == []
    assert ([o.geometry.vertices for o in avant.apertures[0].outdoor_shades]
            == [o.geometry.vertices for o in apres.apertures[0].outdoor_shades])


# ─────────────────────────────── "regle" ───────────────────────────────

def test_regle_calcule_chaque_baie_selon_sa_hauteur():
    modele, contexte = _salle(1.40, 1.80), {"latitude": BORDEAUX}
    assert ps.poser(modele, ps.Casquette(ps.REGLE, orientations=("S",)), contexte) == 2
    profondeurs = sorted(round(_profondeur(b), 3) for b in modele.apertures)
    assert profondeurs == [round(_a_la_main(1.40, BORDEAUX), 2), round(_a_la_main(1.80, BORDEAUX), 2)]
    (ligne,) = ps.dire_les_casquettes(contexte["casquettes_posees"])
    assert "selon la règle" in ligne and "0.55 m (baies de 1.4 m)" in ligne and "0.71 m (baies de 1.8 m)" in ligne
    assert "pas un optimum" in ligne


def test_regle_avec_un_ecart_au_dessus_de_la_baie():
    modele, contexte = _salle(1.40), {"latitude": LILLE}
    ps.poser(modele, ps.Casquette(ps.REGLE, au_dessus_m=0.3), contexte)
    assert _profondeur(modele.apertures[0]) == pytest.approx(round(_a_la_main(1.40, LILLE, 0.3), 2), abs=1e-6)
    assert "0.3 m au-dessus" in ps.dire_les_casquettes(contexte["casquettes_posees"])[0]


@pytest.mark.parametrize("profondeur", ["règle", "auto", 0, 0.0, -0.5, True, None])
def test_une_profondeur_qui_n_en_est_pas_une_est_refusee(profondeur):
    with pytest.raises(ValueError, match="profondeur_m"):
        ps.Casquette(profondeur)


@pytest.mark.parametrize("au_dessus", [-0.1, "haut", True])
def test_un_ecart_au_dessus_impossible_est_refuse(au_dessus):
    with pytest.raises(ValueError, match="au_dessus_m"):
        ps.Casquette(0.8, au_dessus_m=au_dessus)


@pytest.mark.parametrize("contexte, motif", [
    ({}, "latitude du lieu n'est pas connue"),
    (None, "latitude du lieu n'est pas connue"),
    ({"latitude": 20.0}, "nord du tropique"),
    ({"latitude": -33.9}, "hémisphère nord"),
])
def test_regle_sans_latitude_ou_hors_zone_est_refusee(contexte, motif):
    with pytest.raises(ValueError, match=motif) as refus:
        ps.poser(_salle(1.40), ps.Casquette(ps.REGLE), contexte)
    assert "donner la profondeur en mètres" in str(refus.value)


def test_regle_sur_une_baie_qui_n_est_pas_au_sud_est_refusee():
    modele = _salle(1.40, murs=("S", "E"))
    with pytest.raises(ValueError, match="n'est pas au sud") as refus:
        ps.poser(modele, ps.Casquette(ps.REGLE, orientations=("S", "E")), {"latitude": BORDEAUX})
    assert "donner la profondeur en mètres" in str(refus.value)
    assert not any(b.outdoor_shades for b in modele.apertures)          # rien n'est posé à moitié


# ─────────────────────────────── au_dessus_m ───────────────────────────────

def test_au_dessus_0_donne_exactement_la_casquette_de_honeybee():
    avant, apres = _salle(1.40), _salle(1.40)
    avant.apertures[0].overhang(0.8, 15.0)
    ps.poser(apres, ps.Casquette(0.8, inclinaison_deg=15.0, au_dessus_m=0.0))
    assert ([o.geometry.vertices for o in avant.apertures[0].outdoor_shades]
            == [o.geometry.vertices for o in apres.apertures[0].outdoor_shades])


def test_au_dessus_la_casquette_monte_dehors_et_garde_sa_profondeur():
    modele = _salle(1.40)
    ps.poser(modele, ps.Casquette(0.8, au_dessus_m=0.3))
    (baie,) = modele.apertures
    (ombre,) = baie.outdoor_shades
    haut = max(p.z for p in baie.geometry.vertices)
    assert all(p.z == pytest.approx(haut + 0.3, abs=1e-6) for p in ombre.geometry.vertices)
    plan = baie.geometry.center
    assert all((p - plan).dot(baie.normal) >= -1e-6 for p in ombre.geometry.vertices)     # du côté du dehors
    assert _profondeur(baie) == pytest.approx(0.8, abs=1e-6)


def test_au_dessus_une_casquette_inclinee_reste_au_dessus_de_la_baie():
    modele = _salle(1.40)
    ps.poser(modele, ps.Casquette(0.5, inclinaison_deg=20.0, au_dessus_m=0.3))
    (baie,) = modele.apertures
    (ombre,) = baie.outdoor_shades
    haut = max(p.z for p in baie.geometry.vertices)
    assert max(p.z for p in ombre.geometry.vertices) == pytest.approx(haut + 0.3, abs=1e-6)
    assert min(p.z for p in ombre.geometry.vertices) == pytest.approx(
        haut + 0.3 - 0.5 * math.sin(math.radians(20.0)), abs=1e-6)


# ─────────────────────────────── dans l'étude ───────────────────────────────

ETUDE = '''usage = "bureau"
ombres_tous_les_n_jours = 30
[lieu]
meteo = '{meteo}'
[batiment]
longueur_m = 20.0
largeur_m = 10.0
niveaux = 1
hauteur_d_etage_m = 3.0
vitrage_m2 = {{ S = 24.0, N = 8.0 }}
[[scenario]]
nom = "sans"
[[scenario]]
nom = "un metre"
[[scenario.element]]
type = "casquette"
profondeur_m = 1.0
[[scenario]]
nom = "courte"
[[scenario.element]]
type = "casquette"
profondeur_m = 0.3
[[scenario]]
nom = "selon la regle"
[[scenario.element]]
type = "casquette"
profondeur_m = "regle"
orientations = ["S"]
'''


def test_l_etude_dit_la_regle_une_fois_par_scenario(tmp_path, monkeypatch):
    """Le chemin de l'étude : la latitude du lieu arrive aux casquettes, la ligne au compte rendu du scénario."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "verification"))
    import reference

    try:
        denver = reference.meteo_de_denver()
    except reference.ReferenceIndisponible as erreur:
        pytest.skip(f"météo de référence indisponible : {erreur}")
    monkeypatch.setattr(lieux, "completer", lambda lieu, *a, **k: lieu)          # rien n'est demandé au réseau
    fichier = tmp_path / "etude.toml"
    fichier.write_text(ETUDE.format(meteo=denver), encoding="utf-8")
    lue = etude.lire(fichier)
    cadre = etude._cadrer(lue, tmp_path / "sortie", lambda _texte: None)
    contexte = {"epw": cadre.epw, "usage": lue.usage, "chemin_epw": cadre.chemin_epw, "dire": lambda _texte: None,
                "horloge": cadre.horloge}
    dits = {s.nom: etude._ecrire(cadre, s, contexte).dit for s in lue.scenarios}
    au_dela = {nom: [d for d in dit if "jouée telle quelle" in d] for nom, dit in dits.items()}
    assert [len(au_dela[nom]) for nom in ("sans", "un metre", "courte", "selon la regle")] == [0, 1, 0, 0]
    assert f"latitude {cadre.lieu.latitude:.2f}°" in au_dela["un metre"][0]
    assert sum("selon la règle" in d for d in dits["selon la regle"]) == 1
    assert "casquettes_posees" not in contexte


def test_l_etude_refuse_une_profondeur_en_texte(tmp_path):
    fichier = tmp_path / "etude.toml"
    fichier.write_text('usage = "bureau"\n[batiment]\nlongueur_m = 10.0\nlargeur_m = 8.0\nniveaux = 1\n'
                       'hauteur_d_etage_m = 3.0\nvitrage_m2 = { S = 8.0 }\n[[scenario]]\nnom = "c"\n'
                       '[[scenario.element]]\ntype = "casquette"\nprofondeur_m = "grande"\n', encoding="utf-8")
    with pytest.raises(etude.EtudeInvalide, match="profondeur_m"):
        etude.lire(fichier)

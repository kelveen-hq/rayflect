"""L'émetteur de chauffage et sa part rayonnante (rayflect.emetteur), sans EnergyPlus.

Ce qui est vérifié : l'émetteur type de chaque usage, climatisé ou non ; l'entrée du fichier d'étude ; une part
hors de 0 à 1 refusée ; à une part nulle, le fichier d'EnergyPlus n'est pas touché ; sinon chaque pièce chauffée
reçoit un radiateur qui rayonne sur ses parois au prorata des aires, le système idéal restant en second.
"""

import pytest

from rayflect import emetteur, etude, hypotheses as hyp

ETUDE = '''usage = "{usage}"
climatisation = {clim}
{en_plus}
[lieu]
latitude = 44.841
longitude = -0.570
[batiment]
longueur_m = 20.0
largeur_m = 10.0
niveaux = 2
hauteur_d_etage_m = 3.0
vitrage_m2 = {{ S = 24.0, N = 8.0 }}
[[scenario]]
nom = "tel quel"
'''


def _lire(tmp_path, usage="bureau", clim=False, en_plus=""):
    fichier = tmp_path / "etude.toml"
    fichier.write_text(ETUDE.format(usage=usage, clim="true" if clim else "false", en_plus=en_plus), encoding="utf-8")
    return etude.lire(fichier)


@pytest.mark.parametrize("usage", sorted(hyp.USAGES))
@pytest.mark.parametrize("clim", [False, True])
def test_chaque_usage_a_un_emetteur_type(usage, clim):
    assert (usage, clim) in emetteur.EMETTEUR_TYPE
    retenu = emetteur.retenu(usage, clim)
    assert retenu.nom in emetteur.EMETTEURS
    assert retenu.part_rayonnante == emetteur.EMETTEURS[retenu.nom][0]
    assert "[H]" in retenu.origine


def test_les_emetteurs_types_valides():
    attendus = {("bureau", True): ("soufflage", 0.0), ("bureau", False): ("radiateurs_a_eau", 0.3),
                ("enseignement", False): ("radiateurs_a_eau", 0.3), ("logement", False): ("radiateurs_a_eau", 0.3),
                ("sante", False): ("radiateurs_a_eau", 0.3), ("activite", False): ("soufflage", 0.0),
                ("activite", True): ("soufflage", 0.0)}
    for (usage, clim), (nom, part) in attendus.items():
        retenu = emetteur.retenu(usage, clim)
        assert (retenu.nom, retenu.part_rayonnante) == (nom, part)


def test_les_parts_du_catalogue():
    parts = {nom: part for nom, (part, _quoi, _source) in emetteur.EMETTEURS.items()}
    assert parts == {"soufflage": 0.0, "convecteurs_electriques": 0.1, "radiateurs_a_eau": 0.3,
                     "plancher_chauffant": 0.5, "panneaux_rayonnants": 0.67, "tubes_radiants": 0.9}
    assert all("[S]" in source for _part, _quoi, source in emetteur.EMETTEURS.values())


def test_un_usage_sans_emetteur_type_garde_le_soufflage():
    retenu = emetteur.retenu("entrepot", False)
    assert (retenu.nom, retenu.part_rayonnante) == ("soufflage", 0.0)
    assert "pas d'émetteur type" in retenu.origine


def test_la_constante_ramene_au_soufflage(monkeypatch):
    monkeypatch.setattr(emetteur, "EMETTEUR_TYPE_PAR_DEFAUT", False)
    for usage in hyp.USAGES:
        assert emetteur.retenu(usage, False).part_rayonnante == 0.0
    assert emetteur.retenu("bureau", False, "plancher_chauffant").part_rayonnante == 0.5    # donné : gardé


def test_l_etude_donne_l_emetteur_ou_sa_part(tmp_path):
    lue = _lire(tmp_path, en_plus='emetteur = "convecteurs_electriques"')
    assert (lue.emetteur, lue.part_rayonnante) == ("convecteurs_electriques", None)
    lue = _lire(tmp_path, en_plus="part_rayonnante = 0.2")
    assert lue.part_rayonnante == 0.2
    retenu = emetteur.retenu(lue.usage, lue.climatisation, lue.emetteur, lue.part_rayonnante)
    assert (retenu.part_rayonnante, retenu.origine) == (0.2, "part rayonnante donnée dans l'étude")
    retenu = emetteur.retenu("bureau", False, "radiateurs_a_eau", 0.25)
    assert (retenu.nom, retenu.part_rayonnante) == ("radiateurs_a_eau", 0.25)
    assert emetteur.retenu("bureau", False, "soufflage").part_rayonnante == 0.0


@pytest.mark.parametrize("en_plus", ["part_rayonnante = 1.5", "part_rayonnante = -0.1", "part_rayonnante = true",
                                     'part_rayonnante = "0.3"', 'emetteur = "cheminee"'])
def test_une_entree_fausse_est_refusee(tmp_path, en_plus):
    with pytest.raises(etude.EtudeInvalide):
        _lire(tmp_path, en_plus=en_plus)


def test_le_compte_rendu_dit_l_emetteur_et_son_origine():
    lignes = hyp.Hypotheses("bureau", climatisation=False).justification()
    ligne = next(ligne for ligne in lignes if ligne.startswith("émetteur de chauffage"))
    assert "part rayonnante 0.3" in ligne and "[H]" in ligne and "[S] IES VE" in ligne and "7 %" in ligne
    ligne = next(ligne for ligne in hyp.Hypotheses("bureau", climatisation=True).justification()
                 if ligne.startswith("émetteur de chauffage"))
    assert "part rayonnante 0 " in ligne


def _idf(double_flux=False):
    """Le texte qu'écrit Honeybee pour 2 niveaux d'un bâtiment de bureaux, sans EnergyPlus."""
    from honeybee.model import Model
    from honeybee.room import Room
    from ladybug_geometry.geometry3d import Point3D

    from rayflect import ventilation

    bas = Room.from_box("bas", 10, 8, 3)
    haut = Room.from_box("haut", 10, 8, 3, origin=Point3D(0, 0, 3))
    for piece in (bas, haut):
        sud = next(f for f in piece.faces if f.type.name == "Wall" and abs(f.azimuth - 180.0) < 1.0)
        sud.apertures_by_ratio(0.4)
    Room.solve_adjacency([bas, haut])
    modele = Model("essai", rooms=[bas, haut])
    hyp.appliquer(modele, hyp.Hypotheses("bureau"))
    if double_flux:
        ventilation.poser(modele, ventilation.DOUBLE_FLUX)
    return modele, modele.to.idf(modele)


def test_a_une_part_nulle_le_fichier_ne_change_pas():
    _modele, texte = _idf()
    assert emetteur.retoucher(texte, 0.0) == (texte, [])


def test_une_part_hors_de_0_a_1_est_refusee():
    _modele, texte = _idf()
    for part in (1.2, -0.5, float("nan")):
        with pytest.raises(ValueError):
            emetteur.retoucher(texte, part)


@pytest.mark.parametrize("double_flux", [False, True])
def test_chaque_piece_chauffee_recoit_un_radiateur(double_flux):
    modele, texte = _idf(double_flux)
    retouche, zones = emetteur.retoucher(texte, 0.3)
    assert sorted(zones) == sorted(p.identifier for p in modele.rooms)
    objets = [champs for _d, _f, champs in emetteur.objets(retouche)]
    classes = [champs[0] for champs in objets]
    assert "HVACTemplate:Zone:IdealLoadsAirSystem" not in classes
    assert classes.count("HVACTemplate:Thermostat") == 2              # le thermostat garde son modèle
    radiateurs = [c for c in objets if c[0] == "ZoneHVAC:Baseboard:RadiantConvective:Electric"]
    assert len(radiateurs) == 2
    for piece in modele.rooms:
        champs = next(c for c in radiateurs if c[1] == emetteur.NOM.format(zone=piece.identifier))
        assert champs[3] == "CapacityPerFloorArea" and float(champs[5]) == emetteur.PUISSANCE_W_M2
        assert float(champs[8]) == 0.3 and float(champs[9]) == 0.0       # part rayonnante ; rien aux occupants
        paires = list(zip(champs[10::2], map(float, champs[11::2])))
        assert sum(p for _n, p in paires) == pytest.approx(1.0, abs=1e-9)
        # au prorata des aires : les faces nettes de leurs baies, et les baies
        aires = {f.identifier: f.area - sum(b.area for b in f.apertures) for f in piece.faces}
        aires.update({b.identifier: b.area for f in piece.faces for b in f.apertures})
        total = sum(aires.values())
        # les sommets du fichier sont au millimètre : les aires relues ne valent celles du modèle qu'à 1e-4 près
        assert dict(paires) == pytest.approx({n: a / total for n, a in aires.items()}, abs=5e-5)
        liste = next(c for c in objets if c[0] == "ZoneHVAC:EquipmentList" and c[1] == f"{piece.identifier} Equipment")
        # le radiateur passe le premier en chauffage, le système idéal le premier en froid
        assert liste[3:7] == ["ZoneHVAC:Baseboard:RadiantConvective:Electric", champs[1], "2", "1"]
        assert liste[9:13] == ["ZoneHVAC:IdealLoadsAirSystem", f"{piece.identifier} Ideal Loads Air System", "1", "2"]
        thermostat = next(c for c in objets if c[0] == "ZoneControl:Thermostat" and c[2] == piece.identifier)
        assert thermostat[1] == f"{piece.identifier} Thermostat"     # le nom que vise la consigne ressentie
        ideal = next(c for c in objets if c[0] == "ZoneHVAC:IdealLoadsAirSystem" and c[1].startswith(piece.identifier))
        assert (ideal[25], float(ideal[26])) == (("Sensible", 0.73) if double_flux else ("None", 0.0))
    assert f"Output:Variable,*,{emetteur.SORTIE},Hourly;" in retouche


def test_les_sorties_lues_comptent_le_radiateur():
    from rayflect import bilan, sondes

    assert emetteur.SORTIE in etude.CHAUFFAGES and etude.CHAUFFAGE in etude.CHAUFFAGES
    assert set(sondes.CHAUFFAGES) == set(etude.CHAUFFAGES)
    assert bilan.RADIATEUR == emetteur.SORTIE
    assert emetteur.SORTIE not in bilan.texte_des_sorties()
    assert emetteur.SORTIE in bilan.texte_des_sorties(avec_radiateur=True)

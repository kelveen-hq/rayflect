"""Les fenêtres d'une étude climatisée : fermées tant qu'il fait plus chaud dehors que la consigne de froid. Sans calcul.

La règle passe par un seul champ d'EnergyPlus, « Maximum Outdoor Temperature Schedule Name », qui reçoit le planning
de la consigne de froid de la pièce (rayflect.aeration, SOUS CLIMATISATION). Elle vaut pour les fenêtres de l'étude,
l'ouverture de nuit, les ouvrants d'un scénario et les 3 points de la fourchette des occupants. Sans climatisation,
rien ne change : l'empreinte des fichiers d'entrée de 120 scénarios non climatisés est restée la même (relevé du
09/12/2026). EnergyPlus la joue : tests/test_fenetres_sous_climatisation_energyplus.py.
"""

import dataclasses
import sys
from pathlib import Path

import pytest

pytest.importorskip("honeybee_energy")
from honeybee.model import Model  # noqa: E402
from honeybee.room import Room  # noqa: E402

from rayflect import aeration, etude, hypotheses as hyp  # noqa: E402

PLANNING_MAX_DEHORS = 17            # le rang du champ « Maximum Outdoor Temperature Schedule Name »


def _ouvrants(texte: str):
    """Les champs de chaque ouvrant écrit, dans l'ordre du dictionnaire d'EnergyPlus."""
    return [[ligne.split("!-")[0].strip(" ,;") for ligne in bloc.strip().splitlines()]
            for bloc in texte.split("ZoneVentilation:WindandStackOpenArea,\n")[1:]]


def _plateau(choix):
    piece = Room.from_box("plateau", 8, 6, 3)
    piece.faces[1].apertures_by_ratio(0.4)          # nord
    piece.faces[3].apertures_by_ratio(0.4)          # sud
    modele = Model("essai", rooms=[piece])
    hyp.appliquer(modele, choix)
    return modele


@pytest.mark.parametrize("fiche", [aeration.Ouvrants(), aeration.Ouvrants(heures=(22, 6), traversant=True),
                                   aeration.Ouvrants(heures=(18, 8), loi="haldi_robinson_2009")])
def test_la_consigne_de_froid_borne_l_air_du_dehors(tmp_path, fiche):
    choix = hyp.Hypotheses("bureau", climatisation=True)
    meteo = [20.0] * 8760
    ouvert, dit_ouvert = aeration.poser(_plateau(choix), fiche, choix.l_usage(), None, tmp_path, meteo)
    modele = _plateau(choix)
    ferme, dit_ferme = aeration.poser(modele, fiche, choix.l_usage(), None, tmp_path, meteo,
                                      fermer_sous_climatisation=True)
    froid = modele.rooms[0].properties.energy.setpoint.cooling_schedule
    assert froid.identifier == "froid" and froid.values()[12] == 26.0
    ouvrants = _ouvrants(ferme)
    assert ouvrants and {o[PLANNING_MAX_DEHORS] for o in ouvrants} == {froid.identifier}
    assert {o[PLANNING_MAX_DEHORS] for o in _ouvrants(ouvert)} == {""}
    # Rien d'autre ne change : les seuils de la RE2020 (ou la loi), le planning, les aires.
    assert ferme.replace(f"  {froid.identifier},  !- Maximum Outdoor", "  ,  !- Maximum Outdoor") == ouvert
    assert aeration.DIT_SOUS_CLIMATISATION in dit_ferme and aeration.DIT_SOUS_CLIMATISATION not in dit_ouvert


def test_hors_occupation_la_borne_suit_la_consigne_reduite():
    """Avec `froid_reduit_c`, la consigne monte à 30 °C hors occupation : les fenêtres s'ouvrent jusque-là."""
    choix = hyp.Hypotheses("bureau", climatisation=True, reglages_d_usage=(("froid_reduit_c", "re2020"),))
    modele = _plateau(choix)
    texte, _dit = aeration.poser(modele, aeration.Ouvrants(heures=(0, 24)), choix.l_usage(),
                                 fermer_sous_climatisation=True)
    froid = modele.rooms[0].properties.energy.setpoint.cooling_schedule
    assert {o[PLANNING_MAX_DEHORS] for o in _ouvrants(texte)} == {froid.identifier}
    mardi = froid.values()[24 * 7 + 3 * 24:24 * 7 + 4 * 24]        # un jour ouvré
    assert mardi[12] == 26.0 and mardi[2] == 30.0
    assert f"{froid.identifier}," in modele.to.idf(modele)          # le planning est bien écrit dans le fichier


def test_la_cle_qui_rend_l_ancienne_regle_demande_la_climatisation(tmp_path):
    batiment = ('[batiment]\nlongueur_m = 10.0\nlargeur_m = 8.0\nniveaux = 1\nhauteur_d_etage_m = 3.0\n'
                'vitrage_m2 = { S = 6.0 }\n')
    fichier = tmp_path / "etude.toml"
    fichier.write_text("climatisation = true\n" + batiment, encoding="utf-8")
    assert etude.lire(fichier).fenetres_ouvertes_sous_climatisation is False
    fichier.write_text("climatisation = true\nfenetres_ouvertes_sous_climatisation = true\n" + batiment,
                       encoding="utf-8")
    assert etude.lire(fichier).fenetres_ouvertes_sous_climatisation is True
    fichier.write_text("fenetres_ouvertes_sous_climatisation = true\n" + batiment, encoding="utf-8")
    with pytest.raises(etude.EtudeInvalide, match="sans climatisation, il ne change rien"):
        etude.lire(fichier)
    fichier.write_text('climatisation = true\nfenetres_ouvertes_sous_climatisation = "true"\n' + batiment,
                       encoding="utf-8")
    with pytest.raises(etude.EtudeInvalide, match="il faut true ou false"):
        etude.lire(fichier)


def test_le_compte_rendu_dit_la_regle_une_fois_pour_l_etude():
    sans = etude.Etude(maquette=Path("a.ifc"))
    avec = dataclasses.replace(sans, climatisation=True)
    ancienne = dataclasses.replace(avec, fenetres_ouvertes_sous_climatisation=True)
    assert etude._dit_des_fenetres(sans) == []
    assert etude._dit_des_fenetres(avec) == [aeration.DIT_SOUS_CLIMATISATION]
    assert "fenetres_ouvertes_sous_climatisation = true" in etude._dit_des_fenetres(ancienne)[0]


# --- Les 4 chemins d'une étude : fenêtres de l'étude, de nuit, d'un scénario, fourchette des occupants ----------

ETUDE = '''usage = "bureau"
fenetres = "{fenetres}"
ombres_tous_les_n_jours = 30
{climatisation}
[lieu]
meteo = '{meteo}'
[batiment]
longueur_m = 10.0
largeur_m = 8.0
niveaux = 1
hauteur_d_etage_m = 3.0
vitrage_m2 = {{ S = 8.0, N = 4.0 }}
[[scenario]]
nom = "tel quel"
[[scenario]]
nom = "ouvert la nuit"
[[scenario.element]]
type = "ouvrants"
heures = [18, 8]
aussi_en_occupation = true
'''


@pytest.fixture(scope="module")
def denver():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "verification"))
    import reference

    try:
        return reference.meteo_de_denver()
    except reference.ReferenceIndisponible as erreur:
        pytest.skip(f"météo de référence indisponible : {erreur}")


def _bornes(dossier, denver, fenetres, climatisation, point=None):
    """La borne du dehors de chaque ouvrant écrit, scénario par scénario."""
    fichier = dossier / f"{fenetres}_{len(climatisation)}_{point}.toml"
    fichier.write_text(ETUDE.format(fenetres=fenetres, climatisation=climatisation, meteo=denver), encoding="utf-8")
    lue = etude.lire(fichier)
    if point is not None:
        lue = dataclasses.replace(lue, point_des_occupants=point)
    cadre = etude._cadrer(lue, dossier / fichier.stem, lambda _texte: None)
    contexte = {"epw": cadre.epw, "usage": lue.usage, "chemin_epw": cadre.chemin_epw, "dire": lambda _texte: None,
                "horloge": cadre.horloge}
    bornes = {}
    for scenario in lue.scenarios:
        pret = etude._ecrire(cadre, scenario, contexte)
        idf = (pret.dossier / "in.idf").read_text(encoding="utf-8")
        bornes[scenario.nom] = {o[PLANNING_MAX_DEHORS] for o in _ouvrants(idf)}
    return bornes


@pytest.mark.parametrize("fenetres, point", [("ouvrables", None), ("nuit", None), ("ouvrables", "jamais"),
                                             ("ouvrables", "mesure"), ("ouvrables", "toujours")])
def test_les_4_chemins_d_une_etude_climatisee(tmp_path, denver, fenetres, point):
    clim = _bornes(tmp_path, denver, fenetres, "climatisation = true", point)
    assert clim == {"tel quel": {"froid"}, "ouvert la nuit": {"froid"}}
    ancienne = _bornes(tmp_path, denver, fenetres,
                       "climatisation = true\nfenetres_ouvertes_sous_climatisation = true", point)
    assert ancienne == {"tel quel": {""}, "ouvert la nuit": {""}}
    assert _bornes(tmp_path, denver, fenetres, "", point) == {"tel quel": {""}, "ouvert la nuit": {""}}

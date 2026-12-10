"""La lumière du jour d'une pièce à volets ou à store vertical, jouée par EnergyPlus (ticket 5).

Une pièce de bureau de 6 × 5 m, une baie au sud, à Denver (la météo de la norme ANSI/ASHRAE 140). Le critère :
  - aux heures où le volet est ouvert, la même lumière qu'une baie nue ; aux heures fermées, 0 derrière un volet
    plein, la transmission de la toile derrière un store ;
  - EnergyPlus calcule ses coefficients de lumière du jour baies ouvertes (rayflect.fermetures) : son éclairement
    brut est celui de la baie nue à toute heure, et la part de chaque baie s'y additionne ;
  - le chauffage et le soleil qui entre ne bougent pas (au kWh près) de ce qu'ils étaient avant : mesuré une fois,
    voir le CHANGELOG ; ici, le chauffage des volets fermés la nuit reste sous celui de la baie nue.
Sauté sans EnergyPlus ou sans la météo de référence.
"""

import sys
from pathlib import Path

import pytest

pytest.importorskip("honeybee_energy")
from honeybee_energy.config import folders  # noqa: E402

if not folders.energyplus_exe:
    pytest.skip("EnergyPlus n'est pas installé", allow_module_level=True)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "verification"))
import reference  # noqa: E402

try:
    DENVER = reference.meteo_de_denver()
except reference.ReferenceIndisponible as erreur:
    pytest.skip(f"météo de référence indisponible : {erreur}", allow_module_level=True)

from ladybug.sql import SQLiteResult  # noqa: E402

from rayflect import etude, fermetures, hypotheses, lumiere, puissance  # noqa: E402
from rayflect import horloge as horloges  # noqa: E402

ETUDE = '''ponts_thermiques = false
usage = "bureau"
ombres_tous_les_n_jours = 30
calculs_en_meme_temps = 1
[lieu]
meteo = '{meteo}'
[batiment]
longueur_m = 6.0
largeur_m = 5.0
niveaux = 1
hauteur_d_etage_m = 3.0
vitrage_m2 = {{ S = 4.0 }}
[[scenario]]
nom = "nue"
[[scenario]]
nom = "volets la nuit"
[[scenario.element]]
type = "fermeture"
fermeture = "volet_roulant_pvc"
[[scenario]]
nom = "volets le jour en ete"
[[scenario.element]]
type = "fermeture"
fermeture = "volet_roulant_pvc"
la_nuit = false
le_jour = "toujours"
mois = [6, 8]
[[scenario]]
nom = "store vertical"
[[scenario.element]]
type = "store_toile"
pose = "vertical"
deploiement = "saison"
orientations = ["S"]
'''
AVEC_DES_ETATS = ("volets la nuit", "volets le jour en ete", "store vertical")


@pytest.fixture(scope="module")
def calcul(tmp_path_factory):
    dossier = tmp_path_factory.mktemp("lumiere")
    fichier = dossier / "etude.toml"
    fichier.write_text(ETUDE.format(meteo=DENVER), encoding="utf-8")
    sortie = dossier / "s"
    return etude.calculer(etude.lire(fichier), sortie, dire=lambda _texte: None), sortie


def _annee(sortie, nom):
    return puissance.Annee(SQLiteResult(str(sortie / nom.replace(" ", "_") / "eplusout.sql")))


def _serie(annee, sortie_):
    series = annee.data_collections_by_output_name(sortie_)
    return {str(s.header.metadata.get("Zone")).upper(): list(s.values) for s in series}


def _occupe():
    # Hors de France, sans fuseau donné : l'heure normale de la météo, ni heure d'été ni jours fériés.
    return horloges.occupees(hypotheses.USAGES["bureau"], horloges.Horloge())


def test_energyplus_calcule_la_lumiere_baies_ouvertes(calcul):
    _bilan, sortie = calcul
    nue = _annee(sortie, "nue")
    for nom in AVEC_DES_ETATS:
        annee = _annee(sortie, nom)
        for point, par_baie in ((lumiere.ECLAIREMENT, fermetures.ECLAIREMENTS_PAR_BAIE[0]),
                                (lumiere.ECLAIREMENT_DU_BORD, fermetures.ECLAIREMENTS_PAR_BAIE[1])):
            ouvert, brut = _serie(nue, point), _serie(annee, point)
            assert brut.keys() == ouvert.keys()
            for piece in brut:
                ecarts = [abs(a - b) for a, b in zip(brut[piece], ouvert[piece])]
                assert max(ecarts) < 0.5, f"{nom}, {point} : la lumière brute n'est pas celle des baies ouvertes"
            baies = _serie(annee, par_baie)
            assert baies, f"{nom} : pas de sortie par baie"
            somme = [sum(v) for v in zip(*baies.values())]
            total = next(iter(brut.values()))
            assert max(abs(a - b) - 0.01 * b for a, b in zip(somme, total)) < 1.0


def test_volets_fermes_la_nuit_la_meme_lumiere_qu_une_baie_nue(calcul):
    bilan, _sortie = calcul
    for piece, par_scenario in bilan["lumiere"].items():
        print(f"\n{piece} : nue {par_scenario['nue']}\n  volets la nuit {par_scenario['volets la nuit']}")
        # Fermés de 21 h à 7 h, jamais aux heures de bureau : la lumière est celle de la baie nue, au chiffre près.
        assert par_scenario["volets la nuit"] == par_scenario["nue"]
        # Avant le ticket 5, 0 % des heures à 300 lux : les coefficients étaient calculés une nuit, volets fermés.
        assert par_scenario["volets la nuit"]["autonomie_300_lux"] > 0.5


def _attendue(sortie, fermee, transmission):
    """L'autonomie et l'excès attendus : la lumière de la baie nue, multipliée par la transmission aux heures fermées."""
    occupe = _occupe()
    nue = _annee(sortie, "nue")
    centre = next(iter(_serie(nue, lumiere.ECLAIREMENT).values()))
    bord = next(iter(_serie(nue, lumiere.ECLAIREMENT_DU_BORD).values()))
    centre = [e * (transmission if f else 1.0) for e, f in zip(centre, fermee)]
    bord = [e * (transmission if f else 1.0) for e, f in zip(bord, fermee)]
    return (round(lumiere.autonomie(centre, occupe), 3), round(lumiere.autonomie(bord, occupe), 3),
            round(lumiere.part_au_dessus(bord, occupe, lumiere.EXCES_LUX), 3))


@pytest.mark.parametrize("nom, transmission", [("volets le jour en ete", 0.0), ("store vertical", 0.10)])
def test_aux_heures_fermees_la_lumiere_attendue(calcul, nom, transmission):
    bilan, sortie = calcul
    assert sum(_occupe()) == bilan["heures_d_occupation"]
    if nom == "store vertical":
        fermee = fermetures.deployee(fermetures.StoreToile(pose="vertical", deploiement="saison"), horloges.Horloge())
    else:
        fermee = fermetures.etats(fermetures.Fermeture("volet_roulant_pvc", la_nuit=False, le_jour="toujours",
                                                       mois=(6, 8)), horloges.Horloge())
    attendue = _attendue(sortie, fermee, transmission)
    for piece, par_scenario in bilan["lumiere"].items():
        lu = par_scenario[nom]
        print(f"\n{nom} : autonomie au centre {lu['autonomie_300_lux']}, au bord {lu['bord_autonomie_300_lux']}, "
              f"plus de 3000 lux au bord {lu['bord_plus_de_3000_lux']} ; attendus {attendue} ; "
              f"nue {par_scenario['nue']['autonomie_300_lux']}")
        assert (lu["autonomie_300_lux"], lu["bord_autonomie_300_lux"], lu["bord_plus_de_3000_lux"]) == attendue
        assert lu["autonomie_300_lux"] < par_scenario["nue"]["autonomie_300_lux"]


def test_le_compte_rendu_ne_dit_plus_la_lumiere_fausse(calcul):
    bilan, _sortie = calcul
    texte = etude.presenter(bilan)
    assert "lumière du jour fausse" not in texte
    # Les volets la nuit isolent : le chauffage baisse (le montage thermique n'a pas changé).
    assert bilan["chauffage_kwh"]["volets la nuit"] < bilan["chauffage_kwh"]["nue"]

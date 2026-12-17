"""Le ventilateur de plafond joué par EnergyPlus, dans une étude entière : un bureau non climatisé à Denver.

Ce qui est vérifié : la chaleur du moteur entre dans la pièce (la température opérative ne baisse pas, les
degrés-heures `dh` ne baissent pas), il ne tourne qu'aux heures d'occupation où la pièce atteint sa température de
marche, son électricité entre dans la dépense, les degrés-heures avec l'air en mouvement sont rendus à côté et plus
bas, et le prix maximal n'en fait pas une économie. Sauté sans EnergyPlus ou sans la météo de référence.
"""

import csv
import json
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

from rayflect import etude  # noqa: E402

ETUDE = '''usage = "bureau"
fenetres = "fermees"
ombres_tous_les_n_jours = 30
calculs_en_meme_temps = 1
[lieu]
meteo = '{meteo}'
[energie]
chauffage = "gaz"
prix_chauffage_eur_kwh = 0.1
prix_electricite_eur_kwh = 0.2
retour_vise_ans = 20
[batiment]
longueur_m = 10.0
largeur_m = 6.0
niveaux = 1
hauteur_d_etage_m = 3.0
vitrage_m2 = {{ S = 12.0, O = 6.0 }}
[[scenario]]
nom = "tel quel"
[[scenario]]
nom = "ventilateurs"
[[scenario.element]]
type = "ventilateur_de_plafond"
puissance_w = 40
vitesse_d_air_m_s = 0.9
'''
PIECES = 60.0           # m², 4 appareils à 1 par 15 m²


@pytest.fixture(scope="module")
def bilan(tmp_path_factory):
    dossier = tmp_path_factory.mktemp("vent")
    fichier = dossier / "etude.toml"
    fichier.write_text(ETUDE.format(meteo=DENVER), encoding="utf-8")
    rendu = etude.calculer(etude.lire(fichier), dossier / "s", dire=lambda _texte: None)
    return rendu, dossier / "s"


def _operative(sortie: Path, fichier: str):
    with open(sortie / fichier, encoding="utf-8") as flux:
        lignes = list(csv.DictReader(flux))
    colonne = next(c for c in lignes[0] if c.startswith("ressentie_c"))
    return [float(ligne[colonne]) for ligne in lignes]


def test_sa_chaleur_entre_dans_la_piece_et_ne_la_refroidit_pas(bilan):
    rendu, sortie = bilan
    sans = _operative(sortie, rendu["temperatures_horaires"]["tel quel"])
    avec = _operative(sortie, rendu["temperatures_horaires"]["ventilateurs"])
    assert sum(avec) > sum(sans)
    assert min(a - b for a, b in zip(avec, sans)) > -0.05
    pieces = rendu["confort_d_ete"]["pieces"]
    for ligne in pieces.values():
        assert ligne["ventilateurs"]["dh"] >= ligne["tel quel"]["dh"]


def test_les_degres_heures_avec_l_air_en_mouvement_sont_rendus_a_cote(bilan):
    rendu, _ = bilan
    for ligne in rendu["confort_d_ete"]["pieces"].values():
        assert "air_en_mouvement" not in ligne["tel quel"]
        ventile = ligne["ventilateurs"]
        assert ventile["dh"] > 0
        assert ventile["air_en_mouvement"]["dh"] < ventile["dh"]
        assert ventile["air_en_mouvement"]["heures_plus_2"] <= ventile["heures_plus_2"]


def test_il_ne_tourne_qu_aux_heures_d_occupation_chaudes_et_son_electricite_est_comptee(bilan):
    rendu, _ = bilan
    un = rendu["ventilateur_de_plafond"]["ventilateurs"]
    assert un["nombre"] == 4 and un["relevement_k"] == 1.8 and un["part_couverte"] == 1.0
    assert 0 < un["heures_de_marche"] < rendu["heures_d_occupation"]
    assert un["electricite_kwh"] == pytest.approx(un["heures_de_marche"] * 4 * 40 / 1000.0, abs=2)
    assert un["euros"] == round(un["electricite_kwh"] * 0.2)
    energie = rendu["energie"]
    assert energie["ventilateurs"]["ventilateur_de_plafond_kwh"] == un["electricite_kwh"]
    assert "ventilateur_de_plafond_kwh" not in energie["tel quel"]


def test_le_prix_maximal_n_en_fait_pas_une_economie(bilan):
    rendu, _ = bilan
    ligne = rendu["prix_maximal"]["scenarios"]["ventilateurs"]
    assert ligne["gain_net_eur_an"] < 0 and ligne["prix_maximal_eur"] is None
    un = rendu["ventilateur_de_plafond"]["ventilateurs"]
    assert ligne["depense_evitee_eur_an"] == pytest.approx(-un["euros"], abs=3)


def test_le_compte_rendu_le_dit_sans_promettre_une_piece_plus_fraiche(bilan):
    rendu, sortie = bilan
    texte = etude.presenter(rendu)
    assert "Avec l'air en mouvement des ventilateurs de plafond" in texte
    assert "la température des pièces ne baisse pas" in texte and "ne refroidit pas l'air" in texte
    json.loads((sortie / "resultats.json").read_text(encoding="utf-8"))

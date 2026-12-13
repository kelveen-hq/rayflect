"""La consigne de chauffage et l'albédo du sol lus heure par heure dans un fichier, joués par EnergyPlus (ticket 24).

Un logement d'un niveau à Denver (la météo de la norme ANSI/ASHRAE 140), 20 × 10 m, à l'heure normale. Ce que
l'essai tient :
  - une consigne de 19 °C écrite en série rend le chauffage de la consigne de 19 °C de l'usage, à 1 % près ;
  - un réduit de nuit (16 °C de 22 h à 6 h) écrit en série rend le chauffage du réduit natif (`chauffage_reduit_c`),
    à 1 % près : la série est lue à la bonne heure ;
  - un albédo de 0,5 en série rend le chauffage d'un `albedo_du_sol` de 0,5, à 1 % près : la série remplace bien la
    valeur de Site:GroundReflectance pour les parois ; à 0,9, le sol renvoie plus de soleil, le chauffage baisse.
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

from rayflect import etude  # noqa: E402

ETUDE = '''usage = "logement"
periode = "1975_1988"
fenetres = "fermees"
ombres_tous_les_n_jours = 30
calculs_en_meme_temps = 1
[lieu]
meteo = '{meteo}'
fuseau = "America/Denver"
heure_des_horaires = "normale"
{lieu}
[batiment]
longueur_m = 20.0
largeur_m = 10.0
niveaux = 1
hauteur_d_etage_m = 3.0
vitrage_m2 = {{ S = 12.0, N = 8.0 }}
{usage}
[[scenario]]
nom = "natif"
{serie}'''
CONSIGNE = '[[scenario.element]]\ntype = "consigne_horaire"\nfichier = "{f}"\ncolonne = "valeur"\n'
ETUDES = {
    "constante": dict(lieu="", usage="", element=CONSIGNE.format(f="c19.csv")),
    "reduit": dict(lieu="", usage="[usage_regle]\nheures = [6, 22]\nchauffage_reduit_c = 16",
                   element=CONSIGNE.format(f="reduit.csv")),
    "albedo_constant": dict(lieu="albedo_du_sol = 0.5", usage="", element=""),
    "albedo_serie": dict(lieu='albedo_du_sol_horaire = { fichier = "a05.csv", colonne = "valeur" }', usage="",
                         element=""),
    "albedo_neige": dict(lieu='albedo_du_sol_horaire = { fichier = "a09.csv", colonne = "valeur" }', usage="",
                         element=""),
}
SERIES = {
    "c19.csv": lambda k: 19,
    "reduit.csv": lambda k: 19 if 6 <= k % 24 < 22 else 16,        # la ligne k + 1 : l'heure de k à k + 1 h
    "a05.csv": lambda k: 0.5,
    "a09.csv": lambda k: 0.9,
}


@pytest.fixture(scope="module")
def calculs(tmp_path_factory):
    dossier = tmp_path_factory.mktemp("series")
    for nom, valeur in SERIES.items():
        (dossier / nom).write_text("valeur\n" + "\n".join(f"{valeur(k):g}" for k in range(8760)) + "\n",
                                   encoding="utf-8")
    rendus = {}
    for nom, morceaux in ETUDES.items():
        fichier = dossier / f"{nom}.toml"
        morceaux = dict(morceaux)
        element = morceaux.pop("element")
        serie = f'[[scenario]]\nnom = "serie"\n{element}' if element else ""
        fichier.write_text(ETUDE.format(meteo=DENVER, serie=serie, **morceaux), encoding="utf-8")
        rendus[nom] = etude.calculer(etude.lire(fichier), dossier / nom, dire=lambda _texte: None)
        rendus[nom]["dossier"] = dossier / nom
    return rendus


def _chauffage(rendu, scenario="natif") -> float:
    return rendu["chauffage_kwh"][scenario]


def test_une_consigne_constante_en_serie_rend_le_chauffage_de_la_consigne_de_l_usage(calculs):
    natif, serie = _chauffage(calculs["constante"]), _chauffage(calculs["constante"], "serie")
    assert natif > 1000 and serie == pytest.approx(natif, rel=0.01)
    idf = (calculs["constante"]["dossier"] / "serie" / "in.idf").read_text(encoding="utf-8")
    assert "consigne_horaire_1, Temperature, consigne_horaire_1.csv, 1, 1, 8760, Comma, No, 60, No;" in idf


def test_un_reduit_de_nuit_en_serie_rend_le_chauffage_du_reduit_natif(calculs):
    natif, serie = _chauffage(calculs["reduit"]), _chauffage(calculs["reduit"], "serie")
    assert natif < _chauffage(calculs["constante"]) * 0.95                    # le réduit pèse bien
    assert serie == pytest.approx(natif, rel=0.01)


def test_un_albedo_en_serie_rend_le_chauffage_du_meme_albedo_constant(calculs):
    constant, serie = _chauffage(calculs["albedo_constant"]), _chauffage(calculs["albedo_serie"])
    assert serie == pytest.approx(constant, rel=0.01)
    assert _chauffage(calculs["albedo_neige"]) < serie * 0.97                 # plus de soleil renvoyé, moins de chauffage
    assert any("albédo du sol heure par heure : de 0,50 à 0,50" in h for h in calculs["albedo_serie"]["hypotheses"])

"""Un local à température donnée sous le plancher bas, joué par EnergyPlus (ticket 23 : cave, vide sanitaire, parking).

Un logement d'un niveau à Denver (la météo de la norme ANSI/ASHRAE 140), 20 × 10 m, plancher bas de U 0,5 W/m².K,
joué 3 fois sur une cave : sa température donnée mois par mois, la même lue heure par heure dans un fichier, et une
constante de 15 °C. Ce que l'essai tient :
  - le fichier horaire et les 12 mois disent la même chose, le calcul rend le même chauffage : le fichier est bien lu ;
  - entre la cave mensuelle et la constante, le plancher bas échange U × A × Σ (T mois − 15) × heures, à la main ;
  - le fichier d'EnergyPlus n'a plus la température du sol, et le compte rendu dit la cave.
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

from rayflect import bilan as bilan_de_chaleur, exterieur  # noqa: E402
from rayflect import etude  # noqa: E402

U_PLANCHER = 0.5
AIRE_M2 = 20.0 * 10.0
CAVE_C = [5.0, 5.0, 7.0, 9.0, 12.0, 15.0, 17.0, 17.0, 15.0, 12.0, 8.0, 6.0]   # de janvier à décembre
CONSTANTE_C = 15.0
ETUDE = '''usage = "logement"
periode = "1975_1988"
fenetres = "fermees"
ombres_tous_les_n_jours = 30
calculs_en_meme_temps = 1
[lieu]
meteo = '{meteo}'
fuseau = "America/Denver"
[parois]
u_plancher = {u}
[batiment]
longueur_m = 20.0
largeur_m = 10.0
niveaux = 1
hauteur_d_etage_m = 3.0
vitrage_m2 = {{ S = 12.0, N = 8.0 }}
{local}
[[scenario]]
nom = "tel quel"
'''
LOCAUX = {
    "mensuel": f'[local_sous_le_plancher]\nnom = "cave"\ntemperatures_c = {CAVE_C}\n',
    "horaire": '[local_sous_le_plancher]\nnom = "cave"\nfichier = "cave.csv"\ncolonne = "temperature_c"\n',
    "constant": f'[local_sous_le_plancher]\nnom = "cave"\ntemperature_c = {CONSTANTE_C}\n',
}


@pytest.fixture(scope="module")
def calculs(tmp_path_factory):
    dossier = tmp_path_factory.mktemp("local")
    heures = [t for t, jours in zip(CAVE_C, exterieur.JOURS_PAR_MOIS) for _ in range(24 * jours)]
    (dossier / "cave.csv").write_text("temperature_c\n" + "\n".join(f"{t:g}" for t in heures) + "\n", encoding="utf-8")
    rendus = {}
    for nom, local in LOCAUX.items():
        fichier = dossier / f"{nom}.toml"
        fichier.write_text(ETUDE.format(meteo=DENVER, u=U_PLANCHER, local=local), encoding="utf-8")
        rendus[nom] = etude.calculer(etude.lire(fichier), dossier / nom, dire=lambda _texte: None)
        rendus[nom]["dossier"] = dossier / nom
    return rendus


def _plancher_bas_kwh(rendu) -> float:
    lignes = rendu["bilan_de_chaleur"]["tel quel"]["postes"]
    return sum(ligne["kwh"] for ligne in lignes if ligne["poste"] == bilan_de_chaleur.PLANCHER_BAS)


def test_le_fichier_horaire_et_les_12_mois_rendent_le_meme_chauffage(calculs):
    mensuel, horaire = calculs["mensuel"]["chauffage_kwh"]["tel quel"], calculs["horaire"]["chauffage_kwh"]["tel quel"]
    print(f"\nchauffage : cave mois par mois {mensuel} kWh, la même heure par heure {horaire} kWh")
    assert horaire == pytest.approx(mensuel, rel=0.005)
    assert _plancher_bas_kwh(calculs["horaire"]) == pytest.approx(_plancher_bas_kwh(calculs["mensuel"]), rel=0.01)


def test_le_plancher_echange_u_a_delta_t_avec_la_cave(calculs):
    ecart = _plancher_bas_kwh(calculs["mensuel"]) - _plancher_bas_kwh(calculs["constant"])
    # Le plancher prend U × A × (T cave − T pièce) : entre 2 caves, la pièce s'efface, à l'inertie près sur l'année.
    a_la_main = U_PLANCHER * AIRE_M2 * sum((t - CONSTANTE_C) * 24 * j for t, j in zip(CAVE_C, exterieur.JOURS_PAR_MOIS))
    a_la_main /= 1000.0
    print(f"\nplancher bas : écart entre la cave mensuelle et la constante {ecart:.0f} kWh, à la main {a_la_main:.0f} kWh "
          f"(U = {U_PLANCHER}, A = {AIRE_M2:g} m²) ; rapport {ecart / a_la_main:.3f}")
    # L'échange intérieur d'EnergyPlus n'est pas tout à fait le Rsi de 0,13 que retire le U donné [D] : 15 %.
    assert ecart < 0 and 0.85 * a_la_main > ecart > 1.15 * a_la_main


def test_le_fichier_n_a_plus_le_sol_et_le_compte_rendu_dit_la_cave(calculs):
    rendu = calculs["horaire"]
    idf = (rendu["dossier"] / etude.nom_de_dossier("tel quel") / "in.idf").read_text(encoding="utf-8")
    assert "Site:GroundTemperature:BuildingSurface" not in idf and "local_sous_le_plancher.csv, 1, 1, 8760" in idf
    assert idf.count("OtherSideCoefficients") >= 2              # la limite du plancher et son objet
    dits = [d for d in rendu["hypotheses"] if d.startswith("sous le plancher bas : cave")]
    assert len(dits) == 1 and "cave.csv" in dits[0] and "0,04 m².K/W [D" in dits[0]
    assert not any(d.startswith("sol sous le plancher") for d in rendu["hypotheses"])

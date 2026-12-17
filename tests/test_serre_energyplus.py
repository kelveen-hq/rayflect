"""Une serre accolée dans une étude, jouée par EnergyPlus : les bornes, le bilan qui se referme, le cas 960.

La météo est celle de Denver (hiver froid et ensoleillé) : rien n'est demandé au réseau.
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

from rayflect import etude, serre as serres  # noqa: E402

ETUDE = '''usage = "logement"
ombres_tous_les_n_jours = 30
calculs_en_meme_temps = 1
fenetres = "fermees"
[lieu]
meteo = '{meteo}'
[batiment]
longueur_m = 20.0
largeur_m = 10.0
niveaux = 1
hauteur_d_etage_m = 3.0
vitrage_m2 = {{ S = 16.0, N = 10.0 }}
[[scenario]]
nom = "sans"
[[scenario]]
nom = "minimale"
[[scenario.element]]
type = "serre"
profondeur_m = 0.3
vitrage = "simple"
toit = "opaque"
[[scenario]]
nom = "serre"
[[scenario.element]]
type = "serre"
[[scenario]]
nom = "fuyante"
[[scenario.element]]
type = "serre"
infiltration_vol_h = 10.0
[[scenario]]
nom = "ouverte"
[[scenario.element]]
type = "serre"
ouverture_c = 26.0
[[scenario]]
nom = "prechauffage"
[[scenario.element]]
type = "serre"
echange = "prechauffage"
ouverture_c = 26.0
'''


@pytest.fixture(scope="module")
def bilan(tmp_path_factory):
    dossier = tmp_path_factory.mktemp("serre")
    fichier = dossier / "etude.toml"
    fichier.write_text(ETUDE.format(meteo=DENVER), encoding="utf-8")
    return etude.calculer(etude.lire(fichier), dossier / "sortie", dire=lambda _texte: None)


def _serre(bilan, nom):
    return bilan["extensions"][nom]["serre"][0]


def test_la_serre_baisse_le_chauffage_dans_les_sens_attendus(bilan):
    chauffage = bilan["chauffage_kwh"]
    assert chauffage["serre"] < 0.95 * chauffage["sans"]
    # Une lame de 30 cm sous verre simple et toit plein n'approche PAS le bâtiment nu : c'est une 2e peau fermée,
    # qui isole la façade (mesuré le 17/12/2026 : -15 % de chauffage, plus que la serre de 2 m, -13 %, qui perd
    # par son toit vitré). Elle reste du côté du gain.
    assert chauffage["minimale"] < chauffage["sans"]
    # Une serre qui fuit garde moins de chaleur ; l'air de la serre l'hiver est une borne haute du gain.
    assert chauffage["serre"] < chauffage["fuyante"] < chauffage["sans"]
    # Ouverte toute l'année au-dessus de 26 °C, la serre jette dehors une part du soleil d'hiver : plus de chauffage.
    assert chauffage["serre"] < chauffage["ouverte"] < chauffage["sans"]
    # L'air de la serre, l'hiver, est une borne haute du gain, à ouverture égale.
    assert chauffage["prechauffage"] < chauffage["ouverte"]
    assert _serre(bilan, "prechauffage")["bilan_saison_de_chauffe"]["recu_par_les_pieces_par_l_air_kwh"] > 0


def test_la_serre_ne_compte_ni_dans_les_m2_ni_dans_les_pieces(bilan):
    assert all("SERRE" not in cle.upper() for cle in bilan["heures_au_dessus_de_26"])
    assert all("SERRE" not in cle.upper() for cle in bilan["autonomie_300_lux"])
    t = _serre(bilan, "serre")["temperature"]
    assert t["max_c"] > 40.0 and t["moyenne_en_saison_de_chauffe_c"] > 5.0
    # Fermée, elle passe 40 °C : le compte rendu le dit et dit quoi ajouter.
    assert any("40 °C pendant" in ligne for ligne in serres._alertes(_serre(bilan, "serre")))


def test_les_heures_ouvertes_en_prechauffant_sont_comptees(bilan):
    # Denver, ciel clair l'hiver : la serre passe 26 °C bien des heures où la pièce est sous 22 °C (mesuré le
    # 17/12/2026 : 1 261 h, 8 002 kWh perdus dehors à ces heures). Le compte rendu le dit.
    ouverte = _serre(bilan, "prechauffage")["ouverte_en_prechauffant"]
    assert ouverte["heures"] > 0 and ouverte["perdu_dehors_kwh"] > 0
    assert any("pendant qu'elle préchauffe" in ligne for ligne in serres._alertes(_serre(bilan, "prechauffage")))
    assert "ouverte_en_prechauffant" not in _serre(bilan, "serre")


def test_le_bilan_de_la_serre_se_referme(bilan):
    for nom in ("minimale", "serre", "fuyante", "ouverte", "prechauffage"):
        for quand in ("bilan_annee", "bilan_saison_de_chauffe"):
            b = _serre(bilan, nom)[quand]
            assert b["soleil_entre_kwh"] > 0
            assert abs(b["ecart_kwh"]) < 0.08 * b["soleil_entre_kwh"], (nom, quand, b)
    hiver = _serre(bilan, "serre")["bilan_saison_de_chauffe"]
    assert hiver["cede_au_logement_par_les_parois_kwh"] > 0 and hiver["recu_par_les_pieces_par_les_parois_kwh"] > 0


@pytest.mark.lent
def test_le_cas_960_par_l_element(tmp_path):
    import bestest_serre

    # La serre écrite par l'élément rend le calcul du cas écrit à la main : celui d'EnergyPlus de référence, à 0,5 %
    # près (mesuré le 16/12/2026 : 0,00 %). La pointe de froid de référence dépasse la plage de la norme de 0,0001 kW.
    rendu = bestest_serre.calculer(tmp_path, par_l_element=True)
    for cle, (_mini, _maxi, eplus) in bestest_serre.REFERENCES.items():
        assert rendu[cle] == pytest.approx(eplus, rel=0.005), cle

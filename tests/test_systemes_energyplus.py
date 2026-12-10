"""Les systèmes joués sur un vrai calcul d'EnergyPlus (rayflect.systemes).

Un bâtiment de bureaux d'un niveau, décrit par ses chiffres, à Denver, climatisé :
  - une PAC air-eau sur plancher et un split : le résultat suit son format, l'énergie achetée est celle que rend le
    système, le COP et l'EER saisonniers sont dans des bornes physiques, et isoler les murs baisse la puissance de PAC
    requise ;
  - un coût donné au scénario isolé rend, face à la référence, la dépense évitée, le délai simple et la valeur
    actuelle nette (taux et dérive donnés), avec l'écart de puissance requise et le retour carbone à côté
    (rayflect.rentabilite) ;
  - LA NON-RÉGRESSION : la même étude avec l'ancienne clé `pac`, sans coût, ne porte ni clé `systemes` ni clé
    `rentabilite`, et convertit ses besoins au rendement fixe de rayflect.energie, comme avant.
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

from rayflect import energie, etude, resultats  # noqa: E402

ETUDE = '''usage = "bureau"
fenetres = "fermees"
climatisation = true
ombres_tous_les_n_jours = 30
calculs_en_meme_temps = 1
[lieu]
meteo = '{meteo}'
fuseau = "America/Denver"
[dimensionnement]
temperature_de_base_c = -15.0
[energie]
chauffage = "{chauffage}"
prix_electricite_eur_kwh = 0.2
{actualisation}
{installation}
[batiment]
longueur_m = 20.0
largeur_m = 10.0
niveaux = 1
hauteur_d_etage_m = 3.0
vitrage_m2 = {{ S = 12.0, N = 8.0 }}
[[scenario]]
nom = "sans"
{autres}
'''
ISOLE = '''[[scenario]]
nom = "murs isolés"
[scenario.parois]
isolation_des_murs = "exterieure"
isolant_des_murs_cm = 15
[scenario.cout]
investissement_eur = 9000
duree_de_vie_ans = 30
'''
INSTALLATION = '''[energie.installation]
emetteur = "plancher_chauffant"
climatiseur = "split"
'''


ACTUALISATION = "taux_d_actualisation = 0.04\nderive_du_prix_de_l_energie = 0.02"


def _ecrire(dossier: Path, chauffage: str, installation: str, autres: str, actualisation: str = "") -> Path:
    fichier = dossier / "etude.toml"
    fichier.write_text(ETUDE.format(meteo=DENVER, chauffage=chauffage, installation=installation, autres=autres,
                                    actualisation=actualisation), encoding="utf-8")
    return fichier


def _jouer(dossier: Path, chauffage: str, installation: str, autres: str, actualisation: str = ""):
    fichier = _ecrire(dossier, chauffage, installation, autres, actualisation)
    return etude.calculer(etude.lire(fichier), dossier / "s", dire=lambda _texte: None)


@pytest.fixture(scope="module")
def decrit(tmp_path_factory):
    return _jouer(tmp_path_factory.mktemp("sys"), "pac_air_eau", INSTALLATION, ISOLE, ACTUALISATION)


@pytest.fixture(scope="module")
def ancien(tmp_path_factory):
    return _jouer(tmp_path_factory.mktemp("pac"), "pac", "", "")


def test_le_systeme_decrit_suit_son_format_et_se_retrouve_dans_l_energie(decrit):
    assert resultats.erreurs(decrit) == []
    sys_ = decrit["systemes"]["scenarios"]
    for nom in ("sans", "murs isolés"):
        ch, clim = sys_[nom]["chauffage"], sys_[nom]["climatisation"]
        assert decrit["energie"][nom]["chauffage_kwh"] == ch["achete_kwh"]
        assert decrit["energie"][nom]["climatisation_kwh"] == clim["electricite_kwh"]
        assert ch["besoin_kwh"] == decrit["chauffage_kwh"][nom]
        assert 1.5 < ch["cop_saisonnier"] < 6.0
        assert 2.0 < clim["eer_saisonnier"] < 10.0
        assert ch["pointe_electrique_kw"] > 0 and sys_[nom]["emetteurs"]["par_piece"]
    assert sys_["sans"]["climatisation"]["eer_saisonnier"] == pytest.approx(0.95 * 6.7, abs=0.02)
    assert "Systèmes : ce que la machine consomme" in etude.presenter(decrit)


def test_isoler_baisse_la_puissance_de_pac_requise(decrit):
    sys_ = decrit["systemes"]["scenarios"]
    assert sys_["murs isolés"]["chauffage"]["puissance_requise_kw"] < sys_["sans"]["chauffage"]["puissance_requise_kw"]
    assert sys_["murs isolés"]["ecart_jour_de_base_kw"] < 0
    # la régression sur des machines certifiées, et à côté la convention de la Th-BCE, un majorant
    for nom in ("sans", "murs isolés"):
        ch = sys_[nom]["chauffage"]
        assert 0 < ch["puissance_requise_kw"] < ch["puissance_requise_par_convention_kw"]
    assert "par convention, faute d'essai" in etude.presenter(decrit)
    # la machine est celle de la référence, dimensionnée sur son jour de base : pas d'appoint ce jour-là
    assert sys_["murs isolés"]["chauffage"]["puissance_generateur_kw"] == sys_["sans"]["chauffage"]["puissance_generateur_kw"]


def test_le_retour_sur_investissement_sur_le_cout_donne(decrit):
    retour = decrit["rentabilite"]["scenarios"]["murs isolés"]
    euros = decrit["energie"]
    assert retour["depense_evitee_eur_an"] == euros["sans"]["euros"] - euros["murs isolés"]["euros"] > 0
    assert retour["retour_simple_ans"] == round(9000 / retour["gain_net_eur_an"], 1)
    attendu = -9000 + sum(retour["depense_evitee_eur_an"] * 1.02 ** (t - 1) / 1.04 ** t for t in range(1, 31))
    assert retour["valeur_actuelle_nette_eur"] == pytest.approx(attendu, abs=40)   # la dépense évitée est arrondie
    assert retour["ecart_puissance_requise_kw"] < 0
    assert retour["retour_carbone_ans"] == decrit["carbone"]["murs isolés"].get("retour_ans")
    texte = etude.presenter(decrit)
    assert "Retour sur investissement" in texte and "retour carbone, ans" in texte


def test_une_cle_inconnue_du_cout_est_refusee(tmp_path):
    autres = ISOLE.replace("duree_de_vie_ans = 30", "duree_de_vie_ans = 30\nprix_de_la_pac = 3")
    with pytest.raises(etude.EtudeInvalide, match="clés inconnues : prix_de_la_pac"):
        etude.lire(_ecrire(tmp_path, "pac_air_eau", INSTALLATION, autres))


def test_l_ancienne_cle_rend_les_memes_chiffres_qu_avant(ancien):
    assert "systemes" not in ancien and "rentabilite" not in ancien
    rendement = energie.SYSTEMES_DE_CHAUFFAGE["pac"][1]
    assert ancien["energie"]["sans"]["chauffage_kwh"] == round(ancien["chauffage_kwh"]["sans"] / rendement)
    assert ancien["energie"]["sans"]["climatisation_kwh"] == round(
        ancien["froid_avec_vapeur_kwh"]["sans"] / energie.RENDEMENT_CLIMATISATION)

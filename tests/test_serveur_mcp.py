"""Le serveur MCP (ticket 12) : ses garde-fous, ses outils, et le protocole joué de bout en bout par le client du SDK.

Le calcul est remplacé par un faux, sauf dans le dernier essai, qui joue EnergyPlus sur la météo de Denver (les cas
de la norme ANSI/ASHRAE 140), sauté comme les autres essais EnergyPlus quand il n'est pas installé. Aucun essai ne
sort sur le réseau.
"""

import asyncio
import json
import os
import shutil
import sys
import threading
import time
from pathlib import Path

import pytest

pytest.importorskip("mcp")
from mcp import Client  # noqa: E402

from rayflect import etude, serveur_mcp  # noqa: E402
from rayflect.serveur_mcp import Atelier, Refus  # noqa: E402
from test_resultats import bilan_minimal  # noqa: E402

ETUDE = '''usage = "bureau"
[lieu]
latitude = 44.841
longitude = -0.570
[batiment]
longueur_m = 20.0
largeur_m = 10.0
niveaux = 1
hauteur_d_etage_m = 3.0
vitrage_m2 = { S = 24.0, N = 8.0 }
[[scenario]]
nom = "sans"
'''


def _attendre(atelier: Atelier, identifiant: str, delai_s: float = 30.0) -> None:
    fin = time.time() + delai_s
    while atelier._calculs[identifiant].en_cours:
        assert time.time() < fin, "le calcul ne finit pas"
        time.sleep(0.02)


def _bilan_a_demander(*_args) -> str:
    bilan = bilan_minimal()
    bilan["a_demander"] = ["la période de construction : supposée 1975-1988"]
    return etude.presenter(bilan)


# ── Les garde-fous ─────────────────────────────────────────────────────────────

def test_un_chemin_qui_sort_du_dossier_est_refuse_par_dot_dot_ou_absolu(tmp_path):
    dossier = tmp_path / "travail"
    dossier.mkdir()
    atelier = Atelier(dossier)
    for nom in ("../dehors.toml", "sous/../../dehors.toml", str(tmp_path / "dehors.toml"), "/dehors.toml"):
        with pytest.raises(Refus, match="sort du dossier|chemin absolu"):
            atelier.ecrire_etude(nom, ETUDE)
    assert not (tmp_path / "dehors.toml").exists()
    assert atelier.ecrire_etude("sous/../dedans.toml", ETUDE).startswith("étude écrite dans dedans.toml")


def test_un_lien_qui_sort_du_dossier_est_refuse(tmp_path):
    dossier, dehors = tmp_path / "travail", tmp_path / "dehors"
    dossier.mkdir()
    dehors.mkdir()
    (dehors / "emprise.geojson").write_text("{}", encoding="utf-8")
    lien = dossier / "lien"
    try:
        os.symlink(dehors, lien, target_is_directory=True)
    except (OSError, NotImplementedError):
        if sys.platform != "win32":
            pytest.skip("lien symbolique impossible sur ce poste")
        import _winapi                  # une jonction, sans droit d'administrateur ; vers un dossier d'essai vide

        _winapi.CreateJunction(str(dehors), str(lien))
    try:
        atelier = Atelier(dossier)
        with pytest.raises(Refus, match="sort du dossier"):
            atelier.releve(["lien/emprise.geojson"])
        with pytest.raises(Refus, match="sort du dossier"):
            atelier.ecrire_etude("lien/etude.toml", ETUDE)
        assert not (dehors / "etude.toml").exists()
    finally:
        os.rmdir(lien) if lien.is_dir() and not lien.is_symlink() else lien.unlink()
    assert (dehors / "emprise.geojson").exists()


def test_une_etude_qui_designe_un_fichier_hors_du_dossier_est_refusee(tmp_path):
    atelier = Atelier(tmp_path)
    with pytest.raises(Refus, match="maquette .* sort du dossier"):
        atelier.ecrire_etude("etude.toml", 'maquette = "../batiment.ifc"\n')
    with pytest.raises(Refus, match="meteo .* sort du dossier"):
        atelier.ecrire_etude("etude.toml", ETUDE.replace("[lieu]\n", f"[lieu]\nmeteo = '{tmp_path.parent / 'm.epw'}'\n"))
    assert not (tmp_path / "etude.toml").exists()


def test_un_fichier_existant_n_est_jamais_remplace(tmp_path):
    atelier = Atelier(tmp_path)
    atelier.ecrire_etude("etude.toml", ETUDE)
    with pytest.raises(Refus, match="existe déjà : il n'est pas remplacé ; choisir un autre nom"):
        atelier.ecrire_etude("etude.toml", ETUDE.replace("bureau", "logement"))
    assert (tmp_path / "etude.toml").read_text(encoding="utf-8") == ETUDE


def test_une_cle_inconnue_est_refusee_avec_la_liste_des_cles_connues(tmp_path):
    atelier = Atelier(tmp_path)
    with pytest.raises(Refus) as refus:
        atelier.ecrire_etude("etude.toml", "climatiseur = true\n" + ETUDE)
    texte = str(refus.value)
    assert "clés inconnues : climatiseur" in texte
    assert all(cle in texte.split("Connues :")[1] for cle in ("batiment", "climatisation", "lieu", "maquette", "usage"))
    assert not (tmp_path / "etude.toml").exists()


def test_un_second_calcul_est_refuse_pendant_le_premier(tmp_path):
    libre = threading.Event()

    def faux(lue, sortie, dire, suivre):
        dire("bâtiment lu")
        libre.wait(10)
        return _bilan_a_demander()

    atelier = Atelier(tmp_path, faux)
    atelier.ecrire_etude("a.toml", ETUDE)
    atelier.ecrire_etude("b.toml", ETUDE)
    assert "calcul lancé : calcul-1" in atelier.jouer_etude("a.toml")
    with pytest.raises(Refus, match="un calcul tourne déjà : calcul-1, étude a.toml ; un seul à la fois"):
        atelier.jouer_etude("b.toml")
    assert "calcul-1 en cours" in atelier.etat_ou_resultats("calcul-1")
    libre.set()
    _attendre(atelier, "calcul-1")
    (tmp_path / "sorties" / "a").mkdir(parents=True)             # ce qu'un vrai calcul aurait écrit
    assert "résultats dans sorties/a_2" in atelier.jouer_etude("a.toml")     # rejouée : rien n'est remplacé
    _attendre(atelier, "calcul-2")


def test_une_erreur_du_calcul_est_rendue_en_texte_qui_dit_quoi_corriger(tmp_path):
    def sans_reseau(*_args):
        raise ConnectionError("pas de réseau")

    atelier = Atelier(tmp_path, sans_reseau)
    atelier.ecrire_etude("etude.toml", ETUDE)
    atelier.jouer_etude("etude.toml")
    _attendre(atelier, "calcul-1")
    with pytest.raises(Refus) as refus:
        atelier.etat_ou_resultats("calcul-1")
    texte = str(refus.value)
    assert "calcul-1 arrêté" in texte and "[lieu] meteo" in texte and "Traceback" not in texte
    with pytest.raises(Refus, match="calcul inconnu : « calcul-9 ». Lancés depuis le démarrage du serveur : calcul-1"):
        atelier.etat_ou_resultats("calcul-9")


# ── Les outils ─────────────────────────────────────────────────────────────────

def test_le_resultat_dit_ce_qui_est_a_demander_puis_les_hypotheses_puis_les_chiffres(tmp_path):
    atelier = Atelier(tmp_path, _bilan_a_demander)
    atelier.ecrire_etude("etude.toml", ETUDE)
    atelier.jouer_etude("etude.toml")
    _attendre(atelier, "calcul-1")
    texte = atelier.etat_ou_resultats("calcul-1")
    rangs = [texte.index(m) for m in ("à demander ou à confirmer :", "la période de construction", "hypothèses :",
                                      "usage bureau [S]", "Heures au-dessus de 26 °C", "besoin de chauffage")]
    assert rangs == sorted(rangs)


def test_releve_d_une_emprise_geojson_avec_sa_note_de_confiance(tmp_path):
    pytest.importorskip("shapely")
    from test_depuis_geojson import _emprise

    (tmp_path / "emprise.geojson").write_text(json.dumps(_emprise()), encoding="utf-8")
    atelier = Atelier(tmp_path)
    texte = atelier.releve(["emprise.geojson"])
    assert "CONFIANCE : " in texte and "À DEMANDER" in texte and "rien n'est écrit" in texte
    assert not (tmp_path / "batiment.json").exists()
    texte = atelier.releve(["emprise.geojson"], sortie="batiment.json")
    assert "bâtiment commun écrit dans batiment.json" in texte
    relu = atelier.releve(["batiment.json"])                   # le bâtiment commun se relit, note comprise
    assert "CONFIANCE : " in relu and 'maquette = "batiment.json"' in relu
    with pytest.raises(Refus, match="existe déjà"):
        atelier.releve(["emprise.geojson"], sortie="batiment.json")
    with pytest.raises(Refus, match="introuvable dans le dossier : absent.ifc"):
        atelier.releve(["absent.ifc"])


# ── Le protocole, de bout en bout ──────────────────────────────────────────────

def test_le_protocole_liste_les_4_outils_et_rend_les_erreurs_en_texte(tmp_path):
    serveur = serveur_mcp.creer_serveur(tmp_path, _bilan_a_demander)

    async def jouer():
        async with Client(serveur) as client:
            noms = sorted(outil.name for outil in (await client.list_tools()).tools)
            refus = await client.call_tool("ecrire_etude", {"nom": "../etude.toml", "contenu": ETUDE})
            ecrit = await client.call_tool("ecrire_etude", {"nom": "etude.toml", "contenu": ETUDE})
            lance = await client.call_tool("jouer_etude", {"nom": "etude.toml"})
            _attendre(serveur.atelier, "calcul-1")
            fini = await client.call_tool("etat_ou_resultats", {"identifiant": "calcul-1"})
            return noms, refus, ecrit, lance, fini

    noms, refus, ecrit, lance, fini = asyncio.run(jouer())
    assert noms == ["ecrire_etude", "etat_ou_resultats", "jouer_etude", "releve"]
    assert refus.is_error and refus.content[0].text.startswith("REFUSÉ : l'étude « ../etude.toml » sort du dossier")
    assert "Traceback" not in refus.content[0].text and "Error" not in refus.content[0].text
    assert not ecrit.is_error and not lance.is_error and not fini.is_error
    assert "à demander ou à confirmer" in fini.content[0].text


def test_sans_le_paquet_mcp_la_commande_dit_quoi_installer(tmp_path, monkeypatch, capsys):
    from rayflect import cli

    monkeypatch.setitem(sys.modules, "mcp.server.mcpserver", None)          # comme si mcp n'était pas installé
    assert cli.main(["mcp", str(tmp_path)]) == 1
    assert 'pip install "rayflect[mcp]"' in capsys.readouterr().err


# ── Avec EnergyPlus ────────────────────────────────────────────────────────────

def test_une_etude_jouee_par_le_serveur_donne_les_chiffres_de_rayflect_etude(tmp_path, monkeypatch):
    """Le même calcul que `rayflect etude` : le compte rendu rendu à l'assistant est celui de `etude.presenter`."""
    pytest.importorskip("honeybee_energy")
    from honeybee_energy.config import folders

    if not folders.energyplus_exe:
        pytest.skip("EnergyPlus n'est pas installé")
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "verification"))
    import reference

    try:
        denver = reference.meteo_de_denver()
    except reference.ReferenceIndisponible as erreur:
        pytest.skip(f"météo de référence indisponible : {erreur}")
    from rayflect import lieu as lieux

    monkeypatch.setattr(lieux, "completer", lambda lieu, *a, **k: lieu)        # rien n'est demandé au réseau
    shutil.copyfile(denver, tmp_path / "denver.epw")                         # copiée, jamais liée
    texte = ETUDE.replace("latitude = 44.841\nlongitude = -0.570\n", "meteo = \"denver.epw\"\n")
    atelier = Atelier(tmp_path)
    atelier.ecrire_etude("etude.toml", "ombres_tous_les_n_jours = 30\n" + texte)
    atelier.jouer_etude("etude.toml")
    _attendre(atelier, "calcul-1", delai_s=900)
    rendu = atelier.etat_ou_resultats("calcul-1")
    bilan = json.loads((tmp_path / "sorties" / "etude" / "resultats.json").read_text(encoding="utf-8"))
    assert rendu.endswith(etude.presenter(bilan))
    assert bilan["chauffage_kwh"]["sans"] > 0

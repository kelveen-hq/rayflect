"""L'étude de démonstration : son fichier se lit, sa figure se dessine depuis des résultats, et celle du dépôt est à jour."""

import importlib.util
import json
import xml.etree.ElementTree as ET
from pathlib import Path

from rayflect import etude

EXEMPLE = Path(__file__).resolve().parents[1] / "exemples" / "demonstration"


def _figure():
    spec = importlib.util.spec_from_file_location("figure_de_demonstration", EXEMPLE / "figure.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_l_etude_de_demonstration_se_lit():
    lue, ville = etude.lire(EXEMPLE / "etude.toml"), etude.lire(EXEMPLE / "etude_en_ville.toml")
    assert [s.nom for s in lue.scenarios] == ["tel quel", "BSO pilotés", "fenêtres jour et nuit"]
    assert lue.climat == ["type", 2022] and ville.climat == 2022
    assert lue.source_de_l_annee_reelle == ville.source_de_l_annee_reelle == "station"    # rien d'Open-Meteo
    assert ville.temperature_a_la_station_la_plus_proche and not lue.temperature_a_la_station_la_plus_proche
    assert ville.scenarios == lue.scenarios                                               # seule la météo change


def test_la_figure_se_dessine_depuis_les_resultats(tmp_path):
    figure = _figure()
    for dossier, nom, dh in (("climat_futur_chaud", ["climat : l'été 2022 en 2040-2049"], 4000),
                             ("climat_type", [], 1400)):
        (tmp_path / dossier).mkdir()
        (tmp_path / dossier / "resultats.json").write_text(json.dumps({
            "scenarios": ["tel quel", "BSO pilotés"], "meteo_a_savoir": nom,
            "confort_d_ete": {"pieces": {"a": {"tel quel": {"dh": dh}, "BSO pilotés": {"dh": dh // 2}},
                                         "b": {"tel quel": {"dh": 10}, "BSO pilotés": {"dh": 5}}}}}), encoding="utf-8")
    scenarios, climats = figure.lire(tmp_path)
    assert [nom for nom, _v in climats] == ["année type", "l'été 2022 en 2040-2049"]      # du climat d'hier à celui qui vient
    assert climats[1][1] == {"tel quel": 4000, "BSO pilotés": 2000}                       # la pièce la plus chaude
    svg = figure.dessiner(scenarios, climats)
    racine = ET.fromstring(svg)                                                           # un SVG bien formé
    barres = [e for e in racine.iter("{http://www.w3.org/2000/svg}path")]
    assert len(barres) == 4 and "4 000" in svg and "seuil bas RE2020 : 350" in svg


def test_la_figure_reunit_l_etude_et_celle_de_la_ville(tmp_path):
    figure = _figure()
    for dossier, nom in (("etude/climat_2022", "année 2022 mesurée à BORDEAUX-MERIGNAC"),
                         ("ville", "année 2022 mesurée à BORDEAUX-MERIGNAC, température à BORDEAUX-PAULIN")):
        (tmp_path / dossier).mkdir(parents=True)
        (tmp_path / dossier / "resultats.json").write_text(json.dumps({
            "scenarios": ["tel quel"], "meteo_a_savoir": ["climat : " + nom],
            "confort_d_ete": {"pieces": {"a": {"tel quel": {"dh": 900}}}}}), encoding="utf-8")
    scenarios, climats = figure.lire(tmp_path / "etude", tmp_path / "ville")
    assert len(climats) == 2
    svg = figure.dessiner(scenarios, climats)
    assert ">mesurée à BORDEAUX-MERIGNAC<" in svg and ">température à BORDEAUX-PAULIN<" in svg


def test_la_figure_du_depot_est_un_svg_lisible():
    racine = ET.fromstring((EXEMPLE / "demonstration.svg").read_text(encoding="utf-8"))
    assert len(list(racine.iter("{http://www.w3.org/2000/svg}path"))) == 9                # 3 scénarios, 3 météos

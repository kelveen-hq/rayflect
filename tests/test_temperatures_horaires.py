"""Le fichier des températures horaires : sa forme, sans calcul."""

import csv
from datetime import datetime, timedelta

import pytest

from rayflect import resultats, temperatures_horaires as th


def _heures(n=8760):
    debut = datetime(2017, 1, 1)
    return [debut + timedelta(hours=k) for k in range(n)]


def test_le_fichier_a_une_ligne_par_heure_et_une_colonne_par_piece(tmp_path):
    instants = _heures()
    pieces = {(1, "r+1", "entier"): ([20.0] * 8760, [21.5] * 8760), (0, "rdc", "entier"): ([19.126] * 8760, [20.0] * 8760)}
    fichier = tmp_path / th.nom_du_fichier("sans")
    th.ecrire(fichier, th.libelles_des_heures(instants, 2017), pieces)
    assert fichier.name == "temperatures_horaires_sans.csv"
    assert chr(13).encode() not in fichier.read_bytes()
    with open(fichier, newline="", encoding="utf-8") as flux:
        lignes = list(csv.reader(flux))
    assert lignes[0] == ["date_heure_normale", "air_c [0 | rdc | entier]", "air_c [1 | r+1 | entier]",
                         "ressentie_c [0 | rdc | entier]", "ressentie_c [1 | r+1 | entier]"]
    assert len(lignes) == 8761
    assert lignes[1] == ["2017-01-01 00:00", "19.13", "20.00", "20.00", "21.50"]
    assert lignes[-1][0] == "2017-12-31 23:00"


def test_une_serie_de_la_mauvaise_longueur_n_est_pas_ecrite(tmp_path):
    with pytest.raises(ValueError):
        th.ecrire(tmp_path / "x.csv", ["2017-01-01 00:00"] * 3, {(0, "rdc", "entier"): ([1.0], [1.0, 2.0, 3.0])})


def test_la_cle_du_schema_est_facultative_et_ne_cite_que_des_noms_de_fichier():
    schema = resultats.lire_le_schema()
    assert "temperatures_horaires" in schema["properties"]
    assert "temperatures_horaires" not in schema.get("required", [])
    erreurs = resultats.erreurs({"temperatures_horaires": {"sans": 3}}, schema)
    assert any("temperatures_horaires" in e for e in erreurs)

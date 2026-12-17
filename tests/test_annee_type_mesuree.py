"""L'année type mesurée ([lieu] climat = "type_mesuree"), sans réseau : les fichiers sont posés dans le cache, la
période raccourcie à 2019-2022 et 3 années suffisent."""

import datetime
import gzip
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "verification"))
import reference  # noqa: E402

from rayflect import etude  # noqa: E402
from rayflect.io import annee_mesuree as am, annee_type_mesuree as atm, climats, meteo  # noqa: E402

try:
    DENVER = Path(reference.meteo_de_denver())
except reference.ReferenceIndisponible as erreur:
    pytest.skip(f"météo de référence indisponible : {erreur}", allow_module_level=True)

LAT, LON, DEP = 39.74, -104.99, "33"
PRES = (39.78, -104.99)                 # à 4,4 km
TRES_PRES = (39.745, -104.99)           # à 0,6 km
COLONNES = ("NUM_POSTE", "NOM_USUEL", "LAT", "LON", "ALTI", "AAAAMMJJHH", "FF", "DD", "T", "U", "PSTAT", "GLO")
ANNEES = (2019, 2020, 2021, 2022)


@pytest.fixture(autouse=True)
def periode_courte(monkeypatch):
    monkeypatch.setattr(atm, "PERIODE", (2019, 2022))
    monkeypatch.setattr(atm, "ANNEES_MIN", 3)
    monkeypatch.setattr(atm, "THERMOMETRE_ANNEES_MIN", 2)


def _aeroport(t: datetime.datetime) -> float:
    return 10.0 + 2.0 * (t.year - 2019) + (3.0 if 18 <= t.hour <= 23 else 0.0)


def _lignes_station(numero, nom, ou, annees, temperature, glo=True):
    lignes = []
    for annee in annees:
        t = datetime.datetime(annee, 1, 1)
        while t.year == annee:
            soleil = 300.0 if 15 <= t.hour <= 23 else 0.0
            valeurs = {"FF": "3.0", "DD": "180", "T": f"{temperature(t):.1f}", "U": "50", "PSTAT": "1013.0",
                       "GLO": f"{soleil / am.J_CM2_EN_W_M2:.1f}" if glo else ""}
            lignes.append(";".join([numero, nom, f"{ou[0]}", f"{ou[1]}", "1600", t.strftime("%Y%m%d%H")]
                                   + [valeurs[c] for c in COLONNES[6:]]))
            t += datetime.timedelta(hours=1)
    return lignes


def _poser(dossier: Path, *stations) -> None:
    texte = ";".join(COLONNES) + "\n" + "\n".join(ligne for s in stations for ligne in s) + "\n"
    with gzip.open(dossier / f"meteofrance_H_{DEP}_2019-2022.csv.gz", "wt", encoding="latin-1") as f:
        f.write(texte)
    for annee in ANNEES:
        parametres = {nom: {} for nom in am.GRANDEURS_POWER}
        t = datetime.datetime(annee - 1, 12, 31)
        while t < datetime.datetime(annee + 1, 1, 2):
            jour = 15 <= (t.hour + 1) % 24 <= 23
            valeurs = {"T2M": 15.0, "RH2M": 60.0, "PS": 84.0, "WS10M": 2.0, "WD10M": 90.0,
                       "ALLSKY_SFC_SW_DWN": 300.0 if jour else 0.0, "ALLSKY_SFC_SW_DIRH": 200.0 if jour else 0.0,
                       "ALLSKY_SFC_SW_DIFF": 100.0 if jour else 0.0, "ALLSKY_SFC_SW_DNI": 400.0 if jour else 0.0,
                       "ALLSKY_SFC_LW_DWN": 350.0, "CLOUD_AMT": 40.0}
            for nom, v in valeurs.items():
                parametres[nom][t.strftime("%Y%m%d%H")] = v
            t += datetime.timedelta(hours=1)
        (dossier / f"nasapower_{LAT:.3f}_{LON:.3f}_{annee}.json").write_text(
            json.dumps({"properties": {"parameter": parametres}}), encoding="utf-8")


def _lignes(chemin: Path):
    return [ligne.split(",") for ligne in chemin.read_text(encoding="utf-8").splitlines()[meteo.LIGNES_D_EN_TETE:]]


def test_finkelstein_schafer_nul_pour_la_meme_distribution_et_croissant_avec_l_ecart():
    tous = [float(x) for x in range(100)]
    assert atm.finkelstein_schafer(tous, tous) == 0.0
    representatif = atm.finkelstein_schafer(tous[::3], tous)
    decale = atm.finkelstein_schafer([x + 20.0 for x in tous[::3]], tous)
    loin = atm.finkelstein_schafer([x + 60.0 for x in tous[::3]], tous)
    assert representatif < 0.02 < decale < loin


def test_le_mois_le_plus_proche_de_la_distribution_est_retenu():
    # 4 années de températures journalières 10, 11, 12 et 20 °C, le reste égal : 11 ou 12 sont au milieu.
    n = atm.heures_de_la_periode()
    station = {"mesures": {c: [1.0] * n for c in ("T", "U", "GLO", "FF")}}
    for k in range(n):
        annee = (datetime.datetime(2019, 1, 1) + datetime.timedelta(hours=k)).year
        station["mesures"]["T"][k] = {2019: 10.0, 2020: 11.0, 2021: 12.0, 2022: 20.0}.get(annee, 0.0) + (k % 24) * 0.01
    mois = atm.choisir_les_mois(station, ANNEES)
    assert all(m["annee"] != 2022 for m in mois)
    assert {m["annee"] for m in mois} <= {2019, 2020, 2021}


def test_l_annee_type_mesuree_prend_12_mois_reels_et_la_temperature_du_centre(tmp_path):
    # Le centre mesure 2021 et 2022 seulement, 1 °C au-dessus de l'aéroport : les mois de 2019 et 2020 prennent
    # l'aéroport + 1 °C (l'écart moyen), ceux de 2021 et 2022 la mesure du centre ; c'est le même nombre ici.
    _poser(tmp_path, _lignes_station("1", "CENTRE", TRES_PRES, (2021, 2022), lambda t: _aeroport(t) + 1.0, glo=False),
           _lignes_station("2", "AEROPORT", PRES, ANNEES, _aeroport))
    climat = climats.preparer("type_mesuree", LAT, LON, DENVER, tmp_path, departement=DEP, altitude_m=1609.0,
                              temperature_a_la_plus_proche=True)
    assert climat.annee is None and climat.nom == "année type mesurée à AEROPORT, température à CENTRE"
    assert meteo.controler(climat.chemin).bon
    lignes = _lignes(climat.chemin)
    assert len(lignes) == 8760
    choix = atm.choisir(LAT, LON, DEP, tmp_path, True)
    textes = " | ".join(climat.remarques)
    assert "mois retenus : " + ", ".join(f"{m['mois']}/{m['annee']}" for m in choix["mois"]) in textes
    assert "CENTRE (1), à 0.6 km" in textes and "écart moyen entre les 2 de 2021 à 2022" in textes
    assert "Licence Ouverte 2.0" in textes and "texte non lu" in textes
    # Le 15 de chaque mois à 12 h locale (loin des raccords) : l'année retenue + 1 °C, et la ligne porte cette année.
    fuseau = climats._fuseau(DENVER.read_text(encoding="utf-8", errors="replace").splitlines())
    for m in choix["mois"]:
        k = 24 * (sum(atm.JOURS_DU_MOIS[:m["mois"] - 1]) + 14) + 11
        assert int(lignes[k][0]) == m["annee"] and int(lignes[k][1]) == m["mois"]
        utc = datetime.datetime(m["annee"], m["mois"], 15, 12) - datetime.timedelta(hours=fuseau)
        assert float(lignes[k][climats.C_TEMPERATURE]) == pytest.approx(_aeroport(utc) + 1.0, abs=0.06)
    # Sans la température du centre : l'aéroport seul.
    seul = climats.preparer("type_mesuree", LAT, LON, DENVER, tmp_path, departement=DEP,
                            temperature_a_la_plus_proche=False)
    k = 24 * 14 + 11
    janvier = next(m for m in choix["mois"] if m["mois"] == 1)["annee"]
    utc = datetime.datetime(janvier, 1, 15, 12) - datetime.timedelta(hours=fuseau)
    assert float(_lignes(seul.chemin)[k][climats.C_TEMPERATURE]) == pytest.approx(_aeroport(utc), abs=0.06)


def test_les_raccords_entre_2_mois_sont_lisses():
    lignes = [["0"] * 35 for _ in range(48)]
    for k, ligne in enumerate(lignes):
        ligne[climats.C_TEMPERATURE] = "10" if k < 24 else "20"
        ligne[climats.C_ROSEE] = "5"
        ligne[climats.C_PRESSION] = "100000"
        ligne[climats.C_VENT] = "2"
    atm._raccorder(lignes, [24])
    autour = [float(lignes[k][climats.C_TEMPERATURE]) for k in range(19, 29)]
    assert autour[0] == 10.0 and autour[-1] == 20.0
    assert all(a < b for a, b in zip(autour, autour[1:]))           # une rampe, plus de marche de 10 °C


def test_les_refus_sont_dits(tmp_path):
    with pytest.raises(climats.ClimatIndisponible, match="département du lieu est inconnu"):
        climats.preparer("type_mesuree", LAT, LON, DENVER, tmp_path, departement=None)
    _poser(tmp_path, _lignes_station("2", "AEROPORT", PRES, (2021, 2022), _aeroport))
    with pytest.raises(climats.ClimatIndisponible, match=r"AEROPORT \(2\), à 4.4 km, 2 années entières"):
        climats.preparer("type_mesuree", LAT, LON, DENVER, tmp_path, departement=DEP)


def test_l_etude_accepte_le_climat_et_prend_la_temperature_proche_par_defaut(tmp_path):
    base = 'usage = "bureau"\n[batiment]\nlongueur_m = 20.0\nlargeur_m = 10.0\n[lieu]\nlatitude = 44.8\nlongitude = -0.6\n'
    fichier = tmp_path / "etude.toml"
    fichier.write_text(base + 'climat = "type_mesuree"\n', encoding="utf-8")
    lue = etude.lire(fichier)
    assert lue.climat == "type_mesuree" and lue.temperature_a_la_station_la_plus_proche is True
    fichier.write_text(base + 'climat = ["type", "type_mesuree"]\ntemperature_a_la_station_la_plus_proche = false\n',
                       encoding="utf-8")
    assert etude.lire(fichier).temperature_a_la_station_la_plus_proche is False
    fichier.write_text(base, encoding="utf-8")
    assert etude.lire(fichier).temperature_a_la_station_la_plus_proche is False      # aucun défaut ne change
    fichier.write_text(base + 'temperature_a_la_station_la_plus_proche = true\n', encoding="utf-8")
    with pytest.raises(etude.EtudeInvalide, match="ou climat = \"type_mesuree\""):
        etude.lire(fichier)

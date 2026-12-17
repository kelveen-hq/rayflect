"""L'année réelle mesurée (station Météo-France et NASA POWER), sans réseau : les fichiers sont posés dans le cache."""

import dataclasses
import datetime
import gzip
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "verification"))
import reference  # noqa: E402

from rayflect import etude, horloge  # noqa: E402
from rayflect.io import annee_mesuree as am, climats, meteo  # noqa: E402

try:
    DENVER = Path(reference.meteo_de_denver())
except reference.ReferenceIndisponible as erreur:
    pytest.skip(f"météo de référence indisponible : {erreur}", allow_module_level=True)

LAT, LON, DEP = 39.74, -104.99, "33"
PRES = (39.78, -104.99)                 # à 4,4 km
TRES_PRES = (39.745, -104.99)           # à 0,6 km
LOIN = (40.20, -104.99)                 # à 51 km
COLONNES = ("NUM_POSTE", "NOM_USUEL", "LAT", "LON", "ALTI", "AAAAMMJJHH", "FF", "DD", "T", "U", "PSTAT", "GLO")


def _fuseau() -> float:
    return climats._fuseau(DENVER.read_text(encoding="utf-8", errors="replace").splitlines())


def _instants(annee: int):
    debut = datetime.datetime(annee - 1, 12, 31)
    return [debut + datetime.timedelta(hours=k)
            for k in range(int((datetime.datetime(annee + 1, 1, 2) - debut).total_seconds() // 3600))]


def _soleil(t: datetime.datetime) -> float:
    return 300.0 if 15 <= t.hour <= 23 else 0.0        # en W/m², le jour de Denver en temps universel


def _station(numero, nom, ou, annee, temperature=lambda t: 20.0, glo=True, trous=(), soleil=_soleil):
    lignes = []
    for t in _instants(annee):
        valeurs = {"FF": "3.0", "DD": "180", "T": f"{temperature(t):.1f}", "U": "50", "PSTAT": "1013.0",
                   "GLO": f"{soleil(t) / am.J_CM2_EN_W_M2:.1f}" if glo else ""}
        for code, de, a in trous:
            if de <= t < a:
                valeurs[code] = ""
        lignes.append(";".join([numero, nom, f"{ou[0]}", f"{ou[1]}", "1600", t.strftime("%Y%m%d%H")]
                               + [valeurs[c] for c in COLONNES[6:]]))
    return lignes


def _poser_stations(dossier: Path, *stations, periode=(2020, 2024)) -> None:
    texte = ";".join(COLONNES) + "\n" + "\n".join(ligne for s in stations for ligne in s) + "\n"
    with gzip.open(dossier / f"meteofrance_H_{DEP}_{periode[0]}-{periode[1]}.csv.gz", "wt", encoding="latin-1") as f:
        f.write(texte)


def _poser_power(dossier: Path, annee: int, ciel=lambda t: 350.0) -> None:
    """POWER date chaque heure par son DÉBUT : sa valeur de t couvre t à t + 1 h. Le soleil de l'heure qui finit à t+1
    est donc posé à t : direct horizontal 200, diffus 100 (POWER voit 300, comme la station), direct normal 400."""
    parametres = {nom: {} for nom in am.GRANDEURS_POWER}
    for t in _instants(annee):
        cle = t.strftime("%Y%m%d%H")
        jour = _soleil(t + datetime.timedelta(hours=1)) > 0
        valeurs = {"T2M": 15.0, "RH2M": 60.0, "PS": 84.0, "WS10M": 2.0, "WD10M": 90.0,
                   "ALLSKY_SFC_SW_DWN": 300.0 if jour else 0.0, "ALLSKY_SFC_SW_DIRH": 200.0 if jour else 0.0,
                   "ALLSKY_SFC_SW_DIFF": 100.0 if jour else 0.0, "ALLSKY_SFC_SW_DNI": 400.0 if jour else 0.0,
                   "ALLSKY_SFC_LW_DWN": ciel(t), "CLOUD_AMT": 40.0}
        for nom, v in valeurs.items():
            parametres[nom][cle] = v
    (dossier / f"nasapower_{LAT:.3f}_{LON:.3f}_{annee}.json").write_text(
        json.dumps({"properties": {"parameter": parametres}}), encoding="utf-8")


def _lignes(chemin: Path):
    return [ligne.split(",") for ligne in chemin.read_text(encoding="utf-8").splitlines()[meteo.LIGNES_D_EN_TETE:]]


def _preparer(dossier: Path, annee: int):
    return climats.preparer(annee, LAT, LON, DENVER, dossier, "station", DEP, 1609.0)


def test_une_annee_mesuree_prend_la_station_qui_mesure_le_soleil(tmp_path):
    # La température de la station vaut l'heure universelle ; le ciel de POWER vaut l'heure de son début + 330.
    _poser_stations(tmp_path, _station("1", "SANS SOLEIL", TRES_PRES, 2021, glo=False),
                    _station("2", "AEROPORT", PRES, 2021, temperature=lambda t: float(t.hour)),
                    _station("3", "LOIN", LOIN, 2021))
    _poser_power(tmp_path, 2021, ciel=lambda t: 330.0 + t.hour)
    climat = _preparer(tmp_path, 2021)
    assert climat.nom == "année 2021 mesurée à AEROPORT" and climat.annee == 2021
    assert meteo.controler(climat.chemin).bon
    lignes = _lignes(climat.chemin)
    assert len(lignes) == 8760
    # L'HEURE DÉCALÉE. La 1re ligne finit à 1 h locale, soit 1 h − fuseau en temps universel : la station y est lue
    # telle quelle, POWER à l'heure d'avant (son heure commence 1 h plus tôt).
    fin = (1 - _fuseau()) % 24
    assert float(lignes[0][climats.C_TEMPERATURE]) == fin
    assert float(lignes[0][am.C_CIEL]) == 330.0 + (fin - 1) % 24
    assert lignes[0][climats.C_PRESSION] == "101300" and lignes[0][climats.C_NUAGES] == "4"
    textes = " | ".join(climat.remarques)
    assert "AEROPORT (2), à 4.4 km" in textes and "le lieu à 1609 m" in textes
    assert "SANS SOLEIL (1), à 0.6 km, ne mesure pas le rayonnement global" in textes
    assert "heures manquantes comblées : aucune" in textes
    assert "Licence Ouverte 2.0" in textes and "CC BY 4.0" in textes and "non vérifié" in textes
    assert horloge.annee_d_un_fichier(climat.chemin)[0] == 2021


def test_le_direct_et_le_diffus_sont_recales_sur_le_global_mesure(tmp_path):
    # La station mesure 2 fois moins de soleil que POWER n'en voit : la proportion de POWER est gardée (1/3 de
    # diffus), le global est celui de la station, et diffus + direct normal × sin(hauteur) le redonne.
    _poser_stations(tmp_path, _station("2", "AEROPORT", PRES, 2021, soleil=lambda t: _soleil(t) / 2.0))
    _poser_power(tmp_path, 2021)
    lignes = _lignes(_preparer(tmp_path, 2021).chemin)
    jour = [ligne for ligne in lignes if float(ligne[climats.C_GLOBAL]) > 0]
    assert jour
    for ligne in jour:
        g, normal, diffus = (float(ligne[k]) for k in (climats.C_GLOBAL, climats.C_DIRECT, climats.C_DIFFUS))
        assert diffus + normal * 200.0 / 400.0 == pytest.approx(g, abs=1.0)
        assert diffus == pytest.approx(g / 3.0, abs=1.0)
    # Le partage seul, heure par heure.
    normal, diffus, cas = am.partager(150.0, 200.0, 100.0, 400.0)
    assert (normal, diffus, cas) == (pytest.approx(200.0), pytest.approx(50.0), "recale")
    assert diffus + normal * 0.5 == pytest.approx(150.0)
    # POWER ne voit pas de soleil, la station si : tout le global en diffus, compté.
    assert am.partager(80.0, 0.0, 0.0, 0.0) == (0.0, 80.0, "tout_diffus")
    # La station ne mesure rien : rien, quoi que dise POWER.
    assert am.partager(0.0, 200.0, 100.0, 400.0) == (0.0, 0.0, "nuit")
    # Un direct normal recalé trop fort est plafonné, l'excès passe en diffus et le global tient.
    normal, diffus, cas = am.partager(500.0, 20.0, 5.0, 400.0)
    assert cas == "plafonne" and normal == am.DIRECT_NORMAL_MAX_W_M2
    assert diffus + normal * 20.0 / 400.0 == pytest.approx(500.0)


def test_une_annee_bissextile_perd_son_29_fevrier(tmp_path):
    marque = 33.0
    _poser_stations(tmp_path, _station("2", "AEROPORT", PRES, 2020,
                                       temperature=lambda t: marque if (t.month, t.day) == (2, 29) else 10.0))
    _poser_power(tmp_path, 2020)
    climat = _preparer(tmp_path, 2020)
    lignes = _lignes(climat.chemin)
    assert len(lignes) == 8760 and climat.annee == 2020
    restes = sum(1 for ligne in lignes if float(ligne[climats.C_TEMPERATURE]) == marque)
    assert restes <= abs(_fuseau()) + 1


def test_les_heures_manquantes_sont_comblees_et_dites(tmp_path):
    # Un trou de 2 h interpolé, un trou de 10 h pris à POWER (15 °C).
    debut = datetime.datetime(2021, 3, 1)
    _poser_stations(tmp_path, _station("2", "AEROPORT", PRES, 2021, trous=(
        ("T", debut, debut + datetime.timedelta(hours=2)),
        ("T", debut + datetime.timedelta(days=5), debut + datetime.timedelta(days=5, hours=10)))))
    _poser_power(tmp_path, 2021)
    climat = _preparer(tmp_path, 2021)
    assert any("la température 12 h (2 interpolées, 10 de POWER)" in r for r in climat.remarques)
    temperatures = [float(ligne[climats.C_TEMPERATURE]) for ligne in _lignes(climat.chemin)]
    assert temperatures.count(15.0) == 10
    assert am.combler([1.0, None, None, 4.0], [9.0] * 4) == ([1.0, 2.0, 3.0, 4.0], 2, 0)
    assert am.combler([None, 2.0], [9.0, 9.0]) == ([9.0, 2.0], 0, 1)


def test_les_refus(tmp_path, monkeypatch):
    _poser_power(tmp_path, 2021)
    # Aucune station à moins de 25 km.
    _poser_stations(tmp_path, _station("3", "LOIN", LOIN, 2021))
    with pytest.raises(climats.ClimatIndisponible, match="aucune station Météo-France à moins de 25 km.*LOIN, est à 51"):
        _preparer(tmp_path, 2021)
    # La seule station proche ne mesure pas le soleil.
    _poser_stations(tmp_path, _station("1", "SANS SOLEIL", TRES_PRES, 2021, glo=False))
    with pytest.raises(climats.ClimatIndisponible, match="SANS SOLEIL.*ne mesure pas le rayonnement global"):
        _preparer(tmp_path, 2021)
    # Trop d'heures manquantes : 10 jours de vent.
    debut = datetime.datetime(2021, 6, 1)
    _poser_stations(tmp_path, _station("2", "AEROPORT", PRES, 2021,
                                       trous=(("FF", debut, debut + datetime.timedelta(days=10)),)))
    with pytest.raises(climats.ClimatIndisponible, match="trop d'heures manquantes.*le vent \\(240 h\\)"):
        _preparer(tmp_path, 2021)
    # Une année hors des fichiers publiés : la liste de data.gouv.fr est lue (ici posée à la main).
    liste = {"resources": [{"title": f"HOR_departement_{DEP}_periode_2020-2024", "url": "x"},
                           {"title": "HOR_departement_67_periode_2010-2019", "url": "x"}]}
    monkeypatch.setattr(am, "_lire_url", lambda url, quoi: json.dumps(liste).encode("utf-8"))
    with pytest.raises(climats.ClimatIndisponible, match="année 2015 : .* couvrent de 2020 à 2024"):
        _preparer(tmp_path, 2015)
    # Une année pas encore finie, un département inconnu.
    with pytest.raises(climats.ClimatIndisponible, match="années entières"):
        _preparer(tmp_path, datetime.date.today().year)
    with pytest.raises(climats.ClimatIndisponible, match="département du lieu est inconnu"):
        climats.preparer(2021, LAT, LON, DENVER, tmp_path, "station", None)
    with pytest.raises(climats.ClimatIndisponible, match="source « meteo_france »"):
        climats.preparer(2021, LAT, LON, DENVER, tmp_path, "meteo_france")


def test_la_corse_est_le_departement_20():
    assert am.departement_meteo_france("2A") == am.departement_meteo_france("2b") == "20"
    assert am.departement_meteo_france("33") == "33" and am.departement_meteo_france(None) is None


def test_l_etude_lit_la_source_de_l_annee_reelle(tmp_path):
    base = 'usage = "bureau"\n[batiment]\nlongueur_m = 20.0\nlargeur_m = 10.0\n[lieu]\nlatitude = 44.8\nlongitude = -0.6\n'
    fichier = tmp_path / "etude.toml"
    fichier.write_text(base + 'climat = 2022\n', encoding="utf-8")
    assert etude.lire(fichier).source_de_l_annee_reelle == "open_meteo"
    fichier.write_text(base + 'climat = ["type", 2022, "futur"]\nsource_de_l_annee_reelle = "station"\n',
                       encoding="utf-8")
    lue = etude.lire(fichier)
    assert lue.source_de_l_annee_reelle == "station"
    # calculer_par_climat rejoue l'étude climat par climat : "type" et "futur" seuls passent encore.
    assert dataclasses.replace(lue, climat="type").source_de_l_annee_reelle == "station"
    fichier.write_text(base + 'climat = 2022\nsource_de_l_annee_reelle = "meteo_france"\n', encoding="utf-8")
    with pytest.raises(etude.EtudeInvalide, match="« meteo_france » n'est pas open_meteo ou station"):
        etude.lire(fichier)
    fichier.write_text(base + 'climat = "futur"\nsource_de_l_annee_reelle = "station"\n', encoding="utf-8")
    with pytest.raises(etude.EtudeInvalide, match="sans année réelle dans \\[lieu\\] climat"):
        etude.lire(fichier)


def test_un_autre_climat_sous_la_source_station_dit_qu_il_vient_d_open_meteo(tmp_path):
    jusqu_a = datetime.date.today().year - 1
    jours = [datetime.date(2000, 1, 1) + datetime.timedelta(days=k)
             for k in range((datetime.date(jusqu_a, 12, 31) - datetime.date(2000, 1, 1)).days + 1)]
    (tmp_path / f"era5s_etes_{LAT:.3f}_{LON:.3f}_2000_{jusqu_a}.json").write_text(json.dumps(
        {"daily": {"time": [j.isoformat() for j in jours],
                   "temperature_2m_mean": [25.0 if j.year == 2003 and j.month in (6, 7, 8) else 20.0 for j in jours]}}),
        encoding="utf-8")
    debut = datetime.datetime(2002, 12, 31)
    temps = [debut + datetime.timedelta(hours=k) for k in range(366 * 24 + 48)]
    horaire = {"time": [t.strftime("%Y-%m-%dT%H:00") for t in temps]}
    for nom in climats.HORAIRES:
        horaire[nom] = [50.0] * len(temps)
    horaire["dew_point_2m"] = [5.0] * len(temps)
    horaire["shortwave_radiation"] = [_soleil(t) for t in temps]
    (tmp_path / f"era5s_{LAT:.3f}_{LON:.3f}_2003.json").write_text(
        json.dumps({"latitude": LAT, "longitude": LON, "hourly": horaire}), encoding="utf-8")
    climat = climats.preparer("ete_le_plus_chaud", LAT, LON, DENVER, tmp_path, "station", DEP)
    assert climat.remarques[0].startswith("source_de_l_annee_reelle = \"station\" ne vaut que pour une année")
    assert "Open-Meteo, gratuit pour un usage non commercial" in climat.remarques[0]


# --- La température à la station la plus proche ([lieu] temperature_a_la_station_la_plus_proche) --------------------

def _proche(dossier: Path, annee: int, cle: bool = True):
    return climats.preparer(annee, LAT, LON, DENVER, dossier, "station", DEP, 1609.0, cle)


def _sans_reseau(monkeypatch):
    from rayflect import environnement
    monkeypatch.setattr(environnement, "part_batie", lambda lat, lon: 0.42)


def test_sans_la_cle_rien_ne_change(tmp_path, monkeypatch):
    _sans_reseau(monkeypatch)
    _poser_stations(tmp_path, _station("1", "CENTRE", TRES_PRES, 2021, temperature=lambda t: 25.0, glo=False),
                    _station("2", "AEROPORT", PRES, 2021, temperature=lambda t: float(t.hour)))
    _poser_power(tmp_path, 2021)
    sans = _preparer(tmp_path, 2021)
    octets = sans.chemin.read_bytes()
    assert _proche(tmp_path, 2021, False).chemin.read_bytes() == octets
    avec = _proche(tmp_path, 2021)
    assert avec.chemin != sans.chemin and sans.chemin.read_bytes() == octets
    assert not any("température de l'air" in r for r in sans.remarques)


def test_la_cle_prend_la_temperature_de_la_station_la_plus_proche(tmp_path, monkeypatch):
    _sans_reseau(monkeypatch)
    # La station complète : 10 °C, 50 % ; la station de centre, sans soleil : 25 °C.
    _poser_stations(tmp_path, _station("1", "CENTRE", TRES_PRES, 2021, temperature=lambda t: 25.0, glo=False),
                    _station("2", "AEROPORT", PRES, 2021, temperature=lambda t: 10.0))
    _poser_power(tmp_path, 2021)
    climat = _proche(tmp_path, 2021)
    assert climat.nom == "année 2021 mesurée à AEROPORT, température à CENTRE"
    assert meteo.controler(climat.chemin).bon
    lignes = _lignes(climat.chemin)
    assert {float(ligne[climats.C_TEMPERATURE]) for ligne in lignes} == {25.0}
    # La rosée de l'aéroport (10 °C, 50 %) est gardée, l'humidité recalculée : moins de 50 %, et la rosée la redonne.
    rosee = meteo._rosee(10.0, 50.0)
    for ligne in lignes[:48]:
        assert float(ligne[climats.C_ROSEE]) == pytest.approx(rosee, abs=0.05)
        humidite = float(ligne[climats.C_HUMIDITE])
        assert humidite == pytest.approx(am.humidite_relative(25.0, rosee), abs=0.5) and humidite < 50.0
        assert meteo._rosee(25.0, humidite) == pytest.approx(rosee, abs=0.4)    # l'humidité est écrite à 1 % près
    textes = " | ".join(climat.remarques)
    assert "CENTRE (1), à 0.6 km, à 1600 m d'altitude, -9 m par rapport au lieu, 42 % de bâti (BD TOPO)" in textes
    assert "le reste (humidité, vent, pression, rayonnement) de AEROPORT" in textes
    assert "0 interpolées, 0 prises à AEROPORT" in textes and "rayonnement du ciel de NASA POWER inchangé" in textes
    assert "peut être dans un parc" in textes and "n'est pas corrigé" in textes


def test_une_humidite_au_dela_de_100_pc_est_bornee(tmp_path, monkeypatch):
    _sans_reseau(monkeypatch)
    # Le centre plus frais que la rosée de l'aéroport : la rosée descend à la température, 100 %.
    _poser_stations(tmp_path, _station("1", "CENTRE", TRES_PRES, 2021, temperature=lambda t: -5.0, glo=False),
                    _station("2", "AEROPORT", PRES, 2021, temperature=lambda t: 10.0))
    _poser_power(tmp_path, 2021)
    ligne = _lignes(_proche(tmp_path, 2021).chemin)[100]
    assert float(ligne[climats.C_HUMIDITE]) == 100.0 and float(ligne[climats.C_ROSEE]) == -5.0


def test_la_meme_station_ne_change_rien_et_le_dit(tmp_path, monkeypatch):
    _sans_reseau(monkeypatch)
    _poser_stations(tmp_path, _station("2", "AEROPORT", PRES, 2021, temperature=lambda t: float(t.hour)),
                    _station("3", "LOIN", LOIN, 2021, glo=False))
    _poser_power(tmp_path, 2021)
    octets = _preparer(tmp_path, 2021).chemin.read_bytes()
    climat = _proche(tmp_path, 2021)
    assert climat.chemin.read_bytes() == octets and climat.nom == "année 2021 mesurée à AEROPORT"
    assert any("c'est déjà AEROPORT (2), rien ne change" in r for r in climat.remarques)


def test_les_trous_de_la_station_de_temperature(tmp_path, monkeypatch):
    _sans_reseau(monkeypatch)
    # Centre : l'aéroport + 3 K de 0 à 11 h UTC, + 1 K de 12 à 23 h ; un trou de 2 h interpolé, un de 30 h comblé par
    # l'aéroport décalé de l'écart moyen de la même heure.
    debut = datetime.datetime(2021, 4, 1, 3)        # le trou de 2 h entre 2 heures du même jour et de la même moitié

    def aeroport(t):
        return 10.0 + (t.timetuple().tm_yday % 7)

    def centre(t):
        return aeroport(t) + (3.0 if t.hour < 12 else 1.0)
    _poser_stations(tmp_path, _station("1", "CENTRE", TRES_PRES, 2021, temperature=centre, glo=False, trous=(
        ("T", debut, debut + datetime.timedelta(hours=2)),
        ("T", debut + datetime.timedelta(days=3), debut + datetime.timedelta(days=3, hours=30)))),
        _station("2", "AEROPORT", PRES, 2021, temperature=aeroport))
    _poser_power(tmp_path, 2021)
    climat = _proche(tmp_path, 2021)
    assert any("2 interpolées, 30 prises à AEROPORT décalée" in r for r in climat.remarques)
    instants = am.heures_utc(2021, _fuseau())
    for ligne, t in zip(_lignes(climat.chemin), instants):
        assert float(ligne[climats.C_TEMPERATURE]) == pytest.approx(centre(t), abs=0.05)
    # Plus de 10 % des heures manquent : le centre est écarté, la station complète reprend la température.
    _poser_stations(tmp_path, _station("1", "CENTRE", TRES_PRES, 2021, temperature=centre, glo=False, trous=(
        ("T", debut, debut + datetime.timedelta(days=40)),)),
        _station("2", "AEROPORT", PRES, 2021, temperature=aeroport))
    climat = _proche(tmp_path, 2021)
    textes = " | ".join(climat.remarques)
    assert "c'est déjà AEROPORT" in textes
    assert "CENTRE (1), à 0.6 km : 960 heures sans température, plus de 10 %" in textes


def test_l_etude_lit_la_cle_et_la_refuse_hors_station(tmp_path):
    base = 'usage = "bureau"\n[batiment]\nlongueur_m = 20.0\nlargeur_m = 10.0\n[lieu]\nlatitude = 44.8\nlongitude = -0.6\n'
    fichier = tmp_path / "etude.toml"
    fichier.write_text(base + 'climat = 2022\nsource_de_l_annee_reelle = "station"\n', encoding="utf-8")
    assert etude.lire(fichier).temperature_a_la_station_la_plus_proche is True       # par défaut, avec une station
    fichier.write_text(base + 'climat = 2022\nsource_de_l_annee_reelle = "station"\n'
                       'temperature_a_la_station_la_plus_proche = false\n', encoding="utf-8")
    assert etude.lire(fichier).temperature_a_la_station_la_plus_proche is False
    fichier.write_text(base + 'climat = 2022\n', encoding="utf-8")
    assert etude.lire(fichier).temperature_a_la_station_la_plus_proche is False      # sans station, rien
    fichier.write_text(base + 'climat = 2022\nsource_de_l_annee_reelle = "station"\n'
                       'temperature_a_la_station_la_plus_proche = true\n', encoding="utf-8")
    assert etude.lire(fichier).temperature_a_la_station_la_plus_proche is True
    fichier.write_text(base + 'climat = 2022\ntemperature_a_la_station_la_plus_proche = true\n', encoding="utf-8")
    with pytest.raises(etude.EtudeInvalide, match="ne vaut qu'avec source_de_l_annee_reelle = \"station\""):
        etude.lire(fichier)
    fichier.write_text(base + 'climat = 2022\nsource_de_l_annee_reelle = "station"\n'
                       'temperature_a_la_station_la_plus_proche = "oui"\n', encoding="utf-8")
    with pytest.raises(etude.EtudeInvalide, match="vrai ou faux"):
        etude.lire(fichier)


def test_la_part_batie_non_lue_est_dite_puis_gardee_une_fois_lue(tmp_path, monkeypatch):
    from rayflect import environnement
    station = {"numero": "1", "latitude": 39.745, "longitude": -104.99}

    def en_panne(lat, lon):
        raise OSError("le service ne répond pas")
    monkeypatch.setattr(environnement, "part_batie", en_panne)
    assert am._part_batie(station, tmp_path) == "part bâtie non lue (le service ne répond pas)"
    monkeypatch.setattr(environnement, "part_batie", lambda lat, lon: 0.123)
    assert am._part_batie(station, tmp_path) == "12 % de bâti (BD TOPO)"
    monkeypatch.setattr(environnement, "part_batie", en_panne)
    assert am._part_batie(station, tmp_path) == "12 % de bâti (BD TOPO)"

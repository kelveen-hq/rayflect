"""L'année type de PVGIS lue en temps universel et écrite en heure normale (rayflect.io.meteo.annee_type), sans
EnergyPlus ni réseau.

Les réponses sont fabriquées ici comme PVGIS les rend au format JSON (voir l'en-tête de rayflect.io.meteo) : la ligne j
est l'heure ronde j du temps universel, et son rayonnement est relevé à j + « irradiance_time_offset ».
"""

import datetime
import json
import math
from pathlib import Path

import pytest

from rayflect.io import meteo

DECALAGE = 0.176                    # celui de l'année type de Bordeaux
MOIS = [2012, 2005, 2014, 2015, 2012, 2006, 2020, 2009, 2007, 2013, 2012, 2005]   # ceux de Bordeaux


def sinus_de_la_hauteur(latitude, longitude, jour, heure_utc):
    """Le sinus de la hauteur du soleil, 0 sous l'horizon, le jour `jour` (1 à 365) à l'heure universelle donnée.
    [S] Formules de Spencer (1971) pour la déclinaison et l'équation du temps, à 0,1° près environ."""
    g = 2.0 * math.pi / 365.0 * (jour - 1 + (heure_utc - 12.0) / 24.0)
    declinaison = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g)
                   + 0.000907 * math.sin(2 * g) - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    equation_min = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g) - 0.014615 * math.cos(2 * g)
                             - 0.040849 * math.sin(2 * g))
    angle = math.radians(15.0 * (heure_utc + longitude / 15.0 + equation_min / 60.0 - 12.0))
    phi = math.radians(latitude)
    return max(0.0, math.sin(phi) * math.sin(declinaison) + math.cos(phi) * math.cos(declinaison) * math.cos(angle))


def _json(chemin, latitude, longitude, temperature=None, decalage=DECALAGE):
    """Une réponse JSON de PVGIS, au rayonnement d'un ciel toujours clair. `temperature(j)` : celle de l'heure ronde j
    du temps universel (10 °C par défaut)."""
    heures = []
    for j in range(8760):
        jour = datetime.date(2017, 1, 1) + datetime.timedelta(days=j // 24)
        soleil = 1000.0 * sinus_de_la_hauteur(latitude, longitude, j // 24 + 1, j % 24 + decalage)
        heures.append({"time(UTC)": f"{MOIS[jour.month - 1]:04d}{jour.month:02d}{jour.day:02d}:{j % 24:02d}00",
                       "T2m": 10.0 if temperature is None else temperature(j), "RH": 80.0, "G(h)": soleil,
                       "Gb(n)": 0.8 * soleil, "Gd(h)": 0.2 * soleil, "IR(h)": 300.0, "WS10m": 3.25, "WD10m": 250.0,
                       "SP": 101300.0})
    chemin.write_text(json.dumps({
        "inputs": {"location": {"latitude": latitude, "longitude": longitude, "elevation": 11.0,
                                "irradiance_time_offset": decalage},
                   "meteo_data": {"radiation_db": "PVGIS-SARAH3", "meteo_db": "ERA5", "year_min": 2005,
                                  "year_max": 2023}},
        "outputs": {"months_selected": [{"month": m + 1, "year": a} for m, a in enumerate(MOIS)],
                    "tmy_hourly": heures}}), encoding="utf-8")
    return chemin


def _en_tete(latitude, longitude, fuseau):
    """Les 8 lignes d'en-tête d'un fichier EPW de PVGIS."""
    return [f"LOCATION,unknown,-,unknown,ECMWF/ERA,unknown,{latitude:.6f},{longitude:.6f},{fuseau:g},11",
            "DESIGN CONDITIONS,0", "TYPICAL/EXTREME PERIODS,0", "GROUND TEMPERATURES,0",
            "HOLIDAYS/DAYLIGHT SAVING,No,0,0,0", "COMMENTS 1,essai", "COMMENTS 2,Irradiance Time Offset (h):-0.824",
            "DATA PERIODS,1,1,Data,Thursday, 1/ 1,12/31"]


def _colonne(chemin, colonne):
    return [float(d[colonne]) for d in meteo._donnees(chemin)]


@pytest.mark.parametrize("latitude, longitude, fuseau", [
    (44.841, -0.57, 1),                 # Bordeaux
    (37.98, 23.73, 2),                  # Athènes
    (38.72, -9.14, 0),                  # Lisbonne
])
def test_les_grandeurs_a_l_instant_tombent_a_l_heure_normale(tmp_path, latitude, longitude, fuseau):
    js = _json(tmp_path / "pvgis.json", latitude, longitude, temperature=float)
    ecrit = meteo.annee_type(js, _en_tete(latitude, longitude, fuseau), tmp_path / "type.epw")
    temperatures = _colonne(ecrit, meteo.COLONNE_TEMPERATURE)
    # La ligne h porte l'instant h de l'heure normale : l'heure ronde h - fuseau en temps universel.
    for i in (0, 1, 4000, 8759):
        assert temperatures[i] == pytest.approx((i + 1 - fuseau) % 8760)
    # Une rotation : rien ne se perd, les heures qui sortent de l'année y rentrent par l'autre bout.
    assert sorted(temperatures) == [float(j) for j in range(8760)]
    donnees = meteo._donnees(ecrit)
    assert len(donnees) == 8760 and all(len(d) == 35 for d in donnees)
    assert donnees[0][:4] == ["2012", "1", "1", "1"] and donnees[-1][:4] == ["2005", "12", "31", "24"]
    assert donnees[31 * 24][:4] == ["2005", "2", "1", "1"]     # l'année du mois retenu, en heure normale


def test_la_ligne_location_est_gardee_et_le_fichier_marque(tmp_path):
    en_tete = _en_tete(44.841, -0.57, 1)
    ecrit = meteo.annee_type(_json(tmp_path / "pvgis.json", 44.841, -0.57), en_tete, tmp_path / "type.epw")
    lignes = ecrit.read_text(encoding="utf-8").splitlines()
    assert lignes[:6] == en_tete[:6] and lignes[7] == en_tete[7] and meteo.fuseau(lignes) == 1.0
    assert meteo.MARQUE_HEURE_NORMALE in lignes[6] and "Irradiance Time Offset" not in lignes[6]
    assert "PVGIS-SARAH3" in lignes[6] and "," not in lignes[6].split(",", 1)[1]
    assert f"PVGIS {meteo.VERSION_PVGIS} (" in lignes[6] and "2005-2023" in lignes[6]
    ligne = lignes[8].split(",")
    assert ligne[meteo.COLONNE_ROSEE] == f"{meteo._rosee(10.0, 80.0):.2f}"
    assert ligne[9] == "101300" and ligne[12] == "300.00" and ligne[20] == "250" and ligne[21] == "3.25"
    assert ligne[22] == ligne[23] == "99" and ligne[30] == "999" and ligne[33] == "999"    # nuages, neige, pluie


@pytest.mark.parametrize("latitude, longitude, fuseau", [(44.841, -0.57, 1), (37.98, 23.73, 2)])
def test_le_midi_d_un_jour_clair_tombe_a_l_heure_que_lit_energyplus(tmp_path, latitude, longitude, fuseau):
    js = _json(tmp_path / "pvgis.json", latitude, longitude)
    globale = _colonne(meteo.annee_type(js, _en_tete(latitude, longitude, fuseau), tmp_path / "type.epw"), 13)
    jour = 172                                      # le 21 juin
    heures = range((jour - 1) * 24, jour * 24)
    # EnergyPlus place le rayonnement de la ligne h au milieu de l'heure, à h - 0,5 en heure normale.
    centre = sum(globale[i] * (i % 24 + 0.5) for i in heures) / sum(globale[i] for i in heures)
    g = 2 * math.pi / 365 * (jour - 1)
    equation_h = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g) - 0.014615 * math.cos(2 * g)
                           - 0.040849 * math.sin(2 * g)) / 60.0
    midi = 12.0 - longitude / 15.0 + fuseau - equation_h
    assert centre == pytest.approx(midi, abs=0.1)


def test_une_reponse_a_l_horloge_inattendue_est_refusee(tmp_path):
    js = _json(tmp_path / "pvgis.json", 44.841, -0.57)
    reponse = json.loads(js.read_text(encoding="utf-8"))
    reponse["outputs"]["tmy_hourly"][5]["time(UTC)"] = "20120101:0600"         # une heure décalée
    js.write_text(json.dumps(reponse), encoding="utf-8")
    with pytest.raises(ValueError, match="l'heure 5 porte"):
        meteo.annee_type(js, _en_tete(44.841, -0.57, 1), tmp_path / "type.epw")
    assert not (tmp_path / "type.epw").exists()


def test_un_ancien_fichier_du_cache_n_est_pas_repris(tmp_path, monkeypatch):
    js = _json(tmp_path / "pvgis_tmy53_44.841_-0.570.json", 44.841, -0.57)
    epw = tmp_path / "pvgis53_44.841_-0.570.epw"
    epw.write_text("\n".join(_en_tete(44.841, -0.57, 1)) + "\n", encoding="utf-8")
    monkeypatch.setattr(meteo, "telecharger_pvgis_json", lambda latitude, longitude, dossier: js)
    monkeypatch.setattr(meteo, "telecharger_pvgis", lambda latitude, longitude, dossier: epw)
    # Le fichier réécrit par l'ancienne voie a un autre nom : il n'est jamais lu.
    ancien = tmp_path / "pvgis_44.841_-0.570_heure_normale.epw"
    ancien.write_text("Rayflect heure normale v1\n", encoding="utf-8")
    neuf = meteo.annee_type_de_pvgis(44.841, -0.57, tmp_path)
    assert neuf.name == "pvgis_tmy53_44.841_-0.570.epw" and ancien.read_text(encoding="utf-8") == "Rayflect heure normale v1\n"
    # Avec la marque, il est repris tel quel, sans être réécrit : une trace laissée dedans y reste.
    lignes = neuf.read_text(encoding="utf-8").splitlines()
    lignes[5] = "COMMENTS 1,trace"
    neuf.write_text("\n".join(lignes) + "\n", encoding="utf-8")
    assert meteo.annee_type_de_pvgis(44.841, -0.57, tmp_path) == neuf
    assert neuf.read_text(encoding="utf-8").splitlines()[5] == "COMMENTS 1,trace"
    # Une autre version de la marque est un ancien fichier : il est réécrit.
    neuf.write_text(neuf.read_text(encoding="utf-8").replace(meteo.MARQUE_HEURE_NORMALE, "Rayflect heure normale v1"),
                    encoding="utf-8")
    meteo.annee_type_de_pvgis(44.841, -0.57, tmp_path)
    assert neuf.read_text(encoding="utf-8").splitlines()[5] == "COMMENTS 1,essai"


def test_les_fichiers_de_pvgis_5_2_du_cache_ne_sont_pas_pris_pour_ceux_de_la_5_3(tmp_path, monkeypatch):
    # Un utilisateur qui a déjà une année type de la 5.2 dans son cache (noms sans étiquette, marque v2) : ni son JSON, ni
    # son EPW d'en-tête, ni son année écrite ne sont repris. Les demandes partent à l'adresse de la 5.3.
    assert "/api/v5_3/" in meteo.API_PVGIS and meteo.VERSION_PVGIS == "5.3"
    ancien_json = _json(tmp_path / "pvgis_tmy_44.841_-0.570.json", 44.841, -0.57)
    ancien_epw = tmp_path / "pvgis_tmy_44.841_-0.570.epw"
    ancien_epw.write_text("Rayflect heure normale v2\n", encoding="utf-8")
    demandes = []

    def demander(latitude, longitude, dossier, delai_s=120.0):
        demandes.append(("json", Path(dossier) / f"pvgis_tmy53_{latitude:.3f}_{longitude:.3f}.json"))
        return _json(demandes[-1][1], latitude, longitude)

    def demander_l_en_tete(latitude, longitude, dossier, delai_s=120.0):
        demandes.append(("epw", Path(dossier) / f"pvgis53_{latitude:.3f}_{longitude:.3f}.epw"))
        demandes[-1][1].write_text("\n".join(_en_tete(latitude, longitude, 1)) + "\n", encoding="utf-8")
        return demandes[-1][1]

    monkeypatch.setattr(meteo, "telecharger_pvgis_json", demander)
    monkeypatch.setattr(meteo, "telecharger_pvgis", demander_l_en_tete)
    neuf = meteo.annee_type_de_pvgis(44.841, -0.57, tmp_path)
    assert [nom for nom, _ in demandes] == ["json", "epw"] and neuf != ancien_epw
    assert ancien_epw.read_text(encoding="utf-8") == "Rayflect heure normale v2\n" and ancien_json.exists()
    assert meteo.MARQUE_HEURE_NORMALE.endswith("v3") and meteo.MARQUE_HEURE_NORMALE in neuf.read_text(encoding="utf-8")


def test_preparer_ecrit_l_annee_type_et_le_dit(tmp_path, monkeypatch):
    js = _json(tmp_path / "pvgis_tmy53_44.841_-0.570.json", 44.841, -0.57)
    epw = tmp_path / "pvgis53_44.841_-0.570.epw"
    epw.write_text("\n".join(_en_tete(44.841, -0.57, 1)) + "\n", encoding="utf-8")
    monkeypatch.setattr(meteo, "telecharger_pvgis_json", lambda latitude, longitude, dossier: js)
    monkeypatch.setattr(meteo, "telecharger_pvgis", lambda latitude, longitude, dossier: epw)
    chemin, controle = meteo.preparer(44.841, -0.57, tmp_path)
    assert chemin.name == "pvgis_tmy53_44.841_-0.570.epw" and controle.bon
    assert meteo.REMARQUE_HEURE_NORMALE in controle.remarques


def test_une_etude_qui_donne_sa_meteo_ne_la_fait_pas_reecrire():
    # Le chemin d'une étude : un fichier donné par [lieu] meteo n'est que contrôlé (rayflect.etude._cadrer).
    import inspect

    from rayflect import etude

    source = inspect.getsource(etude._cadrer)
    assert "chemin_epw, controle = etude.meteo, meteo.controler(etude.meteo)" in source
    assert "annee_type" not in source

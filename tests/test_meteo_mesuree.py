"""Essais rapides du fichier météo écrit depuis les mesures d'une station : sans données, sans réseau ni EnergyPlus."""

from datetime import datetime, timedelta

import pytest

from rayflect import horloge
from rayflect.io import meteo, meteo_mesuree as M

LAT, LON, ALT, FUSEAU = 47.874, 11.728, 680.0, 1.0


def _grandeurs(te=1.0, **autres):
    v = {"temperature_c": te, "humidite_pc": 80.0, "pression_hpa": 930.0, "vent_m_s": 2.5, "direction_deg": 270.0,
         "global_w_m2": 0.0, "diffus_w_m2": 0.0, "ciel_w_m2": 290.0, "neige_cm": 3.0, "albedo": 0.8}
    v.update(autres)
    return v


def _pour_ligne(te=1.0):
    v = _grandeurs(te, global_w_m2=100.0, diffus_w_m2=80.0)
    v.update({"rosee_c": -2.0, "direct_normal_w_m2": 50.0})
    return v


def _jours_clairs(debut: datetime, jours: int, horodatage: str) -> dict:
    """Des jours sans nuage, le global d'un ciel clair (pvlib, Ineichen) au milieu de chaque heure, diffus à 15 %."""
    import pandas as pd
    import pvlib

    milieux = [debut + timedelta(minutes=30 + 60 * h) for h in range(24 * jours)]
    index = pd.DatetimeIndex(milieux).tz_localize("Etc/GMT-1")
    ciel = pvlib.location.Location(LAT, LON, altitude=ALT).get_clearsky(index)["ghi"].to_numpy()
    decale = timedelta(minutes=30) if horodatage == "fin" else -timedelta(minutes=30)
    return {t + decale: _grandeurs(2.0, global_w_m2=float(g), diffus_w_m2=0.15 * float(g)) for t, g in zip(milieux, ciel)}


def test_ligne_epw_heure_de_fin():
    """L'heure qui finit le 08/12 à 0 h est l'heure 24 du 07/12 ; 35 champs."""
    ligne = M.ligne_epw(datetime(2018, 12, 8, 0), _pour_ligne())
    assert len(ligne) == 35
    assert ligne[:4] == ["2018", "12", "7", "24"]
    assert ligne[9] == "93000" and ligne[12] == "290" and ligne[30] == "3" and ligne[32] == "0.80"


def test_ligne_epw_facultatives_absentes_dites_manquantes():
    v = _pour_ligne()
    for cle in M.FACULTATIVES:
        del v[cle]
    ligne = M.ligne_epw(datetime(2018, 12, 8, 1), v)
    assert (ligne[12], ligne[30], ligne[32]) == ("9999", "999", "999")


def test_les_heures_sont_celles_d_une_annee_de_365_jours():
    instants = M.instants_de_l_annee(2020)
    assert len(instants) == 8760 and instants[0] == datetime(2020, 1, 1, 1) and instants[-1] == datetime(2021, 1, 1)
    assert datetime(2020, 2, 29, 12) not in instants


def test_annee_complete_par_repli():
    """3 heures mesurées, le reste par la même heure du premier ou du dernier jour mesuré."""
    mesures = {datetime(2018, 12, 8, h): _pour_ligne(te=float(h)) for h in (1, 2, 3)}
    lignes, mesurees, completees = M.annee_complete(mesures, 2018)
    assert (len(lignes), mesurees, completees) == (8760, 3, 8757)
    assert all(len(ligne) == 35 for ligne in lignes)
    rang = M.instants_de_l_annee(2018).index(datetime(2018, 12, 8, 2))
    assert lignes[rang][6] == "2.0"
    assert lignes[0][:4] == ["2018", "1", "1", "1"] and lignes[-1][:4] == ["2018", "12", "31", "24"]


def test_annee_complete_par_complement():
    mesures = {datetime(2018, 12, 8, 1): _pour_ligne(te=-5.0)}
    complement = [["2017", "1", "1", "1"] + ["9"] * 31 for _ in range(8760)]
    lignes, mesurees, _ = M.annee_complete(mesures, 2018, complement)
    assert mesurees == 1 and lignes[0][0] == "2018" and lignes[0][6] == "9"


def test_annee_sans_mesure_refusee():
    with pytest.raises(ValueError):
        M.annee_complete({datetime(2019, 1, 5, 1): _pour_ligne()}, 2018)


def test_rosee_de_magnus():
    assert meteo._rosee(20.0, 50.0) == pytest.approx(9.26, abs=0.02)
    assert meteo._rosee(5.0, 100.0) == pytest.approx(5.0, abs=1e-9)


def test_heure_incomplete_ecartee_et_debut_decale():
    t = datetime(2018, 12, 8, 10)
    mesures = {t: _grandeurs(), t + timedelta(hours=1): _grandeurs(pression_hpa=None)}
    heures, incompletes, avec_ciel = M.heures_mesurees(mesures, "debut", LAT, LON, ALT, FUSEAU)
    assert list(heures) == [t + timedelta(hours=1)] and incompletes == 1 and avec_ciel
    with pytest.raises(ValueError):
        M.heures_mesurees(mesures, "milieu", LAT, LON, ALT, FUSEAU)


def test_direct_normal_tire_du_global_et_du_diffus():
    """Midi en décembre : direct normal = (global - diffus) / cos z ; la nuit, rien en direct, le global en diffus."""
    import math

    midi, nuit = datetime(2018, 12, 10, 13), datetime(2018, 12, 10, 3)
    r = M.direct_normal([midi, nuit], [300.0, 5.0], [100.0, 0.0], [930.0, 930.0], LAT, LON, ALT, FUSEAU)
    cos_z = math.cos(math.radians(r["soleil"]["apparent_zenith"].iloc[0]))
    assert r["dni"][0] == pytest.approx(200.0 / cos_z) and r["dni"][1] == 0.0 and r["dhi"][1] == 5.0


@pytest.mark.parametrize("horodatage", M.HORODATAGES)
def test_le_calage_reconnait_la_convention(horodatage):
    mesures = _jours_clairs(datetime(2018, 6, 1), 4, horodatage)
    dates = sorted(mesures)
    r = M.calage_de_l_heure(dates, [mesures[t]["global_w_m2"] for t in dates],
                            [mesures[t]["diffus_w_m2"] for t in dates], LAT, LON, FUSEAU)
    assert r["horodatage"] == horodatage and len(r["jours"]) >= 3
    assert abs(r["erreur_horloge_min"]) < 5.0


def test_calage_sans_jour_clair():
    r = M.calage_de_l_heure([datetime(2018, 6, 1, 12)], [500.0], [100.0], LAT, LON, FUSEAU)
    assert r["decalage_min"] is None and r["horodatage"] is None


def test_le_fichier_ecrit_se_cite_dans_une_etude(tmp_path):
    """Sans ERA5 : le repli. Le fichier passe le contrôle des fichiers donnés et porte une année sûre."""
    mesures = _jours_clairs(datetime(2018, 6, 1), 4, "fin")
    rendu = M.ecrire(mesures, tmp_path / "site.epw", horodatage="fin", latitude=LAT, longitude=LON, altitude_m=ALT,
                     fuseau_h=FUSEAU, annee=2018, completer=False)
    assert (rendu.heures_mesurees, rendu.heures_completees, rendu.complement) == (96, 8664, "repli")
    assert rendu.calage["horodatage"] == "fin" and any("comme déclaré" in r for r in rendu.remarques)
    assert meteo.controler(rendu.chemin).bon
    assert horloge.annee_d_un_fichier(rendu.chemin)[0] == 2018
    texte = rendu.chemin.read_text(encoding="utf-8").splitlines()
    assert texte[0].split(",")[8] == "1.0" and texte[7].startswith("DATA PERIODS,1,1,Data,Monday")


def test_une_convention_contredite_se_dit(tmp_path):
    mesures = _jours_clairs(datetime(2018, 6, 1), 4, "fin")
    rendu = M.ecrire(mesures, tmp_path / "site.epw", horodatage="debut", latitude=LAT, longitude=LON, altitude_m=ALT,
                     fuseau_h=FUSEAU, annee=2018, completer=False)
    assert any(r.startswith("calage") and "ATTENTION" in r for r in rendu.remarques)


def test_sans_ciel_mesure_il_est_recalcule(tmp_path):
    mesures = _jours_clairs(datetime(2018, 6, 1), 2, "fin")
    for v in mesures.values():
        del v["ciel_w_m2"]
    rendu = M.ecrire(mesures, tmp_path / "site.epw", horodatage="fin", latitude=LAT, longitude=LON, altitude_m=ALT,
                     fuseau_h=FUSEAU, annee=2018, completer=False)
    lignes = rendu.chemin.read_text(encoding="utf-8").splitlines()[8:]
    assert all(float(ligne.split(",")[12]) > 100.0 for ligne in lignes)
    assert meteo.controler(rendu.chemin).bon

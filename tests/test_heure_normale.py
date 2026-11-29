"""L'année type de PVGIS réécrite en heure normale (rayflect.io.meteo.en_heure_normale), sans EnergyPlus.

Les fichiers sont fabriqués ici comme PVGIS les écrit (voir l'en-tête de rayflect.io.meteo) : la ligne h vient de
l'heure ronde h - 1 - k de la série en temps universel, et son rayonnement est relevé à h - k + décalage.
"""

import datetime
import math

import pytest

from rayflect.io import meteo

DECALAGE = -0.824                   # celui de l'année type de Bordeaux


def _pvgis(chemin, latitude, longitude, fuseau, k, temperature=None, decalage=DECALAGE, commentaire=True):
    """Un fichier au format de PVGIS, au rayonnement d'un ciel toujours clair. `temperature(rang_utc)` : la
    température de la ligne, d'après l'heure ronde en temps universel d'où elle vient (10 °C par défaut)."""
    en_tete = [f"LOCATION,unknown,-,unknown,ECMWF/ERA,unknown,{latitude:.6f},{longitude:.6f},{fuseau:g},11",
               "DESIGN CONDITIONS,0", "TYPICAL/EXTREME PERIODS,0", "GROUND TEMPERATURES,0",
               "HOLIDAYS/DAYLIGHT SAVING,No,0,0,0", "COMMENTS 1,essai",
               f"COMMENTS 2,Irradiance Time Offset (h):{decalage}" if commentaire else "COMMENTS 2,essai",
               "DATA PERIODS,1,1,Data,Sunday, 1/ 1,12/31"]
    lignes = []
    for i in range(8760):
        jour = datetime.date(2017, 1, 1) + datetime.timedelta(days=i // 24)
        rang_utc = i - k                            # l'heure ronde de la ligne h = i + 1, moins 1, moins k
        releve = i + 1 - k + decalage               # l'instant du rayonnement, en temps universel
        soleil = 1000.0 * meteo.sinus_de_la_hauteur(latitude, longitude, i // 24 + 1, releve - 24 * (i // 24))
        t = 10.0 if temperature is None else temperature(rang_utc)
        lignes.append(",".join([str(jour.year), str(jour.month), str(jour.day), str(i % 24 + 1), "0", "?",
                                f"{t:.2f}", "5.0", "80", "101300", "9999", "9999", "300.0", f"{soleil:.2f}",
                                f"{0.8 * soleil:.2f}", f"{0.2 * soleil:.2f}"] + ["0"] * 19))
    chemin.write_text("\n".join(en_tete + lignes) + "\n", encoding="utf-8")
    return chemin


def _colonne(chemin, colonne):
    return [float(d[colonne]) for d in meteo._donnees(chemin)]


@pytest.mark.parametrize("latitude, longitude, fuseau, k, decale", [
    (44.841, -0.57, 1, 0, 0),           # Bordeaux : les grandeurs à l'instant ne bougent pas
    (37.98, 23.73, 2, 2, 1),            # Athènes : 1 ligne plus tôt dans le fichier brut
    (38.72, -9.14, 0, -1, 0),           # Lisbonne
])
def test_les_grandeurs_a_l_instant_tombent_a_l_heure_normale(tmp_path, latitude, longitude, fuseau, k, decale):
    brut = _pvgis(tmp_path / "pvgis.epw", latitude, longitude, fuseau, k, temperature=lambda r: float(r % 8760))
    reecrit = meteo.en_heure_normale(brut)
    temperatures = _colonne(reecrit, meteo.COLONNE_TEMPERATURE)
    # La ligne h porte l'instant h de l'heure normale : l'heure ronde h - fuseau en temps universel.
    for i in (0, 1, 4000, 8759):
        assert temperatures[i] == pytest.approx((i + 1 - fuseau) % 8760)
    # Une rotation : rien ne se perd, les heures qui sortent de l'année y rentrent par l'autre bout.
    assert sorted(temperatures) == sorted(_colonne(brut, meteo.COLONNE_TEMPERATURE))
    assert [d[:4] for d in meteo._donnees(reecrit)] == [d[:4] for d in meteo._donnees(brut)]
    assert f"instants decales de {decale:+d} lignes" in reecrit.read_text(encoding="utf-8").splitlines()[6]


def test_la_ligne_location_et_les_commentaires_de_pvgis_sont_gardes(tmp_path):
    brut = _pvgis(tmp_path / "pvgis.epw", 44.841, -0.57, 1, 0)
    reecrit = meteo.en_heure_normale(brut)
    avant, apres = (c.read_text(encoding="utf-8").splitlines() for c in (brut, reecrit))
    assert reecrit != brut and reecrit.name == "pvgis_heure_normale.epw"
    assert apres[0] == avant[0] and meteo.fuseau(apres) == 1.0
    assert apres[6].startswith(avant[6]) and meteo.MARQUE_HEURE_NORMALE in apres[6]
    assert meteo.decalage_du_rayonnement(apres[:8]) is None        # réécrit : ne se réécrit pas 2 fois
    assert meteo.en_heure_normale(reecrit) == reecrit


@pytest.mark.parametrize("latitude, longitude, fuseau, k", [(44.841, -0.57, 1, 0), (37.98, 23.73, 2, 2)])
def test_le_midi_d_un_jour_clair_tombe_a_l_heure_que_lit_energyplus(tmp_path, latitude, longitude, fuseau, k):
    reecrit = meteo.en_heure_normale(_pvgis(tmp_path / "pvgis.epw", latitude, longitude, fuseau, k))
    globale = _colonne(reecrit, 13)
    jour = 172                                      # le 21 juin
    heures = range((jour - 1) * 24, jour * 24)
    # EnergyPlus place le rayonnement de la ligne h au milieu de l'heure, à h - 0,5 en heure normale.
    centre = sum(globale[i] * (i % 24 + 0.5) for i in heures) / sum(globale[i] for i in heures)
    g = 2 * math.pi / 365 * (jour - 1)
    equation_h = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g) - 0.014615 * math.cos(2 * g)
                           - 0.040849 * math.sin(2 * g)) / 60.0
    midi = 12.0 - longitude / 15.0 + fuseau - equation_h
    assert centre == pytest.approx(midi, abs=0.1)
    brut = _colonne(tmp_path / "pvgis.epw", 13)
    centre_brut = sum(brut[i] * (i % 24 + 0.5) for i in heures) / sum(brut[i] for i in heures)
    assert abs(centre_brut - midi) > 0.3            # avant : 0,35 à 0,7 h d'écart avec le soleil


def test_le_rang_de_pvgis_se_lit_sur_le_soleil(tmp_path):
    for k in (-1, 0, 2):
        chemin = _pvgis(tmp_path / f"pvgis_{k}.epw", 44.841, -0.57, 1, k)
        assert meteo.rang_pvgis(44.841, -0.57, _colonne(chemin, 13), DECALAGE) == k


def test_un_ancien_fichier_du_cache_n_est_pas_repris(tmp_path):
    brut = _pvgis(tmp_path / "pvgis.epw", 44.841, -0.57, 1, 0)
    ancien = tmp_path / "pvgis_heure_normale.epw"
    ancien.write_text(brut.read_text(encoding="utf-8"), encoding="utf-8")      # même nom, sans la marque
    assert meteo.en_heure_normale(brut) == ancien
    assert meteo.MARQUE_HEURE_NORMALE in ancien.read_text(encoding="utf-8").splitlines()[6]
    # Avec la marque, il est repris tel quel, sans être réécrit : une trace laissée dedans y reste.
    lignes = ancien.read_text(encoding="utf-8").splitlines()
    lignes[5] = "COMMENTS 1,trace"
    ancien.write_text("\n".join(lignes) + "\n", encoding="utf-8")
    assert meteo.en_heure_normale(brut) == ancien
    assert ancien.read_text(encoding="utf-8").splitlines()[5] == "COMMENTS 1,trace"
    # Une autre version de la marque est un ancien fichier : il est réécrit.
    ancien.write_text(ancien.read_text(encoding="utf-8").replace(meteo.MARQUE_HEURE_NORMALE, "Rayflect heure normale v0"),
                      encoding="utf-8")
    meteo.en_heure_normale(brut)
    assert ancien.read_text(encoding="utf-8").splitlines()[5] == "COMMENTS 1,essai"


def test_un_fichier_qui_n_est_pas_de_pvgis_est_laisse_intact(tmp_path):
    donne = _pvgis(tmp_path / "donne.epw", 44.841, -0.57, 1, 0, commentaire=False)
    avant = donne.read_bytes()
    assert meteo.en_heure_normale(donne) == donne
    assert donne.read_bytes() == avant and len(list(tmp_path.iterdir())) == 1


def test_preparer_reecrit_l_annee_type_et_le_dit(tmp_path, monkeypatch):
    brut = _pvgis(tmp_path / "pvgis_44.841_-0.570.epw", 44.841, -0.57, 1, 0)
    monkeypatch.setattr(meteo, "telecharger_pvgis", lambda latitude, longitude, dossier: brut)
    chemin, controle = meteo.preparer(44.841, -0.57, tmp_path)
    assert chemin.name == "pvgis_44.841_-0.570_heure_normale.epw" and controle.bon
    assert meteo.REMARQUE_HEURE_NORMALE in controle.remarques


def test_une_etude_qui_donne_sa_meteo_ne_la_fait_pas_reecrire():
    # Le chemin d'une étude : un fichier donné par [lieu] meteo n'est que contrôlé (rayflect.etude._cadrer).
    import inspect

    from rayflect import etude

    source = inspect.getsource(etude._cadrer)
    assert "chemin_epw, controle = etude.meteo, meteo.controler(etude.meteo)" in source
    assert "en_heure_normale" not in source

"""La canicule d'une météo, le type d'ouvrant, la température de chauffage mesurée. Sans calcul."""

import pytest

pytest.importorskip("honeybee_energy")
from honeybee.model import Model  # noqa: E402
from honeybee.room import Room  # noqa: E402

from rayflect import aeration, canicule, comportements as cat, etude, hypotheses as hyp  # noqa: E402
from rayflect.config import seuils_canicule  # noqa: E402

BUREAU = hyp.Hypotheses().l_usage()
LOGEMENT = hyp.Hypotheses("logement").l_usage()


def _meteo(jours_chauds=(), minimale=22.0, maximale=36.0):
    """8 760 heures : 15 °C la nuit, 25 °C le jour ; les jours chauds, la minimale et la maximale données."""
    serie = []
    for jour in range(365):
        bas, haut = (minimale, maximale) if jour in jours_chauds else (15.0, 25.0)
        serie += [bas] * 12 + [haut] * 12
    return serie


@pytest.fixture()
def plateau():
    piece = Room.from_box("plateau", 8, 6, 3)
    piece.faces[1].apertures_by_ratio(0.4)
    piece.faces[3].apertures_by_ratio(0.4)
    modele = Model("essai", rooms=[piece])
    hyp.appliquer(modele, hyp.Hypotheses())
    return modele


# --- La canicule ---

def test_les_seuils_de_2005_sont_ceux_du_tableau_lu():
    seuils = seuils_canicule.SEUILS
    assert len(seuils) == 96 and seuils_canicule.ANNEE_DES_SEUILS == 2005
    assert seuils["33"][2:] == (21, 35) and seuils["13"][2:] == (22, 34) and seuils["75"][2:] == (21, 31)
    assert seuils["59"][2:] == (18, 33) and seuils["69"][2:] == (20, 34) and seuils["06"][2:] == (24, 31)
    assert seuils["2A"][2:] == (23, 33) and seuils["2B"][2:] == (23, 34)
    assert {seuils[d][1] for d in ("75", "92", "93", "94")} == {"Paris/Montsouris"}
    assert "2005" in seuils_canicule.SOURCE and "n'ont pas été lus" in seuils_canicule.SOURCE
    assert "https://www.vie-publique.fr/files/rapport/pdf/054000553.pdf" in seuils_canicule.SOURCE
    assert "https://www.santepubliquefrance.fr/" in canicule.SOURCE_DEFINITION
    assert "banquedesterritoires.fr" in cat.CATALOGUE["cnl2_chambre_hiver"].citer()
    assert "effinergie.org" in cat.CATALOGUE["perf_in_mind_sejour_hiver"].citer()


def test_un_jour_est_de_canicule_dans_un_triple_qui_atteint_les_2_seuils():
    assert canicule.jours_de_canicule(_meteo({200, 201, 202}), 21, 35) == [200, 201, 202]
    assert canicule.jours_de_canicule(_meteo({200, 201}), 21, 35) == []                 # 2 jours ne suffisent pas
    assert canicule.jours_de_canicule(_meteo({200, 201, 202}, maximale=34.0), 21, 35) == []   # la nuit seule
    assert canicule.jours_de_canicule(_meteo({200, 201, 202}, minimale=21.0, maximale=35.0), 21, 35) == [200, 201, 202]
    assert canicule.periodes([3, 4, 5, 9, 10]) == [(3, 5), (9, 10)]


def test_le_compte_rendu_dit_les_jours_ou_qu_ils_ne_sont_pas_cherches():
    trouve = canicule.de_la_meteo(_meteo({200, 201, 202, 203}), "33", 2017)
    assert trouve.detectee and trouve.jours == (200, 201, 202, 203)
    assert "4 jours de canicule" in trouve.dit and "du 20/07 au 23/07" in trouve.dit and "21 et 35 °C" in trouve.dit
    assert canicule.de_la_meteo(_meteo({200, 201, 202, 203}), "33", 2024).dit.count("du 20/07 au 23/07") == 1
    assert "aucun jour" in canicule.de_la_meteo(_meteo(), "33").dit
    for ailleurs in (None, "971", "Bavière"):
        rendu = canicule.de_la_meteo(_meteo({200, 201, 202}), ailleurs)
        assert not rendu.detectee and rendu.jours == () and "non cherchée" in rendu.dit


def test_la_part_des_nuits_suit_la_canicule():
    trouve = canicule.de_la_meteo(_meteo({200, 201, 202}), "33")
    ouvrants = aeration.Ouvrants(heures=(22, 6), part_des_occupants="renoptim_nuit_selon_canicule")
    valeurs = aeration.ouvertures(ouvrants, LOGEMENT, None, None, trouve)[0]
    for jour in range(198, 205):
        soir, matin = valeurs[24 * jour + 23], valeurs[24 * (jour + 1) + 2]
        attendu = 0.5 if jour in (200, 201, 202) else 0.37
        assert soir == matin == attendu                     # la nuit suit le jour où elle commence
    sans = aeration.ouvertures(ouvrants, LOGEMENT, None, None, None)[0]
    assert set(sans) == {0, 0.37}


def test_sans_canicule_reperee_la_part_ordinaire_vaut_et_c_est_dit(plateau, tmp_path):
    ouvrants = aeration.Ouvrants(heures=(22, 6), part_des_occupants="renoptim_nuit_selon_canicule")
    _t, dit = aeration.poser(plateau, ouvrants, LOGEMENT, None, tmp_path,
                             canicule=canicule.de_la_meteo(_meteo(), None))
    assert any("ne sont pas repérées" in d and "37 %" in d for d in dit)
    _t, dit = aeration.poser(plateau, ouvrants, LOGEMENT, None, tmp_path,
                             canicule=canicule.de_la_meteo(_meteo({200, 201, 202}), "33"))
    assert any("50 % les 3 nuits" in d and "Ouzeau" in d for d in dit)


# --- Le type d'ouvrant ---

def _aires(texte):
    return [float(ligne.split(",")[0]) for ligne in texte.splitlines() if ligne.endswith("!- Opening Area")]


def test_le_type_d_ouvrant_fait_l_aire_ouverte(plateau, tmp_path):
    francaise, dit_f = aeration.poser(plateau, aeration.Ouvrants(), BUREAU)
    sans_cle, dit_s = aeration.poser(plateau, aeration.Ouvrants(type_d_ouvrant="francaise"), BUREAU)
    assert francaise == sans_cle and dit_f == dit_s                             # rien ne change sans la clé
    oscillo, dit = aeration.poser(plateau, aeration.Ouvrants(type_d_ouvrant="oscillo_battant"), BUREAU)
    assert [round(o / f, 6) for o, f in zip(_aires(oscillo), _aires(francaise))] == [0.25] * len(_aires(francaise))
    assert any("Pocc 0.5" in d and "Rouvmax 0.2" in d and "tableau 44" in d for d in dit)
    coulissant, _d = aeration.poser(plateau, aeration.Ouvrants(), BUREAU, type_par_defaut="coulissant")
    assert [round(c / f, 6) for c, f in zip(_aires(coulissant), _aires(francaise))] == [0.5] * len(_aires(francaise))
    assert hyp.OUVRANTS == {"francaise": 0.8, "anglaise": 0.8, "italienne": 0.4, "soufflet": 0.4,
                            "oscillo_battant": 0.2, "coulissant": 0.4}


def test_un_type_d_ouvrant_impossible_est_refuse():
    for faux in (dict(type_d_ouvrant="velux"), dict(type_d_ouvrant="soufflet", part_ouvrable=0.3)):
        with pytest.raises(ValueError):
            aeration.Ouvrants(**faux)


def test_l_etude_porte_son_type_d_ouvrant(tmp_path):
    fichier = tmp_path / "etude.toml"
    fichier.write_text('type_d_ouvrant = "oscillo_battant"\n[batiment]\nlongueur_m = 10.0\nlargeur_m = 8.0\n'
                       'niveaux = 1\nhauteur_d_etage_m = 3.0\nvitrage_m2 = { S = 8.0 }\n[[scenario]]\nnom = "sans"\n',
                       encoding="utf-8")
    assert etude.lire(fichier).type_d_ouvrant == "oscillo_battant"
    fichier.write_text(fichier.read_text(encoding="utf-8").replace("oscillo_battant", "velux"), encoding="utf-8")
    with pytest.raises(etude.EtudeInvalide, match="type_d_ouvrant"):
        etude.lire(fichier)


# --- La température de chauffage mesurée ---

def test_le_catalogue_porte_les_temperatures_mesurees():
    cnl2 = cat.CATALOGUE["cnl2_chambre_hiver"]
    assert cnl2.valeur == 18.9 and dict(cnl2.quantiles) == {"p5": 15.4, "p10": 16.5, "p25": 17.4, "p50": 19.1,
                                                            "p75": 20.2, "p90": 21.8, "p95": 22.2}
    assert "217 logements" in cnl2.domaine and "MESURÉE" in cnl2.domaine and "tableau 102" in cnl2.ou
    assert cat.CATALOGUE["perf_in_mind_sejour_hiver"].valeur == 20.0
    assert cat.temperature("cnl2_chambre_hiver:p90")[0] == 21.8
    with pytest.raises(ValueError, match="p99"):
        cat.temperature("cnl2_chambre_hiver:p99")
    with pytest.raises(ValueError, match="pas une temperature_mesuree"):
        cat.temperature("renoptim_nuit_canicule")


def test_une_consigne_mesuree_se_donne_avec_son_a_savoir():
    assert etude.consigne_lue(20.5) == (20.5, [])
    valeur, dit = etude.consigne_lue("cnl2_chambre_hiver", "logement")
    assert valeur == 18.9
    assert any("pas le réglage d'un thermostat" in d and "[H]" in d for d in dit)
    assert any("Campagne Nationale Logements 2" in d and "banquedesterritoires.fr" in d for d in dit)
    assert not any("mesuré en logement" in d for d in dit)
    _v, dit = etude.consigne_lue("perf_in_mind_sejour_hiver", "bureau")
    assert any("mesuré en logement" in d and "un bureau" in d for d in dit)
    for faux in (45, True, "inconnue"):
        with pytest.raises(ValueError):
            etude.consigne_lue(faux)


def test_la_consigne_mesuree_se_regle_pour_l_etude_ou_un_scenario(tmp_path):
    fichier = tmp_path / "etude.toml"
    fichier.write_text('usage = "logement"\n[usage_regle]\nchauffage_c = "cnl2_chambre_hiver:p10"\n'
                       '[batiment]\nlongueur_m = 10.0\nlargeur_m = 8.0\nniveaux = 1\nhauteur_d_etage_m = 3.0\n'
                       'vitrage_m2 = { S = 8.0 }\n[[scenario]]\nnom = "sans"\n[[scenario]]\nnom = "chaud"\n'
                       'chauffage_c = "cnl2_chambre_hiver:p90"\n', encoding="utf-8")
    lue = etude.lire(fichier)
    assert lue.reglages_d_usage["chauffage_c"] == 16.5 and any("16.5 °C" in d for d in lue.dits_de_la_consigne)
    chaud = next(s for s in lue.scenarios if s.nom == "chaud")
    assert chaud.chauffage_c == "cnl2_chambre_hiver:p90" and not chaud.est_la_reference
    fichier.write_text(fichier.read_text(encoding="utf-8").replace(':p90"', ':p99"'), encoding="utf-8")
    with pytest.raises(etude.EtudeInvalide, match="chauffage_c"):
        etude.lire(fichier)

"""Les comportements mesurés, joués par EnergyPlus.

1. Une salle de bureaux à Denver, à l'heure d'été du lieu : la part des fenêtres ouvertes par la loi de Haldi et
   Robinson, telle qu'EnergyPlus la joue heure par heure, est celle que Rayflect calcule sur la météo ; et les seuils
   de la RE2020 ne s'y ajoutent pas (la fenêtre s'ouvre aussi par temps frais).
   La loi de Rijal et al. 2008, jouée par un programme EMS : à chaque pas de temps d'occupation, la part ouverte est
   celle de la loi, sur la température opérative de la pièce au pas précédent et la température du dehors ; fermée
   hors occupation.
2. Un bâtiment décrit par ses chiffres, la même météo : une part mesurée des fenêtres ouvertes la nuit se place entre
   toutes et aucune ; une population de BSO toujours baissés rend ce que rend le BSO toujours baissé, une population
   jamais baissée, ce que rend le bâtiment sans BSO. Les noms de ces 2 scénarios n'ont pas d'accent : les plannings
   des BSO des occupants s'écrivent par Honeybee au chemin entier, qu'EnergyPlus lancé avec « -x » ne trouve pas
   quand il porte un accent (défaut connu, hors de ce lot).
Sauté sans EnergyPlus ou sans la météo de référence.
"""

import sqlite3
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

from honeybee.model import Model  # noqa: E402
from honeybee.room import Room  # noqa: E402
from honeybee_energy.run import run_idf  # noqa: E402
from ladybug.epw import EPW  # noqa: E402

from rayflect import aeration, etude, horloge as horloges, hypotheses as hyp  # noqa: E402

HALDI = aeration.Ouvrants(loi="haldi_robinson_2009")
RIJAL = aeration.Ouvrants(loi="rijal_2008")


def _serie(sql, nom: str, cle: str):
    with sqlite3.connect(str(sql)) as base:
        environnement = base.execute("select max(EnvironmentPeriodIndex) from Time").fetchone()[0]
        return [v for (v,) in base.execute(
            "select d.Value from ReportData d join ReportDataDictionary k on d.ReportDataDictionaryIndex = "
            "k.ReportDataDictionaryIndex join Time t on d.TimeIndex = t.TimeIndex where k.Name = ? and "
            "k.KeyValue = ? and t.EnvironmentPeriodIndex = ? order by d.TimeIndex", (nom, cle, environnement))]


@pytest.fixture(scope="module")
def salle(tmp_path_factory):
    dossier = tmp_path_factory.mktemp("haldi")
    horloge = horloges.Horloge("legale", "America/Denver", horloges.jours_d_ete("America/Denver"))
    piece = Room.from_box("salle", 8, 6, 3)
    sud = next(f for f in piece.faces if f.type.name == "Wall" and abs(f.azimuth - 180.0) < 1.0)
    sud.apertures_by_ratio(0.3)
    modele = Model("haldi", rooms=[piece])
    choix = hyp.Hypotheses("bureau", "1975_1988", fenetres_ouvrables=False)
    hyp.appliquer(modele, choix)
    meteo = list(EPW(str(DENVER)).dry_bulb_temperature.values)
    ouvrants, _dit = aeration.poser(modele, HALDI, choix.l_usage(), horloge, dossier, meteo)
    idf = dossier / "in.idf"
    idf.write_text(etude._reglages(EPW(str(DENVER)), False, horloge=horloge).to_idf() + "\n\n"
                   + modele.to.idf(modele, schedule_directory=str(dossier / "plannings")) + ouvrants
                   + "\nOutput:Variable, OUVRANTS_ASSIDUS, Schedule Value, Hourly;\n"
                   + "\nOutput:Variable, SALLE, Zone Ventilation Current Density Volume Flow Rate, Hourly;\n"
                   + "\nOutput:Variable, SALLE, Zone Mean Air Temperature, Hourly;\n", encoding="utf-8")
    sql = run_idf(str(idf), str(DENVER), silent=True)[0]
    assert sql is not None, "EnergyPlus n'a rien rendu"
    return horloge, choix.l_usage(), sql, meteo


def test_la_part_jouee_est_celle_de_la_loi_sur_la_meteo(salle):
    horloge, usage, sql, meteo = salle
    joue = _serie(sql, "Schedule Value", "OUVRANTS_ASSIDUS")
    attendu = aeration.ouvertures(HALDI, usage, horloge, meteo)[0]
    assert len(joue) == 8760 and max(attendu) > 0.5
    assert sum(1 for a, b in zip(joue, attendu) if abs(a - b) > 1e-3) <= 1      # le jour du retour, 1 heure


def test_sans_seuil_la_fenetre_s_ouvre_aussi_par_temps_frais(salle):
    horloge, usage, sql, meteo = salle
    debit = _serie(sql, "Zone Ventilation Current Density Volume Flow Rate", "SALLE")
    dedans = _serie(sql, "Zone Mean Air Temperature", "SALLE")
    ouvert = aeration.ouvertures(HALDI, usage, horloge, meteo)[0]
    frais = [k for k in range(8760) if ouvert[k] > 0 and dedans[k] < 22.0 and meteo[k] < 10.0]
    assert len(frais) > 100                                    # des heures que la RE2020 laisserait fermées
    assert sum(1 for k in frais if debit[k] > 0) > 0.9 * len(frais)


def _au_pas(sql, nom: str, cle: str):
    with sqlite3.connect(str(sql)) as base:
        environnement = base.execute("select max(EnvironmentPeriodIndex) from Time").fetchone()[0]
        return [v for (v,) in base.execute(
            "select d.Value from ReportData d join ReportDataDictionary k on d.ReportDataDictionaryIndex = "
            "k.ReportDataDictionaryIndex join Time t on d.TimeIndex = t.TimeIndex where k.Name = ? and "
            "k.KeyValue = ? and k.ReportingFrequency = 'Zone Timestep' and t.EnvironmentPeriodIndex = ? "
            "order by d.TimeIndex", (nom, cle, environnement))]


@pytest.fixture(scope="module")
def salle_rijal(tmp_path_factory):
    dossier = tmp_path_factory.mktemp("rijal")
    horloge = horloges.Horloge("legale", "America/Denver", horloges.jours_d_ete("America/Denver"))
    piece = Room.from_box("salle", 8, 6, 3)
    sud = next(f for f in piece.faces if f.type.name == "Wall" and abs(f.azimuth - 180.0) < 1.0)
    sud.apertures_by_ratio(0.3)
    modele = Model("rijal", rooms=[piece])
    choix = hyp.Hypotheses("bureau", "1975_1988", fenetres_ouvrables=False)
    hyp.appliquer(modele, choix)
    ouvrants, dit = aeration.poser(modele, RIJAL, choix.l_usage(), horloge, dossier)
    idf = dossier / "in.idf"
    idf.write_text(etude._reglages(EPW(str(DENVER)), False, horloge=horloge).to_idf() + "\n\n"
                   + modele.to.idf(modele, schedule_directory=str(dossier / "plannings")) + ouvrants
                   + "\nOutput:Variable, OUVRANTS_LOI_PIECE_1, Schedule Value, Timestep;\n"
                   + "\nOutput:Variable, OUVRANTS_LOI, Schedule Value, Timestep;\n"
                   + "\nOutput:Variable, SALLE, Zone Operative Temperature, Timestep;\n"
                   + "\nOutput:Variable, Environment, Site Outdoor Air Drybulb Temperature, Timestep;\n",
                   encoding="utf-8")
    sql = run_idf(str(idf), str(DENVER), silent=True)[0]
    assert sql is not None, "EnergyPlus n'a rien rendu"
    return sql, dit


def test_la_loi_de_rijal_est_jouee_a_chaque_pas_sur_la_temperature_de_la_piece(salle_rijal):
    from rayflect import comportements

    sql, dit = salle_rijal
    part = _au_pas(sql, "Schedule Value", "OUVRANTS_LOI_PIECE_1")
    loi = _au_pas(sql, "Schedule Value", "OUVRANTS_LOI")
    dedans = _au_pas(sql, "Zone Operative Temperature", "SALLE")
    dehors = _au_pas(sql, "Site Outdoor Air Drybulb Temperature", "Environment")
    assert len(part) == len(loi) == len(dedans) == len(dehors) == 4 * 8760
    entree = comportements.CATALOGUE["rijal_2008"]
    joues = [k for k in range(1, len(part)) if loi[k] > 0.5 and loi[k - 1] > 0.5]
    assert len(joues) > 4 * 2000
    justes = sum(1 for k in joues if abs(part[k] - comportements.part_ouverte(entree, dehors[k], dedans[k - 1])) < 1e-3)
    assert justes > 0.99 * len(joues)                   # la température de la pièce au pas précédent, le dehors au pas
    assert all(p == 0 for p, g in zip(part, loi) if g < 0.5)         # fermée hors des heures de la loi
    assert max(part) > 0.5 and min(part[k] for k in joues) < 0.2     # largement ouverte l'été, peu l'hiver
    assert any("rijal_2008" in d for d in dit)


ETUDE = '''usage = "bureau"
fenetres = "fermees"
ombres_tous_les_n_jours = 30
[lieu]
meteo = '{meteo}'
[batiment]
longueur_m = 20.0
largeur_m = 10.0
niveaux = 1
hauteur_d_etage_m = 3.0
vitrage_m2 = {{ S = 20.0, N = 12.0 }}
[[scenario]]
nom = "fermées"
[[scenario]]
nom = "toutes les nuits"
[[scenario.element]]
type = "ouvrants"
heures = [22, 6]
traversant = true
[[scenario]]
nom = "nuits, part mesurée"
[[scenario.element]]
type = "ouvrants"
heures = [22, 6]
traversant = true
part_des_occupants = "renoptim_nuit_ete_classique"
[[scenario]]
nom = "loi de Haldi"
[[scenario.element]]
type = "ouvrants"
loi = "haldi_robinson_2009"
[[scenario]]
nom = "loi de Rijal"
[[scenario.element]]
type = "ouvrants"
loi = "rijal_2008"
[[scenario]]
nom = "BSO baissés"
[[scenario.element]]
type = "bso"
pilotage = "toujours"
[[scenario]]
nom = "population toujours en bas"
[[scenario.element]]
type = "bso"
pilotage = "occupants"
population = [["toujours_baisse", 1.0]]
[[scenario]]
nom = "population jamais en bas"
[[scenario.element]]
type = "bso"
pilotage = "occupants"
population = [["jamais_baisse", 1.0]]
'''


@pytest.fixture(scope="module")
def bilan(tmp_path_factory):
    dossier = tmp_path_factory.mktemp("mesures")
    fichier = dossier / "etude.toml"
    fichier.write_text(ETUDE.format(meteo=DENVER), encoding="utf-8")
    return etude.calculer(etude.lire(fichier), dossier / "sortie", dire=lambda _texte: None)


def _heures_chaudes(bilan, nom):
    return sum(ligne[nom] for ligne in bilan["heures_au_dessus_de_26"].values())


def test_la_part_mesuree_se_place_entre_toutes_et_aucune(bilan):
    chaud = {nom: _heures_chaudes(bilan, nom) for nom in bilan["scenarios"]}
    assert chaud["toutes les nuits"] < chaud["nuits, part mesurée"] < chaud["fermées"]
    dits = bilan["changements"]["nuits, part mesurée"]
    assert any("37 %" in d for d in dits) and any("RENOPTIM" in d for d in dits)
    assert any("mesuré en logement" in d for d in dits)


def test_la_loi_de_haldi_ouvre_et_le_dit(bilan):
    assert _heures_chaudes(bilan, "loi de Haldi") < _heures_chaudes(bilan, "fermées")
    assert bilan["chauffage_kwh"]["loi de Haldi"] > bilan["chauffage_kwh"]["fermées"]     # ouvert aussi l'hiver
    assert any("haldi_robinson_2009" in d for d in bilan["changements"]["loi de Haldi"])


def test_la_loi_de_rijal_ouvre_et_dit_ce_qu_elle_a_ouvert_par_saison(bilan):
    assert _heures_chaudes(bilan, "loi de Rijal") < _heures_chaudes(bilan, "fermées")
    assert bilan["chauffage_kwh"]["loi de Rijal"] > bilan["chauffage_kwh"]["fermées"]     # ouvert aussi l'hiver
    dits = bilan["changements"]["loi de Rijal"]
    saisons = next(d for d in dits if d.startswith("loi de la pièce, relevée dans le calcul"))
    assert "hiver" in saisons and "été" in saisons


def test_une_population_donnee_rejoue_les_cas_limites(bilan):
    chaud = {nom: _heures_chaudes(bilan, nom) for nom in bilan["scenarios"]}
    assert chaud["population toujours en bas"] == pytest.approx(chaud["BSO baissés"], abs=3)
    assert chaud["population jamais en bas"] == pytest.approx(chaud["fermées"], abs=3)

"""Le mur végétalisé de Rayflect face à la façade d'essai de Würzburg : les mêmes murs, la même météo, les mêmes périodes.

LA SOURCE [S : Weinläder, Reim, Ullerich, Körner et Weismann, « Thermal Characterization of Living Wall Systems »,
EuroSun 2024, ISES, doi 10.18086/eurosun.2024.01.13] : un conteneur de 6 × 3 × 3 m, murs de 10 cm de béton et 18 cm de
laine minérale (U = 0,2), la façade sud partagée en panneaux mesurés chacun par un fluxmètre sur la face intérieure.
Des enduits d'absorption 0,6 (moyen) et 0,24 (clair), des murs végétalisés à 5 cm de la façade, arrosés l'été et pas
l'hiver.

CE QU'ON COMPARE, aux mêmes périodes, en ÉCARTS ABSOLUS de gains de chaleur par le mur (MJ/m², la partie positive du
flux à la face intérieure) :
  - l'été, du 11 juillet au 5 septembre 2023, pièce à 24 °C : enduit moyen moins mur végétalisé. Mesuré : 1,65 à 1,73
    face à S1 (4,335 MJ/m² au tableau 4, baisse de 38 à 40 %) et 2,27 à 2,37 face à S2 (4,942, baisse de 46 à 48 %), soit
    1,65 à 2,37 [S : §3.1, tableau 4, figure 6 ; produit des pourcentages et des gains du tableau] ;
  - le printemps, du 23 mai au 11 juin 2023, pièce à 21 °C : enduit moyen moins enduit clair, la SEULE période où
    l'enduit clair a été mesuré (S3 et S4 sont clairs). Mesuré : S1 moins S3 = 2,658 − 1,728 = 0,93 et S2 moins
    S4 = 2,956 − 1,859 = 1,10 MJ/m² [S : §3.2, tableau 4] ;
  - l'été, pour information seulement : enduit moyen moins enduit clair, 4,335 − 2,818 = 1,52 (S1) et 4,942 − 3,107 =
    1,84 (S2). Ce n'est PAS une mesure : l'article l'estime en appliquant aux gains d'été le rapport mesuré au
    printemps (§3.2, équations 2 et 3, tableau 4) et dit lui-même que l'estimation sous-estime l'effet [S] ;
  - l'hiver, du 22 novembre 2023 au 5 avril 2024 : l'U effectif (les pertes rapportées à l'écart de température) varie
    de −4 à +16 % face à l'enduit moyen (§3.3) ; l'enduit clair seul le monte de 19 % (§3.4). Critère inchangé.
Une valeur « tient » quand le calcul est dans la fourchette mesurée à 0,2 MJ/m² près [H : de l'ordre de la barre
d'erreur des tableaux et de l'écart de 14 % entre S1 et S2].

POURQUOI LE RAPPORT DE GAINS A ÉTÉ ABANDONNÉ (il comparait − 86 % calculé à − 35 % « mesuré » pour l'enduit clair
face à l'enduit moyen) : 1. le − 35 % n'est pas une mesure d'été : c'est un rapport du printemps (pièce à 21 °C) appliqué
aux gains d'été (pièce à 24 °C), avec une météo différente (§3.2). 2. Un rapport de gains est dominé par la part du flux
qui ne vient pas du soleil : sur le banc, un climatiseur qui oscille et des mesures à la minute ; dans le calcul, une
consigne idéale et un pas horaire, donc une base presque nulle et un rapport qui ne dit plus rien de l'effet du soleil.
L'écart absolu, lui, retire cette base commune.

CE QUI DIFFÈRE [H] : la météo est celle d'ERA5-Land à Würzburg (Open-Meteo), pas la station du banc à 50 m ; la pièce
est tenue à 24 °C l'été et à 21 °C l'hiver et au printemps ; le sol et le toit du conteneur sont isolés comme les
murs ; l'enduit fait 1,5 cm.

LE RÉSULTAT (01/12/2026, EnergyPlus 25.2) : voir la sortie du script pour les valeurs et les verdicts.
  - L'HIVER TIENT : U effectif du mur végétalisé +8 % face à l'enduit moyen (mesuré −4 à +16 %) ; de l'enduit clair
    +17 % (mesuré +19 %).
  - L'ÉTÉ, EN ÉCART ABSOLU : enduit moyen moins mur végétalisé, 1,25 MJ/m² calculés contre 1,65 à 2,37 mesurés. Cela ne
    tient pas, mais dans le sens prudent : le calcul donne AU MUR VÉGÉTALISÉ MOINS d'avantage que le banc (1,3 fois
    moins), pas plus. Enduit moyen moins enduit clair : 1,39 calculés contre 1,52 et 1,84 estimés par l'article
    (non comparable, mais du même ordre).
  - LE PRINTEMPS NE TIENT PAS : enduit moyen moins enduit clair, 0,41 MJ/m² calculés contre 0,93 et 1,10 mesurés, soit
    2,3 fois trop peu (0,59 avec une consigne qui oscille de ±1 K, essai [H] du diagnostic). Le modèle sous-estime ce
    que le soleil fait au mur nu. C'est l'écart qui reste à expliquer.
  - Le soleil reçu par la façade est surestimé de 15 à 24 % face au pyranomètre du banc (11,06 contre 8,92 MJ/m²/j
    l'été ; 13,47 contre 11,75 au printemps) : cause non tranchée (ERA5 ou transposition sur la façade). Il irait dans
    le sens contraire de l'écart du printemps : l'écart réel serait donc plus grand que 2,3 fois.
Le mur végétalisé n'est pas « validé l'été » : il est non invalidé (rien n'indique qu'il surestime l'avantage du mur) et
testable seulement en écart absolu ; le printemps reste en dessous de la mesure. Le régler sur ces mesures serait
circulaire tant que cet écart n'est pas compris.

Usage : python verification/mur_vegetal_wurzburg.py [dossier de sortie]   (ERA5 par Open-Meteo, mis en cache)
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

from honeybee.altnumber import no_limit
from honeybee.boundarycondition import Outdoors
from honeybee.model import Model
from honeybee.room import Room
from honeybee_energy.construction.opaque import OpaqueConstruction
from honeybee_energy.load.setpoint import Setpoint
from honeybee_energy.material.opaque import EnergyMaterial
from honeybee_energy.schedule.ruleset import ScheduleRuleset
from honeybee_energy.simulation.control import SimulationControl
from honeybee_energy.simulation.parameter import SimulationParameter
import honeybee_energy.lib.scheduletypelimits as limites
from ladybug.epw import EPW

from rayflect import cache, hypotheses as hyp, moteur, vegetation
from rayflect.io import climats, meteo

LAT, LON = 49.770, 9.960                    # Würzburg [H : la position du banc à quelques km près]
FLUX = "Surface Inside Face Conduction Heat Transfer Rate per Area"
ETE = (191, 247)                            # du 11 juillet au 5 septembre, jours de l'année à partir de 0
PRINTEMPS = (142, 161)                      # du 23 mai au 11 juin 2023 : la période où l'enduit clair a été mesuré
HIVER_2023 = (325, 364)                     # du 22 novembre au 31 décembre 2023
HIVER_2024 = (0, 94)                        # du 1er janvier au 5 avril 2024 (le 29 février est retiré)
MESURE = {                                  # [S] rapports d'U effectif, l'hiver (§3.3 et §3.4)
    "hiver_u_mur_vegetal_face_au_moyen": (-0.04, 0.16),
    "hiver_u_clair_face_au_moyen": (0.19, 0.19),
}
# [S] écarts absolus de gains, MJ/m² : (bas, haut, source, comparable). Le dernier terme dit si la valeur est une mesure.
ECARTS = {
    "ete_moyen_moins_mur_vegetal": (1.65, 2.37, "§3.1, tableau 4 : 38 à 40 % de 4,335 (S1) et 46 à 48 % de 4,942 (S2)", True),
    "printemps_moyen_moins_clair": (0.93, 1.10, "§3.2, tableau 4 : S1 moins S3 et S2 moins S4, mesurés du 23/05 au 11/06", True),
    "ete_moyen_moins_clair": (1.52, 1.84, "§3.2, tableau 4 : QS1,bright et QS2,bright, ESTIMÉS (équations 2 et 3)", False),
}
MARGE_MJ_M2 = 0.2                           # [H] tolérance sur une fourchette mesurée
LAINE_K = 0.038                             # [D] 18 cm de laine minérale qui donnent U = 0,2 avec 10 cm de béton


def _construction(absorption: float, laine_m: float = 0.18) -> OpaqueConstruction:
    enduit = EnergyMaterial(f"enduit_{absorption:g}", 0.015, 0.7, 1400, 1000, solar_absorptance=absorption)
    laine = EnergyMaterial(f"laine_minerale_{laine_m:g}", laine_m, LAINE_K, 30, 1030)
    beton = EnergyMaterial("beton_10", 0.10, hyp.BETON["k"], hyp.BETON["rho"], hyp.BETON["cp"])
    return OpaqueConstruction(f"mur_{absorption:g}_{laine_m:g}", [enduit, laine, beton])


def conteneur(absorption: float, mur_vegetal: bool, consigne_c: float, arrose: bool, laine_m: float = 0.18) -> Model:
    piece = Room.from_box("conteneur", 6.0, 3.0, 3.0)
    for face in piece.faces:
        if face.type.name == "Floor":
            face.boundary_condition = Outdoors(sun_exposure=False, wind_exposure=False)
        face.properties.energy.construction = _construction(absorption, laine_m)
    energie = piece.properties.energy
    energie.setpoint = Setpoint("thermostat",
                                ScheduleRuleset.from_constant_value("chaud", consigne_c - 0.05, limites.temperature),
                                ScheduleRuleset.from_constant_value("froid", consigne_c + 0.05, limites.temperature))
    energie.add_default_ideal_air()
    # Les réglages de l'air idéal des cas BESTEST (verification/bestest.py) : avec ceux par défaut et un thermostat,
    # EnergyPlus 25.2 plante à l'initialisation sur ce conteneur sans fenêtre (vu le 24/11/2026).
    air = energie.hvac.duplicate()
    air.economizer_type = "NoEconomizer"
    air.demand_controlled_ventilation = False
    air.sensible_heat_recovery = 0
    air.latent_heat_recovery = 0
    air.heating_limit = no_limit
    air.cooling_limit = no_limit
    energie.hvac = air
    modele = Model("wurzburg", rooms=[piece])
    if mur_vegetal:
        vegetation.poser_le_mur_vegetal(modele, vegetation.MurVegetal(orientations=("S",), systeme="bacs", arrose=arrose))
    return modele


def _parametres(epw: EPW) -> SimulationParameter:
    p = SimulationParameter()
    p.location = epw.location
    p.timestep = 6
    p.terrain_type = "Country"
    p.shadow_calculation.solar_distribution = "FullInteriorAndExterior"
    p.simulation_control = SimulationControl(do_zone_sizing=False, do_system_sizing=False, do_plant_sizing=False,
                                             run_for_sizing_periods=False, run_for_run_periods=True)
    p.output.reporting_frequency = "Hourly"
    p.output.add_output(FLUX)
    return p


def flux_du_mur_sud(chemin_epw: Path, absorption: float, mur_vegetal: bool, consigne_c: float, arrose: bool,
                    dossier: Path, laine_m: float = 0.18) -> list:
    """Le flux de chaleur à la face intérieure du mur sud, heure par heure, en W/m² : positif quand il entre."""
    epw = EPW(str(chemin_epw))
    modele = conteneur(absorption, mur_vegetal, consigne_c, arrose, laine_m)
    dossier.mkdir(parents=True, exist_ok=True)
    idf = dossier / "in.idf"
    idf.write_text(_parametres(epw).to_idf() + "\n\n" + modele.to.idf(modele)
                   + vegetation.texte_des_murs_vegetaux(modele, epw, dossier), encoding="utf-8")
    sql, _journal = moteur.lancer(idf, chemin_epw)
    sud = next(f.identifier for f in modele.faces if round(f.azimuth) == 180 and f.type.name == "Wall").upper()
    connexion = sqlite3.connect(str(sql))
    try:
        lignes = connexion.execute(
            "SELECT r.Value FROM ReportData r JOIN ReportDataDictionary d USING (ReportDataDictionaryIndex) "
            "WHERE d.Name = ? AND UPPER(d.KeyValue) = ? ORDER BY r.TimeIndex", (FLUX, sud)).fetchall()
    finally:
        connexion.close()
    return [v for (v,) in lignes]


def _sur(flux: list, jours) -> list:
    return flux[jours[0] * 24:(jours[1] + 1) * 24]


def calculer(sortie: Path, laine_m: float = 0.18) -> dict:
    type_, _controle = meteo.preparer(LAT, LON, cache.dossier("meteo"))
    annees = {a: climats.annee_reelle(LAT, LON, a, type_, cache.dossier("meteo")).chemin for a in (2023, 2024)}
    cas = {"moyen": (0.6, False), "clair": (0.24, False), "mur_vegetal": (0.6, True)}
    ete, printemps, hiver = {}, {}, {}
    for nom, (absorption, vegetal) in cas.items():
        flux = _sur(flux_du_mur_sud(annees[2023], absorption, vegetal, 24.0, True, sortie / f"ete_{nom}", laine_m), ETE)
        ete[nom] = sum(v for v in flux if v > 0) * 3600 / 1e6                         # MJ/m², les gains seuls
        if not vegetal:                                  # le banc n'a pas mesuré le mur végétalisé au printemps
            flux = _sur(flux_du_mur_sud(annees[2023], absorption, vegetal, 21.0, False, sortie / f"printemps_{nom}",
                                        laine_m), PRINTEMPS)
            printemps[nom] = sum(v for v in flux if v > 0) * 3600 / 1e6
        f23 = _sur(flux_du_mur_sud(annees[2023], absorption, vegetal, 21.0, False, sortie / f"hiver23_{nom}", laine_m),
                   HIVER_2023)
        f24 = _sur(flux_du_mur_sud(annees[2024], absorption, vegetal, 21.0, False, sortie / f"hiver24_{nom}", laine_m),
                   HIVER_2024)
        hiver[nom] = -sum(v for v in f23 + f24 if v < 0) * 3600 / 1e6                  # MJ/m², les pertes seules
    # La pièce est à la même température dans les 3 cas, sous la même météo : le rapport des pertes est celui des U effectifs.
    calcul_hiver = {
        "hiver_u_mur_vegetal_face_au_moyen": hiver["mur_vegetal"] / hiver["moyen"] - 1,
        "hiver_u_clair_face_au_moyen": hiver["clair"] / hiver["moyen"] - 1,
    }
    calcul_ecarts = {
        "ete_moyen_moins_mur_vegetal": ete["moyen"] - ete["mur_vegetal"],
        "printemps_moyen_moins_clair": printemps["moyen"] - printemps["clair"],
        "ete_moyen_moins_clair": ete["moyen"] - ete["clair"],
    }
    ecarts = {}
    for cle, v in calcul_ecarts.items():
        bas, haut, source, comparable = ECARTS[cle]
        distance = max(bas - v, v - haut, 0.0)
        if not comparable:
            verdict = ("non comparable : la valeur de l'article est une estimation (rapport du printemps appliqué à l'été), "
                       f"que l'article dit sous-estimer ; le calcul est {'dans' if distance <= MARGE_MJ_M2 else 'hors de'} "
                       "la fourchette, sans que cela prouve rien")
        elif distance <= MARGE_MJ_M2:
            verdict = "tient"
        else:
            verdict = (f"ne tient pas : {v:.3f} calculé contre {bas:.2f} à {haut:.2f} mesuré, "
                       f"{'trop bas' if v < bas else 'trop haut'} de {distance:.2f} MJ/m² "
                       f"({(bas / v if v < bas else v / haut):.1f} fois)")
        ecarts[cle] = {"calcul": round(v, 3), "mesure": [bas, haut], "source": source, "comparable": comparable,
                       "verdict": verdict}
    rendu = {"ete_gains_mj_m2": {k: round(v, 3) for k, v in ete.items()},
             "printemps_gains_mj_m2": {k: round(v, 3) for k, v in printemps.items()},
             "hiver_pertes_mj_m2": {k: round(v, 3) for k, v in hiver.items()},
             "ecarts_de_gains_mj_m2": ecarts,
             "comparaison_hiver": {k: {"calcul": round(v, 3), "mesure": MESURE[k],
                                       "dans_la_mesure": MESURE[k][0] - 0.05 <= v <= MESURE[k][1] + 0.05}
                                   for k, v in calcul_hiver.items()}}
    (sortie / "mur_vegetal_wurzburg.json").write_text(json.dumps(rendu, indent=2, ensure_ascii=False), encoding="utf-8")
    return rendu


def main(argv: list) -> int:
    sortie = Path(argv[1]).resolve() if len(argv) > 1 else Path("verification/sorties/mur_vegetal_wurzburg").resolve()
    rendu = calculer(sortie)
    print(f"gains d'été (11/07 au 05/09, pièce à 24 °C), MJ/m² : {rendu['ete_gains_mj_m2']}")
    print(f"gains de printemps (23/05 au 11/06, pièce à 21 °C), MJ/m² : {rendu['printemps_gains_mj_m2']}")
    print(f"pertes d'hiver, MJ/m² : {rendu['hiver_pertes_mj_m2']}")
    print("\nHIVER, U effectif face à l'enduit moyen (§3.3, §3.4)")
    for cle, c in rendu["comparaison_hiver"].items():
        bas, haut = c["mesure"]
        print(f"  {cle} : calcul {c['calcul'] * 100:+.0f} %, mesure {bas * 100:+.0f} à {haut * 100:+.0f} % : "
              f"{'tient' if c['dans_la_mesure'] else 'ne tient pas'}")
    print("\nPRINTEMPS ET ÉTÉ, écarts absolus de gains, MJ/m²")
    for cle, c in rendu["ecarts_de_gains_mj_m2"].items():
        print(f"  {cle} : calcul {c['calcul']:.3f}, mesure {c['mesure'][0]:.2f} à {c['mesure'][1]:.2f} [{c['source']}]"
              f"\n      -> {c['verdict']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

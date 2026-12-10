"""Le photovoltaïque heure par heure : ce qu'il produit, ce que le bâtiment consomme à la même heure, et ce qui reste.

Pour chaque scénario qui porte un élément `photovoltaique`, l'étude rend, heure par heure puis par mois et par an :
  - la PRODUCTION en courant alternatif, à la sortie de l'onduleur (rayflect.protections_solaires,
    PRODUCTION_ALTERNATIVE), lue dans EnergyPlus ;
  - la CONSOMMATION ÉLECTRIQUE que le calcul connaît, poste par poste (voir plus bas) ;
  - le CONSOMMÉ SUR PLACE, min(production, consommation) à chaque heure, sans batterie ; le SURPLUS, ce qui est
    produit en plus et part sur le réseau ; l'ACHETÉ, ce qui manque ;
  - l'AUTOCONSOMMATION, la part de la production consommée sur place, et l'AUTOPRODUCTION, la part de la
    consommation couverte par la production.
La production et la consommation sont rangées EN HEURE NORMALE, celle de la météo et des sorties d'EnergyPlus toute
l'année : les équipements suivent l'heure des occupants (l'heure légale en été, rayflect.horloge), décalée comme
EnergyPlus la joue ; le soleil suit l'heure normale. En été, un bureau ouvert à 8 h légales consomme dès 7 h normales.

CE QUI EST COMPTÉ dans la consommation, et rien d'autre :
  - les équipements de l'usage (bureautique, appareils), en W/m² de plancher chauffé, en occupation et hors
    occupation, d'après les scénarios conventionnels de la RE2020 (rayflect.hypotheses.EQUIPEMENTS_W_M2) : la part
    électrique des apports intérieurs que le calcul joue, sans la chaleur des occupants. En logement et en santé, le
    calcul tient les apports constants (la moyenne de la semaine) : les équipements le sont aussi ;
  - le chauffage, s'il est électrique ([energie] chauffage = electrique ou pac) : le besoin de chaque heure divisé
    par le rendement du système (rayflect.energie), constant toute l'année ;
  - la climatisation, si l'étude est climatisée : le froid de chaque heure, vapeur condensée comprise, divisé par
    son rendement (rayflect.energie) ; le chauffage et la climatisation demandent une table [energie] ;
  - les appareils déclarés électriques (`appareil`, electrique = true) : leur puissance à leurs heures de marche
    [H : toute l'électricité d'un appareil finit en chaleur dans les locaux] ;
  - une consommation en plus, donnée par l'élément `photovoltaique` (`consommation_en_plus_kw`), constante.
CE QUI N'EST PAS COMPTÉ, faute d'être dans le calcul : l'éclairage (la RE2020 prend celui du projet en tertiaire ; le
calcul n'en pose pas), les ventilateurs (rayflect.ventilation ne compte pas leur consommation), l'eau chaude
sanitaire, les ascenseurs, les serveurs et la veille au-delà des équipements de l'usage, les auxiliaires de
chauffage, la pompe d'un champ de sondes, un `apport_horaire` (sa part électrique n'est pas connue). Ces postes se
donnent par `consommation_en_plus_kw` ou par un `appareil` électrique. Aucun profil n'est fabriqué pour eux.

LE FICHIER, `photovoltaique_horaire_<scénario>.csv` à côté de `resultats.json`, comme les températures horaires
(rayflect.temperatures_horaires) : UTF-8, virgule, point décimal, une ligne d'en-tête puis 8 760 lignes.
  - `date_heure_normale` : le DÉBUT de l'heure, `AAAA-MM-JJ HH:MM`, en heure normale du lieu ;
  - `production_kwh` : la production alternative de l'heure ;
  - `consommation_kwh` : la consommation comptée, puis un poste par colonne : `equipements_kwh`, `chauffage_kwh`,
    `climatisation_kwh`, `appareils_kwh`, `en_plus_kwh` (0 quand le poste n'est pas compté) ;
  - `consomme_sur_place_kwh`, `surplus_kwh`, `achete_kwh`. En kWh, 4 décimales.

CE QUE CE MODULE NE FAIT PAS : une batterie, un pilotage des usages, un prix d'installation, un temps de retour.
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Dict, List, Optional, Sequence

POSTES = ("equipements", "chauffage", "climatisation", "appareils", "en_plus")
NON_COMPTES = ("l'éclairage (le calcul n'en pose pas)", "les ventilateurs", "l'eau chaude sanitaire", "les ascenseurs",
               "les serveurs et la veille au-delà des équipements de l'usage", "les auxiliaires de chauffage",
               "la pompe d'un champ de sondes", "un apport horaire")
COLONNE_DES_HEURES = "date_heure_normale"
HEURES_DE_L_ANNEE = 8760
# Les jours de chaque mois d'une année de 365 jours, comme la météo (le 29 février retiré).
JOURS_PAR_MOIS = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)


def nom_du_fichier(dossier_du_scenario: str) -> str:
    return f"photovoltaique_horaire_{dossier_du_scenario}.csv"


def mois_des_heures() -> List[int]:
    """Le mois (de 1 à 12) de chacune des 8 760 heures."""
    return [m + 1 for m, jours in enumerate(JOURS_PAR_MOIS) for _ in range(jours * 24)]


def equipements(occupe: Sequence[bool], aire_m2: float, en_occupation_w_m2: float, hors_occupation_w_m2: float) -> List[float]:
    """La consommation des équipements de l'usage, heure par heure, en kWh : la valeur en occupation aux heures où le
    calcul joue l'occupation (`occupe`, en heure normale, rayflect.horloge.occupees), l'autre le reste du temps."""
    return [aire_m2 * (en_occupation_w_m2 if o else hors_occupation_w_m2) / 1000.0 for o in occupe]


def consommation(postes: Dict[str, Sequence[float]]) -> List[float]:
    """La somme des postes, heure par heure. Un poste absent compte pour 0."""
    longueurs = {len(v) for v in postes.values()}
    if len(longueurs) > 1:
        raise ValueError(f"des postes de longueurs différentes : {sorted(longueurs)}")
    n = longueurs.pop() if longueurs else 0
    return [sum(v[k] for v in postes.values()) for k in range(n)]


def _part(numerateur: float, denominateur: float) -> Optional[float]:
    return round(numerateur / denominateur, 3) if denominateur > 0 else None


def bilan(production_kwh: Sequence[float], consommation_kwh: Sequence[float],
          mois: Optional[Sequence[int]] = None) -> dict:
    """Le bilan de l'année et de chaque mois. Sans batterie : à chaque heure, le consommé sur place est le plus petit
    de la production et de la consommation."""
    if len(production_kwh) != len(consommation_kwh):
        raise ValueError(f"{len(production_kwh)} heures de production pour {len(consommation_kwh)} de consommation")
    mois = list(mois) if mois is not None else mois_des_heures()
    if len(mois) != len(production_kwh):
        raise ValueError(f"{len(mois)} mois pour {len(production_kwh)} heures")
    sommes = {m: [0.0, 0.0, 0.0] for m in range(1, 13)}
    for p, c, m in zip(production_kwh, consommation_kwh, mois):
        p = max(0.0, p)                     # un onduleur la nuit : jamais une production négative
        s = sommes[m]
        s[0] += p
        s[1] += c
        s[2] += min(p, c)

    def ligne(p: float, c: float, sur_place: float) -> dict:
        return {"production_kwh": round(p), "consommation_kwh": round(c), "consomme_sur_place_kwh": round(sur_place),
                "surplus_kwh": round(p - sur_place), "achete_kwh": round(c - sur_place),
                "autoconsommation": _part(sur_place, p), "autoproduction": _part(sur_place, c)}

    total = [sum(s[i] for s in sommes.values()) for i in range(3)]
    return {**ligne(*total), "par_mois": [ligne(*sommes[m]) for m in range(1, 13)]}


def ecrire(chemin: Path, heures: Sequence[str], production_kwh: Sequence[float], postes: Dict[str, Sequence[float]]) -> None:
    """Écrit le fichier horaire d'un scénario. `postes` : par poste de POSTES, sa série ; un poste absent vaut 0."""
    n = len(heures)
    if len(production_kwh) != n or any(len(v) != n for v in postes.values()):
        raise ValueError(f"des séries de longueurs différentes de {n} heures")
    inconnus = sorted(set(postes) - set(POSTES))
    if inconnus:
        raise ValueError(f"postes inconnus : {', '.join(inconnus)}")
    total = consommation(postes) if postes else [0.0] * n
    with open(chemin, "w", newline="", encoding="utf-8") as flux:
        ecrit = csv.writer(flux, lineterminator="\n")
        ecrit.writerow([COLONNE_DES_HEURES, "production_kwh", "consommation_kwh"] + [f"{p}_kwh" for p in POSTES]
                       + ["consomme_sur_place_kwh", "surplus_kwh", "achete_kwh"])
        for k, heure in enumerate(heures):
            p, c = max(0.0, production_kwh[k]), total[k]
            sur_place = min(p, c)
            ecrit.writerow([heure, f"{p:.4f}", f"{c:.4f}"]
                           + [f"{postes[q][k]:.4f}" if q in postes else "0.0000" for q in POSTES]
                           + [f"{sur_place:.4f}", f"{p - sur_place:.4f}", f"{c - sur_place:.4f}"])


def dire(par_scenario: Dict[str, dict], colonnes: Sequence[str]) -> List[str]:
    """Le compte rendu : production, consommation comptée, consommé sur place, surplus ; puis les parts par mois."""
    noms = [c for c in colonnes if c in par_scenario]
    if not noms:
        return []
    lignes = ["", "Photovoltaïque heure par heure, sans batterie (kWh par an ; production alternative, après l'onduleur)"]
    for nom in noms:
        b = par_scenario[nom]
        lignes.append(f"  « {nom} » : {b['puissance_crete_kw']:g} kWc ; produit {b['production_kwh']} kWh "
                      f"({b['kwh_par_kwc']} kWh par kWc), le bâtiment consomme {b['consommation_kwh']} kWh comptés ; "
                      f"consommé sur place {b['consomme_sur_place_kwh']} kWh, surplus {b['surplus_kwh']} kWh, acheté "
                      f"{b['achete_kwh']} kWh")
        lignes.append(f"    autoconsommation (part de la production consommée sur place) "
                      f"{_en_pourcent(b['autoconsommation'])} ; autoproduction (part de la consommation couverte) "
                      f"{_en_pourcent(b['autoproduction'])}")
        lignes.append("    par mois, de janvier à décembre, autoconsommation : "
                      + " ".join(_en_pourcent(m["autoconsommation"]) for m in b["par_mois"]))
        lignes.append("    par mois, autoproduction : " + " ".join(_en_pourcent(m["autoproduction"]) for m in b["par_mois"]))
        if b.get("euros"):
            e = b["euros"]
            lignes.append(f"    achat évité : {e['achat_evite_kwh']} kWh, "
                          + (f"{e['achat_evite_euros']} €" if e["achat_evite_euros"] is not None else "euros à demander")
                          + (f", {e['achat_evite_kgco2']} kg de CO2" if e["achat_evite_kgco2"] is not None else "")
                          + f" ; surplus {e['surplus_kwh']} kWh, {e['surplus_euros']} €")
        for ligne in b.get("dits", []):
            lignes.append(f"    - {ligne}")
    return lignes


def _en_pourcent(part: Optional[float]) -> str:
    return "-" if part is None else f"{part * 100:.0f} %"

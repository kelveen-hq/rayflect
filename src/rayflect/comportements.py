"""Le catalogue des comportements d'occupants mesurés : ce qu'une source lue dit, et sous quelle forme.

Une étude nomme une entrée à la place d'un nombre :

    [[scenario.element]]
    type = "ouvrants"
    heures = [22, 6]
    part_des_occupants = "renoptim_nuit_ete_classique"     # 37 % des fenêtres ouvertes la nuit

    [[scenario.element]]
    type = "ouvrants"
    loi = "haldi_robinson_2009"                             # à l'essai : voir plus bas

N'ENTRE ICI QUE CE QUI A ÉTÉ LU DANS LA SOURCE ELLE-MÊME, et relu dans son texte avant d'être écrit. Chaque entrée dit
sa valeur ou sa loi, son domaine (usage, pays, saison, échantillon), sa source et l'endroit où la valeur se lit.

AUCUN TIRAGE AU HASARD. Une probabilité devient une part, comme ailleurs dans le dépôt (rayflect.bso_occupants). Les
sources ne mesurent pas toutes la même chose, et la forme de l'entrée le dit :
  - « part_d_etat » : la part des fenêtres trouvées ouvertes à un moment donné, toute la population confondue. Elle
    se joue par `part_des_occupants` : chaque unité de la plage, cette part de l'aire ouvrable est ouverte. C'est ce
    que mesure RENOPTIM la nuit ;
  - « part_de_journees » : la part des journées où l'on ouvre. Elle se joue par `assiduite` (rayflect.aeration) :
    ce nombre de jours sont ouverts en entier, les autres fermés ;
  - « loi_t_exterieure » : la part trouvée ouverte selon la température du dehors, logit(p) = a + b . T. Elle se joue
    par `loi`, heure par heure, sur la météo de l'étude. À L'ESSAI : la source mesure l'état ouvert ou fermé de
    petites fenêtres basculantes ou ouvertes à tout angle, pas une aire ouverte ; Rayflect la traduit en part de
    l'aire ouvrable [H], hiver compris, et l'air d'hiver en sort surestimé (sur l'étude du guide, mesuré le
    07/12/2026 : chauffage de 17 409 kWh avec la règle de la RE2020, 31 173 kWh avec la loi et des ouvrants à la
    française, 20 474 kWh avec des oscillo-battants) ;
  - « loi_t_interieure_exterieure » : la part trouvée ouverte selon la température opérative de la pièce et celle du
    dehors, logit(p) = a + b . T dedans + c . T dehors. La température de la pièce est une sortie du calcul : la loi se
    joue dans EnergyPlus, à chaque pas de temps, sur la température opérative du pas précédent (rayflect.aeration,
    LA LOI DE RIJAL). C'est le point « mesuré » de la fourchette des occupants pour des bureaux non climatisés
    (rayflect.fourchette). À l'essai, pour la même raison que la précédente : un état ouvert ou fermé, pas une aire ;
  - « part_d_etat_selon_canicule » : 2 parts d'état, l'une les nuits ordinaires, l'autre les nuits de canicule. Elle
    se joue par `part_des_occupants` ; les jours de canicule de la météo jouée sont ceux de rayflect.canicule [H : la
    source repère ses canicules par la méthode d'Ouzeau et al., Rayflect par les indicateurs biométéorologiques] ;
  - « temperature_mesuree » : une température d'air mesurée dans une pièce, l'hiver ; elle se donne à la place d'une
    consigne de chauffage (`chauffage_c`), avec son « à savoir » : ce n'est pas un réglage de thermostat [H] ;
  - « part_fermee_protections » : la part des protections trouvées fermées ; elle se joue par `part_des_occupants`
    d'une fermeture (rayflect.fermetures), la part des baies qu'on manœuvre ;
  - « part_d_etat_plage_t_exterieure » : lue, gardée pour mémoire, aucune clé ne la joue encore.
Entre « 37 % des fenêtres ouvertes chaque nuit » et « toutes les fenêtres ouvertes 37 % des nuits », le débit moyen est
le même ; la mémoire des murs, non : la première décharge un peu chaque nuit, la seconde beaucoup certaines nuits.

LE DOMAINE. Une entrée mesurée en logement et jouée sur une étude de bureaux reste permise, mais le compte rendu le dit
(`avertissement`). Le pays, la saison et le type de fenêtre se lisent dans `domaine`.

CE QUI MANQUE, et n'entre pas dans ce catalogue (relevé du 07/12/2026, sources non lues en entier, ou sans valeur) :
  - l'aire réellement ouverte par fenêtre ouverte (l'angle d'ouverture, basculée ou grande ouverte) : sans elle, une
    part de fenêtres trouvées ouvertes ne se traduit pas en débit, et la loi de Haldi et Robinson reste à l'essai ;
  - les sous-modèles de Markov de Haldi et Robinson (arrivée, présence, départ) : la source les décrit, n'en donne
    pas tous les coefficients ; et leur modèle à 2 variables (T dehors et T dedans), dont le contexte n'a pas été relu ;
  - l'algorithme complet de Rijal et al. 2008 (sa bande morte de ±2 K autour de la température de confort adaptatif,
    son tirage au hasard) : seule sa loi d'état est jouée, en part (voir rayflect.aeration) ; la part des fenêtres
    ouvertes par saison, que la source renvoie à Rijal et al. 2007 (non lu) ;
  - les modèles de fenêtres du panel RENOPTIM (Campagna et al., IBPSA France 2024, CATE 2024, CisBat 2025), non lus :
    ils donneraient des lois pour le logement français, à la place des parts ;
  - la manœuvre des stores de Haldi et Robinson 2010, et les mesures d'Estia 2014 et de Kapsis 2013 (le dépôt les cite
    dans config/system_constants.py ; elles n'ont pas été relues pour ce catalogue) ;
  - la température de chauffage par type de logement (maison ou appartement, parc social, période de construction) :
    les sources mesurées lues (CNL2, Perf in Mind) ne la ventilent pas ; le séjour du parc national n'est pas mesuré
    en hiver par CNL2 (la chambre seule) ; rien de mesuré pour les bureaux ;
  - la température de chauffage DÉCLARÉE (Phébus 2013, CRÉDOC 2009, SDES 2024) : un souhait ou une déclaration, pas une
    mesure, elle n'est pas proposée comme consigne ;
  - la climatisation (ADEME 2021), les ventilateurs, les logements vides et les absences d'été, les appareils ;
  - la canicule au sens de RENOPTIM (méthode d'Ouzeau et al., quantiles d'une série de 30 ans) : Rayflect repère
    les siennes par les indicateurs biométéorologiques du département, seuils de 2005 (rayflect.canicule) ;
  - une formule de l'aire ouverte selon l'angle (EN 16798-7, CIBSE AM10 : non lues) ; les ratios par type d'ouvrant
    du Th-BCE (rayflect.hypotheses.OUVRANTS) sont des valeurs par défaut à angle donné.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, Optional, Tuple

FORMES = ("part_d_etat", "part_de_journees", "loi_t_exterieure", "loi_t_interieure_exterieure",
          "part_d_etat_selon_canicule", "temperature_mesuree", "part_d_etat_plage_t_exterieure",
          "part_fermee_protections")
LOIS = ("loi_t_exterieure", "loi_t_interieure_exterieure")        # les formes que la clé `loi` accepte
QUANTILES = ("p5", "p10", "p25", "p50", "p75", "p90", "p95")

_RENOPTIM = ("[S] CSTB et USH, programme PROFEEL 2, « Confort thermique d'été : campagne de mesure en logement collectif, "
             "été 2023 », dans le cadre du projet RENOPTIM, diaporama de 171 pages, non daté (2025 au plus tôt)")
_RENOPTIM_ADRESSE = ("https://media.proreno.fr/storage/media/shares/pdf/50033/"
                     "RENOPTIM_Rapport_RestitutionResultatsCampagneExperimentale_v2.pdf")
_RENOPTIM_DOMAINE = ("76 logements collectifs à ventilation naturelle, 3 régions de France (Gironde, Île-de-France, "
                     "Sud-Est), du 1er juin au 30 septembre 2023 ; mesure de l'état des fenêtres")
_RIJAL = ("[S] H. B. Rijal, P. Tuohy, F. Nicol, M. A. Humphreys, A. Samuel et J. Clarke, « Development of an adaptive "
          "window opening algorithm to predict the thermal comfort, energy use and overheating in buildings », Journal "
          "of Building Performance Simulation, 2008 (préprint de janvier 2008, lu le 10/12/2026)")
_RIJAL_ADRESSE = ("https://strathprints.strath.ac.uk/7487/1/Tuohy_P_Pure_Development_of_an_adaptive_window_opening_"
                  "algorithm_to_predict_the_thermal_comfort_energy_use_and_overheating_in_buildings_Jan_2008.pdf")
_HALDI = ("[S] F. Haldi et D. Robinson, « A comprehensive stochastic model of window usage: theory and validation », "
          "Building Simulation 2009, 11e conférence IBPSA, Glasgow")


@dataclass(frozen=True)
class Comportement:
    nom: str
    forme: str                                  # voir FORMES
    usages: Tuple[str, ...]                     # les usages de Rayflect que la mesure couvre
    domaine: str                                # pays, saison, échantillon, ce qui a été mesuré
    source: str
    ou: str                                     # l'endroit de la source où se lit la valeur
    adresse: Optional[str]                      # None : non relevée, à demander
    valeur: Optional[float] = None              # une part, de 0 à 1
    a: Optional[float] = None                   # loi_t_exterieure : logit(p) = a + b . T
    b: Optional[float] = None                   # loi_t_interieure_exterieure : b . T dedans (opérative)...
    c: Optional[float] = None                   # ... + c . T dehors
    plage_c: Optional[Tuple[float, float]] = None   # part_d_etat_plage_t_exterieure
    a_l_essai: bool = False                     # sa traduction en débit n'est pas assurée : voir FORMES
    valeur_canicule: Optional[float] = None     # part_d_etat_selon_canicule : la part les nuits de canicule
    quantiles: Tuple[Tuple[str, float], ...] = ()   # temperature_mesuree : (« p10 », 16,5)...

    def citer(self) -> str:
        adresse = self.adresse or "adresse non relevée"
        return f"{self.source}, {self.ou}, {adresse}"


CATALOGUE: Dict[str, Comportement] = {c.nom: c for c in (
    Comportement(
        "haldi_robinson_2009", "loi_t_exterieure", ("bureau",),
        "bureaux individuels et doubles du LESO-PB, Lausanne (Suisse), 14 bureaux orientés au sud, du 19 décembre 2001 "
        "au 15 novembre 2008, toutes saisons ; 2 fenêtres de 90 × 70 cm par bureau, basculantes ou ouvrantes à tout "
        "angle ; la part des fenêtres « trouvées ouvertes », selon la seule température extérieure",
        _HALDI, "p. 546 : a = -2,4716 ± 0,0045 ; b = 0,12118 ± 0,00027", "https://infoscience.epfl.ch/record/148719",
        a=-2.4716, b=0.12118, a_l_essai=True),
    Comportement(
        "rijal_2008", "loi_t_interieure_exterieure", ("bureau",),
        "bureaux d'Oxford et d'Aberdeen (Royaume-Uni), enquête longitudinale de mars 1996 à septembre 1997, 4 relevés "
        "par jour aux heures de bureau, 35 764 réponses de 219 personnes ; 10 bâtiments à ventilation naturelle, les "
        "5 bâtiments climatisés exclus (très peu de fenêtres ouvertes) ; l'état ouvert ou fermé de la fenêtre de "
        "l'occupant, selon la température de globe dedans et la température de l'air dehors, à l'instant ; toutes "
        "saisons", _RIJAL,
        "p. 12, équation 3 : « log(p/1−p)=0.171Tg+0.166Tao_i−6.4 » ; p. 35, annexe 1, ligne 9, la même loi codée dans "
        "ESP-r, sur la température opérative : 0,171 Top + 0,166 Tout − 6,43 (la constante retenue ici) ; p. 22, "
        "tableau 2 : médianes, fenêtre ouverte, 23,3 °C dedans et 15,9 °C dehors ; fermée, 22,4 et 9,8 °C",
        _RIJAL_ADRESSE, a=-6.43, b=0.171, c=0.166, a_l_essai=True),
    Comportement(
        "renoptim_nuit_ete_classique", "part_d_etat", ("logement",),
        _RENOPTIM_DOMAINE + ", la nuit, en été classique", _RENOPTIM,
        "diapositive 123 : « 37% de fenêtres ouvertes la nuit en été classique »", _RENOPTIM_ADRESSE, valeur=0.37),
    Comportement(
        "renoptim_nuit_canicule", "part_d_etat", ("logement",),
        _RENOPTIM_DOMAINE + ", la nuit, en période caniculaire", _RENOPTIM,
        "diapositive 123 : « 50 % de fenêtres ouvertes nuit en canicule »", _RENOPTIM_ADRESSE, valeur=0.50),
    Comportement(
        "renoptim_nuit_selon_canicule", "part_d_etat_selon_canicule", ("logement",),
        _RENOPTIM_DOMAINE + ", la nuit : en été classique, et en période caniculaire", _RENOPTIM,
        "diapositive 123 : « 50 % de fenêtres ouvertes nuit en canicule vs 37% de fenêtres ouvertes la nuit en été "
        "classique »", _RENOPTIM_ADRESSE, valeur=0.37, valeur_canicule=0.50),
    Comportement(
        "cnl2_chambre_hiver", "temperature_mesuree", ("logement",),
        "parc des résidences principales de France métropolitaine continentale, 217 logements enquêtés (10 362 455 "
        "logements représentés), campagne de novembre 2020 à février 2023 ; température d'air MESURÉE dans la chambre "
        "principale, moyenne de la semaine de mesure, mois d'hiver (novembre à mars)",
        "[S] O. Ramalho et al., CSTB, Observatoire de la qualité des environnements intérieurs, « Campagne Nationale "
        "Logements 2 : Etat de la qualité de l'air dans les logements en France métropolitaine (novembre 2020 - "
        "février 2023), Partie 1 », SC-QEI-2025-109, 7 juin 2025 (copie hébergée par la Banque des Territoires)",
        "annexe 4, tableau 102, p. 301 : moyenne 18,9 °C, écart type 2,03, P5 15,4, P10 16,5, P95 22,2 ; tableau 52, "
        "p. 207 : P25 17,4, médiane 19,1, P75 20,2, P90 21,8",
        "https://www.banquedesterritoires.fr/sites/default/files/2025-07/Rapport-Campagne_Nationale_Logement_2-2025.pdf",
        valeur=18.9,
        quantiles=(("p5", 15.4), ("p10", 16.5), ("p25", 17.4), ("p50", 19.1), ("p75", 20.2), ("p90", 21.8),
                   ("p95", 22.2))),
    Comportement(
        "perf_in_mind_sejour_hiver", "temperature_mesuree", ("logement",),
        "96 maisons individuelles rénovées performantes, hiver 2019-2020 (décembre à février), échantillon non "
        "représentatif du parc ; température d'air MESURÉE dans le séjour ; 21 % des maisons sous 19 °C, 18 % "
        "au-dessus de 21 °C",
        "[S] « Rénovation performante de maisons individuelles, Rapport final » (Perf in Mind), étude coordonnée par "
        "Enertech avec Effinergie, Médiéco et l'Institut négaWatt, avec le soutien de l'ADEME, novembre 2021",
        "§8.1.1, p. 190 : « La température moyenne, tous logements confondus, est de 20,0°C »",
        "https://www.effinergie.org/web/images/association/Perf_in_Mind/"
        "211129_Perf_in_Mind_-_Rapport%20final_vdef2_compressed.pdf", valeur=20.0),
    Comportement(
        "renoptim_journees_nuit_ouverte", "part_de_journees", ("logement",),
        _RENOPTIM_DOMAINE + " ; profils de journées en occupation, 4 mois d'été", _RENOPTIM,
        "diapositive 121 : fenêtres ouvertes jour et nuit 38 %, fermées le jour et ouvertes la nuit 16 % ; la somme, "
        "0,54, est faite ici [D]", _RENOPTIM_ADRESSE, valeur=0.54),
    Comportement(
        "renoptim_journees_jour_ouvert", "part_de_journees", ("logement",),
        _RENOPTIM_DOMAINE + " ; profils de journées en occupation, 4 mois d'été", _RENOPTIM,
        "diapositive 121 : fenêtres ouvertes jour et nuit 38 %, ouvertes la journée et fermées la nuit 22 % ; la "
        "somme, 0,60, est faite ici [D]", _RENOPTIM_ADRESSE, valeur=0.60),
    Comportement(
        "renoptim_fenetres_20_30_c", "part_d_etat_plage_t_exterieure", ("logement",),
        _RENOPTIM_DOMAINE + " ; toutes heures confondues", _RENOPTIM,
        "diapositive 118 : « Lorsqu'il fait [20°C - 30°C] à l'extérieur ~40% des fenêtres sont ouvertes »", _RENOPTIM_ADRESSE,
        valeur=0.40, plage_c=(20.0, 30.0)),
    Comportement(
        "renoptim_protections_canicule", "part_fermee_protections", ("logement",),
        _RENOPTIM_DOMAINE + " ; protections mobiles (volets roulants surtout), en journée, au-dessus de 25 °C dehors ; "
        "« fermée » sous 100 lux mesurés (29 % à 50 lux, 40 % à 500 lux, à 30 °C dehors)", _RENOPTIM,
        "diapositives 130 et 131 : « ~ 35% des protections solaires sont fermées »", _RENOPTIM_ADRESSE, valeur=0.35),
)}


def lire(nom: str, formes: Tuple[str, ...]) -> Comportement:
    """L'entrée `nom`, si elle a l'une des formes demandées. Lève ValueError en disant ce qui est connu."""
    entree = CATALOGUE.get(nom)
    possibles = sorted(n for n, c in CATALOGUE.items() if c.forme in formes)
    if entree is None:
        raise ValueError(f"comportement inconnu : « {nom} ». Pour cette clé : {', '.join(possibles) or 'aucun'}")
    if entree.forme not in formes:
        raise ValueError(f"« {nom} » est une {entree.forme.replace('_', ' ')}, pas une {' ou '.join(formes)}. "
                         f"Pour cette clé : {', '.join(possibles) or 'aucun'}")
    return entree


def temperature(nom: str) -> Tuple[float, Comportement, str]:
    """La température d'une entrée « temperature_mesuree » : sa moyenne, ou un quantile écrit après 2 points
    (« cnl2_chambre_hiver:p90 »). Rend (la valeur, l'entrée, ce qu'elle est). Lève ValueError en disant quoi."""
    base, _deux_points, quantile = str(nom).partition(":")
    entree = lire(base, ("temperature_mesuree",))
    if not quantile:
        return entree.valeur, entree, "la moyenne"
    connus = dict(entree.quantiles)
    if quantile not in connus:
        raise ValueError(f"« {base} » n'a pas de « {quantile} ». Il a : moyenne (sans rien), "
                         f"{', '.join(connus) or 'aucun quantile'}")
    return connus[quantile], entree, f"le centile {quantile[1:]}"


def part_ouverte(entree: Comportement, t_exterieure_c: float, t_interieure_c: Optional[float] = None) -> float:
    """La part des fenêtres trouvées ouvertes à ces températures, par la loi logistique de l'entrée. Une loi
    « loi_t_interieure_exterieure » demande aussi la température opérative de la pièce."""
    if entree.forme == "loi_t_interieure_exterieure":
        if t_interieure_c is None:
            raise ValueError(f"« {entree.nom} » demande la température de la pièce")
        x = entree.a + entree.b * t_interieure_c + entree.c * t_exterieure_c
    else:
        x = entree.a + entree.b * t_exterieure_c
    return 1.0 / (1.0 + math.exp(-x))


def avertissement(entree: Comportement, usage: Optional[str]) -> Optional[str]:
    """Ce que le compte rendu doit dire quand l'entrée a été mesurée pour un autre usage que celui de l'étude."""
    if usage is None or usage in entree.usages:
        return None
    return (f"à savoir : « {entree.nom} » a été mesuré en {', '.join(entree.usages)}, et cette étude est un {usage} : "
            f"la valeur est transposée sans mesure qui la confirme [H]")


def dire(entree: Comportement) -> str:
    """La ligne du compte rendu qui cite l'entrée."""
    if entree.forme == "loi_t_exterieure":
        quoi = f"logit(p) = {entree.a:g} + {entree.b:g} × T extérieure"
    elif entree.forme == "loi_t_interieure_exterieure":
        quoi = f"logit(p) = {entree.a:g} + {entree.b:g} × T opérative de la pièce + {entree.c:g} × T extérieure"
    elif entree.forme == "part_d_etat_selon_canicule":
        quoi = f"{100 * entree.valeur:g} % les nuits ordinaires, {100 * entree.valeur_canicule:g} % les nuits de canicule"
    elif entree.forme == "temperature_mesuree":
        quoi = f"{entree.valeur:g} °C en moyenne"
    else:
        quoi = f"{100 * entree.valeur:g} %"
    essai = " (à l'essai)" if entree.a_l_essai else ""
    return f"comportement mesuré « {entree.nom} »{essai} : {quoi} ; {entree.domaine} ; {entree.citer()}"

"""Les maisons jumelles de Holzkirchen, les calculs EnergyPlus de la maison N2 : la chauffe constante, puis la phase
« occupants 1 » (`--phase occupants_1`, voir `OCCUPANTS_1` et la section « La phase occupants 1 » plus bas).

LA CHAUFFE CONSTANTE (la phase par défaut) :

Le plan du cas est `verification/maisons_jumelles/LISEZMOI.md` ; les 3 contrôles sans EnergyPlus sont dans
`verification/maisons_jumelles.py`, dont ce script reprend la lecture des classeurs, les phases, la description
géométrique et les ponts thermiques. LA SOURCE et sa licence sont dites là ; LES DONNÉES NE SONT PAS DANS LE DÉPÔT.

CE QUI EST JOUÉ : la phase de chauffe constante (07/12/2018 18:00 au 19/12/2018 09:00) [S : plan, partie 2], niveau
« tout connu », façon « besoin prédit » : la consigne de chaque niveau est la température mesurée heure par heure (la
moyenne des pièces pondérée par leur volume), Rayflect rend le chauffage. Les 3 premiers jours sont calculés mais
sortis du verdict [S : spéc. §6.1 ; plan, partie 6]. Les 2 critères [S : plan, partie 6] :
  - énergie de chauffage calculée / mesurée entre 0,90 et 1,10 ;
  - coefficient de déperdition tiré du calcul par la même régression que la mesure entre 96 et 118 W/K. La
    régression [S : « Brief Coheating Test Summary - Holzkirchen », documents annexes] : P / ΔT = HTC - A × S / ΔT,
    S le global horizontal ; 106,79 W/K pour N2 sur les données non moyennées, 111,72 sur les moyennes
    journalières. Elle est appliquée ici au pas horaire, sur la fenêtre du verdict [H : le résumé ne dit ni le pas ni
    les jours exacts], d'abord aux mesures (pour vérifier qu'elle redonne les 107 W/K de la source), puis au calcul.

POURQUOI PAS PAR UNE ÉTUDE (rayflect.etude) : écrit d'abord quand la maison n'y entrait pas sans être dénaturée (toit
plat, un seul U de mur, consigne constante). Depuis les tickets 20 à 25 (relu le 12/12/2026), l'étude sait dire le
toit à 2 pans sur combles chauffés et le châssis de toit, une hauteur par niveau, les baies une par une, les parois
couche par couche par orientation et par niveau, les ponts liaison par liaison, la cave à température horaire, la
consigne et l'albédo horaires. `releve_de_l_etude()` le dit clé par clé, avec ce qui manque encore : la porte, les
tableaux des baies, la masse des cloisons, le plancher couplé entre 2 niveaux chauffés, le chauffage horaire par
niveau, les masques donnés par leurs cotes. `etude_acceptee()` écrit une étude et la fait lire par
`rayflect.etude.lire` (elle n'emploie pas encore ces nouvelles clés). Le modèle reste construit ici par Honeybee et
par les fonctions de Rayflect au niveau le plus haut possible :
`rayflect.emetteur.retoucher` (le convecteur à 30 % rayonné, celui de l'étude), `rayflect.moteur.lancer`, la
découpe en postes de `rayflect.bilan`, la méthode des ponts thermiques de `rayflect.ponts_thermiques` (ΔU posé dans
les murs de la pièce) ; `AJOUTS` liste ce que le script pose lui-même.

LE MODÈLE [S : spéc. et documents annexes, sinon dit] :
  - 2 zones, le rez-de-chaussée (z de 0 à 3,18 m) et les combles sous toit à 30° (murs d'égout de 0,59 m, faîtage à
    6,745 m), en dimensions extérieures comme les ψ ; les cotes sont celles du contrôle 3 ;
  - les parois couche par couche du classeur (`01_Constructions_TwinHouses.xlsx`, lu ici) ; le toit, que le classeur
    ne donne pas en couches homogènes (chevrons), ramené au U du classeur 0,216 par un isolant équivalent [D] ;
  - les baies par type : la baie entière (cadre compris) en vitrage « simple système » de U = (Ug Ag + Uf Af + ψg lg)
    / A et de facteur solaire 0,602 × Ag / A [D : spéc. §3.5, tableau 2] ; tableau de baie de 0,15 m [H] ;
  - volets roulants baissés devant les 2 baies ouest du rez-de-chaussée [S : spéc. §3.15.7] ;
  - le plancher sur la cave : la température mesurée de la cave (moyenne des 2 sondes) heure par heure, Rse 0,04
    [S : classeur] ; les ponts vers la cave dans le U du plancher ;
  - infiltration 0,061 par heure sur 337 m³ [S : spéc. §3.2.1], répartie entre les zones par leur volume d'air
    (tableau 12) ; ventilation mécanique arrêtée [S : spéc. §6.1] ;
  - apports : les 10 brasseurs, 10 fois le canal des prises (`n2_sockets_elP` est « la somme des prises divisée par
    10 » [S : liste des canaux]), soit 300 W, répartis 7/10 au rez-de-chaussée et 3/10 aux combles, un brasseur par
    pièce [S : spéc. §5.2] ; variante `brasseurs_336` : 336 W constants [D : points du résumé d'essai, ticket 28] ;
  - chauffage : système idéal et convecteur rayonnant à 30 % [S : spéc. §3.10] ;
  - albédo du sol : mesuré heure par heure devant le séjour (canal `n2_downwards_SW_rad`) [S : plan, partie 4],
    variante à 0,23 jouée à côté ;
  - la météo : la station du site, écrite par `rayflect.io.meteo_mesuree.ecrire` (direct tiré du global et du
    diffus, infrarouge du ciel mesuré, horodatage en fin d'heure [S : contrôle 1], l'année complétée par ERA5 hors des
    heures mesurées, le calage de l'heure contrôlé) ; calcul du 01/11 au 19/12/2018, consigne à 21 °C avant la phase
    [S : spéc. §6.1, « preconditioning to a constant 21 °C »].

CE QUI N'EST PAS MODÉLISÉ, et pourquoi (voir aussi `NON_MODELISE`) : les masques lointains (les proches sont posés
depuis le 12/12/2026, mesurés sur le plan au 1:500, `OBSTACLES`) ; la trappe ouverte entre les niveaux (les 2
consignes sont imposées) ; la stratification ; le jour de dimensionnement ; la fenêtre basculée d'occupants 2.

LES AUTRES PHASES, ajoutées le 12/12/2026 : « occupants 2 » (`--phase occupants_2`, du 01/02/2019 10:30 au
01/03/2019 00:00, consignes par pièce, fenêtre et porte manœuvrées, trappe ouverte), jouée comme occupants 1 sans
recherche d'accident ; l'évolution libre de l'expérience étendue (`--phase evolution_libre`, du 26/05/2019 23:00 au
18/06/2019 7:00, aucun chauffage, mesures de `mesures_etendues/`), en température prédite seule, avec les critères
d'été proposés avant le calcul (`CRITERES_ETE`).

LA PHASE OCCUPANTS 1 (19/12/2018 09:00 au 01/02/2019 10:30) [S : plan, parties 2 et 6 ; spéc. §4.3, §6.1, §6.2] : le
modèle de la chauffe constante, et ce qui change dans la phase, le tout heure par heure depuis les mesures, sur un seul
calcul du 01/11/2018 au 01/02/2019 (la chauffe constante y sert de mise en température) :
  - la ventilation mécanique : par niveau, le débit soufflé MESURÉ (`n2_Vent_*_SUA_VFR`, ramené à 20 °C et
    1013,25 hPa, 1,204 kg/m³ [S : spéc. §3.8] ; EnergyPlus prend sa densité « Standard » à la pression de l'altitude,
    1,110 kg/m³, d'où le débit multiplié par 1,085 pour garder la masse), en ventilation équilibrée d'air du dehors
    (ZoneVentilation:DesignFlowRate), plus, en chaleur convective, la puissance électrique MESURÉE du ventilateur et du
    préchauffage de l'air soufflé (`*_SUA_fan_elP`, `*_SUA_IHS_elP`) : c'est la base depuis le 12/12/2026, décidée par le
    propriétaire du dépôt en connaissant le résultat. L'ancienne base, variante `soufflage_mesure`, apportait tout
    l'écart entre l'air soufflé MESURÉ (`*_SUA_AT`, après les ventilateurs [S : spéc. §6.1]) et le dehors : m cp
    (T soufflé - T dehors) [D]. L'infiltration de 0,061 par heure reste ;
  - les apports injectés mesurés par pièce (`n2_aroom_*_IHS_elP`), sommés par niveau, par les mêmes convecteurs, donc
    30 % rayonnés [S : spéc. §3.15.2 et §3.10] ;
  - les brasseurs : 10 fois le canal des prises, nul dans cette phase (une heure à 10 W lus) ; la trappe fermée
    (aucun échange) ;
  - couloir, entrée et escalier non chauffés [S : spéc. §3.9] : la température d'un niveau reste la moyenne de toutes
    ses pièces ; l'écart avec les seules pièces chauffées est chiffré, la variante `pieces_chauffees` le joue ;
  - 2 façons [S : spéc. §6.1] : « besoin prédit » (consigne = température mesurée du niveau) et « température
    prédite » (la puissance de chauffage mesurée du niveau injectée, 30 % rayonnée, aucune consigne après le début de
    la phase) ;
  - le verdict : la phase sans ses 3 premiers jours, et sans l'accident signalé par la source (§6.2, le profil
    « occupants 2 » lancé trop tôt), dont les bornes sont lues dans les mesures (`bornes_des_ecarts`).

Usage :
    python verification/maisons_jumelles_phases.py [dossier holzkirchen_annexe71] [dossier de sortie] [--phase P]
        [variante ...]
Phases : chauffe (défaut), occupants_1, occupants_2, evolution_libre. Variantes : albedo_023 (jouée d'office),
infiltration_004, convectif, une_zone, cave_moins_1k, pieces_chauffees et soufflage_mesure (phases à occupants ;
la seconde est l'ancienne base : tout le réchauffement mesuré de l'air soufflé vient de hors du modèle),
gaines_au_rdc (phases à occupants, diagnostic [H] : le réchauffement non électrique de l'air des combles est pris
au rez-de-chaussée), stratification (toutes phases :
consigne = température moyenne sur la hauteur, sondes du classeur « full2 »), echange_<m³/h> (chauffe : un échange
d'air entre les niveaux, débit sans source [H] ; echange_cooper : 8,4 m³/h, Cooper 1989), brasseurs_336 et
brasseurs_photos (chauffe : 336 W constants ; partage des brasseurs par leurs puissances probables [H]),
sans_masques (toutes phases : sans les obstacles du plan, la base jusqu'au 12/12/2026). Les variantes se composent
par « + » : soufflage_mesure+stratification. Les contrôles du partage entre niveaux (U × A par niveau du modèle
contre la description, gradient mesuré, chauffage par pièce, bilan par niveau) s'impriment à chaque lancement.

Variantes de l'enquête du 13/12/2026 (diagnostic, aucune dans la base ; LISEZMOI, partie 7, « Les fluxmètres, la
convection et la stratification ») : plafond_stratifie et parois_stratifiees (toutes phases : le plancher entre
niveaux, ou toutes les parois, voient l'air mesuré à leur hauteur et non la sonde à 110 cm), tirage_thermique (toute
l'infiltration entre au rez-de-chaussée et sort par les combles, cas limite [H]), convection_simple (coefficients
intérieurs constants d'EnergyPlus au lieu de TARP), convection_brassee (chauffe : 4 + 4 v, brasseurs en marche [H]),
murs_fluxmetres (les murs conduisent 1,28 fois plus, d'après les 2 fluxmètres du mur ouest [H : un seul mur]),
volet_cuisine_ouvert (le volet de la cuisine levé, selon le §3.6 et le tableau 17 de la spécification).
"""

from __future__ import annotations

import csv
import json
import math
import re
import sqlite3
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from rayflect.io import meteo_mesuree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import maisons_jumelles as mj  # noqa: E402

ANNEE = 2018
HEURES = 8760
JOURS_ECARTES = 3                                                  # [S : spéc. §6.1 ; plan, partie 6]
DEBUT_CALCUL = (11, 1)                                             # [H] 5 semaines de mise en température


@dataclass(frozen=True)
class Phase:
    """Une phase de l'expérience : ses bornes [S : plan, partie 2], la fin du calcul, et si le calcul passe le 31/12."""
    cle: str
    nom: str
    debut: datetime
    fin: datetime
    fin_du_calcul: tuple                                           # (mois, jour), inclus
    enjambe: bool = False                                          # le calcul va de 2018 à 2019
    annee: int = 2018                                              # l'année d'un calcul qui ne passe pas le 31/12
    debut_du_calcul: tuple = (11, 1)                               # (mois, jour) ; [H] 5 semaines de mise en température
    etendue: bool = False                                          # lue dans les mesures de l'expérience étendue
    profil_unique: bool = False                                    # un profil d'occupants : ses écarts se cherchent

    @property
    def debut_verdict(self) -> datetime:
        return self.debut + timedelta(days=JOURS_ECARTES)


_P = {p[0]: p for p in mj.PHASES}
CHAUFFE = Phase("chauffe", "chauffe constante", _P["chauffe constante"][1], _P["chauffe constante"][2], (12, 19))
OCCUPANTS_1 = Phase("occupants_1", "occupants 1", _P["occupants 1"][1], _P["occupants 1"][2], (2, 1), enjambe=True,
                    profil_unique=True)
OCCUPANTS_2 = Phase("occupants_2", "occupants 2", _P["occupants 2"][1], _P["occupants 2"][2], (2, 28), enjambe=True)
# L'évolution libre de l'expérience étendue [S : spéc. §4.8 et tableau 17 : 20 jours, fin le 18/06/2019 7:00, après la
# phase PRBS finie le 26/05/2019 22:20] ; la première heure entière après la fin des impulsions [D : mesures].
# Calcul du 01/04/2019, la consigne mesurée tenant la maison jusqu'au début de la phase [H].
EVOLUTION_LIBRE = Phase("evolution_libre", "évolution libre", datetime(2019, 5, 26, 23, 0), datetime(2019, 6, 18, 7, 0),
                        (6, 18), annee=2019, debut_du_calcul=(4, 1), etendue=True)
PHASES = {p.cle: p for p in (CHAUFFE, OCCUPANTS_1, OCCUPANTS_2, EVOLUTION_LIBRE)}
PHASE = _P["chauffe constante"]
DEBUT_PHASE, FIN_PHASE = CHAUFFE.debut, CHAUFFE.fin
DEBUT_VERDICT = CHAUFFE.debut_verdict
APPORTS_MESURES_KWH = {"occupants 1": 741.0, "occupants 2": 464.0}  # [S : plan, partie 2]
CHAUFFAGE_MESURE_PHASE_KWH = {"chauffe constante": 494.0, "occupants 1": 2676.0, "occupants 2": 1269.0}  # [S : partie 2]
CRITERES_OCCUPANTS = {"energie": (0.90, 1.10), "biais": 0.10, "cv": 0.30,          # [S : plan, partie 6]
                      "ecart_moyen_k": 1.0, "ecart_quadratique_k": 1.5, "htc": (0.90, 1.10)}
TOLERANCE_RETOUR_K = 0.5            # [H] l'accident finit quand chaque pièce est revenue à 0,5 K de sa consigne
CONSIGNE_LIBRE_C = -30.0            # [H] la consigne de la température prédite : jamais atteinte
RHO_STANDARD = 1.204                # kg/m³ à 20 °C et 1013,25 hPa [S : spéc. §3.8]
CP_AIR = 1005.0                     # J/(kg.K) [H : air sec]


def densite_standard_energyplus(altitude_m: float) -> float:
    """kg/m³ : la densité « Standard » d'EnergyPlus, à 20 °C, air sec, et à la pression standard DE L'ALTITUDE du
    lieu [S : EnergyPlus, StdBaroPress et PsyRhoAirFnPbTdbW], et non à 1013,25 hPa : 1,110 à 680 m."""
    pression = 101325.0 * (1.0 - 2.25577e-5 * altitude_m) ** 5.2559
    return pression / (287.042 * (20.0 + 273.15))


# Le débit à donner à EnergyPlus pour 1 m³/h normal mesuré : la même masse d'air [D].
DEBIT_POUR_ENERGYPLUS = RHO_STANDARD / densite_standard_energyplus(mj.ALTITUDE_M)
PIECES_CHAUFFEES = {"rdc": ("kitchen", "bed", "living", "bath", "dining"), "combles": ("child1", "child2")}  # [S : §3.9]
# Les apports injectés mesurés par pièce [S : spéc. §3.15.2 : la salle à manger n'en a pas, l'escalier et l'entrée non plus].
APPORTS = {"rdc": ("kitchen", "bed", "living", "corridor", "bath"), "combles": ("child1", "child2")}
# La ventilation par niveau : les bouches de soufflage et d'extraction [S : spéc. §3.8, tableau 13].
SOUFFLAGE = {"rdc": ("living",), "combles": ("child1", "child2")}
EXTRACTION = {"rdc": ("bath", "dining"), "combles": ("child1", "child2")}
# Le ventilateur de soufflage et le préchauffage de chaque niveau, avant la sonde de soufflage [S : spéc. §6.1].
ELECTRIQUE_DU_SOUFFLAGE = {"rdc": ("n2_Vent_living_SUA_fan_elP", "n2_Vent_living_SUA_IHS_elP"),
                           "combles": ("n2_Vent_child1_child2_SUA_fan_elP", "n2_Vent_child1_child2_SUA_IHS_elP")}
DEBITS_ECHANGE_M3_H = (50.0, 200.0, 800.0)                         # [H] la plage du ticket 26, sans source

# La stratification : les 4 sondes de chaque pièce, à 10, 110 et 170 cm du sol et à 10 cm sous le plafond (« -10 »)
# [S : classeur N2 « full2 », spéc. §3.13]. L'escalier n'a pas de sonde à 110 cm.
N2_FULL2_60 = mj.MESURES / "Experiment1 - open" / "Twin_house_N2_exp1_full2_60min.xlsx"
HAUTEURS_SONDES = ("010", "110", "170", "-10")
HAUTEUR_SOUS_PLAFOND_RDC = 2.60     # m [D : celle des cloisons du rez-de-chaussée dans `construire`]


def poids_des_hauteurs(hauteur_m: float) -> dict:
    """{sonde: poids} pour la température moyenne d'une pièce de hauteur constante : le profil est linéaire entre
    les sondes (0,1 ; 1,1 ; 1,7 ; h - 0,1 m) et constant au-delà, chaque sonde pèse la tranche qu'elle couvre [D]."""
    z = (0.1, 1.1, 1.7, hauteur_m - 0.1)
    if not z[2] < z[3]:
        raise ValueError(f"hauteur {hauteur_m} m : la sonde sous plafond doit être au-dessus de 1,7 m")
    tranches = [z[0] + (z[1] - z[0]) / 2, (z[1] - z[0]) / 2 + (z[2] - z[1]) / 2, (z[2] - z[1]) / 2 + (z[3] - z[2]) / 2,
                (z[3] - z[2]) / 2 + (hauteur_m - z[3])]
    return {s: t / hauteur_m for s, t in zip(HAUTEURS_SONDES, tranches)}


# Le rez-de-chaussée par tranches de hauteur ; les combles, sous la pente, à poids égaux [H : la hauteur y varie de
# l'égout au faîtage, la sonde « -10 » suit le plafond local].
POIDS_DES_HAUTEURS = {"rdc": poids_des_hauteurs(HAUTEUR_SOUS_PLAFOND_RDC), "combles": {s: 0.25 for s in HAUTEURS_SONDES}}


def colonnes_full2() -> list:
    return [f"n2_aroom_{p}_{h}_AT" for n in NIVEAUX.values() for p in n for h in HAUTEURS_SONDES
            if not (p == "stairs" and h == "110")]


def temperatures_stratifiees(full2: dict) -> dict:
    """{niveau: {instant: °C}} : la température moyenne de chaque pièce sur sa hauteur (POIDS_DES_HAUTEURS, sondes
    absentes retirées et poids renormés), puis le niveau pondéré par les pièces comme `temperatures_par_niveau`."""
    rendu = {n: {} for n in NIVEAUX}
    for t, ligne in full2.items():
        for niveau, pieces in NIVEAUX.items():
            par_piece = {}
            for p in pieces:
                valeurs = {h: ligne.get(f"n2_aroom_{p}_{h}_AT") for h in HAUTEURS_SONDES}
                poids = {h: w for h, w in POIDS_DES_HAUTEURS[niveau].items() if valeurs[h] is not None}
                if poids:
                    par_piece[p] = sum(valeurs[h] * w for h, w in poids.items()) / sum(poids.values())
            m = moyenne_ponderee({p: par_piece.get(p) for p in pieces}, POIDS)
            if m is not None:
                rendu[niveau][t] = m
    return rendu
CONSIGNE_AVANT_C = 21.0                                            # [S : spéc. §6.1]
CHAUFFAGE_MESURE_KWH = 494.0                                       # [S : plan, partie 2]
CRITERE_ENERGIE = (0.90, 1.10)                                     # [S : plan, partie 6]
CRITERE_HTC = (96.0, 118.0)                                        # [S : plan, partie 6]
HTC_SOURCE = (106.79, 111.72)                                      # non moyenné, journalier [S : résumé du coheating]

NIVEAUX = {"rdc": ("kitchen", "doorway", "bed", "living", "corridor", "bath", "dining"),   # [S : plans p. 1 et 2,
           "combles": ("child1", "child2", "stairs")}                                       # tableau 12]
# Le volume d'air de chaque pièce pèse sa température : au rez-de-chaussée, 2,60 m sous plafond partout (le tableau 12
# donne 164,00 m³ pour 63,06 m², 19,34 pour 7,44, 29,09 pour 11,19) [D] ; aux combles, le tableau ne donne que le
# total (151,72 m³ pour 84,06 m²) : le volume de chaque pièce est pris proportionnel à son aire [H].
POIDS = dict(mj.PIECES_M2)
VOLUME_AIR = {"rdc": 164.00 + 19.34 + 29.09, "combles": 151.72}   # m³ [S : spéc. tableau 12]
DEBIT_INFILTRATION_M3_H = mj.N_INFILTRATION * mj.VOLUME_AIR        # 0,061 × 337 [S : spéc. §3.2.1]
INFILTRATION_TRACEUR = 0.04                                        # 1/h, mesuré sur O5 [S : spéc. §3.2.2]
PART_DES_BRASSEURS = {"rdc": 7 / 10, "combles": 3 / 10}            # un brasseur par pièce, 7 + 3 pièces [S : spéc. §5.2]
# Le canal `sockets_elP` est « la somme des prises divisée par 10 (10 brasseurs pendant le coheating) » [S : liste des
# canaux de mesure] : les brasseurs font 10 fois le canal, 300 W. Lu à 30 W jusqu'au 12/12/2026 (ticket 28).
BRASSEURS_PAR_CANAL = 10
# Variante `brasseurs_photos` : les photos du coheating (documents annexes, `pictures\2018-12-10 CoHeating`) montrent
# au rez-de-chaussée 2 ventilateurs sur pied (séjour, salle à manger) et 5 de table, aux combles 2 sur pied et une
# colonne (escalier) ; à 45, 20 et 35 W [H : puissances de catalogue supposées], 190 W en bas et 125 W en haut.
PART_DES_BRASSEURS_PHOTOS = {"rdc": 190 / 315, "combles": 125 / 315}
BRASSEURS_336_W = 336.0             # constants, lus dans les points du résumé d'essai [D : enquête du ticket 28]
FIN_FENETRE_SOURCE = datetime(2018, 12, 17, 14, 0)                 # la fenêtre de la régression de la source [D : id.]
PART_RAYONNEE = 0.30                                               # [S : spéc. §3.10]
ALBEDO_HERBE = mj.ALBEDO                                           # 0,23 [S : spéc. §3.17]
SEUIL_ALBEDO_W_M2 = 50.0                                           # comme le contrôle 2 [H]

# Les cotes [S : maisons_jumelles, plans cotés] : x vers l'est, y vers le nord, z vers le haut, dimensions extérieures.
LX, LY = mj.L_NORD_SUD_FACADE, mj.L_EST_OUEST_FACADE
Z1 = mj.H_RDC                                                      # dessus de la dalle haute du rez-de-chaussée
ZE = Z1 + mj.H_EGOUT                                               # égout, au nu extérieur des murs nord et sud
ZF = Z1 + mj.H_FAITE                                               # faîtage
SOL_FINI_RDC = 0.22 + 0.14                                         # [S : coupe, plans p. 3]
SOL_FINI_COMBLES = Z1 + 0.10                                       # [S : coupe]
TABLEAU_M = 0.15                                                   # profondeur du tableau des baies [H : à demander]
ALLEGE_COMBLES = 0.83                                              # [H : celle du rez-de-chaussée]

# Les baies : (nom, type, façade, niveau, début le long de la façade vu du dehors depuis la gauche, z bas). Positions
# tirées des plans p. 1 et 2 (baie centrée dans sa pièce quand la cote manque) [D] ; hauteurs : linteaux alignés sur
# celui de la porte-fenêtre (2,37 m) [H, comme le contrôle 3].
Z_TYPE1_RDC = SOL_FINI_RDC + mj.H_ALLEGE
BAIES = (
    ("sud_porte_fenetre", 2, "sud", "rdc", 0.468, SOL_FINI_RDC),
    ("sud_sejour", 3, "sud", "rdc", 1.578, Z_TYPE1_RDC),
    ("sud_salle_a_manger", 1, "sud", "rdc", 7.270, Z_TYPE1_RDC),
    ("nord_chambre", 1, "nord", "rdc", 1.742, Z_TYPE1_RDC),
    ("ouest_cuisine", 1, "ouest", "rdc", 1.166, Z_TYPE1_RDC),
    ("ouest_sejour", 1, "ouest", "rdc", 5.981, Z_TYPE1_RDC),
    ("est_salle_de_bain", 1, "est", "rdc", 4.533, Z_TYPE1_RDC),
    ("ouest_enfant1", 1, "ouest", "combles", 4.533, SOL_FINI_COMBLES + ALLEGE_COMBLES),
    ("est_enfant2", 5, "est", "combles", 4.533, SOL_FINI_COMBLES),
)
VOLETS_BAISSES = ("ouest_cuisine", "ouest_sejour")                 # [S : spéc. §3.15.7 ; le §3.6 dit la cuisine
                                                                   # baissée seulement en « occupants 2 »]
PORTE = ("nord_porte", "nord", 5.182, SOL_FINI_RDC)                # u = L - x, porte centrée dans l'entrée [D]
CHASSIS_DE_TOIT = (2.40, 1.5)                                      # x ouest, y projeté du bas [H : plans p. 2]
VOLET = {"absorption": 0.32, "distance_m": 0.059}                  # [S : spéc. §3.6]
ABSORPTION_DEHORS, ABSORPTION_DEDANS = 0.23, 0.17                  # [S : spéc. §3.4]
ABSORPTION_TUILES = 0.6                                            # [H : à demander]
ABSORPTION_SOLS = 0.7                                              # [H : non mesurée, défaut d'EnergyPlus]
RSE_CAVE = 0.04                                                    # [S : classeur, feuille « floor »]
FACE_SUR_LA_CAVE = "rdc_plancher"                                  # le plancher du rez-de-chaussée (construire)

# Ce que le script pose lui-même, une ligne par ajout : le résultat du cas « ce que l'étude ne sait pas dire ».
AJOUTS = (
    "géométrie des combles sous toit à 30°, pignons et murs d'égout, châssis de toit : polyèdres Honeybee [S : plans]",
    "baies par type, à leur place sur chaque façade, U et g ramenés à la baie entière [D : spéc. tableau 2, §3.5]",
    "parois couche par couche du classeur, 6 murs différents, plafond et plancher [S : classeur]",
    "toit : isolant équivalent qui redonne U = 0,216 avec les chevrons [D : classeur, feuille « roof »]",
    "ponts thermiques liaison par liaison (contrôle 3), posés en ΔU dans les murs de chaque zone et dans le plancher "
    "pour ceux qui vont vers la cave [S : spéc. tableaux 6 à 11 ; méthode de rayflect.ponts_thermiques]",
    "masse des cloisons : briques de 24 et 11,5 cm au rez-de-chaussée, cloisons légères aux combles [S : classeur ; "
    "longueurs D : plans]",
    "plancher sur cave : température mesurée heure par heure (rayflect.exterieur.local_sous_le_plancher et "
    "texte_du_local) [S : mesures]",
    "consigne de chaque niveau : la température mesurée heure par heure, pondérée par les volumes (Schedule:File)",
    "brasseurs : 10 fois le canal des prises heure par heure, par niveau [S : mesures, liste des canaux ; partage "
    "S : spéc. §5.2]",
    "albédo du sol heure par heure (SurfaceProperty:GroundSurfaces, une par paroi extérieure) [S : mesures]",
    "infiltration : 0,061 par heure sur les 337 m³ de la source, et non sur le volume du modèle [S : spéc. §3.2.1]",
    "volets roulants baissés à l'ouest du rez-de-chaussée seulement, pas à la baie ouest des combles [S : §3.15.7]",
    "absorption intérieure 0,17 des murs et plafonds peints [S : spéc. §3.4]",
    "fichier météo écrit depuis la station par rayflect.io.meteo_mesuree, avec l'infrarouge du ciel mesuré "
    "[S : mesures] ; l'étude sait le citer ([lieu] meteo), pas l'écrire",
)
NON_MODELISE = (
    "masques au-delà de 70 m (moins de 2,7° au-dessus de l'horizon) ; les masques proches sont posés depuis le "
    "12/12/2026, mesurés sur le plan vectoriel (OBSTACLES), N2 et le nord déduits [D], sans flèche du nord lue",
    "la fenêtre basculée de la chambre 1 en occupants 2 : aucun débit d'ouvrant, faute de mesure (plan, partie 3)",
    "la trappe ouverte entre les niveaux : aucun débit entre zones ; les 2 consignes étant imposées, elle pèse sur "
    "le partage entre niveaux plus que sur le total",
    "la stratification : chaque zone est mélangée, sa consigne est la moyenne des sondes à 110 cm",
    "le caisson des volets roulants : compté comme le mur qui l'entoure [H, comme le contrôle 3]",
    "le volume d'air des zones : celui du modèle en dimensions extérieures (capacité de l'air, négligeable)",
)


# --------------------------------------------------------------------------------------------------------------
# L'enquête du 13/12/2026 sur le coefficient de déperdition et le partage entre niveaux : des variantes de diagnostic,
# aucune dans la base (LISEZMOI, partie 7, « Les fluxmètres, la convection et la stratification »).
# --------------------------------------------------------------------------------------------------------------
# `murs_fluxmetres` : les 2 fluxmètres du mur ouest du séjour (`n2_wallW_livingNh_HF`, `n2_wallW_livingSouth_HF`, face
# intérieure) et ses 2 températures de surface [S : classeur « full2 », liste des canaux] donnent une conductance de
# surface à surface 1,27 fois (chauffe constante) et 1,29 fois (occupants 1) celle de la même face du modèle sur les
# mêmes heures [D]. Appliqué à tous les murs extérieurs [H : un seul mur est mesuré, en 2 points].
FACTEUR_MURS_FLUXMETRES = 1.28
# `convection_brassee` : coefficient de convection intérieur imposé à toutes les faces, hc = 4 + 4 v [S : NF EN ISO
# 6946, annexe C, formule donnée pour une face extérieure ; H : employée dedans, brasseurs en marche], v = 0,14 m/s,
# la moyenne des 3 anémomètres de la porte entre séjour et couloir pendant la chauffe constante [S : `n2_door_airSpeed_*`
# du classeur « full2 » ; H : la vitesse le long des parois n'est pas mesurée].
VITESSE_BRASSEE_M_S = 0.14
CONVECTION_BRASSEE_W_M2K = 4.0 + 4.0 * VITESSE_BRASSEE_M_S
# `volet_cuisine_ouvert` : le volet de la cuisine n'est baissé qu'au début d'occupants 2 selon le §3.6 et le tableau
# 17 de la spécification ; le §3.15.7, suivi par la base, dit les 2 baies ouest du rez-de-chaussée toujours baissées.
VOLET_DE_LA_CUISINE = "ouest_cuisine"
# `tirage_thermique` : en hiver, trappe ouverte, l'air du dehors entre par le bas d'un bâtiment chauffé et sort par le
# haut [S : ASHRAE Handbook of Fundamentals 2021, chapitre 16, « Stack pressure » : le plan neutre sépare l'entrée de
# la sortie]. Cas limite joué [H] : toute l'infiltration (0,061 par heure sur 337 m³) entre au rez-de-chaussée, monte
# aux combles et en sort. Appui [S : spéc. tableau 1] : n50 du rez-de-chaussée seul 1,19 par heure contre 0,87 pour
# la maison, soit environ 8 dixièmes des fuites en bas [D : 1,19 × 196 m³ pour 0,87 × 337 m³, la trappe comprise].
PART_DU_TIRAGE = {"rdc": 1.0, "combles": 0.0}


def moyennes_par_hauteur(donnees: dict) -> dict:
    """{niveau: {sonde: {instant: °C}}} : la température du niveau à chaque hauteur de sonde (HAUTEURS_SONDES), les
    pièces pondérées par leur volume (POIDS), depuis le classeur « full2 ». L'escalier n'y a pas de sonde à 110 cm :
    celle du classeur principal la remplace [D]."""
    rendu = {n: {h: {} for h in HAUTEURS_SONDES} for n in NIVEAUX}
    for t, ligne in donnees["full2"].items():
        for niveau, pieces in NIVEAUX.items():
            for h in HAUTEURS_SONDES:
                valeurs = {p: ligne.get(f"n2_aroom_{p}_{h}_AT") for p in pieces}
                if h == "110" and "stairs" in valeurs and valeurs["stairs"] is None:
                    valeurs["stairs"] = donnees["n2"].get(t, {}).get("n2_aroom_stairs_110_AT")
                m = moyenne_ponderee(valeurs, POIDS)
                if m is not None:
                    rendu[niveau][h][t] = m
    return rendu


def transferts_de_stratification(donnees: dict, ua: dict, plafond_seul: bool) -> dict:
    """{niveau: {instant: W}} : ce que chaque niveau gagne (+) ou perd (-) de plus quand chaque paroi voit l'air
    MESURÉ à sa hauteur et non la sonde à 110 cm qui sert de consigne [S : sondes à 10, 110, 170 cm et 10 cm sous le
    plafond ; D : U × A du modèle (`ua_par_niveau_du_modele`) fois l'écart à la sonde à 110 cm].

    - le plancher entre niveaux : sous lui l'air à 10 cm du plafond du rez-de-chaussée, sur lui l'air à 10 cm du sol
      des combles ; ce que le rez-de-chaussée perd, les combles le gagnent ;
    - si `plafond_seul` est faux : le plancher sur cave voit l'air à 10 cm du sol ; les murs, les baies et la porte
      la moyenne sur la hauteur (POIDS_DES_HAUTEURS) ; le toit la moyenne des sondes à 110, 170 cm et sous le plafond
      [H : son pied est à 0,5 m du sol]."""
    par_hauteur = moyennes_par_hauteur(donnees)
    rendu = {n: {} for n in NIVEAUX}
    ua_plafond = ua["rdc"]["plafond ou plancher entre niveaux"]
    for t in par_hauteur["rdc"]["110"]:
        ecart = {}
        for n in NIVEAUX:
            v = {h: par_hauteur[n][h].get(t) for h in HAUTEURS_SONDES}
            if None in v.values():
                break
            ecart[n] = {"bas": v["010"] - v["110"], "haut": v["-10"] - v["110"],
                        "hauteur": sum(v[h] * w for h, w in POIDS_DES_HAUTEURS[n].items()) - v["110"],
                        "sous_le_toit": (v["110"] + v["170"] + v["-10"]) / 3.0 - v["110"]}
        else:
            monte = ua_plafond * (ecart["rdc"]["haut"] - ecart["combles"]["bas"])
            rendu["rdc"][t], rendu["combles"][t] = -monte, monte
            if plafond_seul:
                continue
            r, c = ua["rdc"], ua["combles"]
            rendu["rdc"][t] -= (r["plancher sur cave"] * ecart["rdc"]["bas"]
                                + (r["murs et ponts"] + r["baies"] + r.get("porte", 0.0)) * ecart["rdc"]["hauteur"])
            rendu["combles"][t] -= ((c["murs et ponts"] + c["baies"]) * ecart["combles"]["hauteur"]
                                    + c["toit"] * ecart["combles"]["sous_le_toit"])
    return rendu


def objets_d_une_puissance(nom: str, niveau: str, valeurs: list, sortie: Path) -> list:
    """Les objets EnergyPlus d'une puissance convective horaire de signe quelconque donnée au niveau : un planning
    d'EnergyPlus refuse le négatif, la part négative passe donc par un niveau de puissance de -1."""
    objets = []
    for suffixe, signe in (("plus", 1.0), ("moins", -1.0)):
        part = [max(signe * v, 0.0) + 0.0 for v in valeurs]                # + 0.0 : jamais « -0.0 » dans le fichier
        if max(part) <= 0.0:
            continue
        ecrire_planning(sortie / f"{nom}_{suffixe}_{niveau}.csv", part)
        objets += [f"Schedule:File,{nom}_{suffixe}_{niveau},mj_libre,{nom}_{suffixe}_{niveau}.csv,1,0,8760,Comma,No,60;",
                   f"OtherEquipment,{nom}_{suffixe}_{niveau},None,{niveau},{nom}_{suffixe}_{niveau},EquipmentLevel,"
                   f"{signe:.0f},,,0,0,0,0,{nom};"]
    return objets


# --------------------------------------------------------------------------------------------------------------
# Les mesures
# --------------------------------------------------------------------------------------------------------------
COLONNES_METEO = ("AmbientAirTemperature", "RelativeHumidity", "Pressure_Atmosphere", "Radiation_Global",
                  "Radiation_Diffuse", "RadiationIR_global", "WindDirection", "WindSpeed", "SnowHight")


CONSIGNES = ("living", "bed", "child1", "child2", "kitchen", "bath", "dining")   # les pièces à consigne [S : mesures]


def colonnes_n2() -> list:
    pieces = [p for n in NIVEAUX.values() for p in n]
    return ([f"n2_aroom_{p}_110_AT" for p in pieces] + [f"n2_aroom_{p}_heat_elP" for p in pieces]
            + ["n2_cellar_285_AT", "n2_cellar_285_AT2", "n2_downwards_SW_rad", "n2_sockets_elP"]
            + [f"n2_aroom_{p}_IHS_elP" for n in APPORTS.values() for p in n]
            + [f"n2_Vent_{p}_SUA_VFR" for n in SOUFFLAGE.values() for p in n]
            + [f"n2_Vent_{p}_SUA_AT" for n in SOUFFLAGE.values() for p in n]
            + [f"n2_Vent_{p}_EHA_VFR" for n in EXTRACTION.values() for p in n]
            + [c for n in ELECTRIQUE_DU_SOUFFLAGE.values() for c in n]
            + [f"Tset_{p}" for p in CONSIGNES] + ["n2_aroom_child1_win_pos", "n2_aroom_kitchen_door_pos"])


def hors_du_profil(ligne: dict) -> bool:
    """L'heure s'écarte du profil « occupants 1 » [S : spéc. §4.3] : consignes différentes d'une pièce à l'autre,
    fenêtre de la chambre 1 ouverte (`win_pos` > 0) ou porte de la cuisine fermée (`door_pos` < 1)."""
    consignes = {ligne.get(f"Tset_{p}") for p in CONSIGNES}
    fenetre, porte = ligne.get("n2_aroom_child1_win_pos"), ligne.get("n2_aroom_kitchen_door_pos")
    return len(consignes) > 1 or (fenetre or 0.0) > 0.0 or (porte if porte is not None else 1.0) < 1.0


def bornes_des_ecarts(n2: dict, phase: Phase) -> list:
    """Les écarts au profil dans la phase, lus dans les mesures : [(début, fin, consignes changées ?)], les heures qui
    finissent dans ]début, fin] étant écartées. Un écart va de sa première heure hors du profil jusqu'à la dernière
    heure où une pièce à consigne n'est pas encore revenue à TOLERANCE_RETOUR_K de sa consigne [H] ; un écart qui
    touche la fin de la phase s'arrête avec elle."""
    heures = sorted(t for t in n2 if phase.debut < t <= phase.fin)
    rendu, k = [], 0
    while k < len(heures):
        if not hors_du_profil(n2[heures[k]]):
            k += 1
            continue
        premier, consignes = heures[k], False
        while k < len(heures) and hors_du_profil(n2[heures[k]]):
            ligne = n2[heures[k]]
            consignes = consignes or len({ligne.get(f"Tset_{p}") for p in CONSIGNES}) > 1
            k += 1
        while k < len(heures):
            ligne = n2[heures[k]]
            if all(ligne.get(f"n2_aroom_{p}_110_AT") is not None and ligne.get(f"Tset_{p}") is not None
                   and abs(ligne[f"n2_aroom_{p}_110_AT"] - ligne[f"Tset_{p}"]) <= TOLERANCE_RETOUR_K for p in CONSIGNES):
                break
            k += 1
        fin = heures[k - 1] if k < len(heures) else phase.fin
        rendu.append((premier - timedelta(hours=1), fin, consignes))
    return rendu


def par_niveau(n2: dict, pieces: dict, gabarit: str) -> dict:
    """{niveau: {instant: somme des colonnes `gabarit`.format(pièce)}} ; une valeur absente compte 0 [S : spéc. §6.2,
    les trous de puissance et de débit sont mis à 0]."""
    return {niveau: {t: sum(ligne.get(gabarit.format(p)) or 0.0 for p in noms) for t, ligne in n2.items()}
            for niveau, noms in pieces.items()}


def ventilation_par_niveau(n2: dict) -> dict:
    """{niveau: {"debit": {t: m³/h normaux}, "soufflage": {t: °C}, "extraction": {t: m³/h}}} : le soufflage d'un niveau
    à plusieurs bouches est la moyenne de leurs températures pondérée par leurs débits [D]."""
    rendu = {}
    for niveau, bouches in SOUFFLAGE.items():
        debit, soufflage = {}, {}
        for t, ligne in n2.items():
            debits = [max(ligne.get(f"n2_Vent_{b}_SUA_VFR") or 0.0, 0.0) for b in bouches]
            temperatures = [ligne.get(f"n2_Vent_{b}_SUA_AT") for b in bouches]
            debit[t] = sum(debits)
            if None not in temperatures and sum(debits) > 0:
                soufflage[t] = sum(d * a for d, a in zip(debits, temperatures)) / sum(debits)
        rendu[niveau] = {"debit": debit, "soufflage": soufflage,
                         "extraction": par_niveau(n2, {niveau: EXTRACTION[niveau]}, "n2_Vent_{}_EHA_VFR")[niveau]}
    return rendu


def apport_de_l_air_souffle(debit_m3_h: float, soufflage_c, dehors_c) -> float:
    """W : ce que l'air soufflé apporte de plus que l'air du dehors au même débit, m cp (T soufflé - T dehors) [D] ;
    0 si une température manque."""
    if soufflage_c is None or dehors_c is None:
        return 0.0
    return debit_m3_h * RHO_STANDARD / 3600.0 * CP_AIR * (soufflage_c - dehors_c)


def par_instant(tableau: dict) -> dict:
    """{instant de fin d'heure: {colonne: valeur}} depuis un tableau de `maisons_jumelles.tableau`."""
    noms = [n for n in tableau if n != "DATE"]
    return {t: {n: tableau[n][i] for n in noms} for i, t in enumerate(tableau["DATE"])}


def moyenne_ponderee(valeurs: dict, poids: dict):
    """La moyenne des valeurs pondérée par les poids ; une valeur absente (None) sort du compte. None si aucune."""
    paires = [(v, poids[k]) for k, v in valeurs.items() if v is not None]
    total = sum(p for _, p in paires)
    return sum(v * p for v, p in paires) / total if total > 0 else None


def temperatures_par_niveau(n2: dict, niveaux: dict = None) -> dict:
    """{niveau: {instant: °C}} : les pièces du niveau (toutes, ou celles de `niveaux`) pondérées par leur volume
    (POIDS)."""
    niveaux = niveaux or NIVEAUX
    rendu = {n: {} for n in niveaux}
    for t, ligne in n2.items():
        for niveau, pieces in niveaux.items():
            m = moyenne_ponderee({p: ligne.get(f"n2_aroom_{p}_110_AT") for p in pieces}, POIDS)
            if m is not None:
                rendu[niveau][t] = m
    return rendu


def chauffage_mesure(n2: dict, debut: datetime, fin: datetime) -> dict:
    """kWh de chauffage mesurés par niveau, heures finissant dans ]debut, fin]."""
    rendu = {n: 0.0 for n in NIVEAUX}
    for t, ligne in n2.items():
        if debut < t <= fin:
            for niveau, pieces in NIVEAUX.items():
                rendu[niveau] += sum(ligne.get(f"n2_aroom_{p}_heat_elP") or 0.0 for p in pieces) / 1000.0
    return rendu


def albedo_horaire(n2: dict, meteo: dict) -> dict:
    """{instant: albédo} : descendant / global quand le global passe 50 W/m², sinon celui du jour (sommes) [H]."""
    jour = {}
    for t, ligne in n2.items():
        bas, g = ligne.get("n2_downwards_SW_rad"), (meteo.get(t) or {}).get("Radiation_Global")
        if bas is None or g is None or g <= 0:
            continue
        s = jour.setdefault((t - timedelta(minutes=1)).date(), [0.0, 0.0])
        s[0] += max(bas, 0.0)
        s[1] += g
    rendu = {}
    for t, ligne in n2.items():
        bas, g = ligne.get("n2_downwards_SW_rad"), (meteo.get(t) or {}).get("Radiation_Global")
        if bas is not None and g is not None and g > SEUIL_ALBEDO_W_M2:
            rendu[t] = min(max(bas / g, 0.0), 1.0)
            continue
        s = jour.get((t - timedelta(minutes=1)).date())
        if s and s[1] > 0:
            rendu[t] = min(max(s[0] / s[1], 0.0), 1.0)
    return rendu


# --------------------------------------------------------------------------------------------------------------
# Le fichier météo
# --------------------------------------------------------------------------------------------------------------
POINT_ERA5 = (47.85, 11.75)                                        # le point d'ERA5 demandé pour le complément


def instant_de_rang(rang: int, annee: int = ANNEE) -> datetime:
    """La fin de l'heure de rang `rang` (0 à 8 759), celle de la ligne de même rang du fichier météo."""
    return meteo_mesuree.instants_de_l_annee(annee)[rang]


def mesures_du_site(meteo: dict, albedo: dict) -> dict:
    """{fin d'heure: grandeurs de rayflect.io.meteo_mesuree} depuis le classeur horaire de la station : pression en hPa,
    neige en mm ramenée en cm (absente : 0), albédo mesuré devant le séjour, 0,23 quand il manque."""
    return {t: {"temperature_c": m.get("AmbientAirTemperature"), "humidite_pc": m.get("RelativeHumidity"),
                "pression_hpa": m.get("Pressure_Atmosphere"), "vent_m_s": m.get("WindSpeed"),
                "direction_deg": m.get("WindDirection"), "global_w_m2": m.get("Radiation_Global"),
                "diffus_w_m2": m.get("Radiation_Diffuse"), "ciel_w_m2": m.get("RadiationIR_global"),
                "neige_cm": max(m.get("SnowHight") or 0.0, 0.0) / 10.0, "albedo": albedo.get(t, ALBEDO_HERBE)}
            for t, m in meteo.items()}


def ecrire_la_meteo(meteo: dict, albedo: dict, sortie: Path, completer: bool = True, annee: int = ANNEE,
                    nom: str = "n2.epw"):
    """Le fichier météo de l'année `annee`, `sortie`/`nom`, par rayflect.io.meteo_mesuree : horodatage en fin d'heure
    [S : contrôle 1], complément ERA5 au POINT_ERA5 gardé dans `sortie`."""
    return meteo_mesuree.ecrire(
        mesures_du_site(meteo, albedo), sortie / nom, horodatage="fin", latitude=mj.LATITUDE,
        longitude=mj.LONGITUDE, altitude_m=mj.ALTITUDE_M, fuseau_h=mj.FUSEAU_H, annee=annee, nom_du_lieu="Holzkirchen N2",
        region="BY", pays="DEU", source="station du site (annexe 71)",
        attribution="IEA EBC annexe 71, mesures CC BY-SA 4.0", completer=completer, point_era5=POINT_ERA5, dossier=sortie)


def _de_2019(debut_de_l_heure: datetime) -> bool:
    """Dans un calcul qui passe le 31/12, une heure de janvier à juin est de 2019, les autres de 2018."""
    return debut_de_l_heure.month <= 6


def instants_du_calcul(phase: Phase) -> list:
    """Les 8 760 fins d'heure des lignes du fichier météo et des plannings. Un calcul qui passe le 31/12 lit un fichier
    dont janvier à juin sont de 2019 et le reste de 2018 : EnergyPlus le parcourt de novembre à février."""
    rendu = []
    for t in meteo_mesuree.instants_de_l_annee(ANNEE if phase.enjambe else phase.annee):
        rendu.append(t.replace(year=t.year + 1) if phase.enjambe and _de_2019(t - timedelta(hours=1)) else t)
    return rendu


def ecrire_la_meteo_de_la_phase(meteo: dict, albedo: dict, sortie: Path, phase: Phase, completer: bool = True):
    """`sortie`/n2.epw ; pour un calcul qui passe le 31/12, l'assemblage ligne à ligne des années 2018 et 2019 écrites
    chacune par rayflect.io.meteo_mesuree (janvier à juin de 2019). Rend le compte rendu de 2018, et celui de 2019."""
    if not phase.enjambe:
        return ecrire_la_meteo(meteo, albedo, sortie, completer, phase.annee), None
    from rayflect.io import meteo as epw

    de_2018 = ecrire_la_meteo(meteo, albedo, sortie, completer, 2018, "n2_2018.epw")
    de_2019 = ecrire_la_meteo(meteo, albedo, sortie, completer, 2019, "n2_2019.epw")
    lignes = {}
    for annee, fichier in ((2018, de_2018), (2019, de_2019)):
        texte = Path(fichier.chemin).read_text(encoding="utf-8").splitlines()
        lignes[annee] = (texte[:epw.LIGNES_D_EN_TETE], [ligne.split(",") for ligne in texte[epw.LIGNES_D_EN_TETE:]])
    assemblees = [lignes[2019 if _de_2019(t - timedelta(hours=1)) else 2018][1][rang]
                  for rang, t in enumerate(meteo_mesuree.instants_de_l_annee(2018))]
    epw.ecrire_epw(lignes[2018][0], assemblees, "station du site (annexe 71); janvier a juin 2019, juillet a decembre "
                   "2018; hors mesures: ERA5", sortie / "n2.epw")
    return de_2018, de_2019


# --------------------------------------------------------------------------------------------------------------
# Les parois
# --------------------------------------------------------------------------------------------------------------
CLASSEUR = Path("documents_annexes") / "02_Additional Documents" / "Materials and Constructions" / \
    "01_Constructions_TwinHouses.xlsx"
RSI_RSE = {"mur": (0.13, 0.04), "plancher": (0.17, 0.04)}          # [S : classeur]


def couches_du_classeur(chemin) -> dict:
    """{(feuille, rang du bloc): [(nom, épaisseur m, λ, ρ, c)]}, de l'intérieur (ou du dessus) vers le dehors."""
    rendu = {}
    for feuille in ("West", "East", "South", "North", "Int Walls", "ceiling", "floor"):
        rang, bloc = 0, None
        for ligne in mj.lire_xlsx(chemin, feuille):
            nom = (ligne.get("A") or "").strip()
            if nom == "Structure":
                bloc = []
                continue
            if bloc is None:
                continue
            if nom.startswith("Thermal resistance"):
                rendu[(feuille, rang)] = bloc
                rang, bloc = rang + 1, None
                continue
            try:
                d, k, rho, c = (float(ligne[x]) for x in ("B", "C", "E", "F"))
            except (KeyError, ValueError):
                continue                    # la ligne des unités, une couche d'épaisseur ou de λ absents
            if d > 0:
                bloc.append((nom.replace("\n", " "), d / 1000.0, k, rho, c))
    return rendu


def toit_du_classeur() -> list:
    """Le toit, du dessous vers le dehors : plaque de plâtre, isolant équivalent (laine et chevrons), voligeage,
    tuiles [S : classeur, feuille « roof »]. L'isolant équivalent redonne le U du classeur, 0,216, avec Rsi 0,10 et
    Rse 0,04 [H : NF EN ISO 6946, flux montant] ; les lames d'air ventilées sont dans cet équivalent [D]."""
    platre, volige, tuiles = (0.0125, 0.25, 900.0, 1000.0), (0.018, 0.13, 500.0, 1600.0), (0.010, 0.7, 2000.0, 1000.0)
    autres = sum(d / k for d, k, _, _ in (platre, volige, tuiles))
    r_isolant = 1.0 / 0.216 - 0.10 - 0.04 - autres
    return [("plaque de platre", *platre), ("laine et chevrons, equivalent", 0.18, 0.18 / r_isolant, 60.0, 900.0),
            ("voligeage", *volige), ("tuiles", *tuiles)]


def u_des_couches(couches: list, rsi: float, rse: float) -> float:
    return 1.0 / (rsi + rse + sum(d / k for _, d, k, _, _ in couches))


def avec_delta_u(couches: list, delta_u: float, rsi: float, rse: float) -> list:
    """Les couches avec l'isolant (la couche de plus faible λ) changé pour que U gagne `delta_u` [D]."""
    if abs(delta_u) < 1e-9:
        return list(couches)
    u = u_des_couches(couches, rsi, rse)
    if u + delta_u <= 0:
        raise ValueError(f"ΔU = {delta_u:.3f} rendrait U négatif")
    k_min = min(range(len(couches)), key=lambda i: couches[i][2])
    nom, d, k, rho, c = couches[k_min]
    r_isolant = d / k - (1.0 / u - 1.0 / (u + delta_u))
    if r_isolant <= 0:
        raise ValueError(f"ΔU = {delta_u:.3f} demande plus que la résistance de l'isolant")
    rendu = list(couches)
    rendu[k_min] = (nom, d, d / r_isolant, rho, c)
    return rendu


def zones_du_pont(libelle: str) -> list:
    """[(zone, part)] d'un pont de `maisons_jumelles.description` : « cave » va au plancher du rez-de-chaussée [H]."""
    part_rdc = mj.H_RDC / (mj.H_RDC + mj.H_EGOUT)
    if libelle.startswith("angles"):
        return [("rdc", part_rdc), ("combles", 1.0 - part_rdc)]
    if "vers la cave" in libelle or "sur dalle" in libelle or libelle.startswith("poteaux"):
        return [("cave", 1.0)]
    if libelle.startswith(("mur-plancher", "mur-plafond", "pose porte")):
        return [("rdc", 1.0)]
    if libelle.startswith(("égout", "rive", "faîtage")):
        return [("combles", 1.0)]
    if libelle == "pose baie type 1, ouest":
        return [("rdc", 2 / 3), ("combles", 1 / 3)]                # 2 au rez-de-chaussée, 1 aux combles, identiques
    if libelle == "pose baie type 5, est":
        return [("combles", 1.0)]
    if libelle.startswith("pose baie"):
        return [("rdc", 1.0)]
    raise ValueError(f"pont sans zone : {libelle}")


def ponts_par_zone() -> dict:
    """{"rdc", "combles", "cave": W/K} : les ψ L et χ de la description du contrôle 3, sans facteur b [D]."""
    rendu = {"rdc": 0.0, "combles": 0.0, "cave": 0.0}
    for groupe, libelle, q, _u, v, _s, _cave in mj.description(mj.U_CLASSEUR):
        if groupe.startswith("ponts"):
            for zone, part in zones_du_pont(libelle):
                rendu[zone] += q * v * part
    return rendu


# --------------------------------------------------------------------------------------------------------------
# Le modèle Honeybee
# --------------------------------------------------------------------------------------------------------------
def _point(facade: str, u: float, z: float):
    """Le point à `u` du bord gauche de la façade vu du dehors, à la hauteur z."""
    from ladybug_geometry.geometry3d import Point3D

    return {"sud": Point3D(u, 0.0, z), "nord": Point3D(LX - u, LY, z), "ouest": Point3D(0.0, LY - u, z),
            "est": Point3D(LX, u, z)}[facade]


def _rectangle(facade: str, u0: float, u1: float, z0: float, z1: float):
    from ladybug_geometry.geometry3d import Face3D

    return Face3D([_point(facade, u0, z0), _point(facade, u1, z0), _point(facade, u1, z1), _point(facade, u0, z1)])


def _longueur(facade: str) -> float:
    return LX if facade in ("sud", "nord") else LY


def baie_entiere(type_: int) -> tuple:
    """(U, g, transmission lumineuse) de la baie entière, cadre compris [D : spéc. tableau 2, §3.5, tableau 5]."""
    larg, haut, verre, bord, cadre = mj.BAIES[type_]
    aire = larg * haut
    return (verre * mj.UG + cadre * mj.UF + bord * mj.PSI_G) / aire, 0.602 * verre / aire, 0.803 * verre / aire


# --------------------------------------------------------------------------------------------------------------
# Les masques proches, mesurés sur le plan vectoriel « ExternalShading_TwinHouses_Annex71.pdf » (1:500) et sa version
# du 04/04/2019 pour l'expérience étendue [S : plan ; positions D : relevées le 12/12/2026 dans le contenu du PDF].
# Repère de la page non tournée, en points : x vers le nord, y vers l'ouest [D : N2 est le pavillon carré de 58 pt
# sans étiquette de hauteur, au sud-est du site ; voir le LISEZMOI, partie 7, « Les masques proches »].
# --------------------------------------------------------------------------------------------------------------
ECHELLE_PLAN_M_PT = 0.5 * 25.4 / 72.0          # 1:500 : 0,17639 m par point ; la maison y fait 58,0 pt = 10,23 m [D]
N2_SUD_PT, N2_OUEST_PT = 247.7, 272.2          # le coin sud-ouest de N2 sur la page [D]
DEBUT_ETENDUE = datetime(2019, 3, 1)           # le bâtiment d'essai neuf n'est dessiné que pour l'expérience étendue
# (nom, x sud, x nord, y est, y ouest, hauteur à l'égout, hauteur au faîtage, faîtage selon « x » ou « y » ou None,
# depuis le) ; hauteurs en m au-dessus du sol [S : étiquettes du plan] ; rampe : toit monté de 0 à 3,0 m vers le nord.
OBSTACLES = (
    ("tour_sud", 135.7, 156.4, 210.5, 228.2, 5.3, 5.3, None, None),
    ("rampe_sud", 167.0, 200.0, 214.0, 222.0, 0.0, 3.0, "rampe", None),
    ("abri_nord_est", 324.6, 340.0, 213.8, 224.9, 2.3, 2.3, None, None),
    ("o5", 129.5, 187.7, 423.8, 481.9, 4.0, 6.7, "y", None),
    ("appentis_o5", 164.2, 187.5, 389.2, 423.8, 2.3, 2.3, None, None),
    ("pavillon_ouest", 262.0, 303.0, 424.0, 459.0, 2.3, 2.3, None, None),
    ("pavillon_ouest_milieu", 274.5, 291.6, 424.0, 459.0, 3.8, 3.8, None, None),
    ("pavillon_nord_ouest", 392.5, 428.0, 424.5, 459.0, 2.0, 3.8, "x", None),
    ("long_pan_nord_ouest", 419.0, 432.0, 377.0, 413.0, 2.6, 2.6, None, None),
    ("halle_ouest", 277.0, 337.0, 530.0, 597.0, 6.8, 7.3, "x", None),
    ("halle_ouest_nord", 337.0, 358.0, 530.0, 597.0, 5.5, 5.5, None, None),
    ("essai_neuf", 247.5, 277.0, 540.4, 578.9, 3.4, 3.4, None, DEBUT_ETENDUE),
)


def _vers_le_modele(x_pt: float, y_pt: float) -> tuple:
    """Un point de la page vers le repère du modèle (x vers l'est, y vers le nord, origine au coin sud-ouest)."""
    return ((N2_OUEST_PT - y_pt) * ECHELLE_PLAN_M_PT, (x_pt - N2_SUD_PT) * ECHELLE_PLAN_M_PT)


def faces_d_obstacle(xs: float, xn: float, ye: float, yo: float, egout: float, faite: float, faitage) -> list:
    """Les faces (listes de points x, y, z du modèle) d'un pavé, d'un pavé à 2 pans ou d'une rampe."""
    (x0, y0), (x1, y1) = _vers_le_modele(xs, ye), _vers_le_modele(xn, yo)
    xo, xe = min(x0, x1), max(x0, x1)                  # ouest, est (m)
    ys, yn = min(y0, y1), max(y0, y1)                  # sud, nord (m)
    if faitage == "rampe":                             # monte du sud (0) au nord (faite)
        return [[(xo, ys, 0.0), (xe, ys, 0.0), (xe, yn, faite), (xo, yn, faite)],
                [(xo, yn, 0.0), (xe, yn, 0.0), (xe, yn, faite), (xo, yn, faite)],
                [(xo, ys, 0.0), (xo, yn, 0.0), (xo, yn, faite)], [(xe, ys, 0.0), (xe, yn, 0.0), (xe, yn, faite)]]
    murs = [[(xo, ys, 0.0), (xe, ys, 0.0), (xe, ys, egout), (xo, ys, egout)],
            [(xe, ys, 0.0), (xe, yn, 0.0), (xe, yn, egout), (xe, ys, egout)],
            [(xe, yn, 0.0), (xo, yn, 0.0), (xo, yn, egout), (xe, yn, egout)],
            [(xo, yn, 0.0), (xo, ys, 0.0), (xo, ys, egout), (xo, yn, egout)]]
    if faitage is None or faite <= egout:
        return murs + [[(xo, ys, egout), (xe, ys, egout), (xe, yn, egout), (xo, yn, egout)]]
    if faitage == "y":                                 # faîtage est-ouest (le long du « y » de la page)
        ym = (ys + yn) / 2.0
        return murs + [[(xo, ys, egout), (xe, ys, egout), (xe, ym, faite), (xo, ym, faite)],
                       [(xo, yn, egout), (xe, yn, egout), (xe, ym, faite), (xo, ym, faite)],
                       [(xo, ys, egout), (xo, yn, egout), (xo, ym, faite)],
                       [(xe, ys, egout), (xe, yn, egout), (xe, ym, faite)]]
    xm = (xo + xe) / 2.0                               # faîtage nord-sud
    return murs + [[(xo, ys, egout), (xo, yn, egout), (xm, yn, faite), (xm, ys, faite)],
                   [(xe, ys, egout), (xe, yn, egout), (xm, yn, faite), (xm, ys, faite)],
                   [(xo, ys, egout), (xe, ys, egout), (xm, ys, faite)],
                   [(xo, yn, egout), (xe, yn, egout), (xm, yn, faite)]]


def masques_proches(phase: "Phase") -> list:
    """Les obstacles du plan en ombres Honeybee (non rattachées), ceux de la phase seulement."""
    from honeybee.shade import Shade
    from ladybug_geometry.geometry3d import Face3D, Point3D

    ombres = []
    for nom, xs, xn, ye, yo, egout, faite, faitage, depuis in OBSTACLES:
        if depuis is not None and phase.debut < depuis:
            continue
        for k, points in enumerate(faces_d_obstacle(xs, xn, ye, yo, egout, faite, faitage)):
            ombres.append(Shade(f"masque_{nom}_{k}", Face3D([Point3D(*p) for p in points])))
    return ombres


def construire(dossier_donnees: Path, variante: str) -> tuple:
    """Le modèle et ce qu'il faut en dire : (modèle, {zone: surfaces extérieures}, {zone: m² de plancher})."""
    from honeybee.aperture import Aperture
    from honeybee.boundarycondition import Outdoors
    from honeybee.door import Door
    from honeybee.face import Face
    from honeybee.model import Model
    from honeybee.room import Room
    from honeybee_energy.boundarycondition import OtherSideTemperature
    from honeybee_energy.construction.opaque import OpaqueConstruction
    from honeybee_energy.construction.window import WindowConstruction
    from honeybee_energy.construction.windowshade import WindowConstructionShade
    from honeybee_energy.internalmass import InternalMass
    from honeybee_energy.material.glazing import EnergyWindowMaterialSimpleGlazSys
    from honeybee_energy.material.opaque import EnergyMaterial
    from honeybee_energy.material.shade import EnergyWindowMaterialShade
    from ladybug_geometry.geometry3d import Face3D, Point3D

    couches = couches_du_classeur(dossier_donnees / CLASSEUR)
    ponts = ponts_par_zone()

    def opaque(nom, de_dehors_vers_dedans, dehors=ABSORPTION_DEHORS, dedans=ABSORPTION_DEDANS):
        materiaux = []
        for k, (n, d, lam, rho, c) in enumerate(de_dehors_vers_dedans):
            absorption = dehors if k == 0 else dedans if k == len(de_dehors_vers_dedans) - 1 else 0.7
            ident = re.sub(r"[^A-Za-z0-9_]", "_", f"{nom}_{k}_{n}")[:90]
            materiaux.append(EnergyMaterial(ident, d, lam, rho, c, solar_absorptance=absorption))
        return OpaqueConstruction(nom, materiaux)

    def mur(cle, zone, aire_murs):
        rsi, rse = RSI_RSE["mur"]
        delta = ponts[zone] / aire_murs if aire_murs > 0 else 0.0
        posees = avec_delta_u(couches[cle], delta, rsi, rse)
        if _a(variante, "murs_fluxmetres"):
            # Chaque couche conduit FACTEUR_MURS_FLUXMETRES fois plus : la sonde placée dans le mur mesuré garde le
            # partage de l'écart de température du classeur (0,47 pour 0,47), c'est donc tout le mur qui est changé [D].
            posees = [(n, d, lam * FACTEUR_MURS_FLUXMETRES, rho, c) for n, d, lam, rho, c in posees]
        return opaque(f"{cle[0]}_{cle[1]}_{zone}".replace(" ", "_"), list(reversed(posees)))

    # Les faces opaques de chaque zone : (identifiant, géométrie, clé de couches)
    zr, faces_rdc, faces_co = Z1, [], []
    rdc_murs = {"sud": ("South", 0), "nord": ("North", 0), "ouest": ("West", 0), "est": ("East", 0)}
    x_allege0, x_allege1 = 1.578, 1.578 + mj.BAIES[3][0]
    z_allege0, z_allege1 = SOL_FINI_RDC, Z_TYPE1_RDC
    for facade in ("nord", "ouest", "est"):
        faces_rdc.append((f"rdc_{facade}", _rectangle(facade, 0.0, _longueur(facade), 0.0, zr), rdc_murs[facade]))
    # Le mur sud en 5 morceaux : l'allège de la baie du séjour a sa propre composition [S : classeur, « South » 2e bloc].
    faces_rdc += [("rdc_sud_ouest", _rectangle("sud", 0.0, x_allege0, 0.0, zr), ("South", 0)),
                  ("rdc_sud_bas", _rectangle("sud", x_allege0, x_allege1, 0.0, z_allege0), ("South", 0)),
                  ("rdc_sud_allege", _rectangle("sud", x_allege0, x_allege1, z_allege0, z_allege1), ("South", 1)),
                  ("rdc_sud_milieu", _rectangle("sud", x_allege0, x_allege1, z_allege1, zr), ("South", 0)),
                  ("rdc_sud_est", _rectangle("sud", x_allege1, LX, 0.0, zr), ("South", 0))]
    pignon_o = Face3D([Point3D(0, LY, Z1), Point3D(0, 0, Z1), Point3D(0, 0, ZE), Point3D(0, LY / 2, ZF),
                       Point3D(0, LY, ZE)])
    pignon_e = Face3D([Point3D(LX, 0, Z1), Point3D(LX, LY, Z1), Point3D(LX, LY, ZE), Point3D(LX, LY / 2, ZF),
                       Point3D(LX, 0, ZE)])
    faces_co += [("co_sud", _rectangle("sud", 0.0, LX, Z1, ZE), ("South", 2)),
                 ("co_nord", _rectangle("nord", 0.0, LX, Z1, ZE), ("North", 1)),
                 ("co_ouest", pignon_o, ("West", 0)), ("co_est", pignon_e, ("East", 0))]
    aire_baies = {"rdc": 0.0, "combles": 0.0}
    for _n, t, _f, niveau, _u, _z in BAIES:
        aire_baies[niveau] += mj.BAIES[t][0] * mj.BAIES[t][1]
    aire_baies["rdc"] += mj.PORTE[0] * mj.PORTE[1]
    aire_murs = {"rdc": sum(f[1].area for f in faces_rdc) - aire_baies["rdc"],
                 "combles": sum(f[1].area for f in faces_co) - aire_baies["combles"]}

    def face(ident, geo, cle, zone):
        f = Face(ident, geo, boundary_condition=Outdoors())
        f.properties.energy.construction = mur(cle, zone, aire_murs[zone])
        return f

    faces = {"rdc": [face(i, g, c, "rdc") for i, g, c in faces_rdc],
             "combles": [face(i, g, c, "combles") for i, g, c in faces_co]}
    # Le plancher sur la cave, les ponts vers la cave dans son U ; le plafond entre les niveaux ; le toit.
    rsi, rse = RSI_RSE["plancher"]
    plancher = Face("rdc_plancher", Face3D([Point3D(0, 0, 0), Point3D(0, LY, 0), Point3D(LX, LY, 0), Point3D(LX, 0, 0)]),
                    boundary_condition=OtherSideTemperature(18.0, 1.0 / RSE_CAVE))
    plancher.properties.energy.construction = opaque(
        "plancher_sur_cave", avec_delta_u(couches[("floor", 0)], ponts["cave"] / (LX * LY), rsi, rse)[::-1],
        dehors=0.7, dedans=ABSORPTION_SOLS)
    plafond = Face("rdc_plafond", Face3D([Point3D(0, 0, Z1), Point3D(LX, 0, Z1), Point3D(LX, LY, Z1), Point3D(0, LY, Z1)]))
    plafond.properties.energy.construction = opaque("plafond_rdc", couches[("ceiling", 0)], dehors=ABSORPTION_SOLS)
    sol_combles = Face("co_plancher", Face3D([Point3D(0, 0, Z1), Point3D(0, LY, Z1), Point3D(LX, LY, Z1),
                                              Point3D(LX, 0, Z1)]))
    # Les mêmes matériaux dans l'ordre inverse : EnergyPlus le demande à une paroi entre 2 zones.
    sol_combles.properties.energy.construction = OpaqueConstruction(
        "plancher_combles", list(reversed(plafond.properties.energy.construction.materials)))
    toit = opaque("toit", toit_du_classeur()[::-1], dehors=ABSORPTION_TUILES)
    pan_sud = Face("co_toit_sud", Face3D([Point3D(0, 0, ZE), Point3D(LX, 0, ZE), Point3D(LX, LY / 2, ZF),
                                          Point3D(0, LY / 2, ZF)]), boundary_condition=Outdoors())
    pan_nord = Face("co_toit_nord", Face3D([Point3D(LX, LY, ZE), Point3D(0, LY, ZE), Point3D(0, LY / 2, ZF),
                                            Point3D(LX, LY / 2, ZF)]), boundary_condition=Outdoors())
    for pan in (pan_sud, pan_nord):
        pan.properties.energy.construction = toit
    faces["rdc"] += [plancher, plafond]
    faces["combles"] += [sol_combles, pan_sud, pan_nord]

    # Les baies, la porte d'entrée et le châssis de toit
    # Le tablier baissé : opaque, réfléchit ce qu'il n'absorbe pas [S : absorption 0,32] ; épaisseur, λ [H].
    volet = EnergyWindowMaterialShade("volet_roulant", thickness=0.01, solar_transmittance=0.0,
                                      solar_reflectance=1.0 - VOLET["absorption"], visible_transmittance=0.0,
                                      visible_reflectance=1.0 - VOLET["absorption"], infrared_transmittance=0.0,
                                      emissivity=0.9, conductivity=0.1, distance_to_glass=VOLET["distance_m"],
                                      opening_multiplier=0.0)
    # Honeybee 1.x n'écrit pas le champ « distance to glass » de WindowMaterial:Shade : ses champs suivants glissent
    # d'un rang (vu le 12/12/2026). La distance passe donc par le multiplicateur du haut, les autres restent à 0.
    volet.top_opening_multiplier = VOLET["distance_m"]
    vitrages = {}
    for t in mj.BAIES:
        u, g, tl = baie_entiere(t)
        vitrages[t] = WindowConstruction(f"baie_type{t}", [EnergyWindowMaterialSimpleGlazSys(f"verre_type{t}", u, g, tl)])
    hotes = {f.identifier: f for f in faces["rdc"] + faces["combles"]}
    for nom, t, facade, niveau, u0, z0 in BAIES:
        larg, haut = mj.BAIES[t][:2]
        hote = hotes[("rdc_" if niveau == "rdc" else "co_") + facade] if facade != "sud" else \
            hotes["rdc_sud_ouest" if t == 2 else "rdc_sud_milieu" if t == 3 else "rdc_sud_est"]
        baie = Aperture(f"{niveau}_baie_{nom}", _rectangle(facade, u0, u0 + larg, z0, z0 + haut))
        baie.properties.energy.construction = vitrages[t]
        if nom in VOLETS_BAISSES and not (nom == VOLET_DE_LA_CUISINE and _a(variante, "volet_cuisine_ouvert")):
            baie.properties.energy.construction = WindowConstructionShade(
                f"baie_type{t}_volet_baisse", vitrages[t], volet, "Exterior", "AlwaysOn")
        baie.extruded_border(TABLEAU_M)
        hote.add_aperture(baie)
    porte_nom, facade, u0, z0 = PORTE
    porte = Door(f"rdc_{porte_nom}", _rectangle(facade, u0, u0 + mj.PORTE[0], z0, z0 + mj.PORTE[1]))
    porte.properties.energy.construction = opaque(
        "porte_entree", [("porte", 0.072, 0.072 / 0.89, 500.0, 1600.0)])          # R 0,89 [S : classeur] ; ρ, c [H]
    hotes["rdc_nord"].add_door(porte)
    x0, y0 = CHASSIS_DE_TOIT
    larg, pente = mj.BAIES[4][1], mj.BAIES[4][0]
    s0 = y0 / math.cos(mj.PENTE)
    coins = [(x0, s0), (x0 + larg, s0), (x0 + larg, s0 + pente), (x0, s0 + pente)]
    chassis = Aperture("combles_baie_chassis_de_toit", Face3D(
        [Point3D(x, s * math.cos(mj.PENTE), ZE + s * math.sin(mj.PENTE)) for x, s in coins]))
    chassis.properties.energy.construction = vitrages[4]
    pan_sud.add_aperture(chassis)

    rdc, combles = Room("rdc", faces["rdc"]), Room("combles", faces["combles"])
    plafond.set_adjacency(sol_combles)
    # La masse des cloisons : une demi-épaisseur, exposée des 2 côtés (aire doublée) [D].
    cloisons = couches[("Int Walls", 1)], couches[("Int Walls", 0)], couches[("Int Walls", 2)]
    longueurs = (mj.MURS_EPAIS, mj.MURS_MINCES)
    for k, (epaisse, longueur) in enumerate(zip(cloisons[:2], longueurs)):
        moitie = [(n, d / 2.0 if j == 1 else d, lam, rho, c) for j, (n, d, lam, rho, c) in enumerate(epaisse[:2])]
        rdc.properties.energy.add_internal_mass(InternalMass(
            f"rdc_cloisons_{k}", opaque(f"demi_cloison_rdc_{k}", moitie[::-1], dehors=0.7), 2 * longueur * 2.60))
    legere = cloisons[2]
    moitie = legere[:2] + [(legere[2][0], legere[2][1] / 2.0, *legere[2][2:])]
    combles.properties.energy.add_internal_mass(InternalMass(
        "co_cloisons", opaque("demi_cloison_combles", moitie[::-1], dehors=0.7), 2 * AIRE_CLOISONS_COMBLES))
    modele = Model("maison_n2", rooms=[rdc, combles], tolerance=0.001)
    exterieures = {}
    for piece in (rdc, combles):
        noms = []
        for f in piece.faces:
            if isinstance(f.boundary_condition, Outdoors):
                noms.append((f.identifier, f.tilt))
                noms += [(a.identifier, f.tilt) for a in f.apertures] + [(d.identifier, f.tilt) for d in f.doors]
        exterieures[piece.identifier] = noms
    return modele, exterieures


FILMS = {"Wall": (0.13, 0.04), "RoofCeiling": (0.10, 0.04), "Floor": (0.17, 0.04)}   # m².K/W [S : classeur]


def ua_par_niveau_du_modele(modele) -> dict:
    """{niveau: {poste: W/K}} du modèle Honeybee construit : U = 1 / (Rsi + R + Rse) des couches posées (ponts
    compris dans les murs et le plancher), U de la baie entière pour les vitrages ; le plafond entre niveaux à part
    (Rsi des 2 côtés, 0,10) [D]."""
    rendu = {}
    for piece in modele.rooms:
        p = rendu.setdefault(piece.identifier, {})
        for f in piece.faces:
            limite = f.boundary_condition.name
            rsi, rse = FILMS[f.type.name]
            r = f.properties.energy.construction.r_value
            opaque = f.area - sum(a.area for a in f.apertures) - sum(d.area for d in f.doors)
            if limite == "Surface":
                poste, u = "plafond ou plancher entre niveaux", 1.0 / (0.10 + r + 0.10)
            elif limite == "OtherSideTemperature":
                poste, u = "plancher sur cave", 1.0 / (rsi + r + rse)
            else:
                poste, u = ("toit" if f.type.name == "RoofCeiling" else "murs et ponts"), 1.0 / (rsi + r + rse)
            p[poste] = p.get(poste, 0.0) + u * opaque
            for a in f.apertures:
                vitrage = a.properties.energy.construction
                vitrage = getattr(vitrage, "window_construction", vitrage)
                p["baies"] = p.get("baies", 0.0) + vitrage.u_factor * a.area
            for d in f.doors:
                p["porte"] = p.get("porte", 0.0) + 1.0 / (0.13 + d.properties.energy.construction.r_value + 0.04) * d.area
    return rendu


def ua_par_niveau_de_la_description() -> dict:
    """{niveau: {poste: W/K}} tiré à la main des cotes et des U du classeur de `maisons_jumelles.py` (contrôle 3),
    découpé par niveau : rez-de-chaussée jusqu'au dessus du plancher des combles (H_RDC), combles au-dessus (murs
    d'égout, haut des pignons, toit). Les ponts par `zones_du_pont` ; plafond entre niveaux non compté [D]."""
    u = mj.U_CLASSEUR
    baies = {"rdc": {}, "combles": {}}
    for _n, t, facade, niveau, _u0, _z in BAIES:
        baies[niveau][facade] = baies[niveau].get(facade, 0.0) + mj.BAIES[t][0] * mj.BAIES[t][1]
    porte = mj.PORTE[0] * mj.PORTE[1]
    allege = mj.BAIES[3][0] * mj.H_ALLEGE
    bas = mj.L_NORD_SUD_FACADE * mj.H_RDC
    pignon_haut = mj.L_EST_OUEST_FACADE * mj.H_EGOUT + mj.L_EST_OUEST_FACADE * mj.H_PIGNON / 2.0
    egout = mj.L_NORD_SUD_FACADE * mj.H_EGOUT
    murs_rdc = ((bas - baies["rdc"]["nord"] - porte) * u["nord_rdc"] + (bas - baies["rdc"]["sud"] - allege) * u["sud_rdc"]
                + allege * u["sud_allege"]
                + (mj.L_EST_OUEST_FACADE * mj.H_RDC - baies["rdc"]["est"]) * u["est"]
                + (mj.L_EST_OUEST_FACADE * mj.H_RDC - baies["rdc"]["ouest"]) * u["ouest"])
    murs_co = (egout * (u["nord_egout"] + u["sud_egout"]) + (pignon_haut - baies["combles"].get("est", 0.0)) * u["est"]
               + (pignon_haut - baies["combles"].get("ouest", 0.0)) * u["ouest"])
    ponts = ponts_par_zone()

    def ua_baies(niveau):
        types = [t for _n, t, _f, n, _u, _z in BAIES if n == niveau] + ([4] if niveau == "combles" else [])
        return sum(baie_entiere(t)[0] * mj.BAIES[t][0] * mj.BAIES[t][1] for t in types)

    toit = mj.L_NORD_SUD_FACADE * mj.L_EST_OUEST_FACADE / math.cos(mj.PENTE) - mj.BAIES[4][0] * mj.BAIES[4][1]
    return {"rdc": {"murs et ponts": murs_rdc + ponts["rdc"], "baies": ua_baies("rdc"), "porte": porte * mj.PORTE[2],
                    "plancher sur cave": mj.L_NORD_SUD_FACADE * mj.L_EST_OUEST_FACADE * u["plancher"] + ponts["cave"]},
            "combles": {"murs et ponts": murs_co + ponts["combles"], "baies": ua_baies("combles"), "toit": toit * u["toit"]}}


# Les cloisons des combles, par face [D : plans p. 2] : enfants 1 et 2 (9,36 m, 1,63 m de haut moyen sous la pente),
# cage d'escalier (4,44 m, 1,63 m ; 2,91 m, 2,8 m), moins 2 portes de 0,935 × 1,95 m.
AIRE_CLOISONS_COMBLES = 9.36 * 1.63 + 4.44 * 1.63 + 2.91 * 2.8 - 2 * 0.935 * 1.95


def annuel(valeurs: dict, defaut: float, instants: list = None) -> list:
    """8 760 valeurs horaires (aux fins d'heure `instants`, celles de 2018 par défaut), `defaut` hors des instants
    donnés."""
    return [valeurs.get(t, defaut) for t in (instants or meteo_mesuree.instants_de_l_annee(ANNEE))]


def ecrire_planning(chemin: Path, valeurs: list) -> None:
    with open(chemin, "w", newline="", encoding="ascii") as f:
        csv.writer(f).writerows([[round(v, 4)] for v in valeurs])


SORTIES = ("Zone Mean Air Temperature", "Zone Ideal Loads Supply Air Total Heating Energy",
           "Zone Ideal Loads Supply Air Sensible Heating Energy", "Zone Ideal Loads Zone Sensible Heating Energy",
           "Site Outdoor Air Drybulb Temperature", "Surface Outside Face Incident Solar Radiation Rate per Area",
           "Zone Infiltration Sensible Heat Gain Energy", "Zone Infiltration Sensible Heat Loss Energy",
           "Zone Electric Equipment Total Heating Energy", "Surface Inside Face Conduction Heat Transfer Energy",
           "Surface Window Heat Gain Energy", "Surface Window Heat Loss Energy",
           "Surface Window Transmitted Solar Radiation Energy")


SORTIES_OCCUPANTS = ("Zone Ventilation Sensible Heat Loss Energy", "Zone Ventilation Sensible Heat Gain Energy",
                     "Zone Ventilation Mass Flow Rate", "Other Equipment Total Heating Energy")
SORTIES_ECHANGE = ("Zone Mixing Sensible Heat Loss Energy", "Zone Mixing Sensible Heat Gain Energy",
                   "Zone Mixing Mass Flow Rate")


def _a(variante: str, nom: str) -> bool:
    """La variante contient `nom` : les variantes se composent par « + » (« soufflage_electrique+stratification »)."""
    return nom in variante.split("+")


# L'échange par flottabilité à travers la trappe ouverte : Cooper (NISTIR 89-4052, 1989, éq. 8, d'après Epstein 1988),
# repris par EnergyPlus (Engineering Reference 25.2, § 13.1.3.3, éq. 13.38, diamètre hydraulique) [S] ; trappe de
# 1,39 × 0,57 m, 40,5 cm d'épaisseur [S : spéc. § 3.4.2] ; pour l'écart mesuré de 0,155 K, 8,4 m³/h dans chaque sens
# [D : ticket 26]. Ni les brasseurs ni la profondeur de la trappe n'y sont comptés.
DEBIT_COOPER_M3_H = 8.4


def debit_d_echange(variante: str):
    """Le débit d'échange entre les niveaux de la variante « echange_<m³/h> » ou « echange_cooper », ou None."""
    if not variante.startswith("echange_") or "+" in variante:
        return None
    valeur = variante.split("_", 1)[1]
    return DEBIT_COOPER_M3_H if valeur == "cooper" else float(valeur)


def consignes_du_calcul(donnees: dict, phase: Phase, variante: str, facon: str) -> dict:
    """{niveau: {instant: °C}} : la température mesurée du niveau (toutes ses pièces), celle de la maison (une_zone)
    ou celle des seules pièces chauffées (pieces_chauffees) ; en température prédite, CONSIGNE_LIBRE_C dès le début
    de la phase (avant, la consigne mesurée met la maison en température)."""
    consignes = donnees["consignes"]
    if _a(variante, "une_zone"):
        consignes = {n: donnees["consigne_maison"] for n in NIVEAUX}
    elif _a(variante, "pieces_chauffees"):
        consignes = donnees["consignes_chauffees"]
    elif _a(variante, "stratification"):
        consignes = {n: {**donnees["consignes"][n], **donnees["consignes_stratifiees"][n]} for n in NIVEAUX}
    if facon != "temperature":
        return consignes
    return {n: {t: (v if t <= phase.debut else CONSIGNE_LIBRE_C) for t, v in c.items()} for n, c in consignes.items()}


def apport_du_soufflage(donnees: dict, niveau: str, variante: str) -> dict:
    """{instant: W} que l'air soufflé apporte au niveau, en plus de l'air du dehors que la ventilation y amène.

    - base, depuis le 12/12/2026 (décision du propriétaire du dépôt, prise en connaissant le résultat) : seuls le
      ventilateur et le préchauffage viennent du dehors du modèle, le reste est pris au niveau que la gaine traverse
      (cuisine : rez-de-chaussée ; escalier : combles), ce qui revient à ne compter que l'électricité ; l'ancien nom
      `soufflage_electrique` désigne la même chose ;
    - soufflage_mesure (l'ancienne base) : tout le réchauffement mesuré, m cp (T soufflé - T dehors), vient de hors
      du modèle ;
    - gaines_au_rdc [H] : de même, mais le reste du réchauffement de l'air des combles est pris au rez-de-chaussée
      (l'escalier part du rez-de-chaussée) : les combles gardent le réchauffement mesuré, le rez-de-chaussée reçoit
      son électricité moins ce que les gaines des combles lui prennent."""
    def electrique(t, n):
        return sum(donnees["n2"].get(t, {}).get(c) or 0.0 for c in ELECTRIQUE_DU_SOUFFLAGE[n])

    def mesure(n):
        air = donnees["ventilation"][n]
        dehors = {t: m.get("AmbientAirTemperature") for t, m in donnees["meteo"].items()}
        return {t: apport_de_l_air_souffle(d, air["soufflage"].get(t), dehors.get(t)) for t, d in air["debit"].items()}

    instants = donnees["ventilation"][niveau]["debit"]
    if _a(variante, "soufflage_mesure"):
        return mesure(niveau)
    if _a(variante, "gaines_au_rdc"):
        if niveau == "combles":
            return mesure("combles")
        pris = mesure("combles")
        return {t: electrique(t, "rdc") - (pris.get(t, 0.0) - electrique(t, "combles")) for t in instants}
    return {t: electrique(t, niveau) for t in instants}


def objets_des_occupants(donnees: dict, phase: Phase, sortie: Path, instants: list, variante: str, facon: str) -> list:
    """Les objets EnergyPlus de la phase à occupants, et leurs plannings écrits dans `sortie` : ventilation mesurée
    (débit normal, densité « Standard »), écart de l'air soufflé au dehors, apports injectés, et en température
    prédite le chauffage mesuré injecté à partir du début de la phase."""
    objets = []
    part = 0.0 if _a(variante, "convectif") else PART_RAYONNEE
    for niveau in NIVEAUX:
        air = donnees["ventilation"][niveau]
        debits = annuel(air["debit"], 0.0, instants)
        pointe = max(max(debits), 1.0)
        ecrire_planning(sortie / f"vmc_{niveau}.csv", [d / pointe for d in debits])
        souffle = annuel(apport_du_soufflage(donnees, niveau, variante), 0.0, instants)
        ecrire_planning(sortie / f"air_souffle_{niveau}.csv", [max(v, 0.0) for v in souffle])
        if min(souffle) < 0.0:
            # Un planning d'EnergyPlus refuse le négatif : ce que le niveau perd passe par un niveau de puissance de -1.
            ecrire_planning(sortie / f"air_retire_{niveau}.csv", [max(-v, 0.0) for v in souffle])
            objets += [f"Schedule:File,air_retire_{niveau},mj_libre,air_retire_{niveau}.csv,1,0,8760,Comma,No,60;",
                       f"OtherEquipment,air_retire_{niveau},None,{niveau},air_retire_{niveau},EquipmentLevel,-1,,,0,0,0,"
                       f"0,ventilation;"]
        ecrire_planning(sortie / f"apports_{niveau}.csv", annuel(donnees["apports"][niveau], 0.0, instants))
        objets += [
            f"Schedule:File,vmc_{niveau},mj_libre,vmc_{niveau}.csv,1,0,8760,Comma,No,60;",
            f"Schedule:File,air_souffle_{niveau},mj_libre,air_souffle_{niveau}.csv,1,0,8760,Comma,No,60;",
            f"Schedule:File,apports_{niveau},mj_libre,apports_{niveau}.csv,1,0,8760,Comma,No,60;",
            # Ventilation équilibrée d'air du dehors au débit normal mesuré : champs 5 à 16 aux défauts sans arrêt.
            f"ZoneVentilation:DesignFlowRate,vmc_{niveau},{niveau},vmc_{niveau},Flow/Zone,"
            f"{pointe * DEBIT_POUR_ENERGYPLUS / 3600.0:.6f},,,,"
            f"Balanced,0,1,1,0,0,0,-100,,100,,-100,,-100,,100,,40,Standard;",
            f"OtherEquipment,air_souffle_{niveau},None,{niveau},air_souffle_{niveau},EquipmentLevel,1,,,0,0,0,0,"
            f"ventilation;",
            f"OtherEquipment,apports_{niveau},None,{niveau},apports_{niveau},EquipmentLevel,1,,,0,{PART_RAYONNEE},0,0,"
            f"apports;"]
        if facon == "temperature":
            injecte = {t: v for t, v in donnees["chauffage_par_niveau"][niveau].items() if t > phase.debut}
            ecrire_planning(sortie / f"chauffage_mesure_{niveau}.csv", annuel(injecte, 0.0, instants))
            objets += [f"Schedule:File,chauffage_mesure_{niveau},mj_libre,chauffage_mesure_{niveau}.csv,1,0,8760,Comma,"
                       f"No,60;",
                       f"OtherEquipment,chauffage_mesure_{niveau},None,{niveau},chauffage_mesure_{niveau},EquipmentLevel,"
                       f"1,,,0,{part},0,0,chauffage;"]
    return objets


def brasseurs_du_calcul(donnees: dict, variante: str) -> dict:
    """La puissance des brasseurs heure par heure : 10 × le canal des prises [S], ou 336 W constants quand ils
    tournent (variante `brasseurs_336`, [D : points du résumé d'essai])."""
    if _a(variante, "brasseurs_336"):
        return {t: BRASSEURS_336_W if v > 0 else 0.0 for t, v in donnees["brasseurs"].items()}
    return donnees["brasseurs"]


def ecrire_le_calcul(donnees: dict, dossier_donnees: Path, sortie: Path, variante: str, phase: Phase = CHAUFFE,
                     facon: str = "besoin") -> Path:
    """Écrit in.idf et ses plannings dans `sortie` ; rend le chemin du fichier. `facon` : « besoin » (besoin prédit)
    ou « temperature » (température prédite, phase à occupants seulement)."""
    from honeybee.altnumber import no_limit
    from honeybee_energy.load.equipment import ElectricEquipment
    from honeybee_energy.load.infiltration import Infiltration
    from honeybee_energy.load.setpoint import Setpoint
    from honeybee_energy.schedule.fixedinterval import ScheduleFixedInterval
    from honeybee_energy.schedule.ruleset import ScheduleRuleset
    from honeybee_energy.simulation.control import SimulationControl
    from honeybee_energy.simulation.parameter import SimulationParameter
    from honeybee_energy.simulation.runperiod import RunPeriod
    import honeybee_energy.lib.scheduletypelimits as limites
    from ladybug.dt import Date
    from ladybug.epw import EPW

    from rayflect import emetteur, exterieur

    sortie.mkdir(parents=True, exist_ok=True)
    modele, exterieures = construire(dossier_donnees, variante)
    if not _a(variante, "sans_masques"):
        modele.add_shades(masques_proches(phase))
    instants = instants_du_calcul(phase)
    consignes = consignes_du_calcul(donnees, phase, variante, facon)
    taux = INFILTRATION_TRACEUR if _a(variante, "infiltration_004") else mj.N_INFILTRATION
    debit = taux * mj.VOLUME_AIR / 3600.0
    brasseurs = brasseurs_du_calcul(donnees, variante)
    p_max = max(max(brasseurs.values()), 1.0)
    toujours = ScheduleRuleset.from_constant_value("toujours", 1.0, limites.fractional)
    froid = ScheduleRuleset.from_constant_value("froid_hors_d_atteinte", 50.0, limites.temperature)
    for piece in modele.rooms:
        e = piece.properties.energy
        part_volume = VOLUME_AIR[piece.identifier] / sum(VOLUME_AIR.values())
        if _a(variante, "tirage_thermique"):
            part_volume = PART_DU_TIRAGE[piece.identifier]
        e.infiltration = Infiltration(f"infiltration_{piece.identifier}", debit * part_volume / piece.exposed_area,
                                      toujours)
        e.people = e.lighting = e.ventilation = None
        planning = ScheduleFixedInterval(f"brasseurs_{piece.identifier}",
                                         [v / p_max for v in annuel(brasseurs, 0.0, instants)], limites.fractional)
        e.electric_equipment = ElectricEquipment(f"brasseurs_{piece.identifier}",
                                                 p_max * (PART_DES_BRASSEURS_PHOTOS if _a(variante, "brasseurs_photos")
                                                          else PART_DES_BRASSEURS)[piece.identifier] / piece.floor_area,
                                                 planning)
        chaud = ScheduleFixedInterval(f"consigne_{piece.identifier}",
                                      annuel(consignes[piece.identifier], CONSIGNE_AVANT_C, instants), limites.temperature)
        e.setpoint = Setpoint(f"thermostat_{piece.identifier}", chaud, froid)
        e.add_default_ideal_air()
        air = e.hvac.duplicate()
        air.economizer_type = "NoEconomizer"
        air.demand_controlled_ventilation = False
        air.sensible_heat_recovery = air.latent_heat_recovery = 0
        air.heating_limit = air.cooling_limit = no_limit
        e.hvac = air
    epw = EPW(str(sortie.parent / "n2.epw"))
    p = SimulationParameter()
    p.location = epw.location
    p.timestep = 6
    p.terrain_type = "Country"                                     # [S : spéc. §3.1, « a flat location »]
    p.shadow_calculation.solar_distribution = "FullInteriorAndExterior"
    p.shadow_calculation.calculation_frequency = 1
    fin = phase.fin_du_calcul
    p.run_period = RunPeriod(Date(*phase.debut_du_calcul), Date(*(fin if not phase.enjambe else (12, 31))))
    p.simulation_control = SimulationControl(False, False, False, False, True)
    p.output.reporting_frequency = "Hourly"
    stratifie = _a(variante, "parois_stratifiees") or _a(variante, "plafond_stratifie")
    sorties = SORTIES + (SORTIES_OCCUPANTS if phase is not CHAUFFE else ()) + \
        (SORTIES_ECHANGE if debit_d_echange(variante) or _a(variante, "tirage_thermique") else ()) + \
        (("Other Equipment Total Heating Energy",) if stratifie and phase is CHAUFFE else ())
    for nom in sorties:
        p.output.add_output(nom)
    plannings = str(sortie / "plannings")
    texte = p.to_idf() + "\n\n" + modele.to.idf(modele, schedule_directory=plannings).replace(plannings, "plannings")
    if phase.enjambe:
        # Du 01/11 au 01/02 : EnergyPlus passe le 31/12 quand la fin précède le début, sans année donnée [D].
        mois, jour = phase.debut_du_calcul
        texte, n = re.subn(r"\nRunPeriod,[^;]*;", f"\nRunPeriod,{phase.cle},{mois},{jour},,"
                           f"{fin[0]},{fin[1]},,,No,No,No,Yes,Yes,No;", texte)
        if n != 1:
            raise RuntimeError("l'objet RunPeriod écrit par Honeybee n'a pas été trouvé")
    # La cave, heure par heure, par rayflect.exterieur (ticket 23) : l'objet écrit par Honeybee pour une température
    # constante est remplacé, et le planning des 8 760 heures écrit dans `sortie`.
    cave = {t: v - (1.0 if _a(variante, "cave_moins_1k") else 0.0) for t, v in donnees["cave"].items()}
    local = exterieur.local_sous_le_plancher("cave", temperatures_c=annuel(cave, donnees["cave_premiere"], instants),
                                             resistance_superficielle_m2k_w=RSE_CAVE)
    texte = exterieur.texte_du_local(texte, local, sortie, [FACE_SUR_LA_CAVE])
    albedo = {} if _a(variante, "albedo_023") else donnees["albedo"]
    ecrire_planning(sortie / "albedo.csv", annuel(albedo, ALBEDO_HERBE, instants))
    ajouts = ["ScheduleTypeLimits,mj_libre;",
              "Schedule:File,albedo_du_sol,mj_libre,albedo.csv,1,0,8760,Comma,No,60;"]
    # L'albédo heure par heure : un sol par inclinaison, vu sous (1 - cos β) / 2 [S : EnergyPlus, sol isotrope].
    sols = {}
    for noms in exterieures.values():
        for nom, inclinaison in noms:
            facteur = round((1.0 - math.cos(math.radians(inclinaison))) / 2.0, 4)
            sol = sols.setdefault(facteur, f"sol_{len(sols)}")
            ajouts.append(f"SurfaceProperty:LocalEnvironment,env_{nom},{nom},,,,{sol};")
    for facteur, sol in sols.items():
        ajouts.append(f"SurfaceProperty:GroundSurfaces,{sol},{sol}_surface,{facteur},,albedo_du_sol;")
    if phase is not CHAUFFE:
        ajouts += objets_des_occupants(donnees, phase, sortie, instants, variante, facon)
    echange = debit_d_echange(variante)
    if echange:
        # L'air échangé entre les niveaux par la trappe ouverte : un débit égal dans les 2 sens, sans seuil [H : ticket 26].
        ajouts.append(f"ZoneCrossMixing,echange_niveaux,combles,,Flow/Zone,{echange / 3600.0:.6f},,,,rdc,0;")
    if stratifie:
        transferts = transferts_de_stratification(donnees, ua_par_niveau_du_modele(modele),
                                                  plafond_seul=_a(variante, "plafond_stratifie"))
        for niveau in NIVEAUX:
            ajouts += objets_d_une_puissance("stratification", niveau, annuel(transferts[niveau], 0.0, instants), sortie)
    if _a(variante, "tirage_thermique"):
        # L'air entré au rez-de-chaussée monte aux combles et en sort : un débit à sens unique entre les 2 zones.
        ajouts.append(f"ZoneMixing,tirage_thermique,combles,,Flow/Zone,{debit:.6f},,,,rdc,0;")
    if _a(variante, "convection_simple"):
        # Les coefficients constants d'EnergyPlus : 3,076 W/m².K sur une paroi verticale, 4,040 et 0,948 sur une paroi
        # horizontale selon le sens du flux [S : Engineering Reference 25.2, « Simple Natural Convection Algorithm »].
        ajouts.append("SurfaceConvectionAlgorithm:Inside,Simple;")
    if _a(variante, "convection_brassee"):
        for piece in modele.rooms:
            for f in piece.faces:
                for objet in (f, *f.apertures, *f.doors):
                    ajouts.append(f"SurfaceProperty:ConvectionCoefficients,{objet.identifier},Inside,Value,"
                                  f"{CONVECTION_BRASSEE_W_M2K:.2f};")
    texte += "\n" + "\n".join(ajouts) + "\n"
    part = 0.0 if _a(variante, "convectif") else PART_RAYONNEE
    texte, _equipees = emetteur.retoucher(texte, part, meme_a_zero=False)
    idf = sortie / "in.idf"
    idf.write_text(texte, encoding="utf-8")
    return idf


# --------------------------------------------------------------------------------------------------------------
# Les résultats
# --------------------------------------------------------------------------------------------------------------
def lire_sql(sql, phase: Phase = CHAUFFE) -> dict:
    """{(variable, clé en capitales): {instant de fin d'heure: valeur}}, hors jours de mise en route. Dans un calcul
    qui passe le 31/12, janvier à juin sont de 2019."""
    base = sqlite3.connect(f"file:{sql}?mode=ro", uri=True)
    rendu = {}
    try:
        for nom, cle, mois, jour, heure, valeur in base.execute(
                "SELECT d.Name, d.KeyValue, t.Month, t.Day, t.Hour, r.Value FROM ReportData r "
                "JOIN ReportDataDictionary d ON r.ReportDataDictionaryIndex = d.ReportDataDictionaryIndex "
                "JOIN Time t ON r.TimeIndex = t.TimeIndex WHERE (t.WarmupFlag = 0 OR t.WarmupFlag IS NULL) "
                "AND d.ReportingFrequency = 'Hourly'"):
            annee = (ANNEE + 1 if _de_2019(datetime(ANNEE, mois, jour)) else ANNEE) if phase.enjambe else phase.annee
            instant = datetime(annee, mois, jour) + timedelta(hours=heure)
            rendu.setdefault((nom, str(cle).upper()), {})[instant] = valeur
        surfaces = base.execute("SELECT s.SurfaceName, s.ClassName, z.ZoneName, s.ExtBoundCond, s.SurfaceIndex "
                                "FROM Surfaces s JOIN Zones z ON s.ZoneIndex = z.ZoneIndex "
                                "WHERE s.HeatTransferSurf = 1").fetchall()
    finally:
        base.close()
    rendu[("_surfaces", "")] = surfaces
    return rendu


def _somme(serie: dict, debut: datetime, fin: datetime, garder=None) -> float:
    return sum(v for t, v in serie.items() if debut < t <= fin and (garder is None or garder(t)))


def _series_de_chauffage(r: dict, zone: str) -> tuple:
    ideal = r.get(("Zone Ideal Loads Supply Air Total Heating Energy", f"{zone.upper()} IDEAL LOADS AIR SYSTEM"), {})
    radiateur = next((s for (n, c), s in r.items() if n == "Baseboard Electricity Energy" and zone.upper() in c
                      and not (zone == "rdc" and "COMBLES" in c)), {})
    return ideal, radiateur


def chauffage_calcule(r: dict, debut: datetime, fin: datetime, garder=None) -> dict:
    """kWh de chauffage par zone : système idéal et convecteur (sa chaleur entière) [S : rayflect.bilan]."""
    rendu = {}
    for zone in NIVEAUX:
        ideal, radiateur = _series_de_chauffage(r, zone)
        rendu[zone] = (_somme(ideal, debut, fin, garder) + _somme(radiateur, debut, fin, garder)) / 3.6e6
    return rendu


def chauffage_horaire_par_niveau(r: dict) -> dict:
    """{niveau: {instant: W}} : système idéal et convecteur."""
    rendu = {}
    for zone in NIVEAUX:
        ideal, radiateur = _series_de_chauffage(r, zone)
        rendu[zone] = {t: (ideal.get(t, 0.0) + radiateur.get(t, 0.0)) / 3600.0 for t in set(ideal) | set(radiateur)}
    return rendu


def chauffage_horaire(r: dict) -> dict:
    """{instant: W} du bâtiment entier."""
    rendu = {}
    for (nom, _cle), serie in r.items():
        if nom in ("Zone Ideal Loads Supply Air Total Heating Energy", "Baseboard Electricity Energy"):
            for t, v in serie.items():
                rendu[t] = rendu.get(t, 0.0) + v / 3600.0
    return rendu


def postes(r: dict, debut: datetime, fin: datetime, garder=None, niveau: str = None) -> dict:
    """Les postes du bilan de la maison (ou du seul `niveau`) sur la fenêtre (les heures que `garder` retient), en
    kWh, la découpe de rayflect.bilan. Pour un niveau, le plancher ou plafond partagé avec l'autre niveau est le poste
    « plafond ou plancher entre niveaux » (+ = la chaleur entre dans le niveau)."""
    zones = {z.upper() for z in NIVEAUX}
    toutes = set(zones)
    if niveau:
        zones = {niveau.upper()}
    p = {}

    def ajouter(poste, kwh):
        p[poste] = p.get(poste, 0.0) + kwh

    def serie(nom, cle):
        return _somme(r.get((nom, cle.upper()), {}), debut, fin, garder) / 3.6e6

    index_zone = {index: str(zone).upper() for _n, _c, zone, _b, index in r[("_surfaces", "")]}
    for nom, classe, zone, derriere, index in r[("_surfaces", "")]:
        classe = str(classe).lower()
        if str(zone).upper() not in zones:
            continue
        if niveau and derriere != index and index_zone.get(derriere) in toutes:
            ajouter("plafond ou plancher entre niveaux",
                    serie("Surface Inside Face Conduction Heat Transfer Energy", nom))
            continue
        if classe == "window":
            soleil = serie("Surface Window Transmitted Solar Radiation Energy", nom)
            ajouter("baies, soleil transmis", soleil)
            ajouter("baies, conduction", serie("Surface Window Heat Gain Energy", nom)
                    - serie("Surface Window Heat Loss Energy", nom) - soleil)
            continue
        flux = serie("Surface Inside Face Conduction Heat Transfer Energy", nom)
        if derriere == index or index_zone.get(derriere) in zones:
            ajouter("parois intérieures et entre niveaux", flux)
        elif derriere < 0 or "PLANCHER" in str(nom).upper():
            ajouter("plancher sur cave", flux)
        elif classe in ("roof", "ceiling"):
            ajouter("toit", flux)
        elif classe == "door":
            ajouter("porte", flux)
        else:
            ajouter("murs", flux)
    for zone in zones:
        ajouter("infiltration", serie("Zone Infiltration Sensible Heat Gain Energy", zone)
                - serie("Zone Infiltration Sensible Heat Loss Energy", zone))
        ajouter("brasseurs", serie("Zone Electric Equipment Total Heating Energy", zone))
    # Ce qui n'existe que dans certains calculs : un poste n'apparaît que si sa série a été demandée.
    for zone in zones:
        for poste, nom, cle in (("ventilation, air du dehors", "Zone Ventilation Sensible Heat Gain Energy", zone),
                                ("ventilation, air du dehors", "Zone Ventilation Sensible Heat Loss Energy", zone),
                                ("ventilation, soufflage plus chaud que le dehors", "Other Equipment Total Heating Energy",
                                 f"AIR_SOUFFLE_{zone}"),
                                ("ventilation, soufflage plus chaud que le dehors", "Other Equipment Total Heating Energy",
                                 f"AIR_RETIRE_{zone}"),
                                ("apports injectés", "Other Equipment Total Heating Energy", f"APPORTS_{zone}"),
                                ("chauffage mesuré injecté", "Other Equipment Total Heating Energy",
                                 f"CHAUFFAGE_MESURE_{zone}"),
                                ("stratification des parois", "Other Equipment Total Heating Energy",
                                 f"STRATIFICATION_PLUS_{zone}"),
                                ("stratification des parois", "Other Equipment Total Heating Energy",
                                 f"STRATIFICATION_MOINS_{zone}"),
                                ("échange entre niveaux", "Zone Mixing Sensible Heat Gain Energy", zone),
                                ("échange entre niveaux", "Zone Mixing Sensible Heat Loss Energy", zone)):
            if (nom, cle) in r:
                ajouter(poste, serie(nom, cle) * (-1.0 if "Loss" in nom else 1.0))
    chauffage = chauffage_calcule(r, debut, fin, garder)
    ajouter("chauffage", chauffage[niveau] if niveau else sum(chauffage.values()))
    p["écart de fermeture"] = sum(v for k, v in p.items())
    return p


def regression_htc(puissance_w: list, ti: list, te: list, soleil: list) -> dict:
    """P / ΔT = HTC - A × S / ΔT par moindres carrés [S : résumé du coheating]. Rend HTC (W/K), A (m²), n."""
    x = [s / (a - b) for s, a, b in zip(soleil, ti, te)]
    y = [p / (a - b) for p, a, b in zip(puissance_w, ti, te)]
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    sxx = sum((v - mx) ** 2 for v in x)
    pente = sum((u - mx) * (v - my) for u, v in zip(x, y)) / sxx
    return {"htc": my - pente * mx, "ouverture_m2": -pente, "points": n}


def journalier(instants: list, *series: list) -> list:
    """Les séries moyennées par jour (jours complets de 24 heures seulement)."""
    jours = {}
    for k, t in enumerate(instants):
        jours.setdefault((t - timedelta(minutes=1)).date(), []).append(k)
    complets = [ks for ks in jours.values() if len(ks) == 24]
    return [[sum(s[k] for k in ks) / 24.0 for ks in complets] for s in series]


def regressions(instants, puissance, ti, te, soleil) -> dict:
    jour = journalier(instants, puissance, ti, te, soleil)
    return {"horaire": regression_htc(puissance, ti, te, soleil), "journaliere": regression_htc(*jour)}


# --------------------------------------------------------------------------------------------------------------
# Ce que l'étude sait dire
# --------------------------------------------------------------------------------------------------------------
def releve_de_l_etude() -> list:
    """(grandeur, sait dire ?, comment ou pourquoi), d'après la docstring de rayflect/etude.py et docs/CONTENU.md,
    relus le 12/12/2026 après les tickets 20 à 25. Le modèle reste construit ici en Honeybee : le cas mesure le
    moteur et la description, et ce relevé dit ce qu'une étude saurait reprendre."""
    return [
        ("emprise, 2 niveaux", "oui", "[batiment] longueur_m, largeur_m, niveaux, azimut_avant_deg"),
        ("combles habités sous toit à 30°", "oui", "[batiment.toit] : toit à 2 pans sur des combles chauffés, la hauteur "
         "du dernier niveau vient du toit (bâtiment décrit par ses chiffres)"),
        ("hauteurs de niveaux différentes (3,18 et combles)", "oui", "hauteurs_d_etage_m = [...], une par niveau"),
        ("baies : tailles et places, châssis de toit", "oui", "[[batiment.baie]] une par une : niveau, taille, allège, "
         "position, vitrage propre ; un châssis de toit sous [batiment.toit]"),
        ("U des murs, un par mur", "oui", "[[parois.paroi]] par orientation et par niveau, ou u = ..."),
        ("couches des parois, inertie réelle", "oui", "[[parois.paroi.couches]] de l'intérieur vers le dehors, U recalculé "
         "dit à côté de celui de la source"),
        ("fenêtres : U et g", "oui", "[parois] u_vitrage, g_vitrage, ou le vitrage propre d'une baie"),
        ("absorption extérieure 0,23 et intérieure 0,17", "oui", "absorption_exterieure, absorption_interieure"),
        ("étanchéité", "oui", "[parois] n50 = 0,87 : infiltration 0,07 × n50 × volume du modèle (3CL, la même règle "
         "de 7 % que la DIN V 18599), mais sur le volume du modèle et non sur 337 m³"),
        ("ponts thermiques liaison par liaison", "oui", "[[ponts_thermiques.liaison]] : ψ × longueur donnée ou mesurée "
         "par une règle, vers le dehors, le sol ou le local sous le plancher"),
        ("fichier météo du site", "oui", "[lieu] meteo = \"n2.epw\", écrit par rayflect.io.meteo_mesuree"),
        ("cave à température mesurée sous le plancher", "oui", "[local_sous_le_plancher] : 8 760 heures lues dans un "
         "fichier"),
        ("consigne horaire lue dans un fichier, par niveau", "oui", "élément consigne_horaire"),
        ("apports horaires mesurés, par niveau", "oui", "élément apport_horaire (niveau, part_radiative)"),
        ("albédo horaire", "oui", "[lieu] albedo_du_sol_horaire (fichier ou colonne de la météo), sur les parois"),
        ("part rayonnée du chauffage 30 %", "oui", "part_rayonnante = 0.3 (rayflect.emetteur)"),
        ("ventilation arrêtée", "oui", "fenetres = \"fermees\", [usage_regle] air_neuf_m3_h_m2 = 0"),
        ("volets baissés à l'ouest du rez-de-chaussée seulement", "oui", "élément fermeture par orientation, par niveau "
         "ou par baie, en_permanence"),
        ("masques proches donnés par leurs cotes", "non", "voisins = true lit la BD TOPO, en France seulement ; aucun "
         "obstacle ne se donne à la main (ici posés en Honeybee depuis le plan)"),
        ("porte d'entrée opaque", "non", "pas de porte dans [[batiment.baie]] ; elle serait comptée en mur"),
        ("tableaux des baies (0,15 m)", "non", "les baies sont posées au nu du mur"),
        ("masse des cloisons par niveau", "non", "cloisons génériques de l'inertie, pas les briques du classeur"),
        ("plancher entre 2 niveaux chauffés, couplé", "non", "le plancher intermédiaire n'est pas donné par ses couches "
         "entre 2 zones à consignes différentes"),
        ("chauffage heure par heure, par niveau", "en partie", "températures horaires par pièce (temperatures_horaires) ; "
         "le chauffage horaire par niveau n'est pas rendu"),
    ]


def etude_acceptee(sortie: Path) -> str:
    """L'étude qui dit de N2 ce que ses clés savent dire, lue par rayflect.etude.lire : « acceptée » ou la raison."""
    from rayflect import etude

    texte = f"""usage = "logement"
fenetres = "fermees"
part_rayonnante = {PART_RAYONNEE}
[batiment]
longueur_m = {LX}
largeur_m = {LY}
niveaux = 2
hauteur_d_etage_m = {Z1}
azimut_avant_deg = 180
vitrage_m2 = {{ S = 8.84, N = 1.89, O = 5.68, E = 4.89 }}
[parois]
u_mur = 0.2186
u_toit = 0.216
u_plancher = 0.2945
u_vitrage = 1.2
g_vitrage = 0.602
n50 = 0.87
absorption_des_murs = {ABSORPTION_DEHORS}
[lieu]
latitude = {mj.LATITUDE}
longitude = {mj.LONGITUDE}
meteo = "n2.epw"
albedo_du_sol = {ALBEDO_HERBE}
fuseau = "Etc/GMT-1"
heure_des_horaires = "normale"
[sol]
loi = "constante"
temperature_c = 18.4
[usage_regle]
apports_w_m2 = 0.0
air_neuf_m3_h_m2 = 0.0
chauffage_c = 21.0
[[scenario]]
nom = "brasseurs"
[[scenario.element]]
type = "apport_horaire"
fichier = "brasseurs.csv"
colonne = "puissance_w"
"""
    (sortie / "etude_n2.toml").write_text(texte, encoding="utf-8")
    try:
        etude.lire(sortie / "etude_n2.toml")
    except etude.EtudeInvalide as erreur:
        return f"refusée : {erreur}"
    return "acceptée par rayflect.etude.lire (vitrage_m2 : aires des baies du tableau 2 par orientation [D])"


# --------------------------------------------------------------------------------------------------------------
ETENDUE = Path("mesures_etendues") / "04_Data_Extended_Experiment"
FICHIERS_ETENDUE = {"meteo": ETENDUE / "Weather Data" / "Twin_house_weather_exp2_60min_compensated.xlsm",
                    "n2": ETENDUE / "Experiment2 - open" / "Twin_house_N2_exp2_full1_60min.xlsx",
                    "full2": ETENDUE / "Experiment2 - open" / "Twin_house_N2_exp2_full2_60min.xlsx"}
DATE_ETENDUE = "as.character(index(datn2))"    # l'en-tête de la colonne des dates dans les classeurs de N2 étendus [D]


def tableau(chemin, colonnes) -> dict:
    """mj.tableau, qui lit aussi la colonne des dates des classeurs étendus (DATE_ETENDUE, même date Excel)."""
    lignes = mj.lire_xlsx(chemin)
    entete = {("DATE" if nom == DATE_ETENDUE else nom): lettre for lettre, nom in lignes[0].items()}
    manquantes = [n for n in ("DATE", *colonnes) if n not in entete]
    if manquantes:
        raise KeyError(f"{Path(chemin).name} : colonnes absentes {manquantes}")
    rendu = {"DATE": [], **{n: [] for n in colonnes}}
    for ligne in lignes[1:]:
        if entete["DATE"] not in ligne:
            continue
        rendu["DATE"].append(mj.date_excel(ligne[entete["DATE"]]))
        for n in colonnes:
            rendu[n].append(mj._nombre(ligne.get(entete[n])))
    return rendu


def preparer(dossier: Path, sortie: Path, phase: Phase = CHAUFFE) -> dict:
    """Lit les mesures, écrit la météo ; rend ce que les calculs demandent."""
    fichiers = FICHIERS_ETENDUE if phase.etendue else {"meteo": mj.METEO_60, "n2": mj.N2_60, "full2": N2_FULL2_60}
    meteo = par_instant(tableau(dossier / fichiers["meteo"], list(COLONNES_METEO)))
    n2 = par_instant(tableau(dossier / fichiers["n2"], colonnes_n2()))
    albedo = albedo_horaire(n2, meteo)
    fichier, de_2019 = ecrire_la_meteo_de_la_phase(meteo, albedo, sortie, phase)
    consignes = temperatures_par_niveau(n2)
    full2 = par_instant(tableau(dossier / fichiers["full2"], colonnes_full2()))
    occupants = {"consignes_stratifiees": temperatures_stratifiees(full2), "full2": full2,
                 "consignes_chauffees": temperatures_par_niveau(n2, PIECES_CHAUFFEES),
                 "apports": par_niveau(n2, APPORTS, "n2_aroom_{}_IHS_elP"),
                 "chauffage_par_niveau": par_niveau(n2, NIVEAUX, "n2_aroom_{}_heat_elP"),
                 "ventilation": ventilation_par_niveau(n2),
                 "ecarts": bornes_des_ecarts(n2, phase) if phase.profil_unique else [],
                 "remarques_meteo_2019": de_2019.remarques if de_2019 else [],
                 "heures_mesurees_2019": de_2019.heures_mesurees if de_2019 else 0}
    maison = {}
    for t, ligne in n2.items():
        m = moyenne_ponderee({p: ligne.get(f"n2_aroom_{p}_110_AT") for n in NIVEAUX.values() for p in n}, POIDS)
        if m is not None:
            maison[t] = m
    cave = {}
    for t, ligne in n2.items():
        v = [ligne.get(c) for c in ("n2_cellar_285_AT", "n2_cellar_285_AT2") if ligne.get(c) is not None]
        if v:
            cave[t] = sum(v) / len(v)
    return {"meteo": meteo, "n2": n2, "albedo": albedo, "consignes": consignes, "consigne_maison": maison,
            "cave": cave, "cave_premiere": cave[min(cave)],
            "brasseurs": {t: BRASSEURS_PAR_CANAL * (ligne.get("n2_sockets_elP") or 0.0) for t, ligne in n2.items()},
            "dit_meteo": fichier.complement_dit, "heures_mesurees": fichier.heures_mesurees,
            "heures_completees": fichier.heures_completees, "heures_incompletes": fichier.heures_incompletes,
            "remarques_meteo": fichier.remarques, **occupants}


def jouer(donnees: dict, dossier: Path, sortie: Path, variante: str) -> dict:
    from rayflect import moteur

    debut = time.time()
    idf = ecrire_le_calcul(donnees, dossier, sortie / variante, variante)
    try:
        sql, journal = moteur.lancer(idf, sortie / "n2.epw")
    except moteur.CalculFautif as erreur:
        raise RuntimeError(f"variante {variante} : {erreur}") from erreur
    r = lire_sql(sql)
    duree = time.time() - debut
    n2, meteo = donnees["n2"], donnees["meteo"]
    rendu = {"variante": variante, "duree_s": round(duree, 1), "avertissements": journal.avertissements}
    for fenetre, (d, f) in (("phase", (DEBUT_PHASE, FIN_PHASE)), ("verdict", (DEBUT_VERDICT, FIN_PHASE))):
        calcule, mesure = chauffage_calcule(r, d, f), chauffage_mesure(n2, d, f)
        rendu[fenetre] = {"calcule_kwh": {k: round(v, 1) for k, v in calcule.items()},
                          "mesure_kwh": {k: round(v, 1) for k, v in mesure.items()},
                          "rapport": round(sum(calcule.values()) / sum(mesure.values()), 3)}
    # La régression, sur les heures du verdict : la même pour la mesure et pour le calcul
    horaire = chauffage_horaire(r)
    instants = [t for t in sorted(n2) if DEBUT_VERDICT < t <= FIN_PHASE and t in horaire and t in donnees["consigne_maison"]
                and meteo.get(t, {}).get("AmbientAirTemperature") is not None]
    ti = [donnees["consigne_maison"][t] for t in instants]
    te = [meteo[t]["AmbientAirTemperature"] for t in instants]
    s = [max(meteo[t]["Radiation_Global"] or 0.0, 0.0) for t in instants]
    brasseurs = brasseurs_du_calcul(donnees, variante)

    def chauffages_mesures(t):
        return sum(n2[t].get(f"n2_aroom_{p}_heat_elP") or 0.0 for n in NIVEAUX.values() for p in n)

    fans = [brasseurs[t] for t in instants]
    p_mes = [chauffages_mesures(t) + b for t, b in zip(instants, fans)]
    p_cal = [horaire[t] + b for t, b in zip(instants, fans)]
    rendu["regression"] = {"mesure": regressions(instants, p_mes, ti, te, s),
                           "calcul": regressions(instants, p_cal, ti, te, s),
                           "mesure_sans_brasseurs": regressions(instants, [chauffages_mesures(t) for t in instants],
                                                                ti, te, s)}
    # La régression comme la source l'a faite [D : ticket 28] : du début de la phase au 17/12 14:00, chauffages et
    # brasseurs, rayonnement DIFFUS horizontal ; ici au pas horaire (la source : 15 min).
    fen = [t for t in sorted(n2) if DEBUT_PHASE < t <= FIN_FENETRE_SOURCE and t in horaire
           and t in donnees["consigne_maison"] and meteo.get(t, {}).get("AmbientAirTemperature") is not None]
    ti_s = [donnees["consigne_maison"][t] for t in fen]
    te_s = [meteo[t]["AmbientAirTemperature"] for t in fen]
    sd = [max(meteo[t]["Radiation_Diffuse"] or 0.0, 0.0) for t in fen]
    rendu["regression_source"] = {
        "mesure": regressions(fen, [chauffages_mesures(t) + brasseurs[t] for t in fen], ti_s, te_s, sd),
        "calcul": regressions(fen, [horaire[t] + brasseurs[t] for t in fen], ti_s, te_s, sd)}
    bilan = postes(r, DEBUT_VERDICT, FIN_PHASE)
    degres_heures = sum(a - b for a, b in zip(ti, te))
    rendu["postes_kwh"] = {k: round(v, 1) for k, v in bilan.items()}
    rendu["postes_par_niveau_kwh"] = {n: {k: round(v, 1) for k, v in postes(r, DEBUT_VERDICT, FIN_PHASE, niveau=n).items()}
                                      for n in NIVEAUX}
    rendu["postes_w_k"] = {k: round(-v * 1000.0 / degres_heures, 1) for k, v in bilan.items()
                           if k not in ("chauffage", "écart de fermeture")}
    rendu["degres_heures_k_h"] = round(degres_heures, 1)
    air = r.get(("Zone Mean Air Temperature", "RDC"), {})
    rendu["ecart_consigne_rdc_k"] = round(max((abs(air[t] - donnees["consignes"]["rdc"][t]) for t in instants
                                                if t in air and t in donnees["consignes"]["rdc"]), default=float("nan")), 2)
    dehors = r.get(("Site Outdoor Air Drybulb Temperature", "ENVIRONMENT"), {})
    ecarts = [dehors[t] - meteo[t]["AmbientAirTemperature"] for t in instants if t in dehors]
    rendu["ecart_meteo_k"] = {"moyen": round(sum(ecarts) / len(ecarts), 3),
                              "moyen_absolu": round(sum(abs(e) for e in ecarts) / len(ecarts), 2)}
    melange = r.get(("Zone Mixing Mass Flow Rate", "COMBLES"), {})
    if melange:
        # Le contrôle du montage : le débit qu'EnergyPlus a fait passer, et la chaleur qui monte aux combles.
        heures = [t for t in instants if t in melange]
        gain = r.get(("Zone Mixing Sensible Heat Gain Energy", "COMBLES"), {})
        perte = r.get(("Zone Mixing Sensible Heat Loss Energy", "COMBLES"), {})
        rendu["echange"] = {
            "debit_moyen_kg_s": round(sum(melange[t] for t in heures) / len(heures), 4),
            "heures_actives": sum(1 for t in heures if melange[t] > 0),
            "vers_les_combles_kwh": round((_somme(gain, DEBUT_VERDICT, FIN_PHASE) - _somme(perte, DEBUT_VERDICT, FIN_PHASE))
                                          / 3.6e6, 1),
            "rdc_moins_combles_mesure_k": round(sum(donnees["consignes"]["rdc"][t] - donnees["consignes"]["combles"][t]
                                                    for t in instants) / len(instants), 3)}
    return rendu


def verdict(r: dict) -> list:
    rapport = r["verdict"]["rapport"]
    e_tient = CRITERE_ENERGIE[0] <= rapport <= CRITERE_ENERGIE[1]
    lignes = [f"énergie calculée / mesurée {rapport:.3f} : {'tient' if e_tient else 'NE TIENT PAS'} "
              f"({CRITERE_ENERGIE[0]:.2f} à {CRITERE_ENERGIE[1]:.2f})"]
    for cle, quoi in (("regression", "3 premiers jours écartés, global"),
                      ("regression_source", "fenêtre et diffus de la source")):
        if cle not in r:
            continue
        htc = r[cle]["calcul"]["horaire"]["htc"]
        h_tient = CRITERE_HTC[0] <= htc <= CRITERE_HTC[1]
        rap = htc / r[cle]["mesure"]["horaire"]["htc"]
        lignes.append(f"coefficient de déperdition du calcul ({quoi}) {htc:.1f} W/K : "
                      f"{'tient' if h_tient else 'NE TIENT PAS'} ({CRITERE_HTC[0]:.0f} à {CRITERE_HTC[1]:.0f}) ; "
                      f"calcul / mesure {rap:.3f} : {'tient' if 0.90 <= rap <= 1.10 else 'NE TIENT PAS'} (0,90 à 1,10)")
    return lignes


def presenter(r: dict) -> None:
    print(f"\n== variante « {r['variante']} » ({r['duree_s']} s, {r['avertissements']} avertissements d'EnergyPlus)")
    for fenetre in ("phase", "verdict"):
        f = r[fenetre]
        print(f"   {fenetre:8s} calculé {sum(f['calcule_kwh'].values()):6.1f} kWh (rdc {f['calcule_kwh']['rdc']:.1f}, "
              f"combles {f['calcule_kwh']['combles']:.1f}) ; mesuré {sum(f['mesure_kwh'].values()):6.1f} kWh (rdc "
              f"{f['mesure_kwh']['rdc']:.1f}, combles {f['mesure_kwh']['combles']:.1f}) ; rapport {f['rapport']:.3f}")
    for cle, qui in (("regression", "mesure"), ("regression", "calcul"), ("regression", "mesure_sans_brasseurs"),
                     ("regression_source", "mesure"), ("regression_source", "calcul")):
        if qui not in r.get(cle, {}):
            continue
        g = r[cle][qui]
        forme = "source" if cle == "regression_source" else "verdict"
        print(f"   régression ({forme}), {qui:21s} : horaire HTC {g['horaire']['htc']:.1f} W/K, ouverture "
              f"{g['horaire']['ouverture_m2']:.1f} m² "
              f"({g['horaire']['points']} h) ; journalière {g['journaliere']['htc']:.1f} W/K ({g['journaliere']['points']} j)")
    print(f"   la source annonce {HTC_SOURCE[0]} W/K (15 min) et {HTC_SOURCE[1]} W/K (journalier) ; forme « verdict » : "
          "3 premiers jours écartés, global ; forme « source » : 07/12 18:00 au 17/12 14:00, diffus [D : ticket 28]")
    for ligne in verdict(r):
        print(f"   -> {ligne}")
    print(f"   bilan sur la fenêtre du verdict ({r['degres_heures_k_h']:.0f} K.h ; kWh apportés, + = gain ; W/K = -kWh / K.h) :")
    for k, v in r["postes_kwh"].items():
        wk = r["postes_w_k"].get(k)
        print(f"     {k:38s} {v:8.1f} kWh" + (f"   {wk:6.1f} W/K" if wk is not None else ""))
    print(f"   contrôles : consigne tenue au rdc à {r['ecart_consigne_rdc_k']} K près ; température du dehors du calcul "
          f"contre la station : écart moyen {r['ecart_meteo_k']['moyen']:+.3f} K, moyen absolu "
          f"{r['ecart_meteo_k']['moyen_absolu']} K (EnergyPlus interpole la météo entre les heures)")
    presenter_postes_par_niveau(r)
    if "echange" in r:
        e = r["echange"]
        print(f"   échange entre niveaux : {e['debit_moyen_kg_s']} kg/s en moyenne, actif {e['heures_actives']} h ; "
              f"{e['vers_les_combles_kwh']} kWh montés aux combles ; mesuré rdc - combles "
              f"{e['rdc_moins_combles_mesure_k']:+.3f} K")


def presenter_postes_par_niveau(r: dict) -> None:
    par = r["postes_par_niveau_kwh"]
    noms = list(dict.fromkeys(k for n in NIVEAUX for k in par[n]))
    print("   bilan par niveau sur le verdict (kWh, + = gain) :" + "".join(f"{n:>10s}" for n in NIVEAUX))
    for k in noms:
        print(f"     {k:46s}" + "".join(f"{par[n].get(k, 0.0):10.1f}" for n in NIVEAUX))


def gradient_mesure(donnees: dict, heures: list) -> dict:
    """{niveau: (moyenne des 4 hauteurs - 110 cm, moyenne pondérée sur la hauteur - 110 cm)} en K, sur `heures`, les
    pièces pondérées comme `temperatures_par_niveau` ; l'escalier n'a pas de sonde à 110 cm et n'entre pas [D]."""
    rendu = {}
    for niveau, pieces in NIVEAUX.items():
        a_plat, pondere = [], []
        for t in heures:
            ligne = donnees["full2"].get(t)
            if not ligne:
                continue
            ecart_plat, ecart_pondere = {}, {}
            for p in pieces:
                v = {h: ligne.get(f"n2_aroom_{p}_{h}_AT") for h in HAUTEURS_SONDES}
                if None in v.values():
                    continue
                ecart_plat[p] = sum(v.values()) / 4.0 - v["110"]
                ecart_pondere[p] = sum(v[h] * w for h, w in POIDS_DES_HAUTEURS[niveau].items()) - v["110"]
            if ecart_plat:
                a_plat.append(moyenne_ponderee(ecart_plat, POIDS))
                pondere.append(moyenne_ponderee(ecart_pondere, POIDS))
        rendu[niveau] = (sum(a_plat) / len(a_plat), sum(pondere) / len(pondere))
    return rendu


def diagnostic_des_niveaux(donnees: dict, dossier: Path, phase: Phase, heures: list) -> None:
    """Les contrôles du partage entre niveaux (ticket « partage des niveaux ») : pertes par niveau du modèle contre la
    description, gradient mesuré, chauffage des pièces non chauffées en occupants et leur niveau."""
    print("\nLE PARTAGE ENTRE NIVEAUX, CONTRÔLES :")
    modele, _ = construire(dossier, "base")
    calcul, main = ua_par_niveau_du_modele(modele), ua_par_niveau_de_la_description()
    for n in NIVEAUX:
        postes_ = sorted(set(calcul[n]) | set(main[n]))
        print(f"   {n} : U×A du modèle contre la description, W/K : " + " ; ".join(
            f"{k} {calcul[n].get(k, 0.0):.1f} / {main[n].get(k, 0.0):.1f}" for k in postes_))
        print(f"     somme hors plafond entre niveaux : {sum(v for k, v in calcul[n].items() if 'entre' not in k):.1f} / "
              f"{sum(main[n].values()):.1f} W/K")
    g = gradient_mesure(donnees, heures)
    for n, (plat, pondere) in g.items():
        print(f"   gradient mesuré {n} : moyenne des 4 hauteurs - 110 cm {plat:+.2f} K ; pondérée sur la hauteur "
              f"{pondere:+.2f} K (poids " + ", ".join(f"{h} {w:.2f}" for h, w in POIDS_DES_HAUTEURS[n].items()) + ")")
    n2 = donnees["n2"]
    for n, pieces in NIVEAUX.items():
        kwh = {p: sum(n2[t].get(f"n2_aroom_{p}_heat_elP") or 0.0 for t in heures) / 1000.0 for p in pieces}
        print(f"   chauffage mesuré {n} sur le verdict, kWh : " + ", ".join(f"{p} {v:.1f}" for p, v in kwh.items()))


# --------------------------------------------------------------------------------------------------------------
# La phase occupants 1
# --------------------------------------------------------------------------------------------------------------
def heures_du_verdict(donnees: dict, phase: Phase, sans_fenetre: bool = False) -> list:
    """Les fins d'heure du verdict : la phase sans ses 3 premiers jours, sans l'accident (l'écart où les consignes
    changent) et, si `sans_fenetre`, sans les autres écarts au profil."""
    ecartes = [(d, f) for d, f, consignes in donnees["ecarts"] if consignes or sans_fenetre]
    return [t for t in sorted(donnees["n2"]) if phase.debut_verdict < t <= phase.fin
            and not any(d < t <= f for d, f in ecartes)]


def ecarts_horaires(calcule: list, mesure: list) -> dict:
    """Biais moyen relatif Σ(c - m) / Σm et écart type relatif (CV de l'écart quadratique),
    √(Σ(c - m)² / (n - 1)) / moyenne(m) [S : ASHRAE Guideline 14-2014, NMBE et CV(RMSE), signe : calcul moins mesure]."""
    n = len(mesure)
    somme = sum(mesure)
    carre = sum((c - m) ** 2 for c, m in zip(calcule, mesure))
    return {"biais": sum(c - m for c, m in zip(calcule, mesure)) / somme, "cv": math.sqrt(carre / (n - 1)) / (somme / n),
            "heures": n}


def ecarts_de_temperature(calcule: list, mesure: list) -> dict:
    n = len(mesure)
    return {"moyen_k": sum(c - m for c, m in zip(calcule, mesure)) / n,
            "quadratique_k": math.sqrt(sum((c - m) ** 2 for c, m in zip(calcule, mesure)) / n), "heures": n}


# Les critères d'été proposés le 12/12/2026, avant le calcul (LISEZMOI, partie 7, « L'expérience étendue ») [H] :
# la température maximale de la phase à 1 K près ; les heures au-dessus de chaque seuil à 20 % près, ou à 10 h près
# quand la mesure en compte moins de 50.
CRITERES_ETE = {"maximum_k": 1.0, "seuils_c": (26.0, 27.0), "heures_relatif": 0.20, "heures_absolu_h": 10,
                "heures_peu": 50}


def indicateurs_d_ete(calcule: list, mesure: list) -> dict:
    """Le maximum calculé et mesuré, et les heures au-dessus de chaque seuil de CRITERES_ETE."""
    rendu = {"max_calcule_c": round(max(calcule), 2), "max_mesure_c": round(max(mesure), 2)}
    for s in CRITERES_ETE["seuils_c"]:
        rendu[f"heures_sup_{s:.0f}"] = [sum(1 for v in calcule if v > s), sum(1 for v in mesure if v > s)]
    return rendu


def verdict_d_ete(e: dict) -> list:
    c = CRITERES_ETE
    ecart = e["max_calcule_c"] - e["max_mesure_c"]
    lignes = [f"maximum {e['max_calcule_c']:.1f} °C calculé, {e['max_mesure_c']:.1f} mesuré, {ecart:+.1f} K : "
              f"{_tient(abs(ecart) <= c['maximum_k'])} (±{c['maximum_k']:.0f} K)"]
    for s in c["seuils_c"]:
        cal, mes = e[f"heures_sup_{s:.0f}"]
        marge = c["heures_absolu_h"] if mes < c["heures_peu"] else c["heures_relatif"] * mes
        lignes.append(f"heures au-dessus de {s:.0f} °C : {cal} calculées, {mes} mesurées : {_tient(abs(cal - mes) <= marge)} "
                      f"(±{marge:.0f} h)")
    return lignes


def lancer(donnees: dict, dossier: Path, sortie: Path, variante: str, phase: Phase, facon: str):
    from rayflect import moteur

    idf = ecrire_le_calcul(donnees, dossier, sortie / f"{facon[:4]}_{variante}", variante, phase, facon)
    try:
        sql, journal = moteur.lancer(idf, sortie / "n2.epw")
    except moteur.CalculFautif as erreur:
        raise RuntimeError(f"{facon}, variante {variante} : {erreur}") from erreur
    return lire_sql(sql, phase), journal


def jouer_occupants(donnees: dict, dossier: Path, sortie: Path, variante: str, phase: Phase, facon: str) -> dict:
    """Un calcul de la phase à occupants, et ses critères [S : plan, partie 6]."""
    debut = time.time()
    r, journal = lancer(donnees, dossier, sortie, variante, phase, facon)
    rendu = {"variante": variante, "facon": facon, "duree_s": round(time.time() - debut, 1),
             "avertissements": journal.avertissements}
    calcule_h = chauffage_horaire_par_niveau(r)
    mesure_h = donnees["chauffage_par_niveau"]
    for cle, sans_fenetre in (("verdict", False), ("verdict_sans_fenetre", True)):
        heures = [t for t in heures_du_verdict(donnees, phase, sans_fenetre) if t in calcule_h["rdc"]]
        garder = set(heures).__contains__
        bloc = {"heures": len(heures)}
        cal = {n: sum(calcule_h[n][t] for t in heures) / 1000.0 for n in NIVEAUX}
        mes = {n: sum(mesure_h[n].get(t, 0.0) for t in heures) / 1000.0 for n in NIVEAUX}
        bloc.update({"calcule_kwh": {n: round(v, 1) for n, v in cal.items()},
                     "mesure_kwh": {n: round(v, 1) for n, v in mes.items()}})
        if facon == "besoin":
            bloc["rapport"] = round(sum(cal.values()) / sum(mes.values()), 3)
            bloc["rapport_par_niveau"] = {n: round(cal[n] / mes[n], 3) for n in NIVEAUX}
            maison_c = [sum(calcule_h[n][t] for n in NIVEAUX) for t in heures]
            maison_m = [sum(mesure_h[n].get(t, 0.0) for n in NIVEAUX) for t in heures]
            bloc["horaire"] = {k: round(v, 3) for k, v in ecarts_horaires(maison_c, maison_m).items()}
            bloc["horaire_par_niveau"] = {n: {k: round(v, 3) for k, v in ecarts_horaires(
                [calcule_h[n][t] for t in heures], [mesure_h[n].get(t, 0.0) for t in heures]).items()} for n in NIVEAUX}
        else:
            bloc["temperature"] = {}
            # La température mesurée à laquelle le calcul se compare : celle sur la hauteur pour la stratification.
            reference = donnees["consignes_stratifiees"] if _a(variante, "stratification") else donnees["consignes"]
            for n in NIVEAUX:
                air = r.get(("Zone Mean Air Temperature", n.upper()), {})
                hs = [t for t in heures if t in air and t in reference[n]]
                bloc["temperature"][n] = {k: round(v, 3) for k, v in ecarts_de_temperature(
                    [air[t] for t in hs], [reference[n][t] for t in hs]).items()}
                if phase.etendue and hs:
                    bloc["temperature"][n].update(indicateurs_d_ete([air[t] for t in hs], [reference[n][t] for t in hs]))
                chauffees = [t for t in hs if t in donnees["consignes_chauffees"][n]]
                bloc["temperature"][n]["moyen_k_pieces_chauffees"] = round(ecarts_de_temperature(
                    [air[t] for t in chauffees], [donnees["consignes_chauffees"][n][t] for t in chauffees])["moyen_k"], 3)
        if cle == "verdict":
            bilan = postes(r, phase.debut_verdict, phase.fin, garder)
            rendu["postes_kwh"] = {k: round(v, 1) for k, v in bilan.items()}
            rendu["postes_par_niveau_kwh"] = {n: {k: round(v, 1) for k, v in postes(
                r, phase.debut_verdict, phase.fin, garder, niveau=n).items()} for n in NIVEAUX}
            rendu["regression"] = regression_occupants(donnees, heures, calcule_h, facon)
        rendu[cle] = bloc
    toute = [t for t in sorted(donnees["n2"]) if phase.debut < t <= phase.fin and t in calcule_h["rdc"]]
    rendu["phase"] = {"calcule_kwh": round(sum(calcule_h[n][t] for n in NIVEAUX for t in toute) / 1000.0, 1),
                      "mesure_kwh": round(sum(mesure_h[n].get(t, 0.0) for n in NIVEAUX for t in toute) / 1000.0, 1),
                      "apports_kwh": round(sum(donnees["apports"][n].get(t, 0.0) for n in NIVEAUX for t in toute) / 1000, 1)}
    masse = [v for n in NIVEAUX for t, v in r.get(("Zone Ventilation Mass Flow Rate", n.upper()), {}).items()
             if phase.debut < t <= phase.fin]
    attendu = [donnees["ventilation"][n]["debit"].get(t, 0.0) * RHO_STANDARD / 3600.0 for n in NIVEAUX for t in toute]
    rendu["ventilation_kg"] = {"calcul": round(sum(masse) * 3600.0), "mesure": round(sum(attendu) * 3600.0)}
    return rendu


def regression_occupants(donnees: dict, heures: list, calcule_h: dict, facon: str):
    """Le critère ajouté de la partie 6 : la même régression P / ΔT = HTC - A S / ΔT, sur les mêmes heures, pour la
    mesure et le calcul ; P = chauffage + apports injectés (les 2 sont des chaleurs données à la maison) [D]. Besoin
    prédit seulement."""
    if facon != "besoin":
        return None
    meteo = donnees["meteo"]
    hs = [t for t in heures if t in donnees["consigne_maison"] and meteo.get(t, {}).get("AmbientAirTemperature") is not None]
    ti = [donnees["consigne_maison"][t] for t in hs]
    te = [meteo[t]["AmbientAirTemperature"] for t in hs]
    s = [max(meteo[t]["Radiation_Global"] or 0.0, 0.0) for t in hs]
    apports = [sum(donnees["apports"][n].get(t, 0.0) for n in NIVEAUX) for t in hs]
    p_mes = [sum(donnees["chauffage_par_niveau"][n].get(t, 0.0) for n in NIVEAUX) + a for t, a in zip(hs, apports)]
    p_cal = [sum(calcule_h[n][t] for n in NIVEAUX) + a for t, a in zip(hs, apports)]
    return {"mesure": regressions(hs, p_mes, ti, te, s), "calcul": regressions(hs, p_cal, ti, te, s)}


def _tient(ok: bool) -> str:
    return "tient" if ok else "NE TIENT PAS"


def verdict_occupants(r: dict, cle: str = "verdict") -> list:
    c, v = CRITERES_OCCUPANTS, r[cle]
    if r["facon"] == "besoin":
        h = v["horaire"]
        lignes = [f"énergie calculée / mesurée {v['rapport']:.3f} : {_tient(c['energie'][0] <= v['rapport'] <= c['energie'][1])}"
                  f" ({c['energie'][0]:.2f} à {c['energie'][1]:.2f})",
                  f"biais horaire {h['biais']:+.1%} : {_tient(abs(h['biais']) <= c['biais'])} (±{c['biais']:.0%})",
                  f"écart type relatif horaire {h['cv']:.1%} : {_tient(h['cv'] <= c['cv'])} ({c['cv']:.0%} au plus)"]
        if cle == "verdict" and r.get("regression"):
            rapport = r["regression"]["calcul"]["horaire"]["htc"] / r["regression"]["mesure"]["horaire"]["htc"]
            lignes.append(f"coefficient de déperdition calcul / mesure (critère ajouté) {rapport:.3f} : "
                          f"{_tient(c['htc'][0] <= rapport <= c['htc'][1])} ({c['htc'][0]:.2f} à {c['htc'][1]:.2f})")
        return lignes
    lignes = []
    for n, e in v["temperature"].items():
        lignes.append(f"{n} : écart moyen {e['moyen_k']:+.2f} K : {_tient(abs(e['moyen_k']) <= c['ecart_moyen_k'])} "
                      f"(±{c['ecart_moyen_k']:.0f}) ; écart quadratique {e['quadratique_k']:.2f} K : "
                      f"{_tient(e['quadratique_k'] <= c['ecart_quadratique_k'])} ({c['ecart_quadratique_k']} au plus)")
        if "max_calcule_c" in e:
            lignes += [f"{n} : {ligne}" for ligne in verdict_d_ete(e)]
    return lignes


def presenter_occupants(r: dict) -> None:
    nom = "besoin prédit" if r["facon"] == "besoin" else "température prédite"
    print(f"\n== {nom}, variante « {r['variante']} » ({r['duree_s']} s, {r['avertissements']} avertissements d'EnergyPlus)")
    f = r["phase"]
    print(f"   phase entière : chauffage calculé {f['calcule_kwh']:.1f} kWh, mesuré {f['mesure_kwh']:.1f} kWh ; apports "
          f"injectés {f['apports_kwh']:.1f} kWh ; air de la ventilation, calcul {r['ventilation_kg']['calcul']} kg, "
          f"mesure {r['ventilation_kg']['mesure']} kg")
    for cle, titre in (("verdict", "verdict"), ("verdict_sans_fenetre", "verdict sans la fenêtre du 30/01")):
        v = r[cle]
        print(f"   {titre} ({v['heures']} h) : calculé {sum(v['calcule_kwh'].values()):.1f} kWh (rdc "
              f"{v['calcule_kwh']['rdc']:.1f}, combles {v['calcule_kwh']['combles']:.1f}) ; mesuré "
              f"{sum(v['mesure_kwh'].values()):.1f} kWh (rdc {v['mesure_kwh']['rdc']:.1f}, combles "
              f"{v['mesure_kwh']['combles']:.1f})")
        if r["facon"] == "besoin":
            print(f"     par niveau : rapport rdc {v['rapport_par_niveau']['rdc']:.3f}, combles "
                  f"{v['rapport_par_niveau']['combles']:.3f} ; horaire rdc biais {v['horaire_par_niveau']['rdc']['biais']:+.1%}"
                  f" CV {v['horaire_par_niveau']['rdc']['cv']:.1%}, combles biais "
                  f"{v['horaire_par_niveau']['combles']['biais']:+.1%} CV {v['horaire_par_niveau']['combles']['cv']:.1%}")
        else:
            for n, e in v["temperature"].items():
                print(f"     {n} : contre les seules pièces chauffées, écart moyen {e['moyen_k_pieces_chauffees']:+.2f} K")
        for ligne in verdict_occupants(r, cle):
            print(f"     -> {ligne}")
    if r.get("regression"):
        for qui in ("mesure", "calcul"):
            g = r["regression"][qui]
            print(f"   régression (chauffage + apports), {qui:6s} : horaire {g['horaire']['htc']:.1f} W/K "
                  f"({g['horaire']['points']} h) ; journalière {g['journaliere']['htc']:.1f} W/K")
    print("   bilan sur les heures du verdict (kWh apportés, + = gain) :")
    for k, v in r["postes_kwh"].items():
        print(f"     {k:46s} {v:8.1f} kWh")
    presenter_postes_par_niveau(r)


def main_occupants(dossier: Path, sortie: Path, phase: Phase, variantes: list) -> int:
    debut = time.time()
    donnees = preparer(dossier, sortie, phase)
    n2 = donnees["n2"]
    print(f"MAISONS JUMELLES, N2, {phase.nom.upper()}, niveau « tout connu »")
    if phase.enjambe:
        print(f"   météo : 2018 {donnees['heures_mesurees']} heures de la station, 2019 {donnees['heures_mesurees_2019']} ; "
              f"le reste ERA5 ; janvier à juin pris en 2019")
    else:
        print(f"   météo : {phase.annee} {donnees['heures_mesurees']} heures de la station ; le reste ERA5")
    for d, f, consignes in donnees["ecarts"]:
        nature = "ACCIDENT, consignes du profil « occupants 2 »" if consignes else "fenêtre ou porte hors du profil"
        print(f"   écart au profil ({nature}) : heures qui finissent du {d + timedelta(hours=1):%d/%m/%Y %H:%M} au "
              f"{f:%d/%m/%Y %H:%M} ({round((f - d).total_seconds() / 3600)} h)"
              + (" : sorti du verdict" if consignes else " : verdict donné avec et sans"))
    mesure = sum(v for n in NIVEAUX for t, v in donnees["chauffage_par_niveau"][n].items()
                 if phase.debut < t <= phase.fin) / 1000.0
    apports = sum(v for n in NIVEAUX for t, v in donnees["apports"][n].items() if phase.debut < t <= phase.fin) / 1000.0
    source = CHAUFFAGE_MESURE_PHASE_KWH.get(phase.nom, 0)
    print(f"   mesuré sur la phase : chauffage {mesure:.1f} kWh (la source : {source:.0f}), "
          f"apports injectés {apports:.1f} kWh (la source : {APPORTS_MESURES_KWH.get(phase.nom, 0):.0f})")
    heures = heures_du_verdict(donnees, phase)
    meteo = donnees["meteo"]
    for n in NIVEAUX:
        air = donnees["ventilation"][n]
        hs = [t for t in air["debit"] if phase.debut < t <= phase.fin]
        sou, ext = sum(air["debit"][t] for t in hs) / len(hs), sum(air["extraction"].get(t, 0.0) for t in hs) / len(hs)
        elec = [sum(n2[t].get(c) or 0.0 for c in ELECTRIQUE_DU_SOUFFLAGE[n]) for t in hs]
        print(f"   ventilation {n} : soufflé {sou:.1f} m³/h, extrait {ext:.1f} m³/h en moyenne (équilibre supposé) ; "
              f"ventilateur et préchauffage {sum(elec) / 1000:.1f} kWh, dans la température soufflée")
        vh = [t for t in heures if t in air["soufflage"] and air["debit"][t] > 1.0
              and meteo.get(t, {}).get("AmbientAirTemperature") is not None]
        souffle = sum(air["soufflage"][t] for t in vh) / len(vh)
        dehors = sum(meteo[t]["AmbientAirTemperature"] for t in vh) / len(vh)
        hausse = sum(sum(n2[t].get(c) or 0.0 for c in ELECTRIQUE_DU_SOUFFLAGE[n])
                     / apport_de_l_air_souffle(air["debit"][t], 1.0, 0.0) for t in vh) / len(vh)
        print(f"     sur le verdict : soufflé {souffle:.2f} °C, dehors {dehors:.2f} °C, soit {souffle - dehors:+.2f} K, dont "
              f"{hausse:.2f} K expliqués par le ventilateur et le préchauffage")
    for n in NIVEAUX:
        ecart = [donnees["consignes"][n][t] - donnees["consignes_chauffees"][n][t] for t in heures
                 if t in donnees["consignes"][n] and t in donnees["consignes_chauffees"][n]]
        print(f"   {n} : toutes les pièces moins les pièces chauffées, {sum(ecart) / len(ecart):+.2f} K en moyenne "
              f"sur le verdict (limite du découpage en 2 zones)")
    diagnostic_des_niveaux(donnees, dossier, phase, heures)
    rendus = []
    for facon in (("temperature",) if phase.etendue else ("besoin", "temperature")):   # sans chauffage : la température
        for v in variantes:
            r = jouer_occupants(donnees, dossier, sortie, v, phase, facon)
            presenter_occupants(r)
            rendus.append(r)
    (sortie / f"{phase.cle}.json").write_text(json.dumps(rendus, indent=1, ensure_ascii=False, default=str),
                                              encoding="utf-8")
    print(f"\ndurée totale {time.time() - debut:.0f} s ; résultats dans {sortie}")
    return 0


VARIANTES_OCCUPANTS = ("base", "albedo_023", "une_zone", "pieces_chauffees", "cave_moins_1k", "infiltration_004",
                       "convectif",     # dans l'ordre des causes de la fin de la partie 6 du plan
                       "soufflage_mesure", "gaines_au_rdc")   # l'ancienne base ; le diagnostic des gaines


def main(argv: list) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    argv = list(argv)
    phase = CHAUFFE
    if "--phase" in argv:
        k = argv.index("--phase")
        phase = PHASES[argv[k + 1]]
        del argv[k:k + 2]
    dossier = Path(argv[1]) if len(argv) > 1 else mj.DOSSIER_DEFAUT
    sortie = Path(argv[2]).resolve() if len(argv) > 2 else (mj.RACINE / "verification" / "sorties" / f"mj_{phase.cle}")
    mj._verifier_donnees(dossier)
    sortie.mkdir(parents=True, exist_ok=True)
    if phase is not CHAUFFE:
        demandees = argv[3:] or list(VARIANTES_OCCUPANTS)
        return main_occupants(dossier, sortie, phase, ["base"] + [v for v in demandees if v != "base"])
    variantes = ["base", "albedo_023"] + [v for v in argv[3:] if v not in ("base", "albedo_023")]
    debut = time.time()
    donnees = preparer(dossier, sortie)
    print("MAISONS JUMELLES, N2, CHAUFFE CONSTANTE, besoin prédit, niveau « tout connu »")
    print(f"   météo : {donnees['heures_mesurees']} heures de la station, {donnees['heures_completees']} complétées "
          f"({donnees['dit_meteo']}) ; {donnees['heures_incompletes']} heures mesurées incomplètes écartées")
    for remarque in donnees["remarques_meteo"]:
        if remarque.startswith("calage"):
            print(f"   {remarque}")
    total = chauffage_mesure(donnees["n2"], DEBUT_PHASE, FIN_PHASE)
    print(f"   chauffage mesuré sur la phase : {sum(total.values()):.1f} kWh (la source : {CHAUFFAGE_MESURE_KWH:.0f}) ; "
          f"brasseurs {sum(v for t, v in donnees['brasseurs'].items() if DEBUT_PHASE < t <= FIN_PHASE) / 1000:.1f} kWh "
          f"({BRASSEURS_PAR_CANAL} × le canal des prises [S : liste des canaux])")
    p = ponts_par_zone()
    print(f"   ponts thermiques posés : rdc {p['rdc']:.1f} W/K, combles {p['combles']:.1f} W/K, vers la cave {p['cave']:.1f} W/K")
    diagnostic_des_niveaux(donnees, dossier, CHAUFFE,
                           [t for t in sorted(donnees["n2"]) if DEBUT_VERDICT < t <= FIN_PHASE])
    rendus = []
    for v in variantes:
        r = jouer(donnees, dossier, sortie, v)
        presenter(r)
        rendus.append(r)
    print("\nCE QUE L'ÉTUDE SAIT DIRE DE CETTE MAISON (rayflect.etude) :")
    for grandeur, sait, comment in releve_de_l_etude():
        print(f"   {sait:9s} {grandeur} : {comment}")
    print(f"   l'étude la plus complète possible : {etude_acceptee(sortie)}")
    print("\nAJOUTÉ PAR LE SCRIPT (ce que l'étude ne sait pas dire) :")
    for ligne in AJOUTS:
        print(f"   - {ligne}")
    print("\nNON MODÉLISÉ :")
    for ligne in NON_MODELISE:
        print(f"   - {ligne}")
    (sortie / "chauffe_constante.json").write_text(json.dumps(rendus, indent=1, ensure_ascii=False, default=str),
                                                   encoding="utf-8")
    print(f"\ndurée totale {time.time() - debut:.0f} s ; résultats dans {sortie}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

"""Les systèmes de chauffage et de climatisation : de ce que les locaux demandent à ce que la machine consomme.

Le calcul thermique rend des BESOINS, heure par heure (système idéal d'EnergyPlus). Ce module les fait passer par une
installation décrite : un générateur, un réseau, des émetteurs, une régulation, et un climatiseur. Tout est facultatif
et ne s'applique qu'à une étude qui le demande (`[energie] chauffage` parmi `GENERATEURS`, ou `[energie.installation]
climatiseur`) : une étude qui garde les anciennes clés (`gaz`, `pac`...) rend les mêmes chiffres qu'avant.

LA CHAÎNE DE L'INSTALLATION, celle de la méthode 3CL-DPE 2021 (§9.1.2 p. 59) : Ich = 1 / (Rg × Re × Rd × Rr), le
rendement de génération, d'émission, de distribution et de régulation. Re, Rd et Rr sont lus dans ses tableaux
(§12.1 à 12.3 p. 75-76). La chaleur produite de chaque heure est le besoin divisé par Re × Rd × Rr [D].

LE GÉNÉRATEUR.
  - Pompe à chaleur air-eau : la FORME du COP de chaque heure selon l'écart entre le départ d'eau et l'air du dehors
    est la régression de Ruhnau et al. (2019, équations 4 à 6). Le départ suit la loi d'eau de l'article (radiateurs
    40 - T, plancher 30 - 0,5 T), ou une loi d'eau droite donnée par sa température au jour de base [D]. Cette
    régression vient de données de catalogues de PAC à vitesse fixe, pas de mesures : elle ne donne que la forme. Le
    NIVEAU est réglé, comme pour l'air-air, sur le SCOP donné, sinon sur le SCOP par défaut de la 3CL (§12.4.2) [D].
  - Pompe à chaleur air-air : la forme du COP selon la température du dehors est la courbe générique d'une pompe à
    chaleur à détente directe livrée avec EnergyPlus (HPACHeatEIRFT) ; son niveau est réglé pour que le COP
    saisonnier de la référence vaille le SCOP donné, sinon le SCOP par défaut de la 3CL (§12.4.2 p. 77) [D].
  - L'une et l'autre perdent de la puissance quand il fait froid ; ce qu'elles ne couvrent pas est fourni par un appoint
    à effet Joule, de rendement 1 (3CL §12.4.1). Air-eau : selon l'air du dehors et le départ d'eau, une régression sur
    des mesures de certification de PAC à vitesse fixe (hplib, modèle générique), rapportée à 7 °C dehors et 35 °C de
    départ [S, D] ; au-dessus de 55 °C de départ ou sous -15 °C dehors, hors de son domaine et du côté optimiste, la
    convention ci-dessous la remplace, plafonnée par sa valeur au bord. À côté, la puissance requise par la matrice par
    défaut de la méthode Th-BCE (puissance fournie = puissance absorbée × COP, interpolée) [S] : une convention
    réglementaire qui tient lieu d'essai absent, pénalisante par construction, donc un majorant
    (`puissance_par_la_convention = true` la prend pour le calcul). Air-air : la courbe HPACHeatCapFT d'EnergyPlus [S],
    que l'air-eau prenait avant le 10/12/2026 [H] (`puissance_par_la_courbe_air_air = true` rend cet ancien calcul).
  - Chaudières gaz et fioul (classique, standard, basse température, condensation) : le rendement de génération de la
    3CL (§13.2 p. 78-92), ses valeurs par défaut (§13.2.2 p. 86-87), son profil de charge conventionnel (§13.2.1.1),
    pondéré par le rapport entre la puissance de la chaudière et la puissance au jour de base (§13.2.1.2).
  - Effet Joule direct (Rg 1), chaudière électrique (0,97), sous-station de réseau de chaleur (0,97) : 3CL §12.4.1.
  - Poêles et inserts à bois : 3CL §13.1 p. 78.
LA CLIMATISATION. Un split, un VRV ou un groupe d'eau glacée à condensation par air : l'EER de chaque heure suit une
courbe d'EnergyPlus selon la température du dehors (split et VRV : HPACCOOLEIRFT, intérieur au point nominal de la
courbe ; groupe d'eau glacée : AC_2010_PA_EIRFT, eau glacée à 6,67 °C) ; son niveau est réglé pour que l'EER saisonnier
de la référence vaille 0,95 × SEER, la règle de la 3CL (§10.3 p. 69), avec le SEER donné, sinon celui de la 3CL.

LA MACHINE EST LA MÊME DANS TOUS LES SCÉNARIOS. Sa puissance, si elle n'est pas donnée, et le niveau de ses courbes sont
fixés sur le scénario de référence (le premier). Un scénario mieux isolé garde la chaudière de la référence, plus
grande que son besoin ; une PAC garde sa puissance, et l'appoint baisse. La puissance qu'il FAUDRAIT à chaque
scénario est rendue à côté (`puissance_requise_kw`), avec son écart à la référence : c'est la réponse à « de combien
baisse la puissance de ma PAC si j'isole ».

CE QUI N'EST PAS COMPTÉ. Le dégivrage de la PAC air-air (EnergyPlus le modélise à part de la courbe reprise ici : le COP
est trop haut sous 5 °C environ) et de la PAC air-eau (ni la matrice de la Th-BCE ni la régression de hplib ne le
séparent) ; la charge partielle et les cycles marche-arrêt d'une PAC ou d'un climatiseur ; les
auxiliaires (pompes, ventilateurs) ; l'eau chaude sanitaire ; les chaudières bois (tableau de la 3CL non repris) ; la
puissance d'un émetteur à eau selon sa température (seule la puissance que demande la pièce est rendue).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, fields
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

LU_LE = "09/12/2026"
SOURCE_3CL = ("méthode 3CL-DPE 2021, annexe 1 de l'arrêté du 31 mars 2021, version consolidée « dernière mise à jour "
              "octobre 2021 » (rt-re-batiment.developpement-durable.gouv.fr, consolide_annexe_1_arrete_du_31_03_2021_relatif"
              f"_aux_methodes_et_procedures_applicables.pdf), lue le {LU_LE}")
SOURCE_RUHNAU = ("Ruhnau, Hirth et Praktiknjo, « Time series of heat demand and heat pump efficiency for energy system "
                 "modeling », Scientific Data 6:189 (2019), doi:10.1038/s41597-019-0199-y, licence CC BY 4.0, partie "
                 f"Methods, équations 4 à 6 et facteur 0,85, lu le {LU_LE}")
SOURCE_DX = ("EnergyPlus 25.2, fichier d'exemple ExampleFiles/HeatPump.idf, courbes HPACHeatCapFT, HPACHeatEIRFT et "
             f"HPACCOOLEIRFT (lignes 1083 à 1151), lu le {LU_LE}")
SOURCE_EAU_GLACEE = ("EnergyPlus 25.2, fichier d'exemple ExampleFiles/ASHRAE901_SchoolSecondary_STD2019_Denver.idf, "
                     f"groupe à condensation par air, courbe AC_2010_PA_EIRFT (lignes 26882 et 30529), lu le {LU_LE}")
LU_LE_PUISSANCE = "10/12/2026"
SOURCE_TH_BCE = ("méthode Th-BCE 2020, annexe III de l'arrêté du 4 août 2021, version consolidée du 19 mars 2026 "
                 "(rt-re-batiment.developpement-durable.gouv.fr, annexeiii_arrete_4_aout_2021_complet_compresse.pdf), "
                 "fiche C_Gen_Thermodynamique électrique, §8.23.3.3.1 « PAC air extérieur / eau », figure 117 et "
                 "tableaux 150 à 152 p. 762 à 765, interpolation p. 811 et 812, puissance fournie à pleine charge = "
                 "puissance absorbée × COP p. 813 ; les mêmes coefficients que la méthode Th-BCE 2012 (annexe à l'arrêté "
                 f"du 30 avril 2013, §10.21.3.3.1, tableaux 132 et 133 p. 721 à 727), lu le {LU_LE_PUISSANCE}")
SOURCE_HPLIB = ("hplib, Tjaden, Hoops et Rösken, « RE-Lab-Projects/hplib: heat pump library » v2.0, Zenodo, "
                "doi:10.5281/zenodo.5521597 (github.com/FZJ-IEK3-VSA/hplib, code sous licence MIT, base hplib_database.csv "
                "sous licence CC BY 4.0, tirée des mesures de certification Heat Pump Keymark) : modèle générique "
                "air-eau tout-ou-rien, groupe 4, « Generic_average », coefficients de P_el et du COP recopiés, "
                f"puissance recalculée ici, lu le {LU_LE_PUISSANCE}")


class SystemeInvalide(ValueError):
    """L'installation décrite ne peut pas être suivie : le message dit quoi corriger."""


# ---------------------------------------------------------------------------------------------------------------
# Les tableaux de la 3CL-DPE 2021 [S], lus dans le texte consolidé d'octobre 2021 (voir SOURCE_3CL).
# ---------------------------------------------------------------------------------------------------------------

# §12.1 p. 75-76, rendement d'émission Re. §12.3 p. 76, rendement de régulation Rr.
# (nom, Re, ligne du tableau Re, famille, classe de température 3CL des tableaux Tfonc)
EMETTEURS = {
    "radiateurs": (0.95, "autres équipements", "eau", "haute"),
    "radiateurs_basse_temperature": (0.95, "autres équipements", "eau", "moyenne"),   # « radiateur à chaleur douce »
    "plancher_chauffant": (1.0, "plancher chauffant", "eau", "basse"),
    "soufflage": (0.95, "soufflage d'air chaud", "air", None),
    "convecteurs": (0.95, "convecteur électrique NFC, NF** et NF***", "joule", None),
    "panneaux_rayonnants": (0.97, "panneau rayonnant ou radiateur électrique NFC, NF** et NF***", "joule", None),
    "poele": (0.95, "autres équipements", "poele", None),
}
RR_RADIATEURS_AVEC_ROBINETS = 0.95      # radiateur eau chaude avec robinet thermostatique
RR_RADIATEURS_SANS_ROBINETS = 0.90      # sans robinet thermostatique
RR_PLANCHER_EAU = {"individuel": 0.95, "collectif": 0.90}
RR_AIR_SOUFFLE = 0.96
RR_CONVECTEUR = 0.99                    # convecteur, panneau rayonnant ou radiateur électrique NF
RR_POELE = 0.80                         # poêle charbon / bois / fioul / GPL ou insert
# §12.2 p. 76, rendement de distribution Rd : (non isolé, isolé). Fluide frigorigène et pas de réseau : 1.
RD_EAU = {("collectif", "haute"): (0.85, 0.87), ("collectif", "basse"): (0.87, 0.90),
          ("individuel", "basse"): (0.91, 0.95), ("individuel", "haute"): (0.88, 0.92)}
SEUIL_HAUTE_TEMPERATURE_C = 65.0        # « haute température (≥ 65 °C) »
# §12.4.1 p. 76.
RG_JOULE, RG_CHAUDIERE_ELECTRIQUE, RG_RESEAU_DE_CHALEUR = 1.0, 0.97, 0.97
# §13.1 p. 78, poêles et inserts : (dernière année d'installation, Rg). Bûches : sans label Flamme verte.
POELE_BOIS_BUCHE = ((1989, 0.50), (2004, 0.60), (9999, 0.65))
POELE_GRANULES_SANS_LABEL = 0.80        # installé avant 2012 ou sans label Flamme verte
# §12.4.2 p. 77, SCOP par défaut des PAC (avant 2008 : un COP). Colonnes : avant 2008, 2008-2014, 2015-2016, 2017 et après
# pour l'air-eau ; avant 2008, 2008-2014, 2015 et après pour l'air-air.
SCOP_AIR_EAU = {("H1H2", "autres"): (2.2, 2.4, 2.6, 2.8), ("H1H2", "plancher"): (2.4, 2.6, 2.9, 3.2),
                ("H3", "autres"): (2.5, 2.8, 3.0, 3.2), ("H3", "plancher"): (2.9, 3.1, 3.5, 3.8)}
SCOP_AIR_AIR = {"H1H2": (2.2, 2.3, 3.0), "H3": (2.4, 2.6, 3.3)}
# §10.3 p. 69 : EER = 0,95 × SEER ; SEER par défaut, colonnes avant 2008 (un EER), 2008-2014, 2015 et après.
EER_SUR_SEER = 0.95
SEER_3CL = {"H1H2": (3.6, 6.5, 6.7), "H3": (3.25, 5.7, 7.5)}
# §13.2.1.1 p. 79 : profil de charge conventionnel, taux de charge au milieu de chaque classe de 10 %.
TAUX_DE_CHARGE = (0.05, 0.15, 0.25, 0.35, 0.45, 0.55, 0.65, 0.75, 0.85, 0.95)
PONDERATIONS = (0.1, 0.25, 0.2, 0.15, 0.1, 0.1, 0.05, 0.025, 0.025, 0.0)
# §13.2.1.4 p. 82 : coefficient de conversion PCS / PCI.
K_PCS_PCI = {"gaz": 1.11, "fioul": 1.07, "propane": 1.09, "bois": 1.08}
# §13.2.2.4 p. 90 : puissance nominale estimée, Pch = 1,2 × GV × (19 - Tbase) / (1000 × 0,95³).
SURPUISSANCE_3CL = 1.2 / 0.95 ** 3
# §13.2.2 p. 87 : QP0 des chaudières récentes = Pn × (E + F × log Pn) / 100, avec un ventilateur dans le circuit de
# combustion [H : le cas courant d'une chaudière récente ; sans ventilateur, E = 2,5 et F = -0,8].
E_QP0, F_QP0 = 1.75, -0.55
# §13.2.1.5 et 13.2.1.6 p. 84-86 : Tfonc_100 et Tfonc_30, selon la classe de l'émetteur et sa période (avant 1981,
# 1981 à 2000, après 2000).
TFONC_100 = {"basse": (60, 35, 35), "moyenne": (80, 70, 60), "haute": (80, 70, 70)}
TFONC_30 = {"condensation": {"basse": (32, 24.5, 24.5), "moyenne": (38, 35, 32), "haute": (38, 35, 35)},
            "basse_temperature": {"basse": (42.5, 35, 35), "moyenne": (48.5, 45.5, 42.5), "haute": (48.5, 45.5, 45.5)},
            "standard_jusqu_en_1990": {"basse": (53, 50, 50), "moyenne": (59, 56, 53), "haute": (59, 56, 56)},
            "standard_depuis_1991": {"basse": (49.5, 45, 45), "moyenne": (55.5, 52.5, 49.5),
                                     "haute": (55.5, 52.5, 52.5)}}


def _log(pn: float) -> float:
    return math.log10(max(pn, 1e-6))


def _chaudiere_gaz(sorte: str, annee: int, pn: float) -> Tuple[float, float, float, float]:
    """(Rpn %, Rpint % en PCI, QP0 kW, veilleuse W) d'une chaudière gaz, 3CL §13.2.2 p. 86 [S]."""
    lg = _log(pn)
    if sorte == "classique":
        qp0 = 0.04 if annee <= 1980 else 0.02 if annee <= 1985 else 0.015
        return 84 + 2 * lg, 80 + 3 * lg, qp0 * pn, 240 if annee <= 1980 else 150
    if sorte == "standard":
        qp0 = 0.012 * pn if annee <= 2000 else 0.01 * pn if annee <= 2015 else pn * (E_QP0 + F_QP0 * lg) / 100
        return 84 + 2 * lg, 80 + 3 * lg, qp0, 120 if annee <= 2000 else 0
    if sorte == "basse_temperature":
        qp0 = 0.012 * pn if annee <= 2000 else 0.01 * pn if annee <= 2015 else pn * (E_QP0 + F_QP0 * lg) / 100
        return 87.5 + 1.5 * lg, 87.5 + 1.5 * lg, qp0, 120 if annee <= 2000 else 0
    if annee <= 2015:
        return 91 + lg, 97 + lg, 0.01 * pn, 150 if annee <= 1985 else 120 if annee <= 2000 else 0
    if pn <= 70:
        return 91 + 3 * lg, 103 + 2.5 * lg, 0.005 * pn, 0
    if pn <= 400:
        return 94 + lg, 105 + 0.5 * lg, 0.003 * pn, 0
    return 96.6, 106.3, 0.003 * pn, 0


def _chaudiere_fioul(sorte: str, annee: int, pn: float) -> Tuple[float, float, float, float]:
    """(Rpn %, Rpint % en PCI, QP0 kW, veilleuse W) d'une chaudière fioul, 3CL §13.2.2 p. 86-87 [S] ; pas de veilleuse."""
    lg = _log(pn)
    if sorte == "classique":
        qp0 = 0.04 if annee < 1970 else 0.03 if annee <= 1975 else 0.02 if annee <= 1980 else 0.01
        return 84 + 2 * lg, 80 + 3 * lg, qp0 * pn, 0
    if sorte == "standard":
        qp0 = 0.01 * pn if annee <= 2015 else pn * (E_QP0 + F_QP0 * lg) / 100
        return 84 + 2 * lg, 80 + 3 * lg, qp0, 0
    if sorte == "basse_temperature":
        qp0 = 0.01 * pn if annee <= 2015 else pn * (E_QP0 + F_QP0 * lg) / 100
        return 87.5 + 1.5 * lg, 87.5 + 1.5 * lg, qp0, 0
    if annee <= 2015:
        return 91 + lg, 97 + lg, 0.01 * pn, 0
    if pn <= 70:
        return 91 + 3 * lg, 98 + 3 * lg, 0.005 * pn, 0
    if pn <= 400:
        return 94 + lg, 100 + lg, 0.006 * pn, 0
    return 96.6, 102.6, 0.003 * pn, 0


def _rang_de_periode(annee: int) -> int:
    """La colonne des tableaux Tfonc de la 3CL : avant 1981, 1981 à 2000, après 2000."""
    return 0 if annee < 1981 else 1 if annee <= 2000 else 2


def rendement_de_chaudiere(energie: str, sorte: str, annee: int, emetteurs: int, classe: str, pn_kw: float,
                           puissance_au_jour_de_base_kw: float, veilleuse: bool = False) -> float:
    """Le rendement de génération annuel moyen en PCI d'une chaudière, 3CL §13.2.1 à 13.2.4 (p. 79-92) [S].

    `emetteurs` : l'année d'installation des émetteurs. Le terme GV × (Tcons - Tbase) de Cdimref est remplacé par la
    puissance que demande le bâtiment au jour de base, qui est la même grandeur [D]. La régulation est supposée
    présente [H]."""
    k = K_PCS_PCI[energie]
    rpn, rpint, qp0, veil_w = (_chaudiere_gaz if energie == "gaz" else _chaudiere_fioul)(sorte, annee, pn_kw)
    rpn, rpint = rpn / k, rpint / k                     # en PCS
    qp0, pveil = qp0 * k, (veil_w / 1000.0 * k if veilleuse else 0.0)
    rang = _rang_de_periode(emetteurs)
    t100 = TFONC_100[classe][rang]
    if sorte in ("classique", "standard"):
        table = "standard_jusqu_en_1990" if annee <= 1990 else "standard_depuis_1991"
        t30 = TFONC_30[table][classe][rang]
        a, b = rpint + 0.1 * (50 - t30), rpn + 0.1 * (70 - t100)
        qp30, qp100 = 0.3 * pn_kw * (100 - a) / a, pn_kw * (100 - b) / b

        def pertes(x: float) -> float:
            if x <= 0.3:
                return (qp30 - 0.15 * qp0) * x / 0.3 + 0.15 * qp0
            return (qp100 - qp30) * x / 0.7 + qp30 - (qp100 - qp30) * 0.3 / 0.7
    else:
        t30 = TFONC_30[sorte][classe][rang]
        c, d = (0.1, 40) if sorte == "basse_temperature" else (0.2, 33)
        a, b = rpint + c * (d - t30), rpn + 0.1 * (70 - t100)
        qp30, qp100 = 0.3 * pn_kw * (100 - a) / a, pn_kw * (100 - b) / b
        qp15 = qp30 / 2

        def pertes(x: float) -> float:
            if x <= 0.15:
                return (qp15 - 0.15 * qp0) * x / 0.15 + 0.15 * qp0
            if x <= 0.3:
                return (qp30 - qp15) * x / 0.15 + qp15 - (qp30 - qp15) * 0.15 / 0.15
            return (qp100 - qp30) * x / 0.7 + qp30 - (qp100 - qp30) * 0.3 / 0.7
    cdimref = pn_kw / puissance_au_jour_de_base_kw
    fourni = consomme = 0.0
    for tch, poids in zip(TAUX_DE_CHARGE, PONDERATIONS):
        final = tch if tch == 0.95 else min(tch / cdimref, 1.0)
        px = pn_kw * final
        fourni += px * poids
        consomme += poids * (px + pertes(final))
    return k * fourni / (consomme + 0.45 * qp0 + pveil)


# ---------------------------------------------------------------------------------------------------------------
# Les courbes des machines.
# ---------------------------------------------------------------------------------------------------------------

def _borne(x: float, bas: float, haut: float) -> float:
    return min(max(x, bas), haut)


def puissance_relative_pac(t_c: float) -> float:
    """HPACHeatCapFT d'EnergyPlus [S : SOURCE_DX], valable de -20 à 20 °C ; vaut 1,00 à 8,33 °C [D]."""
    t = _borne(t_c, -20.0, 20.0)
    return 0.758746 + 0.027626 * t + 0.000148716 * t ** 2 + 0.0000034992 * t ** 3


# La matrice par défaut des PAC air extérieur / eau de la méthode Th-BCE [S : SOURCE_TH_BCE]. Lignes : le départ d'eau
# (25, 35, 45, 55, 65 °C ; le tableau les range par leur température aval moyenne, 23,5, 32,5, 42,5, 51 et 60 °C, que
# le départ suit pas à pas : interpoler sur l'un ou sur l'autre rend la même valeur [D]). Colonnes : l'air du dehors.
# Pivot : 7 °C dehors, 35 °C de départ. Chaque coefficient Cnn passe d'une valeur de la matrice à sa voisine (tableaux
# 151 et 152) : la colonne du pivot d'abord, de départ en départ, puis chaque ligne, de 7 °C vers -7, 2, 20 et de -7
# vers -15 °C.
AMONT_TH_BCE = (-15.0, -7.0, 2.0, 7.0, 20.0)
DEPART_TH_BCE = (25.0, 35.0, 45.0, 55.0, 65.0)
# Puissance absorbée : Cnnav_Pabs(23,5 ; 32,5), (42,5 ; 32,5), (51 ; 42,5), (60 ; 51) ; Cnnam_Pabs(-7 ; 7), (2 ; 7),
# (20 ; 7), (-15 ; -7), « indépendants de la puissance thermique ».
CNNAV_PABS = (1.09, 0.9, 0.915, 0.91)
CNNAM_PABS = (0.86, 0.95, 1.13, 0.92)
# COP : les mêmes pas ; Cnnam_COP(-7 ; 7) vaut 0,50 sous 100 kW de puissance nominale à 7 °C, 0,60 au-dessus.
CNNAV_COP = (1.10, 0.8, 0.8, 0.8)
CNNAM_COP = {False: (0.50, 0.80, 1.25, 0.80), True: (0.60, 0.80, 1.25, 0.80)}
SEUIL_GROSSE_PAC_KW = 100.0


def _matrice(cnnav: Tuple[float, ...], cnnam: Tuple[float, ...]) -> Tuple[Tuple[float, ...], ...]:
    """La matrice remplie depuis le pivot (valeur 1), comme la méthode le fait (équations 1239 et 1240) : [départ][dehors]."""
    bas, d45, d55, d65 = cnnav
    colonne = (bas, 1.0, d45, d45 * d55, d45 * d55 * d65)
    m7, a2, a20, m15 = cnnam
    ligne = (m7 * m15, m7, a2, 1.0, a20)
    return tuple(tuple(c * a for a in ligne) for c in colonne)


MATRICE_PABS = _matrice(CNNAV_PABS, CNNAM_PABS)
MATRICE_COP = {grosse: _matrice(CNNAV_COP, CNNAM_COP[grosse]) for grosse in (False, True)}


def _encadrer(x: float, noeuds: Tuple[float, ...]) -> Tuple[int, float]:
    """L'indice du nœud bas et le poids du nœud haut ; hors de la matrice, la valeur du bord (Th-BCE p. 811)."""
    if x <= noeuds[0]:
        return 0, 0.0
    if x >= noeuds[-1]:
        return len(noeuds) - 2, 1.0
    i = next(k for k in range(len(noeuds) - 1) if x <= noeuds[k + 1])
    return i, (x - noeuds[i]) / (noeuds[i + 1] - noeuds[i])


def _bilineaire(matrice: Tuple[Tuple[float, ...], ...], t_c: float, depart_c: float) -> float:
    ia, ca = _encadrer(t_c, AMONT_TH_BCE)
    iv, cv = _encadrer(depart_c, DEPART_TH_BCE)
    return ((1 - ca) * (1 - cv) * matrice[iv][ia] + ca * (1 - cv) * matrice[iv][ia + 1]
            + cv * (1 - ca) * matrice[iv + 1][ia] + ca * cv * matrice[iv + 1][ia + 1])


def puissance_relative_air_eau(t_c: float, depart_c: float, plus_de_100_kw: bool = False) -> float:
    """La puissance d'une PAC air-eau à pleine charge, rapportée à celle de 7 °C dehors et 35 °C de départ : puissance
    absorbée × COP, chacun interpolé dans la matrice par défaut de la méthode Th-BCE [S : SOURCE_TH_BCE]. Une
    convention réglementaire : elle tient lieu d'essai, pénalisante par construction, donc un majorant de la puissance
    requise, pas une estimation (le défaut est puissance_relative_air_eau_mesuree). `plus_de_100_kw` : la puissance
    nominale à 7 °C dépasse 100 kW (le COP baisse moins par -7 °C)."""
    return _bilineaire(MATRICE_PABS, t_c, depart_c) * _bilineaire(MATRICE_COP[plus_de_100_kw], t_c, depart_c)


# hplib, groupe 4 « Generic_average » [S : SOURCE_HPLIB] : P_el / P_el_ref = p1 × T_dehors + p2 × T_départ + p3 +
# p4 × T_ambiant, COP = idem avec ses coefficients ; pour une PAC sur air, T_ambiant = T_dehors.
HPLIB_P_EL = (96.56705881085576, 0.01319674841249269, 0.3535906972471026, -96.56117435668523)
HPLIB_COP = (90.49366732386196, -0.06735526224701475, 6.031925874705645, -90.40012474649383)
# [H] La régression n'est lue que de -15 à 20 °C dehors et de 35 à 55 °C de départ, les 2 températures d'eau des
# essais de certification (basse et moyenne température). Hors de ce domaine (puissance_relative_air_eau_par_defaut) :
#   - sous 35 °C de départ (un plancher) et au-dessus de 20 °C dehors, la valeur du bord : la puissance y est un peu
#     sous-estimée, du côté prudent ;
#   - au-dessus de 55 °C de départ (des radiateurs anciens) et sous -15 °C dehors, le bord serait optimiste (par -5 °C,
#     0,53 au bord de 55 °C, 0,38 si l'on prolongeait la régression jusqu'à 65 °C) : la convention de la Th-BCE, une
#     source lue et prudente, la remplace, plafonnée par la valeur du bord [S, D].
BORNES_HPLIB = ((-15.0, 20.0), (35.0, 55.0))


def _hplib(t_c: float, depart_c: float) -> float:
    (t_bas, t_haut), (d_bas, d_haut) = BORNES_HPLIB
    t, d = _borne(t_c, t_bas, t_haut), _borne(depart_c, d_bas, d_haut)
    p_el = HPLIB_P_EL[0] * t + HPLIB_P_EL[1] * d + HPLIB_P_EL[2] + HPLIB_P_EL[3] * t
    cop = HPLIB_COP[0] * t + HPLIB_COP[1] * d + HPLIB_COP[2] + HPLIB_COP[3] * t
    return p_el * cop


def puissance_relative_air_eau_mesuree(t_c: float, depart_c: float) -> float:
    """La puissance d'une PAC air-eau à pleine charge, rapportée à celle de 7 °C dehors et 35 °C de départ, par la
    régression de hplib sur les mesures de certification de PAC air-eau à vitesse fixe (tout-ou-rien) [S : SOURCE_HPLIB ;
    D : le rapport à 7 °C et 35 °C]. C'est le défaut : une estimation tirée de machines essayées. Elle baisse moins par
    grand froid que la convention de la Th-BCE (0,63 contre 0,43 par -7 °C à 35 °C)."""
    return _hplib(t_c, depart_c) / _hplib(7.0, 35.0)


def _au_dela_du_cote_optimiste(t_c: float, depart_c: float) -> bool:
    (t_bas, _), (_, d_haut) = BORNES_HPLIB
    return depart_c > d_haut or t_c < t_bas


def puissance_relative_air_eau_par_defaut(t_c: float, depart_c: float, plus_de_100_kw: bool = False) -> float:
    """La puissance relative d'une PAC air-eau que Rayflect prend par défaut, à chaque heure comme au jour de base.
    Dans le domaine mesuré, et du côté prudent hors de lui (départ sous 35 °C, plus de 20 °C dehors) : la régression
    de hplib, à la valeur du bord. Au-dessus de 55 °C de départ ou sous -15 °C dehors : la convention de la Th-BCE,
    plafonnée par la valeur du bord de la régression, pour que sortir du domaine ne donne jamais plus de puissance [S, D].
    La convention étant sous la régression partout où les 2 sont lues, il y a un saut au bord (par -5 °C : 0,53 à
    55 °C, 0,26 au-delà ; 0,30 au-dessus de 100 kW) : assumé, la seule source lue au-delà est la convention."""
    mesuree = puissance_relative_air_eau_mesuree(t_c, depart_c)
    if _au_dela_du_cote_optimiste(t_c, depart_c):
        return min(mesuree, puissance_relative_air_eau(t_c, depart_c, plus_de_100_kw))
    return mesuree


def hors_du_domaine_mesure(t_c: float, depart_c: float) -> Optional[str]:
    """Ce qui sort du domaine lu de la régression de hplib, et ce qui la remplace, dit en clair ; None s'il n'en sort
    rien."""
    (t_bas, t_haut), (d_bas, d_haut) = BORNES_HPLIB
    dits = []
    if depart_c < d_bas:
        dits.append(f"départ de {depart_c:g} °C, sous {d_bas:g} °C : la valeur de {d_bas:g} °C est prise, la puissance "
                    f"un peu sous-estimée [H]")
    if t_c > t_haut:
        dits.append(f"{t_c:g} °C dehors, au-dessus de {t_haut:g} °C : la valeur de {t_haut:g} °C est prise [H]")
    trop = ([f"départ de {depart_c:g} °C, au-dessus de {d_haut:g} °C"] if depart_c > d_haut else []) + (
        [f"{t_c:g} °C dehors, sous {t_bas:g} °C"] if t_c < t_bas else [])
    if trop:
        dits.append(f"{' et '.join(trop)} : la valeur du bord serait optimiste, la convention de la Th-BCE la remplace, "
                    f"plafonnée par cette valeur [S, D]")
    return " ; ".join(dits) or None


def eir_chaud_pac_air_air(t_c: float) -> float:
    """HPACHeatEIRFT d'EnergyPlus [S : SOURCE_DX] : l'électricité par kWh de chaleur, rapportée au point nominal."""
    t = _borne(t_c, -20.0, 20.0)
    return 1.19248 - 0.0300438 * t + 0.00103745 * t ** 2 - 0.000023328 * t ** 3


BULBE_HUMIDE_INTERIEUR_C = 19.44        # le point nominal de HPACCOOLEIRFT, où la courbe vaut 1,00 avec 35 °C dehors [D]
EAU_GLACEE_C = 6.67                     # le départ d'eau glacée de référence du même fichier d'exemple [S]


def eir_froid(climatiseur: str, t_c: float) -> float:
    """L'électricité par kWh de froid, rapportée au point nominal (35 °C dehors), selon le dehors.

    Split et VRV : HPACCOOLEIRFT [S : SOURCE_DX ; VRV : la même courbe, H]. Groupe d'eau glacée : AC_2010_PA_EIRFT
    [S : SOURCE_EAU_GLACEE]. L'intérieur, ou l'eau glacée, est tenu au point nominal [H]."""
    if climatiseur == "eau_glacee":
        x, y = EAU_GLACEE_C, _borne(t_c, 12.7, 51.67)
        return (0.5961907 - 0.0099493 * x + 0.0007888 * x ** 2 + 0.0004506 * y + 0.0004875 * y ** 2
                - 0.0007623 * x * y)
    x, y = BULBE_HUMIDE_INTERIEUR_C, _borne(t_c, 18.0, 46.11111)
    return (0.297145 + 0.0430933 * x - 0.000748766 * x ** 2 + 0.00597727 * y + 0.000482112 * y ** 2
            - 0.000956448 * x * y)


ECART_MINIMAL_K = 15.0                  # [S] Ruhnau et al. : écart minimal entre départ et source
CORRECTION_REELLE = 0.85                # [S] Ruhnau et al. : facteur de fonctionnement réel


def cop_air_eau(t_c: float, depart_c: float) -> float:
    """COP d'une PAC air-eau [S : SOURCE_RUHNAU], fonctionnement réel compris."""
    ecart = max(depart_c - t_c, ECART_MINIMAL_K)
    return CORRECTION_REELLE * (6.08 - 0.09 * ecart + 0.0005 * ecart ** 2)


def depart_ruhnau(emetteur: str, t_c: float) -> float:
    """La loi d'eau de Ruhnau et al. (équation 6) : radiateurs 40 - T, plancher 30 - 0,5 T [S]."""
    return 30.0 - 0.5 * t_c if emetteur == "plancher_chauffant" else 40.0 - t_c


def depart_par_loi_droite(t_c: float, depart_au_jour_de_base_c: float, base_c: float) -> float:
    """Une loi d'eau droite, de 20 °C d'eau par 20 °C dehors au départ donné par la température de base [D] ; les lois de
    Ruhnau en sont 2 cas, avec une base de -10 °C."""
    if base_c >= 20.0:
        return depart_au_jour_de_base_c
    return 20.0 + (depart_au_jour_de_base_c - 20.0) * (20.0 - t_c) / (20.0 - base_c)


# ---------------------------------------------------------------------------------------------------------------
# Ce que l'étude décrit.
# ---------------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Generateur:
    energie: str            # l'énergie achetée, celle de rayflect.energie
    famille: str            # pac_air_eau, pac_air_air, chaudiere, joule, chaudiere_electrique, reseau, poele
    nom: str
    sorte: str = ""         # pour une chaudière : classique, standard, basse_temperature, condensation


GENERATEURS = {
    "pac_air_eau": Generateur("electricite", "pac_air_eau", "pompe à chaleur air-eau"),
    "pac_air_air": Generateur("electricite", "pac_air_air", "pompe à chaleur air-air"),
    **{f"chaudiere_{e}_{s}": Generateur(e, "chaudiere", f"chaudière {e} {s.replace('_', ' ')}", s)
       for e in ("gaz", "fioul") for s in ("classique", "standard", "basse_temperature", "condensation")},
    "effet_joule": Generateur("electricite", "joule", "chauffage électrique direct"),
    "chaudiere_electrique": Generateur("electricite", "chaudiere_electrique", "chaudière électrique"),
    "sous_station": Generateur("reseau_de_chaleur", "reseau", "sous-station de réseau de chaleur"),
    "poele_bois_buche": Generateur("bois", "poele", "poêle ou insert à bûches"),
    "poele_granules": Generateur("bois", "poele", "poêle à granulés"),
}
EMETTEURS_PERMIS = {"pac_air_air": ("soufflage",), "joule": ("convecteurs", "panneaux_rayonnants"), "poele": ("poele",)}
EMETTEURS_A_EAU = ("radiateurs", "radiateurs_basse_temperature", "plancher_chauffant")
EMETTEUR_PAR_DEFAUT = {"pac_air_air": "soufflage", "joule": "convecteurs", "poele": "poele"}
CLIMATISEURS = {"split": "climatiseur split", "vrv": "VRV (débit de réfrigérant variable)",
                "eau_glacee": "groupe d'eau glacée à condensation par air"}
CLES_DU_CHAUFFAGE = ("emetteur", "reseau", "reseau_isole", "robinets_thermostatiques", "annee_du_generateur",
                     "annee_des_emetteurs", "puissance_generateur_kw", "scop", "temperature_de_depart_c", "veilleuse",
                     "label_flamme_verte", "puissance_par_la_courbe_air_air", "puissance_par_la_convention")
CLES_DU_FROID = ("climatiseur", "seer", "annee_du_climatiseur")


@dataclass(frozen=True)
class Installation:
    """`[energie.installation]` : le détail de l'installation. Ce qui n'est pas donné prend une valeur dite."""
    emetteur: Optional[str] = None                  # radiateurs, radiateurs_basse_temperature, plancher_chauffant...
    reseau: str = "individuel"                      # individuel ou collectif : le réseau d'eau chaude
    reseau_isole: bool = True                       # [H] le rang le plus haut du tableau, si rien n'est dit
    robinets_thermostatiques: bool = True           # [H] idem
    annee_du_generateur: Optional[int] = None       # [H] sans elle, la colonne la plus récente de la 3CL
    annee_des_emetteurs: Optional[int] = None       # [S, 3CL p. 84] sans elle, l'année de construction
    puissance_generateur_kw: Optional[float] = None  # PAC : à +7 °C dehors ; chaudière : nominale
    scop: Optional[float] = None                    # PAC : le SCOP de la machine, qui règle le niveau de sa courbe
    temperature_de_depart_c: Optional[float] = None  # PAC air-eau : le départ au jour de base, loi d'eau droite
    veilleuse: bool = False                         # chaudière : une veilleuse permanente
    label_flamme_verte: bool = False                # poêle : avec label Flamme verte
    # PAC air-eau : la puissance selon le dehors et le départ d'eau. Par défaut, la régression sur des machines
    # certifiées (hplib). true : la convention de la Th-BCE, le majorant réglementaire, prise pour le calcul ;
    puissance_par_la_convention: bool = False
    # true : l'ancien calcul, la courbe d'une PAC air-air d'EnergyPlus, empruntée [H]
    puissance_par_la_courbe_air_air: bool = False
    climatiseur: Optional[str] = None               # split, vrv, eau_glacee
    seer: Optional[float] = None
    annee_du_climatiseur: Optional[int] = None

    @classmethod
    def lire(cls, fiche: Dict[str, Any], chauffage: str) -> "Installation":
        if not isinstance(fiche, dict):
            raise SystemeInvalide("[energie.installation] doit être une table")
        connues = {f.name for f in fields(cls)}
        inconnues = sorted(set(fiche) - connues)
        if inconnues:
            raise SystemeInvalide(f"[energie.installation] : clés inconnues : {', '.join(inconnues)}. Connues : "
                                  f"{', '.join(sorted(connues))}")
        installation = cls(**fiche)
        installation.verifier(chauffage)
        return installation

    def verifier(self, chauffage: str) -> None:
        generateur = GENERATEURS.get(chauffage)
        donnees_du_chauffage = [c for c in CLES_DU_CHAUFFAGE if getattr(self, c) != getattr(Installation, c)]
        if generateur is None and donnees_du_chauffage:
            raise SystemeInvalide(f"[energie.installation] : {', '.join(donnees_du_chauffage)} ne vaut qu'avec un "
                                  f"générateur décrit (chauffage parmi {', '.join(GENERATEURS)}), pas avec « {chauffage} »")
        if self.climatiseur is not None and self.climatiseur not in CLIMATISEURS:
            raise SystemeInvalide(f"climatiseur inconnu : « {self.climatiseur} ». Connus : {', '.join(CLIMATISEURS)}")
        if self.climatiseur is None and (self.seer is not None or self.annee_du_climatiseur is not None):
            raise SystemeInvalide("seer et annee_du_climatiseur demandent un climatiseur (split, vrv ou eau_glacee)")
        if self.reseau not in ("individuel", "collectif"):
            raise SystemeInvalide(f"reseau : « {self.reseau} » n'est ni individuel ni collectif")
        for nom in ("puissance_generateur_kw", "scop", "seer"):
            v = getattr(self, nom)
            if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float)) or v <= 0):
                raise SystemeInvalide(f"{nom} : {v} n'est pas une valeur possible")
        for nom in ("annee_du_generateur", "annee_des_emetteurs", "annee_du_climatiseur"):
            v = getattr(self, nom)
            if v is not None and (isinstance(v, bool) or not isinstance(v, int) or not 1900 <= v <= 2100):
                raise SystemeInvalide(f"{nom} : {v} n'est pas une année")
        for nom in ("reseau_isole", "robinets_thermostatiques", "veilleuse", "label_flamme_verte",
                    "puissance_par_la_courbe_air_air", "puissance_par_la_convention"):
            if not isinstance(getattr(self, nom), bool):
                raise SystemeInvalide(f"{nom} : true ou false")
        if self.temperature_de_depart_c is not None and not 25.0 <= self.temperature_de_depart_c <= 80.0:
            raise SystemeInvalide(f"temperature_de_depart_c : {self.temperature_de_depart_c} °C n'est pas un départ "
                                  f"de chauffage (25 à 80 °C)")
        if generateur is None:
            return
        if self.scop is not None and not generateur.famille.startswith("pac"):
            raise SystemeInvalide("scop ne vaut que pour une pompe à chaleur")
        if self.temperature_de_depart_c is not None and generateur.famille != "pac_air_eau":
            raise SystemeInvalide("temperature_de_depart_c ne vaut que pour une pompe à chaleur air-eau")
        for nom in ("puissance_par_la_courbe_air_air", "puissance_par_la_convention"):
            if getattr(self, nom) and generateur.famille != "pac_air_eau":
                raise SystemeInvalide(f"{nom} ne vaut que pour une pompe à chaleur air-eau")
        if self.puissance_par_la_courbe_air_air and self.puissance_par_la_convention:
            raise SystemeInvalide("puissance_par_la_courbe_air_air et puissance_par_la_convention : l'une ou l'autre")
        if self.emetteur is not None:
            if self.emetteur not in EMETTEURS:
                raise SystemeInvalide(f"emetteur inconnu : « {self.emetteur} ». Connus : {', '.join(EMETTEURS)}")
            permis = EMETTEURS_PERMIS.get(generateur.famille, EMETTEURS_A_EAU)
            if self.emetteur not in permis:
                raise SystemeInvalide(f"emetteur « {self.emetteur} » : un {generateur.nom} chauffe par "
                                      f"{', '.join(permis)}")

    def l_emetteur(self, chauffage: str) -> str:
        famille = GENERATEURS[chauffage].famille
        return self.emetteur or EMETTEUR_PAR_DEFAUT.get(famille, "radiateurs")


ANNEE_DE_LA_PERIODE = {"avant_1948": 1948, "1949_1974": 1974, "1975_1988": 1988, "1989_2000": 2000,
                       "2001_2005": 2005, "2006_2012": 2012, "2013_2020": 2020, "2021_et_apres": 2021}
# Les années que le tableau de la 3CL (§13.2.2 p. 86-87) donne à chaque type de chaudière [S].
PERIODES_DES_CHAUDIERES = {("gaz", "classique"): (1900, 1990), ("gaz", "standard"): (1991, 2100),
                           ("gaz", "basse_temperature"): (1991, 2100), ("gaz", "condensation"): (1981, 2100),
                           ("fioul", "classique"): (1900, 1990), ("fioul", "standard"): (1991, 2100),
                           ("fioul", "basse_temperature"): (1991, 2100), ("fioul", "condensation"): (1996, 2100)}
ANNEE_RECENTE = 2020                    # [H] un générateur ou un climatiseur posé récemment, si son année n'est pas dite


def _zone(zone: Optional[str]) -> str:
    return "H3" if zone and zone.upper().startswith("H3") else "H1H2"


def scop_3cl(chauffage: str, emetteur: str, annee: int, zone: Optional[str]) -> float:
    """Le SCOP par défaut de la 3CL (§12.4.2 p. 77) [S]."""
    if GENERATEURS[chauffage].famille == "pac_air_air":
        return SCOP_AIR_AIR[_zone(zone)][0 if annee < 2008 else 1 if annee <= 2014 else 2]
    sorte = "plancher" if emetteur == "plancher_chauffant" else "autres"
    rang = 0 if annee < 2008 else 1 if annee <= 2014 else 2 if annee <= 2016 else 3
    return SCOP_AIR_EAU[(_zone(zone), sorte)][rang]


def eer_3cl(seer: Optional[float], annee: int, zone: Optional[str]) -> Tuple[float, str]:
    """L'EER saisonnier : 0,95 × SEER (§10.3 p. 69) ; avant 2008, la valeur du tableau est déjà un EER [S]."""
    if seer is not None:
        return EER_SUR_SEER * seer, f"0,95 × SEER donné ({seer:g})"
    rang = 0 if annee < 2008 else 1 if annee <= 2014 else 2
    valeur = SEER_3CL[_zone(zone)][rang]
    if rang == 0:
        return valeur, f"EER par défaut de la 3CL avant 2008 ({valeur:g})"
    return EER_SUR_SEER * valeur, f"0,95 × SEER par défaut de la 3CL ({valeur:g})"


# ---------------------------------------------------------------------------------------------------------------
# Lire les heures d'un scénario.
# ---------------------------------------------------------------------------------------------------------------

def _somme(series) -> List[float]:
    if not series:
        return []
    return [sum(v) for v in zip(*(s.values for s in series))]


def _zone_de(serie, noms: Dict[str, tuple]) -> Optional[str]:
    """La zone d'une série d'un système : son nom commence par celui de la zone (voir rayflect.emetteur.NOM)."""
    cles = [str(v).upper() for k, v in serie.header.metadata.items() if k != "type"]
    trouvees = [z for z in noms for c in cles if c == z or c.startswith(z + " ")]
    return max(trouvees, key=len) if trouvees else None


def lire(annee, chauffages: Sequence[str], froid: str, noms: Dict[str, tuple]) -> Dict[str, Any]:
    """Les heures d'un scénario dont l'installation est décrite : chauffage et froid du bâtiment entier (kWh par heure),
    et la puissance de chauffage au jour de base de chaque pièce et de chaque niveau (kW).

    `annee` est un `puissance.Annee` ; `noms` les pièces du scénario (zone -> (rang, niveau, côté))."""
    chauffage = _somme([s for n in chauffages for s in annee.data_collections_by_output_name(n)])
    par_zone: Dict[str, List[float]] = {}
    for nom in chauffages:
        for serie in annee.du_jour_de_base(nom):
            zone = _zone_de(serie, noms)
            if zone is None:
                continue
            avant = par_zone.get(zone)
            par_zone[zone] = list(serie.values) if avant is None else [a + b for a, b in zip(avant, serie.values)]
    par_niveau: Dict[str, List[float]] = {}
    for zone, valeurs in par_zone.items():
        niveau = str(noms[zone][1])
        avant = par_niveau.get(niveau)
        par_niveau[niveau] = list(valeurs) if avant is None else [a + b for a, b in zip(avant, valeurs)]
    return {"chauffage": chauffage, "froid": _somme(annee.data_collections_by_output_name(froid)),
            "par_piece": {" | ".join(map(str, noms[z])): round(max(v), 2) for z, v in sorted(par_zone.items())},
            "par_niveau": {n: round(max(v), 2) for n, v in sorted(par_niveau.items())}}


# ---------------------------------------------------------------------------------------------------------------
# Le calcul.
# ---------------------------------------------------------------------------------------------------------------

def _temperature_d_equilibre(besoin: Sequence[float], t_ext: Sequence[float]) -> Optional[float]:
    """La température du dehors où la droite des besoins horaires tombe à 0 : moindres carrés sur les heures chauffées
    [D]. None si la droite ne descend pas quand il fait plus doux."""
    points = [(t, q) for q, t in zip(besoin, t_ext) if q > 0]
    if len(points) < 2:
        return None
    n = len(points)
    mt, mq = sum(t for t, _ in points) / n, sum(q for _, q in points) / n
    stt = sum((t - mt) ** 2 for t, _ in points)
    if stt <= 0:
        return None
    pente = sum((t - mt) * (q - mq) for t, q in points) / stt
    if pente >= 0:
        return None
    return mt - mq / pente


def _relative_air_air(t_c: float) -> float:
    return puissance_relative_pac(t_c) / puissance_relative_pac(7.0)


def temperature_de_bivalence(p7_kw: float, puissance_de_base_kw: float, base_c: float,
                             equilibre_c: Optional[float], relative: Optional[Callable[[float], float]] = None
                             ) -> Optional[float]:
    """Où la puissance de la PAC croise la droite de charge, qui va de la puissance au jour de base, à la température
    de base, à 0 à la température d'équilibre [D]. None si la PAC couvre le jour de base, ou sans droite de charge.
    `relative(t)` : la puissance de la PAC rapportée à son nominal, selon le dehors (par défaut, celle de l'air-air)."""
    relative = relative or _relative_air_air

    def capacite(t: float) -> float:
        return p7_kw * relative(t)

    # 0,01 kW de tolérance : une machine dimensionnée sur le jour de base a sa puissance arrondie au centième [D]
    if capacite(base_c) + 0.01 >= puissance_de_base_kw or equilibre_c is None or equilibre_c <= base_c:
        return None

    def ecart(t: float) -> float:
        return capacite(t) - puissance_de_base_kw * (equilibre_c - t) / (equilibre_c - base_c)

    bas, haut = base_c, equilibre_c
    for _ in range(60):
        milieu = 0.5 * (bas + haut)
        if ecart(milieu) < 0:
            bas = milieu
        else:
            haut = milieu
    return round(0.5 * (bas + haut), 1)


def _chaine(installation: Installation, chauffage: str, depart_de_base_c: Optional[float], emetteurs: int
            ) -> Tuple[float, float, float, List[str]]:
    """(Re, Rd, Rr, ce qui les a décidés) : 3CL §12.1 à 12.3 [S]."""
    generateur = GENERATEURS[chauffage]
    emetteur = installation.l_emetteur(chauffage)
    re, ligne_re, famille_e, classe = EMETTEURS[emetteur]
    dits = [f"émission : {emetteur.replace('_', ' ')}, Re = {re:g} (« {ligne_re} »)"]
    if famille_e == "eau":
        if generateur.famille == "pac_air_eau":
            haute = (depart_de_base_c or 0.0) >= SEUIL_HAUTE_TEMPERATURE_C
        else:
            haute = TFONC_100[classe][_rang_de_periode(emetteurs)] >= SEUIL_HAUTE_TEMPERATURE_C
        temp = "haute" if haute else "basse"
        rd = RD_EAU[(installation.reseau, temp)][1 if installation.reseau_isole else 0]
        dits.append(f"distribution : réseau {installation.reseau} d'eau chaude {'≥' if haute else '<'} 65 °C, "
                    f"{'isolé' if installation.reseau_isole else 'non isolé'}, Rd = {rd:g}")
        if emetteur == "plancher_chauffant":
            rr = RR_PLANCHER_EAU[installation.reseau]
            dits.append(f"régulation : plancher chauffant à eau en {installation.reseau}, Rr = {rr:g}")
        else:
            rr = RR_RADIATEURS_AVEC_ROBINETS if installation.robinets_thermostatiques else RR_RADIATEURS_SANS_ROBINETS
            dits.append(f"régulation : radiateurs eau chaude {'avec' if installation.robinets_thermostatiques else 'sans'}"
                        f" robinets thermostatiques, Rr = {rr:g}")
    elif famille_e == "air":
        rd, rr = 1.0, RR_AIR_SOUFFLE
        dits.append(f"distribution par fluide frigorigène, Rd = 1 ; régulation : air soufflé, Rr = {rr:g}")
    elif famille_e == "joule":
        rd, rr = 1.0, RR_CONVECTEUR
        dits.append(f"pas de réseau, Rd = 1 ; régulation : Rr = {rr:g}")
    else:
        rd, rr = 1.0, RR_POELE
        dits.append(f"pas de réseau, Rd = 1 ; régulation : poêle ou insert, Rr = {rr:g}")
    return re, rd, rr, dits


def _pac(production: Sequence[float], capacites: Sequence[float], forme: Sequence[float], niveau: float
         ) -> Dict[str, Any]:
    """Une PAC heure par heure : ce qu'elle couvre, l'appoint à effet Joule, l'électricité. `capacites` : sa puissance
    de l'heure (kW) ; `forme` : le COP de l'heure avant le réglage de niveau `niveau`."""
    elec, pac_kwh, appoint, rapport = [], 0.0, 0.0, 0.0
    for q, cap, c in zip(production, capacites, forme):
        couvert = min(q, cap)
        reste = q - couvert
        elec.append(couvert / (niveau * c) + reste / RG_JOULE)
        pac_kwh += couvert
        appoint += reste
        rapport += couvert / c
    return {"electricite": elec, "pac_kwh": pac_kwh, "appoint_kwh": appoint, "pac_sur_forme": rapport}


def calculer(chauffage: str, installation: Optional[Installation], ordre: Sequence[str], horaires: Dict[str, dict],
             puissances: Dict[str, Optional[float]], t_ext: Sequence[float], base_c: float, zone: Optional[str],
             periode: str, climatise: bool) -> Dict[str, Any]:
    """L'installation décrite, appliquée à chaque scénario. Le premier de `ordre` est la référence : c'est sur lui que
    la machine se dimensionne et que le niveau des courbes se règle.

    `horaires[nom]` vient de `lire` ; `puissances[nom]` est la puissance de chauffage au jour de base (kW, ou None).
    Rend {"resultats": ..., "rendements": {nom: (chauffage, froid)}, "dits": [...], "a_demander": [...]} ; un rendement
    est None quand ce module ne le décide pas (rayflect.energie garde alors le sien)."""
    installation = installation or Installation()
    reference = ordre[0]
    dits: List[str] = []
    a_demander: List[str] = []
    resultats: Dict[str, Dict[str, Any]] = {nom: {} for nom in ordre}
    rendements: Dict[str, List[Optional[float]]] = {nom: [None, None] for nom in ordre}
    generateur = GENERATEURS.get(chauffage)

    if generateur is not None:
        _chauffer(generateur, chauffage, installation, ordre, horaires, puissances, t_ext, base_c, zone, periode,
                  resultats, rendements, dits, a_demander)
    for nom in ordre:
        resultats[nom].setdefault("chauffage", None)
        base = puissances.get(nom)
        base_ref = puissances.get(reference)
        resultats[nom]["jour_de_base_kw"] = base
        resultats[nom]["ecart_jour_de_base_kw"] = (round(base - base_ref, 2) if base is not None and base_ref is not None
                                                   else None)
        resultats[nom]["emetteurs"] = {"par_niveau": horaires[nom].get("par_niveau", {}),
                                       "par_piece": horaires[nom].get("par_piece", {})}

    if installation.climatiseur is not None:
        if not climatise:
            dits.append(f"climatiseur « {installation.climatiseur} » donné, mais l'étude n'est pas climatisée : ignoré")
        else:
            _refroidir(installation, ordre, horaires, t_ext, zone, resultats, rendements, dits, a_demander)
    for nom in ordre:
        resultats[nom].setdefault("climatisation", None)
    dits.append("puissances des émetteurs : celle que demande chaque pièce et chaque niveau au jour de base ; la "
                "taille d'un radiateur à eau selon sa température de départ n'est pas calculée")
    return {"resultats": {"reference": reference, "scenarios": resultats, "hypotheses": dits},
            "rendements": {nom: tuple(r) for nom, r in rendements.items()}, "dits": dits, "a_demander": a_demander}


def _chauffer(generateur: Generateur, chauffage: str, installation: Installation, ordre, horaires, puissances, t_ext,
              base_c, zone, periode, resultats, rendements, dits, a_demander) -> None:
    reference = ordre[0]
    debut, fin = PERIODES_DES_CHAUDIERES.get((generateur.energie, generateur.sorte), (1900, 2100))
    annee = installation.annee_du_generateur or min(ANNEE_RECENTE, fin)
    if not debut <= annee <= fin:
        raise SystemeInvalide(f"{generateur.nom} posée en {annee} : la 3CL ne connaît ce type que de {debut} à "
                              f"{fin if fin < 2100 else 'nos jours'}")
    if installation.annee_du_generateur is None:
        a_demander.append(f"année d'installation du générateur ({generateur.nom}) : {annee} supposée [H], "
                          f"la colonne la plus récente de la 3CL ; [energie.installation] annee_du_generateur")
    emetteurs = installation.annee_des_emetteurs or ANNEE_DE_LA_PERIODE.get(periode, 2000)
    emetteur = installation.l_emetteur(chauffage)
    depart_de_base = None
    if generateur.famille == "pac_air_eau":
        depart_de_base = (installation.temperature_de_depart_c if installation.temperature_de_depart_c is not None
                          else depart_ruhnau(emetteur, base_c))
    re, rd, rr, dits_chaine = _chaine(installation, chauffage, depart_de_base, emetteurs)
    chaine = re * rd * rr
    dits.append(f"chauffage : {generateur.nom} ; chaîne de l'installation de la 3CL-DPE 2021, Ich = 1 / (Rg × Re × Rd "
                f"× Rr) [S : {SOURCE_3CL}]")
    dits += [f"  {d}" for d in dits_chaine]
    if (installation.reseau_isole and installation.robinets_thermostatiques and emetteur in EMETTEURS_A_EAU
            and generateur.famille not in ("pac_air_air", "joule", "poele")):
        dits.append("  réseau isolé et robinets thermostatiques supposés [H] quand rien n'est dit : le rang le plus haut "
                    "des tableaux")
    p_ref = puissances.get(reference)
    production = {nom: [q / chaine for q in horaires[nom]["chauffage"]] for nom in ordre}

    if generateur.famille in ("pac_air_eau", "pac_air_air"):
        _chauffer_par_pac(generateur, chauffage, installation, ordre, production, puissances, t_ext, base_c, zone,
                          annee, emetteur, depart_de_base, (re, rd, rr), horaires, resultats, rendements, dits,
                          a_demander)
        return

    if generateur.famille == "chaudiere":
        if p_ref is None or p_ref <= 0:
            raise SystemeInvalide("chaudière : la puissance au jour de base de la référence manque, le rendement de la "
                                  "3CL ne se calcule pas sans elle")
        pn = installation.puissance_generateur_kw or round(SURPUISSANCE_3CL * p_ref, 1)
        dits.append(f"  chaudière de {pn:g} kW " + ("(donnée)" if installation.puissance_generateur_kw else
                    "(3CL §13.2.2.4 : 1,2 × puissance au jour de base de la référence / 0,95³ [S, D], la même dans "
                    "tous les scénarios)") + f", posée en {annee}, émetteurs de {emetteurs} ; régulation supposée [H]")
    for nom in ordre:
        besoin = sum(horaires[nom]["chauffage"])
        if generateur.famille == "chaudiere":
            base = puissances.get(nom) or p_ref
            rg = rendement_de_chaudiere(generateur.energie, generateur.sorte, annee, emetteurs,
                                        EMETTEURS[emetteur][3], pn, base, installation.veilleuse)
            requise = round(SURPUISSANCE_3CL * base, 1) if puissances.get(nom) else None
        elif generateur.famille == "joule":
            rg, requise = RG_JOULE, None
        elif generateur.famille == "chaudiere_electrique":
            rg, requise = RG_CHAUDIERE_ELECTRIQUE, None
        elif generateur.famille == "reseau":
            rg, requise = RG_RESEAU_DE_CHALEUR, None
        else:
            rg, requise = _rg_du_poele(chauffage, annee, installation.label_flamme_verte), None
        achete = besoin / (rg * chaine) if besoin > 0 else 0.0
        pointe = (round(max(production[nom]) / rg, 2) if generateur.energie == "electricite" and production[nom]
                  else None)
        resultats[nom]["chauffage"] = {
            "generateur": chauffage, "energie": generateur.energie, "besoin_kwh": round(besoin),
            "achete_kwh": round(achete), "rendement_saisonnier": round(besoin / achete, 3) if achete > 0 else None,
            "generation": round(rg, 3), "emission": re, "distribution": rd, "regulation": rr, "cop_saisonnier": None,
            "pointe_electrique_kw": pointe, "appoint_kwh": None, "part_sans_appoint": None,
            "puissance_generateur_kw": pn if generateur.famille == "chaudiere" else None,
            "temperature_de_bivalence_c": None, "puissance_requise_kw": requise,
            "puissance_requise_par_convention_kw": None}
        rendements[nom][0] = besoin / achete if achete > 0 else rg * chaine
    nom_rg = {"chaudiere": "rendement de génération de la 3CL, profil de charge conventionnel (§13.2) [S, D]",
              "joule": "Rg = 1, effet Joule direct (§12.4.1) [S]", "chaudiere_electrique": "Rg = 0,97 (§12.4.1) [S]",
              "reseau": "Rg = 0,97, réseau de chaleur (§12.4.1) [S]", "poele": "Rg du tableau des poêles (§13.1) [S]"}
    dits.append(f"  génération : {nom_rg[generateur.famille]}")


def _rg_du_poele(chauffage: str, annee: int, label: bool) -> float:
    """3CL §13.1 p. 78 [S]."""
    if chauffage == "poele_granules":
        if not label or annee < 2012:
            return POELE_GRANULES_SANS_LABEL
        return 0.85 if annee <= 2019 else 0.87
    if label and annee >= 2005:
        return 0.65 if annee <= 2006 else 0.70 if annee <= 2017 else 0.75
    return next(rg for fin, rg in POELE_BOIS_BUCHE if annee <= fin)


def _chauffer_par_pac(generateur, chauffage, installation, ordre, production, puissances, t_ext, base_c, zone, annee,
                      emetteur, depart_de_base, rendements_chaine, horaires, resultats, rendements, dits,
                      a_demander) -> None:
    reference = ordre[0]
    re, rd, rr = rendements_chaine
    chaine = re * rd * rr
    air_eau = generateur.famille == "pac_air_eau"
    # La puissance selon le dehors : « mesure » (air-eau, par défaut, hplib), « convention » (air-eau, Th-BCE, à la
    # demande), « air_air » (la courbe d'EnergyPlus : la PAC air-air, ou l'ancien calcul de l'air-eau).
    if not air_eau or installation.puissance_par_la_courbe_air_air:
        mode = "air_air"
    else:
        mode = "convention" if installation.puissance_par_la_convention else "mesure"
    if air_eau and installation.temperature_de_depart_c is not None:
        def loi_de_depart(t: float) -> float:
            return depart_par_loi_droite(t, installation.temperature_de_depart_c, base_c)
    else:
        def loi_de_depart(t: float) -> float:
            return depart_ruhnau(emetteur, t)

    def relative(t: float, grosse: bool = False) -> float:
        """La puissance de la PAC par t °C dehors, rapportée à son nominal (+7 °C ; départ à 35 °C pour l'air-eau)."""
        if mode == "mesure":
            return puissance_relative_air_eau_par_defaut(t, loi_de_depart(t), grosse)
        if mode == "convention":
            return puissance_relative_air_eau(t, loi_de_depart(t), grosse)
        return _relative_air_air(t)

    def selon_le_seuil(p: Optional[float], au_jour_de_base: Callable[[bool], float]) -> Optional[float]:
        """La puissance requise quand la convention entre en jeu : son COP par -7 °C dépend de la puissance nominale
        (seuil de 100 kW) ; la plus petite machine qui couvre le jour de base, sa propre colonne prise ; entre les 2,
        la machine de 100 kW tout juste [D]. Sans convention, les 2 colonnes donnent la même valeur."""
        if not p:
            return None
        besoin = p / chaine
        petite = besoin / au_jour_de_base(False)
        if petite <= SEUIL_GROSSE_PAC_KW:
            return round(petite, 2)
        return round(max(besoin / au_jour_de_base(True), SEUIL_GROSSE_PAC_KW), 2)

    def requise_par_convention(nom: str) -> Optional[float]:
        if not air_eau:
            return None
        return selon_le_seuil(puissances.get(nom), lambda g: puissance_relative_air_eau(base_c, depart_de_base, g))

    def requise(nom: str) -> Optional[float]:
        p = puissances.get(nom)
        if not p:
            return None
        if mode == "convention":
            return requise_par_convention(nom)
        if mode == "mesure":
            return selon_le_seuil(p, lambda g: relative(base_c, g))
        return round(p / chaine / relative(base_c), 2)

    p7 = installation.puissance_generateur_kw or requise(reference)
    if p7 is None:
        raise SystemeInvalide("pompe à chaleur : la puissance au jour de base de la référence manque ; donner "
                              "puissance_generateur_kw")
    grosse = mode in ("convention", "mesure") and p7 > SEUIL_GROSSE_PAC_KW
    if air_eau:
        depart = [loi_de_depart(t) for t in t_ext]
        if installation.temperature_de_depart_c is not None:
            loi = (f"loi d'eau droite de 20 °C (20 °C dehors) à {installation.temperature_de_depart_c:g} °C au jour de "
                   f"base ({base_c:g} °C) [D]")
        else:
            loi = ("loi d'eau de Ruhnau et al., " + ("plancher 30 - 0,5 × T" if emetteur == "plancher_chauffant"
                                                       else "radiateurs 40 - T") + f" [S] : {depart_de_base:g} °C au "
                   f"jour de base")
            if emetteur == "radiateurs":
                a_demander.append("température de départ de la PAC air-eau : la loi d'eau de radiateurs à basse "
                                  "température est prise (50 °C par -10 °C) ; des radiateurs anciens à 70 ou 80 °C la "
                                  "dépassent : [energie.installation] temperature_de_depart_c")
        forme = [cop_air_eau(t, d) for t, d in zip(t_ext, depart)]
        dits.append(f"  COP de l'heure : forme de la régression air-eau de Ruhnau et al., selon l'écart départ - air "
                    f"(au moins 15 K) [S : {SOURCE_RUHNAU}] ; {loi}. Cette régression vient de données de catalogues "
                    f"de PAC à vitesse fixe, pas de mesures : elle ne donne que la forme, le niveau vient du SCOP")
    else:
        forme = [1.0 / eir_chaud_pac_air_air(t) for t in t_ext]
        dits.append(f"  COP de l'heure : forme de la courbe HPACHeatEIRFT [S : {SOURCE_DX}], sans dégivrage (COP trop "
                    f"haut sous 5 °C environ)")
    if mode == "mesure":
        hors = hors_du_domaine_mesure(base_c, depart_de_base)
        dits.append(f"  puissance selon le dehors et le départ d'eau de l'heure : régression de hplib sur des mesures de "
                    f"certification de PAC air-eau à vitesse fixe, rapportée à 7 °C dehors et 35 °C de départ "
                    f"[S : {SOURCE_HPLIB} ; D] ; {relative(base_c, grosse):.2f} de la puissance nominale au jour de "
                    f"base ({base_c:g} °C dehors, {depart_de_base:g} °C de départ)"
                    + (f" ; hors du domaine lu (-15 à 20 °C dehors, 35 à 55 °C de départ) : {hors}" if hors else "")
                    + " ; aux heures hors de ce domaine, la même règle : la valeur du bord du côté prudent, la convention "
                    "de la Th-BCE plafonnée par cette valeur au-dessus de 55 °C de départ ou sous -15 °C dehors [S, D]. "
                    "puissance_par_la_convention = true prend la convention de la Th-BCE partout")
    elif mode == "convention":
        dits.append(f"  puissance selon le dehors et le départ d'eau de l'heure : puissance absorbée × COP de la matrice "
                    f"par défaut de la méthode Th-BCE, interpolée, rapportée à 7 °C dehors et 35 °C de départ "
                    f"[S : {SOURCE_TH_BCE}] ; colonne des machines de {'plus' if grosse else 'moins'} de 100 kW ; "
                    f"{relative(base_c, grosse):.2f} de la puissance nominale au jour de base ({base_c:g} °C dehors, "
                    f"{depart_de_base:g} °C de départ). {MARQUE_DE_LA_CONVENTION} : pénalisante par construction")
    else:
        dits.append(f"  puissance selon le dehors : courbe HPACHeatCapFT [S : {SOURCE_DX}]"
                    + (", prise pour l'air-eau [H] : l'ancien calcul (puissance_par_la_courbe_air_air = true)"
                       if air_eau else ""))
    dits.append("  ce que la PAC ne couvre pas est fourni par un appoint à effet Joule, rendement 1 [S, 3CL §12.4.1]")
    capacites = [p7 * relative(t, grosse) for t in t_ext]
    # Le niveau, air-air comme air-eau : le SCOP donné, ou celui de la 3CL ; la machine, réglée sur la référence.
    cible = installation.scop or scop_3cl(chauffage, emetteur, annee, zone)
    essai = _pac(production[reference], capacites, forme, 1.0)
    q = sum(production[reference])
    reste = q / cible - essai["appoint_kwh"] if q > 0 else 0.0
    compris = "appoint compris"
    if q > 0 and reste <= 0:
        if installation.scop is not None:
            raise SystemeInvalide(f"SCOP de {cible:g} impossible à tenir : l'appoint seul dépasse déjà ce que permet "
                                  f"ce SCOP ; donner puissance_generateur_kw plus grande")
        # Une machine donnée trop petite pour le SCOP par défaut appoint compris : la PAC seule le tient [D].
        reste, compris = (q - essai["appoint_kwh"]) / cible, "PAC seule, la machine donnée étant trop petite"
    niveau = essai["pac_sur_forme"] / reste if q > 0 and reste > 0 else 1.0
    origine = "donné" if installation.scop else f"par défaut de la 3CL (§12.4.2), {annee} [S]"
    dits.append(f"  niveau de la courbe : réglé pour que le COP saisonnier de « {reference} », {compris}, vaille "
                f"le SCOP {origine} : {cible:g} [D] ; la même machine dans tous les scénarios"
                + ("" if installation.scop else " ; scop = ... le remplace par celui de la machine"))
    nominal = "à 7 °C dehors et 35 °C de départ" if mode != "air_air" else "à +7 °C dehors"
    dits.append(f"  puissance de la PAC : {p7:g} kW {nominal}, "
                + ("donnée" if installation.puissance_generateur_kw else
                   f"dimensionnée pour couvrir sans appoint le jour de base de « {reference} » [D]")
                + " ; la même dans tous les scénarios ; sa puissance de chaque heure suit la même loi que la puissance "
                "requise")
    for nom in ordre:
        prod = production[nom]
        besoin = sum(horaires[nom]["chauffage"])
        calcul = _pac(prod, capacites, forme, niveau)
        elec = sum(calcul["electricite"])
        q = sum(prod)
        p_base = puissances.get(nom)
        bivalence = None
        if p_base:
            bivalence = temperature_de_bivalence(p7, p_base / chaine, base_c, _temperature_d_equilibre(prod, t_ext),
                                                 lambda t: relative(t, grosse))
        resultats[nom]["chauffage"] = {
            "generateur": chauffage, "energie": "electricite", "besoin_kwh": round(besoin), "achete_kwh": round(elec),
            "rendement_saisonnier": round(besoin / elec, 3) if elec > 0 else None,
            "generation": round(q / elec, 3) if elec > 0 else None, "emission": re, "distribution": rd,
            "regulation": rr,
            "cop_saisonnier": round(q / elec, 2) if elec > 0 else None,
            "pointe_electrique_kw": round(max(calcul["electricite"]), 2) if calcul["electricite"] else None,
            "appoint_kwh": round(calcul["appoint_kwh"]),
            "part_sans_appoint": round(calcul["pac_kwh"] / q, 4) if q > 0 else None,
            "puissance_generateur_kw": p7, "temperature_de_bivalence_c": bivalence, "puissance_requise_kw": requise(nom),
            "puissance_requise_par_convention_kw": requise_par_convention(nom)}
        rendements[nom][0] = besoin / elec if elec > 0 else (chaine if besoin == 0 else None)
    convention = "" if not air_eau else (
        f"la puissance requise par la convention réglementaire, faute d'essai : la matrice par défaut de la Th-BCE (× "
        f"{puissance_relative_air_eau(base_c, depart_de_base):.2f} à {base_c:g} °C dehors et {depart_de_base:g} °C de "
        f"départ, × {puissance_relative_air_eau(base_c, depart_de_base, True):.2f} au-dessus de 100 kW) "
        f"[S : {SOURCE_TH_BCE}], pénalisante par construction : un majorant")
    if mode == "mesure":
        par = ("la convention de la Th-BCE, le jour de base étant hors du domaine de la régression du côté optimiste"
               if _au_dela_du_cote_optimiste(base_c, depart_de_base) else "la régression de hplib")
        passage = (f", passée du nominal au jour de base par {par} (× {relative(base_c, grosse):.2f}) [S, D] ; "
                   f"à côté, {convention} ; la fiche d'essai de la machine retenue tranche")
    elif mode == "convention":
        passage = (f", passée du nominal au jour de base par la matrice de la Th-BCE (× {relative(base_c, grosse):.2f}) "
                   f"[S, D] : la convention réglementaire, faute d'essai, un majorant ; sans "
                   f"puissance_par_la_convention, la régression de hplib sur des machines certifiées (× "
                   f"{puissance_relative_air_eau_mesuree(base_c, depart_de_base):.2f}) [S : {SOURCE_HPLIB}]")
    elif air_eau:
        passage = (f", passée de +7 °C au jour de base par la courbe de puissance d'une PAC air-AIR d'EnergyPlus, "
                   f"empruntée pour l'air-eau [H] (× {relative(base_c):.2f} à {base_c:g} °C) : l'ancien calcul ; à "
                   f"côté, {convention}")
    else:
        passage = ""
    dits.append(f"  puissance requise : la puissance de PAC {nominal} qui couvre sans appoint le jour de base du "
                f"scénario, pertes d'émission, de distribution et de régulation comprises [D]{passage} ; température de "
                f"bivalence : où la puissance de la PAC croise la droite de charge, du jour de base à la température où "
                f"la droite des besoins horaires tombe à 0 [D]")


def _refroidir(installation, ordre, horaires, t_ext, zone, resultats, rendements, dits, a_demander) -> None:
    reference = ordre[0]
    climatiseur = installation.climatiseur
    annee = installation.annee_du_climatiseur or ANNEE_RECENTE
    if installation.annee_du_climatiseur is None and installation.seer is None:
        a_demander.append(f"année d'installation du climatiseur : {ANNEE_RECENTE} supposée [H], la colonne la plus "
                          f"récente de la 3CL ; ou son SEER : [energie.installation] seer")
    cible, origine = eer_3cl(installation.seer, annee, zone)
    eir = [eir_froid(climatiseur, t) for t in t_ext]
    froid_ref = horaires[reference]["froid"]
    total = sum(froid_ref)
    niveau = cible * sum(f * e for f, e in zip(froid_ref, eir)) / total if total > 0 else cible
    source = SOURCE_EAU_GLACEE if climatiseur == "eau_glacee" else SOURCE_DX
    dits.append(f"climatisation : {CLIMATISEURS[climatiseur]} ; EER de l'heure selon le dehors, forme de la courbe "
                f"{'AC_2010_PA_EIRFT' if climatiseur == 'eau_glacee' else 'HPACCOOLEIRFT'} [S : {source}]"
                + (", la courbe du split [H]" if climatiseur == "vrv" else "")
                + f" ; niveau réglé pour que l'EER saisonnier de « {reference} » vaille {cible:.2f}, {origine} "
                f"[S : {SOURCE_3CL}, §10.3 p. 69 ; D] ; la règle de la 3CL est écrite pour le logement"
                + (" et ne distingue pas le groupe d'eau glacée [H]" if climatiseur != "split" else "")
                + " ; charge partielle, auxiliaires et intermittence de la 3CL (0,9) non comptés")
    for nom in ordre:
        froid = horaires[nom]["froid"]
        elec_h = [f * e / niveau for f, e in zip(froid, eir)]
        elec, besoin = sum(elec_h), sum(froid)
        resultats[nom]["climatisation"] = {
            "climatiseur": climatiseur, "besoin_kwh": round(besoin), "electricite_kwh": round(elec),
            "eer_saisonnier": round(besoin / elec, 2) if elec > 0 else None,
            "pointe_electrique_kw": round(max(elec_h), 2) if elec_h else None}
        rendements[nom][1] = besoin / elec if elec > 0 else cible


# ---------------------------------------------------------------------------------------------------------------
# Le compte rendu.
# ---------------------------------------------------------------------------------------------------------------

MARQUE_DE_LA_CONVENTION = "La convention réglementaire, faute d'essai, prise pour le calcul (puissance_par_la_convention = true)"


def _lignes_de_la_convention(ligne, de, mode: str) -> List[str]:
    """La ligne de la convention de la Th-BCE sous la puissance requise d'une PAC air-eau, et ce qu'elle veut dire."""
    if mode == "convention":
        return ["  (PAC air-eau : puissances à 7 °C dehors et 35 °C de départ ; la requise suit la convention de la "
                "Th-BCE, faute d'essai, prise pour le calcul : un majorant)"]
    debut = ("  (PAC air-eau : puissances à +7 °C dehors ; la requise suit la courbe d'une PAC air-air d'EnergyPlus, "
             "empruntée [H], l'ancien calcul" if mode == "air_air" else
             "  (PAC air-eau : puissances à 7 °C dehors et 35 °C de départ ; la requise suit une régression sur des "
             "mesures de certification, hplib")
    return [ligne("    par convention, faute d'essai, kW", de("chauffage", "puissance_requise_par_convention_kw")),
            debut + " ; « par convention » : la matrice par défaut de la Th-BCE, pénalisante par construction, un "
            "majorant ; la fiche d'essai de la machine retenue tranche)"]


def dire(rendu: Optional[dict], colonnes: Sequence[str], en_tetes: Dict[str, str]) -> List[str]:
    """Les lignes du compte rendu : une ligne par grandeur, une colonne par scénario."""
    if not rendu:
        return []
    par = rendu["scenarios"]
    hypotheses = rendu.get("hypotheses", [])
    mode = ("air_air" if any("puissance_par_la_courbe_air_air = true" in h for h in hypotheses) else
            "convention" if any(MARQUE_DE_LA_CONVENTION in h for h in hypotheses) else "mesure")

    def ligne(titre: str, lecture) -> str:
        valeurs = [lecture(par.get(c, {})) for c in colonnes]
        return f"{titre:<34}" + "".join(f"{'' if v is None else v:>15}" for v in valeurs)

    def de(partie: str, cle: str):
        return lambda p: (p.get(partie) or {}).get(cle)

    lignes = ["", "Systèmes : ce que la machine consomme",
              f"{'':<34}" + "".join(f"{en_tetes[c]:>15}" for c in colonnes)]
    if any(p.get("chauffage") for p in par.values()):
        lignes += [ligne("chauffage acheté, kWh", de("chauffage", "achete_kwh")),
                   ligne("  rendement saisonnier", de("chauffage", "rendement_saisonnier")),
                   ligne("  COP saisonnier", de("chauffage", "cop_saisonnier")),
                   ligne("  appoint, kWh", de("chauffage", "appoint_kwh")),
                   ligne("  part sans appoint", de("chauffage", "part_sans_appoint")),
                   ligne("  pointe électrique, kW", de("chauffage", "pointe_electrique_kw")),
                   ligne("  puissance installée, kW", de("chauffage", "puissance_generateur_kw")),
                   ligne("  puissance requise, kW", de("chauffage", "puissance_requise_kw")),
                   *(_lignes_de_la_convention(ligne, de, mode)
                     if any((p.get("chauffage") or {}).get("puissance_requise_par_convention_kw") is not None
                            for p in par.values()) else []),
                   ligne("  bivalence, °C", de("chauffage", "temperature_de_bivalence_c"))]
    lignes.append(ligne("jour de base, écart, kW", lambda p: p.get("ecart_jour_de_base_kw")))
    if any(p.get("climatisation") for p in par.values()):
        lignes += [ligne("climatisation, électricité kWh", de("climatisation", "electricite_kwh")),
                   ligne("  EER saisonnier", de("climatisation", "eer_saisonnier")),
                   ligne("  pointe électrique, kW", de("climatisation", "pointe_electrique_kw"))]
    niveaux = sorted({n for p in par.values() for n in (p.get("emetteurs") or {}).get("par_niveau", {})})
    for niveau in niveaux:
        lignes.append(ligne(f"émetteurs, {niveau}, kW",
                            lambda p, n=niveau: (p.get("emetteurs") or {}).get("par_niveau", {}).get(n)))
    lignes.append("  - d'où viennent ces chiffres : voir l'énergie achetée plus haut (rayflect.systemes)")
    return lignes

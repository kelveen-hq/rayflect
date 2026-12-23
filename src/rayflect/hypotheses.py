"""Les hypothèses d'usage d'un bâtiment, posées sur un modèle Honeybee : qui l'occupe et quand, combien de
chaleur on y dégage, comment il est aéré, et de quoi sont faites ses parois.

Chaque valeur porte son origine : [S] lue dans une source citée, [D] déduite par un calcul écrit ici,
[H] hypothèse sans source, à remplacer ou à demander. Rien n'est caché : `Hypotheses.justification()` rend
la liste complète, pour l'afficher à côté du résultat.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from honeybee.altnumber import no_limit
from honeybee_energy.construction.opaque import OpaqueConstruction
from honeybee_energy.construction.window import WindowConstruction
from honeybee_energy.load.equipment import ElectricEquipment
from honeybee_energy.load.infiltration import Infiltration
from honeybee_energy.load.setpoint import Setpoint
from honeybee_energy.load.ventilation import Ventilation
from honeybee_energy.material.glazing import EnergyWindowMaterialSimpleGlazSys
from honeybee_energy.material.opaque import EnergyMaterial, EnergyMaterialNoMass
from honeybee_energy.schedule.day import ScheduleDay
from honeybee_energy.schedule.rule import ScheduleRule
from honeybee_energy.schedule.ruleset import ScheduleRuleset
from honeybee_energy.ventcool.control import VentilationControl
from honeybee_energy.ventcool.opening import VentilationOpening
import honeybee_energy.lib.scheduletypelimits as limites
from ladybug.dt import Date

from . import emetteur as emetteurs
from .config.consignes import CONSIGNES_PAR_USAGE


@dataclass(frozen=True)
class Usage:
    nom: str
    cle_consignes: str                     # clé de `config.consignes`
    apports_w_m2: float
    source_apports: str
    heures: Tuple[int, int]                # début et fin d'occupation, heure locale
    jours_ouvres_seuls: bool
    ferme_l_ete: bool                      # fermé du 7 juillet au 31 août
    part_hors_occupation: float            # part des apports qui reste quand le bâtiment est vide
    air_neuf_m3_h_m2: float
    source_air_neuf: str
    part_ouvrante: float = 0.4             # part de l'aire des baies que les occupants ouvrent
    source_ouvrante: str = ""
    feries: Tuple[Tuple[int, int], ...] = ()   # (mois, jour) fermés, pour un usage aux jours ouvrés (rayflect.horloge)
    # Les jours de la semaine d'EnergyPlus (0 = lundi) ouvrés du 1er janvier au 28 février, quand ce ne sont pas ceux
    # de lundi à vendredi : une année bissextile (rayflect.horloge.Horloge.jours_ouvres_avant_mars). Vide : aucun écart.
    jours_ouvres_avant_mars: Tuple[int, ...] = ()
    # Un usage d'habitation au sens de la RE2020 : la nuit, de 22 h à 6 h, le seuil d'inconfort d'été est la consigne
    # de froid (rayflect.confort), et les occupants manœuvrent les BSO comme chez eux (rayflect.bso_occupants).
    habitation: bool = False
    # Un usage aux jours ouvrés qui ouvre aussi le samedi (le commerce).
    samedi_ouvre: bool = False
    # Un usage qui ferme pendant les vacances scolaires de sa zone (l'enseignement) : voir VACANCES SCOLAIRES ci-dessous.
    suit_les_vacances_scolaires: bool = False
    # Les vacances fermées, en ((mois, jour) du premier jour, (mois, jour) du dernier), posées par l'étude
    # (rayflect.horloge.Horloge.vacances_du_planning) ; vide : aucune.
    vacances: Tuple[Tuple[Tuple[int, int], Tuple[int, int]], ...] = ()


# LES USAGES, d'après les scénarios conventionnels de la RE2020 : annexe III de l'arrêté du 4 août 2021, méthode
# Th-BCE 2020, version consolidée du 19 mars 2026 (« Th-BCE » ci-dessous), lue sur
# https://rt-re-batiment.developpement-durable.gouv.fr/IMG/pdf/annexeiii_arrete_4_aout_2021_complet_compresse.pdf,
# et son classeur des scénarios conventionnels du 29 avril 2026 (« classeur » ci-dessous), une feuille par usage :
# https://rt-re-batiment.developpement-durable.gouv.fr/IMG/xlsx/2026-04-29_scenarios_conventionnels.xlsx
# (lus le 30/11/2026). Ce sont des conventions de calcul réglementaire, pas des mesures. Un niveau du modèle est une
# seule zone : les valeurs par type de local (p. 24 et 25) y sont moyennées, pondérées par la part de surface de
# chaque local que donne la même page [D].
# Chaque occupant dégage 90 W (adulte au repos, §2.1.1, p. 20) ; l'éclairage est celui du projet en tertiaire,
# il n'est pas compté.
CHALEUR_D_UN_OCCUPANT_W = 90.0
# Bureaux (p. 24) : bureau standard 60,47 % de la surface, 0,1 occupant/m², équipements 16 W/m² en occupation et
# 1,77776 hors occupation ; salle de réunion 10,47 %, 0,42 occupant/m², 10 W/m² ; circulations et sanitaires
# vides. Soit 0,1044 occupant/m², 9,40 W/m² d'occupants et 10,72 W/m² d'équipements ; hors occupation 1,075 W/m².
DENSITE_BUREAU = 0.6047 * 0.1 + 0.1047 * 0.42
APPORTS_BUREAU = DENSITE_BUREAU * CHALEUR_D_UN_OCCUPANT_W + 0.6047 * 16.0 + 0.1047 * 10.0
# Enseignement primaire (p. 24) : salle de classe 55 %, 0,66 élève/m², aucun équipement ; bureau 10 %, 0,067/m²,
# 16 W/m² ; réunion 5 %, 0,42/m², 10 W/m² ; salle de repos 15 %, 0,66/m². Soit 0,49 occupant/m².
DENSITE_ENSEIGNEMENT = 0.1 * 0.067 + 0.55 * 0.66 + 0.05 * 0.42 + 0.15 * 0.66
APPORTS_ENSEIGNEMENT = DENSITE_ENSEIGNEMENT * CHALEUR_D_UN_OCCUPANT_W + 0.1 * 16.0 + 0.05 * 10.0
# Logement collectif (p. 21, 24 et 60) : équipements 5,7 W/m² en présence éveillée, 1,14 W/m² en sommeil et en
# absence ; 90 W par adulte équivalent éveillé, 63 W en sommeil avec une présence de 0,7 de 22 h à 6 h ;
# occupé du lundi au vendredi de 17 h à 9 h (le mercredi dès 13 h), et tout le week-end. Le modèle tient
# l'apport constant : c'est la moyenne de la semaine [D], 76 heures éveillées, 56 de sommeil, 36 d'absence. Le
# nombre d'adultes équivalents suit la surface du logement (p. 60) : 1,855 pour un logement de 60 m² [H : la
# surface d'un logement n'est pas une entrée].
ADULTES_D_UN_LOGEMENT_DE_60_M2 = 1.75 + 0.3 * (0.035 * 60.0 - 1.75)
APPORTS_LOGEMENT = ((76 * 5.7 + 92 * 1.14)
                    + ADULTES_D_UN_LOGEMENT_DE_60_M2 / 60.0 * (76 * 90.0 + 56 * 63.0 * 0.7)) / 168.0
# Santé : l'usage 19 de la RE2020, « établissements sanitaires avec hébergement » (EHPAD, foyers médicalisés :
# fiche d'application RE2020 « Comment identifier l'usage d'un bâtiment », v2 du 01/10/2026, p. 11). Occupé
# 24 h sur 24, 7 jours sur 7, 52 semaines (p. 25). Locaux (classeur, feuille EHPAD) : chambre avec salle de bain
# 50 % de la surface, 0,063 occupant/m², 6,8 W/m² d'équipements ; bureau 10 %, 0,1 occupant/m², 16 W/m² ; salle
# commune 10 %, 0,1 occupant/m², 6 W/m² ; circulations, sanitaires et locaux de service vides ; 90 W par occupant.
# Occupé en permanence, il est tenu à apport constant comme le logement : la moyenne de la semaine [D], sur les
# heures de présence et d'équipements de chaque local que donne la feuille (heures pleines par semaine : chambre
# 135,45 de présence et 92,4 d'équipements ; bureau 46,4 et 63,06 ; salle commune 77 et 77). Soit 0,0515
# occupant/m² au plus et 5,7 W/m² en moyenne. Le 29 février et les semaines d'août à demi-équipement du bureau ne
# sont pas comptés.
DENSITE_SANTE = 0.5 * 0.063 + 0.1 * 0.1 + 0.1 * 0.1
APPORTS_SANTE = (90.0 * (0.5 * 0.063 * 135.45 + 0.1 * 0.1 * 46.4 + 0.1 * 0.1 * 77.0)
                 + 0.5 * 6.8 * 92.4 + 0.1 * 16.0 * 63.0554 + 0.1 * 6.0 * 77.0) / 168.0
# L'air neuf de la santé, local par local [D] : une chambre de 3 personnes et moins reçoit 30 m³/h par local
# (règlement sanitaire départemental type, art. 64-1, note 2), une chambre par résident [H] à 0,063 résident/m² ;
# la salle commune, 18 m³/h par occupant (même article, locaux d'hébergement et de réunion) ; le bureau, 25 m³/h par
# occupant (code du travail, art. R4222-6), comme l'usage bureau. Les circulations, sanitaires et locaux de service
# ne sont pas comptés : l'article 64-1 ne leur donne un débit propre que si le plan ne les ventile pas par les
# locaux voisins. Soit 1,38 m³/h par m².
AIR_NEUF_SANTE = 0.5 * 0.063 * 30.0 + 0.1 * 0.1 * 18.0 + 0.1 * 0.1 * 25.0
# Local d'activité : l'usage 24 de la RE2020, « industries ou artisanats 8 h à 18 h » (ateliers, stockages, petite
# mécanique, entrepôts chauffés pour le confort des occupants : fiche d'application, p. 11). Occupé du lundi au
# vendredi de 8 h à 18 h, 52 semaines (p. 25). Locaux (classeur, feuille IND_8_18h) : aire de production 60 % de la
# surface, 0,14 occupant/m², 2 W/m² d'équipements, rien hors occupation ; bureau 10 %, 0,1 occupant/m², 16 W/m²,
# 1,77776 hors occupation ; circulations, vestiaires, douches et locaux de service vides ; 105 W par occupant
# (plus que les 90 W d'un adulte au repos : la feuille le donne pour cet usage). Soit 0,094 occupant/m², 9,87 W/m²
# d'occupants et 2,8 W/m² d'équipements ; hors occupation 0,178 W/m². Les apports d'un procédé (machines, fours)
# n'y sont pas : ils se donnent par `[usage_regle] apports_w_m2`, ou heure par heure par un élément `apport_horaire`.
DENSITE_ACTIVITE = 0.6 * 0.14 + 0.1 * 0.1
APPORTS_ACTIVITE = DENSITE_ACTIVITE * 105.0 + 0.6 * 2.0 + 0.1 * 16.0
# [S] code du travail, art. R4222-6 : 45 m³/h par occupant dans les ateliers et locaux avec travail physique léger
# [H : la ligne retenue ; 60 dans les autres ateliers], 25 dans les bureaux. Soit 4,03 m³/h par m² [D].
AIR_NEUF_ACTIVITE = 0.6 * 0.14 * 45.0 + 0.1 * 0.1 * 25.0
# LES 3 USAGES DU 10/12/2026, lus sur le même PDF (tableau « Synthèse des scénarios », p. 24 et 25, la page rendue en
# image) et le même classeur (une feuille par usage, profils horaires des locaux), relus le 10/12/2026.
# Hébergement : l'usage 8 de la RE2020, « hôtels 0, 1 et 2 étoiles (partie nuit) » (p. 24 ; classeur, feuille
# HOT012_N) [H : la catégorie ; les hôtels 3, 4 et 5 étoiles (usage 9) ont 0,0375 occupant/m² et 4,625 W/m² dans
# leurs chambres, et la partie jour d'un hôtel (usages 10 et 11 : accueil, petits déjeuners, séminaires) n'est pas
# reprise]. Occupé de 18 h à 9 h, 7 jours sur 7, 52 semaines (p. 24). Locaux : chambre sans cuisine avec salle de bain
# 72,8 % de la surface, 0,05 occupant/m² à 90 W, 4 W/m² d'équipements en occupation, 0,6 hors occupation ;
# circulation 23,3 %, sanitaires 0,7 %, local de service 3,2 %, vides. Le classeur donne à la chambre, heure par
# heure et les 7 jours pareils, 83,3 heures pleines de présence et 56,35 d'équipements par semaine. Rayflect ne tient
# pas une plage qui passe minuit : l'hébergement est tenu à apport constant, la moyenne de la semaine [D], comme le
# logement et la santé. Soit 0,0364 occupant/m² au plus et 2,6 W/m² en moyenne.
DENSITE_HEBERGEMENT = 0.728 * 0.05
APPORTS_HEBERGEMENT = 0.728 * (0.05 * 90.0 * 83.3 + 4.0 * 56.35) / 168.0
# [S] règlement sanitaire départemental type, art. 64-1, note : une chambre de 3 personnes et moins reçoit 30 m³/h par
# local (lu dans le RSD de l'Ardèche, titre III, qui le reprend) ; une chambre par occupant [H : 0,05 occupant/m², une
# chambre de 20 m²]. Les circulations et locaux de service ne sont pas comptés, comme en santé. Soit 1,09 m³/h par m².
AIR_NEUF_HEBERGEMENT = 0.728 * 0.05 * 30.0
# Commerce : l'usage 17 de la RE2020, « commerces » (p. 25 ; classeur, feuille COM). Occupé du lundi au samedi de 7 h à
# 22 h, 52 semaines (p. 25), soit 90 heures par semaine. Locaux : aire de vente de plus de 300 m² 25 % de la surface,
# 0,15 occupant/m² ; aire de vente de moins de 300 m² 40 %, 0,25 occupant/m² ; circulation et accueil 28 %, 0,2
# occupant/m² ; 8 W/m² d'équipements dans ces 3 locaux, rien hors occupation ; sanitaires, douches et local de
# service vides ; 105 W par occupant (la feuille le donne pour cet usage). La présence n'y est pas pleine : le classeur
# la donne heure par heure (de 0,07 à 1, pleine le samedi après-midi seulement), 33,66 heures pleines par semaine ; les
# équipements, 43,5 heures pleines dans la grande aire de vente et 84 dans les 2 autres locaux. Les apports
# « en occupation » sont donc la moyenne sur les 90 heures d'occupation [D] : 7,6 W/m² d'occupants et 6,04 W/m²
# d'équipements. 0,1935 occupant/m² au plus.
DENSITE_COMMERCE = 0.25 * 0.15 + 0.4 * 0.25 + 0.28 * 0.2
EQUIPEMENTS_COMMERCE = 8.0 * (0.25 * 43.5 + 0.4 * 84.0 + 0.28 * 84.0) / 90.0
APPORTS_COMMERCE = DENSITE_COMMERCE * 105.0 * 33.66 / 90.0 + EQUIPEMENTS_COMMERCE
# [S] code du travail, art. R4222-6 : 30 m³/h par occupant dans les locaux de vente ; la densité au plus de la RE2020,
# clients compris [H : l'article vise les travailleurs ; le règlement sanitaire départemental, qui vise le public, n'a
# pas été relu pour les commerces]. Soit 5,81 m³/h par m² [D].
AIR_NEUF_COMMERCE = DENSITE_COMMERCE * 30.0
# Industrie en 3 × 8 h : l'usage 23 de la RE2020, « industries ou artisanats 3x8h » (p. 25 ; classeur, feuille
# IND_3x8). Occupé 24 h sur 24, 7 jours sur 7, 52 semaines (p. 25 ; la dernière semaine de l'année occupée à 50 %,
# non reprise [H]). Mêmes locaux que l'usage 24 (local d'activité), mais l'aire de production est pleine à toute heure :
# 60 % de la surface, 0,14 occupant/m², 2 W/m² d'équipements, 168 heures par semaine ; bureau 10 %, 0,1 occupant/m²,
# 16 W/m², du lundi au vendredi (41,4 heures pleines de présence, 58,61 d'équipements par semaine) ; 105 W par
# occupant. Tenu à apport constant, la moyenne de la semaine [D] : 10,8 W/m², 0,094 occupant/m² au plus. CE N'EST PAS
# UNE INDUSTRIE À PROCÉDÉ : la RE2020 ne compte ni machines ni fours (2 W/m² d'équipements) ; ils se donnent par
# `[usage_regle] apports_w_m2`, ou heure par heure par un élément `apport_horaire`.
APPORTS_INDUSTRIE_3X8 = 0.6 * (0.14 * 105.0 + 2.0) + 0.1 * (0.1 * 105.0 * 41.4 + 16.0 * 58.611) / 168.0
EQUIPEMENTS_INDUSTRIE_3X8 = 0.6 * 2.0 + 0.1 * 16.0 * 58.611 / 168.0
# LES FENÊTRES QUE LES OCCUPANTS OUVRENT (Th-BCE §5.9.3.3.1, p. 195 et 196) : la moitié des baies en bureau, 70 % en
# enseignement, en logement collectif, en local d'activité, en commerce et en industrie en 3 × 8 h, 80 % en santé avec
# hébergement et en hôtel (figure 34, relue le 10/12/2026 pour les 3 derniers usages) ; et une baie s'ouvre au
# plus sur 80 % de son aire, pour une fenêtre à la française (§5.13, tableau 44, p. 267). La part ouvrante d'un usage
# est Pocc × Rouvmax d'une française ; un autre type d'ouvrant se donne par `type_d_ouvrant` (rayflect.aeration).
OUVRANT_FRANCAISE = 0.8
# LE RATIO D'OUVERTURE MAXIMAL PAR TYPE D'OUVRANT, Rouvmax : l'aire la plus grande ouverte sur l'aire en tableau de
# la baie [S] Th-BCE 2020, annexe III de l'arrêté du 4 août 2021, §5.13.3, tableau 44, p. 267, « valeurs par défaut »
# (version consolidée, modifications citées jusqu'à l'arrêté du 19 mars 2026 :
# https://rt-re-batiment.developpement-durable.gouv.fr/IMG/pdf/annexeiii_arrete_4_aout_2021_complet_compresse.pdf).
# L'oscillo-battant y est pris en position oscillante (soufflet, angle de 7°) ; ouvert à la française, c'est une
# française. Aucune formule ne relie l'angle à l'aire dans ce qui a été lu : seules ces 4 lignes.
OUVRANTS = {
    "francaise": 0.8,           # française et anglaise, angle de 90°
    "anglaise": 0.8,
    "italienne": 0.4,           # italienne et soufflet, angle de 15°
    "soufflet": 0.4,
    "oscillo_battant": 0.2,     # soufflet d'oscillo-battant, angle de 7°
    "coulissant": 0.4,
}

USAGES = {
    "bureau": Usage(
        "bureau", "office", round(APPORTS_BUREAU, 1),
        "[S] RE2020, Th-BCE, scénarios des bureaux (p. 24) : 0,104 occupant/m² à 90 W et 10,7 W/m² d'équipements, "
        "moyennés sur les locaux types [D]", heures=(8, 18), jours_ouvres_seuls=True, ferme_l_ete=False,
        part_hors_occupation=round(0.6047 * 1.77776 / APPORTS_BUREAU, 3),
        air_neuf_m3_h_m2=round(25.0 * DENSITE_BUREAU, 2),
        source_air_neuf="[S] code du travail, art. R4222-6 : 25 m³/h par occupant en bureau ; 0,104 occupant/m², "
                        "RE2020 (p. 24)",
        part_ouvrante=0.5 * OUVRANT_FRANCAISE,
        source_ouvrante="[S] RE2020 : la moitié des baies manœuvrées en bureau, 80 % de l'aire d'une fenêtre à la "
                        "française"),
    "enseignement": Usage(
        "enseignement", "education", round(APPORTS_ENSEIGNEMENT, 1),
        "[S] RE2020, Th-BCE, scénarios de l'enseignement primaire (p. 24) : 0,49 occupant/m² à 90 W et "
        "2,1 W/m² d'équipements, moyennés sur les locaux types [D]",
        heures=(8, 17), jours_ouvres_seuls=True, ferme_l_ete=True, part_hors_occupation=0.004,
        air_neuf_m3_h_m2=round(15.0 * DENSITE_ENSEIGNEMENT, 2),
        source_air_neuf="[S] règlement sanitaire départemental type, art. 64 : 15 m³/h par élève ; 0,49 "
                        "occupant/m², RE2020 (p. 24)",
        part_ouvrante=round(0.7 * OUVRANT_FRANCAISE, 2),
        source_ouvrante="[S] RE2020 : 70 % des baies manœuvrées en enseignement, 80 % de l'aire d'une fenêtre à "
                        "la française", suit_les_vacances_scolaires=True),
    "logement": Usage(
        "logement", "residential", round(APPORTS_LOGEMENT, 1),
        "[S] RE2020, Th-BCE, logement collectif (p. 21, 24, 60) : équipements et occupants, en moyenne sur la "
        "semaine [D] ; logement de 60 m² [H]", heures=(0, 24), jours_ouvres_seuls=False, ferme_l_ete=False,
        part_hors_occupation=1.0, air_neuf_m3_h_m2=0.5 * 2.5,
        source_air_neuf="[H] 0,5 volume par heure sous 2,5 m de plafond : la RE2020 prend le débit du système du "
                        "projet",
        part_ouvrante=round(0.7 * OUVRANT_FRANCAISE, 2),
        source_ouvrante="[S] RE2020 : 70 % des baies manœuvrées en logement collectif, 80 % de l'aire d'une "
                        "fenêtre à la française", habitation=True),
    "sante": Usage(
        "sante", "healthcare", round(APPORTS_SANTE, 1),
        "[S] RE2020, Th-BCE, établissements sanitaires avec hébergement (p. 25 ; classeur des scénarios, feuille "
        "EHPAD) : 0,0515 occupant/m² à 90 W et 5,6 W/m² d'équipements au plus, en moyenne sur la semaine [D]",
        heures=(0, 24), jours_ouvres_seuls=False, ferme_l_ete=False, part_hors_occupation=1.0,
        air_neuf_m3_h_m2=round(AIR_NEUF_SANTE, 2),
        source_air_neuf="[S] règlement sanitaire départemental type, art. 64-1 : 30 m³/h par chambre, une chambre "
                        "par résident [H], 18 m³/h par occupant en salle commune ; code du travail, art. R4222-6 : "
                        "25 m³/h en bureau ; locaux types de la RE2020 [D]",
        part_ouvrante=round(0.8 * OUVRANT_FRANCAISE, 2),
        source_ouvrante="[S] RE2020 : 80 % des baies manœuvrées en établissement sanitaire avec hébergement, 80 % "
                        "de l'aire d'une fenêtre à la française", habitation=True),
    "activite": Usage(
        "activite", "industrial_8_18h", round(APPORTS_ACTIVITE, 1),
        "[S] RE2020, Th-BCE, industries ou artisanats 8 h à 18 h (p. 25 ; classeur des scénarios, feuille "
        "IND_8_18h) : 0,094 occupant/m² à 105 W et 2,8 W/m² d'équipements, moyennés sur les locaux types [D] ; "
        "sans apport de procédé, à donner", heures=(8, 18), jours_ouvres_seuls=True, ferme_l_ete=False,
        part_hors_occupation=round(0.1 * 16.0 * 0.11111 / APPORTS_ACTIVITE, 3),
        air_neuf_m3_h_m2=round(AIR_NEUF_ACTIVITE, 2),
        source_air_neuf="[S] code du travail, art. R4222-6 : 45 m³/h par occupant en atelier à travail physique "
                        "léger [H : la ligne], 25 en bureau ; 0,094 occupant/m², RE2020 [D]",
        part_ouvrante=round(0.7 * OUVRANT_FRANCAISE, 2),
        source_ouvrante="[S] RE2020 : 70 % des baies manœuvrées en industrie ou artisanat, 80 % de l'aire d'une "
                        "fenêtre à la française"),
    "hebergement": Usage(
        "hebergement", "hotel", round(APPORTS_HEBERGEMENT, 1),
        "[S] RE2020, Th-BCE, hôtels 0, 1 et 2 étoiles, partie nuit (p. 24 ; classeur des scénarios, feuille "
        "HOT012_N) : 0,0364 occupant/m² à 90 W et 2,9 W/m² d'équipements au plus, en moyenne sur la semaine [D] ; "
        "la catégorie d'hôtel [H]", heures=(0, 24), jours_ouvres_seuls=False, ferme_l_ete=False,
        part_hors_occupation=1.0, air_neuf_m3_h_m2=round(AIR_NEUF_HEBERGEMENT, 2),
        source_air_neuf="[S] règlement sanitaire départemental type, art. 64-1 : 30 m³/h par chambre, une chambre "
                        "par occupant [H] ; 0,05 occupant/m² dans les chambres, RE2020 [D]",
        part_ouvrante=round(0.8 * OUVRANT_FRANCAISE, 2),
        source_ouvrante="[S] RE2020 : 80 % des baies manœuvrées en hôtel, 80 % de l'aire d'une fenêtre à la "
                        "française"),
    "commerce": Usage(
        "commerce", "retail", round(APPORTS_COMMERCE, 1),
        "[S] RE2020, Th-BCE, commerces (p. 25 ; classeur des scénarios, feuille COM) : 0,1935 occupant/m² au plus à "
        "105 W et 7,44 W/m² d'équipements, en moyenne sur les heures d'occupation [D]",
        heures=(7, 22), jours_ouvres_seuls=True, ferme_l_ete=False, part_hors_occupation=0.0,
        air_neuf_m3_h_m2=round(AIR_NEUF_COMMERCE, 2),
        source_air_neuf="[S] code du travail, art. R4222-6 : 30 m³/h par occupant en local de vente ; 0,1935 "
                        "occupant/m² au plus, clients compris, RE2020 [D] [H : l'article vise les travailleurs]",
        part_ouvrante=round(0.7 * OUVRANT_FRANCAISE, 2),
        source_ouvrante="[S] RE2020 : 70 % des baies manœuvrées en commerce, 80 % de l'aire d'une fenêtre à la "
                        "française", samedi_ouvre=True),
    "industrie_3x8": Usage(
        "industrie_3x8", "industrial_3x8", round(APPORTS_INDUSTRIE_3X8, 1),
        "[S] RE2020, Th-BCE, industries ou artisanats 3x8h (p. 25 ; classeur des scénarios, feuille IND_3x8) : "
        "0,094 occupant/m² à 105 W et 1,76 W/m² d'équipements, en moyenne sur la semaine [D] ; sans apport de "
        "procédé, à donner", heures=(0, 24), jours_ouvres_seuls=False, ferme_l_ete=False, part_hors_occupation=1.0,
        air_neuf_m3_h_m2=round(AIR_NEUF_ACTIVITE, 2),
        source_air_neuf="[S] code du travail, art. R4222-6 : 45 m³/h par occupant en atelier à travail physique "
                        "léger [H : la ligne], 25 en bureau ; 0,094 occupant/m², RE2020 [D]",
        part_ouvrante=round(0.7 * OUVRANT_FRANCAISE, 2),
        source_ouvrante="[S] RE2020 : 70 % des baies manœuvrées en industrie ou artisanat en 3 × 8 h, 80 % de "
                        "l'aire d'une fenêtre à la française"),
}
# VACANCES SCOLAIRES. [S] Th-BCE, tableau des scénarios, p. 24, usage 4 « enseignement primaire » : « Inoccupé en
# vacances scolaires hors été » ; le classeur (feuille ENS_PRI) range ces vacances dans des semaines conventionnelles
# (1re de janvier, 1re et 2e de février, 2e et 3e d'avril, 4e d'octobre, 1re de novembre, 3e et 4e de décembre) et y
# met le chauffage et le froid en « réduction de plus de 48 h » (lignes « vacances -1 »), soit 7 °C et 30 °C (p. 24 :
# réduit long) [S : Th-BCE §4.1.3, p. 59 : un jeu de consignes pour l'inoccupation de plus de 48 h]. Rayflect met à la
# place de ces semaines les vacances réelles de la zone du lieu (rayflect.config.calendrier, rayflect.horloge) [D] ; la
# RE2020 tient l'école occupée à 50 % en juillet et août, Rayflect la ferme comme avant (ferme_l_ete [H]), mais aux
# dates des grandes vacances de la zone. En vacances, la présence, les apports (sauf la part hors occupation) et l'air
# neuf s'arrêtent, le chauffage tombe à 7 °C et la climatisation monte à 30 °C ; `[usage_regle] chauffage_vacances_c`
# change le chauffage. `[lieu] vacances_scolaires = false` rend l'ancien comportement : fermé du 7 juillet au
# 31 août seulement, chauffé comme en classe le reste de l'année.
REGLAGE_CHAUFFAGE_VACANCES = "chauffage_vacances_c"
# LA PART ÉLECTRIQUE DES APPORTS : les équipements, sans la chaleur des occupants, en W/m² en occupation, d'après les
# mêmes locaux types de la RE2020 que les apports ci-dessus [D] (rayflect.autoconsommation). Bureau : 16 W/m² sur
# 60,47 % de la surface et 10 sur 10,47 % ; enseignement : 16 sur 10 % et 10 sur 5 % ; logement : la moyenne de la
# semaine, 5,7 W/m² éveillé et 1,14 le reste ; santé : la moyenne de la semaine des chambres, bureaux et salles
# communes ; activité : 2 W/m² sur 60 % et 16 sur 10 % ; hébergement et industrie en 3 × 8 h : la moyenne de la
# semaine ; commerce : la moyenne sur les heures d'occupation. Hors occupation, personne n'est là : les apports que le
# calcul joue sont des équipements (part_hors_occupation × apports_w_m2, au plus la valeur en occupation).
EQUIPEMENTS_EN_OCCUPATION_W_M2 = {
    "bureau": 0.6047 * 16.0 + 0.1047 * 10.0,
    "enseignement": 0.1 * 16.0 + 0.05 * 10.0,
    "logement": (76 * 5.7 + 92 * 1.14) / 168.0,
    "sante": (0.5 * 6.8 * 92.4 + 0.1 * 16.0 * 63.0554 + 0.1 * 6.0 * 77.0) / 168.0,
    "activite": 0.6 * 2.0 + 0.1 * 16.0,
    "hebergement": 0.728 * 4.0 * 56.35 / 168.0,
    "commerce": EQUIPEMENTS_COMMERCE,
    "industrie_3x8": EQUIPEMENTS_INDUSTRIE_3X8,
}


def equipements_retenus(u: "Usage") -> Tuple[float, float, str]:
    """(W/m² en occupation, W/m² hors occupation, d'où ils viennent) : la consommation électrique des équipements de
    l'usage, telle que le calcul la joue dans ses apports."""
    en_occupation = EQUIPEMENTS_EN_OCCUPATION_W_M2[u.nom]
    origine = "[D] RE2020, Th-BCE, équipements des locaux types de l'usage, sans les occupants"
    if u.apports_w_m2 < en_occupation:
        en_occupation = u.apports_w_m2
        origine = "[D] les apports donnés, plus faibles que les équipements de la RE2020 : tous comptés en équipements"
    elif u.source_apports == DONNE:
        origine = ("[H] apports donnés : leur part électrique n'est pas connue, celle des équipements de la RE2020 est "
                   "gardée (à compléter par consommation_en_plus_kw ou un appareil électrique)")
    hors = min(en_occupation, u.part_hors_occupation * u.apports_w_m2)
    return round(en_occupation, 3), round(hors, 3), origine


# LES HEURES D'OCCUPATION que la RE2020 donne à chaque usage (Th-BCE, page du tableau des scénarios) ; un usage
# absent, ou des heures changées par l'étude, sont dits [H].
HEURES_DE_LA_RE2020 = {"bureau": ((8, 18), 24), "enseignement": ((8, 17), 24), "sante": ((0, 24), 25),
                       "activite": ((8, 18), 25), "commerce": ((7, 22), 25), "industrie_3x8": ((0, 24), 25)}

# LES CONSIGNES DE LA RE2020, EN OCCUPATION ET HORS OCCUPATION, par usage [S] Th-BCE (ci-dessus), tableau « Synthèse des
# scénarios », colonnes « Température de consigne chaud/zone » et « Température de consigne froid/zone », chacune en
# « confort », « réduit court » et « réduit long » : lues sur le PDF lui-même, la page rendue en image le 07/12/2026
# (p. 24 : usages 2, 3 et 4 ; p. 25 : usages 19 et 24). La zone a 3 jeux de consignes : l'occupation, l'inoccupation de
# moins de 48 h (réduit court) et celle de plus de 48 h (réduit long) [S] Th-BCE §4.1.3, p. 59. En °C : (chaud en
# occupation, réduit court, réduit long, froid en occupation, réduit court, réduit long), puis la page.
#   logement : usage 2, logements collectifs ; bureau : usage 3 ; enseignement : usage 4, enseignement primaire ;
#   sante : usage 19, établissements sanitaires avec hébergement ; activite : usage 24, industries ou artisanats 8 h à
#   18 h ; hebergement : usage 8, hôtels 0, 1 et 2 étoiles (partie nuit) ; commerce : usage 17 ; industrie_3x8 :
#   usage 23 (relus le 10/12/2026). Tous les usages du tableau (1 à 24) ont 30 °C de froid hors occupation, en réduit
#   court comme en long.
# Ce sont des repères que l'étude appelle par leur nom (REPERE_RE2020) : aucun n'est posé d'office. Un seul réduit de
# chauffage se pose dans Rayflect (`chauffage_reduit_c`) : le réduit long de la RE2020 (7 °C le week-end d'un bureau)
# ne se joue pas ; le froid, lui, a le même réduit court et long, que `froid_reduit_c = "re2020"` joue tel quel.
CONSIGNES_DE_LA_RE2020 = {
    "logement": ((19.0, 16.0, 16.0, 26.0, 30.0, 30.0), 24),
    "bureau": ((19.0, 16.0, 7.0, 26.0, 30.0, 30.0), 24),
    "enseignement": ((19.0, 16.0, 7.0, 26.0, 30.0, 30.0), 24),
    "sante": ((21.0, 18.0, 7.0, 26.0, 30.0, 30.0), 25),
    "activite": ((15.0, 7.0, 7.0, 26.0, 30.0, 30.0), 25),
    "hebergement": ((19.0, 16.0, 7.0, 26.0, 30.0, 30.0), 24),
    "commerce": ((19.0, 16.0, 7.0, 26.0, 30.0, 30.0), 25),
    "industrie_3x8": ((15.0, 7.0, 7.0, 26.0, 30.0, 30.0), 25),
}
REPERE_RE2020 = "re2020"                # le nom que l'étude donne à froid_reduit_c pour la valeur de la RE2020
# Une consigne de froid mise hors d'atteinte : rien n'est refroidi (sans climatisation, et `froid_reduit_c` à cette
# valeur : aucun froid hors occupation) [H : au-delà de toute température d'un local habité].
FROID_HORS_D_ATTEINTE_C = 50.0


def froid_reduit_de_la_re2020(usage: str) -> Tuple[float, str]:
    """Le froid hors occupation de la RE2020 pour cet usage, et sa source."""
    valeurs, page = CONSIGNES_DE_LA_RE2020[usage]
    return valeurs[4], (f"[S] RE2020, méthode Th-BCE 2020, tableau des scénarios, p. {page} : {valeurs[4]:g} °C en "
                        f"inoccupation de moins de 48 h comme de plus (réduit court et long)")


# LES PAROIS PAR DÉFAUT, quand on ne sait du bâtiment que sa période de construction.
# [S] Méthode 3CL-DPE 2021, annexe 1 de l'arrêté du 31 mars 2021 (version d'octobre 2021, « 3CL » ci-dessous) :
#   murs, tableau Umur_tab (§3.2.1.1, p. 13) ; toit, tableau Uph_tab (§3.2.3.1, p. 21), colonne « terrasse » : le
#   toit du modèle est plat ; plancher bas, tableau Upb_tab (§3.2.2.1, p. 17). Colonne des chauffages « autres »
#   que l'effet Joule [H : choix]. Ce sont des valeurs conventionnelles de diagnostic, prudentes, établies pour le
#   logement : rien de publié n'en donne pour le tertiaire existant.
LIGNES_3CL = ("<=74", "75-77", "78-82", "83-88", "89-00", "01-05", "06-12", ">=13")
U_3CL = {
    "u_mur": {"H1": (2.5, 1.0, 1.0, 0.8, 0.5, 0.4, 0.36, 0.23), "H2": (2.5, 1.05, 1.05, 0.84, 0.53, 0.4, 0.36, 0.23),
              "H3": (2.5, 1.11, 1.11, 0.89, 0.56, 0.47, 0.4, 0.25)},
    "u_toit": {"H1": (2.5, 0.75, 0.75, 0.55, 0.4, 0.3, 0.27, 0.14), "H2": (2.5, 0.79, 0.79, 0.58, 0.42, 0.3, 0.27, 0.14),
               "H3": (2.5, 0.83, 0.83, 0.61, 0.44, 0.3, 0.27, 0.14)},
    "u_plancher": {"H1": (2.0, 0.9, 0.9, 0.8, 0.5, 0.3, 0.27, 0.23), "H2": (2.0, 0.95, 0.95, 0.74, 0.63, 0.3, 0.27, 0.23),
                   "H3": (2.0, 1.0, 1.0, 0.89, 0.56, 0.47, 0.4, 0.25)},
}
# Une période de l'étude couvre une ou plusieurs lignes de la 3CL : la moyenne de ces lignes, pondérée par leur
# nombre d'années [D]. La 3CL n'a pas de ligne après 2012 : 2021_et_apres reprend la dernière, plus prudente que
# la RE2020.
PERIODES_EN_LIGNES_3CL = {
    "avant_1948": {"<=74": 1}, "1949_1974": {"<=74": 1}, "1975_1988": {"75-77": 3, "78-82": 5, "83-88": 6},
    "1989_2000": {"89-00": 1}, "2001_2005": {"01-05": 1}, "2006_2012": {"06-12": 1}, "2013_2020": {">=13": 1},
    "2021_et_apres": {">=13": 1},
}
ZONE_PAR_DEFAUT = "H2"                  # [H] la zone du milieu, quand le lieu n'en dit rien
# LA PERMÉABILITÉ À L'AIR DE L'ENVELOPPE sous 4 Pa, en m³/h par m² de parois déperditives hors plancher bas.
# [S] 3CL §4, p. 39, colonne « appartement ou immeuble » [H : choix ; la colonne « maison » est plus étanche
# avant 1948 et après 2012].
Q4PA_PAR_PERIODE = {"avant_1948": 4.6, "1949_1974": 2.0, "1975_1988": 1.5, "1989_2000": 1.5, "2001_2005": 1.5,
                    "2006_2012": 1.5, "2013_2020": 1.0, "2021_et_apres": 1.0}
# [S] 3CL §4, p. 38-39 : n50 = Q4Pa / ((4/50)^(2/3) V), puis le débit des infiltrations dues au vent vaut e n50 V,
# avec e = 0,07 pour un bâtiment dont plusieurs façades sont exposées (sans écart entre air soufflé et repris).
EXPOSANT_DE_FUITE = 2.0 / 3.0
COEFFICIENT_DE_PROTECTION_E = 0.07
# LE VITRAGE D'ORIGINE, faute de mieux : simple avant 1975, double jusqu'en 2005, double peu émissif à l'argon
# ensuite. [H : choix ; la 3CL dit seulement (p. 25) que les doubles et triples vitrages posés à partir de 2006
# sont réputés à l'argon ou au krypton.] Les valeurs de chaque type sont sourcées (VITRAGES ci-dessous).
VITRAGE_PAR_PERIODE = {"avant_1948": "simple", "1949_1974": "simple", "1975_1988": "double", "1989_2000": "double",
                       "2001_2005": "double", "2006_2012": "double_peu_emissif", "2013_2020": "double_peu_emissif",
                       "2021_et_apres": "double_peu_emissif"}


def _de_la_3cl(grandeur: str, periode: str, zone: str) -> float:
    lignes = PERIODES_EN_LIGNES_3CL[periode]
    valeurs = U_3CL[grandeur][zone]
    total = sum(lignes.values())
    return round(sum(valeurs[LIGNES_3CL.index(ligne)] * poids for ligne, poids in lignes.items()) / total, 3)


def zone_de_calcul(zone: Optional[str]) -> str:
    """H1, H2 ou H3 depuis une zone climatique (H1a...H3), ou la zone par défaut."""
    return zone[:2] if zone and zone[:2] in ("H1", "H2", "H3") else ZONE_PAR_DEFAUT


def parois_de_la_periode(periode: str, zone: Optional[str] = None) -> Dict[str, float]:
    """Les valeurs par défaut de la période : U des parois, du vitrage, facteur solaire, perméabilité sous 4 Pa."""
    z = zone_de_calcul(zone)
    u_vitrage, g_vitrage = VITRAGES[VITRAGE_PAR_PERIODE[periode]]
    return dict(u_mur=_de_la_3cl("u_mur", periode, z), u_toit=_de_la_3cl("u_toit", periode, z),
                u_plancher=_de_la_3cl("u_plancher", periode, z), u_vitrage=u_vitrage, g_vitrage=g_vitrage,
                q4pa=Q4PA_PAR_PERIODE[periode])


# LE PLANCHER BAS SUR TERRE-PLEIN : le U posé contre le sol n'est pas celui de la dalle seule (Upb) mais Ue, qui compte
# le sol sous elle. [S] Méthode 3CL-DPE 2021, annexe 1 de l'arrêté du 31 mars 2021, §3.2.2 (p. 17 et 18 de la copie
# lue) : sur vide sanitaire, sous-sol non chauffé ou terre-plein, les déperditions se comptent avec Ue « en
# remplacement de Upb », donné par tableaux selon Upb et 2S/P (S, aire du plancher bas ; P, son périmètre donnant sur
# l'extérieur ou un local non chauffé ; 2S/P arrondi à l'entier le plus proche) ; les valeurs absentes s'obtiennent
# « par interpolation et extrapolation » en droites. Tableaux « Si le plancher donne sur terre-plein », p. 18 :
# colonnes de Upb, lignes de 2S/P.
# Pourquoi ce choix : verification/plancher_bas/LISEZMOI.md (Upb contre 18 °C sous-estimait le chauffage de 13 % face
# au sol calculé de Kiva). La 3CL compte en plus le pont thermique plancher bas / mur (§3.4.1) : rayflect.ponts_thermiques
# le compte déjà, comme avant.
UE_TERRE_PLEIN_AVANT_2001 = ((3.4, 1.5, 0.85, 0.6, 0.46, 0.37, 0.31), {
    3: (0.7, 0.6, 0.49, 0.39, 0.33, 0.28, 0.25), 4: (0.65, 0.55, 0.45, 0.36, 0.31, 0.26, 0.23),
    5: (0.58, 0.5, 0.42, 0.34, 0.29, 0.25, 0.22), 6: (0.52, 0.45, 0.38, 0.32, 0.27, 0.24, 0.21),
    7: (0.48, 0.42, 0.36, 0.3, 0.26, 0.23, 0.2), 8: (0.45, 0.39, 0.33, 0.28, 0.25, 0.22, 0.2),
    9: (0.39, 0.35, 0.31, 0.27, 0.24, 0.21, 0.19), 10: (0.38, 0.34, 0.3, 0.26, 0.23, 0.2, 0.18),
    12: (0.35, 0.31, 0.27, 0.23, 0.21, 0.19, 0.17), 14: (0.3, 0.27, 0.24, 0.21, 0.19, 0.17, 0.16),
    16: (0.26, 0.24, 0.22, 0.2, 0.18, 0.16, 0.15), 18: (0.25, 0.24, 0.21, 0.18, 0.17, 0.15, 0.14),
    20: (0.23, 0.21, 0.19, 0.17, 0.16, 0.14, 0.13)})
UE_TERRE_PLEIN_DEPUIS_2001 = ((3.4, 1.5, 0.85, 0.59, 0.46), {
    3: (0.78, 0.56, 0.43, 0.35, 0.3), 4: (0.68, 0.51, 0.4, 0.33, 0.28), 5: (0.6, 0.46, 0.38, 0.32, 0.27),
    6: (0.54, 0.43, 0.35, 0.3, 0.26), 7: (0.49, 0.39, 0.33, 0.28, 0.25), 8: (0.45, 0.37, 0.31, 0.27, 0.24),
    9: (0.42, 0.34, 0.29, 0.26, 0.23), 10: (0.39, 0.32, 0.28, 0.24, 0.22), 12: (0.35, 0.29, 0.25, 0.22, 0.2),
    14: (0.31, 0.26, 0.23, 0.2, 0.19), 16: (0.28, 0.24, 0.21, 0.19, 0.17), 18: (0.26, 0.22, 0.2, 0.18, 0.16),
    20: (0.24, 0.21, 0.18, 0.17, 0.15)})
PERIODES_DEPUIS_2001 = ("2001_2005", "2006_2012", "2013_2020", "2021_et_apres")
SOURCE_UE = ("3CL-DPE 2021, annexe 1, §3.2.2, tableau « Si le plancher donne sur terre-plein », p. 18 de la copie lue")


def _droite(x: float, xs, ys) -> float:
    """Interpolation linéaire entre les 2 points voisins ; hors des bornes, la droite des 2 points du bout."""
    points = sorted(zip(xs, ys))
    if x <= points[0][0]:
        a, b = points[0], points[1]
    elif x >= points[-1][0]:
        a, b = points[-2], points[-1]
    else:
        a, b = next((p, q) for p, q in zip(points, points[1:]) if p[0] <= x <= q[0])
    return a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0])


@dataclass(frozen=True)
class UeTerrePlein:
    """Le Ue d'un plancher bas sur terre-plein et comment il a été lu."""
    ue: float
    upb: float
    deux_s_sur_p: int                       # arrondi et borné, la ligne lue
    tableau: str                            # « avant 2001 » ou « à partir de 2001 »
    remarques: Tuple[str, ...] = ()         # ce qui sort du tableau : bornes, extrapolation


def ue_terre_plein(upb: float, aire_m2: float, perimetre_m: float, periode: str) -> UeTerrePlein:
    """Le Ue de la 3CL d'un plancher sur terre-plein [S : SOURCE_UE].

    - Le tableau : « bâtiment construit avant 2001 » ou « à partir de 2001 », selon la période de construction (un
      plancher isolé après coup garde le tableau de sa construction, comme dans la 3CL).
    - 2S/P arrondi à l'entier le plus proche [S] ; borné à 3 et 20, les lignes extrêmes du tableau [H : la 3CL n'en dit
      rien] ; une ligne absente (11, 13...) interpolée entre ses voisines [S : « par interpolation »]. Sans périmètre
      exposé (tout mitoyen), la ligne 20.
    - Upb entre 2 colonnes : interpolé ; au-delà des colonnes du bout : extrapolé par la droite des 2 dernières [S :
      « et extrapolation »]. Ue n'est jamais pris au-dessus de Upb : le sol ajoute une résistance, il n'en retire pas
      [D] ; quand la droite le donnerait, Ue = Upb, et c'est dit.
    Lève ValueError pour un Upb ou une aire qui ne sont pas positifs."""
    if not upb > 0 or not aire_m2 > 0 or perimetre_m < 0:
        raise ValueError(f"Ue : Upb {upb!r}, aire {aire_m2!r} m², périmètre {perimetre_m!r} m")
    depuis_2001 = periode in PERIODES_DEPUIS_2001
    colonnes, lignes = UE_TERRE_PLEIN_DEPUIS_2001 if depuis_2001 else UE_TERRE_PLEIN_AVANT_2001
    remarques = []
    brut = 2.0 * aire_m2 / perimetre_m if perimetre_m > 0 else float("inf")
    rang = int(brut + 0.5) if brut != float("inf") else 20
    if rang < 3 or rang > 20:
        remarques.append(f"2S/P {brut:.1f} hors du tableau (3 à 20) : ligne {min(20, max(3, rang))} [H]")
        rang = min(20, max(3, rang))
    if upb > colonnes[0] or upb < colonnes[-1]:
        remarques.append(f"Upb {upb:.2f} hors des colonnes ({colonnes[-1]:g} à {colonnes[0]:g}) : extrapolé en "
                         f"droite [S]")
    par_ligne = {n: _droite(upb, colonnes, v) for n, v in lignes.items()}
    rangs = sorted(par_ligne)
    ue = _droite(rang, rangs, [par_ligne[n] for n in rangs])
    if ue >= upb:
        remarques.append(f"la droite donnerait Ue {ue:.2f} ≥ Upb : Ue = Upb [D]")
        ue = upb
    return UeTerrePlein(round(ue, 4), upb, rang, "à partir de 2001" if depuis_2001 else "avant 2001",
                        tuple(remarques))


# L'OUVERTURE DES FENÊTRES PAR LES OCCUPANTS. [S] RE2020, Th-BCE §5.13, gestion manuelle (p. 255-269) : hors
# saison de chauffe, l'ouverture va de 23 à 25 °C de température ressentie dedans (figure 62) ; rien sous 10 °C
# dehors, tout à 18 °C (figure 61) ; les occupants gardent ouvert tant qu'il ne fait pas plus de 3 °C de plus
# dehors que dedans. EnergyPlus ouvre en tout ou rien : on prend le milieu de chaque rampe [D].
OUVERTURE_T_INTERIEURE_MIN_C = 24.0     # on ouvre quand il fait plus de 24 °C dedans...
OUVERTURE_T_EXTERIEURE_MIN_C = 14.0     # ...qu'il fait plus de 14 °C dehors...
OUVERTURE_ECART_MIN_K = -3.0            # ...et pas plus de 3 °C de plus dehors que dedans
OUVERTURE_PART_DE_BAIE = USAGES["bureau"].part_ouvrante     # sert à qui appelle `appliquer` sans usage
# [D] Le tirage d'une fenêtre ouverte sur une seule façade : voir rayflect.aeration, qui déduit cette valeur
# (0,6 / (3 racine(2))). Honeybee propose 0,45, qui compte toute la hauteur de la baie comme hauteur de tirage et
# donne 3,2 fois ce débit. Une étude passe par rayflect.aeration ; cette valeur sert à qui appelle `appliquer` seul.
OUVERTURE_COEFFICIENT_DE_TIRAGE = 0.1414

# [S] Règles Th-bât, fascicule « Matériaux », 2017 : béton plein de granulats courants, 2 000 < ρ ≤ 2 300 kg/m³,
# λ = 1,65 W/m.K et Cp = 1 000 J/kg.K (§2.2.1.1, p. 7) ; plaque de plâtre à parement carton, 750 ≤ ρ ≤ 900 kg/m³,
# λ = 0,25 W/m.K, « valeur par défaut » (§2.3.1, p. 12). Épaisseurs : [H].
BETON = dict(k=1.65, rho=2300.0, cp=1000.0)
MASSE_BETON = dict(epaisseur=0.15, **BETON)                         # [H] l'épaisseur : 15 cm de béton
PLAQUE = dict(epaisseur=0.013, k=0.25, rho=850.0, cp=1000.0)        # [H] l'épaisseur : 13 mm
R_SURFACES = 0.17                   # [S] Th-bât, Parois opaques, tableau X, p. 14 : Rsi 0,13 + Rse 0,04 (mur)
# [S] Règles Th-U Ex (bâtiments existants, 2008), fascicule 2, p. 5 : « autres isolants thermiques (laine
# minérale, polystyrène expansé...) », 0,04 W/m.K, la valeur par défaut d'un isolant existant non identifié.
CONDUCTIVITE_ISOLANT = 0.040
U_MUR_SANS_ISOLANT = 2.5            # [S] 3CL §3.2.1.1, p. 13 : mur non isolé de type inconnu ; préférer donner u_mur
ISOLATIONS = ("aucune", "interieure", "exterieure")
INERTIES = ("lourde", "legere")

# Vitrages : (Uw, U de la fenêtre entière en W/m².K ; Sw, facteur solaire de la fenêtre entière). Une baie du
# modèle est la fenêtre entière, menuiserie comprise : ce sont les bonnes grandeurs, pas celles du vitrage seul.
# [S] 3CL, fenêtre battante en PVC posée au nu extérieur [H : choix de la menuiserie] :
#   Ug du vitrage (§3.3.1, p. 23-25) : simple 5,8 ; double à lame d'air de 16 mm 2,7 ; double peu émissif à
#   l'argon, 16 mm, 1,1 ; triple peu émissif à l'argon, 16 mm, 0,7 ;
#   Uw selon Ug, menuiserie PVC (§3.3.2, p. 28) ; Sw (§6.2.1, p. 46).
# Le contrôle solaire n'a pas de ligne dans la 3CL : son facteur solaire reste [H], son Uw est celui du double
# peu émissif.
VITRAGES = {
    "simple": (4.9, 0.54),
    "double": (2.6, 0.48),
    "double_peu_emissif": (1.4, 0.42),
    "triple": (1.1, 0.39),
    "controle_solaire": (1.4, 0.30),
}
PAROIS_PAR_PERIODE = {periode: parois_de_la_periode(periode) for periode in PERIODES_EN_LIGNES_3CL}   # en zone H2

# ════════════════════════════════════════════════════════════════════════════
#  UNE PAROI DONNÉE : PAR SES COUCHES OU PAR SON U, POUR TOUTES OU POUR CERTAINES FACES
# ════════════════════════════════════════════════════════════════════════════
# [[parois.paroi]] dans l'étude (ticket 21) :
#
#     [[parois.paroi]]
#     quoi = "mur"                          # mur, toit ou plancher
#     nom = "mur nord"
#     orientations = ["N"]                  # facultatif, murs seulement ; niveau = 0 (le rang) facultatif aussi
#     u_source = 0.21                       # facultatif : le U de la source, dit à côté du U recalculé
#     absorption_exterieure = 0.23          # facultatif ; absorption_interieure aussi
#     [[parois.paroi.couches]]              # une table par couche, de l'intérieur vers le dehors ; ou u = 0.29
#     nom = "plâtre"                        # dans [[parois.paroi]] à la place des couches
#     epaisseur_m = 0.015
#     conductivite_w_m_k = 0.57
#     masse_volumique_kg_m3 = 1150
#     chaleur_massique_j_kg_k = 1000
#     [[parois.paroi.couches]]
#     nom = "lame d'air"                    # une couche sans masse : sa résistance seule
#     resistance_m2k_w = 0.17
# (sur une ligne, une couche s'écrit aussi en table en ligne : couches = [{ nom = ..., ... }, ...])
#
# Une face prend la paroi la plus précise qui la vise (orientation et niveau, puis l'un des 2, puis aucun) ; sans paroi
# donnée, la paroi commune de [parois] (u_mur, isolant, période). Une paroi sans orientation ni niveau est la paroi
# commune : elle exclut u_mur (u_toit, u_plancher) et l'isolant donné en cm pour la même paroi.
# Le U recalculé est 1 / (Rsi + Σ e/λ + Σ R + Rse), les résistances superficielles conventionnelles d'une paroi en
# contact avec l'extérieur [S : NF EN ISO 6946, tableau 7 : Rsi 0,13 flux horizontal (mur), 0,10 montant (toit), 0,17
# descendant (plancher) ; Rse 0,04]. EnergyPlus calcule ses propres échanges de surface, heure par heure : ce U sert
# à comparer avec la source, pas au calcul.
# Le plancher entre 2 niveaux (quoi = "plancher_intermediaire") : ses couches DU HAUT VERS LE BAS (de la face du
# niveau du dessus à celle du niveau du dessous) ; `niveau` est le rang du niveau du DESSUS. Ses 2 faces sont
# intérieures : Rsi des 2 côtés, 0,10 m².K/W [S : NF EN ISO 6946, tableau 7, flux montant, le cas du chauffage
# quand le bas est plus chaud] ; sans paroi donnée, une dalle de béton armé de 20 cm (PLANCHER_INTERMEDIAIRE : le
# matériau sourcé, l'épaisseur [H]).
QUOI = ("mur", "toit", "plancher", "plancher_intermediaire")
RSI_PAR_QUOI = {"mur": 0.13, "toit": 0.10, "plancher": 0.17, "plancher_intermediaire": 0.10}
RSE_PAR_QUOI = {"plancher_intermediaire": 0.10}
RSE = 0.04
CLES_DE_COUCHE = ("nom", "epaisseur_m", "conductivite_w_m_k", "masse_volumique_kg_m3", "chaleur_massique_j_kg_k",
                  "resistance_m2k_w")
SECTEURS_DES_MURS = ("N", "NE", "E", "SE", "S", "SO", "O", "NO")


def _positif(valeur, nom: str) -> float:
    import math

    if isinstance(valeur, bool) or not isinstance(valeur, (int, float)) or not math.isfinite(valeur) or valeur <= 0:
        raise ValueError(f"{nom} : {valeur!r} ; un nombre positif")
    return float(valeur)


@dataclass(frozen=True)
class Couche:
    """Une couche d'une paroi : épaisseur (m), conductivité (W/m.K), masse volumique (kg/m³), chaleur massique
    (J/kg.K) ; ou une résistance seule (m².K/W), sans masse : une lame d'air, un pare-vapeur."""
    nom: str
    epaisseur_m: Optional[float] = None
    conductivite_w_m_k: Optional[float] = None
    masse_volumique_kg_m3: Optional[float] = None
    chaleur_massique_j_kg_k: Optional[float] = None
    resistance_m2k_w: Optional[float] = None

    def __post_init__(self):
        if not isinstance(self.nom, str) or not self.nom.strip():
            raise ValueError("une couche sans nom")
        ou = f"couche « {self.nom} »"
        massiques = ("epaisseur_m", "conductivite_w_m_k", "masse_volumique_kg_m3", "chaleur_massique_j_kg_k")
        donnees = [c for c in massiques if getattr(self, c) is not None]
        if self.resistance_m2k_w is not None:
            if donnees:
                raise ValueError(f"{ou} : resistance_m2k_w seule (une couche sans masse), ou les 4 grandeurs "
                                 f"{', '.join(massiques)}, pas les 2")
            _positif(self.resistance_m2k_w, f"{ou}, resistance_m2k_w")
            return
        manquent = [c for c in massiques if c not in donnees]
        if manquent:
            raise ValueError(f"{ou} : il manque {', '.join(manquent)} (ou resistance_m2k_w seule, sans masse)")
        for c in massiques:
            _positif(getattr(self, c), f"{ou}, {c}")
        if self.epaisseur_m > 3.0:
            raise ValueError(f"{ou}, epaisseur_m : {self.epaisseur_m:g} m ; en mètres (EnergyPlus refuse plus de 3 m)")
        if self.chaleur_massique_j_kg_k < 100.0:
            raise ValueError(f"{ou}, chaleur_massique_j_kg_k : {self.chaleur_massique_j_kg_k:g} ; en J/kg.K, 100 au "
                             f"moins (EnergyPlus)")

    @property
    def resistance(self) -> float:
        if self.resistance_m2k_w is not None:
            return self.resistance_m2k_w
        return self.epaisseur_m / self.conductivite_w_m_k


@dataclass(frozen=True)
class ParoiDonnee:
    """Un mur, un toit ou un plancher donné par ses couches (de l'intérieur vers le dehors) ou par son U, pour
    toutes les faces de ce type ou pour celles d'une orientation, d'un niveau."""
    quoi: str
    nom: Optional[str] = None
    u: Optional[float] = None
    couches: Tuple[Couche, ...] = ()
    orientations: Optional[Tuple[str, ...]] = None
    niveau: Optional[int] = None
    u_source: Optional[float] = None
    absorption_exterieure: Optional[float] = None
    absorption_interieure: Optional[float] = None
    rsi_m2k_w: Optional[float] = None
    rse_m2k_w: Optional[float] = None

    def __post_init__(self):
        if self.quoi not in QUOI:
            raise ValueError(f"paroi, quoi : « {self.quoi} » ; connus : {', '.join(QUOI)}")
        ou = f"{self.quoi} « {self.nom or 'sans nom'} »"
        couches = []
        for c in self.couches or ():
            if isinstance(c, dict):
                inconnues = sorted(set(c) - set(CLES_DE_COUCHE))
                if inconnues:
                    raise ValueError(f"{ou}, couche : clés inconnues : {', '.join(inconnues)} ; connues : "
                                     f"{', '.join(CLES_DE_COUCHE)}")
                c = Couche(**c)
            elif isinstance(c, (tuple, list)) and len(c) == 5:
                c = Couche(*c)              # (nom, épaisseur m, λ, ρ, c), comme verification/maisons_jumelles_phases.py
            elif not isinstance(c, Couche):
                raise ValueError(f"{ou}, couche : {c!r} ; une table {{ nom, epaisseur_m, conductivite_w_m_k, "
                                 f"masse_volumique_kg_m3, chaleur_massique_j_kg_k }}")
            couches.append(c)
        object.__setattr__(self, "couches", tuple(couches))
        if (self.u is None) == (not couches):
            raise ValueError(f"{ou} : donner u (W/m².K) ou couches (de l'intérieur vers le dehors), l'un ou l'autre")
        if self.u is not None:
            _positif(self.u, f"{ou}, u")
        for cle in ("u_source", "rsi_m2k_w", "rse_m2k_w"):
            if getattr(self, cle) is not None:
                _positif(getattr(self, cle), f"{ou}, {cle}")
        if self.u is not None and (self.rsi_m2k_w is not None or self.rse_m2k_w is not None or self.u_source is not None):
            raise ValueError(f"{ou} : u_source, rsi_m2k_w et rse_m2k_w vont avec des couches (le U recalculé)")
        if self.orientations is not None:
            if self.quoi != "mur":
                raise ValueError(f"{ou} : une orientation ne vaut que pour un mur")
            if isinstance(self.orientations, str) or not self.orientations or any(
                    o not in SECTEURS_DES_MURS for o in self.orientations):
                raise ValueError(f"{ou}, orientations : {self.orientations!r} ; une liste parmi "
                                 f"{', '.join(SECTEURS_DES_MURS)}")
            object.__setattr__(self, "orientations", tuple(self.orientations))
        if self.niveau is not None and (isinstance(self.niveau, bool) or not isinstance(self.niveau, int)
                                        or self.niveau < 0):
            raise ValueError(f"{ou}, niveau : {self.niveau!r} ; le rang d'un niveau, 0 pour le plus bas")
        for cle in ("absorption_exterieure", "absorption_interieure"):
            v = getattr(self, cle)
            if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float)) or not 0.0 <= v <= 1.0):
                raise ValueError(f"{ou}, {cle} : {v!r} ; une absorption solaire est comprise entre 0 et 1")
        if (len(couches) == 1 and self.absorption_exterieure is not None and self.absorption_interieure is not None
                and self.absorption_exterieure != self.absorption_interieure):
            raise ValueError(f"{ou} : une seule couche porte les 2 faces ; EnergyPlus ne lui donne qu'une absorption")

    @property
    def commune(self) -> bool:
        return self.orientations is None and self.niveau is None

    @property
    def rsi(self) -> float:
        return self.rsi_m2k_w if self.rsi_m2k_w is not None else RSI_PAR_QUOI[self.quoi]

    @property
    def rse(self) -> float:
        return self.rse_m2k_w if self.rse_m2k_w is not None else RSE_PAR_QUOI.get(self.quoi, RSE)

    def u_recalcule(self) -> float:
        """Le U des couches, avec les résistances superficielles retenues ; le U donné sinon."""
        if self.u is not None:
            return self.u
        return 1.0 / (self.rsi + sum(c.resistance for c in self.couches) + self.rse)

    def en_clair(self) -> str:
        """La ligne du compte rendu : où elle va, ses couches, le U recalculé à côté de celui de la source."""
        def fr(v, f="g"):
            return format(v, f).replace(".", ",")

        ou = (" (" + ", ".join(filter(None, [" ".join(self.orientations) if self.orientations else "",
                                             f"niveau {self.niveau}" if self.niveau is not None else ""])) + ")"
              if not self.commune else " (toutes les faces sans autre paroi)")
        tete = f"{self.quoi} « {self.nom} »" if self.nom else self.quoi
        if self.quoi == "plancher_intermediaire":
            ou = ou.replace("niveau ", "sous le niveau ").replace("toutes les faces", "tous les planchers entre niveaux")
        absorptions = "".join(f" ; absorption solaire {cote} {fr(v)}, donnée" for cote, v in (
            ("extérieure", self.absorption_exterieure), ("intérieure", self.absorption_interieure)) if v is not None)
        if self.u is not None:
            return (f"{tete}{ou} : U = {fr(self.u)} W/m².K, donné ; couches génériques de Rayflect (inertie et place "
                    f"de l'isolant de [parois]){absorptions}")
        couches = " ; ".join(f"{c.nom} {fr(c.epaisseur_m * 100)} cm, λ {fr(c.conductivite_w_m_k)}"
                             if c.resistance_m2k_w is None else f"{c.nom} R {fr(c.resistance_m2k_w)}"
                             for c in self.couches)
        u = self.u_recalcule()
        source = ("" if self.u_source is None else
                  f" ; U de la source {fr(self.u_source)}, écart {fr(100.0 * (u / self.u_source - 1.0), '+.1f')} %")
        origine = "donnés" if self.rsi_m2k_w is not None or self.rse_m2k_w is not None else "[S] NF EN ISO 6946"
        sens = "du haut vers le bas" if self.quoi == "plancher_intermediaire" else "de l'intérieur vers le dehors"
        return (f"{tete}{ou} : {len(self.couches)} couches {sens} ({couches}) ; U recalculé "
                f"{fr(u, '.3f')} W/m².K avec Rsi {fr(self.rsi)} et Rse {fr(self.rse)} m².K/W ({origine}){source}"
                f"{absorptions}")


def construction_par_couches(nom: str, couches, absorption_exterieure: Optional[float] = None,
                             absorption_interieure: Optional[float] = None) -> OpaqueConstruction:
    """La construction d'EnergyPlus de couches données DE L'INTÉRIEUR VERS LE DEHORS (des Couche, ou des tuples
    (nom, épaisseur m, λ, ρ, c) comme ceux de verification/maisons_jumelles_phases.py), retournées dans l'ordre de
    Honeybee, du dehors vers le dedans. Les absorptions sont celles des faces extérieure et intérieure."""
    import re

    materiaux = []
    for k, c in enumerate(couches):
        if not isinstance(c, Couche):
            c = Couche(c[0], *c[1:5])
        ident = re.sub(r"[^A-Za-z0-9_]", "_", f"{nom}_{k}_{c.nom}")[:90]
        if c.resistance_m2k_w is not None:
            materiaux.append(EnergyMaterialNoMass(ident, c.resistance_m2k_w))
        else:
            materiaux.append(EnergyMaterial(ident, c.epaisseur_m, c.conductivite_w_m_k, c.masse_volumique_kg_m3,
                                            c.chaleur_massique_j_kg_k))
    paroi = OpaqueConstruction(nom, list(reversed(materiaux)))
    _teinter(paroi, absorption_exterieure)
    return _teinter_dedans(paroi, absorption_interieure)


@dataclass(frozen=True)
class Parois:
    """Ce qu'on sait des parois. Tout ce qui est laissé vide vient de la période de construction [H].

    Du plus sûr au moins sûr : une valeur de U donnée, une épaisseur d'isolant, un type de vitrage, puis la
    période. La place de l'isolant et l'inertie changent la surchauffe à U égal : un isolant posé à l'intérieur
    cache la masse du mur, qui n'amortit plus les pointes de chaleur.
    """
    isolation_des_murs: Optional[str] = None        # aucune, interieure ou exterieure
    isolant_des_murs_cm: Optional[float] = None
    isolant_du_toit_cm: Optional[float] = None
    isolant_du_plancher_cm: Optional[float] = None
    vitrage: Optional[str] = None                   # clé de VITRAGES
    inertie: str = "lourde"                         # lourde : béton ou maçonnerie ; legere : ossature
    u_mur: Optional[float] = None
    u_toit: Optional[float] = None
    u_plancher: Optional[float] = None
    u_vitrage: Optional[float] = None
    g_vitrage: Optional[float] = None
    n50: Optional[float] = None
    absorption_des_murs: Optional[float] = None     # part du soleil que la face extérieure absorbe : sa teinte
    absorption_du_toit: Optional[float] = None
    absorption_interieure: Optional[float] = None   # celle des faces intérieures de toutes les parois opaques
    paroi: Tuple[ParoiDonnee, ...] = ()             # [[parois.paroi]] : des parois données par couches ou par U

    def __post_init__(self):
        object.__setattr__(self, "paroi", tuple(
            p if isinstance(p, ParoiDonnee) else _paroi_lue(p) for p in (self.paroi or ())))
        if self.isolation_des_murs is not None and self.isolation_des_murs not in ISOLATIONS:
            raise ValueError(f"isolation des murs : « {self.isolation_des_murs} » n'est pas dans {', '.join(ISOLATIONS)}")
        if self.inertie not in INERTIES:
            raise ValueError(f"inertie : « {self.inertie} » n'est pas dans {', '.join(INERTIES)}")
        if self.vitrage is not None and self.vitrage not in VITRAGES:
            raise ValueError(f"vitrage inconnu : « {self.vitrage} ». Connus : {', '.join(VITRAGES)}")
        for nom in ("isolant_des_murs_cm", "isolant_du_toit_cm", "isolant_du_plancher_cm", "u_mur", "u_toit",
                    "u_plancher", "u_vitrage", "g_vitrage", "n50"):
            valeur = getattr(self, nom)
            if valeur is not None and (isinstance(valeur, bool) or valeur <= 0):
                raise ValueError(f"{nom} : {valeur} n'est pas une valeur possible")
        for nom in ("absorption_des_murs", "absorption_du_toit", "absorption_interieure"):
            valeur = getattr(self, nom)
            if valeur is not None and (isinstance(valeur, bool) or not 0.0 <= valeur <= 1.0):
                raise ValueError(f"{nom} : {valeur} ; une absorption solaire est comprise entre 0 et 1 "
                                 f"(0 : une paroi qui ne reçoit aucun soleil, un cas de banc d'essai)")
        if self.g_vitrage is not None and self.g_vitrage >= 1.0:
            raise ValueError(f"g_vitrage : {self.g_vitrage} ; un facteur solaire est compris entre 0 et 1")
        if self.isolation_des_murs == "aucune" and self.isolant_des_murs_cm:
            raise ValueError("isolation des murs « aucune » et une épaisseur d'isolant : il faut choisir")
        for quoi, u, isolant in (("mur", "u_mur", "isolant_des_murs_cm"), ("toit", "u_toit", "isolant_du_toit_cm"),
                                 ("plancher", "u_plancher", "isolant_du_plancher_cm")):
            communes = [p for p in self.paroi if p.quoi == quoi and p.commune]
            if len(communes) > 1:
                raise ValueError(f"2 parois « {quoi} » sans orientation ni niveau : une seule paroi commune")
            doubles = [c for c in (u, isolant) if getattr(self, c) is not None]
            if communes and doubles:
                raise ValueError(f"{', '.join(doubles)} et une paroi « {quoi} » commune ([[parois.paroi]] sans "
                                 f"orientation ni niveau) disent la même paroi : l'un ou l'autre")
        vus = {}
        for p in self.paroi:
            cle = (p.quoi, p.orientations, p.niveau)
            if cle in vus:
                raise ValueError(f"2 parois « {p.quoi} » visent les mêmes faces ({vus[cle]} et {p.nom or 'sans nom'})")
            vus[cle] = p.nom or "sans nom"

    def paroi_commune(self, quoi: str) -> Optional[ParoiDonnee]:
        return next((p for p in self.paroi if p.quoi == quoi and p.commune), None)


CLES_DE_PAROI = tuple(ParoiDonnee.__dataclass_fields__)

# Ce qui, dans un scénario ou une mesure proposée, change une paroi commune : refusé quand l'étude donne des parois de
# ce type par [[parois.paroi]], que le changement ne toucherait pas (un « mur isolé » qui laisserait le mur nord donné).
CHANGENT_LA_PAROI = {"mur": ("u_mur", "isolant_des_murs_cm", "isolation_des_murs", "inertie"),
                     "toit": ("u_toit", "isolant_du_toit_cm", "inertie"), "plancher": ("u_plancher", "isolant_du_plancher_cm")}


def conflits_du_scenario(parois: "Parois", changes: Dict[str, object]) -> List[str]:
    """Ce qu'un scénario change dans [parois] sans pouvoir le faire proprement, quand l'étude donne des parois par
    [[parois.paroi]] : rien quand le scénario donne lui-même sa liste (`paroi`), qui remplace celle de l'étude."""
    if "paroi" in changes or not parois.paroi:
        return []
    conflits = []
    for quoi, cles in CHANGENT_LA_PAROI.items():
        donnees = [d for d in parois.paroi if d.quoi == quoi]
        if not donnees:
            continue
        changees = [c for c in cles if c in changes and changes[c] != getattr(parois, c)]
        absorption = {"mur": "absorption_des_murs", "toit": "absorption_du_toit"}.get(quoi)
        if absorption in changes and changes[absorption] != getattr(parois, absorption) and any(
                d.absorption_exterieure is not None for d in donnees):
            changees.append(absorption)
        if changees:
            conflits.append(f"{', '.join(changees)} changerait la paroi « {quoi} » commune, pas celles que l'étude "
                            f"donne par [[parois.paroi]] ({', '.join(d.nom or d.quoi for d in donnees)}) : donner les "
                            f"parois du scénario dans [[scenario.parois.paroi]]")
    if ("absorption_interieure" in changes and changes["absorption_interieure"] != parois.absorption_interieure
            and any(d.absorption_interieure is not None for d in parois.paroi)):
        conflits.append("absorption_interieure changerait les faces intérieures communes, pas celles des parois qui "
                        "donnent la leur : donner les parois du scénario dans [[scenario.parois.paroi]]")
    return conflits


def _paroi_lue(fiche) -> ParoiDonnee:
    if not isinstance(fiche, dict):
        raise ValueError(f"paroi : {fiche!r} ; une table [[parois.paroi]]")
    inconnues = sorted(set(fiche) - set(CLES_DE_PAROI))
    if inconnues:
        raise ValueError(f"paroi « {fiche.get('nom', fiche.get('quoi', '?'))} » : clés inconnues : {', '.join(inconnues)} ; "
                         f"connues : {', '.join(CLES_DE_PAROI)}")
    return ParoiDonnee(**fiche)


def _u_d_un_isolant(epaisseur_cm: float, inertie: str) -> float:
    masse = MASSE_BETON if inertie == "lourde" else PLAQUE
    return 1.0 / (R_SURFACES + epaisseur_cm / 100.0 / CONDUCTIVITE_ISOLANT + masse["epaisseur"] / masse["k"])


def parois_retenues(periode: str, parois: Parois, zone: Optional[str] = None) -> Dict[str, tuple]:
    """Chaque grandeur des parois avec son origine : {"u_mur": (valeur, "d'où elle vient"), ...}.

    L'étanchéité est rendue sous la clé « n50 » quand elle est donnée, « q4pa » sinon (la perméabilité par défaut).
    """
    defaut = parois_de_la_periode(periode, zone)
    z = zone_de_calcul(zone)
    de_la_periode = f"période {periode}, zone {z}{'' if zone else ' supposée'}, méthode 3CL-DPE 2021 [S]"
    retenu = {}
    for cle, epaisseur in (("u_mur", parois.isolant_des_murs_cm), ("u_toit", parois.isolant_du_toit_cm),
                           ("u_plancher", parois.isolant_du_plancher_cm)):
        commune = parois.paroi_commune(cle[2:])
        if commune is not None:
            retenu[cle] = (round(commune.u_recalcule(), 3), "donné ([[parois.paroi]])" if commune.u is not None else
                           "couches données ([[parois.paroi]]), U recalculé")
        elif getattr(parois, cle) is not None:
            retenu[cle] = (getattr(parois, cle), "donné")
        elif epaisseur is not None:
            inertie = "lourde" if cle == "u_plancher" else parois.inertie
            retenu[cle] = (round(_u_d_un_isolant(epaisseur, inertie), 3),
                           f"{epaisseur:g} cm d'isolant à {CONDUCTIVITE_ISOLANT} W/m.K [S : Th-U Ex]")
        elif cle == "u_mur" and parois.isolation_des_murs == "aucune":
            retenu[cle] = (max(U_MUR_SANS_ISOLANT, defaut[cle]), "mur sans isolant de type inconnu, 3CL [S]")
        else:
            retenu[cle] = (defaut[cle], de_la_periode)
    u_type, g_type = VITRAGES[parois.vitrage] if parois.vitrage else (None, None)
    for cle, du_type in (("u_vitrage", u_type), ("g_vitrage", g_type)):
        if getattr(parois, cle) is not None:
            retenu[cle] = (getattr(parois, cle), "donné")
        elif du_type is not None:
            retenu[cle] = (du_type, f"vitrage {parois.vitrage.replace('_', ' ')}, fenêtre PVC, 3CL [S]")
        else:
            retenu[cle] = (defaut[cle], f"vitrage {VITRAGE_PAR_PERIODE[periode].replace('_', ' ')} supposé pour la "
                                        f"période [H], fenêtre PVC, 3CL [S]")
    if parois.n50 is not None:
        retenu["n50"] = (parois.n50, "donné")
    else:
        retenu["q4pa"] = (defaut["q4pa"], f"période {periode}, appartement ou immeuble, méthode 3CL-DPE 2021 [S]")
    return retenu


# LE POIDS DES HYPOTHÈSES LOURDES, quand l'étude ne les donne pas : de combien le chauffage et les degrés-heures bougent
# si on divise l'hypothèse par 2 puis qu'on la double (l'inertie : lourde puis légère) [D : verification/
# poids_des_hypotheses.py, bureaux de 1975 à 1988 à Bordeaux, remesuré sous PVGIS 5.3 le 19/12/2026 avec le plancher bas
# par défaut de ce jour (Ue de la 3CL contre air_amorti), après le 01/12/2026 et PVGIS 5.2 le 24/11/2026]. Le compte
# rendu les cite pour que le poids d'un défaut se voie, pas seulement sa source. Ceux qui pèsent moins de 15 % (le
# plancher : 8 % au plus) ne sont pas cités.
# Sur un autre usage ou un autre climat, les poids changent ; leur ordre de grandeur reste.
# clé : (en clair, chauffage (÷2, ×2), degrés-heures (÷2, ×2), comment le donner)
POIDS_DES_HYPOTHESES = {
    "etancheite": ("l'étanchéité à l'air", (-0.18, 0.38), (0.12, -0.18), "[parois] n50"),
    "apports": ("les apports intérieurs", (0.34, -0.50), (-0.44, 1.24), "[usage_regle] apports_w_m2"),
    "inertie": ("l'inertie", (0.10, 0.10), (1.40, 1.40), "[parois] inertie (lourde ou legere)"),
    "u_mur": ("le U des murs", (-0.27, 0.46), (0.08, -0.02), "[parois] u_mur ou isolant_des_murs_cm"),
    "u_toit": ("le U du toit", (-0.17, 0.30), (-0.06, 0.16), "[parois] u_toit ou isolant_du_toit_cm"),
}
POIDS_SOURCE = "verification/poids_des_hypotheses.py, bureaux à Bordeaux"

# LE POIDS DE LA GÉOMÉTRIE, sur le même banc et à la même convention [D : verification/poids_des_hypotheses.py, bureaux
# de 1975 à 1988 à Bordeaux, mesuré sous PVGIS 5.3 le 10/12/2026, remesuré le 19/12/2026 avec le plancher bas par
# défaut de ce jour ; les 5 poids ci-dessus y sont redonnés à l'identique].
# Ce n'est pas une hypothèse par défaut d'une étude (le bâtiment se donne) : c'est ce que pèse une erreur sur une valeur
# relevée, que la note de confiance d'un relevé par adresse pondère (rayflect.io.confiance). Une seule chose change à la
# fois, le vitrage gardé en m² hors de sa variante. Le mur mitoyen et la position n'ont qu'une variante.
# clé : (en clair, chauffage (÷2, ×2), degrés-heures (÷2, ×2))
POIDS_DE_LA_GEOMETRIE = {
    "emprise": ("l'emprise, à forme égale", (-0.38, 0.61), (0.06, 0.14)),
    "hauteur_d_etage": ("la hauteur d'étage, à niveaux égaux", (-0.43, 0.90), (0.45, -0.35)),
    "niveaux": ("le nombre de niveaux (1 ou 4 pour 2)", (-0.29, 0.59), (-0.06, 0.15)),
    "part_vitree": ("la part vitrée de chaque façade", (0.08, -0.13), (-0.09, 0.28)),
    "mitoyen": ("la façade est mitoyenne (10 × 6 m) contre aucune", (-0.16,), (0.03,)),
    "position": ("le point déplacé de 111 m vers le nord", (0.00,), (-0.01,)),
}


def hypotheses_lourdes_non_donnees(periode: str, parois: Parois, zone: Optional[str], donnees_parois, usage_regle) -> List[str]:
    """Ce que le compte rendu demande : chaque hypothèse lourde prise par défaut, avec son poids et la façon de la donner."""
    retenu = parois_retenues(periode, parois, zone)
    par_defaut = {
        "etancheite": parois.n50 is None,
        "apports": "apports_w_m2" not in (usage_regle or {}),
        # Des murs donnés par leurs couches portent leur inertie.
        "inertie": "inertie" not in set(donnees_parois or ()) and not (
            parois.paroi_commune("mur") is not None and parois.paroi_commune("mur").couches),
        "u_mur": retenu["u_mur"][1].startswith("période"),
        "u_toit": retenu["u_toit"][1].startswith("période"),
    }
    lignes = []
    for cle, (nom, chauffage, dh, comment) in POIDS_DES_HYPOTHESES.items():
        if not par_defaut[cle]:
            continue
        if cle == "inertie":
            effet = f"légère plutôt que lourde : chauffage {chauffage[0] * 100:+.0f} %, degrés-heures {dh[0] * 100:+.0f} %"
        else:
            effet = (f"divisée par 2 ou doublée : chauffage de {chauffage[0] * 100:+.0f} à {chauffage[1] * 100:+.0f} %, "
                     f"degrés-heures de {dh[0] * 100:+.0f} à {dh[1] * 100:+.0f} %")
        lignes.append(f"hypothèse prise par défaut, faute d'être donnée : {nom}. Elle pèse lourd ({effet} "
                      f"[D : {POIDS_SOURCE}]) : la donner par {comment}")
    return lignes


def debit_de_fuite_m3_s_par_m2(q4pa_m3_h_m2: float) -> float:
    """Le débit des infiltrations par m² de paroi déperditive hors plancher bas, depuis la perméabilité sous 4 Pa.

    3CL §4 : n50 V = Q4Pa / (4/50)^(2/3), et les infiltrations valent e n50 V.
    """
    return COEFFICIENT_DE_PROTECTION_E * q4pa_m3_h_m2 / (4.0 / 50.0) ** EXPOSANT_DE_FUITE / 3600.0


REGLAGES_D_USAGE = ("apports_w_m2", "part_hors_occupation", "air_neuf_m3_h_m2", "heures", "jours_ouvres_seuls",
                    "ferme_l_ete", "chauffage_c", "froid_c", "chauffage_reduit_c", "air_neuf_reduit_m3_h_m2",
                    "air_neuf_avance_h", "air_neuf_maintien_h", "froid_reduit_c", REGLAGE_CHAUFFAGE_VACANCES)
AIR_NEUF_HORS_OCCUPATION = ("air_neuf_reduit_m3_h_m2", "air_neuf_avance_h", "air_neuf_maintien_h")
DONNE = "donné dans l'étude"


def usage_regle(nom: str, reglages: Optional[Dict[str, object]] = None) -> Usage:
    """L'usage de ce nom, avec ce que l'étude en change. Lève ValueError en disant quel réglage est refusé."""
    from dataclasses import replace

    reglages = dict(reglages or {})
    inconnus = sorted(set(reglages) - set(REGLAGES_D_USAGE))
    if inconnus:
        raise ValueError(f"réglages inconnus : {', '.join(inconnus)}. Connus : {', '.join(REGLAGES_D_USAGE)}")
    u, change = USAGES[nom], {}
    for cle in ("apports_w_m2", "air_neuf_m3_h_m2"):
        if cle in reglages:
            valeur = reglages[cle]
            if isinstance(valeur, bool) or not isinstance(valeur, (int, float)) or valeur < 0:
                raise ValueError(f"{cle} : {valeur!r} n'est pas une valeur possible")
            change[cle] = float(valeur)
            change["source_apports" if cle == "apports_w_m2" else "source_air_neuf"] = DONNE
    if "part_hors_occupation" in reglages:
        part = reglages["part_hors_occupation"]
        if isinstance(part, bool) or not isinstance(part, (int, float)) or not 0.0 <= part <= 1.0:
            raise ValueError(f"part_hors_occupation : {part!r} n'est pas une part, de 0 à 1")
        change["part_hors_occupation"] = float(part)
    if "heures" in reglages:
        heures = reglages["heures"]
        if (not isinstance(heures, (list, tuple)) or len(heures) != 2
                or any(isinstance(h, bool) or not isinstance(h, int) for h in heures)
                or not 0 <= heures[0] < heures[1] <= 24):
            raise ValueError(f"heures : {heures!r} n'est pas un début et une fin d'occupation, par exemple [8, 18]")
        change["heures"] = (heures[0], heures[1])
    for cle in ("jours_ouvres_seuls", "ferme_l_ete"):
        if cle in reglages:
            if not isinstance(reglages[cle], bool):
                raise ValueError(f"{cle} : vrai ou faux")
            change[cle] = reglages[cle]
    if REGLAGE_CHAUFFAGE_VACANCES in reglages and not u.suit_les_vacances_scolaires:
        raise ValueError(f"{REGLAGE_CHAUFFAGE_VACANCES} : l'usage {nom} ne suit pas les vacances scolaires (seul "
                         f"l'enseignement les suit)")
    for cle in ("chauffage_c", "froid_c", "chauffage_reduit_c", REGLAGE_CHAUFFAGE_VACANCES):
        if cle in reglages:
            valeur = reglages[cle]
            if isinstance(valeur, bool) or not isinstance(valeur, (int, float)) or not 0.0 <= valeur <= 40.0:
                raise ValueError(f"{cle} : {valeur!r} n'est pas une consigne, de 0 à 40 °C")
    for cle in AIR_NEUF_HORS_OCCUPATION:
        if cle in reglages:
            valeur = reglages[cle]
            if isinstance(valeur, bool) or not isinstance(valeur, (int, float)) or valeur < 0:
                raise ValueError(f"{cle} : {valeur!r} n'est pas une valeur possible")
    plein = change.get("air_neuf_m3_h_m2", u.air_neuf_m3_h_m2)
    if reglages.get("air_neuf_reduit_m3_h_m2", 0.0) > plein:
        raise ValueError(f"air_neuf_reduit_m3_h_m2 ({reglages['air_neuf_reduit_m3_h_m2']:g}) dépasse le débit en "
                         f"occupation ({plein:g} m³/h par m²)")
    chaud = reglages.get("chauffage_c")
    reduit = reglages.get("chauffage_reduit_c")
    tenu = chaud if chaud is not None else CONSIGNES_PAR_USAGE[u.cle_consignes][0]
    if reduit is not None and reduit > tenu:
        raise ValueError(f"chauffage_reduit_c ({reduit:g} °C) dépasse la consigne de chauffage ({tenu:g} °C)")
    en_vacances = reglages.get(REGLAGE_CHAUFFAGE_VACANCES)
    if en_vacances is not None and en_vacances > tenu:
        raise ValueError(f"{REGLAGE_CHAUFFAGE_VACANCES} ({en_vacances:g} °C) dépasse la consigne de chauffage "
                         f"({tenu:g} °C)")
    if "froid_reduit_c" in reglages:
        froid_reduit_retenu(nom, reglages)          # refuse une valeur impossible
    return replace(u, **change)


def froid_reduit_retenu(usage: str, reglages: Optional[Dict[str, object]] = None) -> Tuple[Optional[float], str]:
    """La consigne de froid hors occupation (`froid_reduit_c`) et son origine ; None sans la clé : la consigne de froid
    est alors tenue à toute heure, le comportement d'avant cette clé. Lève ValueError.

    Un nombre, de la consigne de froid à FROID_HORS_D_ATTEINTE_C (aucun froid hors occupation), ou REPERE_RE2020 :
    celle de la RE2020 pour l'usage (CONSIGNES_DE_LA_RE2020)."""
    reglages = reglages or {}
    if "froid_reduit_c" not in reglages:
        return None, ""
    valeur = reglages["froid_reduit_c"]
    if valeur == REPERE_RE2020:
        if usage not in CONSIGNES_DE_LA_RE2020:
            raise ValueError(f"froid_reduit_c = \"{REPERE_RE2020}\" : la RE2020 n'est pas lue pour l'usage {usage}")
        valeur, origine = froid_reduit_de_la_re2020(usage)
    elif isinstance(valeur, bool) or not isinstance(valeur, (int, float)):
        raise ValueError(f"froid_reduit_c : {valeur!r} n'est ni une consigne en °C ni « {REPERE_RE2020} »")
    else:
        origine = DONNE
    froid = reglages.get("froid_c", CONSIGNES_PAR_USAGE[USAGES[usage].cle_consignes][1])
    if not froid <= valeur <= FROID_HORS_D_ATTEINTE_C:
        raise ValueError(f"froid_reduit_c ({valeur:g} °C) : de la consigne de froid ({froid:g} °C) à "
                         f"{FROID_HORS_D_ATTEINTE_C:g} °C (aucun froid hors occupation)")
    return float(valeur), origine


def consignes_en_vacances(usage: Usage, reglages: Optional[Dict[str, object]] = None) -> Optional[Tuple[float, float, str]]:
    """(chauffage, froid, origine) pendant les vacances scolaires, ou None si l'usage n'en a pas de posées."""
    if not usage.vacances:
        return None
    reglages = reglages or {}
    valeurs, page = CONSIGNES_DE_LA_RE2020[usage.nom]
    froid = max(valeurs[5], float(reglages.get("froid_c", CONSIGNES_PAR_USAGE[usage.cle_consignes][1])))
    if REGLAGE_CHAUFFAGE_VACANCES in reglages:
        return float(reglages[REGLAGE_CHAUFFAGE_VACANCES]), froid, (
            f"chauffage {DONNE} ({REGLAGE_CHAUFFAGE_VACANCES}) ; froid : [S] RE2020, Th-BCE, p. {page}, réduit long")
    return valeurs[2], froid, (f"[S] RE2020, Th-BCE, tableau des scénarios, p. {page} : réduit long (inoccupation de "
                               f"plus de 48 h), que le classeur des scénarios pose en vacances")


def consignes_retenues(usage: Usage, reglages: Optional[Dict[str, object]] = None) -> tuple:
    """(chauffage, froid, réduit ou None, origine)."""
    reglages = reglages or {}
    chaud, froid, source = CONSIGNES_PAR_USAGE[usage.cle_consignes]
    donnees = [c for c in ("chauffage_c", "froid_c", "chauffage_reduit_c") if c in reglages]
    return (float(reglages.get("chauffage_c", chaud)), float(reglages.get("froid_c", froid)),
            float(reglages["chauffage_reduit_c"]) if "chauffage_reduit_c" in reglages else None,
            source + (f" ; {DONNE} : {', '.join(donnees)}" if donnees else ""))


@dataclass(frozen=True)
class Hypotheses:
    usage: str = "bureau"
    periode: str = "1975_1988"
    fenetres_ouvrables: bool = True
    aeration_nocturne: bool = False     # fenêtres laissées ouvertes la nuit quand la règle le permet
    climatisation: bool = False         # refroidi à la consigne de l'usage ; sinon la température monte librement
    parois: Parois = field(default_factory=Parois)
    reglages_d_usage: tuple = ()        # ce que l'étude change à l'usage : des paires (réglage, valeur)
    zone: Optional[str] = None          # la zone climatique du lieu (H1a...H3), pour les parois par défaut
    feries: tuple = ()                  # les jours fériés fermés, en (mois, jour) : voir rayflect.horloge
    emetteur: Optional[str] = None      # l'émetteur de chauffage (rayflect.emetteur) ; None : celui de l'usage
    part_rayonnante: Optional[float] = None     # sa part rayonnante, si l'étude la donne
    jours_ouvres_avant_mars: tuple = ()     # une année bissextile : voir Usage et rayflect.horloge
    # Les vacances scolaires de la zone du lieu, en ((mois, jour), (mois, jour)) : voir Usage et rayflect.horloge ; un
    # usage qui ne les suit pas n'en tient pas compte.
    vacances: tuple = ()

    def l_usage(self) -> Usage:
        from dataclasses import replace

        reglages = dict(self.reglages_d_usage)
        u = usage_regle(self.usage, reglages)
        vacances = tuple(self.vacances) if u.suit_les_vacances_scolaires else ()
        # Les grandes vacances de la zone remplacent l'été fermé [H] du 7 juillet au 31 août, sauf si l'étude le donne.
        ete = u.ferme_l_ete if (not vacances or "ferme_l_ete" in reglages) else False
        return replace(u, feries=tuple(self.feries), jours_ouvres_avant_mars=tuple(self.jours_ouvres_avant_mars),
                       vacances=vacances, ferme_l_ete=ete)

    def les_consignes_en_vacances(self) -> Optional[Tuple[float, float, str]]:
        return consignes_en_vacances(self.l_usage(), dict(self.reglages_d_usage))

    def l_emetteur(self) -> "emetteurs.Emetteur":
        """L'émetteur de chauffage : celui que l'étude donne, sinon l'émetteur type de l'usage. Lève ValueError."""
        return emetteurs.retenu(self.usage, self.climatisation, self.emetteur, self.part_rayonnante)

    def les_consignes(self) -> tuple:
        return consignes_retenues(self.l_usage(), dict(self.reglages_d_usage))

    def le_froid_hors_occupation(self) -> Tuple[Optional[float], str]:
        """(consigne de froid hors occupation, origine) ; (None, "") : la consigne de froid est tenue à toute heure."""
        return froid_reduit_retenu(self.usage, dict(self.reglages_d_usage))

    def _dire_le_froid(self, froid: float) -> Tuple[str, List[str]]:
        """Ce que la ligne des consignes dit de la climatisation, et la ligne « à savoir » qui la suit, s'il en faut."""
        if not self.climatisation:
            return "", []
        reduit, origine = self.le_froid_hors_occupation()
        u = self.l_usage()
        toujours = (u.heures == (0, 24) and not u.jours_ouvres_seuls and not u.ferme_l_ete)
        if reduit is None and toujours:
            return f", climatisation à {froid} °C, à toute heure [H]", [
                f"à savoir : la climatisation tient {froid:g} °C à toute heure ; l'usage {u.nom} est occupé à toute "
                f"heure dans Rayflect : la clé [usage_regle] froid_reduit_c n'y changerait rien"]
        if reduit is None:
            repere, page = CONSIGNES_DE_LA_RE2020.get(self.usage, ((None,) * 6, None))
            regle = (f" ({repere[4]:g} °C hors occupation, Th-BCE 2020 p. {page})" if page is not None else "")
            return f", climatisation à {froid} °C, à toute heure [H]", [
                f"à savoir : la climatisation tient {froid:g} °C à toute heure, nuit et week-end compris ; le calcul "
                f"réglementaire ne climatise qu'en occupation{regle} ; voir la clé [usage_regle] froid_reduit_c "
                f"(\"{REPERE_RE2020}\" pour la valeur de la RE2020)"]
        hors = ("aucun froid hors occupation" if reduit >= FROID_HORS_D_ATTEINTE_C
                else f"{reduit:g} °C hors occupation")
        return (f", climatisation à {froid} °C en occupation seule, {hors} ({origine}), aux heures des occupants"
                + (" ; l'usage est occupé à toute heure : sans effet" if toujours else ""), [])

    def l_air_neuf(self) -> tuple:
        """(débit réduit hors occupation, heures d'avance, heures de maintien), en m³/h par m² et en heures."""
        reglages = dict(self.reglages_d_usage)
        return (float(reglages.get("air_neuf_reduit_m3_h_m2", 0.0)), float(reglages.get("air_neuf_avance_h", 0.0)),
                float(reglages.get("air_neuf_maintien_h", 0.0)))

    def _air_neuf_hors_occupation(self) -> str:
        reduit, avance, maintien = self.l_air_neuf()
        if not (reduit or avance or maintien):
            return " ; coupé hors occupation"
        autour = (f", mis en marche {avance:g} h avant l'occupation et maintenu {maintien:g} h après"
                  if avance or maintien else "")
        return f" ; {reduit:.2f} m³/h par m² le reste du temps{autour} ({DONNE})"

    def justification(self) -> List[str]:
        u, p = self.l_usage(), parois_retenues(self.periode, self.parois, self.zone)
        chaud, froid, reduit, source = self.les_consignes()
        du_froid, a_savoir = self._dire_le_froid(froid)
        place = self.parois.isolation_des_murs or "exterieure"
        commune = self.parois.paroi_commune("mur")
        if commune is not None and commune.couches:
            masse = "murs donnés par leurs couches ([[parois.paroi]]) : leur inertie est celle de leurs couches"
        elif self.parois.inertie == "legere":
            masse = "parois légères : ossature, plaque de plâtre côté intérieur, plancher lourd [H]"
        elif place == "interieure":
            masse = "murs lourds isolés par l'intérieur : la masse du mur est cachée derrière l'isolant [H]"
        elif place == "aucune":
            masse = "murs lourds sans isolant, 15 cm de béton [H]"
        else:
            masse = ("murs lourds, 15 cm de béton côté intérieur, isolant à l'extérieur"
                     + (" [H]" if self.parois.isolation_des_murs else " [H] ; place de l'isolant non donnée"))
        lignes = [
            f"usage {u.nom} : occupé de {u.heures[0]} h à {u.heures[1]} h"
            f"{(', du lundi au samedi' if u.samedi_ouvre else ', jours ouvrés') if u.jours_ouvres_seuls else ', tous les jours'}"
            + (f" [S] RE2020 (p. {HEURES_DE_LA_RE2020[u.nom][1]})"
               if HEURES_DE_LA_RE2020.get(u.nom, (None,))[0] == u.heures else " [H]")
            + (", fermé du 7 juillet au 31 août [H : la RE2020 compte 50 % de présence en juillet et août]"
               if u.ferme_l_ete else ""),
            f"apports internes {u.apports_w_m2:.1f} W/m² en occupation : {u.source_apports}",
            f"air neuf {u.air_neuf_m3_h_m2:.2f} m³/h par m² en occupation : {u.source_air_neuf}"
            + self._air_neuf_hors_occupation(),
            f"chauffage à {chaud} °C" + (f", réduit à {reduit:g} °C hors occupation" if reduit is not None else "")
            + du_froid + f" : {source}" + ("" if self.climatisation else " ; pas de climatisation"),
        ] + a_savoir
        en_vacances = self.les_consignes_en_vacances()
        if en_vacances is not None:
            ch_v, fr_v, origine_v = en_vacances
            lignes.append(f"vacances scolaires : {len(u.vacances)} périodes fermées (dites avec l'heure des horaires), "
                          f"sans occupant ni air neuf, les apports à leur part hors occupation ; chauffage à {ch_v:g} °C"
                          + (f", climatisation à {fr_v:g} °C" if self.climatisation else "") + f" : {origine_v}")
        lignes.append(self.l_emetteur().en_clair())
        noms = {"u_mur": "mur", "u_toit": "toit", "u_plancher": "plancher", "u_vitrage": "vitrage"}
        lignes += [f"{nom} : U = {p[cle][0]:g} W/m².K, {p[cle][1]}" for cle, nom in noms.items()]
        lignes += [d.en_clair() for d in self.parois.paroi]
        if self.parois.absorption_interieure is not None:
            lignes.append(f"absorption solaire des faces intérieures des parois opaques : "
                          f"{self.parois.absorption_interieure:g}, donnée")
        for nom, valeur in (("murs", self.parois.absorption_des_murs), ("toit", self.parois.absorption_du_toit)):
            lignes.append(f"absorption solaire des {nom} : {valeur:g}, donnée" if nom == "murs" and valeur is not None
                          else f"absorption solaire du {nom} : {valeur:g}, donnée" if valeur is not None
                          else f"absorption solaire {'des murs' if nom == 'murs' else 'du toit'} : "
                               f"{ABSORPTION_PAR_DEFAUT:g}, teinte moyenne [H]")
        lignes.append(f"facteur solaire de la fenêtre {p['g_vitrage'][0]:g}, {p['g_vitrage'][1]}")
        if "n50" in p:
            lignes.append(f"étanchéité à l'air n50 = {p['n50'][0]:g} vol/h, {p['n50'][1]} ; infiltrations "
                          f"{COEFFICIENT_DE_PROTECTION_E:g} × n50, 3CL [S]")
        else:
            lignes.append(f"perméabilité à l'air {p['q4pa'][0]:g} m³/h par m² de parois sous 4 Pa, {p['q4pa'][1]} ; "
                          f"infiltrations {debit_de_fuite_m3_s_par_m2(p['q4pa'][0]) * 3600:.2f} m³/h par m² de "
                          f"parois exposées")
        lignes.append(masse)
        if self.fenetres_ouvrables:
            quand = "jour et nuit" if self.aeration_nocturne else "en occupation"
            lignes.append(
                f"fenêtres ouvertes {quand} au-dessus de {OUVERTURE_T_INTERIEURE_MIN_C:g} °C dedans, s'il fait au "
                f"moins {OUVERTURE_T_EXTERIEURE_MIN_C:g} °C dehors et pas plus de {-OUVERTURE_ECART_MIN_K:g} °C de plus "
                f"que dedans (RE2020 [S]) ; {100 * u.part_ouvrante:.0f} % de l'aire des baies s'ouvre, "
                f"{u.source_ouvrante} ; débit du tirage et du vent sur une seule façade (rayflect.aeration)")
        else:
            lignes.append("fenêtres jamais ouvertes")
        return lignes


_JOURS_DE_HONEYBEE = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def _occupation(u: Usage, plein: float, vide: float, nom: str, au_jour_de_base: float = 0.0,
                limite=limites.fractional, en_vacances: Optional[float] = None) -> ScheduleRuleset:
    """Un planning : `plein` aux heures d'occupation, `vide` le reste du temps.

    `au_jour_de_base` : sa valeur le jour où se dimensionne le chauffage (voir rayflect.puissance).
    Un usage aux jours ouvrés ferme ses jours fériés (`u.feries`) : une règle par jour, en tête, la plus forte. Une
    année bissextile, il ouvre du 1er janvier au 28 février les jours `u.jours_ouvres_avant_mars` d'EnergyPlus, qui y a
    1 jour d'avance sur l'année réelle (rayflect.horloge), et ferme les autres. Ses vacances (`u.vacances`) sont
    fermées à toute heure, à la valeur `en_vacances` (par défaut `vide`) : une règle par période, après les fériés.
    """
    ouvre = ScheduleDay.from_values_at_timestep(
        f"{nom}_ouvre", [plein if u.heures[0] <= h < u.heures[1] else vide for h in range(24)])
    ferme = ScheduleDay(f"{nom}_ferme", [vide])
    regles = []
    for mois, jour in (u.feries if u.jours_ouvres_seuls else ()):
        ferie = ScheduleRule(ferme, start_date=Date(mois, jour), end_date=Date(mois, jour))
        ferie.apply_all = True
        regles.append(ferie)
    if u.vacances:
        en_conge = ferme if en_vacances is None or en_vacances == vide else ScheduleDay(f"{nom}_vacances",
                                                                                       [en_vacances])
        for (m1, j1), (m2, j2) in u.vacances:
            conge = ScheduleRule(en_conge, start_date=Date(m1, j1), end_date=Date(m2, j2))
            conge.apply_all = True
            regles.append(conge)
    ouvres_par_semaine = 6 if u.samedi_ouvre else 5
    if u.jours_ouvres_seuls and u.jours_ouvres_avant_mars:
        avant_mars = ScheduleRule(ouvre, start_date=Date(1, 1), end_date=Date(2, 28))
        avance = u.jours_ouvres_avant_mars[0] % 7          # le lundi réel, en jour d'EnergyPlus
        for j in sorted(set(u.jours_ouvres_avant_mars) | {(k + avance) % 7 for k in range(ouvres_par_semaine)}):
            avant_mars.apply_day_by_name(_JOURS_DE_HONEYBEE[j])
        hors = ScheduleRule(ferme, start_date=Date(1, 1), end_date=Date(2, 28))
        hors.apply_all = True
        regles += [avant_mars, hors]
    if u.ferme_l_ete:
        ete = ScheduleRule(ferme, start_date=Date(7, 7), end_date=Date(8, 31))
        ete.apply_all = True
        regles.append(ete)
    semaine = ScheduleRule(ouvre)
    if u.jours_ouvres_seuls:
        semaine.apply_weekday = True
        semaine.apply_saturday = u.samedi_ouvre
    else:
        semaine.apply_all = True
    regles.append(semaine)
    return ScheduleRuleset(nom, ferme, regles, limite, winter_designday_schedule=ScheduleDay(
        f"{nom}_au_jour_de_base", [au_jour_de_base]))


def en_vacances(u: Usage, jour) -> bool:
    """Le jour (une date, ou ce qui a un mois et un jour) tombe-t-il dans les vacances posées sur l'usage ?"""
    cle = (jour.month, jour.day)
    return any(debut <= cle <= fin for debut, fin in u.vacances)


def heures_occupees(u: Usage, premier_jour_lundi_0: int = 6, horloge=None) -> List[bool]:
    """Les 8 760 heures de l'année, vraies en occupation. L'année de calcul de Honeybee commence un dimanche.

    Avec une horloge (rayflect.horloge) : les heures que le calcul joue, heure d'été et jours fériés compris."""
    if horloge is not None:
        from rayflect import horloge as horloges

        return horloges.occupees(u, horloge)
    masque = []
    for heure in range(8760):
        jour = heure // 24
        semaine = (jour + premier_jour_lundi_0) % 7
        ouvre = (not u.jours_ouvres_seuls) or semaine < (6 if u.samedi_ouvre else 5)
        if u.ferme_l_ete and 187 <= jour <= 242:            # du 7 juillet au 31 août, année de 365 jours
            ouvre = False
        if u.vacances and en_vacances(u, Date.from_doy(jour + 1)):
            ouvre = False
        masque.append(ouvre and u.heures[0] <= heure % 24 < u.heures[1])
    return masque


ABSORPTION_PAR_DEFAUT = 0.7         # [H] celle que Honeybee donne à un matériau : une teinte moyenne


def _teinter(paroi: OpaqueConstruction, absorption: Optional[float]) -> OpaqueConstruction:
    """La paroi avec sa face extérieure à l'absorption donnée ; sans valeur, elle garde celle par défaut."""
    if absorption is not None:
        paroi.materials[0].solar_absorptance = absorption
        paroi.materials[0].visible_absorptance = absorption
    return paroi


def _teinter_dedans(paroi: OpaqueConstruction, absorption: Optional[float]) -> OpaqueConstruction:
    """La paroi avec sa face intérieure à l'absorption donnée ; sans valeur, elle garde celle par défaut."""
    if absorption is not None:
        paroi.materials[-1].solar_absorptance = absorption
        paroi.materials[-1].visible_absorptance = absorption
    return paroi


def _paroi(nom: str, u_cible: float, place: str = "exterieure", inertie: str = "lourde") -> OpaqueConstruction:
    """Une paroi de U donné. Les couches vont du dehors vers le dedans : leur ordre fait l'inertie utile."""
    beton = EnergyMaterial(f"beton_{nom}", MASSE_BETON["epaisseur"], MASSE_BETON["k"], MASSE_BETON["rho"],
                           MASSE_BETON["cp"])
    plaque = EnergyMaterial(f"plaque_{nom}", PLAQUE["epaisseur"], PLAQUE["k"], PLAQUE["rho"], PLAQUE["cp"])
    if inertie == "legere":
        r_isolant = max(0.01, 1.0 / u_cible - R_SURFACES - PLAQUE["epaisseur"] / PLAQUE["k"])
        return OpaqueConstruction(nom, [EnergyMaterialNoMass(f"isolant_{nom}", r_isolant), plaque])
    r_masse = MASSE_BETON["epaisseur"] / MASSE_BETON["k"]
    if place == "interieure":
        r_isolant = max(0.01, 1.0 / u_cible - R_SURFACES - r_masse - PLAQUE["epaisseur"] / PLAQUE["k"])
        return OpaqueConstruction(nom, [beton, EnergyMaterialNoMass(f"isolant_{nom}", r_isolant), plaque])
    r_isolant = max(0.01, 1.0 / u_cible - R_SURFACES - r_masse)
    return OpaqueConstruction(nom, [EnergyMaterialNoMass(f"isolant_{nom}", r_isolant), beton])


# LE PLANCHER ENTRE 2 NIVEAUX PAR DÉFAUT : une dalle de béton armé de 20 cm, sans isolant, chape ni faux plafond.
#   - Le type : le plancher intermédiaire courant des règles françaises, « plancher béton 15 cm ou plus avec ou sans
#     dalle de béton », sans isolant en sous-face, LOURD [S : règles Th-bât 2020, version consolidée du 29/04/2026,
#     fascicule Inertie, tableau 96, p. 352] ; la 3CL le compte lourd au-delà de 15 cm de béton plein [S : 3CL-DPE
#     2021, annexe 1 de l'arrêté du 31/03/2021, §7.1 et §7.2, p. 51].
#   - Le matériau : béton plein armé à moins de 1 % d'acier, λ = 2 W/m.K [S : Th-bât 2026, fascicule Matériaux,
#     §2.2.2, note 1, p. 36] ; Cp = 1 000 J/kg.K, celle de tous les bétons pleins du tableau (p. 35) [S] ; ρ = 2 400
#     kg/m³ [H : dans la classe 2 300 < ρ ≤ 2 600 du béton plein de λ 2,00, p. 35 ; Th-bât ne donne pas la masse d'un
#     béton armé à moins de 1 % d'acier]. La norme NF EN ISO 10456, dont Th-bât reprend la démarche, n'a pas été lue.
#   - L'épaisseur, 20 cm : [H]. Aucune des conventions lues (3CL, Th-bât, ISO 6946) ne fixe l'épaisseur d'un plancher
#     intermédiaire par défaut ; 20 cm est dans la classe « 15 cm ou plus » du tableau 96 et c'est l'élément porteur
#     en béton armé des exemples de calcul de Th-bât (fascicule Parois opaques, toitures-terrasses, §4.3.2.3.2,
#     p. 273), un exemple et non une convention.
# La même couche lue des 2 côtés, pour que les 2 faces de la paroi aient la même construction, comme EnergyPlus
# l'attend. U 3,33 W/m².K avec Rsi 0,10 des 2 côtés (3,11 avec l'ancien béton non armé, λ 1,65) : un plancher de
# logement sur chape flottante et isolant phonique, ou celui d'une maison sur plancher chauffant, en passe beaucoup
# moins (0,41 au plafond des maisons jumelles) ; le donner alors par [[parois.paroi]].
BETON_ARME = dict(k=2.0, rho=2400.0, cp=1000.0)
PLANCHER_INTERMEDIAIRE = dict(epaisseur=0.20, **BETON_ARME)


def ne_pas_chauffer(piece) -> None:
    """Une zone que rien ne chauffe ni ne refroidit, sans occupant ni air neuf : un atelier, un stockage.

    Elle garde ses parois, ses fuites et ses fenêtres ; sa température suit ce que lui donnent le dehors et les
    niveaux voisins. [H] aucun apport interne : à donner s'il y a des machines.
    """
    energie = piece.properties.energy
    energie.hvac = None
    energie.setpoint = None
    energie.ventilation = None
    energie.electric_equipment = None
    energie.people = None


def _secteur(azimut_deg: float) -> str:
    return SECTEURS_DES_MURS[int(((azimut_deg + 22.5) % 360.0) // 45.0)]


def _paroi_de_la_face(face, piece, quoi: str, donnees, rangs: Optional[Dict[str, int]]):
    """La construction de la paroi donnée la plus précise qui vise cette face, ou None. Lève ValueError si 2 parois
    aussi précises la visent, ou si une paroi vise un niveau sans que le rang des niveaux soit connu."""
    candidats = []
    for paroi, construction in donnees:
        if paroi.quoi != quoi:
            continue
        if paroi.orientations is not None and _secteur(face.azimuth) not in paroi.orientations:
            continue
        if paroi.niveau is not None:
            if rangs is None:
                raise ValueError(f"paroi « {paroi.nom or paroi.quoi} » : un niveau, sans le rang des niveaux du modèle")
            if rangs.get(piece.identifier) != paroi.niveau:
                continue
        candidats.append(((paroi.orientations is not None) + (paroi.niveau is not None), paroi, construction))
    if not candidats:
        return None
    precision = max(c[0] for c in candidats)
    meilleurs = [c for c in candidats if c[0] == precision]
    if len(meilleurs) > 1:
        raise ValueError(f"la face {face.identifier} est visée par 2 parois aussi précises ("
                         f"{', '.join(c[1].nom or c[1].quoi for c in meilleurs)}) : en donner une qui dise l'orientation "
                         f"et le niveau")
    return meilleurs[0][2]


def u_des_faces(modele, periode: str, parois: "Parois", zone: Optional[str],
                rangs: Optional[Dict[str, int]] = None) -> Dict[str, Tuple[str, float]]:
    """{face : (mur, toit ou plancher, U)} des faces en contact avec l'extérieur, le sol ou un local : le U de la paroi
    donnée qui la vise ([[parois.paroi]]), sinon celui de la paroi commune. Pour mesurer l'isolant ajouté par paroi."""
    from honeybee.boundarycondition import Ground, Outdoors
    from honeybee_energy.boundarycondition import OtherSideTemperature

    p = parois_retenues(periode, parois, zone)
    donnees = [(d, d.u_recalcule()) for d in parois.paroi if not d.commune]
    rendu = {}
    for piece in modele.rooms:
        for face in piece.faces:
            if not isinstance(face.boundary_condition, (Outdoors, Ground, OtherSideTemperature)):
                continue
            quoi = {"Wall": "mur", "RoofCeiling": "toit"}.get(type(face.type).__name__, "plancher")
            propre = _paroi_de_la_face(face, piece, quoi, donnees, rangs) if donnees else None
            rendu[face.identifier] = (quoi, propre if propre is not None else p[f"u_{quoi}"][0])
    return rendu


def _vitrage_de_la_baie(baie, commun: WindowConstruction, p: dict, propres: dict) -> WindowConstruction:
    """Le vitrage d'une baie : le sien quand elle est donnée avec (u_vitrage, g_vitrage, [[batiment.baie]]), l'autre
    valeur reprise de l'étude ; sinon le vitrage commun."""
    donnees = baie.user_data or {}
    u, g = donnees.get("u_vitrage"), donnees.get("g_vitrage")
    if u is None and g is None:
        return commun
    u = p["u_vitrage"] if u is None else u
    g = p["g_vitrage"] if g is None else g
    cle = (round(u, 4), round(g, 4))
    if cle not in propres:
        nom = f"vitrage_u{int(round(u * 1000))}_g{int(round(g * 1000))}"
        propres[cle] = WindowConstruction(nom, [EnergyWindowMaterialSimpleGlazSys(f"verre_{nom[8:]}", u, g)])
    return propres[cle]


def _planchers_intermediaires(choix: "Parois", defaut: OpaqueConstruction) -> Dict[Optional[int], tuple]:
    """{rang du niveau du dessus, ou None pour tous : (vu d'en haut, vu d'en bas)} : les planchers entre niveaux
    donnés ([[parois.paroi]] quoi = "plancher_intermediaire"), et la dalle par défaut sous la clé None."""
    rendu = {None: (defaut, defaut)}
    for k, d in enumerate(p for p in choix.paroi if p.quoi == "plancher_intermediaire"):
        nom = f"plancher_intermediaire_{k}"
        dedans = d.absorption_interieure if d.absorption_interieure is not None else choix.absorption_interieure
        dessous = d.absorption_exterieure if d.absorption_exterieure is not None else dedans
        if d.couches:
            haut = construction_par_couches(nom, d.couches, dessous, dedans)
        else:
            # Les couches génériques (béton sous un isolant) au U donné, ses Rsi des 2 côtés et non Rsi + Rse.
            u_generique = 1.0 / (1.0 / d.u - d.rsi - d.rse + R_SURFACES)
            haut = _teinter_dedans(_teinter(_paroi(nom, u_generique, "exterieure", "lourde"), dessous), dedans)
        bas = OpaqueConstruction(f"{nom}_vu_d_en_bas", list(reversed(haut.materials)))
        rendu[d.niveau] = (haut, bas)
    return rendu


def _plancher_vu(intermediaires: Dict[Optional[int], tuple], dessus: int, d_en_haut: bool, rangs_connus: bool):
    if any(k is not None for k in intermediaires) and not rangs_connus:
        raise ValueError("plancher_intermediaire donné par niveau, sans le rang des niveaux du modèle")
    paire = intermediaires.get(dessus, intermediaires[None])
    return paire[0] if d_en_haut else paire[1]


def u_du_plancher_intermediaire() -> float:
    """Le U de la dalle par défaut entre 2 niveaux, Rsi de 0,10 m².K/W des 2 côtés : 3,33 W/m².K."""
    rsi = RSI_PAR_QUOI["plancher_intermediaire"]
    return 1.0 / (2 * rsi + PLANCHER_INTERMEDIAIRE["epaisseur"] / PLANCHER_INTERMEDIAIRE["k"])


def dire_les_planchers_intermediaires(modele, parois: "Parois") -> List[str]:
    """La ligne du compte rendu : l'aire des planchers entre 2 niveaux et ce qu'ils sont ; rien sans plancher partagé.
    Les planchers donnés ([[parois.paroi]] quoi = "plancher_intermediaire") sont dits avec les autres parois données."""
    aire = sum(f.area for f in modele.faces if f.type.name == "Floor" and f.boundary_condition.name == "Surface")
    if aire <= 0.0:
        return []
    donnes = [p for p in parois.paroi if p.quoi == "plancher_intermediaire"]
    e = PLANCHER_INTERMEDIAIRE
    defaut = (f"dalle de béton armé de {e['epaisseur'] * 100:.0f} cm [H] (λ {e['k']:g} W/m.K et {e['cp']:g} J/kg.K "
              f"[S : Th-bât, Matériaux], {e['rho']:g} kg/m³ [H] ; plancher lourd [S : Th-bât, Inertie, tableau 96]), "
              f"U {u_du_plancher_intermediaire():.2f} W/m².K avec Rsi 0,10 m².K/W de chaque côté "
              f"[S : NF EN ISO 6946, flux montant]").replace(".", ",").replace(",K", ".K")
    if any(p.commune for p in donnes):
        quoi = "celui donné par [[parois.paroi]]"
    elif donnes:
        quoi = f"ceux donnés par [[parois.paroi]] aux niveaux qu'ils visent, ailleurs une {defaut}"
    else:
        quoi = f"une {defaut}"
    return [f"plancher entre niveaux : {aire:.0f} m², la chaleur le traverse d'un niveau à l'autre ; {quoi}"]


def appliquer(modele, hypotheses: Hypotheses, rangs: Optional[Dict[str, int]] = None) -> None:
    """Pose l'usage, l'aération, le chauffage et les parois sur toutes les pièces du modèle. `rangs` : le rang du
    niveau de chaque pièce, pour les parois données par niveau ([[parois.paroi]] niveau)."""
    u = hypotheses.l_usage()
    p = {cle: valeur for cle, (valeur, _origine) in
         parois_retenues(hypotheses.periode, hypotheses.parois, hypotheses.zone).items()}
    chaud, froid, reduit, _source = hypotheses.les_consignes()
    froid_reduit = hypotheses.le_froid_hors_occupation()[0] if hypotheses.climatisation else None
    choix = hypotheses.parois
    place = "exterieure" if choix.isolation_des_murs in (None, "aucune") else choix.isolation_des_murs
    dehors_commun = {"mur": choix.absorption_des_murs, "toit": choix.absorption_du_toit, "plancher": None}

    def construire(quoi: str, nom: str, donnee: Optional[ParoiDonnee] = None) -> OpaqueConstruction:
        """Une paroi : par ses couches données, sinon par un U (le sien, sinon celui de la paroi commune) posé sur
        les couches génériques de Rayflect. Les absorptions : les siennes, sinon les communes."""
        dehors = dehors_commun[quoi]
        dedans = choix.absorption_interieure
        if donnee is not None:
            dehors = donnee.absorption_exterieure if donnee.absorption_exterieure is not None else dehors
            dedans = donnee.absorption_interieure if donnee.absorption_interieure is not None else dedans
            if donnee.couches:
                return construction_par_couches(nom, donnee.couches, dehors, dedans)
        u_cible = donnee.u if donnee is not None and donnee.u is not None else p[f"u_{quoi}"]
        base = _paroi(nom, u_cible, place if quoi == "mur" else "exterieure",
                      "lourde" if quoi == "plancher" else choix.inertie)
        return _teinter_dedans(_teinter(base, dehors), dedans)

    mur = construire("mur", "mur", choix.paroi_commune("mur"))
    toit = construire("toit", "toit", choix.paroi_commune("toit"))
    plancher = construire("plancher", "plancher", choix.paroi_commune("plancher"))
    donnees = [(d, construire(d.quoi, f"{d.quoi}_{k}", d)) for k, d in enumerate(choix.paroi)
               if not d.commune and d.quoi != "plancher_intermediaire"]
    plaque = EnergyMaterial("plaque_de_platre", 0.013, 0.25, 850.0, 1000.0)             # [H] cloison légère
    cloison = _teinter_dedans(OpaqueConstruction("cloison", [plaque, EnergyMaterialNoMass("vide_de_cloison", 0.5),
                                                             plaque]), choix.absorption_interieure)
    entre_niveaux = _teinter_dedans(OpaqueConstruction("plancher_intermediaire", [EnergyMaterial(
        "dalle_intermediaire", PLANCHER_INTERMEDIAIRE["epaisseur"], PLANCHER_INTERMEDIAIRE["k"],
        PLANCHER_INTERMEDIAIRE["rho"], PLANCHER_INTERMEDIAIRE["cp"])]), choix.absorption_interieure)
    intermediaires = _planchers_intermediaires(choix, entre_niveaux)
    vitrage = WindowConstruction("vitrage", [EnergyWindowMaterialSimpleGlazSys("verre", p["u_vitrage"], p["g_vitrage"])])
    propres: dict = {}                  # les vitrages propres des baies données ([[batiment.baie]])
    # Au jour de base du chauffage : l'air neuf à plein débit, aucun apport interne.
    presence = _occupation(u, 1.0, 0.0, "presence", au_jour_de_base=1.0)
    apports = _occupation(u, 1.0, u.part_hors_occupation, "apports", au_jour_de_base=0.0)
    toujours = ScheduleRuleset.from_constant_value("toujours", 1.0, limites.fractional)
    # L'air neuf suit l'occupation, sauf si l'étude dit qu'il démarre avant, s'arrête après, ou ne se coupe pas.
    reduit_d_air, avance, maintien = hypotheses.l_air_neuf()
    air_neuf = presence
    if reduit_d_air or avance or maintien:
        from dataclasses import replace
        en_marche = replace(u, heures=(max(0, int(round(u.heures[0] - avance))),
                                       min(24, int(round(u.heures[1] + maintien)))))
        part = reduit_d_air / u.air_neuf_m3_h_m2 if u.air_neuf_m3_h_m2 > 0 else 0.0
        air_neuf = _occupation(en_marche, 1.0, part, "air_neuf_en_marche", au_jour_de_base=1.0)
    # LES FUITES D'AIR passent par les parois exposées (murs et toit ; ni le plancher sur le sol, ni un mur
    # mitoyen). Par défaut, la perméabilité est donnée par m² de ces parois (3CL) : chaque zone reçoit les fuites
    # de ses propres parois. Un n50 donné vaut pour le bâtiment entier : il est réparti sur ses parois exposées.
    # Une zone sans paroi exposée n'en reçoit pas, sans que le total du bâtiment change.
    dehors = sum(piece.exposed_area for piece in modele.rooms)
    if "n50" in p:
        volume = sum(piece.volume for piece in modele.rooms)
        par_m2 = COEFFICIENT_DE_PROTECTION_E * p["n50"] * volume / 3600.0 / dehors if dehors > 0 else 0.0
    else:
        par_m2 = debit_de_fuite_m3_s_par_m2(p["q4pa"])
    fuites = Infiltration("infiltration", par_m2, toujours) if dehors > 0 else None
    # En vacances scolaires (un usage qui les suit, et une étude qui les pose), le chauffage et la climatisation passent
    # au réduit long de la RE2020 (consignes_en_vacances) ; sinon rien ne change.
    vacances = hypotheses.les_consignes_en_vacances()
    chaud_vac, froid_vac = (vacances[0], vacances[1]) if vacances is not None else (None, None)
    if froid_vac is not None and froid_reduit is not None:
        froid_vac = max(froid_vac, froid_reduit)
    if reduit is not None or chaud_vac is not None:
        chauffage = _occupation(u, chaud, chaud if reduit is None else reduit, "chauffage", au_jour_de_base=chaud,
                                limite=limites.temperature, en_vacances=chaud_vac)
    else:
        chauffage = ScheduleRuleset.from_constant_value("chauffage", chaud, limites.temperature)
    if not hypotheses.climatisation:
        refroidissement = ScheduleRuleset.from_constant_value("froid", FROID_HORS_D_ATTEINTE_C, limites.temperature)
    elif froid_reduit is not None or froid_vac is not None:
        refroidissement = _occupation(u, froid, froid if froid_reduit is None else froid_reduit, "froid",
                                      au_jour_de_base=froid, limite=limites.temperature, en_vacances=froid_vac)
    else:
        refroidissement = ScheduleRuleset.from_constant_value("froid", froid, limites.temperature)
    consignes = Setpoint(
        "consignes",
        # Avec un réduit, la consigne baisse hors occupation ; au jour de base, elle est tenue toute la journée.
        chauffage,
        # Sans climatisation, la consigne de froid est mise hors d'atteinte : la température monte librement. Avec
        # `froid_reduit_c`, elle monte hors occupation, aux heures des occupants (heure légale, jours fériés) ; au jour
        # de base du chauffage, elle reste celle de l'occupation, comme sans la clé.
        refroidissement)
    regle_fenetres = VentilationControl(
        OUVERTURE_T_INTERIEURE_MIN_C, 100.0, OUVERTURE_T_EXTERIEURE_MIN_C, 100.0, OUVERTURE_ECART_MIN_K,
        toujours if hypotheses.aeration_nocturne else presence)

    for piece in modele.rooms:
        for face in piece.faces:
            type_face = face.type.name
            if type_face == "AirBoundary":
                continue                    # une limite d'air entre 2 zones d'un même plateau : pas de paroi
            if type_face == "Wall" and face.boundary_condition.name == "Surface":
                face.properties.energy.construction = cloison       # un mur entre 2 zones
                continue
            if type_face in ("Floor", "RoofCeiling") and face.boundary_condition.name == "Surface":
                # Un plancher entre 2 niveaux : la même paroi vue d'en haut (sol) et d'en bas (plafond, couches à
                # l'envers, comme EnergyPlus le demande à une paroi partagée).
                dessus = (rangs or {}).get(piece.identifier, 0) + (1 if type_face == "RoofCeiling" else 0)
                face.properties.energy.construction = _plancher_vu(intermediaires, dessus, type_face == "Floor",
                                                                   rangs is not None)
                continue
            quoi = {"Wall": "mur", "RoofCeiling": "toit"}.get(type_face, "plancher")
            propre = _paroi_de_la_face(face, piece, quoi, donnees, rangs) if donnees else None
            face.properties.energy.construction = propre or {"mur": mur, "toit": toit, "plancher": plancher}[quoi]
            for baie in face.apertures:
                baie.properties.energy.construction = _vitrage_de_la_baie(baie, vitrage, p, propres)
                baie.is_operable = hypotheses.fenetres_ouvrables
        energie = piece.properties.energy
        energie.people = None
        energie.lighting = None
        energie.electric_equipment = ElectricEquipment("apports", u.apports_w_m2, apports, 0.5)   # [H] 50 % radiatif
        energie.ventilation = Ventilation("air_neuf", flow_per_area=u.air_neuf_m3_h_m2 / 3600.0, schedule=air_neuf)
        energie.infiltration = fuites if piece.exposed_area > 0 else None
        energie.setpoint = consignes
        energie.add_default_ideal_air()
        air = energie.hvac.duplicate()
        air.economizer_type = "NoEconomizer"
        air.demand_controlled_ventilation = False
        air.sensible_heat_recovery = 0
        air.latent_heat_recovery = 0
        air.heating_limit = no_limit
        air.cooling_limit = no_limit
        energie.hvac = air
        if hypotheses.fenetres_ouvrables and piece.exterior_aperture_area > 0:
            energie.window_vent_control = regle_fenetres
            energie.assign_ventilation_opening(VentilationOpening(
                u.part_ouvrante, 1.0, discharge_coefficient=OUVERTURE_COEFFICIENT_DE_TIRAGE))

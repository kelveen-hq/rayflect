"""Le capteur solaire à air en façade : une tôle sombre au soleil, de l'air du dehors derrière elle, soufflé dedans.

Un bardage métallique sombre chauffe au soleil. Un ventilateur aspire de l'air du dehors dans la lame d'air fermée
derrière la tôle ; l'air s'y réchauffe et entre dans le bâtiment comme air neuf préchauffé. Circuit ouvert : l'air
n'est jamais repris de l'intérieur. Ni vitrage, ni photovoltaïque. 2 variantes, le même bilan :
  - tôle PLEINE, À L'ESSAI : l'air longe la face arrière de la tôle, d'une entrée à une sortie. Son efficacité
    d'échange est une hypothèse [H] et aucune mesure indépendante d'un capteur à tôle pleine n'a été lue : le résultat
    est une estimation qu'on ne sait pas situer, ni basse ni haute. Le compte rendu le dit pour chaque scénario qui
    l'emploie ; pour un capteur réel, donner `efficacite_d_echange` d'après un essai ;
  - tôle PERFORÉE : l'air traverse la tôle par ses trous, sur toute sa surface (capteur dit transpiré).

POURQUOI UN CALCUL D'APRÈS-COUP. EnergyPlus 25.2 a un objet pour le capteur perforé (SolarCollector:UnglazedTranspired)
mais il demande une boucle d'air complète, avec sa voie d'air extérieur (AirLoopHVAC:OutdoorAirSystem, OutdoorAir:Mixer,
Controller:OutdoorAir...) [S : Input Output Reference 25.2] ; Rayflect chauffe chaque pièce par un système idéal et lui
donne son air neuf par planning. Aucun objet lu ne relie un capteur à air à ce système idéal ; l'objet ne traite pas la
tôle pleine (son échange est celui des trous) ; les autres capteurs d'EnergyPlus sont à eau ou portent des cellules
photovoltaïques. Le capteur est donc calculé ici, heure par heure, après le calcul du bâtiment, sur ce qu'EnergyPlus en
rend : le soleil sur la façade, le besoin de chauffage, la température des pièces.

LE BILAN DE LA TÔLE, celui qu'EnergyPlus écrit pour son capteur perforé actif [S : Engineering Reference 25.2,
« Transpired Solar Collectors », « Collector Heat Balance »] : une tôle mince et conductrice, à une seule température
T_t, sans inertie, en régime établi à chaque heure ; par m² de capteur :

    α I + h_ciel (T_ciel − T_t) + (h_air + h_sol + h_c) (T_e − T_t) − K ε (T_t − T_e) = 0

  - α I : le soleil absorbé ; I, le soleil reçu par la façade (direct, diffus du ciel, diffus du sol, reflets),
    MASQUES COMPRIS : la sortie « Surface Outside Face Incident Solar Radiation Rate per Area » d'EnergyPlus, moyenne des
    murs extérieurs de l'orientation pondérée par leur aire [S : Input Output Reference 25.2] ;
  - le rayonnement de la face avant vers le ciel, l'air et le sol, comme toute paroi extérieure d'EnergyPlus
    [S : Engineering Reference 25.2, § 3.5.2, équations 3.64 à 3.69] : h_x = e σ F_x (T_t² + T_x²)(T_t + T_x), en
    kelvins, recalculé jusqu'à l'équilibre ; mur vertical, F_ciel = F_sol = 0,5, la part du ciel partagée entre ciel
    et air par β = √0,5 ; le sol à la température de l'air ; T_ciel = (IR / σ)^0,25 − 273,15, IR le rayonnement
    infrarouge horizontal de la météo [S : Engineering Reference 25.2, équation 5.5] ;
  - h_c, la convection de la face avant avec le dehors : tôle pleine, h_c = 4 + 4 v [S : NF EN ISO 6946, la loi de
    rayflect.exterieur] ; tôle perforée, l'aspiration colle l'air à la tôle : EnergyPlus prend h_c = 0 jusqu'à 5 m/s
    de vent, puis 5,62 + 3,9 (v − 5) [S : Engineering Reference 25.2, h_c,wind] ; ce module garde au moins 2,6 W/m².K
    [D : la perte qu'il faut pour retrouver le rendement mesuré en grandeur réelle par Mesquita et al., EuroSun 2024 ;
    sans elle, le bilan d'EnergyPlus donne 93 % là où 82 % sont mesurés] ;
    v, le vent de la météo ramené à la mi-hauteur des murs visés selon le terrain (rayflect.exterieur) ;
  - K ε (T_t − T_e) : la chaleur prise par l'air ; K = ρ c_p q, q le débit par m² de capteur ; ε, l'efficacité
    d'échange entre la tôle et l'air, d'où l'air sort à T_s = T_e + ε (T_t − T_e) [S : Engineering Reference 25.2,
    « Heat Exchanger Leaving Temperature »].
Puissance de l'heure P = K (T_s − T_e), en W par m² ; rendement de l'heure η = P / I.

L'EFFICACITÉ D'ÉCHANGE ε se donne (`efficacite_d_echange`) ; sans elle, elle se calcule :
  - tôle perforée : la corrélation de Kutscher (1994) qu'EnergyPlus programme [S : Engineering Reference 25.2] :
    Nu = 2,75 [(P/D)^−1,2 Re^0,43 + 0,011 σ Re (U/V_t)^0,48], Re = V_t D / ν, U_éch = Nu k / D,
    ε = 1 − exp(−U_éch / (ρ c_p V_a)) ; V_a = q, la vitesse d'aspiration ; V_t = V_a / σ, dans les trous ; σ, la
    porosité des trous en quinconce = π D² / (2 √3 P²) [D] ; D = 1,6 mm et P = 16,89 mm, les trous de l'exemple de
    l'objet dans l'Input Output Reference 25.2 [S] ; le terme du vent est laissé de côté (U = 0), ce qui baisse ε
    d'environ 2 % [D] ; ν et k, ceux de l'air vers 20 °C [H] ;
  - tôle pleine : ε = 1 − exp(−h_f / K), l'échange d'une paroi à température uniforme avec l'air qui la longe
    [S : la même forme, Engineering Reference 25.2] ; h_f = 5,62 + 3,9 V_l, la convection forcée de McAdams qu'EnergyPlus
    prend pour la paroi qui borde la lame de son capteur [S : Engineering Reference 25.2, h_c,plen, d'après l'ASHRAE
    Handbook of Fundamentals 2001] ; V_l = q H / e, la vitesse de l'air dans la lame, H la longueur du trajet de l'air
    (`hauteur_du_trajet_m`, par défaut la hauteur des murs visés : une lame du pied du mur au toit, sortie en haut [H])
    et e l'épaisseur de la lame (`lame_m`, 0,1 m, l'exemple de l'Input Output Reference 25.2 [S]). Le même h_f
    appliqué à la tôle est une hypothèse [H].

CE QUE LE BILAN SUPPOSE, et qui pèse : la face arrière de la tôle ne perd rien vers le mur qu'elle recouvre (ce que
le mur reçoit par rayonnement, il le rend à l'air de la lame [H]) ; ce chemin du mur vers l'air n'est pas compté non
plus ; aucune inertie (la tôle et le mur ne gardent rien d'une heure sur l'autre) ; la pluie n'est pas comptée
(EnergyPlus la compte pour le capteur perforé) ; ni l'encrassement ni la perte de teinte. Pour la tôle perforée, le
vent sous 5 m/s ne change rien à la perte de la face avant (2,6 W/m².K) : les mesures en grandeur réelle disent qu'il
pèse (Mesquita et al., EuroSun 2024), sans loi publiée ; la variante perforée reste optimiste par grand vent.

RECOUPEMENT, aux conditions des mesures indépendantes (exemples/capteur_solaire_a_air) : tôle perforée noire,
73,2 m³/h par m², 400 à 800 W/m², 1 à 2 m/s : 58 à 61 % de rendement, 9 à 19 K d'écart, 230 à 480 W/m² ; le
laboratoire NREL a mesuré 63 % de rendement moyen, « typiquement 60 à 65 % » par an, jusqu'à 22 K d'écart et environ
400 W/m² en plein soleil [S : fiche FEMP]. La tôle pleine n'a pas de mesure indépendante lue : 25 à 45 % selon le
débit et le vent, aucune valeur de ce module ne vient d'une mesure sur elle.

LE COUPLAGE AU BÂTIMENT, SANS BOUCLE, heure par heure (`coupler`) :
  - l'air du capteur REMPLACE D'ABORD L'AIR NEUF du bâtiment, au même débit : la chaleur gagnée est
    ρ c_p min(débit du capteur, débit d'air neuf) (T_s − T_e), multipliée par (1 − r) avec une double flux de
    récupération r (l'échangeur aurait déjà rendu la part r de cet écart [D]) ;
  - L'AIR EN PLUS, au-delà de l'air neuf, n'apporte que ρ c_p (débit en plus) (T_s − T_dedans), s'il est positif ;
    sinon il n'est pas soufflé ; T_dedans est la moyenne des températures d'air des pièces chauffées ;
  - la CHALEUR UTILE de l'heure est bornée par le besoin de chauffage de cette heure, lu dans le calcul du bâtiment ;
    le reste est dévié (by-pass) et compté « non utilisé ». C'est PRUDENT : la chaleur qu'une heure trop chaude
    stockerait dans la masse pour l'heure suivante n'est pas comptée ;
  - le capteur ne tourne que si l'air en sort au moins `ecart_minimal_k` plus chaud que le dehors (2 K [H] : l'écart
    que Rayflect prend déjà pour décider que l'air vaut d'être soufflé, la surventilation de rayflect.ventilation ;
    avec un ventilateur donné, au moins l'écart où la chaleur gagnée égale son électricité [D]), et aux heures où la
    ventilation tourne (`marche = "ventilation"`, le défaut) ou à toute heure de besoin (`marche = "besoin"`).
LE VENTILATEUR : son électricité = la puissance spécifique donnée (W par m³/h, `puissance_specifique_w_m3_h`) × le
débit soufflé, aux heures où l'air passe par le capteur. AUCUNE VALEUR N'EST SUPPOSÉE : le Th-BCE 2020 ne donne de
puissance de ventilateur par défaut que pour les parcs de stationnement, qui ne conviennent pas ; sans la clé, le
ventilateur n'est pas compté, et le compte rendu le dit.

CE QUI MANQUE : une mesure indépendante d'un capteur à tôle pleine (son rendement selon le débit et le vent) ; le
stockage de la chaleur dans la masse d'une heure sur l'autre ; l'effet du capteur sur le mur qu'il recouvre.

CE QUI N'EST PAS COMPTÉ : l'effet du capteur sur le mur qu'il recouvre (il l'ombre l'été et le réchauffe l'hiver ;
le calcul du bâtiment garde le mur nu) ; la surchauffe d'été de la lame d'air ; le rafraîchissement de nuit par le même
ventilateur ; le préchauffage de l'air d'une pompe à chaleur ; les pertes des gaines ; la chaleur stockée d'une heure
sur l'autre. La PUISSANCE DE CHAUFFAGE À INSTALLER NE BAISSE PAS : le jour de base se joue sans soleil.

Chaque valeur porte son origine : [S] lue dans une source, [D] déduite, [H] hypothèse.
"""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

NOM = "capteur_solaire_a_air"
TOLES = ("pleine", "perforee")
MARCHES = ("ventilation", "besoin")
ORIENTATIONS = ("N", "NE", "E", "SE", "S", "SO", "O", "NO")

SIGMA = 5.6697e-8                   # [S] Engineering Reference 25.2, équation 5.5 : constante de Stefan-Boltzmann
RHO_CP_WH_M3_K = 0.34               # [S] Th-BCE 2020, équations 377 et 379 : ρ c_p de l'air, 0,34 Wh/(m³.K)
RHO_CP_J_M3_K = RHO_CP_WH_M3_K * 3600.0
F_CIEL = F_SOL = 0.5                # [S] Engineering Reference 25.2, éq. 3.64 et 3.65, mur vertical
BETA = math.sqrt(0.5)               # [S] Engineering Reference 25.2, éq. 3.66, mur vertical
NU_AIR_M2_S = 1.5e-5                # [H] viscosité cinématique de l'air vers 20 °C
K_AIR_W_M_K = 0.026                 # [H] conductivité de l'air vers 20 °C
# Le capteur perforé de l'exemple de l'Input Output Reference 25.2 (SolarCollector:UnglazedTranspired) [S].
DIAMETRE_DES_TROUS_M = 0.0016
PAS_DES_TROUS_M = 0.01689
LAME_M = 0.1                        # [S] même exemple : « Effective Gap Thickness of Plenum Behind Collector »
VENT_SANS_PERTE_M_S = 5.0           # [S] Engineering Reference 25.2 : h_c,wind = 0 jusqu'à 5 m/s
# [D] La perte de la face avant d'une tôle perforée qui reste quand l'air est aspiré : 2,6 W/m².K, ce qu'il faut ôter
# au bilan d'EnergyPlus (h_c = 0) pour retrouver les 82 % de rendement journalier mesurés en grandeur réelle sur un
# capteur perforé de 97,9 m² à revêtement sélectif (absorption 0,935, émissivité 0,025 : son rayonnement ne pèse
# presque rien, l'écart est de la convection), 2,70 kg/s, vent de 0,9 m/s [S : Mesquita et al., EuroSun 2024,
# Ressources naturelles Canada, tableau 3 et § 3.2]. Les autres jours mesurés (70 à 85 %) donnent 1,9 à 6,2 W/m².K.
PERTE_AVANT_PERFOREE_W_M2_K = 2.6
# [S] fiche du programme fédéral américain de gestion de l'énergie (FEMP, DOE/GO-102010-3096, 2011), capteur transpiré
# du laboratoire national NREL : dimensionnement conseillé, 4 CFM par ft² de capteur, soit 73,2 m³/h par m² [D].
DEBIT_CONSEILLE_M3_H_M2 = round(4 * 1.69901 / 0.09290304, 1)
ABSORPTION = 0.9                    # [S] exemple de l'Input Output Reference 25.2 : une tôle sombre
EMISSIVITE = 0.9                    # [S] Input Output Reference 25.2 : « most painted materials have an emissivity of 0.9 »
ECART_MINIMAL_K = 2.0               # [H] l'écart de la surventilation de Rayflect (rayflect.ventilation, guide de l'Annexe 62)
ITERATIONS = 50


class CapteurInvalide(ValueError):
    """Un capteur décrit de travers : le message dit quoi corriger."""


@dataclass(frozen=True)
class CapteurSolaireAAir:
    """Un capteur solaire à air sur une ou plusieurs façades, pour tout le bâtiment. Un seul par scénario."""
    tole: Optional[str] = None                      # pleine ou perforee : à donner
    orientations: Tuple[str, ...] = ("S",)          # [S] FEMP : une façade au sud, à 45° près
    surface_m2: Optional[float] = None              # ou part_de_la_facade ; sans les 2, l'air neuf fait la surface
    part_de_la_facade: Optional[float] = None       # part de l'aire opaque des murs visés, de 0 à 1
    absorption: float = ABSORPTION
    emissivite: float = EMISSIVITE
    debit_m3_h_m2: float = DEBIT_CONSEILLE_M3_H_M2
    efficacite_d_echange: Optional[float] = None    # sinon calculée (voir l'en-tête)
    lame_m: float = LAME_M                          # tôle pleine : l'épaisseur de la lame d'air
    hauteur_du_trajet_m: Optional[float] = None     # tôle pleine : la longueur que l'air parcourt ; None : la hauteur des murs
    ecart_minimal_k: float = ECART_MINIMAL_K
    marche: str = "ventilation"
    puissance_specifique_w_m3_h: Optional[float] = None     # le ventilateur ; None : non compté

    def __post_init__(self) -> None:
        if self.tole not in TOLES:
            raise CapteurInvalide(f"tole à donner : {' ou '.join(TOLES)} (reçu : {self.tole!r})")
        orientations = tuple(self.orientations or ())
        if not orientations or any(o not in ORIENTATIONS for o in orientations):
            raise CapteurInvalide(f"orientations : une liste parmi {', '.join(ORIENTATIONS)}")
        if self.surface_m2 is not None and self.part_de_la_facade is not None:
            raise CapteurInvalide("surface_m2 ou part_de_la_facade, pas les 2")
        for nom, bas, haut in (("absorption", 0.0, 1.0), ("emissivite", 0.0, 1.0), ("part_de_la_facade", 0.0, 1.0),
                               ("efficacite_d_echange", 0.0, 1.0)):
            valeur = getattr(self, nom)
            if valeur is not None and (_pas_un_nombre(valeur) or not bas < valeur <= haut):
                raise CapteurInvalide(f"{nom} : {valeur!r}, une part au-dessus de {bas:g} et au plus {haut:g}")
        for nom in ("surface_m2", "debit_m3_h_m2", "lame_m", "hauteur_du_trajet_m", "puissance_specifique_w_m3_h"):
            valeur = getattr(self, nom)
            if valeur is not None and (_pas_un_nombre(valeur) or valeur <= 0):
                raise CapteurInvalide(f"{nom} : {valeur!r}, un nombre positif")
        if _pas_un_nombre(self.ecart_minimal_k) or self.ecart_minimal_k < 0:
            raise CapteurInvalide(f"ecart_minimal_k : {self.ecart_minimal_k!r}, un écart positif ou nul, en K")
        if self.marche not in MARCHES:
            raise CapteurInvalide(f"marche : {' ou '.join(MARCHES)} (reçu : {self.marche!r})")

    def seuil_k(self) -> float:
        """L'écart à franchir pour tourner : `ecart_minimal_k`, et au moins celui où la chaleur gagnée paie le ventilateur."""
        if self.puissance_specifique_w_m3_h is None:
            return self.ecart_minimal_k
        return max(self.ecart_minimal_k, self.puissance_specifique_w_m3_h / RHO_CP_WH_M3_K)


def fr(valeur: float) -> str:
    """Un nombre à la française, pour le texte affiché : 73,2 et non 73.2."""
    return format(valeur, "g").replace(".", ",")


def tole_en_clair(tole: str) -> str:
    """Le nom de la tôle pour le texte affiché (la clé reste « perforee »)."""
    return {"perforee": "perforée"}.get(tole, tole)


A_L_ESSAI = ("à savoir : la tôle pleine est À L'ESSAI : son efficacité d'échange est une hypothèse [H] (la convection "
             "de McAdams appliquée à la tôle, une longueur de trajet supposée), aucune mesure indépendante d'un capteur "
             "à tôle pleine n'a été lue ; le résultat est une estimation, basse ou haute, qu'on ne sait pas situer. "
             "Pour un capteur réel, donner efficacite_d_echange d'après un essai")
A_L_ESSAI_DONNEE = ("à savoir : la tôle pleine est À L'ESSAI : l'efficacité d'échange est donnée, mais aucune mesure "
                    "indépendante d'un capteur à tôle pleine n'a été lue pour éprouver le reste du bilan (pertes au vent "
                    "de la face avant, sans aspiration)")


def _pas_un_nombre(valeur) -> bool:
    return isinstance(valeur, bool) or not isinstance(valeur, (int, float))


# --- L'échange entre la tôle et l'air -------------------------------------------------------------------------------

def porosite_en_quinconce(diametre_m: float, pas_m: float) -> float:
    """La part de la tôle ouverte par des trous ronds en quinconce (triangle équilatéral de côté `pas_m`) [D]."""
    return math.pi * diametre_m ** 2 / (2.0 * math.sqrt(3.0) * pas_m ** 2)


def efficacite_perforee(debit_m3_h_m2: float, diametre_m: float = DIAMETRE_DES_TROUS_M, pas_m: float = PAS_DES_TROUS_M,
                        vent_m_s: float = 0.0) -> float:
    """L'efficacité d'échange d'une tôle perforée, corrélation de Kutscher (1994), Engineering Reference 25.2."""
    aspiration = debit_m3_h_m2 / 3600.0
    sigma = porosite_en_quinconce(diametre_m, pas_m)
    dans_les_trous = aspiration / sigma
    reynolds = dans_les_trous * diametre_m / NU_AIR_M2_S
    nusselt = 2.75 * ((pas_m / diametre_m) ** -1.2 * reynolds ** 0.43
                      + 0.011 * sigma * reynolds * (max(0.0, vent_m_s) / dans_les_trous) ** 0.48)
    echange = nusselt * K_AIR_W_M_K / diametre_m
    return 1.0 - math.exp(-echange / (RHO_CP_J_M3_K * aspiration))


def convection_de_la_lame(debit_m3_h_m2: float, hauteur_m: float, lame_m: float = LAME_M) -> float:
    """h_f, en W/m².K : la convection forcée de McAdams à la vitesse de l'air dans la lame (q H / e)."""
    vitesse = debit_m3_h_m2 * hauteur_m / 3600.0 / lame_m
    return 5.62 + 3.9 * vitesse


def efficacite_pleine(debit_m3_h_m2: float, hauteur_m: float, lame_m: float = LAME_M) -> float:
    """L'efficacité d'échange d'une tôle pleine longée par l'air : 1 − exp(−h_f / (ρ c_p q))."""
    k = RHO_CP_J_M3_K * debit_m3_h_m2 / 3600.0
    return 1.0 - math.exp(-convection_de_la_lame(debit_m3_h_m2, hauteur_m, lame_m) / k)


def efficacite(capteur: CapteurSolaireAAir, hauteur_des_murs_m: float) -> Tuple[float, str]:
    """(ε, d'où elle vient) pour un capteur posé sur des murs de cette hauteur."""
    if capteur.efficacite_d_echange is not None:
        return capteur.efficacite_d_echange, "donnée"
    if capteur.tole == "perforee":
        return (efficacite_perforee(capteur.debit_m3_h_m2),
                f"[D] corrélation de Kutscher (Engineering Reference 25.2), trous de {fr(DIAMETRE_DES_TROUS_M * 1000)} mm "
                f"au pas de {fr(PAS_DES_TROUS_M * 1000)} mm (l'exemple de l'Input Output Reference 25.2), "
                f"{fr(capteur.debit_m3_h_m2)} m³/h par m², sans le vent")
    hauteur = capteur.hauteur_du_trajet_m or hauteur_des_murs_m
    return (efficacite_pleine(capteur.debit_m3_h_m2, hauteur, capteur.lame_m),
            f"[H] À L'ESSAI : 1 − exp(−h/ρc_p q), h = 5,62 + 3,9 V (McAdams, Engineering Reference 25.2) ; lame de "
            f"{fr(capteur.lame_m)} m, trajet de {fr(round(hauteur, 1))} m"
            + (" (la hauteur des murs [H])" if capteur.hauteur_du_trajet_m is None else ", donné"))


# --- Le bilan de la tôle, une heure ---------------------------------------------------------------------------------

@dataclass(frozen=True)
class Heure:
    """Ce que rend le capteur pendant une heure, par m²."""
    t_tole_c: float
    t_sortie_c: float
    puissance_w_m2: float           # la chaleur prise par l'air
    rendement: Optional[float]      # puissance / soleil reçu ; None sans soleil
    pertes_w_m2: float              # rayonnement et convection de la face avant


def temperature_du_ciel(infrarouge_w_m2: float) -> float:
    """T_ciel en °C depuis le rayonnement infrarouge horizontal de la météo (Engineering Reference 25.2, éq. 5.5)."""
    if not 0.0 < infrarouge_w_m2 < 9999.0:
        raise ValueError(f"rayonnement infrarouge horizontal impossible : {infrarouge_w_m2!r} W/m²")
    return (infrarouge_w_m2 / SIGMA) ** 0.25 - 273.15


def convection_avant(tole: str, vent_m_s: float) -> float:
    """h_c de la face avant, en W/m².K."""
    v = max(0.0, vent_m_s)
    if tole == "pleine":
        from rayflect.exterieur import echange_iso_6946

        return echange_iso_6946(v)
    au_vent = 0.0 if v <= VENT_SANS_PERTE_M_S else 5.62 + 3.9 * (v - VENT_SANS_PERTE_M_S)
    return max(PERTE_AVANT_PERFOREE_W_M2_K, au_vent)


def _h_rayonnement(emissivite: float, vue: float, t_k: float, t_autre_k: float) -> float:
    return emissivite * SIGMA * vue * (t_k ** 2 + t_autre_k ** 2) * (t_k + t_autre_k)


def bilan_de_l_heure(soleil_w_m2: float, t_dehors_c: float, vent_m_s: float, t_ciel_c: float, debit_m3_h_m2: float,
                     tole: str, absorption: float = ABSORPTION, emissivite: float = EMISSIVITE,
                     efficacite_d_echange: float = 0.5) -> Heure:
    """Le bilan de la tôle à une heure (voir l'en-tête). Rayonnement linéarisé, recalculé jusqu'à l'équilibre."""
    if tole not in TOLES:
        raise ValueError(f"tôle inconnue : {tole!r}")
    soleil = max(0.0, soleil_w_m2)
    k_eps = RHO_CP_J_M3_K * debit_m3_h_m2 / 3600.0 * efficacite_d_echange
    h_c = convection_avant(tole, vent_m_s)
    te, tc = t_dehors_c + 273.15, t_ciel_c + 273.15
    t = te
    for _ in range(ITERATIONS):
        h_ciel = _h_rayonnement(emissivite, F_CIEL * BETA, t, tc)
        h_air = _h_rayonnement(emissivite, F_CIEL * (1.0 - BETA), t, te)
        h_sol = _h_rayonnement(emissivite, F_SOL, t, te)
        nouvelle = (absorption * soleil + h_ciel * tc + (h_air + h_sol + h_c + k_eps) * te) / (
            h_ciel + h_air + h_sol + h_c + k_eps)
        if abs(nouvelle - t) < 1e-9:
            t = nouvelle
            break
        t = nouvelle
    t_tole = t - 273.15
    t_sortie = t_dehors_c + efficacite_d_echange * (t_tole - t_dehors_c)
    puissance = k_eps * (t_tole - t_dehors_c)
    pertes = absorption * soleil - puissance
    return Heure(t_tole, t_sortie, puissance, puissance / soleil if soleil > 0 else None, pertes)


def pertes_de_la_face_avant(heure: Heure, t_dehors_c: float, vent_m_s: float, t_ciel_c: float, tole: str,
                            emissivite: float = EMISSIVITE) -> float:
    """Les pertes de la face avant recalculées à la température de tôle trouvée : de quoi contrôler la conservation."""
    t, te, tc = heure.t_tole_c + 273.15, t_dehors_c + 273.15, t_ciel_c + 273.15
    rayonnement = emissivite * SIGMA * (F_CIEL * BETA * (t ** 4 - tc ** 4) + F_CIEL * (1.0 - BETA) * (t ** 4 - te ** 4)
                                        + F_SOL * (t ** 4 - te ** 4))
    return rayonnement + convection_avant(tole, vent_m_s) * (t - te)


# --- Les murs qui portent le capteur, dans le modèle et dans les sorties d'EnergyPlus --------------------------------

SOLEIL_SUR_LA_FACADE = "Surface Outside Face Incident Solar Radiation Rate per Area"


def murs_vises(modele, orientations: Sequence[str], z_du_sol_m: float = 0.0) -> Dict[str, dict]:
    """Par orientation, les murs extérieurs du modèle qui la regardent : leurs noms, leur aire opaque (baies et portes
    ôtées), la hauteur qu'ils couvrent et la hauteur de leur milieu au-dessus du sol."""
    from rayflect.io.releve import secteur

    rendu: Dict[str, dict] = {}
    for piece in modele.rooms:
        for face in piece.faces:
            if face.type.name != "Wall" or face.boundary_condition.name != "Outdoors":
                continue
            cote = secteur(face.azimuth)
            if cote not in orientations:
                continue
            opaque = face.area - sum(b.area for b in face.apertures) - sum(d.area for d in face.doors)
            if opaque <= 0:
                continue
            un = rendu.setdefault(cote, {"murs": {}, "aire_opaque_m2": 0.0, "bas_m": math.inf, "haut_m": -math.inf,
                                         "milieu_m": 0.0})
            un["murs"][face.identifier] = opaque
            un["aire_opaque_m2"] += opaque
            un["bas_m"] = min(un["bas_m"], face.geometry.min.z)
            un["haut_m"] = max(un["haut_m"], face.geometry.max.z)
            un["milieu_m"] += opaque * (face.geometry.center.z - z_du_sol_m)
    for un in rendu.values():
        un["milieu_m"] /= un["aire_opaque_m2"]
        un["hauteur_m"] = un["haut_m"] - un["bas_m"]
    return rendu


def texte_des_sorties(murs: Dict[str, dict]) -> str:
    """Les sorties horaires d'EnergyPlus à demander : le soleil reçu par chacun des murs visés, masques compris."""
    return "".join(f"\nOutput:Variable,\n  {nom}, {SOLEIL_SUR_LA_FACADE}, Hourly;\n"
                   for un in murs.values() for nom in un["murs"])


def soleil_par_orientation(series, murs: Dict[str, dict]) -> Dict[str, List[float]]:
    """Par orientation, le soleil reçu en W/m², moyenne des murs pondérée par leur aire opaque, heure par heure.
    `series` : les séries d'EnergyPlus de SOLEIL_SUR_LA_FACADE, l'année seule."""
    par_mur = {str(s.header.metadata.get("Surface", "")).upper(): list(s.values) for s in series}
    rendu: Dict[str, List[float]] = {}
    for cote, un in murs.items():
        manquent = [nom for nom in un["murs"] if nom.upper() not in par_mur]
        if manquent:
            raise ValueError(f"capteur solaire à air : pas de soleil lu sur les murs {', '.join(manquent[:3])}")
        aire = un["aire_opaque_m2"]
        colonnes = [(par_mur[nom.upper()], a / aire) for nom, a in un["murs"].items()]
        rendu[cote] = [sum(serie[k] * poids for serie, poids in colonnes) for k in range(len(colonnes[0][0]))]
    return rendu


def surfaces(capteur: CapteurSolaireAAir, murs: Dict[str, dict], air_neuf_m3_h: float) -> Tuple[Dict[str, float], str]:
    """(surface par orientation, en m² ; d'où vient la surface). Répartie au prorata de l'aire opaque des murs."""
    opaque = sum(un["aire_opaque_m2"] for un in murs.values())
    if opaque <= 0:
        raise CapteurInvalide(f"aucun mur opaque sur les façades {', '.join(capteur.orientations)}")
    if capteur.surface_m2 is not None:
        if capteur.surface_m2 > opaque + 1e-6:
            raise CapteurInvalide(f"surface_m2 = {capteur.surface_m2:g} m² : plus que les {opaque:.0f} m² de murs "
                                  f"opaques des façades {', '.join(capteur.orientations)}")
        total, origine = capteur.surface_m2, "donnée"
    elif capteur.part_de_la_facade is not None:
        total = capteur.part_de_la_facade * opaque
        origine = f"{fr(capteur.part_de_la_facade)} des {opaque:.0f} m² de murs opaques visés, donnée"
    else:
        if air_neuf_m3_h <= 0:
            raise CapteurInvalide("ni surface_m2 ni part_de_la_facade, et pas d'air neuf pour faire la surface")
        voulue = air_neuf_m3_h / capteur.debit_m3_h_m2
        total = min(voulue, opaque)
        origine = (f"le débit d'air neuf ({air_neuf_m3_h:.0f} m³/h) divisé par {fr(capteur.debit_m3_h_m2)} m³/h par m² "
                   f"[S : la règle de la fiche FEMP, 1 ft² de capteur pour 4 CFM d'air neuf]"
                   + (f" ; bornée aux {opaque:.0f} m² de murs opaques visés (il en faudrait {voulue:.0f})"
                      if voulue > opaque else ""))
    return {cote: total * un["aire_opaque_m2"] / opaque for cote, un in murs.items()}, origine


def capteur_de_l_annee(capteur: CapteurSolaireAAir, murs: Dict[str, dict], aires_m2: Dict[str, float],
                       soleil: Dict[str, Sequence[float]], t_dehors_c: Sequence[float], vent_meteo_m_s: Sequence[float],
                       infrarouge_w_m2: Sequence[float], terrain: str) -> Tuple[Dict[str, List[float]], Dict[str, dict]]:
    """Le capteur heure par heure, toutes orientations mêlées au prorata de leur surface : (séries soleil_w_m2,
    t_tole_c, t_sortie_c, soleil_wh ; par orientation, ce qu'il faut en dire)."""
    from rayflect.exterieur import vent_a_la_hauteur

    n = len(t_dehors_c)
    total = sum(aires_m2.values())
    series = {c: [0.0] * n for c in ("soleil_w_m2", "t_tole_c", "t_sortie_c", "soleil_wh")}
    faces: Dict[str, dict] = {}
    ciel = [temperature_du_ciel(ir) for ir in infrarouge_w_m2]
    for cote, aire in aires_m2.items():
        un = murs[cote]
        eps, origine = efficacite(capteur, un["hauteur_m"])
        poids = aire / total
        for k in range(n):
            vent = vent_a_la_hauteur(vent_meteo_m_s[k], un["milieu_m"], terrain)
            heure = bilan_de_l_heure(soleil[cote][k], t_dehors_c[k], vent, ciel[k], capteur.debit_m3_h_m2, capteur.tole,
                                     capteur.absorption, capteur.emissivite, eps)
            series["soleil_w_m2"][k] += poids * max(0.0, soleil[cote][k])
            series["t_tole_c"][k] += poids * heure.t_tole_c
            series["t_sortie_c"][k] += poids * heure.t_sortie_c
            series["soleil_wh"][k] += aire * max(0.0, soleil[cote][k])
        faces[cote] = {"surface_m2": round(aire, 1), "soleil_kwh_m2": round(sum(max(0.0, s) for s in soleil[cote]) / 1000),
                       "efficacite_d_echange": round(eps, 3), "origine_de_l_efficacite": origine,
                       "hauteur_des_murs_m": round(un["hauteur_m"], 2), "milieu_m": round(un["milieu_m"], 2)}
    return series, faces


# --- L'air neuf et le couplage au bâtiment --------------------------------------------------------------------------

def air_neuf_horaire(usage, horloge=None, reduit_m3_h_m2: float = 0.0, avance_h: float = 0.0,
                     maintien_h: float = 0.0) -> List[float]:
    """La part du débit d'air neuf en marche à chacune des 8 760 heures, EN HEURE NORMALE, comme le calcul la joue :
    1 aux heures d'occupation (avancées et prolongées comme rayflect.hypotheses), la part réduite le reste du temps."""
    from dataclasses import replace

    from rayflect import horloge as horloges

    en_marche = usage
    if avance_h or maintien_h:
        en_marche = replace(usage, heures=(max(0, int(round(usage.heures[0] - avance_h))),
                                           min(24, int(round(usage.heures[1] + maintien_h)))))
    reduit = reduit_m3_h_m2 / usage.air_neuf_m3_h_m2 if usage.air_neuf_m3_h_m2 > 0 else 0.0
    return [1.0 if o else reduit for o in horloges.occupees(en_marche, horloge)]


SERIES = ("soleil_w_m2", "t_dehors_c", "t_tole_c", "t_sortie_c", "en_marche", "debit_souffle_m3_h", "produite_kwh",
          "besoin_kwh", "evite_kwh", "non_utilisee_kwh", "ventilateur_kwh")


def coupler(debit_du_capteur_m3_h: float, t_sortie_c: Sequence[float], t_dehors_c: Sequence[float],
            t_dedans_c: Sequence[float], air_neuf_m3_h: Sequence[float], besoin_kwh: Sequence[float],
            recuperation: float = 0.0, seuil_k: float = ECART_MINIMAL_K, marche: str = "ventilation",
            puissance_specifique_w_m3_h: Optional[float] = None) -> Dict[str, List[float]]:
    """Heure par heure, ce que l'air du capteur fait au bâtiment (voir l'en-tête). Rend les séries de SERIES utiles au
    bilan : en_marche (1 ou 0), debit_souffle_m3_h, produite_kwh, evite_kwh, non_utilisee_kwh, ventilateur_kwh."""
    n = len(t_sortie_c)
    if any(len(s) != n for s in (t_dehors_c, t_dedans_c, air_neuf_m3_h, besoin_kwh)):
        raise ValueError("des séries de longueurs différentes")
    if marche not in MARCHES:
        raise ValueError(f"marche inconnue : {marche!r}")
    if not 0.0 <= recuperation < 1.0:
        raise ValueError("récupération : une part de 0 à 1")
    rendu: Dict[str, List[float]] = {c: [0.0] * n for c in ("en_marche", "debit_souffle_m3_h", "produite_kwh",
                                                             "evite_kwh", "non_utilisee_kwh", "ventilateur_kwh")}
    for k in range(n):
        ecart = t_sortie_c[k] - t_dehors_c[k]
        aux_heures = air_neuf_m3_h[k] > 0 if marche == "ventilation" else besoin_kwh[k] > 0
        if debit_du_capteur_m3_h <= 0 or ecart < seuil_k or not aux_heures:
            continue
        produite = RHO_CP_WH_M3_K * debit_du_capteur_m3_h * ecart / 1000.0
        rendu["produite_kwh"][k] = produite
        if besoin_kwh[k] <= 0:                              # pas de besoin : l'air passe à côté du capteur
            rendu["non_utilisee_kwh"][k] = produite
            continue
        a_la_place = min(debit_du_capteur_m3_h, max(0.0, air_neuf_m3_h[k]))
        en_plus = debit_du_capteur_m3_h - a_la_place
        au_dessus = t_sortie_c[k] - t_dedans_c[k]
        if au_dessus <= 0:
            en_plus = 0.0                                   # plus froid que dedans : cet air-là n'est pas soufflé
        gagne = RHO_CP_WH_M3_K * ((1.0 - recuperation) * a_la_place * ecart + en_plus * max(0.0, au_dessus)) / 1000.0
        souffle = a_la_place + en_plus
        if souffle <= 0:
            rendu["non_utilisee_kwh"][k] = produite
            continue
        evite = min(gagne, besoin_kwh[k])
        rendu["en_marche"][k] = 1.0
        rendu["debit_souffle_m3_h"][k] = souffle
        rendu["evite_kwh"][k] = evite
        rendu["non_utilisee_kwh"][k] = produite - evite
        if puissance_specifique_w_m3_h is not None:
            rendu["ventilateur_kwh"][k] = puissance_specifique_w_m3_h * souffle / 1000.0
    return rendu


# --- Le bilan de l'année ------------------------------------------------------------------------------------------

JOURS_PAR_MOIS = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
CLES_DU_MOIS = ("besoin_de_chauffage_kwh", "chauffage_evite_kwh", "chaleur_produite_kwh", "chaleur_non_utilisee_kwh",
                "ventilateur_kwh")


def mois_des_heures() -> List[int]:
    return [m + 1 for m, jours in enumerate(JOURS_PAR_MOIS) for _ in range(jours * 24)]


def resumer(series: Dict[str, Sequence[float]], besoin_kwh: Sequence[float], soleil_sur_le_capteur_wh: Sequence[float],
            ventilateur_compte: bool, mois: Optional[Sequence[int]] = None) -> dict:
    """L'année et ses 12 mois. `soleil_sur_le_capteur_wh` : le soleil reçu par toute la surface du capteur, par heure."""
    mois = list(mois) if mois is not None else mois_des_heures()
    if len(mois) != len(besoin_kwh):
        raise ValueError(f"{len(mois)} mois pour {len(besoin_kwh)} heures")
    sommes = {m: [0.0] * 5 for m in range(1, 13)}
    soleil_en_marche = 0.0
    for k, m in enumerate(mois):
        s = sommes[m]
        s[0] += max(0.0, besoin_kwh[k])
        s[1] += series["evite_kwh"][k]
        s[2] += series["produite_kwh"][k]
        s[3] += series["non_utilisee_kwh"][k]
        s[4] += series["ventilateur_kwh"][k]
        if series["produite_kwh"][k] > 0:
            soleil_en_marche += soleil_sur_le_capteur_wh[k] / 1000.0

    def ligne(valeurs: Sequence[float]) -> dict:
        un = {cle: round(v) for cle, v in zip(CLES_DU_MOIS, valeurs)}
        if not ventilateur_compte:
            un["ventilateur_kwh"] = None
        return un

    total = [sum(s[i] for s in sommes.values()) for i in range(5)]
    an = ligne(total)
    an["part_du_besoin_couverte"] = round(total[1] / total[0], 3) if total[0] > 0 else None
    an["rendement_en_marche"] = round(total[2] / soleil_en_marche, 3) if soleil_en_marche > 0 else None
    an["heures_de_soufflage"] = int(sum(series["en_marche"]))
    an["par_mois"] = [ligne(sommes[m]) for m in range(1, 13)]
    return an


def nom_du_fichier(dossier_du_scenario: str) -> str:
    return f"capteur_solaire_a_air_horaire_{dossier_du_scenario}.csv"


def ecrire(chemin: Path, heures: Sequence[str], series: Dict[str, Sequence[float]]) -> None:
    """Le fichier horaire : UTF-8, virgule, point décimal, une ligne d'en-tête puis une ligne par heure."""
    n = len(heures)
    manquent = [c for c in SERIES if c not in series]
    if manquent or any(len(series[c]) != n for c in SERIES):
        raise ValueError(f"séries manquantes ou de longueur différente de {n} heures : {manquent}")
    with open(chemin, "w", newline="", encoding="utf-8") as flux:
        ecrit = csv.writer(flux, lineterminator="\n")
        ecrit.writerow(["date_heure_normale"] + list(SERIES))
        for k, heure in enumerate(heures):
            ecrit.writerow([heure] + [f"{series[c][k]:.0f}" if c in ("en_marche", "debit_souffle_m3_h")
                                      else f"{series[c][k]:.2f}" if c.endswith("_c") or c == "soleil_w_m2"
                                      else f"{series[c][k]:.4f}" for c in SERIES])


NON_COMPTES = ("l'effet du capteur sur le mur qu'il recouvre (il l'ombre l'été et le réchauffe l'hiver)",
               "la surchauffe d'été de la lame d'air", "le rafraîchissement de nuit par le même ventilateur",
               "le préchauffage de l'air d'une pompe à chaleur", "les pertes des gaines",
               "la chaleur stockée dans la masse d'une heure sur l'autre (calcul prudent)")


def dire(par_scenario: Dict[str, dict], colonnes: Sequence[str]) -> List[str]:
    """Le compte rendu : le chauffage évité, la part du besoin, la chaleur non utilisée, le ventilateur, le net."""
    noms = [c for c in colonnes if c in par_scenario]
    if not noms:
        return []
    lignes = ["", "Capteur solaire à air en façade, calculé heure par heure après le calcul du bâtiment (kWh par an)"]
    for nom in noms:
        b = par_scenario[nom]
        ventilateur = ("non compté (puissance_specifique_w_m3_h à donner)" if b["ventilateur_kwh"] is None
                       else f"{b['ventilateur_kwh']} kWh d'électricité")
        part = "-" if b["part_du_besoin_couverte"] is None else f"{b['part_du_besoin_couverte'] * 100:.0f} %"
        rendement = "-" if b["rendement_en_marche"] is None else f"{b['rendement_en_marche'] * 100:.0f} %"
        lignes.append(f"  « {nom} » : tôle {tole_en_clair(b['tole'])}, {fr(b['surface_m2'])} m², {b['debit_m3_h']} m³/h ; "
                      f"chauffage "
                      f"évité {b['chauffage_evite_kwh']} kWh sur un besoin de {b['besoin_de_chauffage_kwh']} kWh ({part}) ; "
                      f"chaleur produite {b['chaleur_produite_kwh']} kWh, dont {b['chaleur_non_utilisee_kwh']} non "
                      f"utilisés ; ventilateur {ventilateur}")
        lignes.append(f"    besoin de chauffage avec le capteur : {b['besoin_de_chauffage_kwh'] - b['chauffage_evite_kwh']} "
                      f"kWh (le tableau du chauffage plus haut ne le compte pas) ; rendement du capteur quand il tourne "
                      f"{rendement} ; {b['heures_de_soufflage']} heures de soufflage")
        lignes.append("    par mois, chauffage évité : " + " ".join(str(m["chauffage_evite_kwh"]) for m in b["par_mois"]))
        lignes.append("    par mois, chaleur non utilisée : "
                      + " ".join(str(m["chaleur_non_utilisee_kwh"]) for m in b["par_mois"]))
        if b.get("euros"):
            e = b["euros"]
            lignes.append(f"    par an : chauffage acheté évité {e['achat_evite_kwh']} kWh, "
                          + ("euros à demander" if e["euros_evites"] is None else f"{e['euros_evites']} €")
                          + ("" if e["kgco2_evites"] is None else f", {e['kgco2_evites']} kg de CO2")
                          + (f" ; ventilateur {e['ventilateur_euros']} €" if e["ventilateur_euros"] is not None else "")
                          + (f" ; net {e['net_euros']} €" if e["net_euros"] is not None else "")
                          + (f", {e['net_kgco2']} kg de CO2" if e["net_kgco2"] is not None else ""))
        for ligne in b.get("dits", []):
            lignes.append(f"    - {ligne}")
        lignes.append("    - pas compté : " + " ; ".join(b.get("non_comptes", [])))
    return lignes

"""La serre accolée : une véranda non chauffée devant une façade, qui garde le soleil d'hiver et chauffe l'été.

Un scénario porte un élément `serre` : devant la façade visée (le sud par défaut), sur les niveaux couverts (le rez-de-
chaussée par défaut), un volume vitré de la profondeur donnée, sur toute la longueur de la façade. Les baies et le
mur de cette façade ne donnent plus sur le dehors mais sur la serre. Un seul élément par scénario.

CE QUE CALCULE ENERGYPLUS. La serre est une zone de plus, écrite par Honeybee comme les pièces : ses parois vitrées
(façade, 2 côtés, toit vitré ou opaque), son sol, et au fond les murs et les baies de la façade couverte, devenus des
parois entre 2 zones. Le soleil doit être suivi jusqu'aux parois intérieures (`FullInteriorAndExterior`), comme au
cas 960 de la norme ASHRAE 140 : sinon tout le soleil entré tomberait sur le sol de la serre, sans passer les baies
du fond. Dès qu'un scénario de l'étude porte une serre, tous ses scénarios sont calculés ainsi (rayflect.trombe).
Le moteur est celui du bâtiment : aucune formule à part.

LA SERRE NE SE CHAUFFE NI NE SE CLIMATISE. Sa surface n'entre pas dans les m² chauffés (Honeybee
`exclude_floor_area`), elle n'a ni consigne ni occupant ni apport. Elle n'est pas une pièce : ses températures ne
comptent ni dans les heures chaudes, ni dans les degrés-heures, ni dans la lumière des pièces ; elles sortent à part
(`lire`), avec son bilan d'énergie.

CE QUI NE DOIT PAS CHANGER AVEC LA SERRE. Les pièces gardent leurs fuites d'air : le débit par m² de paroi
extérieure est relevé d'autant que la façade couverte quitte le dehors (comme rayflect.trombe). L'air qui fuit par
cette façade vient en vrai de la serre, plus chaude l'hiver : le gain est sous-estimé d'autant [D]. Les ponts
thermiques de la façade couverte restent comptés vers le dehors : même sens.

L'AIR ENTRE LA SERRE ET LES PIÈCES (`echange`) :
  - « aucun » (le défaut) : portes et fenêtres de la façade couverte fermées toute l'année. Leurs ouvrants (fenêtres
    de l'étude ou élément `ouvrants`) sont retirés : ils ouvriraient sur la serre, pas sur le dehors. La serre ne
    donne que par le mur et les vitres. Borne basse du gain d'hiver, et borne haute de la chaleur d'été des pièces
    (elles ne s'aèrent plus par cette façade) ;
  - « prechauffage » : d'octobre à avril, une porte ouverte entre la serre et chaque pièce couverte dès que la
    serre est plus chaude de `ecart_minimal_k` et que la pièce est sous `prechauffage_jusqu_a_c` : un échange
    d'air de même débit dans les 2 sens (ZoneCrossMixing, comme rayflect.air_entre_niveaux), `debit_m3_h` par pièce.
    Borne haute du gain d'hiver : l'occupant ouvre à chaque heure utile, au débit d'une porte, quel que soit l'écart.
    Le débit par défaut est celui d'une porte de 0,9 × 2,1 m entre 2 volumes à 3 K d'écart, Q = Cd/3 . A .
    racine(g H dT / T), Cd 0,6 [D, la formule de rayflect.aeration], 0,22 m³/s, arrondi à 600 m³/h [D].

LA SURCHAUFFE. 2 parades se règlent : l'ouverture de la serre sur le dehors au-dessus de `ouverture_c`, toute
l'année par défaut, comme un ouvrant automatique à thermostat, ou les seuls mois de `mois_d_ouverture` (des ouvrants
de `part_ouvrante` de la façade vitrée, du bas au haut de la serre, par les formules d'une seule façade de
rayflect.aeration, quand il fait plus frais dehors). Le mur Trombe a `ouverture_d_ete_c`, de mai à septembre : sa lame
ouverte l'hiver viderait le mur ; une serre au soleil d'octobre monte, elle, à plus de 60 °C fermée (mesuré le
17/12/2026). L'ombrage : un store extérieur en toile claire de mai à septembre sur tout le vitrage (`store_d_ete`), ou
une part du toit opaque (`part_opaque_du_toit`). Avec `echange = "prechauffage"`, la serre peut s'ouvrir dehors à une
heure où elle chauffe aussi les pièces (au-dessus du seuil, la pièce sous sa consigne de préchauffage) : un ouvrant à
thermostat le fait aussi. Ces heures et la chaleur perdue alors sont comptées et dites.

CE QUI N'EST PAS MODÉLISÉ. La place devant la façade (limite de parcelle, voisin, arbre) n'est pas vérifiée ; seule
une autre pièce du bâtiment qui serait dans la serre est refusée. Les portes ouvertes l'été. Le chauffage d'appoint
de la serre. L'ossature est un cadre sans masse ([H] ci-dessous). Un store ne s'enroule pas selon le soleil : tiré
toute la saison. La lumière du jour des pièces derrière la serre est celle qu'EnergyPlus fait passer par 2 vitrages
(méthode « split-flux », baies intérieures comprises) : vérifiée par son sens et son ordre de grandeur, pas mesurée.

PREUVE. `verification/bestest_serre.py` rejoue le cas 960 de la norme ASHRAE 140 avec la serre écrite par ce module
(`batir`), réglée comme le cas, et compare aux 5 programmes de la norme et à EnergyPlus de référence.

ORDRE DE GRANDEUR. Aucune mesure ouverte et lisible du chauffage évité par une serre non chauffée n'a été trouvée
(17/12/2026). Une simulation : [S] T. Kesik, M. Simpson, « Thermal performance of attached sunspaces for Canadian
houses », eSim 2002, tableaux 5 et 6, pbs.daniels.utoronto.ca/faculty/kesik_t/PBS/Kesik-Papers/ : petite serre du
commerce au sud d'une maison très isolée, reliée par une porte vitrée ; chauffage de -1,0 % à +2,2 % selon la ville
et le vitrage, de -1,5 à -4,6 % pour une serre isolée [D, d'après ces tableaux] ; « not a net solar contributor »
à Ottawa, disent les auteurs. Ici, une
façade de bureau des années 1975-1988 couverte sur 30 m et 15 baies : -7 % fermée, -4 % ouverte toute l'année [M].
L'écart va dans le sens attendu : plus la façade couverte perd, plus la serre gagne.

Chaque valeur porte son origine : [S] lue dans une source, [D] déduite, [M] mesurée ici, [H] supposée.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from rayflect import extensions
from rayflect import hypotheses as hyp
from rayflect.aeration import COEFFICIENT_DE_TIRAGE, EFFICACITE_DU_VENT_UNE_FACADE, combien
from rayflect.io.releve import secteur
from rayflect.variantes import SECTEURS

NOM = "serre"
PREFIXE = "serre_"                  # le début du nom de tout ce que ce module écrit
# Les vitrages, verre seul (l'ossature est à part) : (U en W/m².K, facteur solaire, transmission lumineuse).
# Ug [S : méthode 3CL-DPE 2021, §3.3.1, p. 23-25 : simple 5,8 ; double à lame d'air de 16 mm 2,7].
# Facteur solaire et transmission lumineuse d'un verre clair [H] : simple 0,85 et 0,90, double 0,75 et 0,80.
VITRAGES = {"simple": (5.8, 0.85, 0.90), "double": (2.7, 0.75, 0.80)}
PART_VITREE = 0.90                  # [H] la part vitrée d'une paroi de serre, le reste est l'ossature
R_OSSATURE = 0.05                   # [H] m².K/W, profilés aluminium, sans masse
R_TOIT_OPAQUE = 2.5                 # [H] m².K/W, un panneau isolé d'environ 10 cm
# Le sol : « lourd » une dalle de béton de 12 cm sur terre-plein (le béton de rayflect.hypotheses, [S] Th-bât) ;
# « leger » un plancher de bois de 22 mm sur lambourdes et vide d'air [H].
DALLE_M = 0.12                      # [H]
BOIS = dict(epaisseur=0.022, k=0.13, rho=500.0, cp=1600.0)   # [H] un résineux
R_SOUS_LE_BOIS = 0.5                # [H] m².K/W, les lambourdes et le vide sous le plancher
ABSORPTION_DU_SOL = 0.6             # [H] un carrelage ou un bois moyen
# [H] 0,5 vol/h, l'infiltration du cas 960 de la norme ASHRAE 140 (§5.2.1.6), une serre étanche. Une véranda ancienne
# fuit davantage : à donner.
INFILTRATION_VOL_H = 0.5
TOILE = (0.10, 0.50)                # [S] la toile claire de rayflect.fermetures : transmission, réflexion solaires
ETE = (5, 6, 7, 8, 9)               # [H] de mai à septembre, le store
MOIS = tuple(range(1, 13))
SAISON_DE_CHAUFFE = (10, 11, 12, 1, 2, 3, 4)  # [H] d'octobre à avril
DEBIT_D_UNE_PORTE_M3_H = 600.0      # [D] voir l'en-tête
ECHANGES = ("aucun", "prechauffage")
SOLS = ("lourd", "leger")
TOITS = ("vitre", "opaque")
SOLEIL_SUIVI_DEDANS = "FullInteriorAndExterior"

T_AIR = "Zone Mean Air Temperature"
T_RESSENTIE = "Zone Operative Temperature"
CONDUCTION = "Surface Inside Face Conduction Heat Transfer Energy"
BAIE_GAIN = "Surface Window Heat Gain Energy"
BAIE_PERTE = "Surface Window Heat Loss Energy"
BAIE_SOLEIL = "Surface Window Transmitted Solar Radiation Energy"
AIR = ("Zone Infiltration Sensible Heat Gain Energy", "Zone Infiltration Sensible Heat Loss Energy",
       "Zone Ventilation Sensible Heat Gain Energy", "Zone Ventilation Sensible Heat Loss Energy")
MELANGE = ("Zone Mixing Sensible Heat Gain Energy", "Zone Mixing Sensible Heat Loss Energy")
FACE_DE_BAIE_INTERIEURE = ("Surface Inside Face Convection Heat Gain Energy",
                           "Surface Inside Face Net Surface Thermal Radiation Heat Gain Energy")
SOLEIL_PAR_LES_BAIES_INTERIEURES = ("Enclosure Interior Windows Total Transmitted Beam Solar Radiation Energy",
                                    "Enclosure Interior Windows Total Transmitted Diffuse Solar Radiation Energy")
SEUIL_C = 26.0                      # [S] code de l'énergie, art. R241-30, le seuil des heures chaudes des pièces


@dataclass(frozen=True)
class Serre:
    orientation: str = "S"
    profondeur_m: float = 2.0               # [H] une véranda courante
    niveaux: Tuple[int, ...] = (0,)         # les rangs des niveaux couverts, voisins ; 0 pour le plus bas
    vitrage: str = "double"                 # simple ou double
    toit: str = "vitre"                     # vitre ou opaque
    part_opaque_du_toit: float = 0.0        # avec un toit vitré : la part du toit faite d'un panneau isolé
    sol: str = "lourd"                      # lourd (dalle de béton) ou leger (plancher de bois)
    infiltration_vol_h: float = INFILTRATION_VOL_H
    ouverture_c: Optional[float] = None     # la serre s'ouvre sur le dehors au-dessus de cette température
    mois_d_ouverture: Tuple[int, ...] = MOIS   # les mois où l'ouverture joue, toute l'année par défaut
    part_ouvrante: float = 0.2              # [H] la part de la façade vitrée qui s'ouvre, avec ouverture_c
    store_d_ete: bool = False               # un store extérieur tiré de mai à septembre sur tout le vitrage
    echange: str = "aucun"                  # aucun ou prechauffage
    debit_m3_h: float = DEBIT_D_UNE_PORTE_M3_H   # avec prechauffage : par pièce couverte
    ecart_minimal_k: float = 2.0            # [H] avec prechauffage : la serre plus chaude d'au moins cela
    prechauffage_jusqu_a_c: float = 22.0    # [H] avec prechauffage : la pièce sous cette température

    def __post_init__(self) -> None:
        if self.orientation not in SECTEURS:
            raise ValueError(f"orientation : « {self.orientation} » n'est pas dans {', '.join(SECTEURS)}")
        for cle, connus in (("vitrage", tuple(VITRAGES)), ("toit", TOITS), ("sol", SOLS), ("echange", ECHANGES)):
            if getattr(self, cle) not in connus:
                raise ValueError(f"{cle} : « {getattr(self, cle)} » n'est pas dans {', '.join(connus)}")
        bornes = {"profondeur_m": (0.3, 6.0), "part_opaque_du_toit": (0.0, 1.0), "infiltration_vol_h": (0.1, 10.0),
                  "part_ouvrante": (0.02, 1.0), "debit_m3_h": (10.0, 5000.0), "ecart_minimal_k": (0.0, 10.0),
                  "prechauffage_jusqu_a_c": (15.0, 26.0)}
        for cle, (mini, maxi) in bornes.items():
            valeur = getattr(self, cle)
            if isinstance(valeur, bool) or not isinstance(valeur, (int, float)) or not mini <= valeur <= maxi:
                raise ValueError(f"{cle} = {valeur} : attendu de {mini:g} à {maxi:g}")
        if self.ouverture_c is not None and (isinstance(self.ouverture_c, bool)
                                             or not isinstance(self.ouverture_c, (int, float))
                                             or not 15.0 <= self.ouverture_c <= 45.0):
            raise ValueError("ouverture_c : une température de la serre, de 15 à 45 °C")
        mois = self.mois_d_ouverture
        if (isinstance(mois, (str, bytes, int)) or not mois
                or any(isinstance(m, bool) or not isinstance(m, int) or not 1 <= m <= 12 for m in mois)):
            raise ValueError("mois_d_ouverture : une liste de mois de 1 à 12, par exemple [5, 6, 7, 8, 9]")
        object.__setattr__(self, "mois_d_ouverture", tuple(sorted(set(mois))))
        if self.toit == "opaque" and self.part_opaque_du_toit:
            raise ValueError("part_opaque_du_toit : seulement avec un toit vitré")
        if not isinstance(self.store_d_ete, bool):
            raise ValueError("store_d_ete : vrai ou faux")
        niveaux = self.niveaux
        if (isinstance(niveaux, (str, bytes, int)) or not niveaux
                or any(isinstance(n, bool) or not isinstance(n, int) or n < 0 for n in niveaux)):
            raise ValueError("niveaux : une liste de rangs voisins, 0 pour le plus bas, par exemple [0] ou [0, 1]")
        rangs = sorted(set(niveaux))
        if rangs != list(range(rangs[0], rangs[-1] + 1)):
            raise ValueError(f"niveaux : {list(niveaux)} ; des niveaux voisins, sans trou")
        object.__setattr__(self, "niveaux", tuple(rangs))


# Les éléments refusés sur la façade d'une serre : leur effet sous une serre n'est pas traité.
def conflits(serre: Serre, autres: Sequence[Any], types: Dict[str, type]) -> List[str]:
    """Ce qui empêche de poser cette serre avec les autres éléments du scénario, en clair."""
    from rayflect import aeration, variantes, ventilation
    from rayflect.trombe import MurTrombe

    sans_facade = (aeration.Ouvrants, ventilation.Mecanique, variantes.Facade)
    refus = []
    for autre in autres:
        if autre is serre or isinstance(autre, sans_facade):
            continue
        nom = next((n for n, c in types.items() if type(autre) is c), type(autre).__name__)
        if getattr(autre, "baies", None):
            refus.append(f"« {nom} » visant des baies données avec une serre : non traité")
            continue
        if not hasattr(autre, "orientations"):
            continue                        # un toit, du photovoltaïque, un arbre : rien sur la façade
        visees = autre.orientations
        if visees is None or serre.orientation in visees:
            quoi = "un mur Trombe" if isinstance(autre, MurTrombe) else f"« {nom} »"
            refus.append(f"{quoi} sur la façade {serre.orientation}, celle de la serre : non traité ; le viser sur "
                         f"d'autres façades (orientations)")
    return refus


@dataclass
class _Facade:
    """La façade couverte : ses faces, leur plan et le rectangle qu'elles remplissent."""
    faces: List[Tuple[Any, Any]] = field(default_factory=list)  # (pièce, face)
    normale: Tuple[float, float] = (0.0, -1.0)
    plan_m: float = 0.0
    u: Tuple[float, float] = (0.0, 0.0)
    z: Tuple[float, float] = (0.0, 0.0)
    coupes: Tuple[float, ...] = ()

    def point(self, u: float, z: float, avance: float):
        from ladybug_geometry.geometry3d import Point3D

        nx, ny = self.normale
        tx, ty = -ny, nx
        return Point3D(self.plan_m * nx + u * tx + avance * nx, self.plan_m * ny + u * ty + avance * ny, z)


def facade_couverte(modele, orientation: str, niveaux: Sequence[int], rangs: Dict[str, int]) -> _Facade:
    """Les murs que la serre couvre : un seul plan, un rectangle plein. Lève ValueError en clair sinon."""
    faces, mitoyennes = [], 0
    for piece in modele.rooms:
        if rangs.get(piece.identifier) not in niveaux:
            continue
        for face in piece.faces:
            if face.type.name != "Wall" or abs(face.normal.z) > 1e-6 or secteur(face.azimuth) != orientation:
                continue
            if face.boundary_condition.name == "Outdoors":
                faces.append((piece, face))
            elif face.boundary_condition.name == "Adiabatic":
                mitoyennes += 1
    ou = f"façade {orientation}, niveaux {', '.join(str(n) for n in niveaux)}"
    if mitoyennes:
        raise ValueError(f"{ou} : mitoyenne ({combien(mitoyennes, 'mur', 'murs')} contre un voisin) ; une serre ne "
                         f"s'y accole pas")
    if not faces:
        raise ValueError(f"{ou} : aucun mur sur le dehors ; pas de place pour une serre")
    if any(rangs.get(p.identifier) is None for p, _f in faces) or len({rangs[p.identifier] for p, _f in faces}) != len(niveaux):
        raise ValueError(f"{ou} : un des niveaux n'a pas de mur sur cette façade")
    n0 = faces[0][1].normal
    normale = (n0.x, n0.y)
    plan = faces[0][1].geometry.vertices[0].x * n0.x + faces[0][1].geometry.vertices[0].y * n0.y
    facade = _Facade(faces=faces, normale=normale, plan_m=plan)
    tx, ty = -normale[1], normale[0]
    aire, us, zs, coupes = 0.0, [], [], set()
    for _piece, face in faces:
        sommets = face.geometry.vertices
        if face.normal.x * normale[0] + face.normal.y * normale[1] < 0.9999 or any(
                abs(p.x * normale[0] + p.y * normale[1] - plan) > 0.02 for p in sommets):
            raise ValueError(f"{ou} : en plusieurs plans (un décrochement) ; non traité, la serre veut une façade plane")
        u_face = sorted({round(p.x * tx + p.y * ty, 3) for p in sommets})
        z_face = sorted({round(p.z, 3) for p in sommets})
        if len(sommets) != 4 or len(u_face) != 2 or len(z_face) != 2:
            raise ValueError(f"{ou} : un mur n'est pas un rectangle (pignon, rampant) ; non traité")
        aire += face.area
        us += u_face
        zs += z_face
        coupes.update(z_face)
    facade.u, facade.z = (min(us), max(us)), (min(zs), max(zs))
    rectangle = (facade.u[1] - facade.u[0]) * (facade.z[1] - facade.z[0])
    if abs(aire - rectangle) > 0.01 * rectangle:
        raise ValueError(f"{ou} : les murs ne remplissent pas un rectangle ({aire:.1f} m² pour {rectangle:.1f}) ; "
                         f"niveaux de longueurs différentes, non traité")
    facade.coupes = tuple(sorted(coupes))
    return facade


def _verifier_la_place(modele, facade: _Facade, profondeur_m: float) -> None:
    """Refuse une serre qui entrerait dans une autre pièce du bâtiment (une aile en face, un retour)."""
    for piece in modele.rooms:
        for i in range(1, 5):
            for j in range(1, 5):
                for k in range(1, 4):
                    u = facade.u[0] + (facade.u[1] - facade.u[0]) * i / 5
                    z = facade.z[0] + (facade.z[1] - facade.z[0]) * j / 5
                    point = facade.point(u, z, profondeur_m * k / 4)
                    if piece.geometry.is_point_inside(point):
                        raise ValueError(f"pas la place : à {profondeur_m:g} m de la façade, la serre entrerait dans "
                                         f"la pièce « {piece.identifier} »")


@dataclass
class Parois:
    """Les constructions de la serre (Honeybee). `batir` les prend telles quelles : le banc du cas 960 donne les
    siennes. `vitrage` None : une paroi pleine."""
    vitrage_facade: Any
    vitrage_toit: Any
    ossature: Any
    toit: Any
    sol: Any
    part_vitree_facade: float = PART_VITREE
    part_vitree_cotes: float = PART_VITREE
    part_vitree_toit: float = PART_VITREE
    mur_facade: Any = None              # la partie pleine de la façade et des côtés ; l'ossature sinon


def parois(serre: Serre) -> Parois:
    """Les constructions de la serre, d'après ses réglages."""
    from honeybee_energy.construction.opaque import OpaqueConstruction
    from honeybee_energy.construction.window import WindowConstruction
    from honeybee_energy.construction.windowshade import WindowConstructionShade
    from honeybee_energy.material.glazing import EnergyWindowMaterialSimpleGlazSys
    from honeybee_energy.material.opaque import EnergyMaterial, EnergyMaterialNoMass
    from honeybee_energy.material.shade import EnergyWindowMaterialShade

    from rayflect import protections_solaires as ps

    u, g, tl = VITRAGES[serre.vitrage]
    vitrage = WindowConstruction(f"{PREFIXE}vitrage_{serre.vitrage}", [
        EnergyWindowMaterialSimpleGlazSys(f"{PREFIXE}verre_{serre.vitrage}", u, g, tl)])
    if serre.store_d_ete:
        toile = EnergyWindowMaterialShade(f"{PREFIXE}toile_claire", solar_transmittance=TOILE[0],
                                          solar_reflectance=TOILE[1], visible_transmittance=TOILE[0],
                                          visible_reflectance=TOILE[1])
        saison = ps._saison(f"{PREFIXE}store_tire", (ETE[0], 1), (ETE[-1], 30), 1.0, 0.0)
        vitrage = WindowConstructionShade(f"{PREFIXE}vitrage_store", vitrage, toile, "Exterior", "AlwaysOn",
                                          schedule=saison)
    ossature = OpaqueConstruction(f"{PREFIXE}ossature", [
        EnergyMaterialNoMass(f"{PREFIXE}profile", R_OSSATURE, "Smooth", 0.9, 0.5, 0.5)])
    toit = OpaqueConstruction(f"{PREFIXE}toit_opaque", [
        EnergyMaterialNoMass(f"{PREFIXE}panneau", R_TOIT_OPAQUE, "MediumSmooth", 0.9, 0.5, 0.5)])
    if serre.sol == "lourd":
        sol = OpaqueConstruction(f"{PREFIXE}dalle", [EnergyMaterial(
            f"{PREFIXE}beton", DALLE_M, hyp.BETON["k"], hyp.BETON["rho"], hyp.BETON["cp"], "MediumRough", 0.9,
            ABSORPTION_DU_SOL, ABSORPTION_DU_SOL)])
    else:
        sol = OpaqueConstruction(f"{PREFIXE}plancher_bois", [
            EnergyMaterialNoMass(f"{PREFIXE}vide_sous_plancher", R_SOUS_LE_BOIS, "MediumRough", 0.9, 0.5, 0.5),
            EnergyMaterial(f"{PREFIXE}bois", BOIS["epaisseur"], BOIS["k"], BOIS["rho"], BOIS["cp"], "MediumSmooth",
                           0.9, ABSORPTION_DU_SOL, ABSORPTION_DU_SOL)])
    part_toit = 0.0 if serre.toit == "opaque" else PART_VITREE * (1.0 - serre.part_opaque_du_toit)
    return Parois(vitrage, vitrage, ossature, toit, sol, part_vitree_toit=part_toit)


def _inverse(construction, suffixe: str = "_vers_la_serre"):
    """La même construction vue de l'autre côté : ses couches à l'envers (EnergyPlus le veut entre 2 zones)."""
    from honeybee_energy.construction.opaque import OpaqueConstruction
    from honeybee_energy.construction.window import WindowConstruction

    if not isinstance(construction, (OpaqueConstruction, WindowConstruction)):
        raise ValueError(f"la baie ou le mur de construction « {construction.identifier} » porte une protection ; "
                         f"non traité sous une serre")
    if len(construction.materials) == 1:
        return construction
    if isinstance(construction, OpaqueConstruction):
        return OpaqueConstruction(construction.identifier + suffixe, list(reversed(construction.materials)))
    return WindowConstruction(construction.identifier + suffixe, list(reversed(construction.materials)))


def batir(modele, facade: _Facade, profondeur_m: float, constructions: Parois, sol_au_niveau_du_terrain: bool,
          nom: str = f"{PREFIXE}0"):
    """Ajoute au modèle la zone de la serre devant `facade`, et en fait le voisin de ses murs et de ses baies.

    Les murs et les baies couverts gardent leur construction, posée sur eux (sinon Honeybee leur donnerait celle
    d'une paroi intérieure). Rend la pièce Honeybee de la serre."""
    from honeybee.aperture import Aperture
    from honeybee.boundarycondition import Ground, Outdoors
    from honeybee.door import Door
    from honeybee.face import Face
    from honeybee.facetype import face_types
    from honeybee.room import Room
    from honeybee_energy.lib.programtypes import plenum_program
    from ladybug_geometry.geometry3d import Face3D, Vector3D

    nx, ny = facade.normale
    vers = {"devant": Vector3D(nx, ny, 0), "dos": Vector3D(-nx, -ny, 0), "droite": Vector3D(-ny, nx, 0),
            "gauche": Vector3D(ny, -nx, 0), "haut": Vector3D(0, 0, 1), "bas": Vector3D(0, 0, -1)}

    def face3d(points, sens: str):
        geometrie = Face3D(points)
        return geometrie if geometrie.normal.dot(vers[sens]) > 0 else geometrie.flip()

    (u0, u1), (z0, z1), d = facade.u, facade.z, profondeur_m
    p = facade.point
    faces: List[Any] = []

    def ajouter(identifiant: str, geometrie, genre, construction, vitrage, part: float, limite=None):
        paroi = Face(identifiant, geometrie, genre, limite or Outdoors())
        if part > 0:
            paroi.apertures_by_ratio(part, 0.01)
            for k, baie in enumerate(paroi.apertures):
                baie.identifier = f"{identifiant}_vitre_{k}"
                baie.properties.energy.construction = vitrage
        paroi.properties.energy.construction = construction
        faces.append(paroi)

    pleine = constructions.mur_facade or constructions.ossature
    for k, (bas, haut) in enumerate(zip(facade.coupes, facade.coupes[1:])):
        ajouter(f"{nom}_devant_{k}", face3d([p(u0, bas, d), p(u1, bas, d), p(u1, haut, d), p(u0, haut, d)], "devant"),
                face_types.wall, pleine, constructions.vitrage_facade, constructions.part_vitree_facade)
        ajouter(f"{nom}_gauche_{k}", face3d([p(u0, bas, 0), p(u0, bas, d), p(u0, haut, d), p(u0, haut, 0)], "gauche"),
                face_types.wall, pleine, constructions.vitrage_facade, constructions.part_vitree_cotes)
        ajouter(f"{nom}_droite_{k}", face3d([p(u1, bas, 0), p(u1, bas, d), p(u1, haut, d), p(u1, haut, 0)], "droite"),
                face_types.wall, pleine, constructions.vitrage_facade, constructions.part_vitree_cotes)
    toit = constructions.toit if constructions.part_vitree_toit < PART_VITREE else constructions.ossature
    ajouter(f"{nom}_toit", face3d([p(u0, z1, 0), p(u1, z1, 0), p(u1, z1, d), p(u0, z1, d)], "haut"),
            face_types.roof_ceiling, toit, constructions.vitrage_toit, constructions.part_vitree_toit)
    ajouter(f"{nom}_sol", face3d([p(u0, z0, 0), p(u1, z0, 0), p(u1, z0, d), p(u0, z0, d)], "bas"),
            face_types.floor, constructions.sol, None, 0.0,
            Ground() if sol_au_niveau_du_terrain else Outdoors(sun_exposure=False, wind_exposure=False))
    dos = []
    for k, (piece, face) in enumerate(facade.faces):
        mur = face.properties.energy.construction
        face.properties.energy.construction = mur
        arriere = Face(f"{nom}_dos_{k}", face.geometry.flip(), face_types.wall)
        arriere.properties.energy.construction = _inverse(mur)
        for j, baie in enumerate(face.apertures):
            verre = baie.properties.energy.construction
            baie.properties.energy.construction = verre
            baie.properties.energy.vent_opening = None
            baie.is_operable = False        # elle donne sur la serre : ses ouvrants sont retirés (retoucher)
            vue = Aperture(f"{nom}_dos_{k}_baie_{j}", baie.geometry.flip())
            vue.properties.energy.construction = _inverse(verre)
            arriere.add_aperture(vue)
        for j, porte in enumerate(face.doors):
            bois = porte.properties.energy.construction
            porte.properties.energy.construction = bois
            vue = Door(f"{nom}_dos_{k}_porte_{j}", porte.geometry.flip())
            vue.properties.energy.construction = _inverse(bois)
            arriere.add_door(vue)
        dos.append((face, arriere))
        faces.append(arriere)
    serre = Room(nom, faces)
    serre.exclude_floor_area = True
    energie = serre.properties.energy
    energie.program_type = plenum_program
    energie.hvac = None
    energie.setpoint = None
    for face, arriere in dos:
        face.set_adjacency(arriere)
    modele.add_room(serre)
    return serre


def _saison(nom: str, mois: Sequence[int]) -> str:
    """Un planning qui vaut 1 les mois donnés, 0 les autres."""
    valeurs = []
    for m in range(1, 13):
        jours = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)[m - 1]
        valeurs.append(f"Through: {m}/{jours}, For: AllDays, Until: 24:00, {1 if m in mois else 0}")
    # Une ligne par mois : EnergyPlus coupe les lignes trop longues (mesuré le 16/12/2026).
    return f"Schedule:Compact,\n  {nom}, ,\n  " + ",\n  ".join(valeurs) + ";\n\n"


def _mois_en_clair(mois: Sequence[int]) -> str:
    if tuple(mois) == MOIS:
        return "toute l'année"
    noms = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
            "novembre", "décembre")
    return "en " + ", ".join(noms[m - 1] for m in mois)


def poser(modele, fiche: Serre, contexte: dict) -> str:
    """Accole la serre au modèle. Rend le texte à ajouter au fichier d'EnergyPlus."""
    from honeybee_energy.load.infiltration import Infiltration

    from rayflect.trombe import suivre_le_soleil_dedans

    suivre_le_soleil_dedans(contexte["reglages"])
    rendu = contexte.get("rendu")
    rangs = {piece: e[0] for piece, e in getattr(rendu, "etiquettes", {}).items()}
    facade = facade_couverte(modele, fiche.orientation, fiche.niveaux, rangs)
    _verifier_la_place(modele, facade, fiche.profondeur_m)
    exposees = {p.identifier: p.exposed_area for p, _f in facade.faces}
    couvertes = [baie.identifier for _p, f in facade.faces for baie in f.apertures]
    au_sol = facade.z[0] <= getattr(rendu, "z_du_sol_m", 0.0) + 0.05
    serre = batir(modele, facade, fiche.profondeur_m, parois(fiche), au_sol)
    longueur, hauteur = facade.u[1] - facade.u[0], facade.z[1] - facade.z[0]
    volume = longueur * hauteur * fiche.profondeur_m
    serre.properties.energy.absolute_infiltration(fiche.infiltration_vol_h * volume / 3600.0)
    # Les fuites des pièces s'écrivent par m² de paroi extérieure : la façade couverte n'en est plus une. Le débit
    # par m² est relevé pour que chaque pièce garde les mêmes fuites (voir l'en-tête).
    for piece in {p.identifier: p for p, _f in facade.faces}.values():
        fuites, reste = piece.properties.energy.infiltration, piece.exposed_area
        if fuites is None:
            continue
        if reste < 1e-6:
            raise ValueError(f"la pièce « {piece.identifier} » n'aurait plus aucune paroi sur le dehors ; non traité")
        piece.properties.energy.infiltration = Infiltration(
            f"infiltration_{piece.identifier}", fuites.flow_per_exterior_area * exposees[piece.identifier] / reste,
            fuites.schedule)
    texte = _saison(f"{PREFIXE}saison_de_chauffe", SAISON_DE_CHAUFFE)
    if fiche.ouverture_c is not None:
        texte += _saison(f"{PREFIXE}ouverture", fiche.mois_d_ouverture)
    vitree = sum(b.area for f in serre.faces if f.identifier.startswith(f"{serre.identifier}_devant")
                 for b in f.apertures)
    if fiche.ouverture_c is not None:
        nx, ny = facade.normale
        azimut = round(math.degrees(math.atan2(nx, ny)) % 360.0, 1) % 360.0
        texte += ("ZoneVentilation:WindandStackOpenArea,\n"
                  f"  {serre.identifier}_ouverte, {serre.identifier}, {fiche.part_ouvrante * vitree:.4f}, {PREFIXE}ouverture, "
                  f"{EFFICACITE_DU_VENT_UNE_FACADE:g}, {azimut:.1f}, {hauteur:.3f}, {COEFFICIENT_DE_TIRAGE:.4f}, "
                  f"{fiche.ouverture_c:g}, , 100, , 0, , -100, , 100, , 40;\n\n")
    pieces = sorted({p.identifier for p, _f in facade.faces})
    if fiche.echange == "prechauffage":
        texte += f"Schedule:Constant,\n  {PREFIXE}prechauffage_jusqu_a, , {fiche.prechauffage_jusqu_a_c:g};\n\n"
        for k, piece in enumerate(pieces):
            texte += (f"ZoneCrossMixing,\n  {serre.identifier}_porte_{k}, {piece}, {PREFIXE}saison_de_chauffe, "
                      f"Flow/Zone, {fiche.debit_m3_h / 3600.0:.6f}, , , , {serre.identifier}, "
                      f"{fiche.ecart_minimal_k:g}, , , {PREFIXE}prechauffage_jusqu_a;\n\n")
    texte += _sorties(serre, facade)
    contexte.setdefault("serres", {})[contexte.get("scenario")] = {
        "zone": serre.identifier, "pieces": pieces, "baies_couvertes": couvertes,
        "dos": [f.identifier for f in serre.faces if "_dos_" in f.identifier],
        "baies_du_dos": [b.identifier for f in serre.faces if "_dos_" in f.identifier for b in f.apertures],
        "faces_des_pieces": [f.identifier for _p, f in facade.faces],
        "aire_m2": round(longueur * fiche.profondeur_m, 1), "vitrage_m2": round(sum(
            b.area for f in serre.faces if "_dos_" not in f.identifier for b in f.apertures), 1)}
    dire = contexte.setdefault("a_dire", [])
    toit = ("toit opaque" if fiche.toit == "opaque" else "toit vitré" if not fiche.part_opaque_du_toit
            else f"toit vitré, opaque sur {100 * fiche.part_opaque_du_toit:.0f} %")
    dire.append(f"serre sur la façade {fiche.orientation}, niveaux {', '.join(str(n) for n in fiche.niveaux)} : "
                f"{longueur:.1f} × {fiche.profondeur_m:g} m, {hauteur:.1f} m de haut, vitrage {fiche.vitrage}, {toit}, "
                f"sol {fiche.sol}, {fiche.infiltration_vol_h:g} vol/h de fuites ; ni chauffée ni climatisée, hors des m² "
                f"chauffés")
    dire.append(f"serre : {combien(len(couvertes), 'baie donne', 'baies donnent')} sur la serre, plus sur le dehors ; "
                + ("portes fermées toute l'année, ces baies ne s'ouvrent plus" if fiche.echange == "aucun" else
                   f"d'octobre à avril, {fiche.debit_m3_h:g} m³/h échangés avec chaque pièce quand la serre est plus "
                   f"chaude de {fiche.ecart_minimal_k:g} K et la pièce sous {fiche.prechauffage_jusqu_a_c:g} °C (borne "
                   f"haute) ; ces baies ne s'ouvrent plus sur le dehors"))
    if fiche.ouverture_c is not None:
        dire.append(f"serre ouverte sur le dehors {_mois_en_clair(fiche.mois_d_ouverture)} au-dessus de "
                    f"{fiche.ouverture_c:g} °C, quand "
                    f"il fait plus frais dehors : {fiche.part_ouvrante * vitree:.1f} m² d'ouvrants")
    if fiche.store_d_ete:
        dire.append("serre : store extérieur en toile claire tiré de mai à septembre sur tout le vitrage")
    dire.append("serre : la place devant la façade n'est pas vérifiée ; la lumière des pièces passe 2 vitrages "
                "(EnergyPlus) ; les fuites et les ponts de la façade couverte restent comptés vers le dehors")
    return texte


def _sorties(serre, facade: _Facade) -> str:
    """Les sorties horaires du bilan de la serre : ses parois, ses baies, et les 2 faces de la façade couverte.

    EnergyPlus ne rend pas « Surface Window Heat Gain » pour une baie entre 2 zones (mesuré le 16/12/2026) : ces baies
    se comptent par leur face, convection et rayonnement de grande longueur d'onde, plus le soleil qui les traverse."""
    def sortie(cle: str, nom: str) -> str:
        return f"Output:Variable,\n  {cle}, {nom}, Hourly;\n\n"

    pieces = sorted({p.identifier for p, _f in facade.faces})
    lignes = [sortie(serre.identifier, nom) for nom in (T_AIR, T_RESSENTIE) + AIR + MELANGE]
    lignes += [sortie(zone, nom) for zone in [serre.identifier] + pieces for nom in SOLEIL_PAR_LES_BAIES_INTERIEURES]
    lignes += [sortie(piece, nom) for piece in pieces for nom in MELANGE]
    for face in serre.faces:
        lignes.append(sortie(face.identifier, CONDUCTION))
        for baie in face.apertures:
            noms = FACE_DE_BAIE_INTERIEURE if "_dos_" in face.identifier else (BAIE_GAIN, BAIE_PERTE, BAIE_SOLEIL)
            lignes += [sortie(baie.identifier, nom) for nom in noms]
    for _piece, face in facade.faces:
        lignes.append(sortie(face.identifier, CONDUCTION))
        lignes += [sortie(baie.identifier, nom) for baie in face.apertures for nom in FACE_DE_BAIE_INTERIEURE]
    return "".join(lignes)


def retoucher(texte: str, fiche: Serre, contexte: dict) -> str:
    """Retire les ouvrants des baies couvertes : ils ouvriraient sur la serre, pas sur le dehors (voir l'en-tête)."""
    pose = contexte.get("serres", {}).get(contexte.get("scenario"), {})
    retires = 0
    for baie in pose.get("baies_couvertes", []):
        objet = re.compile(r"ZoneVentilation:WindandStackOpenArea,\s*\n\s*ouvrant_" + re.escape(baie)
                           + r"\s*,.*?;[^\n]*\n", re.DOTALL)
        texte, n = objet.subn("", texte, count=1)
        retires += n
    if retires:
        contexte.setdefault("a_dire", []).append(
            f"serre : {combien(retires, 'ouvrant retiré', 'ouvrants retirés')} sur la façade couverte")
    return texte


def _somme(annee, nom: str, cles: Sequence[str], mois: Optional[Sequence[int]] = None) -> float:
    """La somme sur l'année (ou sur ces mois) d'une sortie, pour ces surfaces ou ces zones, en kWh."""
    voulues = {c.upper() for c in cles}
    total = 0.0
    for serie in annee.data_collections_by_output_name(nom):
        if _cle(serie) not in voulues:
            continue
        if mois is None:
            total += sum(serie.values)
        else:
            total += sum(v for t, v in zip(serie.datetimes, serie.values) if t.month in mois)
    return total


def _cle(serie) -> str:
    """La surface, la zone ou le « System » d'une sortie : une ventilation ou un échange d'air arrive sous ce dernier."""
    donnees = serie.header.metadata
    return str(donnees.get("Surface", donnees.get("Zone", donnees.get("System", "")))).upper()


def _serie(annee, nom: str, zone: str) -> List[float]:
    for serie in annee.data_collections_by_output_name(nom):
        if _cle(serie) == zone.upper():
            return list(serie.values)
    raise ValueError(f"serre : « {nom} » n'est pas rendu pour la zone {zone}")


def bilan(annee, pose: dict, mois: Optional[Sequence[int]] = None) -> Dict[str, int]:
    """Le bilan d'énergie de la serre, en kWh, sur l'année ou sur ces mois : son air et les faces de ses parois.

    soleil entré = perdu par le vitrage + perdu par l'air du dehors + parois et sol (pertes et stock)
                   + cédé au logement (mur et baies du fond, air) + écart.
    Chaque terme est compté du côté de la serre : une baie du fond par sa face côté serre (convection, grande longueur
    d'onde), moins le soleil qui la traverse. L'écart dit ce qui n'est pas compté : surtout le soleil que les verres des
    baies du fond absorbent, qu'EnergyPlus ne rend pas pour une baie entre 2 zones (mesuré le 17/12/2026) ; de 4 à 7 %
    du soleil entré sur les études essayées [M]. Ce que reçoivent les pièces, de leur côté,
    est rendu à part : la différence avec le cédé est ce que le mur du fond a stocké."""
    zone = pose["zone"]
    faces = _noms_des_faces(annee, zone)
    fenetres_ext = [n for n in faces if "_VITRE_" in n]
    opaques_ext = [n for n in faces if "_VITRE_" not in n and "_DOS_" not in n]
    dos = [d.upper() for d in pose["dos"]]
    baies_du_dos = [b.upper() for b in pose["baies_du_dos"]]
    soleil = _somme(annee, BAIE_SOLEIL, fenetres_ext, mois)
    vitrage = _somme(annee, BAIE_GAIN, fenetres_ext, mois) - _somme(annee, BAIE_PERTE, fenetres_ext, mois) - soleil
    parois_et_sol = _somme(annee, CONDUCTION, opaques_ext, mois)
    air = sum(signe * _somme(annee, nom, [zone], mois) for nom, signe in zip(AIR, (1, -1, 1, -1)))
    passe = sum(_somme(annee, nom, pose["pieces"], mois) for nom in SOLEIL_PAR_LES_BAIES_INTERIEURES)
    vers_le_logement = (_somme(annee, CONDUCTION, dos, mois)
                        + sum(_somme(annee, nom, baies_du_dos, mois) for nom in FACE_DE_BAIE_INTERIEURE) - passe)
    melange = _somme(annee, MELANGE[0], [zone], mois) - _somme(annee, MELANGE[1], [zone], mois)
    murs = [f.upper() for f in pose["faces_des_pieces"]]
    baies = [b.upper() for b in pose["baies_couvertes"]]
    recu = (_somme(annee, CONDUCTION, murs, mois) + passe
            + sum(_somme(annee, nom, baies, mois) for nom in FACE_DE_BAIE_INTERIEURE))
    recu_air = sum(_somme(annee, MELANGE[0], [p], mois) - _somme(annee, MELANGE[1], [p], mois) for p in pose["pieces"])
    rendu = {"soleil_entre_kwh": soleil, "perdu_par_le_vitrage_kwh": -vitrage, "perdu_par_l_air_du_dehors_kwh": -air,
             "parois_et_sol_kwh": -parois_et_sol, "cede_au_logement_par_les_parois_kwh": -vers_le_logement,
             "cede_au_logement_par_l_air_kwh": -melange}
    ecart = soleil + vitrage + air + parois_et_sol + vers_le_logement + melange
    rendu = {cle: round(v) for cle, v in rendu.items()}
    rendu.update(ecart_kwh=round(ecart), soleil_passe_aux_pieces_kwh=round(passe),
                 recu_par_les_pieces_par_les_parois_kwh=round(recu), recu_par_les_pieces_par_l_air_kwh=round(recu_air))
    return rendu


def _noms_des_faces(annee, zone: str) -> List[str]:
    """Les surfaces de la serre qui ont une sortie : leur nom commence par celui de la zone."""
    noms = set()
    for nom in (CONDUCTION, BAIE_GAIN, FACE_DE_BAIE_INTERIEURE[0]):
        for serie in annee.data_collections_by_output_name(nom):
            surface = str(serie.header.metadata.get("Surface", "")).upper()
            if surface.startswith(zone.upper() + "_"):
                noms.add(surface)
    return sorted(noms)


def temperatures(valeurs: Sequence[float], instants: Sequence[Any]) -> Dict[str, Any]:
    """Ce que dit la température d'une serre, à toute heure : la serre se vit aussi le soir et le week-end."""
    hiver = [t for t, i in zip(valeurs, instants) if i.month in SAISON_DE_CHAUFFE]
    return {"max_c": round(max(valeurs), 1), "min_c": round(min(valeurs), 1),
            "moyenne_c": round(sum(valeurs) / len(valeurs), 1),
            "moyenne_en_saison_de_chauffe_c": round(sum(hiver) / len(hiver), 1) if hiver else None,
            "heures_au_dessus_de_26": sum(1 for t in valeurs if t > SEUIL_C),
            "heures_au_dessus_de_35": sum(1 for t in valeurs if t > 35.0),
            "heures_au_dessus_de_40": sum(1 for t in valeurs if t > 40.0),
            "degres_heures_au_dessus_de_26": round(sum(max(0.0, t - SEUIL_C) for t in valeurs)),
            "heures_sous_5": sum(1 for t in valeurs if t < 5.0)}


def lire(annee, fiche: Serre, contexte: dict) -> Dict[str, Any]:
    """La température de la serre et son bilan d'énergie, sur l'année et d'octobre à avril."""
    pose = contexte.get("serres", {}).get(contexte.get("scenario"))
    if pose is None:
        raise ValueError("serre : rien de posé pour ce scénario")
    ressentie = annee.data_collections_by_output_name(T_RESSENTIE)
    serie = next((s for s in ressentie if str(s.header.metadata.get("Zone", "")).upper() == pose["zone"].upper()), None)
    if serie is None:
        raise ValueError(f"serre : « {T_RESSENTIE} » n'est pas rendu pour la zone {pose['zone']}")
    lu = {"aire_m2": pose["aire_m2"], "vitrage_m2": pose["vitrage_m2"], "pieces": pose["pieces"],
          "echange": fiche.echange, "ouverture_c": fiche.ouverture_c,
          "temperature": temperatures(list(serie.values), list(serie.datetimes)),
          "bilan_annee": bilan(annee, pose), "bilan_saison_de_chauffe": bilan(annee, pose, SAISON_DE_CHAUFFE)}
    if fiche.ouverture_c is not None and fiche.echange == "prechauffage":
        lu["ouverte_en_prechauffant"] = ouverte_en_prechauffant(
            _serie(annee, AIR[3], pose["zone"]), _serie(annee, MELANGE[1], pose["zone"]))
    return lu


def ouverte_en_prechauffant(perdu_dehors: Sequence[float], cede_aux_pieces: Sequence[float]) -> Dict[str, Any]:
    """Les heures où la serre s'ouvre sur le dehors pendant qu'elle chauffe les pièces par l'air, et ce qu'elle perd
    alors par l'ouverture (kWh)."""
    heures = [(v, m) for v, m in zip(perdu_dehors, cede_aux_pieces) if v > 1e-3 and m > 1e-3]
    return {"heures": len(heures), "perdu_dehors_kwh": round(sum(v for v, _m in heures)),
            "cede_aux_pieces_kwh": round(sum(m for _v, m in heures))}


def dire(lu: Dict[str, Any]) -> List[str]:
    t = lu["temperature"]

    def bilan_en_clair(quand: str, b: Dict[str, int]) -> str:
        return (f"{quand} : soleil entré {b['soleil_entre_kwh']} kWh = perdu par le vitrage {b['perdu_par_le_vitrage_kwh']}"
                f" + par l'air du dehors {b['perdu_par_l_air_du_dehors_kwh']} + parois et sol {b['parois_et_sol_kwh']}"
                f" + cédé au logement {b['cede_au_logement_par_les_parois_kwh']} par les parois et "
                f"{b['cede_au_logement_par_l_air_kwh']} par l'air + écart {b['ecart_kwh']} ; les pièces reçoivent "
                f"{b['recu_par_les_pieces_par_les_parois_kwh']} kWh par les parois (soleil passé "
                f"{b['soleil_passe_aux_pieces_kwh']}) et {b['recu_par_les_pieces_par_l_air_kwh']} par l'air")

    return [
        f"{lu['aire_m2']:g} m² au sol, {lu['vitrage_m2']:g} m² de vitrage ; échange d'air avec les pièces : {lu['echange']}",
        f"température ressentie : de {t['min_c']:g} à {t['max_c']:g} °C, {t['moyenne_en_saison_de_chauffe_c']} °C en "
        f"moyenne d'octobre à avril ; {t['heures_au_dessus_de_26']} h au-dessus de 26 °C, {t['heures_au_dessus_de_35']} h "
        f"au-dessus de 35 °C, {t['degres_heures_au_dessus_de_26']} °C.h au-dessus de 26 °C (à toute heure, pas le DH "
        f"des pièces)",
        bilan_en_clair("d'octobre à avril", lu["bilan_saison_de_chauffe"]),
        bilan_en_clair("sur l'année", lu["bilan_annee"]),
        "la serre n'est ni chauffée ni climatisée ; ses heures ne comptent pas dans celles des pièces"] + _alertes(lu)


def _alertes(lu: Dict[str, Any]) -> List[str]:
    lignes = []
    t = lu["temperature"]
    if lu.get("ouverture_c") is None and t.get("heures_au_dessus_de_40", 0) > 0:
        lignes.append(f"ATTENTION : sans ouverture, la serre dépasse 40 °C pendant {t['heures_au_dessus_de_40']} h ; "
                      "à ajouter : des ouvrants automatiques (ouverture_c, 26 °C par exemple), puis un store "
                      "(store_d_ete) ou une part de toit opaque (part_opaque_du_toit)")
    ouverte = lu.get("ouverte_en_prechauffant")
    if ouverte and ouverte["heures"]:
        lignes.append(f"la serre s'ouvre sur le dehors pendant qu'elle préchauffe les pièces {ouverte['heures']} h "
                      f"dans l'année : {ouverte['perdu_dehors_kwh']} kWh perdus dehors à ces heures, "
                      f"{ouverte['cede_aux_pieces_kwh']} kWh donnés aux pièces ; un ouvrant à thermostat fait de même, "
                      "un seuil d'ouverture plus haut garderait plus de chaleur")
    return lignes


def declarer() -> None:
    extensions.enregistrer(NOM, Serre, poser, retoucher, lire)


declarer()

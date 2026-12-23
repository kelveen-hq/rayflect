"""Ce que le bâtiment échange avec le dehors par ses parois : le sol sous le plancher, le vent sur les façades.

3 réglages qu'EnergyPlus prend par défaut sans le dire, et qui pèsent sur le résultat. Ils sont ici nommés,
réglables depuis le fichier d'étude, et rappelés dans les hypothèses du compte rendu.

LE SOL. Le plancher du niveau le plus bas échange avec un sol dont la température se donne mois par mois.
C'est la température SOUS LA DALLE, que le bâtiment réchauffe : pas celle du terrain nu. La documentation
d'EnergyPlus le dit ainsi [S : Input Output Reference 23.2, Site:GroundTemperature:BuildingSurface] : les
températures de sol non perturbé « are too extreme for the soil under a conditioned building », et faute de
mieux « for typical commercial buildings in the USA, a reasonable default value is 2 °C less than the average
indoor space temperature ». Sans rien donner, EnergyPlus prend 18 °C toute l'année [S : son fichier de
définition, valeur par défaut de chaque mois], ce qui revient à cette règle pour un local tenu vers 20 °C.
Le calcul juste est celui d'un préprocesseur de dalle (Kiva) ou de la norme ISO 13370 ; il n'est pas fait ici.

LE DÉFAUT, DEPUIS LE 19/12/2026 : une étude sans [sol] ni [local_sous_le_plancher] pose son plancher bas sur
terre-plein avec le Ue de la 3CL (rayflect.hypotheses.ue_terre_plein : tableau selon Upb et 2S/P, S l'aire du plancher
bas, P le pied des murs sur le dehors ou une pièce non chauffée, les mitoyennetés exclues) contre la loi `air_amorti`.
Upb est le U de la dalle seule, celui de la période, de `u_plancher` ou de la paroi donnée : il passe par le tableau
dans tous les cas. Le Ue est posé par une couche sans masse côté sol (`poser_le_terre_plein`). Pourquoi : face au sol
calculé par Kiva sur 18 cas, Upb contre 18 °C sous-estimait le chauffage de 13 % et le froid de 24 % ; ce couple
ramène l'écart à 7 et 13 % (verification/plancher_bas/LISEZMOI.md). Le compte rendu dit le Ue retenu et sa source.
L'ANCIEN CALCUL (Upb contre 18 °C) : `[sol] loi = "constante"`, qui rend le même fichier d'EnergyPlus qu'avant.
Une étude qui donne [sol] ou [local_sous_le_plancher] garde exactement son calcul : Upb contre la température donnée.
Limites : le tableau « vide sanitaire » ou « sous-sol non chauffé » de la 3CL n'est pas pris par défaut, un tel
plancher se donne par [local_sous_le_plancher] ; le tableau est lu pour le plancher bas entier, pas pièce par pièce.

3 façons de régler cette température, dans la table [sol] (le Ue n'est alors pas posé) :
  - `temperatures_c` : 12 valeurs, de janvier à décembre, quand on les connaît ;
  - `loi = "constante"` : une seule valeur toute l'année, `temperature_c` (18 °C si elle n'est pas donnée) ;
  - `loi = "air_amorti"` : la moyenne annuelle de l'air, plus une part de l'écart du mois précédent à cette
    moyenne. Le sol suit l'air avec du retard et moins d'ampleur. C'est plus froid l'hiver que la règle
    d'EnergyPlus : à réserver à un petit bâtiment ou à un plancher mal couplé au local.

LE VENT SUR LES PAROIS. L'échange par convection entre une paroi et l'air du dehors dépend du vent.
`convection_exterieure` choisit la loi :
  - "energyplus" : celle que prend EnergyPlus par défaut ;
  - "iso_6946" : h = 4 + 4 v, en W/m².K, v étant le vent près de la paroi [S : NF EN ISO 6946, annexe sur les
    résistances superficielles]. Le vent du fichier météo, mesuré à 10 m en terrain dégagé, est ramené à la
    mi-hauteur du bâtiment pour les murs et les vitrages, et à sa hauteur pour le toit.

LE TERRAIN pèse autant que la loi. `terrain` dit ce qui freine le vent autour du bâtiment : en ville dense
(« City », le défaut d'EnergyPlus) le vent à 19 m est 2 fois plus faible qu'en terrain dégagé (« Country »),
et h = 4 + 4 v passe de 18 à 11 W/m².K pour un vent de 3 m/s à la station. Les parois ensoleillées sont alors
plus chaudes et le besoin de froid monte : sur un immeuble de bureaux à Bordeaux, plusieurs mégawattheures
par an. Le terrain vaut aussi pour la loi d'EnergyPlus.

UN LOCAL SOUS LE PLANCHER (cave, vide sanitaire, parking) n'est pas du sol : la table [local_sous_le_plancher] dit
sa température, et le plancher bas échange alors avec l'air de ce local au lieu du sol (EnergyPlus :
SurfaceProperty:OtherSideCoefficients, la température de l'air de l'autre côté et un coefficient d'échange). 3 façons
de donner cette température, une seule à la fois :
  - `temperature_c` : une constante ;
  - `temperatures_c` : 12 valeurs, de janvier à décembre (ou, depuis Python, 8 760 valeurs heure par heure) ;
  - `fichier` et `colonne` : 8 760 heures lues dans un fichier (une ligne d'en-tête, virgule ou point-virgule, heure
    normale du lieu, celle de la météo : le même format que l'élément `apport_horaire`, rayflect.apports).
`nom` dit ce qu'est le local, pour le compte rendu. `resistance_superficielle_m2k_w` est la résistance d'échange
sous le plancher : sans elle, 0,04 m².K/W, celle que Rayflect retire déjà du U donné pour construire la paroi
(rayflect.hypotheses, R_SURFACES = Rsi 0,13 + Rse 0,04) [D : le plancher garde ainsi le U donné, à l'échange
intérieur d'EnergyPlus près]. Le sol sous la dalle ([sol]) n'a plus d'objet : les 2 tables ensemble sont refusées.
À DÉFAUT DE TEMPÉRATURE, un coefficient de réduction conventionnel (le b de la 3CL-DPE ou des règles Th-bât) n'est pas
proposé : sa table n'est pas dans ce dépôt, et elle ne s'invente pas.
Les ponts de pied de mur d'un plancher posé sur un local comptent comme « plancher bas / mur » (rayflect.ponts_thermiques).

L'ALBÉDO DU SOL est la part du soleil que le sol renvoie vers les façades. EnergyPlus la prend à 0,2, toute l'année
[S : son fichier de définition, objet Site:GroundReflectance, 12 valeurs mensuelles de 0 à 1, 0,2 par défaut ;
la documentation en ligne ne cite pas ce défaut], sans que Rayflect écrive rien. `albedo_du_sol`, dans [lieu],
le règle d'une seule valeur pour les 12 mois. Sans la clé, le fichier d'EnergyPlus reste ce qu'il était. La neige
au sol, qu'EnergyPlus lit dans la météo, multiplie cette valeur par un modificateur qui vaut 1 par défaut.

L'ALBÉDO DU SOL HEURE PAR HEURE (`albedo_du_sol_horaire` dans [lieu]) : une série mesurée, quand la neige vient et
s'en va. 2 façons :
  - `albedo_du_sol_horaire = { fichier = "albedo.csv", colonne = "albedo" }`, lu comme un apport horaire
    (rayflect.apports : en-tête, 8 760 lignes, heure normale, la ligne k finit à k heures) ;
  - `albedo_du_sol_horaire = "meteo"` : la colonne « albedo » du fichier météo (rayflect.io.meteo_mesuree l'écrit
    quand la station la mesure) ; une heure sans valeur (999) est refusée.
CE QU'ENERGYPLUS 25.2 SAIT FAIRE, lu dans sa documentation installée (Energy+.idd, Input Output Reference) et mesuré :
  - Site:GroundReflectance : 12 valeurs mensuelles, pas plus fin [S : IDD, 12 champs « Month ... Ground Reflectance »] ;
  - la neige du fichier météo (« Snow Depth » > 0) ne fait que multiplier cette valeur mensuelle par
    Site:GroundReflectance:SnowModifier, 1 par défaut [S : Input Output Reference, RunPeriod, « Use Weather File Snow
    Indicators », et Site:GroundReflectance:SnowModifier] : un seul facteur pour tout l'hiver, pas un albédo mesuré ;
  - la colonne d'albédo du fichier météo n'est pas lue pour le soleil des parois : MESURÉ le 12/12/2026 sur la météo
    de Denver, la colonne mise à 0,2 puis à 0,9, le même chauffage et le même froid au kWh près (aucune mention de
    ce champ dans la documentation installée) ;
  - SurfaceProperty:GroundSurfaces porte un planning de réflectance du sol, rattaché à chaque paroi extérieure par
    SurfaceProperty:LocalEnvironment ; il prend le pas sur Site:GroundReflectance pour le soleil réfléchi vers cette
    paroi [S : Input Output Reference, SurfaceProperty:GroundSurfaces, champ « Ground Surface 1 Reflectance Schedule
    Name » ; Engineering Reference, « Solar Radiation Reflected from Multiple Ground Surfaces »]. C'EST LA VOIE
    RETENUE : un planning, un sol par inclinaison au facteur de vue (1 − cos β) / 2, pour toutes les parois
    extérieures, leurs baies et leurs portes (la voie de verification/maisons_jumelles_chauffe.py).
CE QUI SUIT LA SÉRIE : le soleil sur les murs, toits, baies et portes extérieurs, donc le besoin, la température, et
le capteur solaire à air (il lit le soleil des murs dans les sorties d'EnergyPlus). CE QUI GARDE LA CONSTANTE
(`albedo_du_sol`, ou 0,2) : la lumière du jour (rayflect.lumiere, Site:GroundReflectance et son modificateur de
neige pour l'éclairage), et le photovoltaïque (Generator:PVWatts n'est pas une paroi : non vérifié).
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Any, List, Optional, Sequence, Tuple

from rayflect import apports

LOIS_DU_SOL = ("constante", "air_amorti")
CONVECTIONS = ("energyplus", "iso_6946")
TERRAIN_PAR_DEFAUT = "City"                 # celui que Honeybee donne à EnergyPlus
TEMPERATURE_DU_SOL_PAR_DEFAUT_C = 18.0      # [S] ce qu'EnergyPlus prend quand rien n'est donné
AMORTISSEMENT_DU_SOL = 0.4                  # [H] part de l'écart de l'air que le sol sous la dalle garde
RETARD_DU_SOL_MOIS = 1                      # [H] le sol suit l'air avec un mois de retard
ALBEDO_DU_SOL_PAR_DEFAUT = 0.2              # [S] ce qu'EnergyPlus prend quand Site:GroundReflectance est absent
CLES_DU_LOCAL = ("nom", "temperature_c", "temperatures_c", "fichier", "colonne", "resistance_superficielle_m2k_w")
# [D] la résistance d'échange sous le plancher : le Rse que hypotheses.R_SURFACES compte déjà dans le U donné.
RESISTANCE_SOUS_LE_PLANCHER_M2K_W = 0.04
TEMPERATURES_D_UN_LOCAL_C = (-30.0, 50.0)   # au-delà, une erreur d'unité ou de colonne plutôt qu'un local
RESISTANCE_D_UN_LOCAL_M2K_W = (0.0, 1.0)    # exclue en bas : 0 imposerait la température à la face du plancher
HEURES_DE_L_ANNEE = 8760
PLANNING_DU_LOCAL = "local_sous_le_plancher"
FIN_DES_MOIS = ("1/31", "2/29", "3/31", "4/30", "5/31", "6/30", "7/31", "8/31", "9/30", "10/31", "11/30", "12/31")
JOURS_PAR_MOIS = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)

# LE VENT SELON LA HAUTEUR : v(z) = v_météo × (δ_météo / z_météo)^α_météo × (z / δ)^α.
# La station météo est en terrain dégagé, à 10 m. Chaque terrain a son exposant et sa couche limite.
# [S : EnergyPlus, Engineering Reference 23.2, « Local Wind Speed Calculation », tableau repris de l'ASHRAE
# Handbook of Fundamentals 2005 ; les noms sont ceux du champ Terrain de l'objet Building.]
Z_METEO_M, ALPHA_METEO, DELTA_METEO_M = 10.0, 0.14, 270.0
TERRAINS = {"Country": (0.14, 270.0), "Suburbs": (0.22, 370.0), "City": (0.33, 460.0), "Ocean": (0.10, 210.0),
            "Urban": (0.22, 370.0)}
H_SANS_VENT, H_PAR_M_S = 4.0, 4.0           # [S] NF EN ISO 6946 : h = 4 + 4 v
HAUTEUR_MIN_M = 1.0                         # en dessous, le profil du vent n'a plus de sens


@dataclass(frozen=True)
class Sol:
    """La température du sol sous le plancher, mois par mois, et d'où elle vient."""
    temperatures_c: Tuple[float, ...]
    origine: str
    a_demander: Optional[str] = None


def _moyennes_par_mois(valeurs: Sequence[float]) -> List[float]:
    mois, debut = [], 0
    for jours in JOURS_PAR_MOIS:
        tranche = valeurs[debut:debut + 24 * jours]
        mois.append(sum(tranche) / len(tranche))
        debut += 24 * jours
    return mois


def sol(epw, temperatures_c: Optional[Sequence[float]] = None, loi: Optional[str] = None,
        temperature_c: Optional[float] = None) -> Sol:
    """Le sol de l'étude. Lève ValueError en disant ce qui ne va pas dans le réglage."""
    if temperatures_c is not None:
        if loi is not None or temperature_c is not None:
            raise ValueError("donner temperatures_c, ou une loi : pas les 2")
        valeurs = list(temperatures_c)
        if len(valeurs) != 12 or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not -30 <= v <= 40
                                     for v in valeurs):
            raise ValueError("temperatures_c : 12 températures de sol, de janvier à décembre, de -30 à 40 °C")
        return Sol(tuple(round(float(v), 1) for v in valeurs), "données mois par mois")
    loi = loi or "constante"
    if loi not in LOIS_DU_SOL:
        raise ValueError(f"loi : « {loi} » n'est pas dans {', '.join(LOIS_DU_SOL)}")
    if loi == "constante":
        if temperature_c is not None and (isinstance(temperature_c, bool) or not -30 <= temperature_c <= 40):
            raise ValueError(f"temperature_c : {temperature_c!r} n'est pas une température de sol")
        if temperature_c is not None:
            return Sol((round(float(temperature_c), 1),) * 12, "constante, donnée")
        return Sol((TEMPERATURE_DU_SOL_PAR_DEFAUT_C,) * 12,
                   f"{TEMPERATURE_DU_SOL_PAR_DEFAUT_C:g} °C toute l'année, la valeur par défaut d'EnergyPlus : "
                   f"environ 2 °C sous la température d'un local chauffé")
    if temperature_c is not None:
        raise ValueError("temperature_c ne vaut qu'avec loi = \"constante\"")
    air = _moyennes_par_mois(list(epw.dry_bulb_temperature.values))
    annee = sum(a * j for a, j in zip(air, JOURS_PAR_MOIS)) / 365.0
    valeurs = [annee + AMORTISSEMENT_DU_SOL * (air[(m - RETARD_DU_SOL_MOIS) % 12] - annee) for m in range(12)]
    return Sol(tuple(round(v, 1) for v in valeurs),
               f"air amorti : moyenne annuelle de l'air ({annee:.1f} °C) plus {AMORTISSEMENT_DU_SOL:g} fois "
               f"l'écart du mois précédent [H]")


def sol_par_defaut(epw) -> Sol:
    """Le sol d'une étude qui ne dit rien de son sol ni d'un local sous le plancher : la loi `air_amorti`, derrière un
    plancher bas porté à son Ue de la 3CL (`poser_le_terre_plein`). Le couple vient du banc
    verification/plancher_bas.py, face au sol calculé de Kiva."""
    amorti = sol(epw, loi="air_amorti")
    return Sol(amorti.temperatures_c,
               amorti.origine + " ; le défaut depuis le 19/12/2026, derrière le Ue de la 3CL du plancher sur terre-plein "
               "(ligne suivante)")


@dataclass(frozen=True)
class TerrePlein:
    """Le plancher bas posé sur terre-plein par défaut : ce qui a été lu et posé."""
    aire_m2: float
    perimetre_expose_m: float
    ue: Any                                 # rayflect.hypotheses.UeTerrePlein
    constructions: Tuple[str, ...]          # les constructions portées à Ue


def _perimetre_expose(pieces_et_planchers, non_chauffees: Sequence[str] = ()) -> float:
    """P de la 3CL : la longueur du pied des murs donnant sur le dehors ou sur une pièce non chauffée, au niveau des
    planchers posés sur le sol [S : SOURCE_UE, « donnant sur l'extérieur ou un local non chauffé »]. Un mur mitoyen
    (adiabatique) ou une cloison vers une pièce chauffée ne comptent pas : les mitoyennetés sortent ainsi de P."""
    tolerance = 0.01
    total = 0.0
    for piece, planchers in pieces_et_planchers:
        hauteurs = {round(f.geometry.min.z, 2) for f in planchers}
        for face in piece.faces:
            limite = face.boundary_condition
            vers_non_chauffee = (limite.name == "Surface"
                                 and limite.boundary_condition_objects[-1] in non_chauffees)
            if face.type.name != "Wall" or not (limite.name == "Outdoors" or vers_non_chauffee):
                continue
            for segment in face.geometry.boundary_segments:
                if (abs(segment.p1.z - segment.p2.z) < tolerance
                        and any(abs(segment.p1.z - z) < tolerance for z in hauteurs)):
                    total += segment.length
    return total


def poser_le_terre_plein(modele, periode: str, non_chauffees: Sequence[str] = ()) -> Optional[TerrePlein]:
    """Porte chaque plancher posé sur le sol (Ground) à son Ue de la 3CL : une couche sans masse « sol » de résistance
    1/Ue - 1/Upb est ajoutée côté sol, sous les couches posées (celles de la période, `u_plancher` ou la paroi donnée :
    toutes sont un Upb, celui de la dalle seule). Upb = 1 / (R des couches + 0,17), la convention de
    rayflect.hypotheses (R_SURFACES). S et P : le plancher bas des pièces chauffées (`non_chauffees` exclues, sauf s'il
    n'y a qu'elles) ; le Ue qui en sort vaut pour tous les planchers sur le sol, ceux des pièces non chauffées compris.
    Rend None quand aucun plancher n'est posé sur le sol."""
    from honeybee.boundarycondition import Ground
    from honeybee_energy.construction.opaque import OpaqueConstruction
    from honeybee_energy.material.opaque import EnergyMaterialNoMass

    from rayflect import hypotheses as hyp

    pieces = []
    for piece in modele.rooms:
        planchers = [f for f in piece.faces if f.type.name == "Floor" and isinstance(f.boundary_condition, Ground)]
        if planchers:
            pieces.append((piece, planchers))
    if not pieces:
        return None
    faces = [f for _p, planchers in pieces for f in planchers]
    chauffees = [(p, planchers) for p, planchers in pieces if p.identifier not in non_chauffees] or pieces
    aire = sum(f.area for _p, planchers in chauffees for f in planchers)
    perimetre = _perimetre_expose(chauffees, non_chauffees)
    # Le Ue de chaque construction, sur le 2S/P du plancher bas entier ; le premier rendu est celui que l'on dit.
    par_construction, poses, premier = {}, [], None
    for face in faces:
        construction = face.properties.energy.construction
        cle = construction.identifier
        if cle not in par_construction:
            lu = hyp.ue_terre_plein(1.0 / (construction.r_value + hyp.R_SURFACES), aire, perimetre, periode)
            premier = premier or lu
            r_sol = 1.0 / lu.ue - 1.0 / lu.upb
            if r_sol > 1e-6:
                nouvelle = OpaqueConstruction(
                    f"{cle}_terre_plein", [EnergyMaterialNoMass(f"sol_terre_plein_{cle}", r_sol)]
                    + list(construction.materials))
            else:
                nouvelle = construction
            par_construction[cle] = nouvelle
            poses.append(cle)
        face.properties.energy.construction = par_construction[cle]
    return TerrePlein(aire, perimetre, premier, tuple(poses))


def dire_le_terre_plein(terre_plein: TerrePlein) -> str:
    """La ligne du compte rendu : le Ue retenu, sa source, et comment retrouver l'ancien calcul."""
    def fr(v: float, format_: str = ".2f") -> str:
        return format(v, format_).replace(".", ",")

    ue = terre_plein.ue
    return (f"plancher bas sur terre-plein : Ue {fr(ue.ue)} W/m².K pour Upb {fr(ue.upb)} (la dalle seule), 2S/P "
            f"{ue.deux_s_sur_p} ({fr(terre_plein.aire_m2, '.0f')} m², {fr(terre_plein.perimetre_expose_m, '.1f')} m "
            f"exposés), bâtiment construit {ue.tableau} [S : {_source_ue()}]"
            + "".join(f" ; {r}" for r in ue.remarques)
            + " ; le sol derrière : loi air_amorti. L'ancien calcul (Upb contre 18 °C, avant le 19/12/2026) : "
              "[sol] loi = \"constante\"")


def _source_ue() -> str:
    from rayflect import hypotheses as hyp
    return hyp.SOURCE_UE


def texte_du_sol(le_sol: Sol) -> str:
    """Le texte à ajouter au fichier d'EnergyPlus."""
    return ("\nSite:GroundTemperature:BuildingSurface,\n  "
            + ", ".join(f"{t:.1f}" for t in le_sol.temperatures_c) + ";\n")


@dataclass(frozen=True)
class Local:
    """Un local sous le plancher bas, à température donnée : 1 valeur (constante), 12 (mois par mois) ou 8 760 (heure
    par heure, à l'heure normale du lieu, celle de la météo)."""
    nom: str
    temperatures_c: Tuple[float, ...]
    origine: str
    resistance_m2k_w: float = RESISTANCE_SOUS_LE_PLANCHER_M2K_W
    origine_de_la_resistance: str = ("0,04 m².K/W [D : le Rse que Rayflect retire déjà du U donné, "
                                     "rayflect.hypotheses.R_SURFACES]")

    @property
    def loi(self) -> str:
        return {1: "constante", 12: "mensuelle"}.get(len(self.temperatures_c), "horaire")


def _temperature_du_local(valeur, ou: str) -> float:
    bas, haut = TEMPERATURES_D_UN_LOCAL_C
    if isinstance(valeur, bool) or not isinstance(valeur, (int, float)) or not bas <= valeur <= haut:
        raise ValueError(f"{ou} : {valeur!r} n'est pas une température de local, de {bas:g} à {haut:g} °C")
    return float(valeur)


def local_sous_le_plancher(nom: str = "local", temperature_c: Optional[float] = None,
                           temperatures_c: Optional[Sequence[float]] = None, fichier=None, colonne: Optional[str] = None,
                           resistance_superficielle_m2k_w: Optional[float] = None) -> Local:
    """Le local sous le plancher bas. Une seule des 3 façons de donner sa température : `temperature_c`,
    `temperatures_c` (12 ou 8 760 valeurs), ou `fichier` et `colonne`. Lève ValueError en disant ce qui ne va pas."""
    if not isinstance(nom, str) or not nom.strip():
        raise ValueError("nom : ce qu'est le local, en mots (cave, vide sanitaire, parking...)")
    donnees = [cle for cle, v in (("temperature_c", temperature_c), ("temperatures_c", temperatures_c),
                                  ("fichier", fichier)) if v is not None]
    if len(donnees) != 1:
        raise ValueError("donner la température du local d'une seule façon : temperature_c (une constante), "
                         "temperatures_c (12 valeurs de janvier à décembre), ou fichier et colonne (8 760 heures)"
                         + (f" ; ici : {', '.join(donnees)}" if donnees else ""))
    if (colonne is not None) != (fichier is not None):
        raise ValueError("fichier et colonne vont ensemble : le fichier des 8 760 heures, et le nom de sa colonne")
    if temperature_c is not None:
        valeurs = [_temperature_du_local(temperature_c, "temperature_c")]
        origine = "constante, donnée"
    elif temperatures_c is not None:
        if isinstance(temperatures_c, (str, bytes)) or len(list(temperatures_c)) not in (12, HEURES_DE_L_ANNEE):
            raise ValueError("temperatures_c : 12 températures, de janvier à décembre (ou 8 760, heure par heure)")
        valeurs = [_temperature_du_local(v, "temperatures_c") for v in temperatures_c]
        origine = "donnée mois par mois" if len(valeurs) == 12 else "donnée heure par heure"
    else:
        lues = apports.lire_la_colonne(fichier, str(colonne))
        valeurs = [_temperature_du_local(v, f"{Path(fichier).name}, heure {k + 1}") for k, v in enumerate(lues)]
        origine = f"lue heure par heure dans {Path(fichier).name}, colonne « {colonne} »"
    if resistance_superficielle_m2k_w is None:
        return Local(nom.strip(), tuple(valeurs), origine)
    r = resistance_superficielle_m2k_w
    bas, haut = RESISTANCE_D_UN_LOCAL_M2K_W
    if isinstance(r, bool) or not isinstance(r, (int, float)) or not bas < r <= haut:
        raise ValueError(f"resistance_superficielle_m2k_w : {r!r} ; une résistance d'échange en m².K/W, plus de "
                         f"{bas:g} et au plus {haut:g}")
    return Local(nom.strip(), tuple(valeurs), origine, float(r), f"{r:g}".replace(".", ",") + " m².K/W, donnée")


def poser_le_local(modele) -> List[str]:
    """Met le plancher bas sur le local : chaque plancher posé sur le sol (Ground) passe sur une température donnée
    (OtherSideTemperature). Sa construction ne change pas. Rend les noms des faces, pour `texte_du_local`.

    La température et l'échange écrits ici par Honeybee sont provisoires : `texte_du_local` les remplace."""
    from honeybee.boundarycondition import Ground
    from honeybee_energy.boundarycondition import OtherSideTemperature

    faces = []
    for face in modele.faces:
        if face.type.name == "Floor" and isinstance(face.boundary_condition, Ground):
            construction = face.properties.energy.construction
            face.boundary_condition = OtherSideTemperature(18.0, 1.0)
            face.properties.energy.construction = construction    # gardée telle quelle, quelle que soit la limite
            faces.append(face.identifier)
    return faces


def faces_sur_le_local(modele) -> List[str]:
    """Les planchers du modèle posés sur une température donnée (après `poser_le_local`)."""
    return [f.identifier for f in modele.faces
            if f.type.name == "Floor" and f.boundary_condition.name == "OtherSideTemperature"]


def texte_du_local(texte: str, local: Local, dossier, faces: Sequence[str]) -> str:
    """Le fichier d'EnergyPlus où les planchers `faces` échangent avec le local : l'objet
    SurfaceProperty:OtherSideCoefficients que Honeybee écrit pour chacun (nommé « <face>_OtherTemp ») est remplacé,
    et le planning de la température ajouté. Une constante s'écrit dans l'objet, 12 mois dans un Schedule:Compact,
    8 760 heures dans un fichier écrit dans `dossier` (nommé sans son chemin, lu à l'heure normale : « No » à
    « Adjust Schedule for Daylight Savings », comme rayflect.apports).

    C'est aussi ce qu'appelle un modèle construit à la main (verification/maisons_jumelles_phases.py) : une face
    posée sur `honeybee_energy.boundarycondition.OtherSideTemperature`, puis ce texte. Lève ValueError si l'objet
    d'une face n'est pas dans le texte."""
    import re

    if not faces:
        raise ValueError("aucun plancher posé sur le local : le bâtiment n'a pas de plancher sur le sol")
    h = 1.0 / local.resistance_m2k_w
    if local.loi == "constante":
        constante, planning, ajout = local.temperatures_c[0], "", ""
    else:
        constante, planning = 0.0, PLANNING_DU_LOCAL
        ajout = f"\nScheduleTypeLimits,\n  {PLANNING_DU_LOCAL}_c, , , Continuous, Temperature;\n"
        if local.loi == "mensuelle":
            mois = ",\n  ".join(f"Through: {fin}, For: AllDays, Until: 24:00, {t:.2f}"
                                for fin, t in zip(FIN_DES_MOIS, local.temperatures_c))
            ajout += f"\nSchedule:Compact,\n  {planning}, {PLANNING_DU_LOCAL}_c,\n  {mois};\n"
        else:
            dossier = Path(dossier)
            dossier.mkdir(parents=True, exist_ok=True)
            fichier = dossier / f"{PLANNING_DU_LOCAL}.csv"
            with open(fichier, "w", newline="", encoding="utf-8") as flux:
                ecrit = csv.writer(flux)
                ecrit.writerow(["temperature_c"])
                ecrit.writerows([round(t, 3)] for t in local.temperatures_c)
            ajout += (f"\nSchedule:File,\n  {planning}, {PLANNING_DU_LOCAL}_c, {fichier.name}, 1, 1, "
                      f"{HEURES_DE_L_ANNEE}, Comma, No, 60, No;\n")
    for face in faces:
        nom = f"{face}_OtherTemp"
        objet = (f"SurfaceProperty:OtherSideCoefficients,\n  {nom}, {h:g}, {constante:g}, 1, 0, 0, 0, 0, {planning};")
        texte, n = re.subn(r"SurfaceProperty:OtherSideCoefficients,\s*" + re.escape(nom) + r"\s*,[^;]*;",
                           lambda _m: objet, texte)
        if n != 1:
            raise ValueError(f"le plancher « {face} » n'a pas son objet SurfaceProperty:OtherSideCoefficients ({nom}) "
                             f"dans le fichier : {n} trouvé(s)")
    return texte + ajout


def dire_le_local(local: Local) -> str:
    """La ligne du compte rendu : ce qu'il y a sous le plancher, sa température et d'où elle vient."""
    def fr(v: float, format_: str = "g") -> str:
        return format(v, format_).replace(".", ",")

    t = local.temperatures_c
    if local.loi == "constante":
        valeur = f"{fr(t[0])} °C toute l'année"
    elif local.loi == "mensuelle":
        valeur = "de janvier à décembre : " + " ; ".join(fr(v) for v in t) + " °C"
    else:
        valeur = f"de {fr(min(t), '.1f')} à {fr(max(t), '.1f')} °C, {fr(sum(t) / len(t), '.1f')} °C en moyenne"
    return (f"sous le plancher bas : {local.nom}, local à température donnée, {valeur} ; {local.origine} ; "
            f"résistance d'échange sous le plancher {local.origine_de_la_resistance}")


def verifier_l_albedo(valeur) -> None:
    """Lève ValueError si l'albédo du sol n'est pas un nombre de 0 à 1 (un booléen n'en est pas un)."""
    if isinstance(valeur, bool) or not isinstance(valeur, (int, float)) or not 0.0 <= valeur <= 1.0:
        raise ValueError(f"albedo_du_sol : {valeur!r} ; l'albédo du sol est un nombre compris entre 0 et 1 "
                         f"(0 : un sol qui ne renvoie rien, 1 : un sol qui renvoie tout)")


def texte_de_l_albedo(albedo: Optional[float]) -> str:
    """Le texte d'EnergyPlus qui fixe l'albédo du sol, le même les 12 mois. Vide quand il n'est pas donné : le
    fichier reste alors celui d'avant, et EnergyPlus garde son 0,2."""
    if albedo is None:
        return ""
    return "\nSite:GroundReflectance,\n  " + ", ".join([f"{albedo:g}"] * 12) + ";\n"


def dire_l_albedo(albedo: Optional[float]) -> str:
    """La ligne du compte rendu : l'albédo retenu et d'où il vient."""
    if albedo is not None:
        return f"albédo du sol : {albedo:g}, donné".replace(".", ",")
    return (f"albédo du sol : {ALBEDO_DU_SOL_PAR_DEFAUT:g}, valeur par défaut d'EnergyPlus [H : un sol mixte ; un sol "
            f"végétal l'été renvoie plutôt 0,15 à 0,18 (station SRRL du NREL à Golden, albédomètre CMP11, 2023 : "
            f"autour de 0,16 l'été), un sol clair ou minéral davantage]").replace("0.2", "0,2")


@dataclass(frozen=True)
class AlbedoHoraire:
    """L'albédo du sol heure par heure : 8 760 valeurs de 0 à 1, à l'heure normale du lieu (la ligne k finit à k h)."""
    valeurs: Tuple[float, ...]
    origine: str


def _albedo_de_la_meteo(chemin_epw) -> List[float]:
    """La colonne « albedo » (la 33e) des 8 760 heures d'un fichier EPW. Une heure sans valeur (999) est refusée."""
    lignes = Path(chemin_epw).read_text(encoding="utf-8", errors="replace").splitlines()[8:8 + HEURES_DE_L_ANNEE]
    if len(lignes) != HEURES_DE_L_ANNEE:
        raise ValueError(f"le fichier météo n'a que {len(lignes)} heures")
    valeurs = []
    for k, ligne in enumerate(lignes):
        champs = ligne.split(",")
        try:
            v = float(champs[32])
        except (IndexError, ValueError):
            v = 999.0
        if not 0.0 <= v <= 1.0:
            raise ValueError(f"la météo n'a pas d'albédo à l'heure {k + 1} (colonne « albedo » : "
                             f"{champs[32] if len(champs) > 32 else 'absente'}) ; le donner dans un fichier")
        valeurs.append(v)
    return valeurs


def albedo_horaire(donnee, chemin_epw=None) -> AlbedoHoraire:
    """L'albédo du sol heure par heure, depuis la clé `albedo_du_sol_horaire` de [lieu] : `{ fichier, colonne }`
    (lu comme un apport horaire, rayflect.apports) ou "meteo" (la colonne d'albédo du fichier météo `chemin_epw`).
    Lève ValueError en disant ce qui ne va pas."""
    if donnee == "meteo":
        if chemin_epw is None:
            raise ValueError("albedo_du_sol_horaire = \"meteo\" : le fichier météo n'est pas connu")
        return AlbedoHoraire(tuple(_albedo_de_la_meteo(chemin_epw)),
                             f"lu heure par heure dans la météo {Path(chemin_epw).name}, colonne « albedo »")
    if not isinstance(donnee, dict):
        raise ValueError(f"albedo_du_sol_horaire : {donnee!r} ; \"meteo\", ou une table "
                         "{ fichier = \"albedo.csv\", colonne = \"albedo\" }")
    inconnues = sorted(set(donnee) - {"fichier", "colonne"})
    if inconnues or "fichier" not in donnee or "colonne" not in donnee:
        raise ValueError("albedo_du_sol_horaire : donner fichier et colonne, rien d'autre"
                         + (f" ; clés inconnues : {', '.join(inconnues)}" if inconnues else ""))
    fichier, colonne = donnee["fichier"], str(donnee["colonne"])
    valeurs = apports.lire_la_colonne(fichier, colonne)
    for k, v in enumerate(valeurs):
        if not 0.0 <= v <= 1.0:
            raise ValueError(f"{Path(fichier).name}, heure {k + 1} : {v:g} n'est pas un albédo, de 0 à 1")
    return AlbedoHoraire(tuple(valeurs), f"lu heure par heure dans {Path(fichier).name}, colonne « {colonne} »")


PLANNING_DE_L_ALBEDO = "albedo_du_sol_horaire"
SOL_DE_L_ALBEDO = "sol_albedo_horaire"


def _objets(texte: str, classe: str) -> List[Tuple[int, int, List[str]]]:
    """Les objets d'une classe dans le texte d'EnergyPlus : (début, fin, champs sans commentaires)."""
    import re

    rendu = []
    for m in re.finditer(r"^[ \t]*" + re.escape(classe) + r"\s*,(.*?);", texte, flags=re.MULTILINE | re.DOTALL):
        corps = "\n".join(ligne.split("!")[0] for ligne in m.group(1).splitlines())
        rendu.append((m.start(), m.end(), [c.strip() for c in corps.split(",")]))
    return rendu


def _vue_du_sol(coordonnees: Sequence[str]) -> float:
    """Le facteur de vue d'une paroi plane vers le sol, (1 − cos β) / 2, β son inclinaison : la normale vient de ses
    sommets (méthode de Newell), donnés dans le sens d'EnergyPlus, inverse des aiguilles d'une montre vus du dehors."""
    xyz = [float(v) for v in coordonnees]
    points = [xyz[i:i + 3] for i in range(0, len(xyz) - len(xyz) % 3, 3)]
    if len(points) < 3:
        raise ValueError("une paroi de moins de 3 sommets")
    n = [0.0, 0.0, 0.0]
    for (x1, y1, z1), (x2, y2, z2) in zip(points, points[1:] + points[:1]):
        n[0] += (y1 - y2) * (z1 + z2)
        n[1] += (z1 - z2) * (x1 + x2)
        n[2] += (x1 - x2) * (y1 + y2)
    norme = sum(c * c for c in n) ** 0.5
    if norme == 0.0:
        raise ValueError("une paroi d'aire nulle")
    return round((1.0 - n[2] / norme) / 2.0, 4)


def parois_au_soleil(texte: str) -> List[Tuple[str, float]]:
    """Les parois extérieures du texte d'EnergyPlus, avec leur facteur de vue vers le sol : celles dont la limite est
    « Outdoors » (BuildingSurface:Detailed), et les baies et portes qu'elles portent (FenestrationSurface:Detailed)."""
    murs = [(c[0], _vue_du_sol(c[11:])) for _d, _f, c in _objets(texte, "BuildingSurface:Detailed")
            if len(c) > 13 and c[5].lower() == "outdoors"]
    dehors = {m.lower() for m, _v in murs}
    baies = [(c[0], _vue_du_sol(c[9:])) for _d, _f, c in _objets(texte, "FenestrationSurface:Detailed")
             if len(c) > 11 and c[3].lower() in dehors]
    return murs + baies


def texte_de_l_albedo_horaire(texte: str, albedo: AlbedoHoraire, dossier) -> str:
    """Le fichier d'EnergyPlus où chaque paroi extérieure voit un sol dont l'albédo suit la série : un planning lu
    dans un fichier écrit dans `dossier` (le nom seul, à l'heure normale, « No » à « Adjust Schedule for Daylight
    Savings »), un SurfaceProperty:GroundSurfaces par inclinaison, au facteur de vue (1 − cos β) / 2 qu'EnergyPlus
    prend sans lui, et un SurfaceProperty:LocalEnvironment par paroi. Une paroi qui a déjà le sien (un mur végétal,
    que ses modules cachent du sol) le garde tel quel.

    Le facteur de vue est écrit, pas laissé vide : vide, EnergyPlus 25.2 change aussi l'échange de grandes longueurs
    d'onde, et le chauffage d'un bâtiment de Denver baissait de 6 % à albédo égal (mesuré le 12/12/2026 ; écrit, le
    même chauffage au kWh près qu'avec Site:GroundReflectance seul). La température du sol reste celle
    qu'EnergyPlus prend sans cet objet (champ laissé vide).

    C'est aussi ce qu'appelle un modèle construit à la main (verification/maisons_jumelles_chauffe.py) : le texte de
    `modele.to.idf(modele)`, puis celui-ci. Lève ValueError si le texte n'a aucune paroi extérieure."""
    deja = {c[1].lower() for _d, _f, c in _objets(texte, "SurfaceProperty:LocalEnvironment") if len(c) > 1}
    parois = [(nom, vue) for nom, vue in parois_au_soleil(texte) if nom.lower() not in deja]
    if not parois:
        raise ValueError("aucune paroi extérieure dans le fichier : l'albédo horaire n'a rien à éclairer")
    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    fichier = dossier / f"{PLANNING_DE_L_ALBEDO}.csv"
    with open(fichier, "w", newline="", encoding="utf-8") as flux:
        ecrit = csv.writer(flux)
        ecrit.writerow(["albedo"])
        ecrit.writerows([round(v, 4)] for v in albedo.valeurs)
    ajout = (f"\nScheduleTypeLimits,\n  {PLANNING_DE_L_ALBEDO}_0_1, 0, 1, Continuous;\n"
             f"\nSchedule:File,\n  {PLANNING_DE_L_ALBEDO}, {PLANNING_DE_L_ALBEDO}_0_1, {fichier.name}, 1, 1, "
             f"{HEURES_DE_L_ANNEE}, Comma, No, 60, No;\n")
    sols = {}
    for vue in sorted({v for _n, v in parois}):
        sols[vue] = f"{SOL_DE_L_ALBEDO}_{len(sols)}"
        ajout += (f"\nSurfaceProperty:GroundSurfaces,\n  {sols[vue]}, {sols[vue]}_sol, {vue:g}, , "
                  f"{PLANNING_DE_L_ALBEDO};\n")
    for k, (paroi, vue) in enumerate(parois):
        ajout += f"\nSurfaceProperty:LocalEnvironment,\n  albedo_{k}, {paroi}, , , , {sols[vue]};\n"
    return texte + ajout


def dire_l_albedo_horaire(albedo: AlbedoHoraire) -> str:
    """La ligne du compte rendu : la série, d'où elle vient, et ce qui la suit."""
    v = albedo.valeurs

    def fr(x: float) -> str:
        return f"{x:.2f}".replace(".", ",")

    return (f"albédo du sol heure par heure : de {fr(min(v))} à {fr(max(v))}, {fr(sum(v) / len(v))} en moyenne ; "
            f"{albedo.origine} ; il éclaire les murs, toits, baies et portes extérieurs (SurfaceProperty:GroundSurfaces) ; "
            f"la lumière du jour et le photovoltaïque gardent l'albédo constant")


def vent_a_la_hauteur(vent_meteo_m_s: float, hauteur_m: float, terrain: str = "City") -> float:
    """Le vent à une hauteur donnée au-dessus du sol, depuis celui du fichier météo."""
    alpha, delta = TERRAINS[terrain]
    z = max(HAUTEUR_MIN_M, hauteur_m)
    return vent_meteo_m_s * (DELTA_METEO_M / Z_METEO_M) ** ALPHA_METEO * (z / delta) ** alpha


def echange_iso_6946(vent_m_s: float) -> float:
    return H_SANS_VENT + H_PAR_M_S * max(0.0, vent_m_s)


def texte_de_la_convection(modele, epw, dossier, terrain: str = "City") -> str:
    """Le texte d'EnergyPlus qui impose h = 4 + 4 v aux parois extérieures. Écrit le planning dans `dossier`.

    Le planning suit le vent du fichier météo, à l'heure normale : il est écrit tel quel, avec « No » au champ « Adjust
    Schedule for Daylight Savings », pour qu'EnergyPlus ne le décale pas à l'heure d'été (rayflect.horloge). Il est
    nommé sans son chemin : un chemin complet qui porte un accent n'est pas trouvé par EnergyPlus lancé avec « -x »."""
    if terrain not in TERRAINS:
        raise ValueError(f"terrain inconnu : « {terrain} ». Connus : {', '.join(TERRAINS)}")
    bas = min(piece.geometry.min.z for piece in modele.rooms)
    haut = max(piece.geometry.max.z for piece in modele.rooms)
    vents = list(epw.wind_speed.values)
    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    planning = dossier / "echange_exterieur.csv"
    with open(planning, "w", newline="", encoding="utf-8") as flux:
        ecrit = csv.writer(flux)
        ecrit.writerow(["murs_et_vitrages_w_m2_k", "toit_w_m2_k"])
        ecrit.writerows([round(echange_iso_6946(vent_a_la_hauteur(v, (haut - bas) / 2.0, terrain)), 3),
                         round(echange_iso_6946(vent_a_la_hauteur(v, haut - bas, terrain)), 3)] for v in vents)
    texte = ["\nScheduleTypeLimits,\n  echange_exterieur_w_m2_k, , , Continuous;\n"]
    for colonne, nom in ((1, "echange_des_murs"), (2, "echange_du_toit")):
        texte.append(f"\nSchedule:File,\n  {nom}, echange_exterieur_w_m2_k, {planning.name}, {colonne}, 1, "
                     f"8760, Comma, No, 60, No;\n")
    for surfaces, nom in (("AllExteriorWalls", "echange_des_murs"), ("AllExteriorWindows", "echange_des_murs"),
                          ("AllExteriorRoofs", "echange_du_toit")):
        texte.append(f"\nSurfaceProperty:ConvectionCoefficients:MultipleSurface,\n  {surfaces}, Outside, Schedule, , "
                     f"{nom};\n")
    return "".join(texte)


def dire_la_convection(convection: str, terrain: str = "City") -> str:
    if convection == "iso_6946":
        return (f"échange des parois avec l'air du dehors : h = 4 + 4 v (NF EN ISO 6946), vent du fichier météo "
                f"ramené à la hauteur de la paroi, terrain « {terrain} »")
    return f"échange des parois avec l'air du dehors : loi par défaut d'EnergyPlus, terrain « {terrain} »"


def position_de_la_meteo(epw) -> Tuple[float, float]:
    return float(epw.location.latitude), float(epw.location.longitude)

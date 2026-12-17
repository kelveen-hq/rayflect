"""La toiture végétalisée EXTENSIVE (sédums, substrat de 8 à 10 cm), par le modèle d'EnergyPlus `Material:RoofVegetation`.

LE MODÈLE est celui de Sailor (2008), repris du modèle FASST : 2 bilans d'énergie résolus ensemble à chaque pas de temps,
celui du feuillage et celui de la surface du substrat ; le soleil et l'infrarouge entre ciel, feuilles et substrat,
la convection sous le couvert, l'évapotranspiration du substrat et des plantes, et la conduction dans le substrat
[S : EnergyPlus 25.2, Engineering Reference, §4.2 « Green Roof Model (EcoRoof) », p. 187 à 195]. La part du sol
couverte par les feuilles vient de l'indice foliaire : σf = 0,9 − 0,7 exp(−0,75 LAI) (éq. 4.11) ; la résistance des
stomates est rs = rs,min / LAI × f1 f2 f3, f2 la fermeture quand le substrat sèche (éq. 4.20 et 4.21).

LE SUBSTRAT S'AJOUTE AU TOIT EXISTANT : il devient la couche extérieure, posé sur la construction du toit telle qu'elle
est (étanchéité, isolant, structure). L'isolant n'est pas retiré. La couleur du toit d'origine ne compte plus : il est
sous le substrat.

L'EAU. Le substrat n'évapore que l'eau qu'il a. 3 cas, à choisir (`eau`) :
  - "seche" (par défaut) : ni pluie ni arrosage. Le substrat part de `teneur_initiale` et sèche ; c'est la BORNE BASSE
    du gain d'été. Les fichiers météo de Rayflect ne portent pas la pluie (PVGIS, la station Météo-France complétée par
    NASA POWER, ERA5 : la colonne « Liquid Precipitation Depth » vaut 999, manquante [M : fichiers du cache lus le
    16/12/2026]) : sans calendrier explicite, la toiture ne reçoit rien [M : verification/toiture_vegetalisee.py] ;
  - "pluie" : les normales mensuelles du lieu (`pluie_mm_par_mois`, 12 valeurs en mm, à donner : aucune n'est prise
    par défaut), réparties ÉGALEMENT sur toutes les heures du mois [H]. Une bruine continue plutôt que des averses :
    l'eau totale est juste, son rythme non ; elle reste sous 0,8 mm par heure, le seuil où EnergyPlus lève son
    indicateur de pluie [S : Input Output Reference, Site:Precipitation], qui toucherait les autres parois [D]. Une
    bruine ruisselle peu et s'évapore beaucoup : l'été reste pourtant sec (voir plus bas, LES BORNES MESURÉES) ;
  - "arrosee" : un arrosage d'avril à octobre, `arrosage_mm_par_jour` en une heure, de 5 h à 6 h, coupé par EnergyPlus
    quand le substrat dépasse 40 % de sa saturation (RoofIrrigation, SmartSchedule [S : même document, RoofIrrigation]).
    L'eau ne manque jamais en saison : c'est la BORNE HAUTE du gain d'été. Avec `pluie_mm_par_mois`, la pluie s'ajoute.

LES BORNES MESURÉES dans EnergyPlus, sur le bureau de docs/INSTALLATION.md §4 à Bordeaux, année type de PVGIS
[M : verification/toiture_vegetalisee.py, 16/12/2026], par an : sèche, 0 mm de pluie, 4 mm évaporés, le substrat à sa
teneur résiduelle (0,01) dès février ; pluie de Mérignac (925 mm), 659 mm évaporés, 287 ruisselés, la teneur des racines
de 0,44 l'hiver à 0,05 en juillet ; arrosée, 514 mm d'arrosage, 529 évaporés, teneur de 0,14 à 0,17 d'avril à octobre.
La pluie seule laisse donc le substrat presque sec en juillet et août : l'été, elle est plus près de la borne sèche.

LES RÉGLAGES PAR DÉFAUT, une toiture extensive à sédums :
  - substrat de 10 cm : « Depths of 0.10 m (4 inches) and 0.15 m (6 inches) are common » [S : Input Output Reference,
    Material:RoofVegetation, Thickness] ; 8 à 10 cm pour une extensive [H : la consigne de l'étude] ;
  - substrat de sédums mesuré au Canada [S : Martinez Mendoza, Saeedi, Voogt, Krayenhoff, « Process-based evaluation of
    green roof models... WRF and EnergyPlus », préprint EGUsphere 2026-981, non relu par les pairs, tableau 2,
    https://egusphere.copernicus.org/preprints/2026/egusphere-2026-981/] : conductivité sèche 0,194 W/m.K (prise à
    0,20, le minimum qu'EnergyPlus accepte), masse volumique sèche 751,8 kg/m³ mesurée, chaleur spécifique 1 052 J/kg.K
    par calcul inverse, porosité 0,45 (la teneur à saturation) ;
  - teneur résiduelle 0,01 : « typically around 0.01 m3/m3 » [S : Engineering Reference, §4.2.2.1.2] ;
  - teneur de départ 0,15 [H], un tiers de la saturation ; elle ne joue que sur les premières semaines ;
  - indice foliaire 2,5 [D] : « the LAI of sedum typically ranges from 2 to 4 » [S : Mahmoodzadeh, Mukhopadhyaya, Valeo,
    Water 12(1) 6, 2020, https://dspace.library.uvic.ca] ; 2 à 3,7 pour Sedum spurium [S : préprint EGUsphere, tableau 2] ;
  - hauteur 0,10 m [S : préprint EGUsphere, 0,087 à 0,159 m ; Mahmoodzadeh et al. 2020, sédum court de 10 cm] ;
  - réflectivité des feuilles 0,22, émissivité 0,95 : les défauts d'EnergyPlus [S : Input Output Reference, « Typical
    values are .18 to .25 »] ; albédo de sédums mesuré de 0,15 à 0,25 [S : préprint EGUsphere] ;
  - résistance stomatique minimale 300 s/m, le PLAFOND d'EnergyPlus (50 à 300 [S : Input Output Reference]) : un
    sédum ferme ses stomates plus tôt, 500 s/m calibrés [S : préprint EGUsphere, tableau 2] ; Mahmoodzadeh et al.
    prennent 300. L'évaporation est donc plutôt TROP FORTE : le gain d'été arrosé est une borne haute ;
  - absorption solaire du substrat 0,80 [D] : albédo de 0,18 d'un substrat léger à 60 % de sa saturation, 0,12 à 0,27
    de mouillé à sec [S : Mahmoodzadeh et al. 2020, p. 9, tableau 5, valeurs reprises de leur référence 62] ; émissivité 0,95
    [S : exemple de l'Input Output Reference].

LES LIMITES DU MODÈLE, dites au compte rendu :
  - les propriétés du substrat restent celles du substrat SEC : le suivi de la conductivité avec l'eau n'est pas codé
    dans EnergyPlus (instable avec les fonctions de transfert) [S : Engineering Reference, §4.2.1]. Un substrat
    mouillé conduit 2 fois plus [S : Mahmoodzadeh et al. 2020, tableau 5, 0,21 à 0,41 W/m.K] : l'hiver, l'isolation du
    substrat est surestimée. Rejoué avec le substrat saturé de cette source, le chauffage évité baisse de 28 % sur le
    bureau de docs/INSTALLATION.md, l'été ne bouge pas [M : verification/toiture_vegetalisee/LISEZMOI.md] ;
  - seulement l'algorithme des fonctions de transfert (CTF, celui de Rayflect), un seul matériau planté par calcul
    [S : Input Output Reference, Material:RoofVegetation] ; un seul élément par scénario, sur tous les toits ;
  - le transport d'eau « Simple » à 2 couches : le seul qu'EnergyPlus fasse, l'« Advanced » n'est pas pris en charge
    [S : même page] ; pas de gel du substrat ni de neige ;
  - le pas de temps de Rayflect, 4 par heure : aucune exigence pour le transport Simple n'est écrite.

CE QUI N'EST PAS COMPTÉ : la fraîcheur donnée au quartier (l'air autour, les voisins), l'eau retenue et retardée à
l'égout, la tenue de la structure. LA CHARGE SUR LA STRUCTURE est calculée et dite comme une ALERTE, à faire vérifier
par un bureau d'études : substrat saturé = épaisseur × (masse volumique sèche + 1 000 × teneur à saturation), sans la
couche de drainage, le filtre ni les plantes [D].

REFUS : un toit en pente de plus de `PENTE_MAX_DEG` (le modèle est fait pour des toits peu pentus, « not recommended
for high-sloped exterior surfaces » [S : Input Output Reference]) ; avec un élément `toit` ou `photovoltaique` dans le
même scénario (rayflect.etude). Des combles non chauffés sous un toit plat ne sont pas refusés : le substrat se pose
sur le toit des combles, que le calcul garde comme une zone à part ; c'est juste physiquement.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Optional, Tuple

EAUX = ("seche", "pluie", "arrosee")
PENTE_MAX_DEG = 10.0                    # [H] la limite d'un toit plat de Rayflect (protections_solaires)
SEUIL_DE_PLUIE_MM_H = 0.8               # [S] Input Output Reference, Site:Precipitation : au-delà, « il pleut »
MOIS_JOURS = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
SAISON_D_ARROSAGE = ((4, 1), (10, 31))  # [H] d'avril à octobre, comme le mur végétalisé (rayflect.evaporation)
HEURE_D_ARROSAGE = 5                    # [H] de 5 h à 6 h
NOM_DU_MATERIAU = "toiture_vegetalisee"
# Les sorties de l'eau, heure par heure : une sortie mensuelle dans le même fichier fausse la lecture des séries
# horaires par Ladybug (8 760 valeurs pour une période de 264 heures, mesuré le 16/12/2026).
SORTIES = ("Green Roof Soil Root Moisture Ratio", "Green Roof Current Precipitation Depth",
           "Green Roof Current Irrigation Depth", "Green Roof Current Runoff Depth",
           "Green Roof Current Evapotranspiration Depth")

# Les bornes d'EnergyPlus 25.2 [S : Input Output Reference, Material:RoofVegetation, champ par champ].
_BORNES = {
    "epaisseur_m": (0.05, 0.7, "plus de 0,05 m et 0,7 m au plus"),
    "conductivite_seche_w_mk": (0.2, 1.5, "de 0,2 à 1,5 W/m.K"),
    "masse_volumique_seche_kg_m3": (300.0, 2000.0, "de 300 à 2 000 kg/m³"),
    "chaleur_specifique_seche_j_kgk": (100.0, 5000.0, "de 100 à 5 000 J/kg.K"),
    "teneur_saturation": (0.1, 0.5, "de 0,1 à 0,5"),
    "teneur_residuelle": (0.01, 0.1, "de 0,01 à 0,1"),
    "teneur_initiale": (0.05, 0.5, "plus de 0,05 et 0,5 au plus"),
    "indice_foliaire": (0.001, 5.0, "plus de 0,001 et 5 au plus"),
    "hauteur_m": (0.005, 1.0, "plus de 0,005 m et 1 m au plus"),
    "resistance_stomatique_min_s_m": (50.0, 300.0, "de 50 à 300 s/m"),
    "reflectivite_des_feuilles": (0.05, 0.5, "de 0,05 à 0,5"),
    "emissivite_des_feuilles": (0.8, 1.0, "de 0,8 à 1"),
    "absorption_solaire_du_substrat": (0.01, 0.99, "plus de 0 et moins de 1"),
    "emissivite_du_substrat": (0.5, 0.99, "de 0,5 à 0,99"),
    "arrosage_mm_par_jour": (0.1, 20.0, "de 0,1 à 20 mm"),
}


@dataclass(frozen=True)
class ToitureVegetalisee:
    """Une toiture végétalisée extensive, posée sur tous les toits du bâtiment, au-dessus de leur construction."""
    eau: str = "seche"
    pluie_mm_par_mois: Optional[Tuple[float, ...]] = None   # 12 valeurs, janvier à décembre, à donner
    arrosage_mm_par_jour: float = 5.0                         # [H] plus que ce qu'un sédum évapore ; coupé à 40 %
    epaisseur_m: float = 0.10
    conductivite_seche_w_mk: float = 0.20
    masse_volumique_seche_kg_m3: float = 750.0
    chaleur_specifique_seche_j_kgk: float = 1050.0
    teneur_saturation: float = 0.45
    teneur_residuelle: float = 0.01
    teneur_initiale: float = 0.15
    indice_foliaire: float = 2.5
    hauteur_m: float = 0.10
    resistance_stomatique_min_s_m: float = 300.0
    reflectivite_des_feuilles: float = 0.22
    emissivite_des_feuilles: float = 0.95
    absorption_solaire_du_substrat: float = 0.80
    emissivite_du_substrat: float = 0.95

    def __post_init__(self) -> None:
        if self.eau not in EAUX:
            raise ValueError(f"eau : « {self.eau} » ; connues : {', '.join(EAUX)}")
        for nom, (bas, haut, dit) in _BORNES.items():
            valeur = getattr(self, nom)
            if isinstance(valeur, bool) or not isinstance(valeur, (int, float)) or not bas <= valeur <= haut:
                raise ValueError(f"{nom} = {valeur!r} : {dit} (bornes d'EnergyPlus)")
        if not self.teneur_residuelle < self.teneur_initiale <= self.teneur_saturation:
            raise ValueError("teneur_initiale : entre la teneur résiduelle et la teneur à saturation")
        if self.pluie_mm_par_mois is not None:
            pluie = self.pluie_mm_par_mois
            if (isinstance(pluie, (str, bytes)) or len(pluie) != 12
                    or any(isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0 for v in pluie)):
                raise ValueError("pluie_mm_par_mois : 12 hauteurs de pluie en mm, de janvier à décembre, 0 ou plus")
            object.__setattr__(self, "pluie_mm_par_mois", tuple(float(v) for v in pluie))
            if self.eau == "seche":
                raise ValueError("pluie_mm_par_mois avec eau = \"seche\" : choisir eau = \"pluie\" (ou \"arrosee\")")
            if max(self.debit_de_pluie_mm_h()) >= SEUIL_DE_PLUIE_MM_H:
                raise ValueError(f"pluie_mm_par_mois : plus de {SEUIL_DE_PLUIE_MM_H:g} mm par heure en moyenne sur un "
                                 f"mois ; EnergyPlus lèverait son indicateur de pluie pour tout le bâtiment")
        elif self.eau == "pluie":
            raise ValueError("eau = \"pluie\" : donner pluie_mm_par_mois, les 12 normales mensuelles du lieu en mm "
                             "(les fichiers météo de Rayflect ne portent pas la pluie)")

    def debit_de_pluie_mm_h(self) -> List[float]:
        """La pluie de chaque mois, répartie sur toutes ses heures, en mm par heure [H]."""
        return [mm / (jours * 24.0) for mm, jours in zip(self.pluie_mm_par_mois or (0.0,) * 12, MOIS_JOURS)]

    @property
    def masse_saturee_kg_m2(self) -> float:
        """Le substrat saturé d'eau, par m² de toit, sans drainage, filtre ni plantes [D]."""
        return self.epaisseur_m * (self.masse_volumique_seche_kg_m3 + 1000.0 * self.teneur_saturation)

    def materiau(self):
        from honeybee_energy.material.opaque import EnergyMaterialVegetation

        m = EnergyMaterialVegetation(
            NOM_DU_MATERIAU, self.epaisseur_m, self.conductivite_seche_w_mk, self.masse_volumique_seche_kg_m3,
            self.chaleur_specifique_seche_j_kgk, "MediumRough", self.emissivite_du_substrat,
            self.absorption_solaire_du_substrat, None, self.hauteur_m, self.indice_foliaire,
            self.reflectivite_des_feuilles, self.emissivite_des_feuilles, self.resistance_stomatique_min_s_m)
        m.sat_vol_moist_cont = self.teneur_saturation
        m.residual_vol_moist_cont = self.teneur_residuelle
        m.init_vol_moist_cont = self.teneur_initiale
        return m


def poser(modele, toiture: ToitureVegetalisee) -> Tuple[str, List[str]]:
    """Pose le substrat planté sur chaque toit du modèle. Rend (le texte à ajouter au fichier d'EnergyPlus, ce qu'il
    faut dire). Lève ValueError sur un toit trop pentu, ou sans toit."""
    from honeybee_energy.construction.opaque import OpaqueConstruction
    from rayflect import protections_solaires as ps

    sol = toiture.materiau()
    refaites, aire = {}, 0.0
    for face in ps.toits(modele):
        pente = math.degrees(math.acos(max(-1.0, min(1.0, face.normal.z))))
        if pente > PENTE_MAX_DEG:
            raise ValueError(f"un pan de toit penche de {pente:.0f}° ; le modèle d'EnergyPlus est fait pour des toits peu "
                             f"pentus, refusé au-delà de {PENTE_MAX_DEG:g}°")
        avant = face.properties.energy.construction
        if avant.identifier not in refaites:
            refaites[avant.identifier] = OpaqueConstruction(f"{avant.identifier}_vegetalisee",
                                                            [sol] + list(avant.materials))
        face.properties.energy.construction = refaites[avant.identifier]
        aire += face.area - sum(b.area for b in face.apertures)
    if aire <= 0.0:
        raise ValueError("aucun toit extérieur dans le modèle")
    return texte(toiture), dire(toiture, aire)


def texte(toiture: ToitureVegetalisee) -> str:
    """Les objets d'EnergyPlus de l'eau, et les sorties de la toiture."""
    lignes = []
    if toiture.pluie_mm_par_mois is not None:
        debits = toiture.debit_de_pluie_mm_h()
        annee_m = sum(toiture.pluie_mm_par_mois) / 1000.0
        champs = []
        for mois, debit in enumerate(debits, start=1):
            champs += [f"Through: {mois}/{MOIS_JOURS[mois - 1]}", "For: AllDays", f"Until: 24:00, {debit / 1000.0:.9f}"]
        lignes.append("Schedule:Compact,\n  rayflect_pluie, ,\n  " + ",\n  ".join(champs) + ";\n")
        lignes.append(f"Site:Precipitation,\n  ScheduleAndDesignLevel, {annee_m:.4f}, rayflect_pluie, {annee_m:.4f};\n")
    if toiture.eau == "arrosee":
        (m1, j1), (m2, j2) = SAISON_D_ARROSAGE
        avant = f"{m1}/{j1 - 1}" if j1 > 1 else f"{m1 - 1}/{MOIS_JOURS[m1 - 2]}"
        debit = toiture.arrosage_mm_par_jour / 1000.0
        lignes.append("Schedule:Compact,\n  rayflect_arrosage, ,\n"
                      f"  Through: {avant}, For: AllDays, Until: 24:00, 0,\n"
                      f"  Through: {m2}/{j2}, For: AllDays, Until: {HEURE_D_ARROSAGE:02d}:00, 0, "
                      f"Until: {HEURE_D_ARROSAGE + 1:02d}:00, {debit:.6f}, Until: 24:00, 0,\n"
                      "  Through: 12/31, For: AllDays, Until: 24:00, 0;\n")
        lignes.append("RoofIrrigation,\n  SmartSchedule, rayflect_arrosage, 40;\n")
    lignes += [f"Output:Variable,\n  *, {nom}, Hourly;\n" for nom in SORTIES]
    return "\n" + "\n".join(lignes)


def dire(toiture: ToitureVegetalisee, aire_m2: float) -> List[str]:
    """Ce que le compte rendu dit de la toiture, de son eau et de ce qui n'est pas compté."""
    t = toiture
    if t.eau == "seche":
        eau = ("SANS EAU : ni pluie ni arrosage, le substrat sèche depuis sa teneur de départ (borne basse du gain "
               "d'été) ; les fichiers météo de Rayflect ne portent pas la pluie. eau = \"arrosee\" donne la borne haute")
    elif t.eau == "pluie":
        eau = (f"pluie : {sum(t.pluie_mm_par_mois):.0f} mm par an, les normales mensuelles données, réparties sur toutes "
               f"les heures du mois [H] ; aucun arrosage")
    else:
        eau = (f"ARROSÉE d'avril à octobre, {t.arrosage_mm_par_jour:g} mm par jour de {HEURE_D_ARROSAGE} h à "
               f"{HEURE_D_ARROSAGE + 1} h, coupés au-delà de 40 % de la saturation : l'eau ne manque pas en saison "
               f"(borne haute du gain d'été)"
               + (f" ; plus la pluie donnée, {sum(t.pluie_mm_par_mois):.0f} mm par an" if t.pluie_mm_par_mois else
                  " ; de novembre à mars, sans pluie donnée, le substrat est sec et n'évapore rien : le chauffage évité "
                  "y est une borne haute, pluie_mm_par_mois donne l'hiver le plus juste"))
    if t.eau == "seche":
        eau += " ; l'hiver, le chauffage évité est une borne haute (un substrat mouillé évapore et se refroidit)"
    return [
        f"toiture végétalisée : {aire_m2:.0f} m² de toit, substrat de {t.epaisseur_m * 100:g} cm posé SUR le toit "
        f"existant (isolant gardé), sédums d'indice foliaire {t.indice_foliaire:g} et de {t.hauteur_m * 100:g} cm, "
        f"résistance stomatique minimale {t.resistance_stomatique_min_s_m:g} s/m [modèle de Sailor 2008, EnergyPlus "
        f"Material:RoofVegetation]",
        f"toiture végétalisée, eau : {eau}",
        f"toiture végétalisée, ALERTE STRUCTURE : substrat saturé {t.masse_saturee_kg_m2:.0f} kg/m² sans la couche de "
        f"drainage, le filtre ni les plantes [D] ; à faire vérifier par un bureau d'études",
        "toiture végétalisée, limites : propriétés du substrat sec toute l'année (un substrat mouillé conduit davantage : "
        "l'hiver, son isolation est surestimée) ; un sédum ferme ses stomates plus tôt que le plafond d'EnergyPlus "
        "(300 s/m) : l'évaporation, quand il y a de l'eau, est plutôt forte ; ni gel ni neige",
        "toiture végétalisée, NON COMPTÉ : la fraîcheur donnée au quartier, l'eau retenue avant l'égout, la tenue de la "
        "structure",
    ]

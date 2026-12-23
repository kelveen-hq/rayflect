"""Les fermetures que le bâtiment a déjà, et les stores en toile : ce que les occupants ferment devant la vitre.

Un bâtiment existant a presque toujours des volets, des persiennes ou des stores. Sans eux, la comparaison « avant /
après » est fausse : un volet fermé la nuit isole la baie l'hiver, fermé le jour il ôte du soleil l'été.

    [[scenario.element]]
    type = "fermeture"
    fermeture = "volet_roulant_pvc"         # voir TYPES_DE_FERMETURE ; à donner
    couleur = "moyen"                       # clair, moyen, sombre ou noir : la part du soleil que le tablier absorbe
    la_nuit = true                          # fermés chaque nuit, de 21 h à 7 h à l'heure des occupants [H]
    # heures_de_nuit = [21, 7]
    # le_jour = "chaleur"                   # jamais (le défaut), chaleur (le jour, quand il fait plus de
    #                                       # seuil_exterieur_c dehors) ou toujours (le jour, dans les mois `mois`)
    # heures_de_jour = [9, 19], seuil_exterieur_c = 25.0, mois = [6, 8]
    # assiduite = 0.5                       # la part des jours où l'on ferme ; 1 par défaut
    # part_des_occupants = "renoptim_protections_canicule"   # la part des baies qu'on manœuvre ; ou un nombre
    # delta_r = 0.19                        # la résistance additionnelle, si elle est connue (m².K/W)
    # classe_de_permeabilite = 4, r_propre = 0.10   # ou par la classe de NF EN 13125 (4 ou 5 seulement, voir plus bas)
    # orientations = ["S", "O"]             # toutes les façades par défaut
    # niveaux = [0]                         # les rangs des niveaux ; ou baies = ["séjour"], des baies données
    # en_permanence = true                  # fermée à toute heure (un volet baissé toute l'expérience)

    [[scenario.element]]
    type = "store_toile"
    pose = "banne"                          # banne (projetée au-dessus de la baie) ou vertical (devant la vitre)
    deploiement = "soleil"                  # soleil, saison ou toujours
    # toile = "claire", ou transmission_solaire = 0.08 et reflexion_solaire = 0.6 (mesurées, EN 410 ou EN 14500)

LE MONTAGE DANS ENERGYPLUS. Une fermeture se pose comme une baie à 2 états (`WindowConstructionDynamic` de Honeybee,
un actionneur « Surface / Construction State » d'EnergyPlus piloté par un planning) : l'état ouvert est la fenêtre de
l'étude ; l'état fermé est la même fenêtre vue avec sa fermeture, un vitrage « simple système » de U et de facteur
solaire donnés. Le planning dit, heure par heure, lequel des 2 joue. C'est le montage le plus simple qui rende les 2
effets d'un même objet :
  - LA NUIT, LA RÉSISTANCE AJOUTÉE : Uws = 1 / (1/Uw + ΔR) [S : règles Th-bât, version consolidée du 29/04/2026,
    fascicule Parois vitrées, p. 88, formule 10, qui reprend NF EN ISO 10077-1 ; lu le 09/12/2026] ;
  - LE JOUR, L'OMBRE : le facteur solaire de la baie fermée, gws = τ × g + α × Uws × Rse (voir facteur_solaire_ferme),
    et sa transmission lumineuse, la part du soleil qui passe le tablier.
Mesuré le 09/12/2026 (Chicago, janvier, une pièce de 5 × 5 m, baie de 6 m², Uw 2,6, ΔR 0,19) : la baie qui passe à
l'état fermé perd exactement ce que perd une baie fixe de U = Uws, à la décimale près (U effectif de nuit 1,43 contre
2,02 ouverte).

CE QUE LE MONTAGE NE REND PAS (ses limites) :
  - l'ombre d'un tablier se résume à un facteur solaire et une transmission lumineuse, les mêmes à toute incidence :
    une persienne ou des lames ne laissent pas passer plus le soleil bas que le soleil haut ;
  - la lame d'air entre le tablier et la vitre n'est pas calculée par EnergyPlus : son effet est dans ΔR, lu dans un
    texte, pour les conditions de la norme, et le même par vent fort ou par nuit calme ;
  - le coffre d'un volet roulant (son pont thermique, ses fuites) n'est pas compté ; ni les fuites d'air que la
    fermeture réduit ;
  - une baie ne porte qu'une protection devant la vitre : une fermeture et un BSO, ou 2 fermetures, sur la même baie
    sont refusés ;
  - l'état est celui de l'heure entière : une fermeture n'est pas à moitié baissée ;
  - au jour de base du chauffage (21 janvier, rayflect.puissance), le planning est lu à sa date : des volets fermés la
    nuit y sont fermés la nuit, la puissance à installer en tient compte ;
  - LA LUMIÈRE DU JOUR passe par un détour (ticket 5, 10/12/2026). EnergyPlus calcule ses coefficients de lumière du
    jour avec l'état de la baie au moment où il les calcule (la 1re heure des jours où il recalcule ses ombres, tous
    les `ombres_tous_les_n_jours` jours), et les garde jusqu'au calcul suivant : avant ce ticket, des volets fermés
    la nuit donnaient une pièce noire toute l'année (300 lux atteints 0 % du temps, contre 36 % volets ouverts, sur
    exemples/volets_roulants). Désormais un programme EMS met les baies à l'état ouvert pendant cette seule heure
    (_lumiere_baies_ouvertes) : EnergyPlus rend la lumière des baies ouvertes, et la part de chaque baie à 2 états
    au capteur (« Daylighting Window Reference Point Illuminance »). rayflect.lumiere.lire retire alors, aux heures
    fermées, ce que la fermeture arrête : toute la part de la baie derrière un tablier plein, (1 − τ) derrière une
    toile ou une persienne. Mesuré le 10/12/2026, EnergyPlus 25.2 : la lumière brute est celle de la baie nue à
    toute heure, sur une pièce de 6 × 5 m (baie de 4 m² au sud) et sur exemples/volets_roulants. Le prix : cette
    heure-là, la chaleur traverse une baie ouverte au lieu de fermée. Ombres tous les 30 jours : chauffage +0,3 kWh
    sur 2 739 (la pièce), +4 kWh sur 19 659 (l'exemple, 0,02 %), soleil entré inchangé ; ombres tous les jours :
    +4,8 kWh sur 2 735 pour la pièce (0,2 %). Le 1er pas de temps seul ne suffit pas : certains jours (le 30/06, le
    30/07 et le 29/08 de l'exemple), EnergyPlus gardait l'état fermé. Limites : la transmission lumineuse d'un
    tablier ou d'une toile est prise
    égale à sa transmission solaire [H], la même à toute incidence ; l'éblouissement se déduit de l'éclairement
    (rayflect.lumiere.fermer_les_baies), exact quand toutes les baies de la pièce se ferment ensemble, approché
    sinon. Rayflect ne compte pas d'éclairage électrique : aucun chiffre d'énergie n'en dépend.

LES VALEURS, et d'où elles viennent :
  - ΔR PAR TYPE DE FERMETURE [S : méthode 3CL-DPE 2021, annexe 1 de l'arrêté du 31 mars 2021, §3.3.3 « Coefficients
    Ujn des fenêtres/portes-fenêtres », p. 29 ; lue le 09/12/2026] : voir TYPES_DE_FERMETURE. Le tableau Ujn de la même
    page en découle : Ujn = (Uw + Uws) / 2, fermé la moitié du temps (vérifié sur ses 59 lignes le 09/12/2026) [D].
    À SAVOIR : la colonne de ce tableau titrée 0,15 est calculée avec 0,14 (la valeur des règles Th-U Ex, fascicule
    3/5, tableau X) ; le ΔR du volet roulant en aluminium reste celui du tableau des fermetures, 0,15 ;
  - LES CLASSES DE PERMÉABILITÉ DE NF EN 13125 : la norme n'a pas été lue. Les règles Th-bât (p. 89, formules 1 et 2)
    donnent ΔR = 0,80 Rs + Rg (classe 4, faible perméabilité) et 0,95 Rs + Rg (classe 5, très faible) pour une fermeture
    à face peu émissive, Rg étant la lame d'air non ventilée (tableau 18 : 0,17 m².K/W pour une émissivité de 0,90).
    Rayflect les applique à une face ordinaire avec Rg = 0,17 [H : même forme supposée pour une face ordinaire]. Les
    classes 1 à 3 ne sont pas reprises : leurs formules sont dans la norme, non lue ; donner alors `delta_r` ;
  - L'ABSORPTION DU TABLIER selon sa couleur [S : règles Th-bât 2026, fascicule Parois opaques, p. 258, tableau 66 :
    clair 0,4, moyen 0,6, sombre 0,8, noir 1,0] ; `couleur` « moyen » par défaut [H] ;
  - LA PART DU SOLEIL ABSORBÉ QUI ENTRE : α × U × Rse, Rse = 0,04 m².K/W [S : règles Th-bât 2026, p. 257, formule 259,
    et p. 258, tableau 67, facteur solaire d'une paroi opaque], appliquée à l'ensemble baie fermée [D] ;
  - LA TRANSMISSION SOLAIRE D'UN TABLIER : 0 pour un tablier plein [D] ; pour une persienne à ajours ou des lames
    baissées, 0,10 [H : aucune valeur lue ; elle dépend des ajours et de l'angle des lames] ;
  - LE STORE INTÉRIEUR : transmission 0,1 et réflexion 0,5, le store « MEDIUM REFLECT - LOW TRANS SHADE » du jeu de
    données d'EnergyPlus [S : EnergyPlus 25.2, DataSets/WindowShadeMaterials.idf, valeurs génériques, pas une mesure] ;
    ΔR = 0 [H : la valeur de NF EN 13125 pour un store intérieur n'a pas été lue] ; facteur solaire g × (1 − ρ) [D :
    la chaleur absorbée par le store reste dans la pièce, ce qu'il renvoie ressort sans perte ; borne basse de son
    effet] ;
  - LES TOILES (store banne, store vertical) : « claire » transmission 0,1, réflexion 0,5 ; « sombre » 0,1 et 0,2 [S : le
    même jeu de données d'EnergyPlus, stores MEDIUM REFLECT - LOW TRANS et LOW REFLECT - LOW TRANS ; le nom de teinte est
    un choix, H]. Aucune mesure de toile n'a été lue : la donner (EN 410 ou EN 14500) quand elle est connue. Une toile
    n'ajoute pas de résistance [H]. Les règles Th-bât (p. 66) ne couvrent pas les protections à projection, stores
    bannes compris.

LES OCCUPANTS manœuvrent. Sans hasard, comme ailleurs dans le dépôt :
  - `la_nuit` : fermées chaque nuit, de `heures_de_nuit` à l'heure des occupants (rayflect.horloge) ;
  - `le_jour` : « chaleur », fermées aux `heures_de_jour` quand il fait plus de `seuil_exterieur_c` dehors, 25 °C par
    défaut [H : le domaine de la mesure de RENOPTIM, « au-dessus de 25 °C dehors », pris pour seuil] ; « toujours »,
    fermées aux `heures_de_jour` des `mois` donnés ;
  - `assiduite` : la part des jours (ou des nuits) où l'on ferme, répartie sans hasard (rayflect.aeration.retenue) ;
    aucune entrée du catalogue ne mesure les jours de fermeture des volets : un nombre seulement ;
  - `part_des_occupants` : la part des baies visées qu'on manœuvre, les autres restent ouvertes ; un nombre, ou
    « renoptim_protections_canicule » (35 % des protections fermées en journée au-dessus de 25 °C dehors, logement :
    rayflect.comportements). Sur peu de baies, la part se joue en baies entières : le compte rendu dit combien.
Aucune fermeture n'est supposée : le bâtiment n'en a que si l'étude en pose, et un scénario sans fermeture garde ses
chiffres (essai de non-régression).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple, Union

from rayflect import extensions

NOM_FERMETURE = "fermeture"
NOM_STORE = "store_toile"


@dataclass(frozen=True)
class TypeDeFermeture:
    libelle: str
    delta_r: float              # m².K/W
    origine: str
    transmission: float         # la part du soleil qui passe le tablier fermé
    interieur: bool = False


_3CL = "[S] 3CL-DPE 2021, §3.3.3, p. 29"
TYPES_DE_FERMETURE: Dict[str, TypeDeFermeture] = {
    "volet_roulant_alu": TypeDeFermeture("volet roulant en aluminium", 0.15, _3CL, 0.0),
    "volet_roulant_pvc": TypeDeFermeture("volet roulant en PVC ou en bois, tablier de 12 mm au plus", 0.19, _3CL, 0.0),
    "volet_roulant_pvc_epais": TypeDeFermeture("volet roulant en PVC ou en bois, tablier de plus de 12 mm", 0.25, _3CL,
                                               0.0),
    "volet_battant": TypeDeFermeture("volet battant ou persienne coulissante, PVC ou bois, 22 mm au plus", 0.19, _3CL,
                                     0.0),
    "volet_battant_epais": TypeDeFermeture("volet battant ou persienne coulissante, PVC ou bois, plus de 22 mm", 0.25,
                                           _3CL, 0.0),
    "fermeture_isolee": TypeDeFermeture("fermeture isolée sans ajours", 0.25, _3CL, 0.0),
    "fermeture_sans_ajours": TypeDeFermeture("fermeture sans ajours", 0.15, _3CL, 0.0),
    "persienne_a_ajours": TypeDeFermeture("volet battant ou persienne à ajours fixes", 0.08, _3CL, 0.10),
    "store_venitien_exterieur": TypeDeFermeture("jalousie, lames orientables, store vénitien extérieur", 0.08, _3CL,
                                                0.10),
    "store_interieur": TypeDeFermeture("store intérieur en toile", 0.0, "[H] aucune valeur lue (NF EN 13125)", 0.10,
                                       interieur=True),
}
TRANSMISSION_DES_AJOURS = 0.10          # [H] persienne à ajours, lames baissées : aucune valeur lue
STORE_INTERIEUR = (0.10, 0.50)          # [S] EnergyPlus, DataSets/WindowShadeMaterials.idf : transmission, réflexion

COULEURS = {"clair": 0.4, "moyen": 0.6, "sombre": 0.8, "noir": 1.0}   # [S] Th-bât 2026, tableau 66, p. 258
COULEUR_PAR_DEFAUT = "moyen"            # [H]
RSE = 0.04                              # [S] Th-bât 2026, tableau 67, p. 258, conditions C
RG_LAME_NON_VENTILEE = 0.17             # [S] Th-bât 2026, Parois vitrées, tableau 18, p. 90, émissivité 0,90
CLASSES = {4: 0.80, 5: 0.95}            # [S] Th-bât 2026, p. 89, formules 1 et 2 (face peu émissive), voir l'en-tête
HEURES_DE_NUIT = (21, 7)                # [H]
HEURES_DE_JOUR = (9, 19)                # [H]
SEUIL_EXTERIEUR_C = 25.0                # [H] le domaine de la mesure RENOPTIM, pris pour seuil
LE_JOUR = ("jamais", "chaleur", "toujours")
MINIMUM_DU_MOTEUR = 0.001               # EnergyPlus veut un facteur solaire et une transmission au-dessus de 0

TOILES = {"claire": (0.10, 0.50), "sombre": (0.10, 0.20)}   # [S] EnergyPlus, WindowShadeMaterials.idf ; noms [H]
POSES = ("banne", "vertical")
DEPLOIEMENTS = ("soleil", "saison", "toujours")
SEUIL_SOLEIL_W_M2 = 150.0               # le seuil des BSO du dépôt (protections_solaires.BSO), soleil direct ici
MOIS_DE_SAISON = (5, 9)                 # [H] de mai à septembre, comme les lames saisonnières
A_SAVOIR_LUMIERE = ("lumière du jour : calculée baies ouvertes, puis corrigée heure par heure, aux heures fermées, de "
                    "ce que la fermeture arrête ; transmission lumineuse prise égale à la transmission solaire [H] ; "
                    "l'éblouissement s'en déduit (rayflect.fermetures)")
BAIES_A_2_ETATS = "baies_a_2_etats"     # la clé du contexte : par scénario, par baie, (pièce, états, transmission)
PROGRAMME_LUMIERE = "RayflectLumiereBaiesOuvertes"
ECLAIREMENTS_PAR_BAIE = ("Daylighting Window Reference Point 1 Illuminance",
                         "Daylighting Window Reference Point 2 Illuminance")
AVANCEE_BANNE_M = 1.5                   # [H]
INCLINAISON_BANNE_DEG = 20.0            # [H] la toile descend de 20° sous l'horizontale


def _heures(nom: str, valeur) -> Tuple[int, int]:
    heures = tuple(valeur)
    if len(heures) != 2 or any(isinstance(h, bool) or not isinstance(h, int) or not 0 <= h <= 24 for h in heures) \
            or heures[0] == heures[1]:
        raise ValueError(f"{nom} : 2 heures entières de 0 à 24, différentes, par exemple [21, 7]")
    return heures


def _mois(valeur) -> Tuple[int, int]:
    mois = tuple(valeur)
    if len(mois) != 2 or any(isinstance(m, bool) or not isinstance(m, int) or not 1 <= m <= 12 for m in mois):
        raise ValueError("mois : 2 mois de 1 à 12, le premier et le dernier compris, par exemple [6, 8]")
    return mois


def _part(nom: str, valeur) -> None:
    if isinstance(valeur, bool) or not isinstance(valeur, (int, float)) or not 0.0 <= valeur <= 1.0:
        raise ValueError(f"{nom} : une part, de 0 à 1")


def _portee(fiche) -> None:
    from rayflect.protections_solaires import controler_la_portee

    niveaux, baies = controler_la_portee(fiche.niveaux, fiche.baies)
    object.__setattr__(fiche, "niveaux", niveaux)
    object.__setattr__(fiche, "baies", baies)


def _orientations(valeur) -> Optional[Tuple[str, ...]]:
    from rayflect.protections_solaires import SECTEURS

    if valeur is None:
        return None
    rendu = tuple(valeur)
    inconnues = [o for o in rendu if o not in SECTEURS]
    if inconnues or not rendu:
        raise ValueError(f"orientations : {', '.join(map(str, inconnues)) or 'aucune'} ; connues : {', '.join(SECTEURS)}")
    return rendu


@dataclass(frozen=True)
class Fermeture:
    """Une fermeture que le bâtiment a déjà, et la façon dont les occupants la manœuvrent. Voir l'en-tête."""
    fermeture: Optional[str] = None
    couleur: str = COULEUR_PAR_DEFAUT
    la_nuit: bool = True
    heures_de_nuit: Tuple[int, int] = HEURES_DE_NUIT
    le_jour: str = "jamais"
    heures_de_jour: Tuple[int, int] = HEURES_DE_JOUR
    seuil_exterieur_c: float = SEUIL_EXTERIEUR_C
    mois: Optional[Tuple[int, int]] = None
    assiduite: float = 1.0
    part_des_occupants: Optional[Union[float, str]] = None
    delta_r: Optional[float] = None
    classe_de_permeabilite: Optional[int] = None
    r_propre: Optional[float] = None
    transmission_solaire: Optional[float] = None
    orientations: Optional[Tuple[str, ...]] = None
    niveaux: Optional[Tuple[int, ...]] = None     # les rangs des niveaux visés ; tous par défaut
    baies: Optional[Tuple[str, ...]] = None       # les noms des baies données visées ([[batiment.baie]])
    en_permanence: bool = False                   # fermée à toute heure de l'année (la_nuit et le_jour sans effet)

    def __post_init__(self) -> None:
        from rayflect import comportements

        if self.fermeture not in TYPES_DE_FERMETURE:
            raise ValueError(f"fermeture : « {self.fermeture} » ; à donner parmi {', '.join(TYPES_DE_FERMETURE)}")
        if self.couleur not in COULEURS:
            raise ValueError(f"couleur : « {self.couleur} » ; connues : {', '.join(COULEURS)}")
        if not isinstance(self.la_nuit, bool):
            raise ValueError("la_nuit : vrai ou faux")
        object.__setattr__(self, "heures_de_nuit", _heures("heures_de_nuit", self.heures_de_nuit))
        object.__setattr__(self, "heures_de_jour", _heures("heures_de_jour", self.heures_de_jour))
        if self.le_jour not in LE_JOUR:
            raise ValueError(f"le_jour : « {self.le_jour} » ; connus : {', '.join(LE_JOUR)}")
        if isinstance(self.seuil_exterieur_c, bool) or not isinstance(self.seuil_exterieur_c, (int, float)):
            raise ValueError("seuil_exterieur_c : une température en °C")
        if self.mois is not None:
            object.__setattr__(self, "mois", _mois(self.mois))
        if self.le_jour == "toujours" and self.mois is None:
            raise ValueError("le_jour = \"toujours\" : donner les mois, par exemple mois = [6, 8]")
        if isinstance(self.assiduite, str):
            raise ValueError("assiduite : un nombre de 0 à 1 ; aucune entrée du catalogue ne mesure les jours où l'on "
                             "ferme les volets (les « part de journées » mesurent des fenêtres ouvertes)")
        _part("assiduite", self.assiduite)
        if isinstance(self.part_des_occupants, str):
            comportements.lire(self.part_des_occupants, ("part_fermee_protections",))
        elif self.part_des_occupants is not None:
            _part("part_des_occupants", self.part_des_occupants)
        donnees = [n for n in ("delta_r", "classe_de_permeabilite") if getattr(self, n) is not None]
        if len(donnees) > 1:
            raise ValueError("delta_r et classe_de_permeabilite disent tous 2 la résistance ajoutée : l'un ou l'autre")
        if self.delta_r is not None and (isinstance(self.delta_r, bool) or not isinstance(self.delta_r, (int, float))
                                         or not 0.0 <= self.delta_r <= 1.0):
            raise ValueError("delta_r : une résistance en m².K/W, de 0 à 1")
        if self.classe_de_permeabilite is not None:
            if self.classe_de_permeabilite not in CLASSES:
                raise ValueError("classe_de_permeabilite : 4 ou 5 seulement ; les formules des classes 1 à 3 sont dans "
                                 "NF EN 13125, non lue : donner delta_r")
            if self.r_propre is None:
                raise ValueError("classe_de_permeabilite demande r_propre, la résistance du tablier seul (m².K/W)")
        if self.r_propre is not None:
            if self.classe_de_permeabilite is None:
                raise ValueError("r_propre : seulement avec classe_de_permeabilite")
            if isinstance(self.r_propre, bool) or not isinstance(self.r_propre, (int, float)) or not 0 <= self.r_propre <= 2:
                raise ValueError("r_propre : une résistance en m².K/W, de 0 à 2")
        if self.transmission_solaire is not None:
            _part("transmission_solaire", self.transmission_solaire)
            if self.transmission_solaire >= 1.0:
                raise ValueError("transmission_solaire : moins de 1")
        object.__setattr__(self, "orientations", _orientations(self.orientations))
        _portee(self)
        if not isinstance(self.en_permanence, bool):
            raise ValueError("en_permanence : vrai ou faux")
        if self.en_permanence and (self.le_jour != "jamais" or self.assiduite != 1.0 or self.part_des_occupants is not None):
            raise ValueError("en_permanence : fermée à toute heure, pour toutes les baies visées ; le_jour, assiduite et "
                             "part_des_occupants n'ont rien à y dire")

    @property
    def type(self) -> TypeDeFermeture:
        return TYPES_DE_FERMETURE[self.fermeture]

    def resistance(self) -> Tuple[float, str]:
        """ΔR (m².K/W) et d'où il vient."""
        if self.delta_r is not None:
            return float(self.delta_r), "donné"
        if self.classe_de_permeabilite is not None:
            a = CLASSES[self.classe_de_permeabilite]
            return (round(a * self.r_propre + RG_LAME_NON_VENTILEE, 3),
                    f"classe {self.classe_de_permeabilite} : {a:g} × {self.r_propre:g} + {RG_LAME_NON_VENTILEE:g} "
                    f"[S : Th-bât 2026, p. 89-90 ; forme supposée pour une face ordinaire, H]")
        return self.type.delta_r, self.type.origine

    def transmission(self) -> Tuple[float, str]:
        if self.transmission_solaire is not None:
            return float(self.transmission_solaire), "donnée"
        if self.type.interieur:
            return STORE_INTERIEUR[0], "[S] jeu de données d'EnergyPlus, valeur générique"
        t = self.type.transmission
        return t, "tablier plein [D]" if t == 0.0 else "[H] aucune valeur lue"

    @property
    def la_part(self) -> float:
        from rayflect import comportements

        if isinstance(self.part_des_occupants, str):
            return comportements.lire(self.part_des_occupants, ("part_fermee_protections",)).valeur
        return 1.0 if self.part_des_occupants is None else float(self.part_des_occupants)


@dataclass(frozen=True)
class StoreToile:
    """Un store en toile, extérieur : projeté au-dessus de la baie (banne) ou tendu devant elle (vertical)."""
    pose: str = "banne"
    deploiement: str = "soleil"
    toile: str = "claire"
    transmission_solaire: Optional[float] = None
    reflexion_solaire: Optional[float] = None
    seuil_soleil_w_m2: float = SEUIL_SOLEIL_W_M2
    mois: Tuple[int, int] = MOIS_DE_SAISON
    avancee_m: float = AVANCEE_BANNE_M
    inclinaison_deg: float = INCLINAISON_BANNE_DEG
    orientations: Optional[Tuple[str, ...]] = ("E", "SE", "S", "SO", "O")
    niveaux: Optional[Tuple[int, ...]] = None     # les rangs des niveaux visés ; tous par défaut
    baies: Optional[Tuple[str, ...]] = None       # les noms des baies données visées ([[batiment.baie]])

    def __post_init__(self) -> None:
        _portee(self)
        if self.pose not in POSES:
            raise ValueError(f"pose : « {self.pose} » ; connues : {', '.join(POSES)}")
        if self.deploiement not in DEPLOIEMENTS:
            raise ValueError(f"deploiement : « {self.deploiement} » ; connus : {', '.join(DEPLOIEMENTS)}")
        if self.toile not in TOILES:
            raise ValueError(f"toile : « {self.toile} » ; connues : {', '.join(TOILES)}")
        if (self.transmission_solaire is None) != (self.reflexion_solaire is None):
            raise ValueError("transmission_solaire et reflexion_solaire se donnent ensemble (mesurées sur la toile)")
        if self.transmission_solaire is not None:
            _part("transmission_solaire", self.transmission_solaire)
            _part("reflexion_solaire", self.reflexion_solaire)
            if self.transmission_solaire + self.reflexion_solaire >= 1.0 or self.transmission_solaire <= 0:
                raise ValueError("transmission_solaire + reflexion_solaire : moins de 1, et une transmission au-dessus de 0")
        if isinstance(self.seuil_soleil_w_m2, bool) or not isinstance(self.seuil_soleil_w_m2, (int, float)) \
                or self.seuil_soleil_w_m2 < 0:
            raise ValueError("seuil_soleil_w_m2 : un éclairement en W/m², 0 ou plus")
        object.__setattr__(self, "mois", _mois(self.mois))
        if isinstance(self.avancee_m, bool) or not isinstance(self.avancee_m, (int, float)) or not 0.2 <= self.avancee_m <= 5:
            raise ValueError("avancee_m : de 0,2 à 5 m")
        if isinstance(self.inclinaison_deg, bool) or not isinstance(self.inclinaison_deg, (int, float)) \
                or not 0 <= self.inclinaison_deg <= 80:
            raise ValueError("inclinaison_deg : de 0 à 80°, sous l'horizontale")
        object.__setattr__(self, "orientations", _orientations(self.orientations))

    def optique(self) -> Tuple[float, float, str]:
        """Transmission et réflexion solaires de la toile, et d'où elles viennent."""
        if self.transmission_solaire is not None:
            return float(self.transmission_solaire), float(self.reflexion_solaire), "données"
        t, r = TOILES[self.toile]
        return t, r, (f"toile « {self.toile} » : valeurs génériques du jeu de données d'EnergyPlus (WindowShadeMaterials), "
                      f"pas une mesure [S, nom de teinte H]")


# ─────────────────────────────────────────── La physique ───────────────────────────────────────────

def u_ferme(uw: float, delta_r: float) -> float:
    """Uws = 1 / (1/Uw + ΔR) [S : Th-bât 2026, Parois vitrées, formule 10]."""
    return 1.0 / (1.0 / uw + delta_r)


def ujn(uw: float, delta_r: float) -> float:
    """Le Ujn de la 3CL : la moyenne de la baie ouverte et fermée, fermée la moitié du temps [D, vérifié par un essai
    sur le tableau de la 3CL, p. 29-30]."""
    return (uw + u_ferme(uw, delta_r)) / 2.0


def facteur_solaire_ferme(g: float, u_ws: float, transmission: float, absorption: float, interieur: bool = False,
                          reflexion: Optional[float] = None) -> float:
    """Le facteur solaire de la baie fermée.

    Extérieure : ce qui passe le tablier traverse la fenêtre (τ × g), ce que le tablier absorbe rentre en partie, comme
    à travers une paroi opaque : α × U × Rse [S : Th-bât 2026, formule 259], U étant celui de la baie fermée [D].
    Intérieure : g × (1 − ρ) [D, voir l'en-tête]."""
    if interieur:
        rendu = g * (1.0 - (reflexion if reflexion is not None else STORE_INTERIEUR[1]))
    else:
        rendu = transmission * g + absorption * u_ws * RSE
    return min(0.99, max(MINIMUM_DU_MOTEUR, rendu))


def _vitrage(baie) -> Tuple[float, float, float]:
    """(Uw, g, transmission lumineuse) d'une baie au vitrage « simple système ». Lève ValueError sinon."""
    from honeybee_energy.construction.window import WindowConstruction
    from honeybee_energy.material.glazing import EnergyWindowMaterialSimpleGlazSys

    construction = baie.properties.energy.construction
    if not isinstance(construction, WindowConstruction) or construction.has_shade or getattr(construction, "is_dynamic", False):
        raise ValueError(f"la baie {baie.identifier} porte déjà une protection devant la vitre "
                         f"({construction.identifier}) : une seule par baie (fermeture, store vertical, BSO, lames pilotées)")
    couches = construction.materials
    if len(couches) != 1 or not isinstance(couches[0], EnergyWindowMaterialSimpleGlazSys):
        raise ValueError(f"la baie {baie.identifier} n'a pas un vitrage « simple système » (U et facteur solaire)")
    verre = couches[0]
    return verre.u_factor, verre.shgc, verre.vt


# ─────────────────────────────────────────── Les occupants ───────────────────────────────────────────

def etats(fermeture: Fermeture, horloge=None, t_exterieure_c: Optional[Sequence[float]] = None) -> List[int]:
    """Les 8 760 heures (en heure normale, l'ordre de la météo), à 1 quand la fermeture est fermée.

    Les heures et les mois se lisent à l'horloge des occupants ; la température, à l'heure de la météo."""
    from rayflect import aeration
    from rayflect import horloge as horloges

    horloge = horloge or horloges.Horloge()
    if fermeture.en_permanence:
        return [1] * horloges.HEURES_DE_L_ANNEE
    if fermeture.le_jour == "chaleur" and (t_exterieure_c is None or len(t_exterieure_c) != horloges.HEURES_DE_L_ANNEE):
        raise ValueError("fermeture fermée à la chaleur : il faut les 8 760 températures extérieures de la météo")
    nuits: List[Optional[int]] = []
    jours: List[Optional[int]] = []
    for k in range(horloges.HEURES_DE_L_ANNEE):
        jour, heure = horloge.legale(k)
        nuits.append(aeration.unite(jour, heure, fermeture.heures_de_nuit) if fermeture.la_nuit else None)
        u = None
        if fermeture.le_jour != "jamais":
            u = aeration.unite(jour, heure, fermeture.heures_de_jour)
            if u is not None and fermeture.mois is not None:
                premier, dernier = fermeture.mois
                m = jour.month
                if not (premier <= m <= dernier if premier <= dernier else (m >= premier or m <= dernier)):
                    u = None
            if u is not None and fermeture.le_jour == "chaleur" and not t_exterieure_c[k] > fermeture.seuil_exterieur_c:
                u = None
        jours.append(u)

    def retenues(unites: List[Optional[int]]) -> set:
        rangs: Dict[int, int] = {}
        for u in unites:
            if u is not None and u not in rangs:
                rangs[u] = len(rangs)
        return {u for u, rang in rangs.items() if aeration.retenue(rang, fermeture.assiduite)}

    nuits_fermees, jours_fermes = retenues(nuits), retenues(jours)
    return [1 if (n is not None and n in nuits_fermees) or (j is not None and j in jours_fermes) else 0
            for n, j in zip(nuits, jours)]


def _baies_visees(modele, fiche) -> list:
    from rayflect.protections_solaires import visees

    return visees(modele, fiche.orientations, fiche.niveaux, fiche.baies)


def _ou(fiche) -> str:
    """Ce que la fiche vise, en clair, pour le message d'une sélection vide."""
    morceaux = [f"façades {', '.join(fiche.orientations)}" if fiche.orientations and fiche.baies is None else ""]
    morceaux += [f"niveaux {', '.join(map(str, fiche.niveaux))}" if fiche.niveaux else "",
                 f"baies {', '.join(fiche.baies)}" if fiche.baies else ""]
    return ", ".join(m for m in morceaux if m) or "toutes les façades"


def _planning(nom: str, valeurs: Sequence[float], horloge, limites):
    from honeybee_energy.schedule.fixedinterval import ScheduleFixedInterval

    # Rangé à l'heure normale : écrit pour qu'EnergyPlus ne le décale pas une 2e fois à l'heure d'été (rayflect.horloge).
    a_ecrire = horloge.pour_energyplus(valeurs) if horloge is not None else list(valeurs)
    return ScheduleFixedInterval(nom, a_ecrire, limites)


def _noter(contexte: dict, baie, etats_: Sequence[int], rapport: float) -> None:
    """Retient, pour la lumière du jour, la pièce de la baie, ses états heure par heure et la part de la lumière qui
    passe la baie fermée (rayflect.lumiere.lire)."""
    piece = baie.parent.parent if baie.parent is not None else None
    par_scenario = contexte.setdefault(BAIES_A_2_ETATS, {}).setdefault(contexte.get("scenario"), {})
    par_scenario[baie.identifier] = (piece.identifier if piece is not None else None, etats_, rapport)


def _a_2_etats(baie, nom: str, u_ws: float, g_ws: float, tl_ws: float, planning, faites: dict) -> None:
    """Pose sur la baie la construction à 2 états : 0 la fenêtre de l'étude, 1 la fenêtre fermée."""
    from honeybee_energy.construction.dynamic import WindowConstructionDynamic
    from honeybee_energy.construction.window import WindowConstruction
    from honeybee_energy.material.glazing import EnergyWindowMaterialSimpleGlazSys

    ouverte = baie.properties.energy.construction
    cle = (ouverte.identifier, planning.identifier)
    if cle not in faites:
        numero = len(faites)
        etat_ouvert = ouverte.duplicate()
        etat_ouvert.identifier = f"{ouverte.identifier}_{nom}_{numero}_ouverte"
        verre = EnergyWindowMaterialSimpleGlazSys(f"{ouverte.identifier}_{nom}_{numero}_verre_ferme", round(u_ws, 4),
                                                  round(g_ws, 4), round(max(MINIMUM_DU_MOTEUR, tl_ws), 4))
        fermee = WindowConstruction(f"{ouverte.identifier}_{nom}_{numero}_fermee", [verre])
        faites[cle] = WindowConstructionDynamic(f"{ouverte.identifier}_{nom}_{numero}", [etat_ouvert, fermee], planning)
    baie.properties.energy.construction = faites[cle]


def poser_fermeture(modele, fermeture: Fermeture, contexte: dict) -> str:
    """Pose la fermeture sur les baies visées. Rien n'est ajouté au fichier : tout passe par le modèle."""
    from rayflect import aeration, comportements
    import honeybee_energy.lib.scheduletypelimits as limites

    baies = _baies_visees(modele, fermeture)
    if not baies:
        raise ValueError(f"aucune baie sur {_ou(fermeture)}")
    delta_r, origine_r = fermeture.resistance()
    tau, origine_tau = fermeture.transmission()
    alpha = COULEURS[fermeture.couleur] * (1.0 - tau)
    a_dire = contexte.setdefault("a_dire", [])
    manoeuvrees = [b for rang, b in enumerate(baies) if aeration.retenue(rang, fermeture.la_part)]
    if not fermeture.la_nuit and fermeture.le_jour == "jamais" and not fermeture.en_permanence:
        a_dire.append(f"fermeture « {fermeture.type.libelle} » : jamais fermée ; rien ne change")
        return ""
    epw = contexte.get("epw")
    temperatures = list(epw.dry_bulb_temperature.values) if epw is not None else None
    horloge = contexte.get("horloge")
    valeurs = etats(fermeture, horloge, temperatures)
    numero = contexte["n_fermetures"] = contexte.get("n_fermetures", 0) + 1
    planning = _planning(f"fermeture_{numero}", valeurs, horloge, limites.on_off)
    faites: dict = {}
    exemples = []
    for baie in manoeuvrees:
        uw, g, tl = _vitrage(baie)
        u_ws = u_ferme(uw, delta_r)
        g_ws = facteur_solaire_ferme(g, u_ws, tau, alpha, fermeture.type.interieur)
        tl_ws = tl * tau
        _a_2_etats(baie, f"fermeture{numero}", u_ws, g_ws, tl_ws, planning, faites)
        _noter(contexte, baie, valeurs, tau)
        exemples.append((uw, u_ws, g, g_ws))
    quand = []
    if fermeture.en_permanence:
        quand.append("à toute heure (en_permanence)")
    elif fermeture.la_nuit:
        quand.append(f"la nuit de {fermeture.heures_de_nuit[0]} h à {fermeture.heures_de_nuit[1]} h")
    if fermeture.le_jour == "chaleur" and not fermeture.en_permanence:
        quand.append(f"le jour de {fermeture.heures_de_jour[0]} h à {fermeture.heures_de_jour[1]} h au-dessus de "
                     f"{fermeture.seuil_exterieur_c:g} °C dehors")
    elif fermeture.le_jour == "toujours":
        quand.append(f"le jour de {fermeture.heures_de_jour[0]} h à {fermeture.heures_de_jour[1]} h, des mois "
                     f"{fermeture.mois[0]} à {fermeture.mois[1]}")
    uw, u_ws, g, g_ws = exemples[0] if exemples else (0, 0, 0, 0)
    a_dire.append(
        f"fermeture « {fermeture.type.libelle} », couleur {fermeture.couleur} (absorption "
        f"{COULEURS[fermeture.couleur]:g}, Th-bât tableau 66 [S]) : ΔR = {delta_r:g} m².K/W ({origine_r}) ; "
        f"Uw {uw:.2f} → {u_ws:.2f} W/m².K fermée (Th-bât, formule 10 [S]) ; facteur solaire {g:.2f} → {g_ws:.3f} fermée "
        f"(transmission du tablier {tau:g}, {origine_tau}) ; fermée {' et '.join(quand)}, à l'heure des occupants "
        f"[H], {sum(valeurs)} heures dans l'année"
        + (f", {fermeture.assiduite:g} des jours" if fermeture.assiduite < 1 else "")
        + f" ; {len(manoeuvrees)} baies manœuvrées sur {len(baies)}"
        + (f" ({_ou(fermeture)})" if fermeture.niveaux or fermeture.baies else ""))
    if isinstance(fermeture.part_des_occupants, str):
        entree = comportements.lire(fermeture.part_des_occupants, ("part_fermee_protections",))
        a_dire.append(comportements.dire(entree))
        avertir = comportements.avertissement(entree, contexte.get("usage"))
        if avertir:
            a_dire.append(avertir)
    a_dire.append(A_SAVOIR_LUMIERE)
    if fermeture.classe_de_permeabilite is None and fermeture.delta_r is None and fermeture.type.interieur:
        a_dire.append("à savoir : store intérieur sans résistance ajoutée (aucune valeur lue) ; donner delta_r s'il est "
                      "connu")
    return ""


def deployee(store: StoreToile, horloge=None, soleil_w_m2: Optional[Sequence[float]] = None) -> List[int]:
    """Les 8 760 heures (en heure normale) à 1 quand la toile est déployée. `soleil_w_m2` : le soleil direct sur la
    façade, heure par heure, pour un déploiement au soleil."""
    from rayflect import horloge as horloges

    horloge = horloge or horloges.Horloge()
    if store.deploiement == "toujours":
        return [1] * horloges.HEURES_DE_L_ANNEE
    premier, dernier = store.mois
    rendu = []
    for k in range(horloges.HEURES_DE_L_ANNEE):
        m = horloge.legale(k)[0].month
        dans = premier <= m <= dernier if premier <= dernier else (m >= premier or m <= dernier)
        if store.deploiement == "soleil":
            dans = dans and soleil_w_m2 is not None and soleil_w_m2[k] > store.seuil_soleil_w_m2
        rendu.append(1 if dans else 0)
    return rendu


def poser_store(modele, store: StoreToile, contexte: dict) -> str:
    """Pose les stores en toile sur les baies visées. Rien n'est ajouté au fichier : tout passe par le modèle."""
    from honeybee_energy.construction.shade import ShadeConstruction
    import honeybee_energy.lib.scheduletypelimits as limites

    from rayflect import bso_occupants

    baies = _baies_visees(modele, store)
    if not baies:
        raise ValueError(f"aucune baie sur {_ou(store)}")
    tau, rho, origine = store.optique()
    horloge = contexte.get("horloge")
    numero = contexte["n_stores"] = contexte.get("n_stores", 0) + 1
    epw = contexte.get("epw")
    plannings: Dict[int, object] = {}
    heures: Dict[int, int] = {}
    deployes: Dict[int, List[int]] = {}
    faites: dict = {}
    toile = ShadeConstruction(f"toile_{numero}", rho, rho)
    for baie in baies:
        azimut = int(round(baie.azimuth)) % 360
        cle = azimut if store.deploiement == "soleil" else 0
        if cle not in plannings:
            soleil = None
            if store.deploiement == "soleil":
                if epw is None:
                    raise ValueError("un store déployé au soleil demande la météo de l'étude")
                soleil = bso_occupants.soleil_direct_sur_facade(epw, float(azimut))
            valeurs = deployee(store, horloge, soleil)
            heures[cle] = sum(valeurs)
            deployes[cle] = valeurs
            if store.pose == "banne":
                # La transmission d'une surface d'ombre : 1 toile repliée, celle de la toile déployée [S : EnergyPlus,
                # Shading:Building:Detailed, « Transmittance Schedule Name », vaut pour le direct et le diffus]. Pas pour
                # les reflets : l'étude les coupe (environnement.regler_pour_des_masques_transparents).
                valeurs = [round(tau, 4) if v else 1.0 for v in valeurs]
                plannings[cle] = _planning(f"store_toile_{numero}_{cle}", valeurs, horloge, limites.fractional)
            else:
                plannings[cle] = _planning(f"store_toile_{numero}_{cle}", valeurs, horloge, limites.on_off)
        if store.pose == "banne":
            for ombre in baie.overhang(store.avancee_m, store.inclinaison_deg, base_name=f"{baie.identifier}_banne{numero}"):
                ombre.properties.energy.construction = toile
                ombre.properties.energy.transmittance_schedule = plannings[cle]
        else:
            uw, g, tl = _vitrage(baie)
            alpha = 1.0 - tau - rho
            g_ws = facteur_solaire_ferme(g, uw, tau, alpha)
            _a_2_etats(baie, f"toile{numero}", uw, g_ws, tl * tau, plannings[cle], faites)
            _noter(contexte, baie, deployes[cle], tau)
    quand = {"soleil": f"quand le soleil direct sur la façade dépasse {store.seuil_soleil_w_m2:g} W/m², des mois "
                       f"{store.mois[0]} à {store.mois[1]}",
             "saison": f"des mois {store.mois[0]} à {store.mois[1]}, à toute heure", "toujours": "toute l'année"}
    pose = (f"store banne de {store.avancee_m:g} m, incliné de {store.inclinaison_deg:g}° [H]" if store.pose == "banne"
            else "store vertical en toile devant la vitre, sans résistance ajoutée [H]")
    if store.pose == "vertical":
        contexte.setdefault("a_dire", []).append(A_SAVOIR_LUMIERE)
    contexte.setdefault("a_dire", []).append(
        f"{pose} sur {len(baies)} baies : transmission {tau:g}, réflexion {rho:g} ({origine}) ; déployé "
        f"{quand[store.deploiement]}, {max(heures.values())} heures au plus dans l'année")
    return ""


def retoucher(texte: str, _pose, contexte: dict) -> str:
    """Les plannings des fermetures et des stores, nommés sans leur chemin dans le fichier d'EnergyPlus.

    Honeybee écrit le chemin entier du fichier d'un ScheduleFixedInterval ; EnergyPlus, lancé avec « -x » comme le fait
    rayflect.moteur, ne le trouve pas quand ce chemin porte un accent (mesuré le 07/12/2026, rayflect.aeration
    ._planning_assidu ; revu le 09/12/2026 sur un scénario « fermés la nuit »). Le fichier est copié dans le dossier du
    calcul et nommé seul : il y est cherché, et trouvé."""
    import re
    import shutil
    from pathlib import Path

    dossier = Path(contexte["dossier"])

    def nommer(trouve) -> str:
        chemin = Path(trouve.group(2).strip())
        if not chemin.name.startswith(("fermeture_", "store_toile_")) or not chemin.is_file():
            return trouve.group(0)
        if chemin.parent.resolve() != dossier.resolve():
            shutil.copyfile(chemin, dossier / chemin.name)
        return f"{trouve.group(1)}{chemin.name},{trouve.group(3)}"

    motif = r"(Schedule:File,\s*[^,]+,\s*!-[^\n]*\n\s*[^,]+,\s*!-[^\n]*\n\s*)([^,\n]+),([^\n]*!- file name)"
    return _lumiere_baies_ouvertes(re.sub(motif, nommer, texte), contexte)


def _frequence_des_ombres(texte: str) -> int:
    """Tous les combien de jours EnergyPlus recalcule ses ombres, et avec elles ses coefficients de lumière du jour."""
    import re

    trouve = re.search(r"^\s*ShadowCalculation\s*,(.*?);", texte, re.DOTALL | re.MULTILINE)
    if trouve is None:
        raise ValueError("pas d'objet ShadowCalculation dans le fichier : la lumière du jour des baies à 2 états ne se "
                         "corrige pas")
    champs = [ligne.split("!")[0] for ligne in trouve.group(1).splitlines()]
    champs = [c.strip() for c in ",".join(champs).split(",") if c.strip()]
    if len(champs) < 3 or champs[1].lower() != "periodic" or not champs[2].isdigit():
        raise ValueError(f"ShadowCalculation : « Periodic » et un nombre de jours attendus, lu {champs[:3]}")
    return int(champs[2])


def _lumiere_baies_ouvertes(texte: str, contexte: dict) -> str:
    """Les coefficients de lumière du jour calculés baie ouverte, et l'éclairement de chaque baie à 2 états en sortie.

    EnergyPlus calcule ses coefficients de lumière du jour avec l'état de la baie de cet instant, dans la 1re heure
    des jours où il recalcule ses ombres (le 1er jour de l'année, puis tous les `ombres_tous_les_n_jours` jours :
    mesuré le 10/12/2026, EnergyPlus 25.2), et les garde jusqu'au calcul suivant. Un programme met les baies à
    l'état ouvert à chaque pas de temps de cette heure, avant l'initialisation du bilan (le calcul y voit la baie
    ouverte ; à un point plus tardif, il la voit fermée) ; celui de Honeybee les remet à leur état ensuite. La lumière
    rendue est alors celle des baies ouvertes, et rayflect.lumiere.lire retire, heure par heure, ce que chaque baie
    fermée ne laisse pas passer. Le prix : cette heure-là, tous les n jours, la chaleur traverse une baie ouverte au
    lieu de fermée (mesuré : voir l'en-tête)."""
    baies = contexte.get(BAIES_A_2_ETATS, {}).get(contexte.get("scenario"))
    if not baies or PROGRAMME_LUMIERE in texte:
        return texte
    import re

    ouvertes = sorted(set(re.findall(r"SET\s+(Actuator\w+)\s*=\s*(State0\w+ouverte)\s*[,;]", texte)))
    if not ouvertes:
        raise ValueError("baies à 2 états sans leur programme d'états dans le fichier")
    n = _frequence_des_ombres(texte)
    lignes = [PROGRAMME_LUMIERE, "SET RfJour = DayOfYear - 1", f"SET RfReste = @Mod RfJour {n}",
              "IF (RfReste == 0) && (Hour == 0)"]
    lignes += [f"SET {actionneur} = {etat}" for actionneur, etat in ouvertes] + ["ENDIF"]
    ajout = "\n\nEnergyManagementSystem:Program,\n  " + ",\n  ".join(lignes) + ";\n"
    ajout += (f"\nEnergyManagementSystem:ProgramCallingManager,\n  {PROGRAMME_LUMIERE}Appel,\n"
              f"  BeginZoneTimestepBeforeInitHeatBalance,\n  {PROGRAMME_LUMIERE};\n")
    for baie in sorted(baies):
        for sortie in ECLAIREMENTS_PAR_BAIE:
            ajout += f"\nOutput:Variable,\n  {baie},\n  {sortie},\n  Hourly;\n"
    return texte + ajout


def declarer() -> None:
    extensions.enregistrer(NOM_FERMETURE, Fermeture, poser_fermeture, retoucher)
    extensions.enregistrer(NOM_STORE, StoreToile, poser_store, retoucher)


declarer()

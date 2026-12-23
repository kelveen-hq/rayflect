"""Les protections solaires, paramétrables, à poser sur un modèle Honeybee.

Chaque protection est une petite fiche de paramètres avec des valeurs par défaut, et dit sur quelles
orientations elle se pose. `poser(modele, protection)` l'applique à toutes les baies concernées. Les protections
posées devant une baie (casquette, joues, lames, BSO) visent aussi des niveaux (`niveaux`, les rangs) et des baies
données une par une (`baies`, leurs noms, [[batiment.baie]]) : voir `visees`. Une sélection vide est refusée.

Les valeurs par défaut sont des points de départ raisonnables, marqués [H] quand elles ne viennent d'aucune
source : elles sont faites pour être changées.

Protections fixes : Casquette, Joues, LamesHorizontales, LamesVerticales.
Protections à 2 positions selon la saison : LamesSaisonnieres (de grandes lames motorisées qu'on efface ou
qu'on réoriente l'hiver pour laisser entrer le soleil).
Protections pilotées sur le besoin : LamesPilotees, les mêmes grandes lames, en place quand la pièce est
chaude et effacées sinon. EnergyPlus prend la décision à chaque pas de temps, sur la température que la
pièce a réellement avec ses lames.
Protections mobiles devant la vitre : BSO, avec 4 pilotages.

Limite du moteur : EnergyPlus ne déplace pas une géométrie pendant le calcul. Une protection à 2 positions
est donc décrite 2 fois, chaque jeu de lames n'existant que pendant sa saison.

LA PROFONDEUR D'UNE CASQUETTE reste celle qu'on donne : elle est jouée telle quelle, jamais corrigée ni refusée au nom
d'une règle. Pour la choisir, un repère géométrique [D] : la règle de l'ombre à midi au solstice d'été, plein sud,
profondeur = (hauteur de la baie + au_dessus_m) / tan(90° - latitude + 23,44°), qui met la vitre entière à l'ombre ce
jour-là à cette heure. Bordeaux (44,84° N), baie de 1,40 m : 0,55 m. Ce n'est pas un optimum : sur un bureau à
Bordeaux, EnergyPlus donne un bilan chauffage + froid presque plat de 0,40 à 1 m. Une casquette posée sur une baie
au sud (secteur S) qui dépasse la règle de plus de SEUIL_AU_DELA_DE_LA_REGLE le fait dire au compte rendu, une ligne
par scénario. `profondeur_m = "regle"` la calcule baie par baie (baies au sud seulement, latitude du lieu connue).
`au_dessus_m` : la casquette posée plus haut que le linteau ; à 0, la géométrie est celle de Honeybee (overhang).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Optional, Tuple, Union

from honeybee_energy.construction.shade import ShadeConstruction
from honeybee_energy.construction.windowshade import WindowConstructionShade
from honeybee_energy.material.shade import EnergyWindowMaterialBlind
from honeybee_energy.schedule.day import ScheduleDay
from honeybee_energy.schedule.rule import ScheduleRule
from honeybee_energy.schedule.ruleset import ScheduleRuleset
import honeybee_energy.lib.scheduletypelimits as limites
from ladybug.dt import Date
from ladybug_geometry.geometry2d import Vector2D
from ladybug_geometry.geometry3d import Vector3D

from rayflect.ponts_thermiques import PLANCHER_INTERMEDIAIRE

SECTEURS = ("N", "NE", "E", "SE", "S", "SO", "O", "NO")
TOUTES = None
COTE_SOLEIL = ("E", "SE", "S", "SO", "O")
SUD = ("SE", "S", "SO")
EST_OUEST = ("NE", "E", "SE", "SO", "O", "NO")


def secteur(azimut_deg: float) -> str:
    return SECTEURS[int(((azimut_deg + 22.5) % 360.0) // 45.0)]


REGLE = "regle"                         # profondeur_m = "regle" : la règle de l'ombre au solstice, baie par baie
DECLINAISON_AU_SOLSTICE_DEG = 23.44     # [D] la hauteur du soleil au solstice d'été passe le tropique de ces 23,44°
SEUIL_AU_DELA_DE_LA_REGLE = 0.25        # [H] au-delà de 25 % de plus que la règle, le compte rendu le dit


@dataclass(frozen=True)
class Casquette:
    """Un débord horizontal au-dessus de la baie.

    `profondeur_m` : en mètres, jouée telle quelle ; ou "regle", calculée baie par baie (voir le haut du module).
    `au_dessus_m` : l'écart vertical entre le haut de la baie et la casquette ; 0, elle part du linteau."""
    profondeur_m: Union[float, str] = 0.8         # [H] environ la moitié de la hauteur d'une baie courante
    inclinaison_deg: float = 0.0        # positif : la casquette penche vers le bas
    orientations: Optional[Tuple[str, ...]] = SUD
    niveaux: Optional[Tuple[int, ...]] = None     # les rangs des niveaux visés ; tous par défaut
    baies: Optional[Tuple[str, ...]] = None       # les noms des baies données visées ([[batiment.baie]])
    au_dessus_m: float = 0.0                      # [D] à donner : 0, la casquette part du haut de la baie

    def __post_init__(self) -> None:
        p = self.profondeur_m
        if isinstance(p, str):
            if p != REGLE:
                raise ValueError(f"profondeur_m : « {p} » ; une profondeur en mètres (0.6 par exemple), ou \"{REGLE}\" "
                                 f"pour la règle de l'ombre à midi au solstice d'été")
        elif isinstance(p, bool) or not isinstance(p, (int, float)) or not p > 0:
            raise ValueError(f"profondeur_m : {p!r} ; une profondeur en mètres, plus de 0 (0.6 par exemple), ou "
                             f"\"{REGLE}\"")
        a = self.au_dessus_m
        if isinstance(a, bool) or not isinstance(a, (int, float)) or not a >= 0:
            raise ValueError(f"au_dessus_m : {a!r} ; l'écart en mètres entre le haut de la baie et la casquette, 0 ou "
                             f"plus")


def hauteur_du_soleil_au_solstice(latitude_deg: float) -> float:
    """La hauteur du soleil à midi solaire au solstice d'été, en degrés [D]."""
    return 90.0 - latitude_deg + DECLINAISON_AU_SOLSTICE_DEG


def profondeur_selon_la_regle(hauteur_de_baie_m: float, latitude_deg: float, au_dessus_m: float = 0.0) -> float:
    """La profondeur qui met la vitre entière à l'ombre à midi solaire au solstice d'été, plein sud [D].

    Une règle de pouce géométrique, pas un optimum. Lève ValueError hors de l'hémisphère nord au nord du tropique."""
    if latitude_deg is None:
        raise ValueError("la latitude du lieu n'est pas connue")
    if not DECLINAISON_AU_SOLSTICE_DEG < latitude_deg < 90.0:
        raise ValueError(f"latitude {latitude_deg:g}° : la règle vaut dans l'hémisphère nord, au nord du tropique "
                         f"({DECLINAISON_AU_SOLSTICE_DEG:g}°)")
    return (hauteur_de_baie_m + au_dessus_m) / math.tan(math.radians(hauteur_du_soleil_au_solstice(latitude_deg)))


def hauteur_de_baie(baie) -> float:
    """La hauteur d'une baie, du bas au haut de sa vitre (m)."""
    hauteurs = [p.z for p in baie.geometry.vertices]
    return max(hauteurs) - min(hauteurs)


def _poser_les_casquettes(baies, protection: Casquette, contexte: Optional[dict]) -> None:
    """Pose la casquette sur chaque baie, et note pour le compte rendu ce que la règle en dit (voir dire_les_casquettes).

    La profondeur donnée est jouée telle quelle. À `au_dessus_m` = 0, la géométrie est celle de Honeybee (overhang),
    inchangée ; au-dessus, la même, montée à la verticale : Honeybee n'a pas de décalage vertical pour un débord."""
    latitude = (contexte or {}).get("latitude")
    selon_la_regle = protection.profondeur_m == REGLE
    if selon_la_regle:
        a_donner = "donner la profondeur en mètres à la place, profondeur_m = 0.6 par exemple"
        pas_au_sud = [(b.user_data or {}).get("baie") or b.identifier for b in baies if secteur(b.azimuth) != "S"]
        if pas_au_sud:
            raise ValueError(f"casquette, profondeur_m = \"{REGLE}\" : « {pas_au_sud[0]} » n'est pas au sud (secteur S) ; "
                             f"la règle ne vaut que plein sud : viser les baies au sud (orientations = [\"S\"]) ou "
                             f"{a_donner}")
        try:
            profondeur_selon_la_regle(1.0, latitude)
        except ValueError as erreur:
            raise ValueError(f"casquette, profondeur_m = \"{REGLE}\" : {erreur} ; {a_donner}") from None
    notes = contexte.setdefault("casquettes_posees", []) if contexte is not None else []
    for baie in baies:
        hauteur = hauteur_de_baie(baie)
        regle = None
        if secteur(baie.azimuth) == "S" and latitude is not None:
            try:
                regle = profondeur_selon_la_regle(hauteur, latitude, protection.au_dessus_m)
            except ValueError:
                regle = None            # hors de la zone de la règle : rien à en dire
        # Selon la règle, la profondeur jouée est arrondie au centimètre : celle que le compte rendu dit.
        profondeur = round(regle, 2) if selon_la_regle else protection.profondeur_m
        ombres = baie.overhang(profondeur, protection.inclinaison_deg)
        if protection.au_dessus_m:
            for ombre in ombres or []:
                ombre.move(Vector3D(0.0, 0.0, protection.au_dessus_m))
        notes.append({"profondeur_m": profondeur, "selon_la_regle": selon_la_regle, "regle_m": regle,
                      "hauteur_m": round(hauteur, 2), "au_dessus_m": protection.au_dessus_m, "latitude": latitude})


def _m(valeur: float) -> str:
    return f"{round(valeur, 2):g} m"


def dire_les_casquettes(notes: List[dict]) -> List[str]:
    """Ce que le compte rendu dit des casquettes d'un scénario, d'après les notes de leur pose : au plus 2 lignes, la
    profondeur retenue selon la règle, et le signalement des casquettes au sud qui la dépassent de plus de 25 %."""
    lignes = []

    def baies_de(note: dict) -> str:
        return f"baies de {_m(note['hauteur_m'])}" + (
            f", casquette {_m(note['au_dessus_m'])} au-dessus" if note["au_dessus_m"] else "")

    retenues = {(n["profondeur_m"], baies_de(n)): n for n in notes if n["selon_la_regle"]}
    if retenues:
        latitude = next(iter(retenues.values()))["latitude"]
        lignes.append(
            "casquette selon la règle de l'ombre à midi au solstice d'été, plein sud : "
            + " ; ".join(f"{_m(p)} ({b})" for p, b in sorted(retenues))
            + f", latitude {latitude:.2f}° [D] ; un repère géométrique, pas un optimum")
    au_dela = [n for n in notes if not n["selon_la_regle"] and n["regle_m"] is not None
               and n["profondeur_m"] > (1.0 + SEUIL_AU_DELA_DE_LA_REGLE) * n["regle_m"]]
    if au_dela:
        jouees = " et ".join(_m(p) for p in sorted({n["profondeur_m"] for n in au_dela}))
        regles = sorted({(round(n["regle_m"], 2), baies_de(n)) for n in au_dela})
        debut = (f"casquette au sud de {jouees}, jouée telle quelle : elle dépasse" if " et " not in jouees
                 else f"casquettes au sud de {jouees}, jouées telles quelles : elles dépassent")
        lignes.append(
            f"{debut} de plus de {SEUIL_AU_DELA_DE_LA_REGLE * 100:g} % la règle de l'ombre à midi au solstice d'été, "
            f"qui donne " + " ; ".join(f"{_m(r)} ({b})" for r, b in regles)
            + f", latitude {au_dela[0]['latitude']:.2f}° [D]. Au-delà de la règle, l'ombre gagnée l'été compte de moins "
              "en moins et le soleil perdu en mi-saison fait monter le chauffage. La règle est un repère, pas un "
              "optimum : essayer plusieurs profondeurs dans des scénarios")
    return lignes


@dataclass(frozen=True)
class Joues:
    """Deux retours verticaux, de chaque côté de la baie."""
    profondeur_m: float = 0.5           # [H]
    orientations: Optional[Tuple[str, ...]] = EST_OUEST
    niveaux: Optional[Tuple[int, ...]] = None     # les rangs des niveaux visés ; tous par défaut
    baies: Optional[Tuple[str, ...]] = None       # les noms des baies données visées ([[batiment.baie]])


@dataclass(frozen=True)
class LamesHorizontales:
    """Des lames horizontales fixes devant la baie, du linteau à l'appui."""
    profondeur_m: float = 0.30          # [H]
    entraxe_m: float = 0.30             # [H] autant de vide que de lame : coupe le soleil au-dessus de 45°
    inclinaison_deg: float = 0.0        # positif : la lame penche vers le bas
    ecart_a_la_vitre_m: float = 0.10
    orientations: Optional[Tuple[str, ...]] = SUD
    niveaux: Optional[Tuple[int, ...]] = None     # les rangs des niveaux visés ; tous par défaut
    baies: Optional[Tuple[str, ...]] = None       # les noms des baies données visées ([[batiment.baie]])


@dataclass(frozen=True)
class LamesVerticales:
    """Des lames verticales fixes devant la baie : le brise-soleil des façades est et ouest."""
    profondeur_m: float = 0.40          # [H]
    entraxe_m: float = 0.40             # [H]
    angle_deg: float = 0.0              # 0 : perpendiculaires à la façade
    ecart_a_la_vitre_m: float = 0.10
    orientations: Optional[Tuple[str, ...]] = EST_OUEST
    niveaux: Optional[Tuple[int, ...]] = None     # les rangs des niveaux visés ; tous par défaut
    baies: Optional[Tuple[str, ...]] = None       # les noms des baies données visées ([[batiment.baie]])


@dataclass(frozen=True)
class LamesSaisonnieres:
    """De grandes lames motorisées à 2 positions : une pour la saison chaude, une pour la saison froide.

    `hiver` None : les lames sont effacées l'hiver (relevées, ou tournées dans le fil du soleil).
    """
    ete: Union[LamesHorizontales, LamesVerticales] = LamesHorizontales(0.60, 0.60)
    hiver: Optional[Union[LamesHorizontales, LamesVerticales]] = None
    debut_saison_chaude: Tuple[int, int] = (5, 1)       # [H] du 1er mai...
    fin_saison_chaude: Tuple[int, int] = (9, 30)        # [H] ...au 30 septembre
    orientations: Optional[Tuple[str, ...]] = COTE_SOLEIL
    niveaux: Optional[Tuple[int, ...]] = None     # les rangs des niveaux visés ; tous par défaut
    baies: Optional[Tuple[str, ...]] = None       # les noms des baies données visées ([[batiment.baie]])


@dataclass(frozen=True)
class LamesPilotees:
    """De grandes lames motorisées, en place quand la pièce est chaude, effacées sinon.

    Elles sont décrites à EnergyPlus comme un store à lames posé devant la vitre, avec de grandes lames :
    c'est sa façon native de décrire une protection qui se manœuvre, et c'est lui qui la commande à chaque
    pas de temps sur la température réelle de la pièce. Les lames sont supposées couvrir toute la baie.
    Limites d'EnergyPlus : lame de 1 m au plus, à 1 m de la vitre au plus, pas d'hystérésis.
    """
    lames: Union[LamesHorizontales, LamesVerticales] = LamesHorizontales(0.60, 0.60)
    seuil_chaleur_c: float = 24.0       # [H] au-dessus, les lames se mettent en place
    reflexion_lames: float = 0.3        # [H] la même que les lames fixes
    orientations: Optional[Tuple[str, ...]] = COTE_SOLEIL
    niveaux: Optional[Tuple[int, ...]] = None     # les rangs des niveaux visés ; tous par défaut
    baies: Optional[Tuple[str, ...]] = None       # les noms des baies données visées ([[batiment.baie]])


@dataclass(frozen=True)
class BSO:
    """Un brise-soleil orientable extérieur, devant la vitre.

    pilotage :
      « chaleur »  baissé quand la pièce dépasse `seuil_chaleur_c` (défaut : ne prive pas du soleil d'hiver) ;
      « soleil »   baissé quand le soleil sur la vitre dépasse `seuil_soleil_w_m2`, été comme hiver ;
      « toujours » toujours baissé ;
      « occupants » manœuvré à la main : voir `rayflect.bso_occupants`.

    population : avec « occupants », la part des baies de chaque comportement, à la place de celle du dépôt
    (config/system_constants.py, sourcée) : [["jamais_baisse", 0.6], ["toujours_baisse", 0.4]]. Les noms sont ceux
    de services.analysis.bso_model (dynamique, probabiliste, chaleur, toujours_baisse, jamais_baisse) ; les parts
    somment à 1.
    """
    pilotage: str = "chaleur"
    seuil_chaleur_c: float = 24.0       # [H]
    seuil_soleil_w_m2: float = 150.0    # [S] EN 15232, gestion technique de classe B
    angle_lames_deg: float = 45.0       # [S] EN 14501, position d'essai lames à 45°
    reflexion_lames: float = 0.5        # [H] lames de teinte moyenne
    orientations: Optional[Tuple[str, ...]] = COTE_SOLEIL
    niveaux: Optional[Tuple[int, ...]] = None     # les rangs des niveaux visés ; tous par défaut
    baies: Optional[Tuple[str, ...]] = None       # les noms des baies données visées ([[batiment.baie]])
    population: Optional[Tuple[Tuple[str, float], ...]] = None     # None : celle du dépôt, selon l'usage

    def __post_init__(self) -> None:
        if self.population is None:
            return
        if self.pilotage != "occupants":
            raise ValueError("population : seulement avec pilotage = \"occupants\"")
        from .services.analysis.bso_model import verifier_population

        try:
            lue = tuple((str(nom), float(part)) for nom, part in self.population)
        except (TypeError, ValueError):
            raise ValueError("population : une liste de paires [comportement, part], par exemple "
                             "[[\"jamais_baisse\", 0.6], [\"toujours_baisse\", 0.4]]") from None
        object.__setattr__(self, "population", verifier_population(lue))


PILOTAGES_BSO = {"chaleur": "OnIfHighZoneAirTemperature", "soleil": "OnIfHighSolarOnWindow", "toujours": "AlwaysOn"}
OPAQUE = ShadeConstruction("lame_opaque", 0.3, 0.3)     # [H] lame qui renvoie 30 % du soleil


def niveau_de(baie) -> Optional[int]:
    """Le rang du niveau de la pièce qui porte la baie (posé par rayflect.io.releve_vers_honeybee), ou None."""
    face = baie.parent
    piece = face.parent if face is not None else None
    return (piece.user_data or {}).get("niveau") if piece is not None else None


def visees(modele, orientations, niveaux=None, baies=None) -> list:
    """Les baies qu'une protection vise. `baies` (des noms de baies données, [[batiment.baie]]) prime sur les
    orientations : une baie nommée est visée quelle que soit son orientation. `niveaux` (des rangs) s'y ajoute. Un
    châssis de toit (dans un pan, pas dans un mur) ne se vise que par son nom : une orientation désigne une façade."""
    rendu = []
    for baie in modele.apertures:
        donnees = baie.user_data or {}
        if baies is not None:
            if donnees.get("baie") not in baies:
                continue
        elif not est_en_facade(baie) or (orientations is not None and secteur(baie.azimuth) not in orientations):
            continue
        if niveaux is not None and niveau_de(baie) not in niveaux:
            continue
        rendu.append(baie)
    return rendu


def est_en_facade(baie) -> bool:
    """Vrai pour une baie dans un mur ; faux pour un châssis de toit (dans un pan de toit)."""
    return baie.parent is None or baie.parent.type.name == "Wall"


def controler_la_portee(niveaux, baies) -> tuple:
    """`niveaux` et `baies` lus : (des rangs, des noms) en tuples, ou None. Lève ValueError."""
    if niveaux is not None:
        if isinstance(niveaux, (str, bytes, int)) or not niveaux or any(
                isinstance(n, bool) or not isinstance(n, int) or n < 0 for n in niveaux):
            raise ValueError(f"niveaux : {niveaux!r} ; une liste de rangs, 0 pour le plus bas, par exemple [0]")
        niveaux = tuple(niveaux)
    if baies is not None:
        if isinstance(baies, (str, bytes)) or not baies or any(not isinstance(b, str) or not b for b in baies):
            raise ValueError(f"baies : {baies!r} ; une liste de noms de baies données ([[batiment.baie]] nom)")
        baies = tuple(baies)
    return niveaux, baies


def _concernees(modele, protection):
    return visees(modele, protection.orientations, getattr(protection, "niveaux", None),
                  getattr(protection, "baies", None))


def _saison(nom: str, debut, fin, pendant: float, hors: float) -> ScheduleRuleset:
    """Un calendrier de transparence : `pendant` entre les 2 dates, `hors` le reste de l'année."""
    jour_pendant = ScheduleDay(f"{nom}_pendant", [pendant])
    regle = ScheduleRule(jour_pendant, start_date=Date(*debut), end_date=Date(*fin))
    regle.apply_all = True
    return ScheduleRuleset(nom, ScheduleDay(f"{nom}_hors", [hors]), [regle], limites.fractional)


def _lames(baie, fiche, calendrier=None, suffixe: str = ""):
    verticales = isinstance(fiche, LamesVerticales)
    angle = fiche.angle_deg if verticales else -fiche.inclinaison_deg
    avant = set(id(o) for o in baie.outdoor_shades)
    baie.louvers_by_distance_between(
        fiche.entraxe_m, fiche.profondeur_m, fiche.ecart_a_la_vitre_m, angle,
        Vector2D(1, 0) if verticales else Vector2D(0, 1),
        base_name=f"{baie.identifier}_lame{suffixe}")
    for ombre in baie.outdoor_shades:
        if id(ombre) not in avant:
            ombre.properties.energy.construction = OPAQUE
            if calendrier is not None:
                ombre.properties.energy.transmittance_schedule = calendrier


def _une_seule_devant_la_vitre(baies) -> None:
    """Une baie ne porte qu'une protection devant la vitre : une fermeture ou un store vertical (rayflect.fermetures)
    déjà posés en font une construction à 2 états, qu'un store à lames ne peut pas recouvrir."""
    for baie in baies:
        if getattr(baie.properties.energy.construction, "is_dynamic", False):
            raise ValueError(f"la baie {baie.identifier} porte déjà une fermeture ou un store devant la vitre : une seule "
                             f"protection devant la vitre par baie")


def poser(modele, protection, contexte: Optional[dict] = None) -> int:
    """Pose la protection sur les baies des orientations qu'elle vise. Rend le nombre de baies équipées.

    Une casquette lit contexte["latitude"] pour sa règle, et note sa pose dans contexte["casquettes_posees"], que
    dire_les_casquettes met en clair une fois le scénario posé."""
    if isinstance(protection, (Balcon, Toit, PhotovoltaiqueEnToiture)):
        return _poser_sur_l_enveloppe(modele, protection, contexte)
    if not isinstance(protection, (Casquette, Joues, LamesHorizontales, LamesVerticales, LamesSaisonnieres,
                                   LamesPilotees, BSO)):
        raise TypeError(f"protection inconnue : {type(protection).__name__}")
    baies = _concernees(modele, protection)
    if not baies and (protection.niveaux is not None or protection.baies is not None):
        raise ValueError(f"{type(protection).__name__} : aucune baie ne correspond à "
                         + " et ".join(f"{c} = {list(getattr(protection, c))}" for c in ("niveaux", "baies")
                                       if getattr(protection, c) is not None))
    if isinstance(protection, BSO) and protection.pilotage == "occupants" and (
            protection.niveaux is not None or protection.baies is not None):
        raise ValueError("BSO manœuvrés par les occupants : par orientation seulement ; niveaux et baies ne sont pas "
                         "encore repris par leur population (rayflect.bso_occupants)")
    de_toit = [(b.user_data or {}).get("baie") or b.identifier for b in baies if not est_en_facade(b)]
    if de_toit and isinstance(protection, (Casquette, Joues, LamesHorizontales, LamesVerticales, LamesSaisonnieres)):
        raise ValueError(f"{type(protection).__name__} : « {de_toit[0]} » est un châssis de toit ; une casquette, des "
                         f"joues ou des lames fixes se posent devant une baie de façade. Devant un châssis de toit : "
                         f"bso, lames_pilotees, fermeture ou store_toile")
    if isinstance(protection, Casquette):
        _poser_les_casquettes(baies, protection, contexte)
    elif isinstance(protection, Joues):
        for baie in baies:
            baie.left_fin(protection.profondeur_m)
            baie.right_fin(protection.profondeur_m)
    elif isinstance(protection, (LamesHorizontales, LamesVerticales)):
        for baie in baies:
            _lames(baie, protection)
    elif isinstance(protection, LamesSaisonnieres):
        # Les dates dans le nom : 2 jeux de lames d'un même scénario peuvent changer de saison à des dates différentes.
        dates = "{:02d}{:02d}_{:02d}{:02d}".format(*protection.debut_saison_chaude, *protection.fin_saison_chaude)
        chaud = _saison(f"lames_saison_chaude_{dates}", protection.debut_saison_chaude, protection.fin_saison_chaude,
                        0.0, 1.0)
        froid = _saison(f"lames_saison_froide_{dates}", protection.debut_saison_chaude, protection.fin_saison_chaude,
                        1.0, 0.0)
        for baie in baies:
            _lames(baie, protection.ete, chaud, "_ete")
            if protection.hiver is not None:
                _lames(baie, protection.hiver, froid, "_hiver")
    elif isinstance(protection, LamesPilotees):
        _une_seule_devant_la_vitre(baies)
        fiche = protection.lames
        verticales = isinstance(fiche, LamesVerticales)
        tourne = fiche.angle_deg if verticales else fiche.inclinaison_deg
        lames = EnergyWindowMaterialBlind(
            f"grandes_lames_{id(protection)}", "Vertical" if verticales else "Horizontal",
            slat_width=min(fiche.profondeur_m, 1.0), slat_separation=min(fiche.entraxe_m, 1.0),
            slat_thickness=0.005, slat_angle=90.0 - tourne,
            solar_reflectance=protection.reflexion_lames, visible_reflectance=protection.reflexion_lames,
            distance_to_glass=min(1.0, fiche.ecart_a_la_vitre_m + fiche.profondeur_m / 2.0))
        construit = {}
        for baie in baies:
            vitrage = baie.properties.energy.construction
            if vitrage.identifier not in construit:
                construit[vitrage.identifier] = WindowConstructionShade(
                    f"{vitrage.identifier}_grandes_lames", vitrage, lames, "Exterior",
                    "OnIfHighZoneAirTemperature", protection.seuil_chaleur_c)
            baie.properties.energy.construction = construit[vitrage.identifier]
    elif isinstance(protection, BSO):
        _une_seule_devant_la_vitre(baies)
        if protection.pilotage == "occupants":
            from . import bso_occupants, hypotheses
            contexte = contexte or {}
            usage = hypotheses.USAGES[contexte.get("usage", "bureau")]
            contexte["bilan_bso_manuels"] = bso_occupants.poser(
                modele, contexte["epw"], usage, usage.habitation, contexte.get("temperatures"),
                orientations=protection.orientations, horloge=contexte.get("horloge"), population=protection.population)
            return len(baies)
        lames = EnergyWindowMaterialBlind(
            "lames_bso", slat_angle=protection.angle_lames_deg,
            solar_reflectance=protection.reflexion_lames, visible_reflectance=protection.reflexion_lames)
        seuil = {"chaleur": protection.seuil_chaleur_c, "soleil": protection.seuil_soleil_w_m2,
                 "toujours": None}[protection.pilotage]
        construit = {}
        for baie in baies:
            vitrage = baie.properties.energy.construction
            if vitrage.identifier not in construit:
                construit[vitrage.identifier] = WindowConstructionShade(
                    f"{vitrage.identifier}_bso", vitrage, lames, "Exterior",
                    PILOTAGES_BSO[protection.pilotage], seuil)
            baie.properties.energy.construction = construit[vitrage.identifier]
    else:
        raise TypeError(f"protection inconnue : {type(protection).__name__}")
    return len(baies)


# ─────────────────────────────── L'enveloppe : balcons, toit, photovoltaïque ───────────────────────────────

@dataclass(frozen=True)
class Balcon:
    """Un balcon filant : la dalle de l'étage du dessus déborde de la façade et ombre les baies du dessous.

    LE PONT THERMIQUE DE LA DALLE, au choix (rien sans l'une de ces 2 clés : l'ombre seule, l'ancien comportement) :
      - `psi_w_m_k` : le coefficient linéique de la liaison, donné (W/m.K) ;
      - `isolation_du_mur` : « non_isole », « iti » (isolé par l'intérieur) ou « itr » (isolation répartie), et ψ est la
        valeur par défaut de la liaison plancher intermédiaire / mur de la 3CL (PSI_PLANCHER_MUR_3CL).
    La 3CL ne distingue pas une dalle de balcon d'un plancher qui s'arrête au mur. Isolé par l'extérieur, son 0,13
    vaut pour un plancher que l'isolant recouvre, ce qu'une dalle de balcon empêche : « ite » est refusé, ψ se donne.
    Le pont est compté le long du bord haut de chaque mur qui porte le balcon, et posé dans le U de ce mur
    (ψ × longueur / aire opaque du mur) : ni la masse de la dalle, ni le froid local, ni le soleil sur la dalle.
    """
    profondeur_m: float = 1.5           # [H]
    orientations: Optional[Tuple[str, ...]] = COTE_SOLEIL
    psi_w_m_k: Optional[float] = None
    isolation_du_mur: Optional[str] = None

    def __post_init__(self) -> None:
        if self.psi_w_m_k is not None and self.isolation_du_mur is not None:
            raise ValueError("psi_w_m_k et isolation_du_mur disent tous 2 le pont thermique : l'un ou l'autre")
        if self.psi_w_m_k is not None and (isinstance(self.psi_w_m_k, bool) or not isinstance(self.psi_w_m_k, (int, float))
                                           or not 0.0 <= self.psi_w_m_k <= 2.0):
            raise ValueError("psi_w_m_k : un coefficient linéique en W/m.K, de 0 à 2")
        if self.isolation_du_mur == "ite":
            raise ValueError("isolation_du_mur = \"ite\" : la 3CL (0,13) vaut pour un plancher que l'isolant extérieur "
                             "recouvre, pas pour une dalle de balcon qui le traverse ; aucune valeur lue pour ce cas : "
                             "donner psi_w_m_k")
        if self.isolation_du_mur is not None and self.isolation_du_mur not in PSI_PLANCHER_MUR_3CL:
            raise ValueError(f"isolation_du_mur : « {self.isolation_du_mur} » ; connues : "
                             f"{', '.join(PSI_PLANCHER_MUR_3CL)} (ou donner psi_w_m_k)")

    @property
    def le_psi(self) -> Optional[Tuple[float, str]]:
        """ψ (W/m.K) et d'où il vient ; None sans pont thermique demandé."""
        if self.psi_w_m_k is not None:
            return float(self.psi_w_m_k), "donné"
        if self.isolation_du_mur is not None:
            return (PSI_PLANCHER_MUR_3CL[self.isolation_du_mur],
                    f"[S] 3CL-DPE 2021, §3.4.2, p. 35, liaison plancher intermédiaire / mur, mur "
                    f"{self.isolation_du_mur.replace('_', ' ')} ; la 3CL ne distingue pas un balcon")
        return None


# LE PONT THERMIQUE D'UN PLANCHER INTERMÉDIAIRE LOURD QUI TRAVERSE LE MUR, par défaut [S : méthode 3CL-DPE 2021, annexe
# 1 de l'arrêté du 31 mars 2021, version consolidée d'octobre 2021, §3.4.2 « Plancher intermédiaire / mur », p. 35,
# colonne kpi ; p. 34 dans la version de février 2021, aux mêmes valeurs] : la table de rayflect.ponts_thermiques,
# mur non isolé 0,86 ; isolé par l'intérieur 0,92 ; isolation répartie 0,24 W/m.K. « Seuls les murs et planchers
# constitués d'un matériau lourd (béton, brique, …) sont considérés ici. » ITE 0,13 : écarté (voir Balcon).
PSI_PLANCHER_MUR_3CL = {cle: PLANCHER_INTERMEDIAIRE[cle] for cle in ("non_isole", "iti", "itr")}


def degrader(construction, delta_u: float, suffixe: str, quoi: str = "du balcon"):
    """La construction d'un mur dont le U grandit de `delta_u` (W/m².K) : la couche la plus résistante perd la résistance
    qu'il faut. Si elle n'en a pas assez, elle garde 0,001 m².K/W et la suivante, par résistance décroissante, perd le
    reste, et ainsi de suite (un mur creux non isolé : la lame d'air seule ne suffit pas, les briques complètent ; mesuré
    le 18/12/2026 sur le cas de Loughborough, verification/etes_mesures). Une construction dont la plus résistante
    suffit sort comme avant, au bit près. Lève ValueError si toutes les couches ensemble n'en ont pas assez. `quoi` : le
    pont thermique dont il s'agit, pour le message."""
    from honeybee_energy.material.opaque import EnergyMaterialNoMass

    plancher = 0.001                                   # la résistance qu'une couche garde au moins, m².K/W
    u = construction.u_factor
    a_oter = 1.0 / u - 1.0 / (u + delta_u)
    nouvelle = construction.duplicate()
    nouvelle.identifier = f"{construction.identifier}_{suffixe}"
    couches = list(nouvelle.materials)
    disponible = sum(max(c.r_value - plancher, 0.0) for c in couches)
    if a_oter > disponible:
        raise ValueError(f"le pont thermique {quoi} (ΔU = {delta_u:.2f} W/m².K) demande {a_oter:.3f} m².K/W, plus que "
                         f"la résistance des couches du mur ({disponible:.3f} m².K/W ôtables)")
    # Par résistance décroissante ; à égalité, le premier rang, comme max() le faisait. Un ΔU négatif (a_oter < 0,
    # des ψ négatifs) ajoute la résistance à la seule première, comme avant.
    for rang in sorted(range(len(couches)), key=lambda j: -couches[j].r_value):
        couche = couches[rang].duplicate()
        couche.identifier = f"{couche.identifier}_{suffixe}"
        if couche.r_value - a_oter >= plancher:
            reste, a_oter = couche.r_value - a_oter, 0.0
        else:
            reste, a_oter = plancher, a_oter - (couche.r_value - plancher)
        if isinstance(couche, EnergyMaterialNoMass):
            couche.r_value = reste
        else:
            couche.conductivity = couche.thickness / reste
        couches[rang] = couche
        if a_oter == 0.0:
            break
    nouvelle.materials = couches
    return nouvelle


# L'absorption solaire d'une toiture : la part du soleil qu'elle transforme en chaleur (1 − réflectance).
# Valeurs par défaut réglementaires françaises [S : règles Th-Bât, fascicule Parois opaques, tableau XIV] :
# clair 0,4 ; moyen 0,6 ; sombre 0,8 ; noir 1,0.
# Matériaux mesurés, en réflectance [S : California Air Resources Board, comparatif de toitures] : membrane
# ou revêtement noir 0,05 ; bitume à surface minérale 0,10 à 0,20 ; tuile terre cuite rouge 0,40 à 0,50 ;
# membrane ou revêtement blanc neuf 0,70 à 0,85. Ardoise et zinc : aucune mesure trouvée.
# Vieillissement [S : Sleiman et al. 2011, Solar Energy Materials and Solar Cells 95] : après 3 ans,
# réflectance = 0,20 + β × (réflectance neuve − 0,20), β = 0,76 pour un revêtement appliqué sur chantier,
# 0,79 à 0,82 pour une membrane. En ville en Europe, la perte est atteinte en 1 à 2 ans [S : Paolini et al.,
# membrane à 0,85 neuve tombée à 0,62 après 1 an à Milan].
TOIT_NOIR = 0.95                        # [S] membrane ou revêtement noir
TOIT_SOMBRE = 0.80                      # [S] Th-Bât, couleur sombre
TOIT_COURANT = 0.60                     # [S] Th-Bât, couleur moyenne
TOIT_CLAIR_VIEILLI = 0.35               # [S] revêtement blanc de 0,80 neuf, après 3 ans (formule de Sleiman)
TOIT_CLAIR_NEUF = 0.20                  # [S] revêtement ou membrane blanc neuf


def absorption_apres_3_ans(absorption_neuve: float, beta: float = 0.76) -> float:
    """L'absorption d'un revêtement de toit après 3 ans d'encrassement, d'après la formule de Sleiman.

    La formule et β = 0,76 sont ceux que le code cite depuis son écriture ; l'article n'a pas été relu depuis (sa copie
    n'est pas dans le dépôt). Le rapport du CSTB pour la DHUP (25/06/2024, p. 14) dit le même ordre de grandeur sans
    formule : l'encrassement joue surtout les 3 premières années, et la réflectance d'une peinture peut perdre 0,15 dès
    la première année."""
    return 1.0 - (0.20 + beta * ((1.0 - absorption_neuve) - 0.20))


# L'ÉMISSIVITÉ DU TOIT : la part du rayonnement infrarouge qu'il échange avec le ciel et ce qui l'entoure. Elle fait
# le froid de nuit d'un toit clair : un toit qui réfléchit le soleil mais rayonne peu (un métal nu) reste chaud.
# Sans réglage, celle de la couche extérieure du toit : 0,9, le défaut de Honeybee (EnergyMaterialNoMass) et
# d'EnergyPlus [S : EnergyPlus 25.2, Input Output Reference, Material, « Field: Thermal Absorptance », « The default
# value for this field is 0.9 »]. Le rapport du CSTB (p. 14) : « la plupart des matériaux » sont proches de 0,9,
# certains descendent « jusqu'à 0,03 ». Aucune valeur par matériau n'est retenue ici : elle se donne.
EMISSIVITE_PAR_DEFAUT = 0.9             # [S] EnergyPlus et Honeybee, quand rien n'est donné

# LES 3 ÉTATS D'UN REVÊTEMENT CLAIR, pour lire ce que l'encrassement fait au gain :
#   - neuf : `absorption_neuve` (par défaut TOIT_CLAIR_NEUF) ;
#   - vieilli : 3 ans sans entretien, par la formule de Sleiman (absorption_apres_3_ans) ;
#   - entretenu : nettoyé régulièrement. AUCUNE SOURCE LUE NE CHIFFRE CE QU'UN NETTOYAGE REND : le rapport du CSTB dit
#     qu'un nettoyage n'élimine qu'une partie de l'encrassement, qu'aucun essai normalisé n'en mesure l'efficacité (p. 14),
#     et que l'entretien régulier vise le maintien de la performance initiale (p. 5). Sans `absorption_solaire` mesurée
#     après nettoyage, l'état entretenu prend donc l'absorption neuve, une BORNE HAUTE du gain [H], et le dit.
ETATS_DU_TOIT = ("neuf", "vieilli", "entretenu")


@dataclass(frozen=True)
class Toit:
    """Le revêtement du toit : son absorption solaire (sa couleur) et son émissivité.

    Un toit clair chauffe moins l'été, et capte moins de soleil l'hiver. Sans `etat`, `absorption_solaire` est prise
    telle quelle (TOIT_CLAIR_VIEILLI sans elle, l'ancien comportement). Avec `etat` (neuf, vieilli, entretenu), elle se
    déduit de `absorption_neuve` (voir ETATS_DU_TOIT). `emissivite` : sans elle, celle du toit reste (0,9).
    """
    absorption_solaire: Optional[float] = None
    emissivite: Optional[float] = None
    etat: Optional[str] = None
    absorption_neuve: Optional[float] = None

    def __post_init__(self) -> None:
        for nom in ("absorption_solaire", "absorption_neuve"):
            valeur = getattr(self, nom)
            if valeur is not None and (isinstance(valeur, bool) or not isinstance(valeur, (int, float))
                                       or not 0.0 < valeur <= 1.0):
                raise ValueError(f"{nom} : l'absorption solaire est une part, entre 0 et 1")
        if self.emissivite is not None and (isinstance(self.emissivite, bool) or not isinstance(self.emissivite, (int, float))
                                            or not 0.0 < self.emissivite < 1.0):
            raise ValueError("emissivite : une part du rayonnement infrarouge, plus de 0 et moins de 1 (EnergyPlus "
                             "refuse 1)")
        if self.etat is None:
            if self.absorption_neuve is not None:
                raise ValueError("absorption_neuve : seulement avec etat (neuf, vieilli ou entretenu)")
            return
        if self.etat not in ETATS_DU_TOIT:
            raise ValueError(f"etat : « {self.etat} » ; connus : {', '.join(ETATS_DU_TOIT)}")
        if self.absorption_solaire is not None and self.etat != "entretenu":
            raise ValueError(f"etat « {self.etat} » : l'absorption se déduit de absorption_neuve ; absorption_solaire ne "
                             f"se donne qu'avec etat = \"entretenu\" (mesurée après nettoyage)")

    @property
    def l_absorption_neuve(self) -> float:
        return float(self.absorption_neuve) if self.absorption_neuve is not None else TOIT_CLAIR_NEUF

    @property
    def absorption(self) -> float:
        """L'absorption solaire posée sur le toit."""
        if self.etat is None:
            return float(self.absorption_solaire) if self.absorption_solaire is not None else TOIT_CLAIR_VIEILLI
        if self.etat == "vieilli":
            return round(absorption_apres_3_ans(self.l_absorption_neuve), 3)
        if self.etat == "entretenu" and self.absorption_solaire is not None:
            return float(self.absorption_solaire)
        return self.l_absorption_neuve

    def en_clair(self, absorption_avant: float, emissivite_avant: float) -> List[str]:
        """Ce que le revêtement change, avec l'origine de chaque valeur."""
        a = self.absorption
        if self.etat is None:
            origine = ("donnée" if self.absorption_solaire is not None
                       else "revêtement blanc de 0,80 de réflectance neuve, après 3 ans (Sleiman) [S]")
        elif self.etat == "neuf":
            origine = "état neuf, " + ("absorption neuve donnée" if self.absorption_neuve is not None
                                       else "revêtement ou membrane blanc neuf [S : CARB]")
        elif self.etat == "vieilli":
            origine = (f"vieilli 3 ans sans entretien depuis {self.l_absorption_neuve:g} neuf, formule de Sleiman, "
                       f"β = 0,76 (source citée, non relue)")
        elif self.absorption_solaire is not None:
            origine = "entretenu, absorption mesurée après nettoyage, donnée"
        else:
            origine = ("entretenu, pris à l'absorption neuve : BORNE HAUTE du gain [H] ; aucune source lue ne chiffre ce "
                       "qu'un nettoyage rend (rapport CSTB 2024, p. 14)")
        lignes = [f"toit : absorption solaire {absorption_avant:g} → {a:g} ({origine})"]
        if self.emissivite is not None:
            lignes.append(f"toit : émissivité {emissivite_avant:g} → {self.emissivite:g}, donnée")
        else:
            lignes.append(f"toit : émissivité {emissivite_avant:g} gardée (défaut d'EnergyPlus et de Honeybee [S], "
                          f"réglable par emissivite)")
        return lignes


@dataclass(frozen=True)
class PhotovoltaiqueEnToiture:
    """Des panneaux posés au-dessus du toit. Ils produisent, et ils font de l'ombre au toit toute l'année.

    2 poses :
      - LA NAPPE À PLAT (sans `inclinaison_deg`, le défaut et l'ancien comportement) : une seule surface horizontale par
        toit, `hauteur_m` au-dessus, réduite autour de son centre à `couverture` de l'aire du toit ;
      - DES RANGÉES INCLINÉES (avec `inclinaison_deg`) : des rangées de panneaux de `profondeur_de_rangee_m` dans la
        pente, inclinées de `inclinaison_deg` et tournées vers `azimut_deg` (0 nord, 90 est, 180 sud, 270 ouest),
        posées sur tout le toit à `retrait_m` de ses bords. `couverture` y est le taux de couverture au sol des
        rangées, au sens de PVWatts (« ground coverage ratio », EnergyPlus 25.2, Generator:PVWatts) : la longueur de
        panneau dans la pente sur l'entraxe des rangées. Avec `est_ouest = true`, chaque rangée a 2 pans dos à dos,
        l'un vers `azimut_deg` (l'est par défaut), l'autre à l'opposé ; la couverture compte alors les 2 pans.
        Chaque rangée est une surface d'EnergyPlus : l'ombre d'une rangée sur la suivante, celle du bâtiment et des
        voisins sur les panneaux, et celle des panneaux sur le toit sont calculées par EnergyPlus, comme les autres
        ombres. Un pan de toit qui n'est pas plat (plus de 10° de pente) reçoit la nappe, parallèle au pan.

    Sur un toit en pente, tous les pans sont couverts, le nord compris ; `orientations = ["S"]` ne couvre que les pans
    qui regardent vers ces secteurs (un toit plat n'en a pas : refusé). La nappe passe au-dessus des châssis de toit
    du pan, qu'elle ombre comme le reste du pan.

    La puissance crête est celle que Honeybee écrit pour PVWatts : aire des panneaux × 0,9 de surface active ×
    rendement × 1 000 W/m².

    `consommation_en_plus_kw` : une puissance électrique constante, toute l'année, que le calcul ne connaît pas (des
    serveurs, une veille) ; elle s'ajoute à la consommation du bâtiment pour l'autoconsommation (rayflect.autoconsommation).
    """
    couverture: float = 0.5             # part de la surface du toit couverte de panneaux [H]
    hauteur_m: float = 0.3              # lame d'air entre le toit et les panneaux [H] ; en rangées : sous le bord bas
    rendement: float = 0.20             # [H] module courant
    pertes_du_systeme: float = 0.14     # câbles, salissure, disparités : la valeur par défaut de PVWatts [S]
    inclinaison_deg: Optional[float] = None     # None : la nappe à plat ; un angle : des rangées inclinées
    azimut_deg: Optional[float] = None          # [H] 180 (plein sud) ; 90 (l'est) avec est_ouest
    est_ouest: bool = False
    profondeur_de_rangee_m: Optional[float] = None  # [H] 1,0 m dans la pente : l'ordre de grandeur d'un module
    retrait_m: Optional[float] = None               # [H] 0,5 m laissé libre le long des bords du toit
    consommation_en_plus_kw: float = 0.0            # [D] à donner : rien par défaut
    orientations: Optional[Tuple[str, ...]] = None  # les pans couverts d'un toit en pente ; tous sans cette clé

    def __post_init__(self) -> None:
        if self.orientations is not None:
            if isinstance(self.orientations, (str, bytes)) or not self.orientations or any(
                    o not in SECTEURS for o in self.orientations):
                raise ValueError(f"orientations : {self.orientations!r} ; des secteurs parmi {', '.join(SECTEURS)}")
            object.__setattr__(self, "orientations", tuple(self.orientations))
        if not 0.0 < self.couverture <= 1.0:
            raise ValueError("la couverture est une part du toit, entre 0 et 1")
        if self.inclinaison_deg is None:
            for nom in ("azimut_deg", "profondeur_de_rangee_m", "retrait_m"):
                if getattr(self, nom) is not None:
                    raise ValueError(f"{nom} : seulement avec inclinaison_deg (des rangées inclinées)")
            if self.est_ouest:
                raise ValueError("est_ouest : seulement avec inclinaison_deg (des rangées inclinées)")
        else:
            if isinstance(self.inclinaison_deg, bool) or not 0.0 <= float(self.inclinaison_deg) <= 60.0:
                raise ValueError("inclinaison_deg : un angle de 0 à 60°, depuis l'horizontale")
            if self.azimut_deg is not None and (isinstance(self.azimut_deg, bool)
                                                or not 0.0 <= float(self.azimut_deg) < 360.0):
                raise ValueError("azimut_deg : de 0 à 360°, depuis le nord, dans le sens horaire (180 : le sud)")
            if not isinstance(self.est_ouest, bool):
                raise ValueError("est_ouest : vrai ou faux")
            if self.profondeur_de_rangee_m is not None and not 0.2 <= float(self.profondeur_de_rangee_m) <= 5.0:
                raise ValueError("profondeur_de_rangee_m : de 0,2 à 5 m dans la pente")
            if self.retrait_m is not None and not 0.0 <= float(self.retrait_m) <= 5.0:
                raise ValueError("retrait_m : de 0 à 5 m")
        if (isinstance(self.consommation_en_plus_kw, bool) or not isinstance(self.consommation_en_plus_kw, (int, float))
                or self.consommation_en_plus_kw < 0):
            raise ValueError("consommation_en_plus_kw : une puissance en kW, 0 ou plus")

    @property
    def en_rangees(self) -> bool:
        return self.inclinaison_deg is not None

    @property
    def l_azimut(self) -> float:
        if self.azimut_deg is not None:
            return float(self.azimut_deg)
        return 90.0 if self.est_ouest else 180.0

    @property
    def la_profondeur(self) -> float:
        return float(self.profondeur_de_rangee_m) if self.profondeur_de_rangee_m is not None else 1.0

    @property
    def le_retrait(self) -> float:
        return float(self.retrait_m) if self.retrait_m is not None else 0.5


PRODUCTION_PHOTOVOLTAIQUE = "Generator Produced DC Electricity Energy"
# LA PRODUCTION EN COURANT ALTERNATIF, à la sortie de l'onduleur. Honeybee écrit un seul onduleur pour tous les
# panneaux : ElectricLoadCenter:Inverter:PVWatts, rapport de taille DC/AC 1,10 et rendement nominal 0,96, les défauts
# d'EnergyPlus [S : EnergyPlus 25.2, Input Output Reference, ElectricLoadCenter:Inverter:PVWatts, « Default: 1.10 »,
# « Default: 0.96 »] et de Honeybee (ElectricLoadCenter). C'est l'onduleur de PVWatts, fait pour être associé à
# Generator:PVWatts (même page) : un rendement qui varie avec la charge, et une puissance écrêtée à sa taille AC.
PRODUCTION_ALTERNATIVE = "Inverter AC Output Electricity Energy"
PART_ACTIVE = 0.9                       # [H] la part active d'un panneau, celle que Honeybee prend par défaut
PENTE_D_UN_TOIT_PLAT_DEG = 10.0         # [H] au-delà, un pan de toit reçoit la nappe, parallèle à lui


def toits(modele):
    """Les faces de toit du modèle, celles qui touchent le dehors."""
    for piece in modele.rooms:
        for face in piece.faces:
            if face.type.name == "RoofCeiling" and face.boundary_condition.name == "Outdoors":
                yield face


def _poser_sur_l_enveloppe(modele, protection, contexte: Optional[dict] = None) -> int:
    from honeybee.shade import Shade
    from honeybee_energy.generator.pv import PVProperties
    from ladybug_geometry.geometry3d import Face3D, Point3D, Vector3D

    poses = 0
    if isinstance(protection, Balcon):
        psi = protection.le_psi
        refaites, longueur_totale = {}, 0.0
        for piece in modele.rooms:
            for face in piece.faces:
                if face.type.name != "Wall" or face.boundary_condition.name != "Outdoors" or not face.apertures:
                    continue
                if protection.orientations is not None and secteur(face.azimuth) not in protection.orientations:
                    continue
                haut = max(p.z for p in face.geometry.vertices)
                bord = sorted({(round(p.x, 4), round(p.y, 4)) for p in face.geometry.vertices if abs(p.z - haut) < 0.01})
                if len(bord) < 2:
                    continue
                (x1, y1), (x2, y2) = bord[0], bord[-1]
                n = face.normal
                dalle = Face3D([Point3D(x1, y1, haut), Point3D(x2, y2, haut),
                                Point3D(x2 + n.x * protection.profondeur_m, y2 + n.y * protection.profondeur_m, haut),
                                Point3D(x1 + n.x * protection.profondeur_m, y1 + n.y * protection.profondeur_m, haut)])
                ombre = Shade(f"{face.identifier}_balcon", dalle, is_detached=True)
                ombre.properties.energy.construction = OPAQUE
                modele.add_shade(ombre)
                poses += 1
                if psi is not None and psi[0] > 0:
                    longueur = math.hypot(x2 - x1, y2 - y1)
                    opaque = face.area - sum(b.area for b in face.apertures)
                    if opaque <= 0.01:
                        continue
                    delta_u = round(psi[0] * longueur / opaque, 4)
                    avant = face.properties.energy.construction
                    cle = (avant.identifier, delta_u)
                    if cle not in refaites:
                        refaites[cle] = degrader(avant, delta_u, f"balcon_{int(round(delta_u * 10000))}")
                    face.properties.energy.construction = refaites[cle]
                    longueur_totale += longueur
        if psi is not None and contexte is not None:
            contexte.setdefault("a_dire", []).append(
                f"balcon : pont thermique de la dalle, ψ = {psi[0]:g} W/m.K ({psi[1]}), sur {longueur_totale:.1f} m de "
                f"liaison, soit {psi[0] * longueur_totale:.1f} W/K, posé dans le U des murs qui portent le balcon")
    elif isinstance(protection, Toit):
        refaits = {}
        # Le nom porte l'émissivité seulement quand elle est donnée : sans elle, le fichier écrit reste celui d'avant.
        suffixe = f"_absorption_{int(round(protection.absorption * 100))}" + (
            f"_emissivite_{int(round(protection.emissivite * 100))}" if protection.emissivite is not None else "")
        for face in toits(modele):
            construction = face.properties.energy.construction
            if construction.identifier not in refaits:
                nouvelle = construction.duplicate()
                nouvelle.identifier = f"{construction.identifier}{suffixe}"
                dehors = nouvelle.materials[0].duplicate()
                dehors.identifier = f"{dehors.identifier}{suffixe}"
                dehors.solar_absorptance = protection.absorption
                if protection.emissivite is not None:
                    dehors.thermal_absorptance = protection.emissivite
                nouvelle.materials = [dehors] + list(nouvelle.materials[1:])
                refaits[construction.identifier] = nouvelle
            face.properties.energy.construction = refaits[construction.identifier]
            poses += 1
    elif isinstance(protection, PhotovoltaiqueEnToiture):
        echelle = protection.couverture ** 0.5
        panneaux = []
        for rang, face in enumerate(toits(modele)):
            plat = abs(face.normal.z) >= math.cos(math.radians(PENTE_D_UN_TOIT_PLAT_DEG))
            if protection.orientations is not None:
                if plat:
                    raise ValueError("photovoltaique_en_toiture, orientations : le toit est plat, il n'a pas de pans "
                                     "orientés ; retirer orientations")
                if secteur(face.azimuth) not in protection.orientations:
                    continue
            if protection.en_rangees and plat:
                panneaux += [(f"photovoltaique_{rang}_{k}", p) for k, p in enumerate(rangees(face.geometry, protection))]
                continue
            panneau = face.geometry.scale(echelle, face.geometry.center).move(Vector3D(0, 0, protection.hauteur_m))
            panneaux.append((f"photovoltaique_{rang}", panneau))
        if protection.orientations is not None and not panneaux:
            raise ValueError(f"photovoltaique_en_toiture, orientations : aucun pan de toit ne regarde vers "
                             f"{', '.join(protection.orientations)}")
        for nom, panneau in panneaux:
            if panneau.normal.z < 0:
                panneau = panneau.flip()
            ombre = Shade(nom, panneau, is_detached=True)
            ombre.properties.energy.construction = ShadeConstruction("panneau_photovoltaique", 0.1, 0.1)
            ombre.properties.energy.pv_properties = PVProperties(
                nom, protection.rendement, PART_ACTIVE, "Standard", "FixedRoofMounted",
                protection.pertes_du_systeme)
            modele.add_shade(ombre)
            poses += 1
    return poses


def puissance_crete_kw(modele) -> float:
    """La puissance crête des panneaux posés : celle que Honeybee écrit pour PVWatts (aire × part active × rendement)."""
    return sum(int(o.area * o.properties.energy.pv_properties.active_area_fraction
                   * o.properties.energy.pv_properties.rated_efficiency * 1000) for o in modele.shades
               if o.properties.energy.pv_properties is not None) / 1000.0


def _intervalles(contour, u: float) -> List[Tuple[float, float]]:
    """Les morceaux de la droite « u constant » qui sont dans le contour (des points (u, v)), rangés par v."""
    coupes = []
    for (u1, v1), (u2, v2) in zip(contour, contour[1:] + contour[:1]):
        if (u1 <= u < u2) or (u2 <= u < u1):
            coupes.append(v1 + (u - u1) * (v2 - v1) / (u2 - u1))
    coupes.sort()
    return [(coupes[i], coupes[i + 1]) for i in range(0, len(coupes) - 1, 2)]


def _communs(a: List[Tuple[float, float]], b: List[Tuple[float, float]]) -> List[Tuple[float, float]]:
    rendu = []
    for a1, a2 in a:
        for b1, b2 in b:
            debut, fin = max(a1, b1), min(a2, b2)
            if fin > debut:
                rendu.append((debut, fin))
    return rendu


def rangees(toit, protection: PhotovoltaiqueEnToiture) -> list:
    """Les panneaux en rangées inclinées sur un toit plat (une Face3D) : une Face3D par pan de rangée.

    Dans le plan, u court vers où regardent les panneaux et v le long des rangées. Une rangée simple a son bord bas
    devant (côté u croissant) ; une rangée est-ouest a 2 pans dont les bords hauts se rejoignent au faîte. Les rangées
    se suivent à l'entraxe profondeur / couverture (2 profondeurs pour une rangée est-ouest), centrées sur le toit, à
    `retrait_m` de ses bords. Un toit en L ou percé est coupé rangée par rangée : un morceau de rangée plus court que
    sa profondeur n'est pas posé.
    """
    from ladybug_geometry.geometry3d import Face3D, Point3D

    beta = math.radians(protection.inclinaison_deg)
    a = math.radians(protection.l_azimut)
    devant = (math.sin(a), math.cos(a))             # l'est en x, le nord en y
    le_long = (math.cos(a), -math.sin(a))
    longueur = protection.la_profondeur
    projetee, montee = longueur * math.cos(beta), longueur * math.sin(beta)
    pans = 2 if protection.est_ouest else 1
    largeur = pans * projetee
    entraxe = pans * longueur / protection.couverture
    retrait = protection.le_retrait
    sommets = toit.boundary
    contour = [(p.x * devant[0] + p.y * devant[1], p.x * le_long[0] + p.y * le_long[1]) for p in sommets]
    n, o = toit.normal, toit.center

    def point(u: float, v: float, dz: float):
        x, y = u * devant[0] + v * le_long[0], u * devant[1] + v * le_long[1]
        z = o.z - (n.x * (x - o.x) + n.y * (y - o.y)) / n.z
        return Point3D(x, y, z + protection.hauteur_m + dz)

    u_min, u_max = min(u for u, _ in contour) + retrait, max(u for u, _ in contour) - retrait
    if u_max - u_min < largeur:
        return []
    nombre = int((u_max - u_min - largeur) // entraxe) + 1
    marge = (u_max - u_min - largeur - (nombre - 1) * entraxe) / 2.0
    eps = 1e-6
    panneaux = []
    for k in range(nombre):
        haut = u_max - marge - k * entraxe              # le bord avant de la rangée
        bas = haut - largeur
        morceaux = _communs(_intervalles(contour, bas + eps), _intervalles(contour, haut - eps))
        for v1, v2 in morceaux:
            v1, v2 = v1 + retrait, v2 - retrait
            if v2 - v1 < longueur:
                continue
            if pans == 1:
                panneaux.append(Face3D([point(haut, v1, 0.0), point(haut, v2, 0.0), point(haut - projetee, v2, montee),
                                        point(haut - projetee, v1, montee)]))
            else:
                faite = haut - projetee
                panneaux.append(Face3D([point(haut, v1, 0.0), point(haut, v2, 0.0), point(faite, v2, montee),
                                        point(faite, v1, montee)]))
                panneaux.append(Face3D([point(bas, v2, 0.0), point(bas, v1, 0.0), point(faite, v1, montee),
                                        point(faite, v2, montee)]))
    return panneaux

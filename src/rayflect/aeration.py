"""La ventilation naturelle par les fenêtres : ce qu'un scénario ouvre, quand, et le débit qui en sort.

Sans cet élément, l'étude ouvre les fenêtres selon sa clé `fenetres`, par ce même module : toutes les baies,
une seule façade, aux heures d'occupation ou jour et nuit. Un scénario qui porte un élément `ouvrants` remplace
ce réglage, pour tout le bâtiment : les
baies des orientations visées s'ouvrent comme il le dit, les autres restent fermées. On compare ainsi « fenêtres
fermées », « ouvertes en journée », « ouvertes la nuit », « traversant », sur le même bâtiment.

CE QUE CALCULE ENERGYPLUS (`ZoneVentilation:WindandStackOpenArea`), par ouvrant et à chaque pas de temps :

    débit du vent      Qv = Ce . A . V          V : vitesse du vent à la hauteur de la pièce
    débit du tirage    Qt = Cd . A . racine(2 g H |Ti - Te| / T)     T : la plus chaude des 2, en kelvins
    débit total        Q  = racine(Qv² + Qt²)

Les 2 coefficients et les 2 longueurs sont à nous. Ce module les pose pour 2 situations :

  UNE SEULE FAÇADE (le défaut). L'air entre par le bas de l'ouvrant et sort par le haut. En intégrant la vitesse
  sur la moitié basse d'un ouvrant de hauteur H et d'aire A, on trouve [D] :
        Qt = Cd0 . (A / 3) . racine(g H |Ti - Te| / T)
  où Cd0 est le coefficient de l'orifice. Pour qu'EnergyPlus rende ce débit avec A et H entiers, on lui donne
  Cd = Cd0 / (3 racine(2)), soit 0,141 pour Cd0 = 0,6. Le vent seul fait entrer Qv = 0,025 . A . V.

  TRAVERSANT (`traversant = true`). La pièce a des ouvrants sur 2 façades au moins et rien n'arrête l'air entre
  elles. EnergyPlus calcule alors Ce lui-même, ouvrant par ouvrant, selon l'angle entre le vent et la façade :
  0,55 de face, 0,30 à 45°, 0 à partir de 99° (`efficacite_du_vent`, relevée sur EnergyPlus 25.2 par
  `verification/ouvrants.py`, à 0,2 % près sur l'année). La note du dictionnaire d'EnergyPlus dit autre chose
  (0,30 à 180°) : c'est le calcul qui fait foi, et le banc le rejoue. Seuls les ouvrants au vent comptent
  donc : ceux sous le vent servent de sortie, supposée au moins aussi grande que l'entrée [H]. Le tirage reste
  celui d'une façade.
  Une pièce qui n'a d'ouvrants que d'un côté est traitée comme une seule façade, et le compte rendu le dit.

L'ASSIDUITÉ (`assiduite`, de 0 à 1) : la part des jours où l'on ouvre vraiment. Sans elle (1, le défaut), les
fenêtres s'ouvrent chaque jour de la plage `heures`. Avec 0,5, 1 jour sur 2 ; avec 2/7 (0,2857), 2 jours sur 7.
Les jours ouverts se choisissent sans tirage au hasard, comme les BSO des occupants (rayflect.bso_occupants) : les
unités de la plage (une journée, ou une nuit quand la plage passe minuit, [22, 6] du soir au matin) sont numérotées
dans l'ordre de l'année, et l'unité de rang n est ouverte quand arrondi((n + 1) . a) dépasse arrondi(n . a). Les jours
ouverts sont ainsi répartis aussi régulièrement que possible, et le même fichier rend les mêmes jours. Aux heures
d'occupation (sans `heures`), seuls les jours occupés comptent : 0,5 ouvre 1 jour occupé sur 2, pas 1 jour sur 2 du
calendrier. Les heures sont celles des occupants (rayflect.horloge) ; une nuit appartient au soir où elle commence.
La part est une donnée de l'utilisateur : aucune valeur n'est tirée d'une enquête sur les occupants.

AUSSI EN OCCUPATION (`aussi_en_occupation = true`) : un scénario n'a qu'un élément `ouvrants`, et ses heures
remplacent l'ouverture de l'étude. Pour jouer « on ouvre en journée comme d'habitude, et la nuit 1 fois sur 2 », la
plage de nuit s'ajoute aux heures d'occupation : celles-ci restent ouvertes chaque jour occupé, l'assiduité ne vaut
que pour la plage. Les seuils de température sont les mêmes pour les 2. `assiduite_en_occupation` (de 0 à 1, 1 par
défaut, ou une entrée « part de journées » du catalogue) dit la part des jours occupés où l'on ouvre aussi aux heures
d'occupation, choisis sans hasard comme ceux de la plage ; c'est elle que joue la fourchette des occupants
(rayflect.fourchette).

LE TYPE D'OUVRANT (`type_d_ouvrant`) : l'aire que l'ouvrant libère, sur l'aire de la baie, Rouvmax du Th-BCE 2020
(tableau 44 : française ou anglaise 0,8 ; italienne ou soufflet 0,4 ; oscillo-battant en soufflet 0,2 ; coulissant
0,4 ; rayflect.hypotheses.OUVRANTS). L'aire ouverte d'une baie vaut Pocc × Rouvmax × l'aire de la baie, comme au
Th-BCE (Aouvmax = Ab × Rouvmax, pondéré par Pocc) : Pocc, la part des baies qu'un occupant manœuvre, vient de l'usage
(0,5 en bureau, 0,7 en logement collectif...), Rouvmax du type d'ouvrant. Sans la clé, l'ouvrant est celui de
l'étude (`type_d_ouvrant`, à la française par défaut) : rien ne change. `part_ouvrable` dit directement la part de
l'aire de la baie, Pocc et Rouvmax compris : avec elle, le type d'ouvrant ne se donne pas. Le coefficient de
l'orifice (0,6) et celui du vent (0,025) restent les mêmes pour tous les types [C] : aucune source lue ne les donne
par type ; un soufflet entrouvert, dont l'air passe par les côtés, en a sans doute d'autres.

LES COMPORTEMENTS MESURÉS (rayflect.comportements) se donnent par leur nom, et le compte rendu cite leur source :
  - `part_des_occupants` : la part des fenêtres ouvertes à chaque unité de la plage, un nombre de 0 à 1 ou une
    entrée « part d'état » du catalogue (« renoptim_nuit_ete_classique » : 37 % des fenêtres ouvertes la nuit, en
    logement). À ne pas confondre avec `part_ouvrable`, la part de l'aire d'une baie que prend son ouvrant. Le débit
    d'un ouvrant est proportionnel à son aire (vent et tirage, voir plus haut) : p des fenêtres ouvertes rendent p du
    débit de toutes, et le planning vaut p sur la plage. Les seuils de température restent posés [H] : la part est
    mesurée sur des nuits d'été, elle ne dit pas qu'on ouvre en hiver ;
    Une entrée « part d'état selon la canicule » (« renoptim_nuit_selon_canicule ») prend sa part des nuits de
    canicule quand la nuit commence un jour de canicule de la météo jouée (rayflect.canicule), sa part ordinaire
    sinon [H : la source repère ses canicules autrement, par la méthode d'Ouzeau et al.] ;
  - `assiduite` prend aussi le nom d'une entrée « part de journées » ;
  - `loi`, À L'ESSAI : une loi de la température extérieure, logit(p) = a + b . T (« haldi_robinson_2009 », bureaux
    de Lausanne). La source donne la part des fenêtres TROUVÉES OUVERTES, petites (90 × 70 cm), basculantes ou
    ouvertes à tout angle, pas une aire ouverte : Rayflect la traduit en part de l'aire ouvrable [H], hiver compris,
    et l'air d'hiver en sort surestimé. Sur l'étude du guide (mesuré le 07/12/2026), le chauffage passe de 17 409 kWh
    (règle de la RE2020) à 31 173 kWh avec des ouvrants à la française, et à 20 474 kWh avec des oscillo-battants
    (`type_d_ouvrant = "oscillo_battant"`, 25 % de l'aire d'une française). La source ne dit pas quelle part de ses
    fenêtres était basculée : aucun des 2 chiffres n'est le bon, la loi reste à l'essai. Il manque l'aire
    réellement ouverte par fenêtre ouverte (l'angle d'ouverture) pour en faire un débit. À chaque heure de la plage
    (sans `heures` : chaque heure d'occupation), le planning vaut p(T) de la
    météo de l'étude, à la même heure. LA LOI REMPLACE LES SEUILS DE LA RE2020 : elle a été ajustée sur l'état des
    fenêtres en toutes saisons, quelle que soit la température intérieure, sans autre condition (Haldi et Robinson
    2009, p. 546) ; y ajouter les seuils compterait 2 fois la réticence à ouvrir quand il fait frais. Les seuils
    sont donc ouverts en grand (-100 °C) et l'étude ne peut pas les régler avec une loi. Seul `vent_maximal_m_s`
    reste. Hors de la plage, la fenêtre est fermée : la source mesure aussi des fenêtres laissées ouvertes en
    l'absence, Rayflect ne les compte pas [H].
  - `loi = "rijal_2008"` (ou `loi_en_occupation`, voir plus bas) : LA LOI DE RIJAL, mesurée dans des bureaux du
    Royaume-Uni, toutes saisons, logit(p) = -6,43 + 0,171 . T opérative de la pièce + 0,166 . T dehors (rayflect.
    comportements). Elle suit la température de la pièce, qui est une sortie du calcul : elle se joue donc DANS
    ENERGYPLUS, par un programme EMS, à chaque pas de temps (4 par heure), sur la température opérative de la pièce au
    pas précédent et la température du dehors de ce pas. La part p devient la part de l'aire ouvrable de la pièce
    ouverte, sans tirage au hasard : la loi d'état de la source (la part des fenêtres trouvées ouvertes à ces
    températures) lue comme une part, comme toutes les parts du dépôt ; le même fichier rend le même résultat. Comme
    pour Haldi et Robinson, elle remplace les seuils de la RE2020 et reste à l'essai : la source relève un état
    ouvert ou fermé, pas une aire [H].
    CE QU'ELLE NE FAIT PAS : la bande morte de ±2 K autour de la température de confort adaptatif de l'algorithme
    complet de la source (p. 11 et 35), où chaque fenêtre garde son état, ni son tirage au hasard : la part suit la loi
    à chaque pas, elle ne garde pas la mémoire des fenêtres déjà ouvertes [H] ; la pluie, le bruit, la sécurité ; les
    fenêtres laissées ouvertes hors des heures où elle joue (la source les ferme hors des heures de bureau, p. 12).
    Une température de pièce prise à la consigne ou à une valeur type, à la place du calcul, se tromperait l'été, là
    où la loi compte : 0,171 par kelvin sur le logit, la cote d'une fenêtre ouverte gagne 19 % par kelvin de plus
    dans la pièce, et une pièce à 28 °C l'après-midi n'est pas à 22 °C.
    La source exclut ses bâtiments climatisés : dans une étude climatisée, la règle SOUS CLIMATISATION reste, et le
    compte rendu dit que la loi y est transposée.
    `loi_en_occupation` (avec `heures`) : la même loi aux heures d'occupation que l'élément ouvre (celles de sa
    plage, et toutes avec `aussi_en_occupation`), quels que soient l'assiduité et la part ; le reste de la plage (la
    nuit) garde sa part, son assiduité et ses seuils. Les seuils deviennent alors des plannings, posés hors des heures
    de la loi, ouverts en grand à ses heures.
Une entrée mesurée pour un autre usage que celui de l'étude reste permise ; le compte rendu le dit.

SOUS CLIMATISATION (`climatisation = true`), une fenêtre d'une pièce climatisée reste fermée tant qu'il fait plus chaud
dehors que la consigne de froid de la pièce à cette heure (26 °C, ou 30 °C hors occupation avec `froid_reduit_c`). Ses
autres conditions restent : seuils de la RE2020 ou loi, plage, assiduité, part des occupants. Cela vaut pour les
fenêtres de l'étude, les ouvrants d'un scénario, l'ouverture de nuit (`fenetres = "nuit"`) et les 3 points de la
fourchette des occupants (rayflect.fourchette). EnergyPlus le décide à chaque pas de temps, sur la température du
dehors de ce pas de temps et la consigne de l'heure : rien n'est lu dans l'avenir (champ « Maximum Outdoor Temperature
Schedule Name » de `ZoneVentilation:WindandStackOpenArea`, qui reçoit le planning de la consigne de froid).
POURQUOI CETTE RÈGLE. Sans elle, la règle de la RE2020 ouvre jusqu'à 3 °C de plus dehors que dedans [S] : faite pour un
bâtiment sans climatisation, où l'air qui bouge soulage, elle fait entrer de l'air chaud que la climatisation retire
aussitôt (sur l'étude du guide, ouverte nuit et jour, une pointe de froid de 71,4 kW, 24,2 kW avec cette règle ;
docs/INSTALLATION.md §4, mesuré le 09/12/2026). Une
règle sur le froid appelé (« fermer quand la climatisation tourne ») ne se décide qu'avec un pas de retard, puisque le
froid d'un pas de temps se connaît après lui ; elle ouvre et ferme à chaque pas quand l'air du dehors est chaud. La
règle retenue ne laisse entrer que de l'air plus frais que la consigne : quand le froid tourne, la pièce est à sa
consigne, et l'air des fenêtres ne lui apporte pas de chaleur sensible. Il peut lui apporter de la vapeur d'eau, que la
climatisation condense : elle est comptée dans le froid avec la vapeur. [H : on suppose que l'occupant d'un local
climatisé ferme quand il fait plus chaud dehors que ce que tient la machine.]
`fenetres_ouvertes_sous_climatisation = true` revient à l'ancienne règle (les seuils de la RE2020 seuls), pour
retrouver un résultat d'avant ; refusé sans climatisation, où il ne changerait rien.

CE QUI N'EST PAS MODÉLISÉ : le tirage d'un niveau à l'autre (cage d'escalier, atrium, cheminée), qui demande le
réseau de flux d'air d'EnergyPlus ; les portes intérieures ; la pluie, le bruit et la sécurité, qui décident
souvent de l'ouverture réelle ; les occupants, remplacés par une règle de température. Aucun cas normalisé ne
vérifie ces débits : `verification/ouvrants.py` contrôle seulement qu'EnergyPlus applique bien les formules
ci-dessus avec nos coefficients.

Chaque valeur porte son origine : [S] lue dans une source, [C] citée sans relecture, [D] déduite, [H] hypothèse.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
import math
from typing import Dict, List, Optional, Sequence, Tuple, Union

from honeybee_energy.ventcool.control import VentilationControl

from rayflect import comportements, hypotheses as hyp, ventilation
from rayflect.io.releve import secteur

COEFFICIENT_D_ORIFICE = 0.6             # [C] orifice à bord vif ; valeur d'usage des guides de ventilation
# [C] Warren et Parkins, 1985, repris par le guide CIBSE AM10 : sur une seule façade, le vent fait entrer
# 0,025 . A . V. Cité de mémoire, non relu à la source.
EFFICACITE_DU_VENT_UNE_FACADE = 0.025
ECART_D_AZIMUT_TRAVERSANT_DEG = 90.0    # [H] 2 façades comptent comme opposées à partir de cet écart
PARTS_D_ETAT = ("part_d_etat", "part_d_etat_selon_canicule")     # les formes que `part_des_occupants` accepte
DIT_SOUS_CLIMATISATION = ("fenêtres des pièces climatisées fermées tant qu'il fait plus chaud dehors que leur consigne "
                          "de froid de l'heure [H] : l'air chaud du dehors n'entre pas pendant que la climatisation "
                          "tourne (fenetres_ouvertes_sous_climatisation = true pour l'ancienne règle)")


@dataclass(frozen=True)
class Ouvrants:
    """Les fenêtres qu'un scénario ouvre. Les valeurs par défaut sont celles de `rayflect.hypotheses`."""
    orientations: Optional[Tuple[str, ...]] = None      # None : toutes les façades
    part_ouvrable: Optional[float] = None               # None : celle de l'usage (hypotheses.USAGES, RE2020)
    part_de_hauteur: float = 1.0                        # part de la hauteur de la baie que prend l'ouvrant
    heures: Optional[Tuple[int, int]] = None            # None : en occupation ; (0, 24) : jour et nuit ; (22, 6)
    seuil_interieur_c: float = hyp.OUVERTURE_T_INTERIEURE_MIN_C     # [S] RE2020 : on ouvre au-dessus, dedans...
    exterieur_minimal_c: float = hyp.OUVERTURE_T_EXTERIEURE_MIN_C   # ...s'il fait au moins cela dehors...
    ecart_minimal_k: float = hyp.OUVERTURE_ECART_MIN_K              # ...et au moins cet écart de fraîcheur
                                                                    # (négatif : il peut faire plus chaud dehors)
    traversant: bool = False
    vent_maximal_m_s: float = 40.0                      # au-delà, on ferme ; 40 : jamais, le défaut d'EnergyPlus
    assiduite: Union[float, str] = 1.0                  # [H] la part des jours où l'on ouvre ; 1 : chaque jour,
                                                        # l'ancien comportement ; une donnée, ou une entrée du
                                                        # catalogue (rayflect.comportements)
    aussi_en_occupation: bool = False                   # True : ouvert aussi aux heures d'occupation, chaque jour
    part_des_occupants: Optional[Union[float, str]] = None  # la part des fenêtres ouvertes sur la plage ; None : 1
    loi: Optional[str] = None                           # une loi du catalogue : la part suit la température du dehors
    type_d_ouvrant: Optional[str] = None                # None : celui de l'étude (à la française par défaut)
    assiduite_en_occupation: Union[float, str] = 1.0    # avec aussi_en_occupation : la part des jours occupés ouverts
    loi_en_occupation: Optional[str] = None             # avec heures : la loi de la pièce aux heures occupées

    def __post_init__(self) -> None:
        if self.part_ouvrable is not None and not 0.0 < self.part_ouvrable <= 1.0:
            raise ValueError("part_ouvrable est une part de l'aire de la baie, au-dessus de 0 et jusqu'à 1")
        if not 0.0 < self.part_de_hauteur <= 1.0:
            raise ValueError("part_de_hauteur est une part de la hauteur de la baie, au-dessus de 0 et jusqu'à 1")
        if self.heures is not None:
            heures = tuple(self.heures)
            if len(heures) != 2 or any(isinstance(h, bool) or not isinstance(h, int) or not 0 <= h <= 24
                                       for h in heures) or heures[0] == heures[1]:
                raise ValueError("heures : 2 heures entières de 0 à 24, par exemple [22, 6] ou [0, 24]")
        if not 0.0 < self.vent_maximal_m_s <= 40.0:
            raise ValueError("vent_maximal_m_s : une vitesse de vent, au-dessus de 0 et jusqu'à 40 m/s")
        if isinstance(self.assiduite, str):
            comportements.lire(self.assiduite, ("part_de_journees",))
        elif isinstance(self.assiduite, bool) or not isinstance(self.assiduite, (int, float)) \
                or not 0.0 <= self.assiduite <= 1.0:
            raise ValueError("assiduite est la part des jours où l'on ouvre, de 0 (jamais) à 1 (chaque jour), ou le nom "
                             "d'une entrée du catalogue (rayflect.comportements)")
        if isinstance(self.part_des_occupants, str):
            comportements.lire(self.part_des_occupants, PARTS_D_ETAT)
        elif self.part_des_occupants is not None and (
                isinstance(self.part_des_occupants, bool) or not isinstance(self.part_des_occupants, (int, float))
                or not 0.0 < self.part_des_occupants <= 1.0):
            raise ValueError("part_des_occupants est la part des fenêtres ouvertes, au-dessus de 0 et jusqu'à 1, ou le "
                             "nom d'une entrée du catalogue ; pour ne jamais ouvrir : assiduite = 0")
        if self.type_d_ouvrant is not None:
            if self.type_d_ouvrant not in hyp.OUVRANTS:
                raise ValueError(f"type_d_ouvrant : « {self.type_d_ouvrant} » inconnu. Connus : {', '.join(hyp.OUVRANTS)}")
            if self.part_ouvrable is not None:
                raise ValueError("type_d_ouvrant et part_ouvrable : part_ouvrable dit déjà toute la part de la baie "
                                 "ouverte, type d'ouvrant compris ; l'un ou l'autre")
        if self.loi is not None:
            comportements.lire(self.loi, comportements.LOIS)
            if self.part_des_occupants is not None:
                raise ValueError("loi et part_des_occupants disent tous 2 la part des fenêtres ouvertes : l'un ou l'autre")
            if self.aussi_en_occupation:
                raise ValueError("loi : sans heures, elle vaut déjà aux heures d'occupation ; aussi_en_occupation n'y "
                                 "ajoute rien")
            seuils = (self.seuil_interieur_c, self.exterieur_minimal_c, self.ecart_minimal_k)
            if seuils != (hyp.OUVERTURE_T_INTERIEURE_MIN_C, hyp.OUVERTURE_T_EXTERIEURE_MIN_C, hyp.OUVERTURE_ECART_MIN_K):
                raise ValueError("loi : elle remplace les seuils de température (voir rayflect.aeration) ; ne pas "
                                 "régler seuil_interieur_c, exterieur_minimal_c ni ecart_minimal_k avec elle")
        if not isinstance(self.aussi_en_occupation, bool):
            raise ValueError("aussi_en_occupation : true ou false")
        if self.aussi_en_occupation and self.heures is None:
            raise ValueError("aussi_en_occupation s'ajoute à une plage d'heures : donner heures, par exemple [18, 8]")
        if isinstance(self.assiduite_en_occupation, str):
            comportements.lire(self.assiduite_en_occupation, ("part_de_journees",))
        elif isinstance(self.assiduite_en_occupation, bool) or not isinstance(self.assiduite_en_occupation, (int, float)) \
                or not 0.0 <= self.assiduite_en_occupation <= 1.0:
            raise ValueError("assiduite_en_occupation est la part des jours occupés où l'on ouvre aux heures "
                             "d'occupation, de 0 à 1, ou le nom d'une entrée du catalogue (rayflect.comportements)")
        if self.assiduite_en_occupation != 1.0 and not self.aussi_en_occupation:
            raise ValueError("assiduite_en_occupation ne vaut qu'avec aussi_en_occupation = true")
        if self.loi_en_occupation is not None:
            comportements.lire(self.loi_en_occupation, ("loi_t_interieure_exterieure",))
            if self.heures is None:
                raise ValueError("loi_en_occupation vaut aux heures d'occupation d'une plage ; sans plage : loi")
            if self.assiduite_en_occupation != 1.0:
                raise ValueError("loi_en_occupation et assiduite_en_occupation disent tous 2 ce qui s'ouvre en "
                                 "occupation : l'un ou l'autre")
            if self.loi is not None:
                raise ValueError("loi_en_occupation s'ajoute à une plage jouée par sa part, pas par une loi")

    def quand(self) -> str:
        if self.heures is None:
            return "en occupation"
        plage = "jour et nuit" if tuple(self.heures) == (0, 24) else f"de {self.heures[0]} h à {self.heures[1]} h"
        return plage + (" et en occupation" if self.aussi_en_occupation else "")

    @property
    def la_assiduite(self) -> float:
        """L'assiduité en nombre : la donnée, ou la valeur de l'entrée du catalogue."""
        if isinstance(self.assiduite, str):
            return comportements.lire(self.assiduite, ("part_de_journees",)).valeur
        return float(self.assiduite)

    @property
    def la_assiduite_en_occupation(self) -> float:
        """La part des jours occupés ouverts aux heures d'occupation, avec `aussi_en_occupation`, en nombre."""
        if isinstance(self.assiduite_en_occupation, str):
            return comportements.lire(self.assiduite_en_occupation, ("part_de_journees",)).valeur
        return float(self.assiduite_en_occupation)

    @property
    def la_part(self) -> float:
        """La part des fenêtres ouvertes sur la plage, quand elle est fixe ; 1 sans `part_des_occupants`."""
        if isinstance(self.part_des_occupants, str):
            return comportements.lire(self.part_des_occupants, PARTS_D_ETAT).valeur
        return 1.0 if self.part_des_occupants is None else float(self.part_des_occupants)

    @property
    def entrees(self) -> List["comportements.Comportement"]:
        """Les entrées du catalogue que l'élément nomme."""
        rendu = []
        if isinstance(self.assiduite, str):
            rendu.append(comportements.lire(self.assiduite, ("part_de_journees",)))
        if isinstance(self.part_des_occupants, str):
            rendu.append(comportements.lire(self.part_des_occupants, PARTS_D_ETAT))
        if self.loi is not None:
            rendu.append(comportements.lire(self.loi, comportements.LOIS))
        if isinstance(self.assiduite_en_occupation, str) and self.assiduite_en_occupation != self.assiduite:
            rendu.append(comportements.lire(self.assiduite_en_occupation, ("part_de_journees",)))
        if self.loi_en_occupation is not None:
            rendu.append(comportements.lire(self.loi_en_occupation, ("loi_t_interieure_exterieure",)))
        return rendu

    @property
    def loi_de_la_piece(self) -> Optional["comportements.Comportement"]:
        """La loi qui suit la température de la pièce (LA LOI DE RIJAL), jouée dans EnergyPlus ; None sans elle."""
        for nom in (self.loi, self.loi_en_occupation):
            if nom is not None:
                entree = comportements.lire(nom, comportements.LOIS)
                if entree.forme == "loi_t_interieure_exterieure":
                    return entree
        return None

    @property
    def selon_la_canicule(self) -> bool:
        """Vrai quand la part des occupants change les nuits de canicule."""
        return (isinstance(self.part_des_occupants, str) and comportements.lire(
            self.part_des_occupants, PARTS_D_ETAT).forme == "part_d_etat_selon_canicule")

    @property
    def a_son_planning(self) -> bool:
        """Vrai quand le planning d'ouverture s'écrit heure par heure (rayflect.aeration._planning_assidu)."""
        return (self.la_assiduite < 1.0 or self.aussi_en_occupation or self.part_des_occupants is not None
                or self.loi is not None)

    @property
    def de_nuit(self) -> bool:
        """Vrai quand la plage passe minuit : l'unité d'ouverture est alors une nuit, du soir au matin."""
        return self.heures is not None and self.heures[0] > self.heures[1]


COEFFICIENT_DE_TIRAGE = COEFFICIENT_D_ORIFICE / (3.0 * 2.0 ** 0.5)       # [D] voir l'en-tête : 0,141
AVERTISSEMENT_LOI = (
    "à savoir : loi à l'essai. Elle donne la part des fenêtres trouvées ouvertes (petites, 90 × 70 cm, basculantes ou "
    "ouvertes à tout angle), pas une aire ouverte ; Rayflect la traduit en part de l'aire ouvrable [H], hiver compris : "
    "l'air d'hiver en sort surestimé : sur l'étude du guide, le chauffage passe de 17 409 kWh à 31 173 kWh avec des "
    "ouvrants à la française, à 20 474 kWh avec des oscillo-battants (mesuré le 07/12/2026)")
SANS_SEUIL_C = -100.0                   # le bas du domaine d'EnergyPlus pour ces seuils : aucun seuil
AVERTISSEMENT_LOI_DE_LA_PIECE = (
    "à savoir : loi à l'essai, LE CHAUFFAGE EN SORT EN BORNE HAUTE. Elle donne la part des fenêtres trouvées "
    "ouvertes, pas une aire ouverte : une fenêtre ouverte est jouée ouverte sur toute son aire ouvrable [H], hiver "
    "compris, quand elle est souvent entrebâillée l'hiver ; la bande morte de la source (±2 K autour de la "
    "température de confort, où chaque fenêtre garde son état) n'est pas jouée. Mesurée dans des bureaux non "
    "climatisés du Royaume-Uni, jouée sous le climat de l'étude [H]. Sur les bureaux du guide, elle ouvre 14 % de "
    "l'aire ouvrable l'hiver et le chauffage passe de 20 837 à 31 449 kWh (mesuré le 10/12/2026)")


def efficacite_du_vent(traversant: bool, azimut_de_l_ouvrant_deg: float = 0.0, vent_venant_de_deg: float = 0.0) -> float:
    """Ce, la part de la vitesse du vent qui passe par l'ouvrant.

    En traversant, c'est la règle qu'applique EnergyPlus 25.2 quand on le laisse calculer : 0,55 quand le vent
    arrive de face, 0,25 de moins par 45° d'écart, jamais moins de 0.
    """
    if not traversant:
        return EFFICACITE_DU_VENT_UNE_FACADE
    return max(0.0, 0.55 - 0.25 * _ecart_d_azimut(azimut_de_l_ouvrant_deg, vent_venant_de_deg) / 45.0)


def debit_m3_s(aire_m2: float, hauteur_m: float, dedans_c: float, dehors_c: float, vent_m_s: float,
               efficacite: float) -> float:
    """Le débit d'un ouvrant grand ouvert, par les formules de l'en-tête : vent et tirage, en quadrature."""
    du_vent = efficacite * aire_m2 * vent_m_s
    du_tirage = COEFFICIENT_DE_TIRAGE * aire_m2 * (
        2.0 * 9.81 * hauteur_m * abs(dedans_c - dehors_c) / (max(dedans_c, dehors_c) + 273.15)) ** 0.5
    return (du_vent ** 2 + du_tirage ** 2) ** 0.5


def combien(nombre: int, un: str, plusieurs: str) -> str:
    """« 1 pièce », « 3 pièces » : le nombre en chiffres, le nom accordé."""
    return f"{int(nombre)} {un if int(nombre) < 2 else plusieurs}"


def _ecart_d_azimut(a: float, b: float) -> float:
    return abs((a - b + 180.0) % 360.0 - 180.0)


def est_traversante(baies) -> bool:
    """Vrai si ces baies regardent au moins 2 côtés nettement différents."""
    azimuts = [baie.azimuth for baie in baies]
    return any(_ecart_d_azimut(a, b) >= ECART_D_AZIMUT_TRAVERSANT_DEG for a in azimuts for b in azimuts)


def retenue(rang: int, assiduite: float) -> bool:
    """L'unité de rang `rang` (0 pour la première) est-elle ouverte ? Sans hasard : arrondi((n + 1) a) > arrondi(n a).

    Sur N unités, le nombre d'ouvertes est arrondi(N a), et 2 unités ouvertes ne sont jamais plus éloignées que
    nécessaire : 0,5 en ouvre 1 sur 2, en commençant par la première ; 2/7 en ouvre 2 sur 7."""
    a = round(float(assiduite), 9)              # 2/7 écrit 0,2857142857 : on ne garde pas le bruit des décimales
    return math.floor((rang + 1) * a + 0.5 + 1e-9) > math.floor(rang * a + 0.5 + 1e-9)


def unite(jour, heure: int, heures: Optional[Tuple[int, int]]) -> Optional[int]:
    """L'unité d'ouverture (le numéro d'un jour, ordinal) où tombe cette heure des occupants, ou None hors de la plage.

    Une plage qui passe minuit ([22, 6]) forme une seule nuit, comptée au soir où elle commence : la règle des
    appareils (`horloge.jour_de_la_plage`)."""
    from rayflect import horloge as horloges

    if heures is None:
        return jour.toordinal()
    debut = horloges.jour_de_la_plage(jour, heure, tuple(heures))
    return None if debut is None else debut.toordinal()


def ouvertures(ouvrants: Ouvrants, usage: Optional[hyp.Usage], horloge=None,
               t_exterieure_c: Optional[Sequence[float]] = None, canicule=None) -> Tuple[List[float], int, int]:
    """Les 8 760 heures (en heure normale, l'ordre de la météo), à la part des fenêtres ouvertes : 1, 0, la part des
    occupants, ou p(T) de la loi ; le nombre d'unités ouvertes et le nombre d'unités de la plage. Les heures se
    lisent à l'horloge des occupants (rayflect.horloge) ; la température extérieure, à l'heure de la météo.

    Avec `aussi_en_occupation`, les heures d'occupation sont ouvertes en entier chaque jour occupé, quelle que soit
    l'assiduité ou la part : elles ne valent que pour la plage. `canicule` (rayflect.canicule) : les jours de canicule
    de la météo, pour une part qui en dépend ; une unité est de canicule quand son premier jour l'est.

    Une loi qui suit la température de la pièce (`loi_de_la_piece`) vaut 1 aux heures où elle joue : la part s'y
    décide pendant le calcul (voir `heures_de_la_loi` et LA LOI DE RIJAL dans l'en-tête)."""
    from rayflect import horloge as horloges

    horloge = horloge or horloges.Horloge()
    occupe: Optional[Sequence[bool]] = None
    if ouvrants.heures is None:
        occupe = horloges.occupees(usage or hyp.USAGES["bureau"], horloge)
    unites: List[Optional[int]] = []
    for k in range(horloges.HEURES_DE_L_ANNEE):
        jour, heure = horloge.legale(k)
        if occupe is not None and not occupe[k]:
            unites.append(None)
        else:
            unites.append(unite(jour, heure, ouvrants.heures))
    rangs: Dict[int, int] = {}
    premier_jour: Dict[int, int] = {}
    for k, u in enumerate(unites):
        if u is not None and u not in rangs:
            rangs[u] = len(rangs)
            premier_jour[u] = k // 24
    ouvertes = {u for u, rang in rangs.items() if retenue(rang, ouvrants.la_assiduite)}
    valeurs: List[float] = [1 if u is not None and u in ouvertes else 0 for u in unites]
    if ouvrants.loi is not None and ouvrants.loi_de_la_piece is not None:
        pass                    # 1 aux heures où la loi joue : EnergyPlus en fait la part (LA LOI DE RIJAL)
    elif ouvrants.loi is not None:
        if t_exterieure_c is None or len(t_exterieure_c) != horloges.HEURES_DE_L_ANNEE:
            raise ValueError("ouvrants : une loi demande les 8 760 températures extérieures de la météo")
        entree = comportements.lire(ouvrants.loi, ("loi_t_exterieure",))
        valeurs = [round(comportements.part_ouverte(entree, t), 4) if v else 0 for v, t in zip(valeurs, t_exterieure_c)]
    elif ouvrants.selon_la_canicule:
        entree = comportements.lire(ouvrants.part_des_occupants, PARTS_D_ETAT)
        jours = set(canicule.jours) if canicule is not None else set()
        valeurs = [(entree.valeur_canicule if premier_jour[u] in jours else entree.valeur) if v else 0
                   for v, u in zip(valeurs, unites)]
    elif ouvrants.la_part < 1.0:
        valeurs = [ouvrants.la_part if v else 0 for v in valeurs]
    if ouvrants.aussi_en_occupation:
        occupe = horloges.occupees(usage or hyp.USAGES["bureau"], horloge)
        if ouvrants.la_assiduite_en_occupation < 1.0:
            # Les jours occupés, numérotés dans l'ordre de l'année, retenus sans hasard comme les unités de la plage.
            jours = [horloge.legale(k)[0].toordinal() if o else None for k, o in enumerate(occupe)]
            rangs_occupes: Dict[int, int] = {}
            for j in jours:
                if j is not None and j not in rangs_occupes:
                    rangs_occupes[j] = len(rangs_occupes)
            retenus = {j for j, rang in rangs_occupes.items() if retenue(rang, ouvrants.la_assiduite_en_occupation)}
            occupe = [j is not None and j in retenus for j in jours]
        valeurs = [1 if o else v for v, o in zip(valeurs, occupe)]
    return valeurs, len(ouvertes), len(rangs)


def heures_de_la_loi(ouvrants: Ouvrants, usage: Optional[hyp.Usage], horloge=None) -> List[int]:
    """Les 8 760 heures (rangées comme `ouvertures`) : 1 où la loi de la pièce décide de la part ouverte, 0 ailleurs.
    Avec `loi`, les heures ouvertes de la plage ; avec `loi_en_occupation`, les heures d'occupation que l'élément
    ouvre (de sa plage, ou toutes avec `aussi_en_occupation`), quelle que soit son assiduité."""
    from rayflect import horloge as horloges

    if ouvrants.loi_de_la_piece is None:
        return [0] * horloges.HEURES_DE_L_ANNEE
    if ouvrants.loi is not None:
        return [1 if v else 0 for v in ouvertures(ouvrants, usage, horloge)[0]]
    horloge = horloge or horloges.Horloge()
    plage = ouvertures(replace(ouvrants, assiduite=1.0, part_des_occupants=None, loi_en_occupation=None,
                               assiduite_en_occupation=1.0), usage, horloge)[0]
    occupe = horloges.occupees(usage or hyp.USAGES["bureau"], horloge)
    return [1 if o and v else 0 for o, v in zip(occupe, plage)]


PLANNING_ASSIDU = "ouvrants_assidus"
PLANNING_DE_LA_LOI = "ouvrants_loi"         # 1 aux heures où la loi de la pièce joue
PART_DE_LA_LOI = "ouvrants_loi_piece"       # la part ouverte d'une pièce, écrite par le programme EMS (suffixe : _1...)
SEUILS_SELON_L_HEURE = "ouvrants_seuil"     # avec loi_en_occupation : les seuils, posés hors des heures de la loi
SAISONS = (("hiver", (12, 1, 2)), ("mi-saison", (3, 4, 5, 9, 10, 11)), ("été", (6, 7, 8)))


def _texte_ems(entree: "comportements.Comportement", pieces: Sequence[str]) -> str:
    """Le programme EMS de la loi de la pièce : pour chaque pièce, à chaque pas de temps, avant le calcul des débits,
    part = planning fixe + planning de la loi × p(T opérative de la pièce au pas précédent, T dehors de ce pas).
    Les planning fixe et de la loi ne valent jamais 1 à la même heure."""
    lignes = [
        "\nEnergyManagementSystem:Sensor,\n  rf_t_dehors, Environment, Site Outdoor Air Drybulb Temperature;\n",
        f"\nEnergyManagementSystem:Sensor,\n  rf_fixe, {PLANNING_ASSIDU}, Schedule Value;\n",
        f"\nEnergyManagementSystem:Sensor,\n  rf_loi, {PLANNING_DE_LA_LOI}, Schedule Value;\n"]
    programme = []
    for n, piece in enumerate(pieces, start=1):
        lignes.append(f"\nEnergyManagementSystem:Sensor,\n  rf_top_{n}, {piece}, Zone Operative Temperature;\n")
        lignes.append(f"\nSchedule:Constant,\n  {PART_DE_LA_LOI}_{n}, {PLANNING_DE_LA_LOI}_part, 0;\n")
        lignes.append(f"\nEnergyManagementSystem:Actuator,\n  rf_part_{n}, {PART_DE_LA_LOI}_{n}, Schedule:Constant, "
                      f"Schedule Value;\n")
        lignes.append(f"\nOutput:Variable,\n  {PART_DE_LA_LOI}_{n}, Schedule Value, Hourly;\n")
        programme += [f"  SET rf_x = {entree.b:g} * rf_top_{n} + {entree.c:g} * rf_t_dehors - {-entree.a:g},",
                      f"  SET rf_part_{n} = rf_fixe + rf_loi / (1 + (@Exp (0 - rf_x))),"]
    programme[-1] = programme[-1][:-1] + ";"
    lignes.append("\nEnergyManagementSystem:Program,\n  rf_ouvrants_loi,\n" + "\n".join(programme) + "\n")
    lignes.append("\nEnergyManagementSystem:ProgramCallingManager,\n  rf_ouvrants_loi, BeginTimestepBeforePredictor, "
                  "rf_ouvrants_loi;\n")
    lignes.append(f"\nOutput:Variable,\n  {PLANNING_DE_LA_LOI}, Schedule Value, Hourly;\n")
    return "".join(lignes)


def parts_de_la_loi(resultats) -> Optional[Dict[str, float]]:
    """La part moyenne ouverte par la loi de la pièce, aux heures où elle joue, par saison, toutes pièces confondues :
    lue dans les sorties d'EnergyPlus (`resultats` : rayflect.puissance.Annee). None sans la loi."""
    series = resultats.data_collections_by_output_name("Schedule Value")

    def cle(serie) -> str:
        return " ".join(str(v) for v in serie.header.metadata.values()).upper()

    loi = [s for s in series if PLANNING_DE_LA_LOI.upper() in cle(s).split()]
    pieces = [s for s in series if any(m.startswith(PART_DE_LA_LOI.upper() + "_") for m in cle(s).split())]
    if not loi or not pieces:
        return None
    mois = [d.month for d in loi[0].datetimes]
    rendu = {}
    for saison, ses_mois in SAISONS:
        parts = [p for s in pieces for p, g, m in zip(s.values, loi[0].values, mois) if g > 0.5 and m in ses_mois]
        if parts:
            rendu[saison] = sum(parts) / len(parts)
    toutes = [p for s in pieces for p, g in zip(s.values, loi[0].values) if g > 0.5]
    if toutes:
        rendu["année"] = sum(toutes) / len(toutes)
    return rendu


def dire_les_parts(parts: Dict[str, float]) -> str:
    """La ligne du compte rendu : la part moyenne que la loi de la pièce a ouverte, par saison."""
    morceaux = [f"{saison} {100 * parts[saison]:.0f} %" for saison, _m in SAISONS if saison in parts]
    return (f"loi de la pièce, relevée dans le calcul : part de l'aire ouvrable ouverte, en moyenne sur les heures où "
            f"elle joue, {', '.join(morceaux)} ; sur l'année {100 * parts.get('année', 0.0):.0f} %")


def _planning_assidu(ouvrants: Ouvrants, usage, horloge, dossier, t_exterieure_c=None,
                     canicule=None) -> Tuple[str, List[str]]:
    """Le planning d'ouverture d'une assiduité inférieure à 1 (son texte d'EnergyPlus), et ce que le compte rendu en
    dit. Le fichier des 8 760 heures est écrit dans `dossier`, celui du fichier d'EnergyPlus, nommé sans son chemin
    (`horloge.planning_des_occupants`, le même que pour les appareils)."""
    from rayflect import horloge as horloges

    valeurs, ouvertes, toutes = ouvertures(ouvrants, usage, horloge, t_exterieure_c, canicule)
    de_la_loi = heures_de_la_loi(ouvrants, usage, horloge)
    fixes = [0 if g else v for v, g in zip(valeurs, de_la_loi)]
    planning = horloges.planning_des_occupants(fixes, dossier, PLANNING_ASSIDU, f"{PLANNING_ASSIDU}_part", "ouvert",
                                               horloge)
    if ouvrants.loi_de_la_piece is not None:
        planning += horloges.planning_des_occupants(de_la_loi, dossier, PLANNING_DE_LA_LOI, f"{PLANNING_DE_LA_LOI}_part",
                                                    "loi", horloge)
        if ouvrants.loi is None:
            # loi_en_occupation : les seuils de la RE2020 restent la nuit, la loi les remplace en occupation.
            for nom, seuil in (("interieur", ouvrants.seuil_interieur_c), ("ecart", ouvrants.ecart_minimal_k),
                               ("exterieur", ouvrants.exterieur_minimal_c)):
                planning += horloges.planning_des_occupants(
                    [SANS_SEUIL_C if g else seuil for g in de_la_loi], dossier, f"{SEUILS_SELON_L_HEURE}_{nom}",
                    f"{SEUILS_SELON_L_HEURE}_{nom}_c", "seuil", horloge, bornes=(SANS_SEUIL_C, 100.0))
    quoi = ("nuits", "nuit") if ouvrants.de_nuit else ("jours occupés", "jour occupé") if ouvrants.heures is None \
        else ("jours", "jour")
    dit: List[str] = []
    a = ouvrants.la_assiduite
    d_ou = "entrée du catalogue" if isinstance(ouvrants.assiduite, str) else "donnée de l'étude"
    if a <= 0:
        dit.append(f"assiduité de 0, {d_ou} : fenêtres jamais ouvertes, 0 {quoi[0]} sur {toutes}")
    elif a < 1:
        tous_les = f"{1 / a:.3g}".replace(".", ",")
        dit.append(f"assiduité de {a:g}, {d_ou} : fenêtres ouvertes {ouvertes} {quoi[0]} sur {toutes}, réparties sans "
                   f"hasard dans l'année (1 {quoi[1]} sur {tous_les} en moyenne)")
    if ouvrants.aussi_en_occupation and ouvrants.la_assiduite_en_occupation < 1.0:
        d_ou = ("entrée du catalogue" if isinstance(ouvrants.assiduite_en_occupation, str) else "donnée de l'étude")
        dit.append(f"aux heures d'occupation : fenêtres ouvertes {100 * ouvrants.la_assiduite_en_occupation:g} % des "
                   f"jours occupés, {d_ou}, choisis sans hasard, les seuils de température en plus")
    if ouvrants.loi_de_la_piece is not None:
        entree = ouvrants.loi_de_la_piece
        ou = (f"aux heures de la plage ({sum(de_la_loi)} heures)" if ouvrants.loi is not None else
              f"aux heures d'occupation qu'il ouvre ({sum(de_la_loi)} heures), le reste de la plage gardant sa part, "
              f"son assiduité et ses seuils")
        dit.append(f"part des fenêtres ouvertes selon la température opérative de chaque pièce et celle du dehors, par "
                   f"la loi « {entree.nom} », {ou} : EnergyPlus l'évalue à chaque pas de temps (programme EMS), sans "
                   f"tirage au hasard ; elle remplace les seuils de la RE2020 ; la bande morte de l'algorithme complet "
                   f"de la source, la pluie, le bruit et la sécurité ne sont pas joués [H]")
        dit.append(AVERTISSEMENT_LOI_DE_LA_PIECE)
    elif ouvrants.loi is not None:
        dans_la_plage = [v for v, u in zip(valeurs, ouvertures(replace(ouvrants, loi=None), usage, horloge)[0]) if u]
        moyenne = sum(dans_la_plage) / len(dans_la_plage) if dans_la_plage else 0.0
        dit.append(f"part des fenêtres ouvertes selon la température extérieure de chaque heure, par la loi « "
                   f"{ouvrants.loi} » : {100 * moyenne:.0f} % en moyenne sur les heures de la plage ; elle remplace les "
                   f"seuils de température de la RE2020")
        dit.append(AVERTISSEMENT_LOI)
    elif ouvrants.selon_la_canicule:
        entree = comportements.lire(ouvrants.part_des_occupants, PARTS_D_ETAT)
        if canicule is None or not canicule.detectee:
            dit.append(f"à savoir : les nuits de canicule ne sont pas repérées dans cette météo (voir le compte rendu "
                       f"de la météo) : la part des nuits ordinaires, {100 * entree.valeur:g} %, vaut toute l'année")
        else:
            nuits = len(canicule.jours)
            dit.append(f"part des fenêtres ouvertes sur la plage : {100 * entree.valeur:g} % les nuits ordinaires, "
                       f"{100 * entree.valeur_canicule:g} % les {nuits} nuits qui commencent un jour de canicule de la "
                       f"météo [H : la source repère ses canicules par la méthode d'Ouzeau et al., Rayflect par les "
                       f"indicateurs biométéorologiques], les seuils de température en plus [H]")
    elif ouvrants.part_des_occupants is not None:
        d_part = "entrée du catalogue" if isinstance(ouvrants.part_des_occupants, str) else "donnée de l'étude"
        dit.append(f"part des fenêtres ouvertes sur la plage : {100 * ouvrants.la_part:g} %, {d_part}, chaque unité "
                   f"ouverte, les seuils de température en plus [H]")
    for entree in ouvrants.entrees:
        dit.append(comportements.dire(entree))
        avertir = comportements.avertissement(entree, getattr(usage, "nom", None))
        if avertir:
            dit.append(avertir)
    return planning, dit


def poser(modele, ouvrants: Ouvrants, usage: hyp.Usage, horloge=None, dossier=None,
          t_exterieure_c: Optional[Sequence[float]] = None, canicule=None,
          type_par_defaut: str = "francaise", fermer_sous_climatisation: bool = False) -> Tuple[str, List[str]]:
    """Remplace l'ouverture des fenêtres du modèle. À appeler après `hypotheses.appliquer`.

    `fermer_sous_climatisation` : dans une étude climatisée, les fenêtres d'une pièce climatisée restent fermées tant
    qu'il fait plus chaud dehors que sa consigne de froid de l'heure (voir l'en-tête, SOUS CLIMATISATION).

    `horloge` (rayflect.horloge) : l'heure des occupants, qui fait les jours ouverts quand l'assiduité est
    inférieure à 1 ; sans elle, l'heure normale et l'année de convention. `dossier` : celui du fichier d'EnergyPlus,
    où s'écrit alors le planning des jours ouverts ; il le faut quand l'assiduité est inférieure à 1.
    `t_exterieure_c` : les 8 760 températures extérieures de la météo, pour une `loi`. `canicule` : les jours de
    canicule de la météo (rayflect.canicule). `type_par_defaut` : le type d'ouvrant de l'étude.
    Rend (le texte à ajouter au fichier d'EnergyPlus, ce que le compte rendu doit en dire).
    """
    dit_assidu: List[str] = []
    texte_du_planning = ""
    planning = None
    if ouvrants.a_son_planning:
        if dossier is None:
            raise ValueError("ouvrants : ce planning (assiduité, part, loi, aussi_en_occupation) demande le dossier "
                             "du calcul")
        texte_du_planning, dit_assidu = _planning_assidu(ouvrants, usage, horloge, dossier, t_exterieure_c, canicule)
    elif ouvrants.heures is None:
        planning = hyp._occupation(usage, 1.0, 0.0, "ouvrants_en_occupation")
    else:
        planning = ventilation._heures(*ouvrants.heures, "ouvrants_aux_heures")
    type_d_ouvrant = ouvrants.type_d_ouvrant or type_par_defaut
    if type_d_ouvrant not in hyp.OUVRANTS:
        raise ValueError(f"type d'ouvrant : « {type_d_ouvrant} » inconnu. Connus : {', '.join(hyp.OUVRANTS)}")
    if ouvrants.part_ouvrable is not None:
        part, d_ou = ouvrants.part_ouvrable, "donnée"
    elif usage is not None:
        part, d_ou = usage.part_ouvrante, "RE2020 [S]"
    else:
        part, d_ou = hyp.OUVERTURE_PART_DE_BAIE, "RE2020, bureau [S]"
    if ouvrants.part_ouvrable is None and hyp.OUVRANTS[type_d_ouvrant] != hyp.OUVRANT_FRANCAISE:
        # Pocc × Rouvmax : la part des baies manœuvrées de l'usage, l'aire que libère ce type d'ouvrant.
        pocc = part / hyp.OUVRANT_FRANCAISE
        part = pocc * hyp.OUVRANTS[type_d_ouvrant]
        d_ou = (f"Pocc {pocc:.2g} de l'usage × Rouvmax {hyp.OUVRANTS[type_d_ouvrant]:g} d'un ouvrant "
                f"{type_d_ouvrant.replace('_', '-')}, Th-BCE 2020, tableau 44 [S]")
    # Une loi remplace les seuils de la RE2020 (voir l'en-tête) : ils sont ouverts en grand, au bas du domaine
    # d'EnergyPlus.
    seuils = ((SANS_SEUIL_C, SANS_SEUIL_C, SANS_SEUIL_C) if ouvrants.loi is not None else
              (ouvrants.seuil_interieur_c, ouvrants.exterieur_minimal_c, ouvrants.ecart_minimal_k))
    # loi_en_occupation : les seuils sont des plannings, posés hors des heures de la loi (_planning_assidu).
    loi_de_la_piece = ouvrants.loi_de_la_piece
    plannings_des_seuils = ([f"{SEUILS_SELON_L_HEURE}_{nom}" for nom in ("interieur", "ecart", "exterieur")]
                            if loi_de_la_piece is not None and ouvrants.loi is None else ["", "", ""])
    pieces_de_la_loi: List[str] = []
    lignes: List[str] = []
    comptes: Dict[str, float] = {"ouvrants": 0, "aire_m2": 0.0, "traversantes": 0, "une_facade": 0, "climatisees": 0}
    for piece in modele.rooms:
        energie = piece.properties.energy
        # SOUS CLIMATISATION (voir l'en-tête) : la consigne de froid de la pièce, heure par heure, borne l'air du dehors.
        froid = (energie.setpoint.cooling_schedule.identifier
                 if fermer_sous_climatisation and energie.setpoint is not None and energie.hvac is not None else "")
        energie.remove_ventilation_opening()
        energie.window_vent_control = None
        baies = [baie for face in piece.faces for baie in face.apertures
                 if face.boundary_condition.name == "Outdoors" and face.type.name == "Wall"]
        for baie in baies:
            baie.is_operable = False
        ouvertes = [baie for baie in baies
                    if ouvrants.orientations is None or secteur(baie.azimuth) in ouvrants.orientations]
        if not ouvertes:
            continue
        # Le planning entre dans le fichier par la règle d'ouverture de la pièce, que Honeybee écrit ; sans
        # ouvrant de Honeybee, cette règle ne fait rien d'autre. Le planning des jours ouverts s'écrit à part.
        if planning is not None:
            energie.window_vent_control = VentilationControl(schedule=planning)
        traversante = ouvrants.traversant and est_traversante(ouvertes)
        comptes["traversantes" if traversante else "une_facade"] += 1
        comptes["climatisees"] += 1 if froid else 0
        vent = "Autocalculate" if traversante else EFFICACITE_DU_VENT_UNE_FACADE
        if loi_de_la_piece is not None:
            pieces_de_la_loi.append(piece.identifier)
            fraction = f"{PART_DE_LA_LOI}_{len(pieces_de_la_loi)}"
        else:
            fraction = PLANNING_ASSIDU if planning is None else planning.identifier
        for baie in ouvertes:
            baie.is_operable = True
            aire = baie.area * part
            hauteur = (baie.geometry.max.z - baie.geometry.min.z) * ouvrants.part_de_hauteur
            comptes["ouvrants"] += 1
            comptes["aire_m2"] += aire
            lignes.append(
                "ZoneVentilation:WindandStackOpenArea,\n"
                f"  ouvrant_{baie.identifier},  !- Name\n"
                f"  {piece.identifier},  !- Zone Name\n"
                f"  {aire:.4f},  !- Opening Area\n"
                f"  {fraction},  !- Opening Area Fraction Schedule Name\n"
                f"  {vent},  !- Opening Effectiveness\n"
                # 359,97° s'écrirait « 360.0 », qu'EnergyPlus refuse (moins de 360) : arrondir d'abord, puis ramener.
                f"  {round(baie.azimuth % 360.0, 1) % 360.0:.1f},  !- Effective Angle\n"
                f"  {hauteur:.3f},  !- Height Difference\n"
                f"  {COEFFICIENT_DE_TIRAGE:.4f},  !- Discharge Coefficient for Opening\n"
                f"  {seuils[0]:g},  !- Minimum Indoor Temperature\n"
                f"  {plannings_des_seuils[0]},  !- Minimum Indoor Temperature Schedule Name\n"
                "  100,  !- Maximum Indoor Temperature\n"
                "  ,  !- Maximum Indoor Temperature Schedule Name\n"
                f"  {seuils[2]:g},  !- Delta Temperature\n"
                f"  {plannings_des_seuils[1]},  !- Delta Temperature Schedule Name\n"
                f"  {seuils[1]:g},  !- Minimum Outdoor Temperature\n"
                f"  {plannings_des_seuils[2]},  !- Minimum Outdoor Temperature Schedule Name\n"
                "  100,  !- Maximum Outdoor Temperature\n"
                f"  {froid},  !- Maximum Outdoor Temperature Schedule Name\n"
                f"  {ouvrants.vent_maximal_m_s:g};  !- Maximum Wind Speed\n")
    ou = "toutes les façades" if ouvrants.orientations is None else "façades " + ", ".join(ouvrants.orientations)
    if not comptes["ouvrants"]:
        return "", [f"fenêtres : aucune baie à ouvrir sur les {ou} ; toutes restent fermées"]
    quand_ouvrir = ("sans seuil de température : la loi en tient lieu" if ouvrants.loi is not None else
                    f"en occupation sans seuil de température, la loi en tient lieu ; sur la plage au-dessus de "
                    f"{ouvrants.seuil_interieur_c:g} °C dedans, s'il fait au moins {ouvrants.ecart_minimal_k:g} K de "
                    f"moins dehors et au moins {ouvrants.exterieur_minimal_c:g} °C" if loi_de_la_piece is not None else
                    f"au-dessus de {ouvrants.seuil_interieur_c:g} °C dedans, s'il fait au moins "
                    f"{ouvrants.ecart_minimal_k:g} K de moins dehors et au moins {ouvrants.exterieur_minimal_c:g} °C")
    dit = [f"fenêtres ouvertes {ouvrants.quand()} sur {ou} : {combien(comptes['ouvrants'], 'ouvrant', 'ouvrants')}, "
           f"{comptes['aire_m2']:.1f} m² libres ({100 * part:.0f} % de la baie, {d_ou}), {quand_ouvrir}"]
    dit += dit_assidu
    if comptes["traversantes"]:
        dit.append(f"ventilation traversante dans {combien(comptes['traversantes'], 'pièce', 'pièces')} : le vent entre par les "
                   f"ouvrants qui lui font face et sort par les autres ; rien n'arrête l'air entre les façades [H], "
                   f"à confirmer sur place")
    if comptes["une_facade"]:
        cause = ("ouvrants d'un seul côté" if ouvrants.traversant else "une seule façade")
        dit.append(f"{combien(comptes['une_facade'], 'pièce ventilée', 'pièces ventilées')} par {cause} : l'air entre "
                   f"par le bas de l'ouvrant et sort par le haut [D], le vent ajoute "
                   f"{EFFICACITE_DU_VENT_UNE_FACADE:g} × aire × vitesse [C]")
    if comptes["climatisees"]:
        dit.append(DIT_SOUS_CLIMATISATION)
    dit.append("fenêtres : le tirage entre niveaux, la pluie, le bruit et la sécurité ne sont pas comptés")
    if comptes["climatisees"] and loi_de_la_piece is not None:
        dit.append(f"à savoir : « {loi_de_la_piece.nom} » a été mesurée dans des bâtiments à ventilation naturelle, la "
                   f"source exclut ses bâtiments climatisés ; dans cette étude climatisée, elle est transposée [H]")
    ems = _texte_ems(loi_de_la_piece, pieces_de_la_loi) if pieces_de_la_loi else ""
    return texte_du_planning + "\n".join(lignes) + "\n" + ems, dit

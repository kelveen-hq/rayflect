"""Le ventilateur de plafond (brasseur d'air) : il ne refroidit pas l'air, il relève la chaleur que l'on supporte.

L'air en mouvement emporte plus de chaleur de la peau : à la même température, on a moins chaud. LA TEMPÉRATURE DE LA
PIÈCE NE BAISSE PAS ; elle monte même un peu, de la chaleur du moteur. Rayflect compte donc 2 choses distinctes :
  - dans le calcul d'EnergyPlus, la chaleur du moteur dans la pièce, aux heures où il tourne : la température d'air
    et la température opérative rendues sont celles d'une pièce avec un moteur de plus, sans aucun effet de l'air ;
  - après le calcul, les degrés-heures d'inconfort (rayflect.confort) « avec l'air en mouvement » : le seuil
    d'inconfort de chaque heure où il tourne est relevé, comme la norme le fait. Ils sont rendus À CÔTÉ des
    degrés-heures sans cet effet, qui restent ceux de la température opérative (la clé `dh`).

    [[scenario.element]]
    type = "ventilateur_de_plafond"
    puissance_w = 40                    # à donner : la puissance électrique d'un appareil à la vitesse réglée, en W
    vitesse_d_air_m_s = 0.6             # au poste des occupants ; 0,6 par défaut [H], de 0,6 à 2
    nombre = 4                          # facultatif : sinon 1 appareil par 15 m² couverts, arrondi au-dessus
    part_couverte = 1.0                 # la part du plancher des pièces concernées sous un ventilateur [H : toute]
    temperature_de_marche_c = 25        # il tourne quand la température opérative de la pièce l'atteint
    heures = [8, 19]                    # facultatif : une plage à l'heure des occupants ; sinon toutes les heures
    mois = [5, 9]                       # facultatif                                d'occupation
    niveau = 1                          # facultatif : le rang du niveau équipé ; sinon tout le bâtiment
    manoeuvre = "automatique"           # le seul mode joué, voir plus bas

LA MÉTHODE RETENUE, NF EN 16798-1:2019 [S : lue par sa transcription ouverte, pythermalcomfort (Center for the Built
Environment, Berkeley), fonctions adaptive_en et _internal/adaptive_cooling_effect, documentation
pythermalcomfort.readthedocs.io et code github.com/CenterForTheBuiltEnvironment/pythermalcomfort, lus le 16/12/2026 ;
la norme elle-même, payante, n'a pas été ouverte] : dans les bâtiments équipés de ventilateurs, quand la température
opérative atteint 25 °C, la limite haute du confort adaptatif se relève de 1,2 K à partir de 0,6 m/s d'air, 1,8 K
à partir de 0,9 m/s, 2,2 K à partir de 1,2 m/s. Paliers sans interpolation entre eux ; au-dessus de 1,2 m/s, 2,2 K,
jamais plus. Le seuil d'inconfort de Rayflect vient de cette même norme (0,33 × θrm + 18,8 + 2, rayflect.confort) :
c'est la même limite haute que l'on relève.
  RECOUPEMENT, ASHRAE 55-2023 (même transcription, fonction adaptive_ashrae) : les mêmes paliers relèvent la limite
haute du modèle adaptatif, sans toucher la limite basse ; le domaine du modèle va jusqu'à 2 m/s d'air.
  LA RE2020 COMPTE LES BRASSEURS D'AIR DANS SES DEGRÉS-HEURES (méthode Th-BCE 2020, §8.32) [S : AICVF, guide RE2020,
partie confort estival, fiche « Brasseurs d'air », 2024, p. 1 à 5, aicvf.org] : brasseurs fixés au plafond sous 3 m
de hauteur, 15 m² au plus par brasseur, vitesse conventionnelle tirée du débit brassé, marche à hystérésis sur la
température opérative, à 0, 60 % ou 100 % du débit. La relation entre la vitesse et le relèvement que la méthode
applique n'a PAS été lue : son texte officiel n'a pas pu être ouvert (le serveur du ministère refuse la lecture
automatique). Rayflect en reprend les 15 m² par appareil et la marche sur la température opérative, pas le reste.

LE DOMAINE, SANS EXTRAPOLATION :
  - rien sous 0,6 m/s : la source n'y donne aucun relèvement ; une vitesse plus basse est refusée ;
  - rien quand la température opérative de l'heure est sous 25 °C [S] ; le seuil d'inconfort, lui, ne descend jamais
    sous la consigne de froid (26 °C par défaut), le relèvement ne joue donc qu'aux heures chaudes ;
  - rien quand l'air de la pièce dépasse 35 °C [H : environ la température de la peau ; au-dessus, l'air en
    mouvement apporte de la chaleur au lieu d'en emporter] : la marche automatique s'y arrête, et l'heure garde le
    seuil sans relèvement ;
  - la nuit des logements, le seuil de la RE2020 est la consigne de froid, sans confort adaptatif : le relèvement s'y
    applique aussi [D : la Th-BCE déclare des brasseurs « de nuit », pour les chambres ; la norme écrit le
    relèvement pour la limite adaptative] ; c'est dit dans le compte rendu.

LA MARCHE, « automatique » : à chaque pas de temps, un programme d'EnergyPlus (EMS) met l'appareil en marche quand
la plage le permet (heures d'occupation de l'usage, et la plage et les mois donnés), que la température opérative
de la pièce au pas précédent atteint `temperature_de_marche_c` et que l'air de la pièce ne dépasse pas 35 °C. Ni
hystérésis, ni vitesse intermédiaire. LA MANŒUVRE PAR LES OCCUPANTS N'EST PAS JOUÉE : la fourchette des occupants
(rayflect.fourchette) s'appuie sur une part mesurée de ceux qui manœuvrent ; aucune n'est connue ici pour un
ventilateur, et la gestion manuelle conventionnelle de la Th-BCE (son tableau 259) n'a pas été lue. Le ventilateur
reste donc automatique aux 3 points de la fourchette, et c'est dit.

LA PART COUVERTE : le relèvement ne vaut que sous les ventilateurs. Les degrés-heures « avec l'air en mouvement »
d'une pièce sont la moyenne, pondérée par la part couverte, de ceux avec relèvement et de ceux sans [D] ; la part
retenue est bornée par 15 m² par appareil [S : AICVF, p. 2, d'après la Th-BCE] quand le nombre est donné.

LA CHALEUR ET L'ÉLECTRICITÉ : toute l'électricité du moteur finit en chaleur dans la pièce [D], moitié par
rayonnement [H, comme les appareils]. Puissance de la pièce = puissance_w × nombre × sa part du plancher équipé.
L'électricité de l'année = Σ heures × part de l'heure en marche × puissance. Avec une table [energie], elle entre
dans la dépense du scénario (rayflect.energie) au prix de l'électricité, et dans son CO2 (facteur de l'électricité
de refroidissement du DPE en France [H : il tourne aux heures chaudes, comme une climatisation]) : le délai de retour
et le prix maximal (rayflect.rentabilite) la comptent en moins.

CE QUI LIT QUOI :
  - le tableau comparatif, la fourchette des occupants, les propositions (rayflect.propositions), la trajectoire et le
    toit frais lisent `dh`, sans l'air en mouvement : le ventilateur n'y compte que par sa chaleur, un peu de chaud
    en plus. C'est voulu : `dh` reste celui de la température opérative ; le ventilateur n'est pas dans la palette
    des propositions, qui le jugeraient à tort sur `dh` ;
  - les degrés-heures avec l'air en mouvement se lisent à part, sous `air_en_mouvement`, pièce par pièce ;
  - le prix maximal ne compte que l'énergie : un ventilateur coûte son électricité et n'évite aucune dépense dans un
    bâtiment non climatisé ; son prix maximal est nul, même s'il rend l'été supportable.
SOUS CLIMATISATION, sans relever la consigne de froid, il n'évite aucun froid : la climatisation tient la même
température et retire en plus la chaleur du moteur. Rayflect ne relève aucune consigne de lui-même.

CE QUE LE MODÈLE NE COMPTE PAS : l'humidité (la RE2020 ne la compte pas non plus), la vitesse réelle au poste (elle
dépend de l'appareil, de sa hauteur et de la distance : elle se donne), le brassage de l'air entre les niveaux, le
bruit, l'effet sur le sommeil, une marche manuelle.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

from rayflect import extensions

NOM = "ventilateur_de_plafond"
MANOEUVRES = ("automatique",)
# [S] NF EN 16798-1:2019 par pythermalcomfort ; ASHRAE 55-2023 en recoupement : (vitesse minimale en m/s, relèvement en K)
PALIERS = ((1.2, 2.2), (0.9, 1.8), (0.6, 1.2))
VITESSE_MIN_M_S = 0.6                   # [S] aucun relèvement en dessous
VITESSE_MAX_M_S = 2.0                   # [S] le domaine du modèle adaptatif d'ASHRAE 55 (pythermalcomfort)
VITESSE_PAR_DEFAUT_M_S = 0.6            # [H] le premier palier : la vitesse au poste dépend de l'appareil
OPERATIVE_MIN_C = 25.0                  # [S] le relèvement vaut à partir de 25 °C de température opérative
AIR_MAX_C = 35.0                        # [H] environ la température de la peau
SURFACE_PAR_APPAREIL_M2 = 15.0          # [S] AICVF, d'après la Th-BCE 2020 §8.32 : 15 m² au plus par brasseur
PART_RADIATIVE = 0.5                    # [H] comme les appareils (rayflect.appareils)
CLE_DU_CONTEXTE = "ventilateurs_de_plafond"
PLAGE = "vplafond_plage"
MARCHE = "vplafond_marche"              # suffixe _1, _2... : la part de chaque pas en marche, écrite par l'EMS
SOURCE = ("NF EN 16798-1:2019, relèvement de la limite haute du confort adaptatif par la vitesse d'air (1,2 K dès "
          "0,6 m/s, 1,8 K dès 0,9, 2,2 K dès 1,2, si la température opérative atteint 25 °C), lue par sa transcription "
          "pythermalcomfort (CBE Berkeley) ; mêmes paliers dans ASHRAE 55-2023")


@dataclass(frozen=True)
class VentilateurDePlafond:
    puissance_w: float                              # [D] à donner : électrique, par appareil, à la vitesse réglée
    vitesse_d_air_m_s: float = VITESSE_PAR_DEFAUT_M_S
    nombre: Optional[int] = None                    # None : 1 par 15 m² couverts, arrondi au-dessus
    part_couverte: float = 1.0                      # [H] tout le plancher des pièces concernées
    temperature_de_marche_c: float = OPERATIVE_MIN_C  # [D] sous 25 °C, la source ne compte aucun effet
    heures: Optional[Tuple[int, int]] = None        # None : toutes les heures d'occupation
    mois: Optional[Tuple[int, int]] = None
    niveau: Optional[int] = None
    manoeuvre: str = "automatique"

    def __post_init__(self) -> None:
        def nombre_(v) -> bool:
            return not isinstance(v, bool) and isinstance(v, (int, float))

        if not nombre_(self.puissance_w) or not 0 < self.puissance_w <= 500:
            raise ValueError("puissance_w : la puissance électrique d'un appareil à la vitesse réglée, en W, de plus "
                             "de 0 à 500 ; elle se lit sur la fiche de l'appareil, Rayflect ne la suppose pas")
        if not nombre_(self.vitesse_d_air_m_s) or not VITESSE_MIN_M_S <= self.vitesse_d_air_m_s <= VITESSE_MAX_M_S:
            raise ValueError(f"vitesse_d_air_m_s : de {VITESSE_MIN_M_S:g} à {VITESSE_MAX_M_S:g} m/s au poste ; sous "
                             f"0,6 m/s, la source ne donne aucun effet, au-dessus de 2 m/s elle ne dit rien")
        if self.nombre is not None and (isinstance(self.nombre, bool) or not isinstance(self.nombre, int)
                                        or self.nombre < 1):
            raise ValueError("nombre : un entier, 1 au moins ; ou ne pas le donner (1 par 15 m² couverts)")
        if not nombre_(self.part_couverte) or not 0 < self.part_couverte <= 1:
            raise ValueError("part_couverte : la part du plancher sous un ventilateur, de plus de 0 à 1")
        if not nombre_(self.temperature_de_marche_c) or not 20 <= self.temperature_de_marche_c <= AIR_MAX_C:
            raise ValueError(f"temperature_de_marche_c : la température opérative de mise en marche, de 20 à "
                             f"{AIR_MAX_C:g} °C")
        if self.heures is not None:
            heures = tuple(self.heures)
            if len(heures) != 2 or any(isinstance(h, bool) or not isinstance(h, int) or not 0 <= h <= 24
                                       for h in heures) or heures[0] == heures[1]:
                raise ValueError("heures : 2 heures entières de 0 à 24, différentes, par exemple [8, 19] ou [22, 6]")
        if self.mois is not None:
            mois = tuple(self.mois)
            if len(mois) != 2 or any(isinstance(m, bool) or not isinstance(m, int) or not 1 <= m <= 12 for m in mois):
                raise ValueError("mois : 2 mois de 1 à 12, le premier et le dernier compris, par exemple [5, 9]")
        if self.niveau is not None and (isinstance(self.niveau, bool) or not isinstance(self.niveau, int)
                                        or self.niveau < 0):
            raise ValueError("niveau est le rang d'un niveau : 0 pour le plus bas")
        if self.manoeuvre != "automatique":
            raise ValueError("manoeuvre : seule « automatique » est jouée. Une marche par les occupants demanderait "
                             "une part mesurée de ceux qui l'allument, que Rayflect n'a pas")


def relevement_k(vitesse_m_s: float) -> float:
    """Le relèvement de la limite haute, en K, pour une vitesse d'air au poste ; 0 sous 0,6 m/s. Paliers [S]."""
    for vitesse, ecart in PALIERS:
        if vitesse_m_s >= vitesse:
            return ecart
    return 0.0


def nombre_et_part(pose: VentilateurDePlafond, surface_m2: float) -> Tuple[int, float]:
    """Le nombre d'appareils et la part du plancher retenue comme couverte : 15 m² au plus par appareil [S]."""
    couverte = pose.part_couverte * surface_m2
    nombre = pose.nombre if pose.nombre is not None else max(1, math.ceil(couverte / SURFACE_PAR_APPAREIL_M2 - 1e-9))
    part = min(pose.part_couverte, nombre * SURFACE_PAR_APPAREIL_M2 / surface_m2) if surface_m2 > 0 else 0.0
    return nombre, part


def _dans_les_mois(mois: int, bornes: Optional[Tuple[int, int]]) -> bool:
    if bornes is None:
        return True
    premier, dernier = bornes
    return premier <= mois <= dernier if premier <= dernier else (mois >= premier or mois <= dernier)


def plage(pose: VentilateurDePlafond, occupe: Sequence[bool], horloge=None) -> List[int]:
    """Les 8 760 heures (heure normale) où il peut tourner : occupées, dans la plage et les mois donnés, lus à
    l'horloge des occupants (rayflect.horloge)."""
    from rayflect import horloge as horloges

    horloge = horloge or horloges.Horloge()
    rendu = []
    for k in range(horloges.HEURES_DE_L_ANNEE):
        jour, heure = horloge.legale(k)
        dans = bool(occupe[k]) and _dans_les_mois(jour.month, pose.mois)
        if dans and pose.heures is not None:
            dans = horloges.jour_de_la_plage(jour, heure, tuple(pose.heures)) is not None
        rendu.append(1 if dans else 0)
    return rendu


def _texte_ems(pose: VentilateurDePlafond, zones: Sequence[str]) -> str:
    lignes = [f"\nEnergyManagementSystem:Sensor,\n  rfv_plage, {PLAGE}, Schedule Value;\n"]
    programme = []
    for n, zone in enumerate(zones, start=1):
        lignes += [f"\nEnergyManagementSystem:Sensor,\n  rfv_top_{n}, {zone}, Zone Operative Temperature;\n",
                   f"\nEnergyManagementSystem:Sensor,\n  rfv_air_{n}, {zone}, Zone Mean Air Temperature;\n",
                   f"\nSchedule:Constant,\n  {MARCHE}_{n}, {PLAGE}_fraction, 0;\n",
                   f"\nEnergyManagementSystem:Actuator,\n  rfv_marche_{n}, {MARCHE}_{n}, Schedule:Constant, "
                   f"Schedule Value;\n",
                   f"\nOutput:Variable,\n  {MARCHE}_{n}, Schedule Value, Hourly;\n"]
        programme += [f"  SET rfv_marche_{n} = 0,",
                      f"  IF (rfv_plage > 0.5) && (rfv_top_{n} >= {pose.temperature_de_marche_c:g}) && "
                      f"(rfv_air_{n} <= {AIR_MAX_C:g}),",
                      f"    SET rfv_marche_{n} = 1,",
                      "  ENDIF,"]
    programme[-1] = programme[-1][:-1] + ";"
    lignes.append("\nEnergyManagementSystem:Program,\n  rf_ventilateur_de_plafond,\n" + "\n".join(programme) + "\n")
    lignes.append("\nEnergyManagementSystem:ProgramCallingManager,\n  rf_ventilateur_de_plafond, "
                  "BeginTimestepBeforePredictor, rf_ventilateur_de_plafond;\n")
    return "".join(lignes)


def poser(modele, pose: VentilateurDePlafond, contexte: dict) -> str:
    """Le texte d'EnergyPlus : la plage, le programme de marche et la chaleur du moteur, pièce par pièce."""
    from rayflect import horloge as horloges

    deja = contexte.setdefault(CLE_DU_CONTEXTE, {})
    if contexte["scenario"] in deja:
        raise ValueError("un seul élément ventilateur_de_plafond par scénario")
    pieces = list(modele.rooms)
    if pose.niveau is not None:
        etiquettes = getattr(contexte.get("rendu"), "etiquettes", {})
        pieces = [p for p in pieces if etiquettes.get(p.identifier, (None,))[0] == pose.niveau]
        if not pieces:
            rangs = sorted({e[0] for e in etiquettes.values()})
            raise ValueError(f"ventilateur de plafond : aucun niveau de rang {pose.niveau}. Rangs du bâtiment : {rangs}")
    surface = sum(p.floor_area for p in pieces)
    if surface <= 0:
        raise ValueError("ventilateur de plafond : aucune pièce pour le recevoir")
    nombre, part = nombre_et_part(pose, surface)
    occupe = contexte.get("occupe")
    if occupe is None:
        raise ValueError("ventilateur de plafond : les heures d'occupation de l'étude manquent au contexte")
    horloge = contexte.get("horloge")
    heures = plage(pose, occupe, horloge)
    watts = {p.identifier.upper(): pose.puissance_w * nombre * p.floor_area / surface for p in pieces}
    deja[contexte["scenario"]] = {"zones": [p.identifier.upper() for p in pieces], "watts": watts, "nombre": nombre,
                                  "part": part, "pose": pose, "surface_m2": surface}
    ou = "tout le bâtiment" if pose.niveau is None else f"le niveau de rang {pose.niveau}"
    origine_du_nombre = "donné" if pose.nombre is not None else "1 par 15 m² couverts [S]"
    contexte.setdefault("a_dire", []).append(
        f"ventilateur de plafond sur {ou} : {nombre} appareils ({origine_du_nombre}) de {pose.puissance_w:g} W [D], "
        f"{100 * part:.0f} % du plancher couvert, air à {pose.vitesse_d_air_m_s:g} m/s au poste "
        f"{'[H]' if pose.vitesse_d_air_m_s == VITESSE_PAR_DEFAUT_M_S else '[D]'} ; "
        f"en marche automatique dès {pose.temperature_de_marche_c:g} °C de température opérative, sur {sum(heures)} "
        f"heures possibles ; il ne refroidit pas l'air, sa chaleur est comptée dans la pièce")
    base = PLAGE
    texte = [horloges.planning_des_occupants(heures, contexte["dossier"], base, f"{base}_fraction", "plage", horloge,
                                             fichier=base)]
    zones = [p.identifier for p in pieces]
    texte.append(_texte_ems(pose, zones))
    for n, piece in enumerate(pieces, start=1):
        texte.append(f"\nOtherEquipment,\n  vplafond_{n}, None, {piece.identifier}, {MARCHE}_{n}, EquipmentLevel, "
                     f"{watts[piece.identifier.upper()]:.4f}, , , 0, {PART_RADIATIVE}, 0;\n")
    return "".join(texte)


def lire_la_marche(resultats, pose_du_scenario: dict) -> Dict[str, List[float]]:
    """Par zone (nom en capitales), la part de chaque heure de l'année en marche, lue dans les sorties."""
    series = resultats.data_collections_by_output_name("Schedule Value")
    rendu: Dict[str, List[float]] = {}
    for n, zone in enumerate(pose_du_scenario["zones"], start=1):
        nom = f"{MARCHE}_{n}".upper()
        trouvees = [s for s in series if nom in " ".join(str(v) for v in s.header.metadata.values()).upper().split()]
        if not trouvees:
            raise ValueError(f"ventilateur de plafond : la marche de la zone {zone} ({nom}) manque aux sorties")
        rendu[zone] = [min(1.0, max(0.0, float(v))) for v in trouvees[0].values]
    return rendu


def electricite_horaire(marche: Dict[str, List[float]], watts: Dict[str, float]) -> List[float]:
    """L'électricité de chaque heure, en kWh, toutes pièces ensemble."""
    longueur = len(next(iter(marche.values()))) if marche else 0
    serie = [0.0] * longueur
    for zone, parts in marche.items():
        for k, f in enumerate(parts):
            serie[k] += f * watts[zone] / 1000.0
    return serie


def seuils_releves(seuils: Sequence[Optional[float]], marche: Sequence[float], operative: Sequence[float],
                   air: Sequence[float], vitesse_m_s: float) -> List[Optional[float]]:
    """Le seuil d'inconfort de chaque heure avec l'air en mouvement : relevé de relèvement_k × la part de l'heure en
    marche, seulement si la température opérative atteint 25 °C et que l'air ne dépasse pas 35 °C [S, H]."""
    ecart = relevement_k(vitesse_m_s)
    rendu: List[Optional[float]] = []
    for s, f, t_op, t_air in zip(seuils, marche, operative, air):
        if s is None or f <= 0 or t_op < OPERATIVE_MIN_C or t_air > AIR_MAX_C:
            rendu.append(s)
        else:
            rendu.append(s + ecart * f)
    return rendu


def melanger(avec: Dict[str, Optional[int]], sans: Dict[str, Optional[int]], part: float) -> Dict[str, Optional[int]]:
    """La pièce entière : part couverte × avec l'air en mouvement + le reste × sans [D]."""
    return {cle: (None if sans[cle] is None else round(part * avec[cle] + (1 - part) * sans[cle])) for cle in sans}


def dire(pose_du_scenario: dict, kwh: float, heures_de_marche: int, climatisation: bool, habitation: bool) -> List[str]:
    """Ce que le compte rendu dit du ventilateur d'un scénario."""
    pose = pose_du_scenario["pose"]
    ecart = relevement_k(pose.vitesse_d_air_m_s)
    lignes = ["il ne refroidit pas l'air : la température des pièces rendue est celle d'EnergyPlus, chaleur du moteur "
              "comprise ; seuls les degrés-heures « avec l'air en mouvement » comptent l'effet ressenti",
              f"{pose_du_scenario['nombre']} appareils de {pose.puissance_w:g} W, {heures_de_marche} heures de marche "
              f"(pièce qui tourne le plus), {kwh:.0f} kWh d'électricité dans l'année, toute rendue en chaleur aux pièces",
              f"air à {pose.vitesse_d_air_m_s:g} m/s au poste"
              + (" [H : le premier palier de la source ; la donner d'après l'appareil et sa pose]"
                 if pose.vitesse_d_air_m_s == VITESSE_PAR_DEFAUT_M_S else " [D]")
              + f" : seuil d'inconfort relevé de {ecart:g} K aux heures où il tourne, si la température opérative "
                f"atteint {OPERATIVE_MIN_C:g} °C et l'air ne dépasse pas {AIR_MAX_C:g} °C [S : {SOURCE}]",
              f"part du plancher couverte {100 * pose_du_scenario['part']:.0f} % : les degrés-heures de la pièce "
              f"mêlent, à cette part, ceux avec et sans l'air en mouvement [D]",
              "marche automatique sur la température opérative de la pièce, sans hystérésis ; la manœuvre par les "
              "occupants n'est pas jouée : il reste automatique aux 3 points de la fourchette des occupants",
              "le tableau comparatif, la fourchette, les propositions et le prix maximal lisent les degrés-heures sans "
              "l'air en mouvement (`dh`) et l'énergie : le ventilateur n'y compte que par sa chaleur et son électricité"]
    if habitation:
        lignes.append("la nuit des logements, le seuil (la consigne de froid) est relevé aussi [D : la Th-BCE déclare "
                      "des brasseurs de nuit ; la norme écrit le relèvement pour la limite adaptative]")
    if climatisation:
        lignes.append("étude climatisée : sans relever la consigne de froid, il n'évite aucun froid ; la climatisation "
                      "retire en plus la chaleur de son moteur. Rayflect ne relève aucune consigne de lui-même")
    lignes.append("non compté : l'humidité, la vitesse réelle au poste, le bruit, le sommeil, une marche manuelle")
    return lignes


def resumer(pose_du_scenario: dict, marche: Dict[str, List[float]], climatisation: bool,
            habitation: bool) -> Dict[str, Any]:
    """Le résumé d'un scénario pour `resultats.json`, sans les euros (ajoutés par l'étude avec [energie])."""
    pose = pose_du_scenario["pose"]
    kwh = sum(electricite_horaire(marche, pose_du_scenario["watts"]))
    heures = max((round(sum(v)) for v in marche.values()), default=0)
    return {"nombre": pose_du_scenario["nombre"], "puissance_w": pose.puissance_w,
            "vitesse_d_air_m_s": pose.vitesse_d_air_m_s, "relevement_k": relevement_k(pose.vitesse_d_air_m_s),
            "part_couverte": round(pose_du_scenario["part"], 3),
            "temperature_de_marche_c": pose.temperature_de_marche_c, "heures_de_marche": heures,
            "electricite_kwh": round(kwh), "dits": dire(pose_du_scenario, kwh, heures, climatisation, habitation)}


def declarer() -> None:
    extensions.enregistrer(NOM, VentilateurDePlafond, poser)


declarer()

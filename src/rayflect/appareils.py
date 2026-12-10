"""Un appareil qui chauffe les locaux à heures fixes : un four, des machines, un serveur, décrit en quelques clés.

C'est un `apport_horaire` (rayflect.apports) sans fichier de 8 760 heures : la puissance, les heures, les jours, et
au besoin les mois. Plusieurs appareils se posent dans un même scénario, avec ou sans apport horaire.

    [[scenario.element]]
    type = "appareil"
    nom = "four"                    # pour le compte rendu
    puissance_w = 2500              # la chaleur cédée aux locaux quand il marche, en watts : à donner, pas de défaut
    heures = [19, 20]               # de 19 h à 20 h, à l'heure des occupants ; [22, 6] passe minuit
    jours = "tous"                  # tous (le défaut), ouvres (du lundi au vendredi) ou week_end
    mois = [6, 8]                   # facultatif : de juin à août compris ; [11, 2] passe le nouvel an
    niveau = 1                      # facultatif : le rang du niveau qui le reçoit ; sinon tout le bâtiment
    part_radiative = 0.5            # la part cédée par rayonnement aux parois ; le reste va à l'air
    electrique = true               # facultatif : compté dans la consommation électrique (rayflect.autoconsommation)

LA PUISSANCE est celle que l'appareil cède aux locaux pendant ses heures de marche, pas sa puissance de plaque : un
four de 2,5 kW à mi-régime n'en cède pas 2,5. Rayflect ne la devine pas : elle se donne, et le compte rendu dit les
kWh apportés dans l'année.

L'HEURE est celle des occupants (rayflect.horloge) : l'heure légale, heure d'été comprise, quand l'étude la suit (le
défaut) ; l'heure normale de la météo si l'étude règle `heure_des_horaires = "normale"`. Un four s'allume à 19 h à la
montre, pas au soleil. Une plage qui passe minuit appartient au jour où elle commence : `jours = "ouvres"` avec
[22, 2] allume la machine le vendredi soir jusqu'au samedi à 2 h, pas le dimanche soir.

LES JOURS OUVRÉS sont du lundi au vendredi, moins les jours fériés que l'étude ferme : ceux de la France, pour un usage
aux jours ouvrés (bureau, enseignement, local d'activité). Pour le logement, l'étude n'en ferme aucun : tous les
lundis à vendredis comptent.

L'apport est réparti entre les pièces concernées au prorata de leur surface de plancher, comme `apport_horaire`, et
ne dépend pas de la température de la pièce (voir rayflect.apports, « ce que cela suppose »).

AU JOUR DE BASE du chauffage (rayflect.puissance), le planning est lu à la date de ce jour, le 21 janvier, comme
celui d'un apport horaire.

ÉLECTRIQUE : un appareil déclaré électrique compte aussi dans la consommation électrique du bâtiment, celle que le
photovoltaïque couvre (rayflect.autoconsommation) : sa puissance à ses heures de marche [H : toute l'électricité d'un
appareil finit en chaleur dans les locaux ; un four sous une hotte en rejette une part dehors]. Sans cette clé, il
n'est pas compté : un four à gaz chauffe aussi les locaux.

Chaque valeur porte son origine : [S] lue dans une source, [D] donnée ou déduite, [H] hypothèse.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import List, Optional, Tuple

from rayflect import extensions

NOM = "appareil"
JOURS = ("tous", "ouvres", "week_end")


@dataclass(frozen=True)
class Appareil:
    puissance_w: float                          # [D] à donner : la chaleur cédée aux locaux quand il marche
    heures: Tuple[int, int]                     # [D] à donner : de quelle heure à quelle heure, à l'heure des occupants
    jours: str = "tous"                         # [H] tous les jours, faute d'en dire plus
    mois: Optional[Tuple[int, int]] = None      # None : toute l'année
    niveau: Optional[int] = None                # None : tout le bâtiment
    part_radiative: float = 0.5                 # [H] moitié par rayonnement, moitié à l'air, comme apport_horaire
    nom: str = "appareil"
    electrique: bool = False                    # [D] à donner : compté dans la consommation électrique

    def __post_init__(self) -> None:
        if not isinstance(self.electrique, bool):
            raise ValueError("electrique : vrai ou faux")
        if isinstance(self.puissance_w, bool) or not isinstance(self.puissance_w, (int, float)) or self.puissance_w <= 0:
            raise ValueError("puissance_w : la chaleur cédée aux locaux quand il marche, en watts, au-dessus de 0")
        heures = tuple(self.heures)
        if len(heures) != 2 or any(isinstance(h, bool) or not isinstance(h, int) or not 0 <= h <= 24
                                   for h in heures) or heures[0] == heures[1]:
            raise ValueError("heures : 2 heures entières de 0 à 24, différentes, par exemple [19, 20] ou [22, 6]")
        if self.jours not in JOURS:
            raise ValueError(f"jours : « {self.jours} » n'est pas dans {', '.join(JOURS)}")
        if self.mois is not None:
            mois = tuple(self.mois)
            if len(mois) != 2 or any(isinstance(m, bool) or not isinstance(m, int) or not 1 <= m <= 12 for m in mois):
                raise ValueError("mois : 2 mois de 1 à 12, le premier et le dernier compris, par exemple [6, 8]")
        if isinstance(self.part_radiative, bool) or not 0.0 <= self.part_radiative <= 1.0:
            raise ValueError("part_radiative va de 0 à 1")
        if self.niveau is not None and (isinstance(self.niveau, bool) or not isinstance(self.niveau, int)
                                        or self.niveau < 0):
            raise ValueError("niveau est le rang d'un niveau : 0 pour le plus bas")
        if not str(self.nom).strip():
            raise ValueError("nom : un mot pour le compte rendu, par exemple « four »")


def _dans_les_mois(jour: date, mois: Optional[Tuple[int, int]]) -> bool:
    if mois is None:
        return True
    premier, dernier = mois
    return premier <= jour.month <= dernier if premier <= dernier else (jour.month >= premier or jour.month <= dernier)


def marche(appareil: Appareil, horloge=None) -> List[int]:
    """Les 8 760 heures, en heure normale (l'ordre de la météo et des sorties), à 1 quand l'appareil marche.

    Les heures, les jours et les mois se lisent à l'horloge des occupants (rayflect.horloge)."""
    from rayflect import horloge as horloges

    horloge = horloge or horloges.Horloge()
    feries = set(horloge.feries)
    rendu = []
    for k in range(horloges.HEURES_DE_L_ANNEE):
        jour, heure = horloge.legale(k)
        debut = horloges.jour_de_la_plage(jour, heure, tuple(appareil.heures))     # la règle des ouvrants
        en_marche = debut is not None and _dans_les_mois(debut, appareil.mois) and (
            appareil.jours == "tous"
            or (appareil.jours == "ouvres" and debut.weekday() < 5 and debut not in feries)
            or (appareil.jours == "week_end" and debut.weekday() >= 5))
        rendu.append(1 if en_marche else 0)
    return rendu


def kwh_par_an(appareil: Appareil, horloge=None) -> float:
    """L'énergie que l'appareil cède aux locaux dans l'année, en kWh."""
    return sum(marche(appareil, horloge)) * appareil.puissance_w / 1000.0


def _quand(appareil: Appareil) -> str:
    jours = {"tous": "tous les jours", "ouvres": "les jours ouvrés", "week_end": "le week-end"}[appareil.jours]
    texte = f"de {appareil.heures[0]} h à {appareil.heures[1]} h, {jours}"
    if appareil.mois is not None:
        texte += f", du mois {appareil.mois[0]} au mois {appareil.mois[1]}"
    return texte


def poser(modele, appareil: Appareil, contexte: dict) -> str:
    """Le texte d'EnergyPlus qui apporte la chaleur de l'appareil aux pièces. Écrit son planning dans le dossier."""
    pieces = list(modele.rooms)
    if appareil.niveau is not None:
        etiquettes = getattr(contexte.get("rendu"), "etiquettes", {})
        pieces = [p for p in pieces if etiquettes.get(p.identifier, (None,))[0] == appareil.niveau]
        if not pieces:
            rangs = sorted({e[0] for e in etiquettes.values()})
            raise ValueError(f"appareil « {appareil.nom} » : aucun niveau de rang {appareil.niveau}. "
                             f"Rangs du bâtiment : {rangs}")
    surface = sum(p.floor_area for p in pieces)
    if surface <= 0:
        raise ValueError(f"appareil « {appareil.nom} » : aucune pièce pour le recevoir")
    horloge = contexte.get("horloge")
    heures = marche(appareil, horloge)
    numero = contexte["n_appareils"] = contexte.get("n_appareils", 0) + 1
    ou = "tout le bâtiment" if appareil.niveau is None else f"le niveau de rang {appareil.niveau}"
    contexte.setdefault("a_dire", []).append(
        f"appareil « {appareil.nom} » de {appareil.puissance_w:g} W [D], sur {ou}, {_quand(appareil)} à l'heure des "
        f"occupants : {sum(heures)} heures de marche, {sum(heures) * appareil.puissance_w / 1000.0:.0f} kWh apportés "
        f"dans l'année ; {100 * appareil.part_radiative:.0f} % par rayonnement")
    # Le planning s'écrit comme celui des ouvrants assidus (rayflect.horloge.planning_des_occupants) : à l'heure normale,
    # compensé pour l'heure d'été, nommé sans son chemin.
    from rayflect import horloge as horloges

    base = f"appareil_{numero}"
    texte = [horloges.planning_des_occupants(heures, contexte["dossier"], f"{base}_marche", f"{base}_fraction", "marche",
                                             horloge, fichier=base)]
    for piece in pieces:
        watts = appareil.puissance_w * piece.floor_area / surface
        texte.append(f"\nOtherEquipment,\n  {base}_{piece.identifier}, None, {piece.identifier}, {base}_marche, "
                     f"EquipmentLevel, {watts:.4f}, , , 0, {appareil.part_radiative}, 0;\n")
    return "".join(texte)


def declarer() -> None:
    extensions.enregistrer(NOM, Appareil, poser)


declarer()

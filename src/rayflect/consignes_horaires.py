"""Une consigne de chauffage donnée heure par heure, lue dans un fichier.

Pour rejouer un bâtiment dont la température a été mesurée : la consigne de chaque heure est la température
relevée, et le calcul rend le chauffage qu'il aurait fallu pour la tenir (le besoin prédit). Ou pour une
consigne que l'usage ne sait pas dire (une remise en température, un chantier, un essai).

    [[scenario.element]]
    type = "consigne_horaire"
    fichier = "consigne.csv"        # chemin relatif au fichier d'étude ; une ligne d'en-tête, puis 8 760 lignes
    colonne = "rdc_c"               # le nom de la colonne à lire, en °C
    niveau = 0                      # facultatif : le rang du niveau qui la prend ; sinon toutes les pièces chauffées

Le fichier se lit comme celui d'un `apport_horaire` (rayflect.apports : en-tête, 8 760 lignes, HEURE NORMALE, la
ligne k étant l'heure qui finit à k heures). Plusieurs éléments se posent dans un scénario, un par niveau ; 2 sur
les mêmes pièces sont refusés.

CE QUI CHANGE : la consigne de chauffage des pièces visées, et elle seule. Elle remplace celle de l'usage, ses
réduits et ses vacances (`chauffage_c`, `chauffage_reduit_c`, rayflect.hypotheses), à toute heure de l'année et au
jour de base, où EnergyPlus lit la ligne de cette date (le 21 janvier, rayflect.puissance). La consigne de froid,
l'air neuf, les apports et les pièces non chauffées restent ceux de l'étude. La série est lue à l'heure normale,
sans décalage d'été, quelle que soit `heure_des_horaires` : c'est l'heure d'une mesure.

PRÉDIRE LA TEMPÉRATURE plutôt que le besoin : la puissance de chauffage mesurée se donne par un `apport_horaire` du
niveau (`niveau`, `part_radiative` : 0,3 pour des convecteurs qui rayonnent 30 %), et la consigne se met hors de
portée par ce même élément, une colonne à 5 °C par exemple ; le chauffage rendu doit alors valoir 0, ce qui se
vérifie dans le compte rendu.

Ce type passe par le point d'extension du dépôt (rayflect.extensions), comme `apport_horaire`.
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

from rayflect import apports, extensions

NOM = "consigne_horaire"
BORNES_C = (0.0, 40.0)          # celles de chauffage_c dans [usage_regle] (rayflect.hypotheses.usage_regle)


@dataclass(frozen=True)
class ConsigneHoraire:
    fichier: str
    colonne: str
    niveau: Optional[int] = None

    def __post_init__(self) -> None:
        if not self.fichier or not self.colonne:
            raise ValueError("donner fichier et colonne")
        if self.niveau is not None and (isinstance(self.niveau, bool) or not isinstance(self.niveau, int)
                                        or self.niveau < 0):
            raise ValueError("niveau est le rang d'un niveau : 0 pour le plus bas")


def lire(consigne: ConsigneHoraire) -> List[float]:
    """Les 8 760 consignes, en °C. Lève ValueError en disant ce qui ne va pas."""
    valeurs = apports.lire_la_colonne(consigne.fichier, consigne.colonne)
    bas, haut = BORNES_C
    for k, v in enumerate(valeurs):
        if not bas <= v <= haut:
            raise ValueError(f"{Path(consigne.fichier).name}, heure {k + 1} : {v:g} °C n'est pas une consigne de "
                             f"chauffage, de {bas:g} à {haut:g} °C")
    return valeurs


def nom_du_planning(numero: int) -> str:
    return f"{NOM}_{numero}"


def poser(modele, consigne: ConsigneHoraire, contexte: dict) -> str:
    """Donne aux pièces chauffées visées une consigne de chauffage horaire, et écrit son fichier dans le dossier du
    scénario. Le planning qu'écrit Honeybee est remplacé par `retoucher`."""
    from honeybee_energy.load.setpoint import Setpoint
    from honeybee_energy.schedule.fixedinterval import ScheduleFixedInterval
    import honeybee_energy.lib.scheduletypelimits as limites

    valeurs = lire(consigne)
    pieces = [p for p in modele.rooms
              if p.properties.energy.setpoint is not None and p.properties.energy.hvac is not None]
    if consigne.niveau is not None:
        etiquettes = getattr(contexte.get("rendu"), "etiquettes", {})
        rangs = sorted({e[0] for e in etiquettes.values()})
        pieces = [p for p in pieces if etiquettes.get(p.identifier, (None,))[0] == consigne.niveau]
        if consigne.niveau not in rangs:
            raise ValueError(f"consigne horaire : aucun niveau de rang {consigne.niveau}. Rangs du bâtiment : {rangs}")
    if not pieces:
        raise ValueError("consigne horaire : aucune pièce chauffée pour la prendre")
    # Le contexte sert à tous les scénarios de l'étude : ce qui est posé se range sous le nom du scénario.
    du_scenario = contexte.setdefault("consignes_horaires", {}).setdefault(contexte.get("scenario"),
                                                                          {"pieces": set(), "noms": []})
    doubles = sorted(p.identifier for p in pieces if p.identifier in du_scenario["pieces"])
    if doubles:
        raise ValueError(f"consigne horaire : {', '.join(doubles)} en reçoit déjà une ; une seule par pièce")
    du_scenario["pieces"].update(p.identifier for p in pieces)
    nom = nom_du_planning(len(du_scenario["noms"]) + 1)
    du_scenario["noms"].append(nom)
    planning = ScheduleFixedInterval(nom, valeurs, limites.temperature)
    remplacees = set()
    for piece in pieces:
        energie = piece.properties.energy
        froid = energie.setpoint.cooling_schedule
        de_froid = froid.values() if callable(froid.values) else froid.values     # ruleset ou série
        plus_froid = min(de_froid)
        if max(valeurs) >= plus_froid:
            raise ValueError(f"consigne horaire : {max(valeurs):g} °C atteint la consigne de froid de "
                             f"{piece.identifier} ({plus_froid:g} °C) ; le chauffage et le froid se croiseraient")
        remplacees.add(f"{energie.setpoint.heating_schedule.identifier}")
        energie.setpoint = Setpoint(f"consignes_{nom}", planning, froid)
    dossier = Path(contexte["dossier"])
    dossier.mkdir(parents=True, exist_ok=True)
    with open(dossier / f"{nom}.csv", "w", newline="", encoding="utf-8") as flux:
        ecrit = csv.writer(flux)
        ecrit.writerow(["consigne_c"])
        ecrit.writerows([round(v, 3)] for v in valeurs)

    def fr(v: float) -> str:
        return f"{v:.1f}".replace(".", ",")

    ou = "toutes les pièces chauffées" if consigne.niveau is None else f"le niveau de rang {consigne.niveau}"
    contexte.setdefault("a_dire", []).append(
        f"consigne de chauffage horaire « {consigne.colonne} » de {Path(consigne.fichier).name}, sur {ou} "
        f"({len(pieces)} pièce{'s' if len(pieces) > 1 else ''}) : de {fr(min(valeurs))} à {fr(max(valeurs))} °C, "
        f"{fr(sum(valeurs) / len(valeurs))} °C en moyenne ; elle remplace la consigne de l'usage et ses réduits "
        f"(planning « {', '.join(sorted(remplacees))} »), lue à l'heure normale")
    return ""


def retoucher(texte: str, consigne: ConsigneHoraire, contexte: dict) -> str:
    """Remplace le Schedule:File que Honeybee écrit pour chaque consigne horaire (le chemin entier et l'heure d'été à
    son défaut) par celui de Rayflect : le nom du fichier seul, « No » à « Adjust Schedule for Daylight Savings »."""
    for nom in contexte.get("consignes_horaires", {}).get(contexte.get("scenario"), {}).get("noms", []):
        objet = f"Schedule:File,\n  {nom}, Temperature, {nom}.csv, 1, 1, 8760, Comma, No, 60, No;"
        if objet in texte:
            continue                    # déjà remplacé : la retouche passe une fois par élément du scénario
        texte, n = re.subn(r"Schedule:File,\s*" + re.escape(nom) + r"\s*,[^;]*;[^\n]*", lambda _m: objet, texte)
        if n != 1:
            raise ValueError(f"le planning {nom} écrit par Honeybee n'a pas été trouvé ({n} trouvé(s))")
    return texte


def declarer() -> None:
    extensions.enregistrer(NOM, ConsigneHoraire, poser, retoucher)


declarer()

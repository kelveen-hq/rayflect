"""L'émetteur de chauffage : la part de sa chaleur qu'il rayonne vers les parois.

LE CHAUFFAGE D'UNE ÉTUDE EST UN SYSTÈME IDÉAL, qui souffle de l'air chaud : toute sa chaleur entre par l'air, et
l'air ne la cède aux parois que par une convection intérieure faible (1 à 2 W/m².K). Les faces intérieures
restent alors plus froides que l'air. Un radiateur, un plancher chauffant, un panneau rayonnant cèdent une part
de leur chaleur en rayonnement : elle arrive directement sur les parois, qui sont plus chaudes et perdent plus.
À consigne d'air égale, le besoin de chauffage monte.

LE MONTAGE. Quand la part rayonnante n'est pas nulle, chaque pièce chauffée reçoit, en plus du système idéal, un
radiateur électrique rayonnant et convectif d'EnergyPlus (ZoneHVAC:Baseboard:RadiantConvective:Electric) :
  - il est piloté par le même thermostat que le système idéal, et passe le premier en chauffage : il tente de
    fournir toute la chaleur que la pièce demande [S : EnergyPlus 25.2, Engineering Reference §15.4.4.3] ;
  - sa part rayonnante va aux parois de la pièce, au prorata de leurs aires, baies comprises [H : sans savoir où
    l'émetteur est posé] ; aucune part ne va aux occupants, qu'EnergyPlus compterait comme de la convection
    [S : Input Output Reference, ZoneHVAC:Baseboard:RadiantConvective:Electric, champ « Fraction of Radiant
    Energy Incident on People »] : la part rayonnante dite est celle qui arrive aux parois ;
  - sa puissance est mise hors d'atteinte (PUISSANCE_W_M2) : c'est un émetteur idéal qui rayonne, pas un
    appareil dimensionné. Il n'y a rien à dimensionner, ni jour de dimensionnement à jouer ;
  - le système idéal reste, en second : il reprend en chauffage ce que le rayonnement, parti dans les parois, n'a
    pas encore rendu à l'air, et il fait tout le froid. Le besoin de chauffage est la somme des 2.
À une part nulle, rien n'est écrit : le fichier est celui d'avant, et les chiffres aussi.

Le système idéal est écrit par Honeybee en objet modèle (HVACTemplate:Zone:IdealLoadsAirSystem), qu'EnergyPlus
développe lui-même et qui ne laisse pas ajouter d'équipement. Pour les pièces qui reçoivent un radiateur, il est
écrit ici en objets développés, à l'identique de ce qu'écrit ExpandObjects (mêmes noms, mêmes valeurs) ; le
thermostat garde le sien, et la consigne ressentie de rayflect.puissance s'y rattache toujours par son nom.

LES ÉMETTEURS ET LEUR PART RAYONNANTE [S : aide d'IES VE 2018, « Table 13 Heat Emitter Radiant Fraction »,
https://help.iesve.com/ve2018/table_13_heat_emitter_radiant_fraction.htm, lue le 29/11/2026 ; niveau guide, sans
source primaire citée par la page ; elle prévient qu'un émetteur masqué par un meuble, ou un plancher chauffant
sous un tapis, se comporte plutôt en convecteur]. Les normes EN 15316-2 et ISO 52016-1 n'ont pas été lues.
L'émetteur type de chaque usage est un jugement, sans statistique du parc [H].
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, Iterator, List, Optional, Sequence, Tuple

# nom : (part rayonnante, ce que c'est, d'où vient la part)
_IES = "[S] IES VE, table 13"
EMETTEURS: Dict[str, Tuple[float, str, str]] = {
    "soufflage": (0.0, "air chaud soufflé : ventilo-convecteurs, aérothermes, roof-top, centrale de traitement d'air",
                  f"{_IES} : « forced warm air heaters », 0"),
    "convecteurs_electriques": (0.1, "convecteurs", f"{_IES} : « natural convectors and convector radiators », 0,1"),
    "radiateurs_a_eau": (0.3, "radiateurs à eau à panneaux doubles ou triples",
                         f"{_IES} : « double and triple panel radiators and double column radiators », 0,3"),
    "plancher_chauffant": (0.5, "plancher chauffant, ou radiateurs à une colonne",
                           f"{_IES} : « single column radiators, floor warming systems », 0,5"),
    "panneaux_rayonnants": (0.67, "panneaux rayonnants muraux ou en plafond",
                            f"{_IES} : « vertical and ceiling panel heaters », 0,67"),
    "tubes_radiants": (0.9, "tubes radiants, émetteurs à haute température",
                       f"{_IES} : « high temperature radiant systems », 0,9"),
}

# L'ÉMETTEUR TYPE DE CHAQUE USAGE de rayflect.hypotheses.USAGES, climatisé ou non [H : choix validé par le
# propriétaire du dépôt le 29/11/2026, sans statistique du parc]. Un bureau climatisé est chauffé par ses
# ventilo-convecteurs ou son soufflage ; un bureau qui ne l'est pas, par des radiateurs à eau (variante courante :
# des convecteurs électriques). L'enseignement et le logement collectif, par des radiateurs à eau (logement,
# variante : des convecteurs électriques), qu'ils soient climatisés ou non. La santé aussi, par des radiateurs à eau,
# climatisée ou non. Un local d'activité qui n'est pas climatisé, par des aérothermes (variante : des tubes
# radiants, emetteur = "tubes_radiants") ; climatisé, par un roof-top : de l'air soufflé dans les 2 cas.
EMETTEUR_TYPE = {
    ("bureau", False): "radiateurs_a_eau", ("bureau", True): "soufflage",
    ("enseignement", False): "radiateurs_a_eau", ("enseignement", True): "radiateurs_a_eau",
    ("logement", False): "radiateurs_a_eau", ("logement", True): "radiateurs_a_eau",
    ("sante", False): "radiateurs_a_eau", ("sante", True): "radiateurs_a_eau",
    ("activite", False): "soufflage", ("activite", True): "soufflage",
    # Les 3 usages du 10/12/2026, par analogie [H, validés le 10/12/2026] : l'hôtel
    # comme le logement et la santé, par des radiateurs à eau ; le commerce comme le bureau, radiateurs à eau sans
    # climatisation, air soufflé avec ; l'industrie en 3 × 8 h comme le local d'activité, de l'air soufflé.
    ("hebergement", False): "radiateurs_a_eau", ("hebergement", True): "radiateurs_a_eau",
    ("commerce", False): "radiateurs_a_eau", ("commerce", True): "soufflage",
    ("industrie_3x8", False): "soufflage", ("industrie_3x8", True): "soufflage",
}
# Un usage absent de la table garde le soufflage : rien ne change pour lui, et le compte rendu le dit.
EMETTEUR_SANS_TYPE = "soufflage"
# LA CONSTANTE QUI DÉCIDE : à False, aucune étude n'a d'émetteur rayonnant par défaut (le comportement d'avant le
# 29/11/2026) ; seule une étude qui le demande (emetteur, part_rayonnante) en a un.
EMETTEUR_TYPE_PAR_DEFAUT = True

PUISSANCE_W_M2 = 1000.0         # [H] hors d'atteinte : 16 fois les 62 W/m² des bureaux de 1975 à 1988 du guide
                                # au jour de base (docs/INSTALLATION.md)
RENDEMENT = 1.0                 # la chaleur émise : le rendement de la machine se compte dans rayflect.energie
NOM = "{zone} Emetteur rayonnant"   # commence par le nom de la zone, comme le système idéal (voir rayflect.bilan)
# La chaleur émise, convection et rayonnement ensemble : à rendement 1, l'électricité du radiateur. « Baseboard
# Total Heating Energy » ne convient pas : c'est ce que l'air reçoit, sans la part restée dans les parois.
SORTIE = "Baseboard Electricity Energy"
PLANNING_DE_COMMANDE = "rayflect_double_consigne"
# LE POIDS DE L'ÉMETTEUR, mesuré le 29/11/2026 sur 3 bâtiments de 30 × 12 m sur 2 niveaux à Bordeaux (bureaux de
# 1975 à 1988, logement de 1975 à 1988, bureaux de 2021 et après), consigne sur l'air : face au soufflage, une part
# de 0,3 ajoute 6,6 à 6,9 % au chauffage, une part de 0,5 de 9,9 à 10,5 % ; avec un réduit de nuit à 16 °C, 7,7 %
# à 0,3 ; avec la consigne ressentie, 2,5 % seulement, le thermostat sentant déjà les parois [D]. En kWh, l'écart
# suit le besoin : 1 314 kWh sur les bureaux anciens, 164 sur les récents. Sous les 15 % qui font citer une
# hypothèse lourde (rayflect.hypotheses.POIDS_DES_HYPOTHESES) : il est dit ici, à côté de l'émetteur retenu.
POIDS = ("à consigne d'air égale, une part rayonnante de 0,3 ajoute environ 7 % au chauffage d'un soufflage, une part "
         "de 0,5 environ 10 % [D : rayflect.emetteur, 3 bâtiments à Bordeaux] ; à donner par emetteur ou "
         "part_rayonnante")


@dataclass(frozen=True)
class Emetteur:
    """L'émetteur retenu : son nom, sa part rayonnante, et d'où ils viennent."""
    nom: str
    part_rayonnante: float
    origine: str

    @property
    def rayonne(self) -> bool:
        return self.part_rayonnante > 0.0

    def en_clair(self) -> str:
        quoi = EMETTEURS[self.nom][1] if self.nom in EMETTEURS else "émetteur donné"
        if not self.rayonne:
            debut = (f"émetteur de chauffage : {quoi}, part rayonnante 0 ({self.origine}) : la chaleur entre toute "
                     f"par l'air")
        else:
            debut = (f"émetteur de chauffage : {quoi}, part rayonnante {self.part_rayonnante:g} ({self.origine}) ; "
                     f"rayonnement réparti sur les parois au prorata des aires [H], rien sur les occupants")
        return f"{debut} ; {POIDS}"


def part_valide(part) -> float:
    """La part donnée, de 0 à 1. Lève ValueError sinon."""
    if isinstance(part, bool) or not isinstance(part, (int, float)) or not 0.0 <= part <= 1.0 or math.isnan(part):
        raise ValueError(f"part_rayonnante : {part!r} n'est pas une part, de 0 à 1")
    return float(part)


def retenu(usage: str, climatisation: bool, nom: Optional[str] = None, part: Optional[float] = None) -> Emetteur:
    """L'émetteur d'une étude : celui qu'elle donne, sinon l'émetteur type de son usage. Lève ValueError."""
    if nom is not None and nom not in EMETTEURS:
        raise ValueError(f"emetteur inconnu : « {nom} ». Connus : {', '.join(EMETTEURS)}")
    if part is not None:
        part = part_valide(part)
    if nom is not None:
        de_la_table = EMETTEURS[nom]
        if part is None:
            return Emetteur(nom, de_la_table[0], f"donné dans l'étude ; {de_la_table[2]}")
        return Emetteur(nom, part, "donnés dans l'étude")
    if part is not None:
        return Emetteur("donné", part, "part rayonnante donnée dans l'étude")
    if not EMETTEUR_TYPE_PAR_DEFAUT:
        return Emetteur("soufflage", 0.0, "aucun émetteur rayonnant par défaut [H]")
    type_ = EMETTEUR_TYPE.get((usage, bool(climatisation)))
    if type_ is None:
        return Emetteur(EMETTEUR_SANS_TYPE, 0.0, f"pas d'émetteur type pour l'usage {usage} [H]")
    clim = "climatisé" if climatisation else "non climatisé"
    return Emetteur(type_, EMETTEURS[type_][0], f"émetteur type d'un usage {usage} {clim} [H] ; {EMETTEURS[type_][2]}")


# LA LECTURE DU FICHIER D'ENERGYPLUS : des objets séparés par « ; », des champs par « , », des commentaires après « ! ».

def objets(texte: str) -> Iterator[Tuple[int, int, List[str]]]:
    """Chaque objet du texte : (début, fin après son « ; », champs sans commentaires ni espaces autour)."""
    debut, morceau, position = None, [], 0
    for ligne in texte.splitlines(keepends=True):
        code = ligne.split("!", 1)[0]
        k = 0
        while k < len(code):
            if debut is None:
                reste = code[k:].lstrip()
                if not reste:
                    break
                k = len(code) - len(reste)
                debut, morceau = position + k, []
            fin = code.find(";", k)
            if fin < 0:
                morceau.append(code[k:])
                break
            morceau.append(code[k:fin])
            yield debut, position + fin + 1, [champ.strip() for champ in "".join(morceau).split(",")]
            debut, k = None, fin + 1
        position += len(ligne)


def _aire(sommets: Sequence[float]) -> float:
    """L'aire d'un polygone plan en 3D, par la formule de Newell."""
    points = [tuple(sommets[i:i + 3]) for i in range(0, len(sommets) - 2, 3)]
    nx = ny = nz = 0.0
    for (x1, y1, z1), (x2, y2, z2) in zip(points, points[1:] + points[:1]):
        nx += (y1 - y2) * (z1 + z2)
        ny += (z1 - z2) * (x1 + x2)
        nz += (x1 - x2) * (y1 + y2)
    return 0.5 * math.sqrt(nx * nx + ny * ny + nz * nz)


def _nombres(champs: Sequence[str]) -> List[float]:
    return [float(c) for c in champs if c]


def parois_par_zone(texte: str) -> Dict[str, List[Tuple[str, float]]]:
    """Les parois de chaque zone, par nom de zone en majuscules : (nom de la surface, aire nette en m²).

    Les murs, planchers et toitures (aire nette de leurs baies), les baies et les portes, les masses intérieures.
    Une limite d'air entre 2 zones n'est pas une paroi : rien n'y rayonne.
    """
    limites_d_air, faces, baies, masses = set(), [], [], []
    for _d, _f, champs in objets(texte):
        classe = champs[0].upper()
        if classe == "CONSTRUCTION:AIRBOUNDARY":
            limites_d_air.add(champs[1].upper())
        elif classe == "BUILDINGSURFACE:DETAILED":
            faces.append((champs[1], champs[3].upper(), champs[4].upper(), _aire(_nombres(champs[12:]))))
        elif classe == "FENESTRATIONSURFACE:DETAILED":
            multiplicateur = float(champs[8]) if len(champs) > 8 and champs[8] else 1.0
            baies.append((champs[1], champs[4].upper(), multiplicateur * _aire(_nombres(champs[10:]))))
        elif classe == "INTERNALMASS":
            masses.append((champs[1], champs[3].upper(), float(champs[5])))
    zone_de, aires = {}, {}
    for nom, construction, zone, aire in faces:
        if construction in limites_d_air:
            continue
        zone_de[nom.upper()] = zone
        aires[nom] = aire
    par_majuscules = {nom.upper(): nom for nom in aires}
    for nom, parent, aire in baies:
        if parent in par_majuscules:
            aires[par_majuscules[parent]] -= aire
    rendu: Dict[str, List[Tuple[str, float]]] = {}
    for nom, aire in aires.items():
        rendu.setdefault(zone_de[nom.upper()], []).append((nom, max(aire, 0.0)))
    for nom, parent, aire in baies:
        if parent in zone_de:
            rendu.setdefault(zone_de[parent], []).append((nom, aire))
    for nom, zone, aire in masses:
        rendu.setdefault(zone, []).append((nom, aire))
    return rendu


def _parts(parois: Sequence[Tuple[str, float]]) -> List[Tuple[str, float]]:
    """La part du rayonnement que reçoit chaque paroi, au prorata des aires, de somme 1 exactement à 6 décimales."""
    retenues = [(nom, aire) for nom, aire in parois if aire > 1e-6]
    total = sum(aire for _nom, aire in retenues)
    parts = [(nom, round(aire / total, 6)) for nom, aire in retenues]
    if parts:
        plus_grande = max(range(len(parts)), key=lambda k: parts[k][1])
        nom, part = parts[plus_grande]
        parts[plus_grande] = (nom, round(part + 1.0 - sum(p for _n, p in parts), 6))
    return parts


def _ecrire(classe: str, champs: Sequence) -> str:
    valeurs = ",\n".join(f"  {'' if v is None else v}" for v in champs)
    return f"\n{classe},\n{valeurs};\n"


def _developper(gabarit: List[str]) -> str:
    """Le système idéal d'une zone en objets développés, comme ExpandObjects, avec le radiateur en tête."""
    g = gabarit + [""] * (31 - len(gabarit))
    zone, thermostat = g[1], g[2]
    systeme = f"{zone} Ideal Loads Air System"
    entree = f"{zone} Ideal Loads Supply Inlet"
    air_neuf = g[25] if g[21].upper() == "DETAILEDSPECIFICATION" else ""
    if g[21] and g[21].upper() not in ("NONE", "DETAILEDSPECIFICATION"):
        raise ValueError(f"zone {zone} : air neuf du système idéal en « {g[21]} », un réglage que rayflect "
                         f"n'écrit pas")
    texte = ""
    if thermostat:
        texte += _ecrire("ZoneControl:Thermostat", (f"{zone} Thermostat", zone, PLANNING_DE_COMMANDE,
                                                    "ThermostatSetpoint:DualSetpoint", f"{thermostat} Dual SP Control"))
    if air_neuf:
        texte += _ecrire("Sizing:Zone", (zone, "SupplyAirTemperature", g[5] or 13.0, "", "SupplyAirTemperature",
                                         g[4] or 50.0, "", g[7] or 0.0077, g[6] or 0.0156, air_neuf, "", "",
                                         "DesignDay", 0, "", "", 0, "DesignDay", 0, "", "", 0, ""))
    texte += _ecrire("ZoneHVAC:EquipmentConnections", (zone, f"{zone} Equipment", entree, "", f"{zone} Zone Air Node",
                                                       f"{zone} Return Outlet"))
    radiateur = NOM.format(zone=zone)
    texte += _ecrire("ZoneHVAC:EquipmentList", (
        f"{zone} Equipment", "SequentialLoad",
        "ZoneHVAC:Baseboard:RadiantConvective:Electric", radiateur, 2, 1, "", "",
        "ZoneHVAC:IdealLoadsAirSystem", systeme, 1, 2, "", ""))
    texte += _ecrire("ZoneHVAC:IdealLoadsAirSystem", (
        systeme, g[3], entree, "", "", g[4] or 50.0, g[5] or 13.0, g[6] or 0.0156, g[7] or 0.0077,
        g[8] or "NoLimit", g[9], g[10], g[11] or "NoLimit", g[12], g[13], g[14], g[15], g[16] or "None",
        g[17] or 0.7, g[19] or "None", air_neuf, f"{zone} Ideal Loads Outdoor Air Inlet" if air_neuf else "",
        g[26] or "None", g[27] or "NoEconomizer", g[28] or "None", g[29] or 0.0, g[30] or 0.0))
    # Les consignes d'humidité (champs 18 et 20) ne sont pas reprises : rayflect n'en pose pas.
    if (g[16] and g[16].upper() != "NONE") or (g[19] and g[19].upper() != "NONE"):
        raise ValueError(f"zone {zone} : une consigne d'humidité, que rayflect n'écrit pas")
    return texte


def texte_du_radiateur(zone: str, parois: Sequence[Tuple[str, float]], part: float) -> str:
    parts = _parts(parois)
    if not parts:
        raise ValueError(f"zone {zone} : aucune paroi où rayonner")
    champs: List = [NOM.format(zone=zone), "", "CapacityPerFloorArea", "", PUISSANCE_W_M2, "", RENDEMENT, part, 0.0]
    for nom, p in parts:
        champs += [nom, p]
    return _ecrire("ZoneHVAC:Baseboard:RadiantConvective:Electric", champs)


def retoucher(texte: str, part: float, meme_a_zero: bool = False) -> Tuple[str, List[str]]:
    """Le fichier d'EnergyPlus avec un radiateur de cette part rayonnante dans chaque pièce chauffée.

    Rend (le texte, les zones équipées). À une part nulle, le texte est rendu tel quel, sauf `meme_a_zero` : le
    montage est alors écrit avec un radiateur qui ne rayonne pas, pour vérifier qu'il redonne le soufflage.
    """
    part = part_valide(part)
    if part <= 0.0 and not meme_a_zero:
        return texte, []
    parois = parois_par_zone(texte)
    morceaux, dernier, equipees = [], 0, []
    for debut, fin, champs in objets(texte):
        if champs[0].upper() != "HVACTEMPLATE:ZONE:IDEALLOADSAIRSYSTEM":
            continue
        zone = champs[1]
        morceaux += [texte[dernier:debut], f"! {zone} : système idéal développé par rayflect.emetteur\n",
                     _developper(champs), texte_du_radiateur(zone, parois.get(zone.upper(), []), part)]
        dernier = fin
        equipees.append(zone)
    if not equipees:
        return texte, []
    morceaux.append(texte[dernier:])
    morceaux.append(_ecrire("ScheduleTypeLimits", ("rayflect_nombre",)))
    morceaux.append(_ecrire("Schedule:Constant", (PLANNING_DE_COMMANDE, "rayflect_nombre", 4)))
    morceaux.append(f"\nOutput:Variable,*,{SORTIE},Hourly;\n")
    return "".join(morceaux), equipees

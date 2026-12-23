"""Les étés mesurés de Loughborough, le calcul : la maison West de 2021 par Rayflect et EnergyPlus, contre la mesure.

Le plan est `verification/etes_mesures/LISEZMOI.md` (parties 1 à 6, figées avant ce calcul) ; les contrôles sur les
données seules et l'écriture des fichiers météo sont dans `verification/etes_mesures.py`, à jouer d'abord. Sources,
licences et pages citées : voir ces 2 fichiers. LES DONNÉES NE SONT PAS DANS LE DÉPÔT (`verification/meteo/loughborough/`).

CE QUI EST JOUÉ : l'étude `verification/etes_mesures/maison_west.toml` (aussi loin que les clés de Rayflect vont), plus
l'élément « ajouts_loughborough » déclaré ici (rayflect.extensions), qui pose ce que l'étude ne sait pas dire, une
ligne par ajout (`AJOUTS`, plan partie 4). L'année 2021 entière se calcule ; le verdict porte sur le 01/06 au 30/09
(plan, partie 6). Aucune demande au réseau : le script coupe `urllib` et les sockets avant de lire l'étude (le lieu
n'est pas complété par l'IGN, la météo est le fichier donné).

L'HEURE : la mesure étiquetée H (heure d'été, début d'heure, contrôle 2a) couvre de H - 1 à H en temps universel ; c'est
la ligne « H - 1 » de `temperatures_horaires_<scénario>.csv` (début d'heure, heure normale du lieu, ici le temps
universel). Le fichier météo est ramené au temps universel par `etes_mesures.py` (contrôle 2b).

LES VARIANTES (plan, partie 6, décidées le 18/12/2026 avant tout calcul ; sans verdict) : comble calculé, mitoyen sans
échange, soir comblé, infiltration 0,77 et 1,07 /h, sans masques ; plus, ajoutée après le 1er calcul pour le
diagnostic, le vide sanitaire de NF EN ISO 13370. La maison East se joue sans verdict (`--east`).

Usage :
    python verification/etes_mesures_calcul.py [dossier de sortie] [--sans-variantes] [--east] [--relire]
Le dossier de sortie (court : EnergyPlus refuse les chemins de plus de 260 caractères) reçoit les calculs, le
tableau des écarts et les séries ; rien n'y est versé dans le dépôt. `--relire` juge les calculs déjà faits dans ce
dossier sans relancer EnergyPlus.
"""

from __future__ import annotations

import csv
import dataclasses
import datetime as dt
import math
import socket
import statistics
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import etes_mesures as em  # noqa: E402    les lecteurs et les niveaux du contrôle sur les données

ETUDE = em.RACINE / "verification" / "etes_mesures" / "maison_west.toml"
DEBUT_VERDICT, FIN_VERDICT = em.VERDICT                     # 01/06 0 h au 01/10 0 h, heure d'été [S : plan, partie 6]
ORIGINE_UTC = dt.datetime(2021, 1, 1)
HEURES = 8760
SEUIL_C = 26.0
CRITERES = {                                                # [S : plan, partie 6]
    "ecart_moyen_k": 1.0, "ecart_quadratique_k": 1.5, "maximum_k": 1.0, "maxima_journaliers_k": 1.0,
    "heures_part": 0.20, "heures_peu": 10, "heures_seuil_peu": 50, "degres_heures_part": 0.30,
    "amplitude": (0.8, 1.2)}

# Ajout 1 : l'air du dehors. 12,78 l/s mesurés au gaz traceur, soit 0,22 /h sur le volume des auteurs [S : guide 2022,
# p. 13, tableau 7] ; ce volume, 12,78 × 3,6 / 0,22 = 209 m³ [D], sert aux variantes 0,77 /h (n50 / 20) et 1,07 /h
# (0,07 × n50, la règle de Rayflect).
INFILTRATION_TRACEUR_L_S = 12.78
VOLUME_DES_AUTEURS_M3 = INFILTRATION_TRACEUR_L_S * 3.6 / 0.22
R_AUTRE_FACE = 0.13          # m².K/W, l'échange de l'autre face du plafond et du mur mitoyen [H : Rsi d'un mur, ISO 6946]
Z_DU_SOL_M = -0.25           # le terrain sous le plancher du rez-de-chaussée [H : élévations, brique d'aération à 0,1 m]

# Ajouts 4 et 5 : les ouvertures du pignon ouest et la porte d'entrée, mesurées sur l'élévation ouest et le plan du
# rez-de-chaussée (distance du coin avant au centre, z du bas depuis le plancher du niveau, largeur, hauteur) [D] ;
# aires et portes [S : guide 2019, p. 9 et 23].
FENETRES_BOUCHEES = (                                       # 50 mm de PIR sur le vitrage [S : guide 2019, p. 23]
    ("pignon_entree", 0, 1.65, 1.55, 0.51, 0.51),           # 0,26 m²
    ("pignon_wc", 1, 5.80, 1.50, 0.60, 0.78),               # 0,47 m²
    ("pignon_palier", 1, 4.15, 1.05, 1.70, 1.18))           # 2 m²
PORTES = (("porte_cuisine", "pignon", 0, 6.23, 0.10, 0.86, 1.985),   # vitrage bouché compris [S : guide 2019, p. 9]
          ("porte_entree", "avant", 0, 1.40, 0.10, 0.925, 2.085))     # son petit vitrage de 0,18 m² compté opaque [H]

# Ajout 6 : la masse des cloisons en brique, longueurs relevées sur Internal_Ground et Internal_First [D], hauteur
# sous plafond [S : guide 2019, p. 9] ; une demi-cloison exposée des 2 côtés (aire doublée), comme à Holzkirchen.
CLOISONS_M = {0: (13.18, 2.5), 1: (14.90, 2.4)}

# Ajout 8 : les masques du plan de site (Siteplan.dxf, en mètres ; la maison West de x 19,92 à 26,12 et de y 11,99 à
# 20,59, l'avant en bas) [S : hauteurs écrites sur le plan ; D : positions]. Boîtes (x0, x1, y0, y1, hauteur).
ORIGINE_PLAN = (19.92, 11.99)
HAUTEUR_DES_VOISINS_M = 6.2  # « similar roof height » : entre égout (5,1 m) et faîtage (7,3 m) de l'élévation ouest [H]
MASQUES = (
    ("voisin_ouest", 3.14, 15.29, 13.36, 22.29, HAUTEUR_DES_VOISINS_M, 0.0),
    ("voisin_est", 37.93, 47.54, 10.69, 19.41, HAUTEUR_DES_VOISINS_M, 0.0),
    ("abri_ouest", 19.70, 21.00, 22.10, 24.20, 2.4, 0.0),
    ("abri_est", 31.00, 32.30, 22.10, 24.20, 2.4, 0.0),
    ("conifere", 27.39, 31.89, 36.20, 40.70, 14.0, 1.0),    # 14 m, couronne de 4,5 m [S : plan ; D : son cercle]
    ("pommier", 19.50, 23.50, 36.00, 40.00, 7.5, 2.0),      # 7,5 m [S : plan] ; couronne de 4 m [D]
    ("arbres_bas", 8.80, 15.00, 0.20, 3.00, 4.0, 1.0),      # 4 m [S : plan]
    ("haie_ouest", 8.27, 8.37, 24.40, 40.00, 2.0, 0.0),     # 2 m [S : plan]
    ("haie_est", 34.37, 34.47, 10.60, 22.40, 1.8, 0.0))     # 1,8 m [S : plan]

# La maison East, sans verdict (plan, partie 3) : le miroir de la West par le mur mitoyen [S : guide 2019, p. 4 et
# plans], ses apports mesurés heure par heure (fichier East_IHG, W par pièce) et ses fenêtres ouvertes à l'horaire du
# guide 2022 (p. 6, tableau 1, heure d'été) : séjour de 9 h à 22 h, chambres toujours, du 01/05 au 30/09. Aire libre
# géométrique des ouvrants à l'italienne A1 et C1 [S : guide 2019, tableaux 1.8, 1.15, 1.18 et 1.20] ; leur ΔH, la
# moitié de la hauteur d'ouverture A-C, 0,31 m [H]. (nom, niveau, aire m², azimut de la normale, ΔH, de, à)
ORIGINE_PLAN_EAST = (26.12, 11.99)
FENETRES_EAST = (
    ("sejour", 0, 2 * (0.1271 + 0.14725), 160.0, 0.155, 9, 22),
    ("grande_chambre", 1, 2 * (0.1302 + 0.14725), 160.0, 0.155, 0, 24),
    ("chambre_arriere", 1, 0.1395, 340.0, 0.155, 0, 24),
    ("petite_chambre", 1, 0.0594, 160.0, 0.135, 0, 24))
APPORTS_EAST = {0: ("living", "kitchen"), 1: ("frontbedroom", "rearbedroom", "singlebedroom")}
PART_RAYONNANTE_DES_APPORTS = 0.3       # [H] ampoules et radiateurs d'appoint du guide 2022, tableau 2
TRACEUR_EAST = (                        # [S : guide 2022, p. 13, tableau 8] : début, fin (heure d'été), l/s
    ("21/07 0 h 12", dt.datetime(2021, 7, 21, 0, 12), dt.datetime(2021, 7, 21, 1, 12), 19.79, 7.30, 7.56),
    ("21/07 22 h 23", dt.datetime(2021, 7, 21, 22, 23), dt.datetime(2021, 7, 21, 22, 59), 34.44, 8.84, 6.14),
    ("22/07 22 h 48", dt.datetime(2021, 7, 22, 22, 48), dt.datetime(2021, 7, 22, 23, 48), 19.69, 7.21, None))

AJOUTS = (
    "1. infiltration : 12,78 l/s mesurés au traceur, répartis entre les niveaux chauffés par leur volume, débit constant "
    "(ZoneInfiltration en Flow/Zone), au lieu de 0,07 × n50 = 1,07 /h ;",
    "2. comble : la température mesurée du comble (globe BG40) sur l'autre face du plafond de l'étage, R = 0,13 ;",
    "3. mur mitoyen : la température mesurée de la maison East, niveau par niveau (globes), sur l'autre face, R = 0,13 ; "
    "construction : plâtre, brique, lame d'air, brique, plâtre ;",
    "4. fenêtres bouchées du pignon ouest (0,26 + 0,47 + 2 m²) en panneaux opaques : vitrage (R 0,66) et 50 mm de PIR ;",
    "5. portes extérieures opaques : entrée (0,925 × 2,085 m) et cuisine (0,86 × 1,985 m), bois de 45 mm ;",
    "6. masse des cloisons en brique : 13,18 m au rez-de-chaussée, 14,90 m à l'étage, demi-cloison sur 2 faces ;",
    "7. débord du toit : par l'élément casquette de l'étude (0,38 m, étage, avant et arrière) ;",
    "8. masques : 2 maisons voisines, 2 abris, conifère, pommier, arbres bas et 2 haies, en surfaces opaques ;",
    "9. heure : la météo en temps universel (fin d'heure), la mesure lue en heure d'été début d'heure ; et rien d'autre "
    "dans les pièces : ni occupants, ni éclairage, ni appareils, ni air neuf (retirés de chaque zone).")


# --------------------------------------------------------------------------------------------------------------
# Aucune demande au réseau
# --------------------------------------------------------------------------------------------------------------
def couper_le_reseau() -> None:
    def refus(*_a, **_k):
        raise OSError("réseau coupé par verification/etes_mesures_calcul.py")
    urllib.request.urlopen = refus
    socket.create_connection = refus
    socket.socket.connect = lambda self, *a, **k: refus()


# --------------------------------------------------------------------------------------------------------------
# Les séries mesurées, à l'heure du calcul
# --------------------------------------------------------------------------------------------------------------
def rang_utc(t_ete: dt.datetime) -> int:
    """La ligne du calcul (0 à 8 759, début d'heure en temps universel) de la mesure étiquetée t (heure d'été, début
    d'heure)."""
    return int((t_ete - dt.timedelta(hours=1) - ORIGINE_UTC).total_seconds() // 3600)


def niveau_partiel(table: dict, maison: str, nom_niveau: str) -> list:
    """La moyenne des globes d'un niveau pondérée par les aires, sur les pièces présentes à chaque heure (pour les
    conditions aux limites ; le verdict prend em.niveau, toutes les pièces exigées)."""
    rang = 0 if maison == "West" else 2
    series = [(em.colonne(table, em.CODES[p][rang])[1], a) for p, a in em.PIECES[nom_niveau]]
    rendu = []
    for k in range(len(table["dates"])):
        vals = [(s[k], a) for s, a in series if s[k] is not None]
        rendu.append(sum(v * a for v, a in vals) / sum(a for _, a in vals) if vals else None)
    return rendu


def sur_l_annee(dates: list, valeurs: list) -> tuple:
    """Les 8 760 heures du calcul : la mesure à sa place, les trous intérieurs interpolés, avant la 1re mesure la
    moyenne de ses 168 premières heures, après la dernière celle des 168 dernières [H]. Rend (série, heures mesurées)."""
    serie = [None] * HEURES
    for t, v in zip(dates, valeurs):
        r = rang_utc(t)
        if 0 <= r < HEURES and v is not None:
            serie[r] = v
    connues = [r for r, v in enumerate(serie) if v is not None]
    debut = statistics.fmean(serie[r] for r in connues[:168])
    fin = statistics.fmean(serie[r] for r in connues[-168:])
    for r in range(connues[0]):
        serie[r] = debut
    for r in range(connues[-1] + 1, HEURES):
        serie[r] = fin
    for a, b in zip(connues, connues[1:]):
        for r in range(a + 1, b):
            serie[r] = serie[a] + (serie[b] - serie[a]) * (r - a) / (b - a)
    return serie, len(connues)


def conditions_mesurees(dossier: Path) -> dict:
    """Les températures mesurées posées comme conditions : pour chaque maison, son comble et les niveaux de l'autre."""
    rendu = {}
    for maison in ("West", "East"):
        table = em.lire_csv_2021(dossier / "dl2021" / f"{maison}_BG_hourly.csv")
        nom = maison.lower()
        rendu[f"comble_{nom}"] = sur_l_annee(table["dates"], niveau_partiel(table, maison, "comble"))
        for rang, niveau in enumerate(("rez-de-chaussée", "étage")):
            rendu[f"{nom}_{rang}"] = sur_l_annee(table["dates"], niveau_partiel(table, maison, niveau))
    return rendu


def series_east(dossier: Path) -> dict:
    """Les apports mesurés de l'East par niveau (W, sur les 8 760 heures ; 0 hors de l'essai) et l'ouverture de ses
    fenêtres (0 ou 1). Les heures de la petite chambre sans mesure prennent la moyenne de la même heure les autres
    jours, comme les auteurs [S : guide 2022, p. 6]."""
    table = em.lire_csv_2021(dossier / "dl2021" / "East_IHG_hourly.csv")
    rendu = {}
    for rang, pieces in APPORTS_EAST.items():
        serie = [0.0] * HEURES
        for piece in pieces:
            valeurs = table["colonnes"][piece]
            par_heure = {}
            for t, v in zip(table["dates"], valeurs):
                if v is not None:
                    par_heure.setdefault(t.hour, []).append(v)
            for t, v in zip(table["dates"], valeurs):
                serie[rang_utc(t)] += v if v is not None else statistics.fmean(par_heure[t.hour])
        rendu[f"apports_{rang}"] = serie
    for nom, _n, _a, _az, _dh, de, a in FENETRES_EAST:
        serie = [0.0] * HEURES
        t = dt.datetime(2021, 5, 1)
        while t < dt.datetime(2021, 10, 1):
            serie[rang_utc(t)] = 1.0 if de <= t.hour < a else 0.0
            t += dt.timedelta(hours=1)
        rendu[f"ouvert_{nom}"] = serie
    return rendu


# --------------------------------------------------------------------------------------------------------------
# L'élément « ajouts_loughborough »
# --------------------------------------------------------------------------------------------------------------
@dataclasses.dataclass
class Ajouts:
    infiltration_l_s: float = INFILTRATION_TRACEUR_L_S
    comble: str = "mesure"                  # mesure : l'autre face du plafond ; calcule : le comble est une zone
    mitoyen: str = "mesure"                 # mesure : la maison East ; sans_echange : la mitoyenneté de Rayflect
    masques: bool = True
    maison: str = "West"                    # East : le miroir, sans verdict


CONDITIONS: dict = {}                       # rempli par main() avant le calcul
SERIES_EAST: dict = {}                      # id., pour la maison East
RELIRE = False                              # --relire : relire les calculs déjà faits dans le dossier de sortie


def _materiaux(nom: str, couches) -> list:
    from honeybee_energy.material.opaque import EnergyMaterial, EnergyMaterialNoMass

    rendu = []
    for k, c in enumerate(couches):
        ident = f"{nom}_{k}"
        rendu.append(EnergyMaterialNoMass(ident, c[1]) if len(c) == 2 else EnergyMaterial(ident, *c[1:]))
    return rendu


def _construction(nom: str, couches_du_dehors):
    from honeybee_energy.construction.opaque import OpaqueConstruction

    return OpaqueConstruction(nom, _materiaux(nom, couches_du_dehors))


PLATRE = ("plâtre", 0.013, 0.57, 1300.0, 1000.0)            # [H] comme le mur de l'étude
BRIQUE = ("brique", 0.105, 0.77, 1700.0, 800.0)             # [H]
MUR_MITOYEN = (PLATRE, BRIQUE, ("lame d'air", 0.18), BRIQUE, PLATRE)        # [S : guide 2019, tableau 1.23]
PANNEAU_BOUCHE = (("vitrage", 0.66), ("PIR", 0.05, 0.022, 32.0, 1400.0))    # [S : p. 23 ; H : R du vitrage, ρ, c]
PORTE_BOIS = (("bois", 0.045, 0.13, 500.0, 1600.0),)        # [S : épaisseur des portes intérieures, p. 24 ; H : le reste]
DEMI_CLOISON = (("brique", 0.0525, 0.77, 1700.0, 800.0), PLATRE)


def _rectangle_dans(face, depuis_coin_avant: float, z_bas: float, largeur: float, hauteur: float, avant):
    """Un rectangle dans un mur vertical : son centre à `depuis_coin_avant` du coin le plus proche de `avant` (un
    point), son bas à `z_bas` du bas du mur."""
    from ladybug_geometry.geometry3d import Face3D, Point3D

    pts = list(face.geometry.vertices)
    z0 = min(p.z for p in pts)
    bas = sorted({(round(p.x, 6), round(p.y, 6)) for p in pts if abs(p.z - z0) < 1e-6},
                 key=lambda q: math.hypot(q[0] - avant[0], q[1] - avant[1]))
    (x0, y0), (x1, y1) = bas[0], bas[-1]
    longueur = math.hypot(x1 - x0, y1 - y0)
    ux, uy = (x1 - x0) / longueur, (y1 - y0) / longueur
    a, b = depuis_coin_avant - largeur / 2.0, depuis_coin_avant + largeur / 2.0
    coins = [(a, z_bas), (b, z_bas), (b, z_bas + hauteur), (a, z_bas + hauteur)]
    geo = Face3D([Point3D(x0 + ux * s, y0 + uy * s, z0 + z) for s, z in coins])
    if geo.normal.dot(face.normal) < 0:
        geo = geo.flip()
    return geo


def _repere(modele) -> tuple:
    """Le coin avant-ouest du rez-de-chaussée, et les axes du plan (le long de l'avant vers l'est, vers l'arrière)."""
    rdc = min(modele.rooms, key=lambda r: min(p.z for f in r.faces for p in f.geometry.vertices))
    avant = next(f for f in rdc.faces if f.type.name == "Wall" and f.apertures and f.normal.y < -0.5)
    ux, uy = -avant.normal.y, avant.normal.x                # le long de l'avant, de l'ouest vers l'est
    if ux < 0:
        ux, uy = -ux, -uy
    pts = [p for p in avant.geometry.vertices if abs(p.z - min(q.z for q in avant.geometry.vertices)) < 1e-6]
    ouest = min(pts, key=lambda p: p.x * ux + p.y * uy)
    return (ouest.x, ouest.y), (ux, uy), (-avant.normal.x, -avant.normal.y)


def _boite(nom: str, coins_xy, z0: float, z1: float) -> list:
    from honeybee.shade import Shade
    from ladybug_geometry.geometry3d import Face3D, Point3D

    faces = []
    for k in range(4):
        (xa, ya), (xb, yb) = coins_xy[k], coins_xy[(k + 1) % 4]
        faces.append(Shade(f"{nom}_{k}", Face3D([Point3D(xa, ya, z0), Point3D(xb, yb, z0), Point3D(xb, yb, z1),
                                                  Point3D(xa, ya, z1)])))
    faces.append(Shade(f"{nom}_dessus", Face3D([Point3D(x, y, z1) for x, y in coins_xy])))
    return faces


def longueur_avant(modele) -> float:
    """La longueur de la façade avant du rez-de-chaussée."""
    rdc = min(modele.rooms, key=lambda r: min(p.z for f in r.faces for p in f.geometry.vertices))
    avant = next(f for f in rdc.faces if f.type.name == "Wall" and f.apertures and f.normal.y < -0.5)
    pts = avant.geometry.vertices
    return max(math.hypot(a.x - b.x, a.y - b.y) for a in pts for b in pts if abs(a.z - b.z) < 1e-6)


def poser(modele, element: Ajouts, contexte: dict):
    from honeybee.door import Door
    from honeybee_energy.boundarycondition import OtherSideTemperature
    from honeybee_energy.internalmass import InternalMass

    dit, autres = [], {}
    rangs = {piece: e[0] for piece, e in contexte["rendu"].etiquettes.items()}
    origine, u, v = _repere(modele)
    mitoyen = _construction("mur_mitoyen", MUR_MITOYEN)
    for piece in modele.rooms:
        rang = rangs[piece.identifier]
        energie = piece.properties.energy
        retires = [n for n, x in (("occupants", energie.people), ("éclairage", energie.lighting),
                                  ("appareils", energie.electric_equipment)) if x is not None]
        energie.people = energie.lighting = energie.electric_equipment = None
        energie.ventilation = None
        if retires:
            dit.append(f"ajout 9, {piece.identifier} : retirés {', '.join(retires)} et l'air neuf")
        for face in piece.faces:
            bc = face.boundary_condition.name
            if face.type.name == "Wall" and bc == "Adiabatic":
                face.properties.energy.construction = mitoyen
                if element.mitoyen == "mesure":
                    face.boundary_condition = OtherSideTemperature(20.0, 1.0 / R_AUTRE_FACE)
                    face.properties.energy.construction = mitoyen
                    autre = "east" if element.maison == "West" else "west"
                    autres[face.identifier] = f"{autre}_{rang}" if rang < 2 else f"comble_{autre}"   # 2 : comble calculé
            elif face.type.name == "RoofCeiling" and bc == "Outdoors" and element.comble == "mesure":
                construction = face.properties.energy.construction
                face.boundary_condition = OtherSideTemperature(20.0, 1.0 / R_AUTRE_FACE)
                face.properties.energy.construction = construction
                autres[face.identifier] = f"comble_{element.maison.lower()}"
        murs = [f for f in piece.faces if f.type.name == "Wall" and f.boundary_condition.name == "Outdoors"]
        cote = -1.0 if element.maison == "West" else 1.0    # le pignon : à l'ouest de la West, à l'est de l'East
        pignon = next((f for f in murs if cote * (f.normal.x * u[0] + f.normal.y * u[1]) > 0.9), None)
        avant = next((f for f in murs if f.normal.x * v[0] + f.normal.y * v[1] < -0.9), None)
        if rang in CLOISONS_M:
            longueur, hauteur = CLOISONS_M[rang]
            energie.add_internal_mass(InternalMass(f"cloisons_{rang}", _construction(f"demi_cloison_{rang}", DEMI_CLOISON),
                                                   2.0 * longueur * hauteur))
        for nom, niveau, centre, z_bas, large, haut in FENETRES_BOUCHEES:
            if niveau == rang and pignon is not None:
                porte = Door(nom, _rectangle_dans(pignon, centre, z_bas, large, haut, origine))
                porte.properties.energy.construction = _construction("panneau_bouche", PANNEAU_BOUCHE)
                pignon.add_door(porte)
        for nom, ou, niveau, centre, z_bas, large, haut in PORTES:
            hote = pignon if ou == "pignon" else avant
            if niveau == rang and hote is not None:
                if ou == "avant" and element.maison == "East":
                    centre = longueur_avant(modele) - centre
                porte = Door(nom, _rectangle_dans(hote, centre, z_bas, large, haut, origine))
                porte.properties.energy.construction = _construction("porte_bois", PORTE_BOIS)
                hote.add_door(porte)
    if element.masques:
        ombres = []
        for nom, x0, x1, y0, y1, haut, bas in MASQUES:
            coins = []
            for sx, sy in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
                plan = ORIGINE_PLAN if element.maison == "West" else ORIGINE_PLAN_EAST
                a, b = sx - plan[0], sy - plan[1]
                coins.append((origine[0] + a * u[0] + b * v[0], origine[1] + a * u[1] + b * v[1]))
            ombres += _boite(f"masque_{nom}", coins, Z_DU_SOL_M + bas, Z_DU_SOL_M + haut)
        modele.add_shades(ombres)
        dit.append(f"ajout 8 : {len(MASQUES)} masques, {len(ombres)} surfaces")
    volumes = {p.identifier: p.volume for p in modele.rooms if p.identifier not in contexte["rendu"].non_chauffees}
    total = sum(volumes.values())
    debits = {n: element.infiltration_l_s / 1000.0 * vol / total for n, vol in volumes.items()}
    contexte["loughborough"] = {"maison": element.maison, "autres": autres, "debits_m3_s": debits}
    dit.append(f"ajout 1 : {element.infiltration_l_s:.2f} l/s sur {total:.0f} m³ de zones chauffées "
               f"({element.infiltration_l_s * 3.6 / total:.3f} /h dans le modèle)")
    dit.append(f"ajouts 2 et 3 : {len(autres)} faces sur une température mesurée")
    contexte["a_dire"] = dit
    return ""


def retoucher(texte: str, element: Ajouts, contexte: dict) -> str:
    import re

    etat = contexte.pop("loughborough")
    dossier = Path(contexte["dossier"])
    ajout = "\nScheduleTypeLimits,\n  loughborough_c, , , Continuous, Temperature;\n"
    ecrits = set()
    for face, cle in etat["autres"].items():
        if cle not in ecrits:
            with open(dossier / f"{cle}.csv", "w", newline="", encoding="utf-8") as flux:
                ecrit = csv.writer(flux)
                ecrit.writerow(["temperature_c"])
                ecrit.writerows([round(t, 3)] for t in CONDITIONS[cle][0])
            ajout += (f"\nSchedule:File,\n  {cle}, loughborough_c, {cle}.csv, 1, 1, {HEURES}, Comma, No, 60, No;\n")
            ecrits.add(cle)
        nom = f"{face}_OtherTemp"
        coefficients = (f"SurfaceProperty:OtherSideCoefficients,\n  {nom}, {1.0 / R_AUTRE_FACE:g}, 0, 1, 0, 0, 0, 0, {cle};")
        texte, n = re.subn(r"SurfaceProperty:OtherSideCoefficients,\s*" + re.escape(nom) + r"\s*,[^;]*;",
                           lambda _m, c=coefficients: c, texte)
        if n != 1:
            raise ValueError(f"{nom} : {n} objet(s) trouvé(s)")
    for zone, debit in etat["debits_m3_s"].items():
        def objet(m, zone=zone, debit=debit):
            champs = [re.sub(r"!.*", "", ligne).strip() for ligne in m.group(0).split("\n")]
            champs = [c for ligne in champs for c in ligne.replace(";", ",").split(",")]
            champs = [c.strip() for c in champs if c.strip()]
            if len(champs) < 4 or champs[2].lower() != zone.lower():
                return m.group(0)
            return (f"ZoneInfiltration:DesignFlowRate,\n  {champs[1]}, {champs[2]}, {champs[3]}, Flow/Zone, {debit:.6f}, , , , "
                    f"1, 0, 0, 0;")
        avant = texte
        texte = re.sub(r"ZoneInfiltration:DesignFlowRate,[^;]*;", objet, texte)
        if texte == avant:
            (dossier / "retouche_ratee.idf").write_text(texte, encoding="utf-8")
            raise ValueError(f"infiltration de {zone} : aucun objet trouvé, voir retouche_ratee.idf")
    if etat["maison"] == "East":
        ajout += _texte_east(etat["debits_m3_s"], dossier)
    contexte["a_dire"] = [f"retouche : {len(etat['autres'])} faces sur planning mesuré, "
                          f"{len(etat['debits_m3_s'])} infiltrations en débit constant"]
    return texte + ajout


def _planning(dossier: Path, cle: str, limites: str) -> str:
    with open(dossier / f"{cle}.csv", "w", newline="", encoding="utf-8") as flux:
        ecrit = csv.writer(flux)
        ecrit.writerow(["valeur"])
        ecrit.writerows([round(v, 3)] for v in SERIES_EAST[cle])
    return f"\nSchedule:File,\n  {cle}, {limites}, {cle}.csv, 1, 1, {HEURES}, Comma, No, 60, No;\n"


def _texte_east(zones: dict, dossier: Path) -> str:
    """Les apports mesurés et les fenêtres ouvertes de l'East (ZoneVentilation:WindandStackOpenArea, Cw et Cd
    calculés par EnergyPlus), et la sortie du débit de ventilation de chaque zone."""
    par_rang = {int(nom.rsplit("_", 1)[1]): nom for nom in zones}
    texte = "\nScheduleTypeLimits,\n  loughborough_libre, , , Continuous;\n"
    for rang, zone in par_rang.items():
        texte += _planning(dossier, f"apports_{rang}", "loughborough_libre")
        texte += (f"\nOtherEquipment,\n  apports_mesures_{rang}, None, {zone}, apports_{rang}, EquipmentLevel, 1, , , 0, "
                  f"{PART_RAYONNANTE_DES_APPORTS}, 0;\n")
    for nom, rang, aire, azimut, dh, _de, _a in FENETRES_EAST:
        texte += _planning(dossier, f"ouvert_{nom}", "loughborough_libre")
        texte += (f"\nZoneVentilation:WindandStackOpenArea,\n  fenetre_{nom}, {par_rang[rang]}, {aire:.4f}, ouvert_{nom}, "
                  f"autocalculate, {azimut:g}, {dh:g}, autocalculate, -100, , 100, , -100, , -100, , 100, , 40;\n")
    return texte + "\nOutput:Variable,*,Zone Ventilation Standard Density Volume Flow Rate,Hourly;\n"


def declarer() -> None:
    from rayflect import extensions

    extensions.enregistrer("ajouts_loughborough", Ajouts, poser, retoucher)


# --------------------------------------------------------------------------------------------------------------
# Les études jouées
# --------------------------------------------------------------------------------------------------------------
def _texte_de_l_etude(meteo: Path) -> str:
    texte = ETUDE.read_text(encoding="utf-8")
    return texte.replace('meteo = "../meteo/loughborough/loughborough_2021.epw"', f'meteo = "{meteo.as_posix()}"')


TOIT_EN_TUILES = '''[[parois.paroi]]
quoi = "toit"
nom = "tuiles sur écran, comble ventilé"   # [S : guide 2019, tableau 1.23] ; valeurs [H]
[[parois.paroi.couches]]
nom = "lame sous tuiles"
resistance_m2k_w = 0.13
[[parois.paroi.couches]]
nom = "tuile"
epaisseur_m = 0.025
conductivite_w_m_k = 1.0
masse_volumique_kg_m3 = 2000
chaleur_massique_j_kg_k = 800

[[parois.paroi]]
quoi = "plancher_intermediaire"
nom = "plafond de l'étage"                  # du haut vers le bas
niveau = 2
[[parois.paroi.couches]]
nom = "laine minérale"
epaisseur_m = 0.3
conductivite_w_m_k = 0.044
masse_volumique_kg_m3 = 12
chaleur_massique_j_kg_k = 840
[[parois.paroi.couches]]
nom = "plaque de plâtre"
epaisseur_m = 0.013
conductivite_w_m_k = 0.21
masse_volumique_kg_m3 = 700
chaleur_massique_j_kg_k = 1000

'''


def etude_comble_calcule(texte: str) -> str:
    """La variante « comble calculé » : un 3e niveau non chauffé sous un toit à 2 pans de 27° (égout 5,1 m, faîtage
    7,3 m au-dessus du sol, élévation ouest [D]), faîtage le long de la façade ; le plafond devient un plancher entre
    l'étage et le comble."""
    debut = texte.index('[[parois.paroi]]\nquoi = "toit"')
    fin = texte.index("[[parois.paroi]]", debut + 10)
    texte = texte[:debut] + TOIT_EN_TUILES + texte[fin:]
    texte = texte.replace("niveaux = 2\n", "niveaux = 3\nniveaux_non_chauffes = [2]\n", 1)
    pente = math.degrees(math.atan((7.3 - 5.1) / (8.61 / 2.0)))
    return texte.replace("\n[[batiment.baie]]", f'\n[batiment.toit]\npente_deg = {pente:.1f}\nfaitage = "longueur"\n'
                                                  f"hauteur_d_egout_m = 0.0\n\n[[batiment.baie]]", 1)


def etude_east(texte: str) -> str:
    """La maison East : le miroir de la West par le mur mitoyen. Chaque baie avant et arrière passe à L - position -
    largeur ; le mur mitoyen regarde vers l'ouest."""
    import re

    longueur = float(re.search(r"\nlongueur_m = ([0-9.]+)", texte).group(1))

    def miroir(m):
        bloc = m.group(0)
        large = float(re.search(r"\nlargeur_m = ([0-9.]+)", bloc).group(1))
        pos = float(re.search(r"\nposition_m = ([0-9.]+)", bloc).group(1))
        return re.sub(r"\nposition_m = [0-9.]+", f"\nposition_m = {longueur - pos - large:.4f}", bloc)

    texte = re.sub(r"\[\[batiment\.baie\]\][^\[]*", miroir, texte)
    return texte.replace('mitoyennes = ["E"]', 'mitoyennes = ["O"]', 1)


def resistance_du_vide_sanitaire() -> tuple:
    """La variante « vide sanitaire » (diagnostic, ajoutée après le 1er calcul, sans verdict) : la résistance à ajouter
    sous le plancher bas pour qu'il ait le U d'un plancher sur vide sanitaire ventilé de la méthode de NF EN ISO 13370
    (§ plancher sur vide sanitaire, formules citées de mémoire [H]), au lieu d'un plancher posé sur le sol.
    Rend (U du plancher, résistance ajoutée)."""
    aire, perimetre = 6.2 * 8.61, 6.2 + 8.61 + 6.2         # le mur mitoyen ne compte pas au périmètre [D]
    b = aire / (0.5 * perimetre)
    lam, w, rsi, rse = 2.0, 0.3, 0.17, 0.04                 # sol argileux, mur de 0,3 m, flux descendant [H]
    dg = w + lam * (rsi + rse)
    ug = 2 * lam / (math.pi * b + dg) * math.log(math.pi * b / dg + 1)
    ouvertures = 6 * 0.0045 / perimetre                     # 6 briques d'aération [S : guide 2022, p. 5] ; 45 cm² [H]
    ux = 2 * 0.3 * 1.7 / b + 1450 * ouvertures * 4.0 * 0.05 / b      # h 0,3 m, Uw 1,7, vent 4 m/s, fw 0,05 [H]
    r_plancher = 0.005 / 0.06 + 0.02 / 0.13                 # les couches de l'étude
    u = 1 / (1 / (1 / (rsi + r_plancher + rsi)) + 1 / (ug + ux))
    return u, 1 / u - rsi - r_plancher


def etude_vide_sanitaire(texte: str) -> str:
    u, r = resistance_du_vide_sanitaire()
    ancre = 'conductivite_w_m_k = 0.13\nmasse_volumique_kg_m3 = 500\nchaleur_massique_j_kg_k = 1600\n\n[[parois.paroi]]\n'
    if texte.count(ancre) != 1:
        raise RuntimeError("le plancher bas de l'étude n'est pas où le script l'attend")
    couche = (f'[[parois.paroi.couches]]\nnom = "vide sanitaire et sol, NF EN ISO 13370 (U {u:.2f})"\n'
              f"resistance_m2k_w = {r:.3f}\n\n")
    return texte.replace(ancre, ancre[:-len("[[parois.paroi]]\n")] + couche + "[[parois.paroi]]\n", 1)


def lire_l_etude(texte: str, dossier: Path, nom: str):
    from rayflect import etude

    dossier.mkdir(parents=True, exist_ok=True)
    chemin = dossier / f"{nom}.toml"
    chemin.write_text(texte, encoding="utf-8")
    return etude.lire(chemin)


def avec_les_scenarios(e, variantes: dict):
    """Les scénarios de l'étude remplacés par `variantes` : {nom: changements de l'élément Ajouts}."""
    base = e.scenarios[0]
    rendu = []
    for nom, changes in variantes.items():
        elements = [dataclasses.replace(x, **changes) if isinstance(x, Ajouts) else x for x in base.elements]
        rendu.append(dataclasses.replace(base, nom=nom, elements=elements))
    e.scenarios = rendu
    return e


def calculer(e, sortie: Path) -> dict:
    """Joue l'étude ; rend {scénario: {rang: (air, ressentie)}} sur les 8 760 heures (début d'heure, temps universel)."""
    from rayflect import etude

    sortie.mkdir(parents=True, exist_ok=True)
    if not RELIRE:
        journal = []
        etude.calculer(e, sortie, dire=journal.append)
        (sortie / "journal.txt").write_text("\n".join(journal), encoding="utf-8")
        for ligne in journal:
            if "ajout" in ligne or "retouche" in ligne or "calculé" in ligne:
                print(f"    {ligne}")
    rendu = {}
    for scenario in e.scenarios:
        fichiers = list(sortie.glob(f"temperatures_horaires_*{etude.nom_de_dossier(scenario.nom)}*.csv"))
        if len(fichiers) != 1:
            raise RuntimeError(f"{scenario.nom} : {len(fichiers)} fichiers de températures")
        with open(fichiers[0], encoding="utf-8") as flux:
            lignes = list(csv.DictReader(flux))
        if len(lignes) != HEURES:
            raise RuntimeError(f"{scenario.nom} : {len(lignes)} heures")
        series = {}
        for col in lignes[0]:
            if col.startswith(("air_c [", "ressentie_c [")):
                rang = int(col.split("[")[1].split("|")[0])
                genre = 0 if col.startswith("air") else 1
                series.setdefault(rang, [None, None])[genre] = [float(x[col]) for x in lignes]
        if lignes[0]["date_heure_normale"] != "2021-01-01 00:00":
            raise RuntimeError(f"{scenario.nom} : la 1re heure est {lignes[0]['date_heure_normale']}")
        rendu[scenario.nom] = series
    return rendu


# --------------------------------------------------------------------------------------------------------------
# Le verdict
# --------------------------------------------------------------------------------------------------------------
def paires(mesure: tuple, calcul: list) -> list:
    """(instant d'été, mesuré, calculé) sur la période du verdict."""
    dates, valeurs = mesure
    return [(t, m, calcul[rang_utc(t)]) for t, m in zip(dates, valeurs)
            if DEBUT_VERDICT <= t < FIN_VERDICT and m is not None]


def grandeurs(p: list) -> dict:
    ecarts = [c - m for _, m, c in p]
    jours = {}
    for t, m, c in p:
        jours.setdefault(t.date(), []).append((m, c))
    entiers = [j for j in jours.values() if len(j) == 24]
    rendu = {"heures": len(p), "ecart_moyen": statistics.fmean(ecarts),
             "ecart_quadratique": math.sqrt(statistics.fmean(e * e for e in ecarts))}
    for k, nom in ((1, "mes"), (2, "calc")):
        vals = [x[k] for x in p]
        rendu[f"max_{nom}"] = max(vals)
        rendu[f"heures_{nom}"] = sum(1 for x in vals if x > SEUIL_C)
        rendu[f"dh_{nom}"] = sum(max(0.0, x - SEUIL_C) for x in vals)
        rendu[f"maxj_{nom}"] = statistics.fmean(max(x[k - 1] for x in j) for j in entiers)
        rendu[f"ampl_{nom}"] = statistics.fmean(max(x[k - 1] for x in j) - min(x[k - 1] for x in j) for j in entiers)
        rendu[f"moy_{nom}"] = statistics.fmean(vals)
    return rendu


def verdicts(g: dict) -> dict:
    c = CRITERES
    hm, hc = g["heures_mes"], g["heures_calc"]
    tolerance_h = c["heures_part"] * hm if hm >= c["heures_seuil_peu"] else c["heures_peu"]
    rapport = g["ampl_calc"] / g["ampl_mes"]
    return {
        "écart moyen": (f"{em._f(g['ecart_moyen'])} K", abs(g["ecart_moyen"]) <= c["ecart_moyen_k"]),
        "écart quadratique": (f"{em._f(g['ecart_quadratique'])} K", g["ecart_quadratique"] <= c["ecart_quadratique_k"]),
        "maximum": (f"{em._f(g['max_calc'])} / {em._f(g['max_mes'])} °C", abs(g["max_calc"] - g["max_mes"]) <= c["maximum_k"]),
        "maxima journaliers": (f"{em._f(g['maxj_calc'])} / {em._f(g['maxj_mes'])} °C",
                               abs(g["maxj_calc"] - g["maxj_mes"]) <= c["maxima_journaliers_k"]),
        "heures > 26 °C": (f"{hc} / {hm} (±{tolerance_h:.0f})", abs(hc - hm) <= tolerance_h),
        "degrés-heures > 26 °C": (f"{g['dh_calc']:.0f} / {g['dh_mes']:.0f}",
                                  abs(g["dh_calc"] - g["dh_mes"]) <= c["degres_heures_part"] * g["dh_mes"]),
        "amplitude journalière": (f"{em._f(g['ampl_calc'])} / {em._f(g['ampl_mes'])} K, rapport {em._f(rapport)}",
                                  c["amplitude"][0] <= rapport <= c["amplitude"][1]),
    }


NIVEAUX = ((0, "rez-de-chaussée"), (1, "étage"))


def juger(mesures: dict, calculs: dict, sortie: Path, avec_verdict: str = "base") -> None:
    lignes = []
    print("\n  scénario / niveau : écart moyen ; écart quadratique ; maximum calc. / mes. ; maxima journaliers ; "
          "heures > 26 °C calc. / mes. ; degrés-heures ; amplitude")
    for nom, series in calculs.items():
        for rang, nom_niveau in NIVEAUX:
            for genre, etiquette in ((1, "opérative"), (0, "air")):
                mesure = mesures[(nom_niveau, "BG" if genre == 1 else "U")]
                g = grandeurs(paires(mesure, series[rang][genre]))
                v = verdicts(g)
                lignes.append({"scenario": nom, "niveau": nom_niveau, "grandeur": etiquette, **{
                    k: (round(x, 3) if isinstance(x, float) else x) for k, x in g.items()},
                    **{f"tient {k}": ok for k, (_t, ok) in v.items()}})
                if genre == 0 and nom != avec_verdict:
                    continue
                marque = "" if nom == avec_verdict and genre == 1 else " (sans verdict)"
                print(f"  {nom} / {nom_niveau} / {etiquette}{marque} : "
                      + " ; ".join(f"{t}{'' if marque else (' tient' if ok else ' NE TIENT PAS')}"
                                   for t, ok in v.values()))
    with open(sortie / "ecarts.csv", "w", newline="", encoding="utf-8") as flux:
        ecrit = csv.DictWriter(flux, fieldnames=list(lignes[0]))
        ecrit.writeheader()
        ecrit.writerows(lignes)
    print(f"  écrit : {sortie / 'ecarts.csv'}")


def mesures_de(dossier: Path, maison: str = "West") -> dict:
    bg = em.lire_csv_2021(dossier / "dl2021" / f"{maison}_BG_hourly.csv")
    at = em.lire_csv_2021(dossier / "dl2021" / f"{maison}_AT_hourly.csv")
    rendu = {}
    for _rang, nom in NIVEAUX:
        rendu[(nom, "BG")] = (bg["dates"], em.niveau(bg, maison, nom, "BG"))
        rendu[(nom, "U")] = (at["dates"], em.niveau(at, maison, nom, "U"))
    return rendu


def debits_east(dossier_du_calcul: Path) -> None:
    """Le débit calculé des fenêtres de l'étage de l'East (la zone de l'étage : ses 3 chambres) face au traceur."""
    import sqlite3

    sql = next(dossier_du_calcul.glob("*/eplusout.sql"))
    with sqlite3.connect(sql) as base:
        lignes = base.execute(
            "SELECT t.Month, t.Day, t.Hour, d.Value FROM ReportData d JOIN ReportDataDictionary r "
            "ON d.ReportDataDictionaryIndex = r.ReportDataDictionaryIndex JOIN Time t ON d.TimeIndex = t.TimeIndex "
            "WHERE r.Name = 'Zone Ventilation Standard Density Volume Flow Rate' AND r.KeyValue LIKE '%NIVEAU_1' "
            "AND t.EnvironmentPeriodIndex = (SELECT MAX(EnvironmentPeriodIndex) FROM Time)").fetchall()
    par_fin = {dt.datetime(2021, m, j) + dt.timedelta(hours=h): v for m, j, h, v in lignes}   # fin d'heure, UTC
    print("\n  maison East, étage : débit des fenêtres des 3 chambres, calculé contre traceur (sans verdict)")
    for nom, debut, fin, avant, arriere, petite in TRACEUR_EAST:
        a, b = debut - dt.timedelta(hours=1), fin - dt.timedelta(hours=1)        # en temps universel
        poids, total = 0.0, 0.0
        t = a.replace(minute=0)
        while t < b:
            recouvre = (min(b, t + dt.timedelta(hours=1)) - max(a, t)).total_seconds()
            if recouvre > 0:
                poids += recouvre
                total += recouvre * par_fin[t + dt.timedelta(hours=1)]
            t += dt.timedelta(hours=1)
        calcule = total / poids * 1000.0
        mesure = avant + arriere + (petite or 0.0)
        quoi = "3 chambres" if petite is not None else "grande et arrière seules, la petite non mesurée"
        print(f"    {nom} : calculé {calcule:.1f} l/s ; traceur {mesure:.1f} l/s ({quoi}) ; rapport {calcule / mesure:.2f}")


# --------------------------------------------------------------------------------------------------------------
def main(argv) -> int:
    global RELIRE
    couper_le_reseau()
    RELIRE = "--relire" in argv
    arguments = [a for a in argv if not a.startswith("--")]
    sortie = Path(arguments[0]) if arguments else Path("etes_calcul")
    dossier = em.DOSSIER_DEFAUT
    for nom in (em.EPW_BASE, em.EPW_SOIR_COMBLE, "dl2021/West_BG_hourly.csv"):
        if not (dossier / nom).exists():
            print(f"{dossier / nom} manque : jouer d'abord verification/etes_mesures.py (données : DOI {em.DOI_2021}).",
                  file=sys.stderr)
            return 1
    declarer()
    print("Les étés mesurés de Loughborough, le calcul de la maison West (2021)")
    print("  ce que le script ajoute à l'étude (plan, partie 4) :")
    for ligne in AJOUTS:
        print(f"    {ligne}")
    CONDITIONS.update(conditions_mesurees(dossier))
    for cle, (serie, n) in CONDITIONS.items():
        ete = serie[rang_utc(DEBUT_VERDICT):rang_utc(FIN_VERDICT)]
        print(f"  condition {cle} : {n} heures mesurées, période du verdict de {min(ete):.1f} à {max(ete):.1f} °C")
    mesures = mesures_de(dossier)

    texte = _texte_de_l_etude(dossier / em.EPW_BASE)
    variantes = {"base": {}}
    if "--sans-variantes" not in argv:
        variantes.update({
            "mitoyen sans echange": {"mitoyen": "sans_echange"},
            "infiltration 0,77": {"infiltration_l_s": 0.77 * VOLUME_DES_AUTEURS_M3 / 3.6},
            "infiltration 1,07": {"infiltration_l_s": 1.07 * VOLUME_DES_AUTEURS_M3 / 3.6},
            "sans masques": {"masques": False}})
    print(f"\n  calcul : {', '.join(variantes)}")
    calculs = calculer(avec_les_scenarios(lire_l_etude(texte, sortie / "etudes", "west"), variantes), sortie / "west")
    if "--sans-variantes" not in argv:
        print("\n  calcul : comble calculé")
        e = lire_l_etude(etude_comble_calcule(texte), sortie / "etudes", "west_comble")
        calculs.update(calculer(avec_les_scenarios(e, {"comble calcule": {"comble": "calcule"}}), sortie / "comble"))
        print("\n  calcul : soir comblé")
        e = lire_l_etude(_texte_de_l_etude(dossier / em.EPW_SOIR_COMBLE), sortie / "etudes", "west_soir")
        calculs.update(calculer(avec_les_scenarios(e, {"soir comble": {}}), sortie / "soir"))
        u, r = resistance_du_vide_sanitaire()
        print(f"\n  calcul : vide sanitaire (diagnostic) : plancher bas U {u:.2f} W/m².K, {r:.2f} m².K/W ajoutés")
        e = lire_l_etude(etude_vide_sanitaire(texte), sortie / "etudes", "west_vide")
        calculs.update(calculer(avec_les_scenarios(e, {"vide sanitaire": {}}), sortie / "vide"))
    juger(mesures, calculs, sortie)
    if "--east" in argv:
        print("\n  calcul : maison East, sans verdict")
        SERIES_EAST.update(series_east(dossier))
        e = lire_l_etude(etude_east(texte), sortie / "etudes", "east")
        calcul_east = calculer(avec_les_scenarios(e, {"east": {"maison": "East"}}), sortie / "east")
        (sortie / "e").mkdir(exist_ok=True)
        juger(mesures_de(dossier, "East"), calcul_east, sortie / "e", avec_verdict="")
        debits_east(sortie / "east")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

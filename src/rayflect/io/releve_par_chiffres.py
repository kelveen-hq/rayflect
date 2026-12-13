"""Le relevé d'un bâtiment décrit par quelques chiffres, sans maquette ni plan.

Au début d'un projet il n'y a pas encore de maquette : il y a une emprise, un nombre de niveaux et une idée du
vitrage de chaque façade. C'est aussi ce que sait donner un autre logiciel qui ne connaît le bâtiment que par
ses grandeurs. Ce module en fait le même relevé que la lecture d'une maquette IFC ou d'un plan DXF, et toute
la suite de la chaîne s'en sert de la même façon.

LE BÂTIMENT EST UN PAVÉ. Son plan est un rectangle de `longueur_m` par `largeur_m`, répété sur `niveaux`
niveaux. La façade « avant » est un des 2 grands côtés ; `azimut_avant_deg` dit vers où elle regarde (180 :
plein sud). Les 3 autres en découlent.

LE VITRAGE SE DONNE PAR ORIENTATION, en mètres carrés pour tout le bâtiment : `{"S": 60, "N": 30}`. Il est
réparti également entre les niveaux, en baies de `largeur_de_baie_m` environ, régulièrement espacées. Quand
la façade est trop courte pour les loger, elles deviennent un bandeau ; quand le bandeau lui-même ne suffit
pas, l'aire est plafonnée et le relevé le dit dans ses manques.

OU LES BAIES SE DONNENT UNE PAR UNE (`baie`, la liste [[batiment.baie]] d'une étude) : orientation, niveau,
largeur et hauteur (ou l'aire seule, à la hauteur de baie commune), allège, position le long de la façade, nombre,
et au besoin leur vitrage propre (u_vitrage, g_vitrage, rapportés à la baie entière, cadre compris). Une orientation
qui a des baies données n'a qu'elles : `vitrage_m2` ne la décrit plus, et la donner aussi est refusé. Les autres
orientations gardent `vitrage_m2`. Les baies données sans position sont réparties régulièrement sur leur façade, à
leur niveau ; avec une position, elles sont posées où elle le dit. Une baie qui sort de son mur, ou qui en chevauche
une autre, est refusée : elle ne serait pas posée telle qu'elle est donnée.

LES NIVEAUX PEUVENT AVOIR CHACUN LEUR HAUTEUR (`hauteurs_d_etage_m = [3.18, 2.8]`, du bas vers le haut, à la place
de `hauteur_d_etage_m`). LE TOIT PEUT ÊTRE À 2 PANS (`toit = {"pente_deg": 30, "faitage": "longueur",
"hauteur_d_egout_m": 0.6}`) : le dernier niveau devient alors des combles chauffés sous les rampants, un seul volume
dont la coupe est un pentagone (un triangle sans mur d'égout), avec ses 2 pignons et ses 2 murs d'égout ; sa
hauteur vient du toit, et `hauteurs_d_etage_m` ne donne que les niveaux du dessous. Le faîtage suit la longueur ou
la largeur ; les murs d'égout sont ceux qui lui sont parallèles. Pas de débord de toit (son ombre se donne par une
casquette). Les combles n'ont que leurs baies données : les baies de leurs pignons et de leurs murs d'égout, contrôlées
sous le rampant, et les châssis de toit (`paroi = "toit"`), posés dans le pan qui regarde vers leur orientation. Une
pente nulle donne un toit plat à la hauteur d'égout : le même pavé qu'avec une hauteur de plus.

UN NIVEAU PEUT NE PAS ÊTRE CHAUFFÉ (`niveaux_non_chauffes = [0]` : un atelier sous des bureaux), et UNE
FAÇADE PEUT ÊTRE MITOYENNE (`mitoyennes = ["E"]`) : elle touche un voisin et n'échange pas avec le dehors.

Ce qu'un pavé ne dit pas reste à demander : les décrochés du plan, les étages différents les uns des autres,
la position de chaque baie. Le relevé l'écrit, pour que le résultat ne soit pas lu comme celui d'une maquette.
"""

from __future__ import annotations

import math
from typing import Dict, Optional, Sequence, Tuple

from rayflect.io.releve import Baie, Niveau, Releve, SECTEURS, _azimut, secteur

MARGE_M = 0.10                  # entre 2 baies, et entre une baie et le bord de sa façade
HAUTEUR_SOUS_PLAFOND_MIN_M = 0.10


class ChiffresInvalides(ValueError):
    """Les chiffres ne décrivent pas un bâtiment : le message dit lequel corriger."""


def _positif(nom: str, valeur) -> float:
    if isinstance(valeur, bool) or not isinstance(valeur, (int, float)) or valeur <= 0:
        raise ChiffresInvalides(f"{nom} : {valeur!r} n'est pas une grandeur positive")
    return float(valeur)


def repartir(aire_m2: float, etendue_m: float, hauteur_d_etage_m: float, allege_m: float = 1.0,
             hauteur_de_baie_m: float = 1.4, largeur_de_baie_m: float = 1.5) -> Tuple[int, float, float, float, bool]:
    """Comment loger `aire_m2` de vitrage sur une façade de `etendue_m`, à un niveau.

    Rend (nombre de baies, largeur, hauteur, allège, vrai si l'aire a dû être plafonnée). Des baies de
    `largeur_de_baie_m` environ, régulièrement espacées ; un bandeau sur toute la façade quand elles ne tiennent
    pas côte à côte, plus haut s'il le faut ; l'aire plafonnée quand le bandeau lui-même ne suffit pas.
    """
    haut, allege = hauteur_de_baie_m, float(allege_m)
    nombre = max(1, math.ceil(aire_m2 / (largeur_de_baie_m * haut)))
    large = aire_m2 / (nombre * haut)
    plafonnee = False
    if nombre * large + (nombre + 1) * MARGE_M > etendue_m:
        nombre, large = 1, etendue_m - 2 * MARGE_M
        haut = aire_m2 / large
        libre = hauteur_d_etage_m - HAUTEUR_SOUS_PLAFOND_MIN_M
        if allege + haut > libre:
            allege = max(MARGE_M, libre - haut)
        if allege + haut > libre:
            haut = libre - allege
            plafonnee = True
    return nombre, large, haut, allege, plafonnee


# Une baie donnée une par une : ses clés. `paroi` : « mur » (le défaut) ou « toit », un châssis dans un pan du toit en
# pente, désigné par l'orientation vers laquelle il regarde ; sa hauteur se mesure dans la pente, son allège depuis
# l'égout le long du rampant, sa position le long de l'égout.
CLES_DE_BAIE = ("nom", "orientation", "niveau", "largeur_m", "hauteur_m", "aire_m2", "allege_m", "position_m", "nombre",
                "u_vitrage", "g_vitrage", "paroi")
PAROIS_DES_BAIES = ("mur", "toit")
MARGE_AU_MUR_M = 0.05           # celle de la pose dans le modèle (releve_vers_honeybee.MARGE_M)


def _nombre(fiche: dict, cle: str, ou: str, positif: bool = True) -> Optional[float]:
    valeur = fiche.get(cle)
    if valeur is None:
        return None
    if isinstance(valeur, bool) or not isinstance(valeur, (int, float)) or not math.isfinite(valeur) or (
            valeur <= 0 if positif else valeur < 0):
        raise ChiffresInvalides(f"{ou}, {cle} : {valeur!r} ; un nombre {'positif' if positif else 'positif ou nul'}")
    return float(valeur)


def baies_donnees(baie: Sequence[dict], niveaux: int, hauteur_d_etage_m, allege_m: float = 1.0,
                  hauteur_de_baie_m: float = 1.4, sous_le_toit: Optional[int] = None) -> list:
    """Les baies données une par une, lues et contrôlées : une fiche par baie, `nombre` déplié, chacune avec
    (nom, orientation, rang du niveau, largeur, hauteur, allège, position ou None, u_vitrage, g_vitrage, paroi).
    `hauteur_d_etage_m` : une hauteur, ou une par niveau. `sous_le_toit` : le rang des combles sous un toit en pente,
    dont les murs se contrôlent sur leur profil (dans `lire`). Lève `ChiffresInvalides` avec ce qu'il faut corriger."""
    hauteurs = (list(hauteur_d_etage_m) if isinstance(hauteur_d_etage_m, (list, tuple))
                else [float(hauteur_d_etage_m)] * niveaux)
    if isinstance(baie, (str, bytes, dict)):
        raise ChiffresInvalides("baie : une liste de tables [[batiment.baie]]")
    lues, noms = [], set()
    for k, fiche in enumerate(baie):
        if not isinstance(fiche, dict):
            raise ChiffresInvalides(f"baie {k + 1} : {fiche!r} ; une table [[batiment.baie]]")
        ou = f"baie « {fiche.get('nom', k + 1)} »"
        inconnues = sorted(set(fiche) - set(CLES_DE_BAIE))
        if inconnues:
            raise ChiffresInvalides(f"{ou} : clés inconnues : {', '.join(inconnues)} ; connues : {', '.join(CLES_DE_BAIE)}")
        paroi = fiche.get("paroi", "mur")
        if paroi not in PAROIS_DES_BAIES:
            raise ChiffresInvalides(f"{ou}, paroi : « {paroi} » ; connues : {', '.join(PAROIS_DES_BAIES)}")
        if paroi == "toit" and sous_le_toit is None:
            raise ChiffresInvalides(f"{ou} : une baie de toit demande un toit en pente ([batiment.toit] pente_deg)")
        orientation = fiche.get("orientation")
        if orientation not in SECTEURS:
            raise ChiffresInvalides(f"{ou}, orientation : {orientation!r} ; connues : {', '.join(SECTEURS)}")
        rang = fiche.get("niveau", 0 if niveaux == 1 else sous_le_toit if paroi == "toit" else None)
        if rang is None:
            raise ChiffresInvalides(f"{ou} : niveau à donner (le rang, 0 pour le plus bas), le bâtiment en a {niveaux}")
        if isinstance(rang, bool) or not isinstance(rang, int) or not 0 <= rang < niveaux:
            raise ChiffresInvalides(f"{ou}, niveau : {rang!r} ; un rang de 0 à {niveaux - 1}")
        large, haut, aire = (_nombre(fiche, c, ou) for c in ("largeur_m", "hauteur_m", "aire_m2"))
        if aire is not None:
            if large is not None and haut is not None:
                raise ChiffresInvalides(f"{ou} : largeur_m et hauteur_m, ou aire_m2 : pas les 3")
            haut = haut if haut is not None else (aire / large if large is not None else hauteur_de_baie_m)
            large = aire / haut
        elif large is None or haut is None:
            raise ChiffresInvalides(f"{ou} : donner largeur_m et hauteur_m, ou aire_m2")
        allege = _nombre(fiche, "allege_m", ou, positif=False)
        allege = float(allege_m) if allege is None and paroi == "mur" else allege
        position = _nombre(fiche, "position_m", ou, positif=False)
        nombre = fiche.get("nombre", 1)
        if isinstance(nombre, bool) or not isinstance(nombre, int) or nombre < 1:
            raise ChiffresInvalides(f"{ou}, nombre : {nombre!r} ; un nombre entier de baies, 1 au moins")
        if position is not None and nombre > 1:
            raise ChiffresInvalides(f"{ou} : une position vaut pour une baie ; en donner une table chacune")
        u = _nombre(fiche, "u_vitrage", ou)
        g = _nombre(fiche, "g_vitrage", ou)
        if g is not None and g >= 1:
            raise ChiffresInvalides(f"{ou}, g_vitrage : {g:g} ; un facteur solaire est inférieur à 1")
        if paroi == "toit" and rang != sous_le_toit:
            raise ChiffresInvalides(f"{ou} : une baie de toit est au niveau des combles, le rang {sous_le_toit}")
        if paroi == "mur" and rang != sous_le_toit and (
                allege + haut > hauteurs[rang] - MARGE_AU_MUR_M or allege < MARGE_AU_MUR_M - 1e-9):
            raise ChiffresInvalides(f"{ou} : allège {allege:g} m et hauteur {haut:g} m ne tiennent pas dans un étage de "
                                    f"{hauteurs[rang]:g} m (marge de {MARGE_AU_MUR_M:g} m en bas et en haut)")
        nom = str(fiche.get("nom") or f"baie {orientation} niveau {rang} {k + 1}")
        for j in range(nombre):
            nom_j = nom if nombre == 1 else f"{nom} {j + 1}"
            if nom_j in noms:
                raise ChiffresInvalides(f"2 baies s'appellent « {nom_j} » : un nom par baie, il sert à la viser")
            noms.add(nom_j)
            lues.append((nom_j, orientation, rang, large, haut, allege, position, u, g, paroi))
    return lues


def _placer(baies: list, etendue_m: float, profil=None) -> list:
    """Les baies données d'une façade, à un niveau : (nom, orientation, rang, largeur, hauteur, allège, bord gauche vu
    du dehors). Celles sans position se répartissent régulièrement dans ce que les autres laissent libre."""
    placees, libres = [], []
    for d in baies:
        (placees if d[6] is not None else libres).append(d)
    rendu = [(d[0], d[1], d[2], d[3], d[4], d[5], d[6]) for d in placees]
    if libres:
        if placees:
            raise ChiffresInvalides(f"façade {baies[0][1]}, niveau {baies[0][2]} : des baies avec position_m et d'autres "
                                    f"sans ; donner la position de toutes, ou d'aucune")
        pas = etendue_m / len(libres)
        rendu = [(d[0], d[1], d[2], d[3], d[4], d[5], (k + 0.5) * pas - d[3] / 2.0) for k, d in enumerate(libres)]
    rendu.sort(key=lambda b: b[6])
    for b in rendu:
        if b[6] < MARGE_AU_MUR_M - 1e-9 or b[6] + b[3] > etendue_m - MARGE_AU_MUR_M + 1e-9:
            raise ChiffresInvalides(f"baie « {b[0]} » : de {b[6]:g} à {b[6] + b[3]:g} m le long d'une façade de "
                                    f"{etendue_m:g} m ; elle sort du mur (marge de {MARGE_AU_MUR_M:g} m)")
        if profil is not None:
            plus_bas = min(profil(b[6]), profil(b[6] + b[3]))      # le profil est un toit : il est au plus bas aux bouts
            if b[5] < MARGE_AU_MUR_M - 1e-9 or b[5] + b[4] > plus_bas - MARGE_AU_MUR_M + 1e-9:
                raise ChiffresInvalides(f"baie « {b[0]} » : de {b[5]:g} à {b[5] + b[4]:g} m de haut, sous un mur qui ne "
                                        f"fait que {plus_bas:.2f} m à ses bords (marge de {MARGE_AU_MUR_M:g} m) ; elle "
                                        f"sort du mur")
    for k, a in enumerate(rendu):
        for b in rendu[k + 1:]:
            if a[6] < b[6] + b[3] - 1e-9 and b[6] < a[6] + a[3] - 1e-9 and a[5] < b[5] + b[4] and b[5] < a[5] + a[4]:
                raise ChiffresInvalides(f"baies « {a[0]} » et « {b[0]} » : elles se chevauchent sur leur façade")
    return rendu


CLES_DU_TOIT = ("pente_deg", "faitage", "hauteur_d_egout_m", "debord_m")
PENTE_MAX_DEG = 60.0            # au-delà, Honeybee prend le pan pour un mur (son angle de toit par défaut, 60°)


def lire_le_toit(toit: Optional[dict], longueur: float, largeur: float, niveaux: int) -> Optional[dict]:
    """Le toit à 2 pans de [batiment.toit], contrôlé, ou None : {"pente_deg", "faitage" (axe « x » ou « y » du plan),
    "le_long" (longueur ou largeur), "egout_m", "faite_m", "portee_m" (d'un égout à l'autre), "rampant_m"}."""
    if toit is None:
        return None
    if not isinstance(toit, dict):
        raise ChiffresInvalides("toit : une table [batiment.toit]")
    inconnues = sorted(set(toit) - set(CLES_DU_TOIT))
    if inconnues:
        raise ChiffresInvalides(f"toit : clés inconnues : {', '.join(inconnues)} ; connues : {', '.join(CLES_DU_TOIT)}")
    if toit.get("debord_m"):
        raise ChiffresInvalides("toit, debord_m : le débord n'est pas encore posé (son ombre se donne par une casquette "
                                "sur les baies du dernier niveau) ; retirer debord_m")
    pente = toit.get("pente_deg")
    if isinstance(pente, bool) or not isinstance(pente, (int, float)) or not 0.0 <= pente < PENTE_MAX_DEG:
        raise ChiffresInvalides(f"toit, pente_deg : {pente!r} ; un angle de 0 à moins de {PENTE_MAX_DEG:g}°")
    faitage = toit.get("faitage", "longueur")
    if faitage not in ("longueur", "largeur"):
        raise ChiffresInvalides(f"toit, faitage : {faitage!r} ; « longueur » (le faîtage le long de longueur_m) ou "
                                f"« largeur »")
    egout = toit.get("hauteur_d_egout_m", 0.0)
    if isinstance(egout, bool) or not isinstance(egout, (int, float)) or egout < 0:
        raise ChiffresInvalides(f"toit, hauteur_d_egout_m : {egout!r} ; une hauteur, 0 ou plus (0 : le rampant part "
                                f"du plancher des combles)")
    if pente == 0 and egout <= 0:
        raise ChiffresInvalides("toit : une pente nulle demande une hauteur d'égout, la hauteur du dernier niveau")
    portee = largeur if faitage == "longueur" else longueur
    demi = portee / 2.0
    return {"pente_deg": float(pente), "faitage": "x" if faitage == "longueur" else "y", "le_long": faitage,
            "egout_m": float(egout), "faite_m": float(egout) + demi * math.tan(math.radians(pente)),
            "portee_m": portee, "rampant_m": demi / math.cos(math.radians(pente))}


def _hauteurs(liste, hauteur: Optional[float], combien: int) -> list:
    """La hauteur de chaque niveau sous le toit : la liste donnée, ou la même pour tous."""
    if liste is None:
        return [3.0 if hauteur is None else hauteur] * combien
    if hauteur is not None:
        raise ChiffresInvalides("hauteur_d_etage_m et hauteurs_d_etage_m : l'un ou l'autre")
    if isinstance(liste, (str, bytes, dict)) or len(liste) != combien:
        raise ChiffresInvalides(f"hauteurs_d_etage_m : {combien} hauteurs attendues, une par niveau"
                                + (" sous les combles (la hauteur des combles vient du toit)" if combien else ""))
    return [_positif(f"hauteurs_d_etage_m[{k}]", h) for k, h in enumerate(liste)]


def _cote_d_egout(pans: dict, nom_cote: str) -> bool:
    return (nom_cote in ("avant", "arriere")) == (pans["faitage"] == "x")


def _profil(pans: dict, nom_cote: str, etendue: float):
    """La hauteur d'un mur des combles le long de sa façade, depuis le plancher : l'égout, ou le pignon."""
    if _cote_d_egout(pans, nom_cote) or pans["pente_deg"] == 0:
        return lambda _t: pans["egout_m"]
    pente = math.tan(math.radians(pans["pente_deg"]))
    return lambda t: pans["egout_m"] + min(max(t, 0.0), max(etendue - t, 0.0)) * pente


def _baies_de_toit(donnees: list, pans: dict, cotes, regards: dict, nord, plancher: float, niveau: str,
                   premier: int) -> list:
    """Les châssis de toit : chacun dans le pan qui regarde vers son orientation, placé le long de l'égout et dans la
    pente (son allège : la distance le long du rampant depuis l'égout ; au milieu du rampant sans elle)."""
    if pans["pente_deg"] == 0:
        raise ChiffresInvalides("baie de toit : le toit est plat (pente nulle) ; une baie de toit demande un pan")
    egouts = {regards[c[0]]: c for c in cotes if _cote_d_egout(pans, c[0])}
    rendu = []
    for orientation in sorted({d[1] for d in donnees}):
        if orientation not in egouts:
            raise ChiffresInvalides(f"baie de toit vers {orientation} : les pans regardent vers {', '.join(sorted(egouts))}")
        nom_cote, normale, etendue, point = egouts[orientation]
        ici = [d[:5] + ((pans["rampant_m"] - d[4]) / 2.0 if d[5] is None else d[5],) + d[6:]
               for d in donnees if d[1] == orientation]
        cos_p, sin_p = math.cos(math.radians(pans["pente_deg"])), math.sin(math.radians(pans["pente_deg"]))
        z_egout = plancher + pans["egout_m"]
        azimut = _azimut(normale, nord)
        for nom_baie, cote, _r, large, haut, s0, gauche in _placer(ici, etendue, lambda _t: pans["rampant_m"]):
            d = next(d for d in ici if d[0] == nom_baie)

            def coin(u, s, _p=point, _n=normale):
                x, y = _p(u)
                return (x - _n[0] * s * cos_p, y - _n[1] * s * cos_p, z_egout + s * sin_p)
            coins = (coin(gauche, s0), coin(gauche + large, s0), coin(gauche + large, s0 + haut), coin(gauche, s0 + haut))
            centre = tuple(sum(c[i] for c in coins) / 4.0 for i in range(3))
            rendu.append(Baie(
                identifiant=f"baie_toit_{nom_cote}_{premier + len(rendu)}", nom=nom_baie, niveau=niveau,
                largeur_m=round(large, 3), hauteur_m=round(haut, 3), aire_m2=round(large * haut, 3), allege_m=round(s0, 3),
                azimut_deg=round(azimut, 1), secteur=cote, inclinaison_deg=pans["pente_deg"], centre_m=centre,
                normale_xy=normale, z_bas_m=coins[0][2], z_haut_m=coins[2][2], mur=None, mur_exterieur=True,
                taille_declaree_m=None, donnee=True, u_vitrage=d[7], g_vitrage=d[8], coins_m=coins))
    return rendu


def baies_du_batiment(batiment: dict) -> list:
    """Les baies données d'une table [batiment] (voir baies_donnees), sans construire le relevé."""
    niveaux = batiment.get("niveaux", 1)
    niveaux = niveaux if isinstance(niveaux, int) and not isinstance(niveaux, bool) and niveaux >= 1 else 1
    pans = lire_le_toit(batiment.get("toit"), float(batiment.get("longueur_m", 1.0)),
                        float(batiment.get("largeur_m", 1.0)), niveaux)
    hauteur = batiment.get("hauteur_d_etage_m")
    hauteurs = _hauteurs(batiment.get("hauteurs_d_etage_m"), None if hauteur is None else float(hauteur),
                         niveaux - (1 if pans is not None else 0))
    if pans is not None:
        hauteurs.append(pans["faite_m"])
    return baies_donnees(batiment.get("baie", ()), niveaux, hauteurs, batiment.get("allege_m", 1.0),
                         batiment.get("hauteur_de_baie_m", 1.4), niveaux - 1 if pans is not None else None)


def lire(longueur_m: float, largeur_m: float, niveaux: int = 1, hauteur_d_etage_m: Optional[float] = None,
         azimut_avant_deg: float = 180.0, vitrage_m2: Optional[Dict[str, float]] = None,
         allege_m: float = 1.0, hauteur_de_baie_m: float = 1.4, largeur_de_baie_m: float = 1.5,
         latitude: Optional[float] = None, longitude: Optional[float] = None, nom: str = "bâtiment",
         niveaux_non_chauffes: Sequence[int] = (), mitoyennes: Sequence[str] = (), baie: Sequence[dict] = (),
         hauteurs_d_etage_m: Optional[Sequence[float]] = None, toit: Optional[dict] = None) -> Releve:
    """Le relevé d'un pavé. Lève `ChiffresInvalides` quand un chiffre ne peut pas être celui d'un bâtiment."""
    longueur, largeur = _positif("longueur_m", longueur_m), _positif("largeur_m", largeur_m)
    hauteur = None if hauteur_d_etage_m is None else _positif("hauteur_d_etage_m", hauteur_d_etage_m)
    haut_de_baie, large_de_baie = _positif("hauteur_de_baie_m", hauteur_de_baie_m), _positif(
        "largeur_de_baie_m", largeur_de_baie_m)
    if isinstance(niveaux, bool) or not isinstance(niveaux, int) or niveaux < 1:
        raise ChiffresInvalides(f"niveaux : {niveaux!r} n'est pas un nombre entier de niveaux")
    if isinstance(allege_m, bool) or not isinstance(allege_m, (int, float)) or allege_m < 0:
        raise ChiffresInvalides(f"allege_m : {allege_m!r} n'est pas une hauteur d'allège")
    pans = lire_le_toit(toit, longueur, largeur, niveaux)
    sous_le_toit = niveaux - 1 if pans is not None else None
    hauteurs = _hauteurs(hauteurs_d_etage_m, hauteur, niveaux - (1 if pans is not None else 0))
    if pans is not None:
        hauteurs.append(pans["faite_m"])
    vitrage = dict(vitrage_m2 or {})
    inconnues = [c for c in vitrage if c not in SECTEURS]
    if inconnues:
        raise ChiffresInvalides(f"vitrage_m2 : orientation inconnue {', '.join(inconnues)}. "
                                f"Connues : {', '.join(SECTEURS)}")
    for cote, aire in vitrage.items():
        if isinstance(aire, bool) or not isinstance(aire, (int, float)) or aire < 0:
            raise ChiffresInvalides(f"vitrage_m2.{cote} : {aire!r} n'est pas une aire")

    # Le plan : un rectangle posé sur les axes, l'avant le long de y = 0. Le nord est tourné pour que l'avant
    # regarde vers `azimut_avant_deg`.
    nord_deg = (180.0 - float(azimut_avant_deg)) % 360.0
    nord = (math.sin(math.radians(nord_deg)), math.cos(math.radians(nord_deg)))
    cotes = [
        ("avant", (0.0, -1.0), longueur, lambda t: (t, 0.0)),
        ("droite", (1.0, 0.0), largeur, lambda t: (longueur, t)),
        ("arriere", (0.0, 1.0), longueur, lambda t: (longueur - t, largeur)),
        ("gauche", (-1.0, 0.0), largeur, lambda t: (0.0, largeur - t)),
    ]
    regards = {nom_cote: secteur(_azimut(normale, nord)) for nom_cote, normale, _l, _p in cotes}
    manques = [
        "bâtiment décrit par ses chiffres : plan rectangulaire, niveaux identiques, baies réparties "
        "régulièrement ; à remplacer par une maquette ou un plan dès qu'il y en a un",
    ]
    if pans is not None and pans["pente_deg"] == 0:
        manques.append(f"toit plat (pente nulle) : le dernier niveau fait {pans['egout_m']:g} m")
    elif pans is not None:
        manques.append(f"toit à 2 pans de {pans['pente_deg']:g}°, faîtage le long de la {pans['le_long']}, égout à "
                       f"{pans['egout_m']:g} m du plancher des combles, faîte à {pans['faite_m']:.2f} m ; sans débord, "
                       f"les combles chauffés sous les rampants")
    sans_facade = sorted(set(vitrage) - set(regards.values()))
    if sans_facade:
        raise ChiffresInvalides(
            f"vitrage_m2 : aucune façade ne regarde vers {', '.join(sans_facade)}. Avec azimut_avant_deg = "
            f"{azimut_avant_deg:g}, les façades regardent vers {', '.join(regards[c] for c, *_r in cotes)}")
    if latitude is None or longitude is None:
        manques.append("position du site absente : adresse à demander")
    if isinstance(niveaux_non_chauffes, (str, bytes)) or any(
            isinstance(r, bool) or not isinstance(r, int) or not 0 <= r < niveaux for r in niveaux_non_chauffes):
        raise ChiffresInvalides(f"niveaux_non_chauffes : des rangs de niveau, de 0 à {niveaux - 1}")
    if isinstance(mitoyennes, (str, bytes)):
        raise ChiffresInvalides("mitoyennes : une liste d'orientations, par exemple [\"E\"]")
    inconnues = sorted(set(mitoyennes) - set(regards.values()))
    if inconnues:
        raise ChiffresInvalides(f"mitoyennes : aucune façade ne regarde vers {', '.join(inconnues)}. Les façades "
                                f"regardent vers {', '.join(regards[c] for c, *_r in cotes)}")
    donnees = baies_donnees(baie, niveaux, hauteurs, allege_m, haut_de_baie, sous_le_toit)
    par_les_baies = {d[1] for d in donnees if d[9] == "mur"}
    doubles = sorted(par_les_baies & set(vitrage))
    if doubles:
        raise ChiffresInvalides(f"vitrage_m2.{', vitrage_m2.'.join(doubles)} et des baies données sur la même orientation : "
                                f"une orientation qui a des baies données n'a qu'elles ; retirer vitrage_m2.{doubles[0]}")
    sans_facade = sorted(par_les_baies - set(regards.values()))
    if sans_facade:
        raise ChiffresInvalides(f"baie : aucune façade ne regarde vers {', '.join(sans_facade)}. Les façades regardent "
                                f"vers {', '.join(regards[c] for c, *_r in cotes)}")
    vitrage.update({c: 1.0 for c in par_les_baies})    # pour le contrôle des mitoyennes qui suit
    vitrees = sorted(set(mitoyennes) & {c for c, aire in vitrage.items() if aire > 0})
    if vitrees:
        raise ChiffresInvalides(f"la façade {', '.join(vitrees)} est mitoyenne : elle ne porte pas de vitrage")
    mitoyens = [(point(0.0), point(etendue)) for nom_cote, _n, etendue, point in cotes
                if regards[nom_cote] in mitoyennes]

    etages, baies = [], []
    au_mur = [d for d in donnees if d[9] == "mur"]
    en_pente = pans is not None and pans["pente_deg"] > 0
    sous_les_pans = niveaux - (1 if en_pente else 0)               # les niveaux où va le vitrage par orientation
    for rang in range(niveaux):
        plancher = sum(hauteurs[:rang])
        hauteur_ici = hauteurs[rang]
        nom_du_niveau = f"niveau {rang}"
        du_niveau = 0
        combles = pans is not None and rang == sous_le_toit
        for nom_cote, normale, etendue, point in cotes:
            ici = [d for d in au_mur if d[1] == regards[nom_cote] and d[2] == rang]
            if ici:
                azimut = _azimut(normale, nord)
                profil = _profil(pans, nom_cote, etendue) if combles else None
                for nom_baie, cote, _r, large, haut, allege, gauche in _placer(ici, etendue, profil):
                    x, y = point(gauche + large / 2.0)
                    d = next(d for d in ici if d[0] == nom_baie)
                    baies.append(Baie(
                        identifiant=f"baie_{rang}_{nom_cote}_{len(baies)}", nom=nom_baie, niveau=nom_du_niveau,
                        largeur_m=round(large, 3), hauteur_m=round(haut, 3), aire_m2=round(large * haut, 3),
                        allege_m=round(allege, 3), azimut_deg=round(azimut, 1), secteur=cote, inclinaison_deg=90.0,
                        centre_m=(x, y, plancher + allege + haut / 2.0), normale_xy=normale, z_bas_m=plancher + allege,
                        z_haut_m=plancher + allege + haut, mur=None, mur_exterieur=True, taille_declaree_m=None,
                        donnee=True, u_vitrage=d[7], g_vitrage=d[8]))
                    du_niveau += 1
                continue
            if regards[nom_cote] in par_les_baies or (combles and en_pente):
                continue                    # les combles sous un toit en pente n'ont que leurs baies données
            aire = float(vitrage.get(regards[nom_cote], 0.0)) / sous_les_pans
            if aire <= 0:
                continue
            nombre, large, haut, allege, plafonnee = repartir(aire, etendue, hauteur_ici, allege_m, haut_de_baie,
                                                              large_de_baie)
            if plafonnee:
                manques.append(
                    f"façade {regards[nom_cote]}, niveau {rang} : {aire:g} m² de vitrage demandés, "
                    f"{large * haut:.1f} m² au plus ; l'aire est plafonnée")
            pas = etendue / nombre
            z_bas = plancher + allege
            azimut = _azimut(normale, nord)
            for k in range(nombre):
                x, y = point((k + 0.5) * pas)
                baies.append(Baie(
                    identifiant=f"baie_{rang}_{nom_cote}_{k}", nom=f"baie {regards[nom_cote]} {k + 1}",
                    niveau=nom_du_niveau, largeur_m=round(large, 3), hauteur_m=round(haut, 3),
                    aire_m2=round(large * haut, 3), allege_m=round(allege, 3), azimut_deg=round(azimut, 1),
                    secteur=regards[nom_cote], inclinaison_deg=90.0, centre_m=(x, y, z_bas + haut / 2.0),
                    normale_xy=normale, z_bas_m=z_bas, z_haut_m=z_bas + haut, mur=None, mur_exterieur=True,
                    taille_declaree_m=None))
                du_niveau += 1
        au_toit = [d for d in donnees if d[9] == "toit"]
        if combles and au_toit:
            de_toit = _baies_de_toit(au_toit, pans, cotes, regards, nord, plancher, nom_du_niveau, len(baies))
            baies += de_toit
            du_niveau += len(de_toit)
        etages.append(Niveau(
            nom=nom_du_niveau, altitude_m=plancher, n_baies=du_niveau, aire_espaces_m2=round(longueur * largeur, 2),
            emprise_m=[(0.0, 0.0), (longueur, 0.0), (longueur, largeur), (0.0, largeur)], plancher_m=plancher,
            plafond_m=plancher + hauteur_ici, aire_emprise_m2=round(longueur * largeur, 2),
            chauffe=rang not in niveaux_non_chauffes, toit=pans if combles and pans["pente_deg"] > 0 else None))
    return Releve(fichier=nom, schema="chiffres", logiciel="rayflect", latitude=latitude, longitude=longitude,
                  altitude_m=None, nord_deg=nord_deg, niveaux=etages, baies=baies, n_murs=4 * niveaux,
                  n_murs_exterieurs=(4 - len(mitoyens)) * niveaux, n_espaces=niveaux, manques=manques,
                  mitoyens_m=mitoyens)

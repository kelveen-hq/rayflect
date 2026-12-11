"""Le serveur MCP de Rayflect : un assistant lit un relevé, écrit une étude, la joue et lit son compte rendu.

    rayflect mcp mon_dossier          (demande pip install "rayflect[mcp]")

Le serveur parle par stdio, sur le poste : aucun port n'est ouvert. Il travaille dans UN dossier, donné au lancement,
et offre 4 outils :

    releve              lit une maquette IFC, des plans DXF, une emprise GeoJSON ou un bâtiment commun du dossier
    ecrire_etude        écrit un fichier d'étude (TOML) dans le dossier, contrôlé avant d'être écrit
    jouer_etude         lance le calcul d'une étude en arrière-plan, rend un identifiant
    etat_ou_resultats   l'avancement ; à la fin, le compte rendu : ce qui est à demander, les hypothèses, les chiffres

GARDE-FOUS. Tout chemin reçu est résolu (liens compris) et refusé s'il sort du dossier, de même que les fichiers
qu'une étude désigne (maquette, plans, météo, fichier d'un élément). Un fichier existant n'est jamais remplacé, et
les résultats d'une étude rejouée vont dans un nouveau dossier. Un seul calcul à la fois. Aucun outil n'appelle le
réseau de lui-même ; le cœur de Rayflect, lui, peut le faire pendant un calcul (l'année type de PVGIS quand l'étude
ne donne pas de fichier météo, le géocodage d'une adresse, les voisins). Une erreur revient à l'assistant en texte
clair, en français, qui dit quoi corriger ; jamais une trace Python.

LIMITE. Le calcul vit dans le processus du serveur : il n'y a pas de reprise, et une étude en cours est perdue si le
serveur s'arrête.
"""

from __future__ import annotations

import functools
import itertools
import json
import os
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

INSTALLER = 'pip install "rayflect[mcp]"'
MESSAGES_GARDES = 12                # [H] les derniers messages du calcul rendus avec l'avancement

CONSIGNES = (
    "Rayflect compare des choix de conception sur un bâtiment, heure par heure, avec EnergyPlus. Tout se passe dans "
    "un seul dossier de travail : les chemins sont relatifs à lui. L'ordre : releve (ce qui est lu et ce qui manque), "
    "ecrire_etude (un fichier TOML ; une clé inconnue est refusée avec la liste des clés connues), jouer_etude (rend "
    "un identifiant), puis etat_ou_resultats jusqu'à la fin du calcul. Dans le compte rendu, lire et rapporter "
    "d'abord ce qui est à demander et les hypothèses, avant les chiffres : ce qui manque se demande à l'utilisateur, "
    "il ne se remplit pas par une valeur inventée.")


class Refus(Exception):
    """Une demande refusée : le message dit quoi corriger."""


@dataclass
class Calcul:
    """Un calcul lancé par `jouer_etude`, suivi dans le processus du serveur."""
    identifiant: str
    etude: str                                  # le fichier d'étude, relatif au dossier
    sortie: Path
    debut: float = field(default_factory=time.time)
    fin: Optional[float] = None
    avancement: Any = None                      # le dernier `etude.Avancement` reçu
    messages: List[str] = field(default_factory=list)
    compte_rendu: Optional[str] = None
    erreur: Optional[str] = None

    @property
    def en_cours(self) -> bool:
        return self.fin is None


def _calculer(lue, sortie: Path, dire: Callable[[str], None], suivre: Callable[[Any], None]) -> str:
    """Joue l'étude comme `rayflect etude` et rend son compte rendu en texte."""
    from rayflect import etude

    if isinstance(lue.climat, list):
        rendus = etude.calculer_par_climat(lue, sortie, None, dire, suivre)
        return "\n\n".join([f"=== climat {nom} ===\n{etude.presenter(bilan)}" for nom, bilan in rendus.items()]
                           + [etude.comparer_les_climats(rendus)])
    return etude.presenter(etude.calculer(lue, sortie, dire, suivre))


def _en_clair(erreur: BaseException) -> str:
    """Une erreur du calcul dite à l'assistant : ce qui s'est passé et quoi faire, sans trace Python."""
    from rayflect import etude

    if isinstance(erreur, etude.EtudeInvalide):
        return f"étude non jouée : {erreur}. Corriger le fichier d'étude, l'écrire sous un autre nom, et le rejouer"
    if isinstance(erreur, ImportError):
        return (f"il manque un paquet Python au poste ({erreur.name or erreur}) : pip install \"rayflect[energyplus]\", "
                f"et \"rayflect[maquette]\" pour lire une maquette ou des plans")
    if isinstance(erreur, OSError):
        return (f"une donnée n'a pas pu être lue ou téléchargée ({type(erreur).__name__} : {erreur}). Sans réseau, "
                f"donner un fichier météo EPW du dossier par [lieu] meteo = \"fichier.epw\", le lieu par latitude et "
                f"longitude plutôt que par une adresse, et voisins = false")
    return (f"le calcul s'est arrêté sur une erreur inattendue ({type(erreur).__name__} : {erreur}). La signaler avec "
            f"le fichier d'étude ; rejouer la même étude par « rayflect etude » montre la trace complète")


class Atelier:
    """Les 4 outils, sur un dossier de travail. Sans rien du protocole MCP : les essais l'appellent directement."""

    def __init__(self, dossier, calculer: Callable[..., str] = _calculer) -> None:
        self.dossier = Path(dossier).resolve()
        if not self.dossier.is_dir():
            raise Refus(f"le dossier de travail {self.dossier} n'existe pas")
        self._calculer = calculer
        self._calculs: Dict[str, Calcul] = {}
        self._numeros = itertools.count(1)
        self._verrou = threading.Lock()

    # ── Les chemins ────────────────────────────────────────────────────────────
    def chemin(self, donne: str, quoi: str = "le fichier") -> Path:
        """`donne`, relatif au dossier, résolu (liens compris) ; refusé s'il en sort."""
        if not isinstance(donne, str) or not donne.strip():
            raise Refus(f"{quoi} : chemin vide ; donner un nom de fichier relatif au dossier de travail")
        brut = Path(donne.strip())
        if brut.is_absolute() or brut.drive or brut.root:
            raise Refus(f"{quoi} « {donne} » est un chemin absolu : donner un chemin relatif au dossier de travail")
        return self._garder(self.dossier / brut, donne, quoi)

    def _garder(self, chemin: Path, donne, quoi: str) -> Path:
        resolu = Path(chemin).resolve()
        racine = os.path.normcase(str(self.dossier))
        if os.path.commonpath([racine, os.path.normcase(str(resolu))]) != racine:
            raise Refus(f"{quoi} « {donne} » sort du dossier de travail (par « .. » ou par un lien) : seuls les fichiers "
                        f"du dossier sont lus et écrits")
        return resolu

    def relatif(self, chemin: Path) -> str:
        return Path(chemin).relative_to(self.dossier).as_posix()

    def _garder_l_etude(self, lue) -> List[str]:
        """Refuse une étude qui désigne un fichier hors du dossier ; rend ce qui manque encore dans le dossier."""
        fichiers = [("maquette", lue.maquette), ("[lieu] meteo", lue.meteo)]
        fichiers += [("[plan] etages", e) for e in lue.plan.get("etages", [])]
        fichiers += [(f"scénario « {s.nom} », fichier", Path(e.fichier)) for s in lue.scenarios for e in s.elements
                     if isinstance(getattr(e, "fichier", None), str)]
        absents = []
        for quoi, chemin in fichiers:
            if chemin is not None:
                self._garder(chemin, chemin, quoi)
                if not Path(chemin).exists():
                    absents.append(f"{quoi} : {self.relatif(Path(chemin).resolve())} n'est pas dans le dossier")
        return absents

    def _lire_l_etude(self, chemin: Path, texte: Optional[str] = None):
        from rayflect import etude

        try:
            return etude.lire(chemin, texte)
        except etude.EtudeInvalide as erreur:
            raise Refus(f"fichier d'étude : {erreur}") from erreur

    # ── Les outils ─────────────────────────────────────────────────────────────
    def releve(self, fichiers: List[str], batiment: Optional[str] = None, part_vitree: Optional[float] = None,
               sortie: Optional[str] = None) -> str:
        from rayflect import etude
        from rayflect.io import releve as releves

        if not fichiers:
            raise Refus("aucun fichier : une maquette IFC, des plans DXF du bas vers le haut, une emprise GeoJSON ou un "
                        "bâtiment commun JSON du dossier")
        chemins = [self.chemin(f, "le relevé") for f in fichiers]
        absents = [self.relatif(c) for c in chemins if not c.is_file()]
        if absents:
            raise Refus(f"introuvable dans le dossier : {', '.join(absents)}")
        try:
            from rayflect.io import depuis_geojson as dg

            if dg.est_un_geojson(chemins[0]):
                return self._releve_d_emprise(chemins, batiment, part_vitree, sortie)
            if sortie is not None:
                raise Refus("sortie ne vaut que pour une emprise GeoJSON : une maquette ou des plans se jouent tels quels")
            lu = etude.relever(etude.Etude(maquette=chemins[0], plan={"etages": chemins[1:]}))
        except ImportError as erreur:
            raise Refus(f"il manque un paquet pour lire ce fichier ({erreur.name or erreur}) : pip install "
                        f"\"rayflect[maquette]\"") from erreur
        except (etude.EtudeInvalide, OSError, ValueError) as erreur:
            raise Refus(f"relevé non fait : {erreur}") from erreur
        texte = [releves.resume(lu)]
        if chemins[0].suffix.lower() == ".json":
            texte.insert(0, self._confiance(chemins[0]))
        else:
            texte.append("note de confiance : sans objet pour une maquette ou des plans, elle note un relevé par "
                         "adresse ou par emprise ; ce qui manque est dit par les lignes À DEMANDER")
        texte.append(f"une étude le joue par maquette = \"{self.relatif(chemins[0])}\"")
        return "\n".join(t for t in texte if t)

    def _confiance(self, chemin: Path) -> str:
        from rayflect.io import depuis_adresse as da

        try:
            return da.compte_rendu(json.loads(chemin.read_text(encoding="utf-8")), donnees=[f"fichier {chemin.name}"])
        except (KeyError, TypeError, ValueError, AttributeError):
            return "note de confiance : ce bâtiment commun n'en porte pas les éléments"

    def _releve_d_emprise(self, chemins: List[Path], batiment, part_vitree, sortie) -> str:
        from rayflect.io import depuis_adresse as da, depuis_geojson as dg, lecture_batiment_commun as commun
        from rayflect.io import releve as releves

        if len(chemins) != 1:
            raise Refus("une seule emprise GeoJSON à la fois")
        cible = self.chemin(sortie, "sortie") if sortie is not None else None
        if cible is not None and cible.exists():
            raise Refus(f"{self.relatif(cible)} existe déjà : il n'est pas remplacé ; choisir un autre nom")
        try:
            bc = dg.lire(chemins[0], batiment, part_vitree)
            relu = commun.depuis(bc, chemins[0].name)
        except (dg.EmpriseNonLue, da.AdresseNonReconstruite, commun.BatimentNonLu) as erreur:
            raise Refus(f"bâtiment non reconstruit : {erreur}") from erreur
        texte = [da.compte_rendu(bc, donnees=dg.donnees(chemins[0].name)), "", releves.resume(relu), ""]
        if cible is None:
            texte.append("rien n'est écrit : redemander avec sortie = \"batiment.json\" pour l'écrire en bâtiment commun, "
                         "qu'une étude joue par maquette = \"batiment.json\"")
        else:
            self._creer(cible, json.dumps(bc, indent=1, ensure_ascii=False))
            texte.append(f"bâtiment commun écrit dans {self.relatif(cible)} ; une étude le joue par maquette = "
                         f"\"{self.relatif(cible)}\"")
        return "\n".join(texte)

    def _creer(self, cible: Path, texte: str) -> None:
        cible.parent.mkdir(parents=True, exist_ok=True)
        try:
            with open(cible, "x", encoding="utf-8", newline="\n") as fichier:
                fichier.write(texte)
        except FileExistsError as erreur:
            raise Refus(f"{self.relatif(cible)} existe déjà : il n'est pas remplacé ; choisir un autre nom") from erreur

    def ecrire_etude(self, nom: str, contenu: str) -> str:
        cible = self.chemin(nom, "l'étude")
        if cible.suffix.lower() != ".toml":
            raise Refus(f"« {nom} » : un fichier d'étude se nomme en .toml")
        if cible.exists():
            raise Refus(f"{self.relatif(cible)} existe déjà : il n'est pas remplacé ; choisir un autre nom")
        absents = self._garder_l_etude(self._lire_l_etude(cible, contenu))
        self._creer(cible, contenu)
        return "\n".join([f"étude écrite dans {self.relatif(cible)} ; la jouer par jouer_etude"]
                         + [f"à savoir avant de la jouer : {a}" for a in absents])

    def jouer_etude(self, nom: str) -> str:
        chemin = self.chemin(nom, "l'étude")
        if not chemin.is_file():
            raise Refus(f"{nom} n'est pas dans le dossier : l'écrire d'abord par ecrire_etude")
        lue = self._lire_l_etude(chemin)
        self._garder_l_etude(lue)
        from rayflect import etude

        with self._verrou:
            courant = next((c for c in self._calculs.values() if c.en_cours), None)
            if courant is not None:
                raise Refus(f"un calcul tourne déjà : {courant.identifiant}, étude {courant.etude} ; un seul à la fois, "
                            f"attendre sa fin par etat_ou_resultats")
            sortie = etude.dossier_de_sortie(chemin)
            for rang in itertools.count(2):
                if not sortie.exists():
                    break
                sortie = etude.dossier_de_sortie(chemin, f"_{rang}")
            calcul = Calcul(f"calcul-{next(self._numeros)}", self.relatif(chemin), sortie)
            self._calculs[calcul.identifiant] = calcul
        threading.Thread(target=self._jouer, args=(calcul, lue), daemon=True, name=calcul.identifiant).start()
        return (f"calcul lancé : {calcul.identifiant}, étude {calcul.etude}, résultats dans {self.relatif(sortie)}. "
                f"Le suivre par etat_ou_resultats(\"{calcul.identifiant}\")")

    def _jouer(self, calcul: Calcul, lue) -> None:
        def dire(texte: str) -> None:
            calcul.messages = (calcul.messages + [str(texte)])[-MESSAGES_GARDES:]

        def suivre(avancement) -> None:
            calcul.avancement = avancement

        try:
            calcul.compte_rendu = self._calculer(lue, calcul.sortie, dire, suivre)
        except BaseException as erreur:         # le fil ne doit rien laisser filer : l'assistant lit l'erreur
            calcul.erreur = _en_clair(erreur)
        finally:
            calcul.fin = time.time()

    def etat_ou_resultats(self, identifiant: str) -> str:
        calcul = self._calculs.get(str(identifiant).strip())
        if calcul is None:
            connus = ", ".join(self._calculs) or "aucun, jouer_etude en lance un"
            raise Refus(f"calcul inconnu : « {identifiant} ». Lancés depuis le démarrage du serveur : {connus}")
        duree = (calcul.fin or time.time()) - calcul.debut
        if calcul.en_cours:
            from rayflect.cli import Affichage

            lignes = [f"{calcul.identifiant} en cours depuis {duree:.0f} s, étude {calcul.etude}"]
            if calcul.avancement is not None:
                a = calcul.avancement
                lignes += [f"étape {a.rang} sur {len(a.etapes)} : {a.etape}", Affichage.ligne(a).strip()]
            lignes += ["derniers messages :"] + [f"  {m}" for m in calcul.messages]
            return "\n".join(lignes)
        if calcul.erreur is not None:
            raise Refus(f"{calcul.identifiant} arrêté après {duree:.0f} s : {calcul.erreur}")
        return (f"{calcul.identifiant} fini en {duree:.0f} s, étude {calcul.etude} ; résultats complets dans "
                f"{self.relatif(calcul.sortie)} (resultats.json). Rapporter d'abord ce qui est à demander et les "
                f"hypothèses, puis les chiffres.\n\n{calcul.compte_rendu}")


def _en_texte(outil: Callable[..., str]) -> Callable[..., str]:
    """Rend toute erreur à l'assistant en texte clair : un refus tel quel, une erreur inattendue sans sa trace.

    Le résultat d'erreur est construit ici plutôt que levé : le SDK préfixerait le message d'une phrase en anglais."""
    from mcp_types import CallToolResult, TextContent

    def erreur_en_texte(texte: str):
        return CallToolResult(content=[TextContent(type="text", text=f"REFUSÉ : {texte}")], is_error=True)

    @functools.wraps(outil)
    def enveloppe(*args, **kwargs) -> str:
        try:
            return outil(*args, **kwargs)
        except Refus as refus:
            return erreur_en_texte(str(refus))
        except Exception as erreur:
            return erreur_en_texte(f"erreur inattendue ({type(erreur).__name__} : {erreur}) ; vérifier les arguments "
                                   f"et le fichier désigné")
    return enveloppe


def creer_serveur(dossier, calculer: Callable[..., str] = _calculer):
    """Le serveur MCP sur `dossier`, prêt à servir (`servir`) ou à être joint en mémoire par un client d'essai."""
    try:
        from mcp.server.mcpserver import MCPServer
    except ImportError as erreur:
        raise Refus(f"le serveur MCP demande le paquet mcp : {INSTALLER}") from erreur
    atelier = Atelier(dossier, calculer)
    serveur = MCPServer("rayflect", instructions=CONSIGNES, log_level="WARNING")

    @serveur.tool()
    @_en_texte
    def releve(fichiers: List[str], batiment: Optional[str] = None, part_vitree: Optional[float] = None,
               sortie: Optional[str] = None) -> str:
        """Lit le bâtiment d'un ou plusieurs fichiers du dossier de travail : une maquette IFC, des plans DXF du bas
        vers le haut, une emprise GeoJSON ou un bâtiment commun JSON. Rend ce qui est lu, ce qui manque (À DEMANDER)
        et, pour une emprise, la note de confiance. Pour une emprise de plusieurs bâtiments : `batiment` (identifiant
        ou rang) ; `part_vitree` de 0 à 0,95 ; `sortie` : le bâtiment commun à écrire (jamais par-dessus un fichier)."""
        return atelier.releve(fichiers, batiment, part_vitree, sortie)

    @serveur.tool()
    @_en_texte
    def ecrire_etude(nom: str, contenu: str) -> str:
        """Écrit un fichier d'étude Rayflect (TOML) dans le dossier de travail, sous `nom` (en .toml). Il est lu avant
        d'être écrit : une clé inconnue est refusée avec la liste des clés connues. Un fichier existant n'est jamais
        remplacé : choisir un autre nom. Le modèle commenté d'une étude : la commande « rayflect modele »."""
        return atelier.ecrire_etude(nom, contenu)

    @serveur.tool()
    @_en_texte
    def jouer_etude(nom: str) -> str:
        """Lance en arrière-plan le calcul de l'étude `nom` du dossier de travail (EnergyPlus, de quelques minutes à
        plus d'une heure) et rend son identifiant. Un seul calcul à la fois."""
        return atelier.jouer_etude(nom)

    @serveur.tool()
    @_en_texte
    def etat_ou_resultats(identifiant: str) -> str:
        """L'avancement d'un calcul lancé par jouer_etude ; à la fin, le compte rendu : ce qui est à demander, les
        hypothèses, puis les chiffres."""
        return atelier.etat_ou_resultats(identifiant)

    serveur.atelier = atelier
    return serveur


def servir(dossier) -> None:
    """Sert le dossier par stdio jusqu'à ce que le client ferme."""
    creer_serveur(dossier).run("stdio")

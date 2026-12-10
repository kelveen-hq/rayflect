"""Où ranger ce qui se télécharge : météo, cartes des voisins. Hors du dépôt, repris d'une étude à l'autre.

Par ordre : la variable d'environnement RAYFLECT_CACHE, sinon le dossier de cache de l'utilisateur
(%LOCALAPPDATA% sous Windows, $XDG_CACHE_HOME ou ~/.cache ailleurs). Tout peut être supprimé sans perte :
ce qui manque est redemandé à sa source.
"""

from __future__ import annotations

import os
import threading
import time
import uuid
from pathlib import Path

NOM = "rayflect"


def racine() -> Path:
    choisi = os.environ.get("RAYFLECT_CACHE")
    if choisi:
        return Path(choisi).expanduser().resolve()
    if os.name == "nt" and os.environ.get("LOCALAPPDATA"):
        return Path(os.environ["LOCALAPPDATA"]) / NOM / "cache"
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / NOM


def dossier(nom: str) -> Path:
    """Le sous-dossier `nom` du cache, créé s'il manque."""
    chemin = racine() / nom
    chemin.mkdir(parents=True, exist_ok=True)
    # PIÈGE MESURÉ : le Python du Microsoft Store redirige en silence ce qu'il écrit sous %LOCALAPPDATA% vers
    # un dossier à lui. Lui s'y retrouve, EnergyPlus non : « Could not find weather file ». Le chemin réel,
    # lui, est lisible par tous les programmes.
    return Path(os.path.realpath(chemin))


# LE CACHE EST PARTAGÉ : plusieurs calculs (les processus d'un banc, 2 études) préparent le même fichier en même
# temps, et EnergyPlus lit la météo pendant tout son calcul. Défaut vu le 09/12/2026 : un fichier réécrit à chaque calcul,
# lu à moitié écrit par un autre (« 0 heures au lieu de 8 760 », « Unexpected End-of-File on EPW »). D'où `deposer`.
RENOMMAGES = 40                     # sous Windows, un renommage sur un fichier ouvert par un lecteur est refusé : on
ATTENTE_DE_RENOMMAGE_S = 0.025      # réessaie, de plus en plus lentement (une vingtaine de secondes en tout)


def _identique(chemin: Path, contenu: bytes) -> bool:
    try:
        return chemin.stat().st_size == len(contenu) and chemin.read_bytes() == contenu
    except OSError:
        return False


def deposer(chemin, contenu: bytes) -> bool:
    """Écrit `contenu` dans `chemin` s'il y manque ou diffère, d'un coup : dans un fichier à côté, puis renommé. Un
    lecteur voit l'ancien fichier ou le nouveau, jamais un fichier à moitié écrit. Rend vrai s'il a écrit.

    Un fichier déjà identique n'est pas touché (ni sa date, ni son contenu). Si le renommage est refusé parce qu'un
    lecteur tient le fichier ouvert, il est réessayé ; il cesse dès qu'un autre écrivain y a mis le même contenu."""
    chemin = Path(chemin)
    if _identique(chemin, contenu):
        return False
    chemin.parent.mkdir(parents=True, exist_ok=True)
    provisoire = chemin.with_name(f"{chemin.name}.{os.getpid()}.{threading.get_ident()}.{uuid.uuid4().hex[:8]}.tmp")
    provisoire.write_bytes(contenu)
    try:
        for essai in range(RENOMMAGES):
            try:
                os.replace(provisoire, chemin)
                return True
            except PermissionError:
                if _identique(chemin, contenu):
                    return False
                if essai == RENOMMAGES - 1:
                    raise
                time.sleep(ATTENTE_DE_RENOMMAGE_S * (1 + essai))
        return False
    finally:
        if provisoire.exists():
            provisoire.unlink()


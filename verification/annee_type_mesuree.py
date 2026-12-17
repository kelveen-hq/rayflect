"""L'année type mesurée ([lieu] climat = "type_mesuree", rayflect.io.annee_type_mesuree) contre la moyenne des années
mesurées de la même période, et contre l'année type de PVGIS, sur 6 villes.

Pour chaque ville (la mairie) :
  - l'année type mesurée, faite par climats.preparer comme une étude la fait (température à la station la plus proche,
    par défaut) ;
  - la moyenne, l'année la plus basse et la plus haute, sur les années entières de la station complète (celles parmi
    lesquelles les mois sont choisis), de la même température heure par heure : celle de la station proche quand elle
    a mesuré le mois, sinon la station complète plus l'écart moyen, comme l'année type ;
  - l'année type de PVGIS 5.3 du même lieu ;
  - à part, la station complète seule : ses 12 mois retenus (sans raccord) contre la moyenne de ses années.
Indicateurs : degrés-heures au-dessus de 26 °C, nuits au-dessus de 20 °C (minimum des 24 heures du jour en heure
normale), degrés-jours de chauffage base 18 °C [H] (sur la moyenne du jour).

Avec --epw DOSSIER : l'étude de docs/INSTALLATION.md, partie 4, à Bordeaux, sous l'année type de PVGIS et sous l'année
type mesurée, climatisée et non (4 études de 4 scénarios, ombres tous les 30 jours, 1 calcul à la fois).

Le 1er passage lit les fichiers de Météo-France de 2010-2019 et 2020-2024 des 6 départements (de 15 à 110 Mo chacun) et
demande à NASA POWER une année (1,8 Mo) par année retenue : de l'ordre d'une heure en tout. Puis tout vient du cache.

Usage : python verification/annee_type_mesuree.py [--epw DOSSIER]
"""

from __future__ import annotations

import contextlib
import datetime
import json
import math
import sys
import time
from pathlib import Path
from typing import Dict, List, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rayflect import cache  # noqa: E402
from rayflect.io import annee_type_mesuree as atm, climats, meteo  # noqa: E402

VILLES = (
    ("Bordeaux", 44.8378, -0.5792, "33"),
    ("Strasbourg", 48.5734, 7.7521, "67"),
    ("Marseille", 43.2965, 5.3698, "13"),
    ("Paris", 48.8566, 2.3522, "75"),
    ("Lyon", 45.7640, 4.8357, "69"),
    ("Nantes", 47.2184, -1.5536, "44"),
)
SEUIL_DH, SEUIL_NUIT, BASE_DJU = 26.0, 20.0, 18.0
FUSEAU_H = 1


def _ecrire(texte: str = "") -> None:
    print(texte.encode("cp1252", errors="replace").decode("cp1252"), flush=True)


def indicateurs(t: Sequence[float]) -> Dict[str, float]:
    """Sur 8 760 heures en heure normale (24 par jour, de 1 h à 24 h)."""
    jours = [t[k:k + 24] for k in range(0, len(t) - 23, 24)]
    return {"dh": sum(max(0.0, x - SEUIL_DH) for x in t), "n20": sum(1 for j in jours if min(j) > SEUIL_NUIT),
            "dju": sum(max(0.0, BASE_DJU - sum(j) / 24.0) for j in jours)}


def _serie_de_l_annee(serie, annee: int) -> List[float]:
    """8 760 heures de l'année, en heure normale (l'heure qui finit à h locale = h - 1 UTC), sans le 29 février ; une
    heure manquante prend la précédente."""
    rendu, derniere = [], math.nan
    t = datetime.datetime(annee, 1, 1, 1) - datetime.timedelta(hours=FUSEAU_H)
    while len(rendu) < 8760:
        local = t + datetime.timedelta(hours=FUSEAU_H) - datetime.timedelta(hours=1)
        if not (local.month == 2 and local.day == 29):
            k = atm._rang(t)
            v = serie[k] if 0 <= k < len(serie) else math.nan
            if math.isnan(v):
                v = derniere
            rendu.append(v)
            derniere = v
        t += datetime.timedelta(hours=1)
    if math.isnan(rendu[0]):
        rendu[0] = next(x for x in rendu if not math.isnan(x))
    return rendu


def composite(choix: dict, stations: Dict[str, dict]) -> List[float]:
    """La température de la période heure par heure, comme l'année type la fait : la station proche quand elle a
    mesuré le mois (90 %), sinon la complète plus l'écart moyen. NaN si la complète manque aussi."""
    complete = stations[choix["complete"]["numero"]]["mesures"]["T"]
    if choix["thermometre"] is None:
        return list(complete)
    proche = stations[choix["thermometre"]["numero"]]["mesures"]["T"]
    rendu = []
    t = datetime.datetime(atm.PERIODE[0], 1, 1)
    mesure = {}
    for k in range(atm.heures_de_la_periode()):
        cle = (t.year, t.month)
        if cle not in mesure:
            debut = atm._rang(datetime.datetime(t.year, t.month, 1))
            fin = atm._rang(datetime.datetime(t.year + (t.month == 12), t.month % 12 + 1, 1))
            mesure[cle] = atm._part(proche, debut, fin) >= atm.PART_MESUREE_MIN
        if mesure[cle] and not math.isnan(proche[k]):
            rendu.append(proche[k])
        else:
            rendu.append(complete[k] + choix["ecart"][t.month - 1][t.hour])
        t += datetime.timedelta(hours=1)
    return rendu


def _ligne(nom: str, x: dict, moyenne: dict) -> str:
    def p(cle):
        return f"{100 * (x[cle] / moyenne[cle] - 1):+.0f} %" if moyenne[cle] else "n.d."
    return f"{x['dh']:.0f} ({p('dh')}) / {x['n20']:.0f} ({p('n20')}) / {x['dju']:.0f} ({p('dju')})"


def ville(nom: str, lat: float, lon: float, dep: str) -> dict:
    dossier = cache.dossier("meteo")
    type_ = meteo.preparer(lat, lon, dossier)[0]
    debut = time.time()
    climat = climats.preparer("type_mesuree", lat, lon, type_, dossier, departement=dep,
                              temperature_a_la_plus_proche=True)
    duree = time.time() - debut
    choix = atm.choisir(lat, lon, dep, dossier, True)
    stations = atm.lire(dep, lat, lon, dossier)
    serie = composite(choix, stations)
    par_annee = {a: indicateurs(_serie_de_l_annee(serie, a)) for a in choix["annees"]}
    brute = stations[choix["complete"]["numero"]]["mesures"]["T"]
    par_annee_complete = {a: indicateurs(_serie_de_l_annee(brute, a)) for a in choix["annees"]}
    mois_bruts: List[float] = []
    for m in choix["mois"]:
        annee = _serie_de_l_annee(brute, m["annee"])
        debut_h = 24 * sum(atm.JOURS_DU_MOIS[:m["mois"] - 1])
        mois_bruts += annee[debut_h:debut_h + 24 * atm.JOURS_DU_MOIS[m["mois"] - 1]]

    def moyenne(d):
        return {c: sum(x[c] for x in d.values()) / len(d) for c in ("dh", "n20", "dju")}
    return {
        "nom": nom, "choix": choix, "remarques": climat.remarques, "duree_s": duree,
        "type_mesuree": indicateurs([float(d[climats.C_TEMPERATURE]) for d in climats._type(climat.chemin)[1]]),
        "pvgis": indicateurs([float(d[climats.C_TEMPERATURE]) for d in climats._type(type_)[1]]),
        "moyenne": moyenne(par_annee), "min": {c: min(x[c] for x in par_annee.values()) for c in ("dh", "n20", "dju")},
        "max": {c: max(x[c] for x in par_annee.values()) for c in ("dh", "n20", "dju")},
        "complete_type": indicateurs(mois_bruts), "complete_moyenne": moyenne(par_annee_complete)}


def tableau(r: List[dict]) -> None:
    _ecrire("\n## Les stations et les mois retenus\n")
    for x in r:
        c, t = x["choix"], x["choix"]["thermometre"]
        _ecrire(f"- {x['nom']} : complète {c['complete']['nom']} ({c['complete']['distance_km']:.1f} km), "
                f"{len(c['annees'])} années entières ; température : "
                f"{t['nom'] + ' (' + format(t['distance_km'], '.1f') + ' km)' if t else 'la complète'} ; mois "
                + ", ".join(f"{m['mois']}/{m['annee']}" + ("*" if m.get("temperature_mesuree") else "")
                            for m in c["mois"]) + f" ; 1er calcul {x['duree_s']:.0f} s")
    _ecrire("\n(* : température de la station proche mesurée ce mois-là ; sinon complète + écart moyen.)\n")
    _ecrire("## Contre la moyenne des années mesurées (température du lieu, comme l'année type)\n")
    _ecrire("DH > 26 °C | nuits > 20 °C | DJU 18 ; entre parenthèses, l'écart à la moyenne.\n")
    _ecrire("| Ville | moyenne des années | plus basse - plus haute | année type mesurée | PVGIS |")
    _ecrire("|---|---|---|---|---|")
    for x in r:
        m, b, h = x["moyenne"], x["min"], x["max"]
        _ecrire(f"| {x['nom']} | {m['dh']:.0f} / {m['n20']:.1f} / {m['dju']:.0f} | {b['dh']:.0f}-{h['dh']:.0f} / "
                f"{b['n20']:.0f}-{h['n20']:.0f} / {b['dju']:.0f}-{h['dju']:.0f} | {_ligne('', x['type_mesuree'], m)} | "
                f"{_ligne('', x['pvgis'], m)} |")
    _ecrire("\n## La station complète seule : ses 12 mois retenus contre la moyenne de ses années\n")
    _ecrire("| Ville | moyenne des années | 12 mois retenus |")
    _ecrire("|---|---|---|")
    for x in r:
        m = x["complete_moyenne"]
        _ecrire(f"| {x['nom']} | {m['dh']:.0f} / {m['n20']:.1f} / {m['dju']:.0f} | {_ligne('', x['complete_type'], m)} |")
    ecarts = {"type_mesuree": [], "pvgis": []}
    for x in r:
        for cle in ecarts:
            for c in ("dh", "n20", "dju"):
                if x["moyenne"][c]:
                    ecarts[cle].append(abs(x[cle][c] / x["moyenne"][c] - 1))
    _ecrire("\nÉcart absolu moyen à la moyenne des années, sur les 3 indicateurs et les 6 villes : année type mesurée "
            f"{100 * sum(ecarts['type_mesuree']) / len(ecarts['type_mesuree']):.0f} %, PVGIS "
            f"{100 * sum(ecarts['pvgis']) / len(ecarts['pvgis']):.0f} %")


ETUDE = """usage = "bureau"
periode = "1975_1988"
ombres_tous_les_n_jours = 30
calculs_en_meme_temps = 1
{clim}
[lieu]
latitude = 44.841
longitude = -0.570
climat = "{climat}"

[batiment]
longueur_m = 30.0
largeur_m = 12.0
niveaux = 2
hauteur_d_etage_m = 3.0
vitrage_m2 = {{ S = 60.0, N = 40.0 }}

[[scenario]]
nom = "tel quel"

[[scenario]]
nom = "casquettes"
[[scenario.element]]
type = "casquette"
profondeur_m = 1.0
orientations = ["S"]

[[scenario]]
nom = "nuit ouverte"
[[scenario.element]]
type = "ouvrants"
heures = [0, 24]
traversant = true

[[scenario]]
nom = "les 2"
[[scenario.element]]
type = "casquette"
profondeur_m = 1.0
orientations = ["S"]
[[scenario.element]]
type = "ouvrants"
heures = [0, 24]
traversant = true
"""


def bordeaux(dossier: Path) -> None:
    from rayflect.cli import main as rayflect

    dossier.mkdir(parents=True, exist_ok=True)
    resultats = {}
    for climat in ("type", "type_mesuree"):
        for clim in (False, True):
            cle = f"{climat}_{'clim' if clim else 'libre'}"
            toml = dossier / f"{cle}.toml"
            toml.write_text(ETUDE.format(clim="climatisation = true\n" if clim else "", climat=climat),
                            encoding="utf-8")
            sortie = dossier / f"s_{cle}"
            if not (sortie / "resultats.json").exists():
                with open(dossier / f"{cle}.log", "w", encoding="utf-8") as journal, contextlib.redirect_stdout(journal):
                    code = rayflect(["etude", str(toml), "--sortie", str(sortie)])
                if code:
                    raise RuntimeError(f"l'étude {cle} sort en erreur ({code}) : voir {dossier / (cle + '.log')}")
            resultats[cle] = json.loads((sortie / "resultats.json").read_text(encoding="utf-8"))
    _ecrire("\n## L'étude de docs/INSTALLATION.md, partie 4 : année type de PVGIS contre année type mesurée\n")
    _ecrire("Ombres tous les 30 jours. DH : degrés-heures d'inconfort, somme des pièces, non climatisé ; froid : "
            "climatisé à toute heure ; chauffage : non climatisé.\n")
    _ecrire("| Scénario | DH, PVGIS | mesurée | écart | froid (kWh), PVGIS | mesurée | écart | chauffage (kWh), PVGIS | "
            "mesurée | écart |")
    _ecrire("|---|---|---|---|---|---|---|---|---|---|")
    for s in ("tel quel", "casquettes", "nuit ouverte", "les 2"):
        a, b = (sum(p[s]["dh"] for p in resultats[f"{c}_libre"]["confort_d_ete"]["pieces"].values())
                for c in ("type", "type_mesuree"))
        fa, fb = (resultats[f"{c}_clim"]["froid_kwh"][s] for c in ("type", "type_mesuree"))
        ca, cb = (resultats[f"{c}_libre"]["chauffage_kwh"][s] for c in ("type", "type_mesuree"))
        _ecrire(f"| {s} | {a:.0f} | {b:.0f} | {100 * (b / a - 1):+.0f} % | {fa:.0f} | {fb:.0f} | {100 * (fb / fa - 1):+.0f} %"
                f" | {ca:.0f} | {cb:.0f} | {100 * (cb / ca - 1):+.0f} % |")
    _ecrire("\nCe que dit le compte rendu (non climatisé) :\n")
    for ligne in (dossier / "type_mesuree_libre.log").read_text(encoding="utf-8").splitlines():
        if "année type mesurée" in ligne or "mois retenus" in ligne or "température de l'air à" in ligne:
            _ecrire(f"- {ligne.strip()}")


def main(argv: Sequence[str]) -> int:
    resultats = []
    for v in VILLES:
        resultats.append(ville(*v))
        _ecrire(f"(fait : {v[0]})")
    tableau(resultats)
    if "--epw" in argv:
        bordeaux(Path(argv[argv.index("--epw") + 1]).resolve())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

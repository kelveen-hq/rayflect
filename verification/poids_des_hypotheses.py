"""Le poids des hypothèses prises par défaut : chacune divisée par 2 puis doublée, sur des bureaux à Bordeaux.

Une hypothèse qu'on ne donne pas est prise par défaut, sourcée (rayflect.hypotheses). Ce banc dit combien elle pèse :
de combien le chauffage et les degrés-heures bougent quand on la divise par 2 ou la double [H : un facteur 2, l'ordre
de l'incertitude d'une valeur par défaut sur un bâtiment qu'on ne connaît pas]. L'inertie passe de lourde à légère.
Le compte rendu d'une étude cite ces poids pour chaque hypothèse lourde qu'elle n'a pas reçue (etude._hypotheses_lourdes).

LE CAS : des bureaux de 20 × 10 m sur 2 niveaux, de 1975 à 1988, à Bordeaux (année type de PVGIS), 24 m² de vitrage
au sud, 8 au nord, 10 à l'ouest ; le cas de la consolidation des hypothèses.

LA GÉOMÉTRIE (ajoutée le 10/12/2026, pour la note de confiance d'un relevé par adresse, `rayflect.io.confiance`) : une
seule chose change à la fois, le vitrage gardé en m² sauf dans sa propre variante.
  - emprise : l'aire au sol divisée par 2 ou doublée à forme égale (longueur et largeur × 1/√2 ou √2) ;
  - hauteur d'étage : 1,5 ou 6 m pour 3 ; à 1,5 m, les baies de 1,4 m sur 1 m d'allège dépassent l'étage et la
    moitié est écartée (mesuré le 10/12/2026 : 12,75 m² reposés sur 42) : cette variante prend des baies de 1 m sur
    0,2 m d'allège, même aire. La sortie dit pour chaque variante la part du vitrage reposée (`vitrage_repose`) et si
    une aire a été plafonnée (`plafonne`) ;
  - niveaux : 1 ou 4 pour 2, à hauteur d'étage égale ;
  - part vitrée : le vitrage de chaque façade divisé par 2 ou doublé (plafonné s'il ne tient pas, dit de même) ;
  - mitoyenneté : la façade est (10 × 6 m, la plus grande sans vitrage) mitoyenne, contre aucune ;
  - position : pas de ÷2 qui ait un sens ; le point déplacé de 0,001° de latitude vers le nord (111 m, l'ordre de
    l'écart entre le point d'une adresse et son bâtiment, 100 m mesurés à Mérignac le 09/12/2026).

Usage : python verification/poids_des_hypotheses.py [dossier de sortie]   (année type de PVGIS, mise en cache)
"""

from __future__ import annotations

import dataclasses
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from rayflect import etude, hypotheses as hyp, lieu as lieux

LONGUEUR, LARGEUR, NIVEAUX, HAUTEUR = 20.0, 10.0, 2, 3.0
LATITUDE = 44.841
VITRAGE = {"S": 24.0, "N": 8.0, "O": 10.0}
DECALAGE_DE_POSITION_DEG = 0.001        # 111 m vers le nord
ETUDE = f'''usage = "bureau"
periode = "1975_1988"
ombres_tous_les_n_jours = 30
calculs_en_meme_temps = 1
emetteur = "soufflage"              # les poids ont été mesurés ainsi, avant l'émetteur type de l'usage (rayflect.emetteur)
ponts_thermiques = false            # de même, avant les ponts thermiques par défaut (rayflect.ponts_thermiques)
[lieu]
latitude = {LATITUDE}
longitude = -0.570
heure_des_horaires = "normale"     # les poids ont été mesurés ainsi, avant l'heure légale (rayflect.horloge)
jours_feries = false
[batiment]
longueur_m = {LONGUEUR}
largeur_m = {LARGEUR}
niveaux = {NIVEAUX}
hauteur_d_etage_m = {HAUTEUR}
vitrage_m2 = {{ S = 24.0, N = 8.0, O = 10.0 }}
[[scenario]]
nom = "tel quel"
'''


def _etude_de(longueur=LONGUEUR, largeur=LARGEUR, niveaux=NIVEAUX, hauteur=HAUTEUR, vitrage=None, mitoyennes=None,
               latitude=LATITUDE, allege=None, hauteur_de_baie=None) -> str:
    """Le fichier d'étude du cas, une grandeur changée ; tout par défaut, c'est `ETUDE` au caractère près."""
    vitrage = VITRAGE if vitrage is None else vitrage
    texte = ETUDE.replace(f"latitude = {LATITUDE}\n", f"latitude = {latitude}\n")
    debut = texte.index("[batiment]")
    fin = texte.index("[[scenario]]")
    lignes = ["[batiment]", f"longueur_m = {longueur}", f"largeur_m = {largeur}", f"niveaux = {niveaux}",
              f"hauteur_d_etage_m = {hauteur}",
              "vitrage_m2 = { " + ", ".join(f"{c} = {a}" for c, a in vitrage.items()) + " }"]
    if allege is not None:
        lignes += [f"allege_m = {allege}", f"hauteur_de_baie_m = {hauteur_de_baie}"]
    if mitoyennes:
        lignes.append("mitoyennes = [" + ", ".join(f'"{c}"' for c in mitoyennes) + "]")
    return texte[:debut] + "\n".join(lignes) + "\n" + texte[fin:]


def variantes_geometriques() -> dict:
    """{nom : arguments de `_etude_de`}."""
    racine = 2 ** 0.5
    return {
        "emprise_x0.5": {"longueur": LONGUEUR / racine, "largeur": LARGEUR / racine},
        "emprise_x2": {"longueur": LONGUEUR * racine, "largeur": LARGEUR * racine},
        "hauteur_d_etage_x0.5": {"hauteur": HAUTEUR * 0.5, "allege": 0.2, "hauteur_de_baie": 1.0},
        "hauteur_d_etage_x2": {"hauteur": HAUTEUR * 2},
        "niveaux_x0.5": {"niveaux": NIVEAUX // 2}, "niveaux_x2": {"niveaux": NIVEAUX * 2},
        "part_vitree_x0.5": {"vitrage": {c: a * 0.5 for c, a in VITRAGE.items()}},
        "part_vitree_x2": {"vitrage": {c: a * 2 for c, a in VITRAGE.items()}},
        "mitoyen_est": {"mitoyennes": ["E"]},
        "position_111m": {"latitude": round(LATITUDE + DECALAGE_DE_POSITION_DEG, 6)},
    }


def _n50_equivalent(q4pa: float) -> float:
    """Le n50 qui donne au bâtiment les infiltrations de la perméabilité par défaut (même formule 3CL)."""
    volume = LONGUEUR * LARGEUR * NIVEAUX * HAUTEUR
    exposee = 2 * (LONGUEUR + LARGEUR) * NIVEAUX * HAUTEUR + LONGUEUR * LARGEUR      # murs et toit, sans le plancher bas
    return hyp.debit_de_fuite_m3_s_par_m2(q4pa) * 3600.0 * exposee / (hyp.COEFFICIENT_DE_PROTECTION_E * volume)


def variantes(defaut: dict, apports: float) -> dict:
    """{nom : (parois changées, usage changé)}."""
    n50 = _n50_equivalent(defaut["q4pa"][0])
    rendu = {"etancheite_x0.5": ({"n50": n50 * 0.5}, {}), "etancheite_x2": ({"n50": n50 * 2}, {}),
             "apports_x0.5": ({}, {"apports_w_m2": apports * 0.5}), "apports_x2": ({}, {"apports_w_m2": apports * 2}),
             "inertie_legere": ({"inertie": "legere"}, {})}
    for cle in ("u_mur", "u_toit", "u_plancher"):
        rendu[f"{cle}_x0.5"] = ({cle: defaut[cle][0] * 0.5}, {})
        rendu[f"{cle}_x2"] = ({cle: defaut[cle][0] * 2}, {})
    return rendu


def _indicateurs(bilan: dict) -> dict:
    pieces = bilan["confort_d_ete"]["pieces"]
    return {"chauffage_kwh": bilan["chauffage_kwh"]["tel quel"],
            "dh": max(v["tel quel"]["dh"] for v in pieces.values()),
            "plafonne": any("plafonnée" in ligne for ligne in bilan["a_demander"]),
            "vitrage_repose": round(bilan["repris"]["aire_reposee_m2"] / bilan["repris"]["aire_relevee_m2"], 3)}


def calculer(sortie: Path) -> dict:
    lieux.completer = lambda lieu, *a, **k: lieu
    sortie.mkdir(parents=True, exist_ok=True)
    assert _etude_de() == ETUDE
    (sortie / "etude.toml").write_text(ETUDE, encoding="utf-8")
    base = etude.lire(sortie / "etude.toml")
    defaut = hyp.parois_retenues("1975_1988", hyp.Parois(), "H2")
    apports = hyp.USAGES["bureau"].apports_w_m2

    def jouer(nom, parois, usage, geometrie=None):
        if geometrie is None:
            lue = dataclasses.replace(base, parois=dataclasses.replace(base.parois, **parois),
                                      reglages_d_usage={**base.reglages_d_usage, **usage})
        else:
            (sortie / nom).mkdir(parents=True, exist_ok=True)
            (sortie / nom / "etude.toml").write_text(_etude_de(**geometrie), encoding="utf-8")
            lue = etude.lire(sortie / nom / "etude.toml")
        return nom, _indicateurs(etude.calculer(lue, sortie / nom, dire=lambda _t: None))

    cas = {"defaut": ({}, {}, None)} | {nom: (*v, None) for nom, v in variantes(defaut, apports).items()} | {
        nom: ({}, {}, g) for nom, g in variantes_geometriques().items()}
    with ThreadPoolExecutor(max_workers=4) as file:
        rendus = dict(file.map(lambda e: jouer(e[0], *e[1]), cas.items()))
    ref = rendus["defaut"]
    poids = {nom: {cle: round(v / ref[cle] - 1.0, 3) if ref[cle] else None for cle, v in ind.items()
                   if cle not in ("plafonne", "vitrage_repose")}
             | {"plafonne": ind["plafonne"], "vitrage_repose": ind["vitrage_repose"]}
             for nom, ind in rendus.items() if nom != "defaut"}
    rendu = {"defaut": ref, "poids": poids, "n50_equivalent": round(_n50_equivalent(defaut["q4pa"][0]), 3)}
    (sortie / "poids_des_hypotheses.json").write_text(json.dumps(rendu, indent=2, ensure_ascii=False), encoding="utf-8")
    return rendu


def main(argv: list) -> int:
    sortie = Path(argv[1]).resolve() if len(argv) > 1 else Path("verification/sorties/poids_des_hypotheses").resolve()
    rendu = calculer(sortie)
    print(f"par défaut : {rendu['defaut']} ; n50 équivalent {rendu['n50_equivalent']}")
    for nom, p in rendu["poids"].items():
        print(f"{nom:<22} chauffage {p['chauffage_kwh'] * 100:+.0f} %   degrés-heures {p['dh'] * 100:+.0f} %"
              + ("   (vitrage plafonné)" if p["plafonne"] else "")
              + (f"   (vitrage reposé : {p['vitrage_repose'] * 100:.0f} %)" if abs(p["vitrage_repose"] - 1) > 0.01 else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

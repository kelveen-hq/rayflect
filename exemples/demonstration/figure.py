"""La figure de l'étude de démonstration : les degrés-heures d'inconfort de chaque scénario, sous chaque météo.

Lit les `resultats.json` écrits par `rayflect etude` pour `etude.toml` (un dossier par climat) et `etude_en_ville.toml`
(un seul climat), et écrit `demonstration.svg` à côté de ce fichier. Sans dépendance : le SVG est écrit à la main.

Usage : python exemples/demonstration/figure.py [dossiers des sorties]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
SEUIL_BAS = 350                                     # RE2020 : au-dessus, une consommation de froid forfaitaire
COULEURS = ("#2a78d6", "#eb6834", "#1baf7a")        # un scénario, une couleur ; écarts vérifiés pour les daltoniens
FOND, ENCRE, SECONDAIRE, DISCRET, GRILLE, AXE = "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
LARGEUR, HAUTEUR = 860, 470
GAUCHE, DROITE, HAUT, BAS = 64, 24, 96, 86
BARRE, ECART = 24, 2
ORDRE = ["climat_type", "climat_ete_le_plus_chaud", "climat_futur_chaud"]    # du climat d'hier à celui qui vient


def _dossiers(sorties: Path) -> list:
    """Les dossiers de résultats d'une étude : le sien sous un seul climat, sinon un par climat."""
    if (sorties / "resultats.json").is_file():
        return [sorties]
    return sorted(sorties.glob("climat_*"), key=lambda d: ORDRE.index(d.name) if d.name in ORDRE else len(ORDRE))


def lire(*sorties: Path) -> tuple:
    """(scénarios, [(nom du climat, {scénario : degrés-heures de la pièce la plus chaude})]), étude après étude."""
    climats, scenarios = [], None
    for dossier in [d for une in sorties for d in _dossiers(une)]:
        bilan = json.loads((dossier / "resultats.json").read_text(encoding="utf-8"))
        scenarios = scenarios or bilan["scenarios"]
        nom = next((r[len("climat : "):] for r in bilan["meteo_a_savoir"] if r.startswith("climat : ")), "année type")
        pieces = bilan["confort_d_ete"]["pieces"]
        climats.append((nom, {s: max(v[s]["dh"] for v in pieces.values()) for s in scenarios}))
    if not climats:
        raise SystemExit(f"aucun résultat dans {', '.join(map(str, sorties))} : "
                         f"jouer d'abord rayflect etude exemples/demonstration/etude.toml")
    return scenarios, climats


def _graduations(maximum: float) -> list:
    pas = next(p for p in (100, 200, 500, 1000, 2000, 5000) if maximum / p <= 6)
    return [k * pas for k in range(int(maximum // pas) + 2)]


def _milliers(v: float) -> str:
    return f"{v:,.0f}".replace(",", " ")


def _en_lignes(nom: str) -> list:
    """Le nom d'une année mesurée en 2 lignes : l'année, puis la station (celle de la température si elle diffère)."""
    annee, mesuree, station = nom.partition(" mesurée à ")
    if not mesuree:
        return [nom]
    _complete, ailleurs, proche = station.partition(", température à ")
    return [annee, f"température à {proche}" if ailleurs else f"mesurée à {station}"]


def dessiner(scenarios: list, climats: list) -> str:
    graduations = _graduations(max(max(v.values()) for _n, v in climats))
    haut_de_l_axe = graduations[-1]
    zone_l, zone_h = LARGEUR - GAUCHE - DROITE, HAUTEUR - HAUT - BAS

    def y(valeur: float) -> float:
        return HAUT + zone_h * (1 - valeur / haut_de_l_axe)

    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {LARGEUR} {HAUTEUR}" width="{LARGEUR}" height="{HAUTEUR}" '
         f'role="img" aria-labelledby="titre description" font-family="system-ui, -apple-system, \'Segoe UI\', sans-serif">',
         '<title id="titre">Degrés-heures d\'inconfort par scénario et par météo</title>',
         '<desc id="description">' + " ; ".join(
             f"{nom} : " + ", ".join(f"{sc} {_milliers(v[sc])} °C.h" for sc in scenarios) for nom, v in climats) + '</desc>',
         f'<rect width="{LARGEUR}" height="{HAUTEUR}" fill="{FOND}"/>',
         f'<text x="{GAUCHE}" y="30" font-size="17" font-weight="600" fill="{ENCRE}">Le même bâtiment, 3 scénarios, 3 météos'
         f'</text>',
         f'<text x="{GAUCHE}" y="50" font-size="12.5" fill="{SECONDAIRE}">Degrés-heures d\'inconfort d\'été de la pièce la plus '
         f'chaude, en °C.h par an. Bureaux de 1975 à 1988, à Bordeaux.</text>']
    x = GAUCHE
    for k, scenario in enumerate(scenarios):                                    # la légende, dans l'ordre des barres
        s.append(f'<rect x="{x}" y="64" width="12" height="12" rx="2" fill="{COULEURS[k % len(COULEURS)]}"/>')
        s.append(f'<text x="{x + 18}" y="74.5" font-size="12.5" fill="{ENCRE}">{scenario}</text>')
        x += 18 + 7.2 * len(scenario) + 26
    for g in graduations:
        trait = AXE if g == 0 else GRILLE
        s.append(f'<line x1="{GAUCHE}" x2="{LARGEUR - DROITE}" y1="{y(g):.1f}" y2="{y(g):.1f}" stroke="{trait}" '
                 f'stroke-width="1"/>')
        s.append(f'<text x="{GAUCHE - 8}" y="{y(g) + 4:.1f}" font-size="11.5" text-anchor="end" fill="{DISCRET}">{_milliers(g)}'
                 f'</text>')
    bande = zone_l / len(climats)
    groupe = len(scenarios) * BARRE + (len(scenarios) - 1) * ECART
    for c, (nom, valeurs) in enumerate(climats):
        x0 = GAUCHE + c * bande + (bande - groupe) / 2
        for k, scenario in enumerate(scenarios):
            v = valeurs[scenario]
            xb, yb = x0 + k * (BARRE + ECART), y(v)
            h = HAUT + zone_h - yb
            r = min(4.0, h / 2)
            s.append(f'<path d="M{xb:.1f},{HAUT + zone_h:.1f} V{yb + r:.1f} Q{xb:.1f},{yb:.1f} {xb + r:.1f},{yb:.1f} '
                     f'H{xb + BARRE - r:.1f} Q{xb + BARRE:.1f},{yb:.1f} {xb + BARRE:.1f},{yb + r:.1f} V{HAUT + zone_h:.1f} Z" '
                     f'fill="{COULEURS[k % len(COULEURS)]}"><title>{nom}, {scenario} : {_milliers(v)} °C.h</title></path>')
            yv = y(SEUIL_BAS) - 4 if yb - 15 < y(SEUIL_BAS) < yb - 4 else yb - 6    # le trait du seuil ne barre pas la valeur
            s.append(f'<text x="{xb + BARRE / 2:.1f}" y="{yv:.1f}" font-size="10.5" text-anchor="middle" fill="{SECONDAIRE}">'
                     f'{_milliers(v)}</text>')
        for k, ligne in enumerate(_en_lignes(nom)):
            s.append(f'<text x="{GAUCHE + (c + 0.5) * bande:.1f}" y="{HAUT + zone_h + 18 + 15 * k}" font-size="{12.5 - k}" '
                     f'text-anchor="middle" fill="{SECONDAIRE if k else ENCRE}">{ligne}</text>')
    ys = y(SEUIL_BAS)
    s.append(f'<line x1="{GAUCHE}" x2="{LARGEUR - DROITE}" y1="{ys:.1f}" y2="{ys:.1f}" stroke="{ENCRE}" stroke-width="1.5"/>')
    # L'étiquette du seuil se pose entre les 2 premiers groupes de barres, là où rien ne la croise.
    s.append(f'<text x="{GAUCHE + bande:.1f}" y="{ys - 6:.1f}" font-size="11.5" text-anchor="middle" fill="{ENCRE}">seuil bas '
             f'RE2020 : {SEUIL_BAS}</text>')
    s.append(f'<text x="{GAUCHE}" y="{HAUTEUR - 30}" font-size="11.5" fill="{DISCRET}">Ordre de grandeur sur la météo et les '
             f'hypothèses de l\'étude, pas le calcul réglementaire. Maquette : DigitalHub, université RWTH d\'Aix-la-Chapelle.'
             f'</text>')
    s.append(f'<text x="{GAUCHE}" y="{HAUTEUR - 14}" font-size="11.5" fill="{DISCRET}">Calcul : EnergyPlus par Rayflect. Météo : '
             f'PVGIS, Météo-France et NASA POWER. À rejouer : exemples/demonstration.</text>')
    s.append("</svg>")
    return "\n".join(s) + "\n"


def main(argv: list) -> int:
    sorties = [Path(a).resolve() for a in argv[1:]] or [ICI / "sorties" / e for e in ("etude", "etude_en_ville")]
    scenarios, climats = lire(*sorties)
    (ICI / "demonstration.svg").write_text(dessiner(scenarios, climats), encoding="utf-8", newline="\n")
    for nom, valeurs in climats:
        print(f"{nom} : " + ", ".join(f"{s} {v}" for s, v in valeurs.items()))
    print(f"figure écrite : {ICI / 'demonstration.svg'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

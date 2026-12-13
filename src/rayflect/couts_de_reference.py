"""Des coûts de référence, à la demande : quelques prix publiés par l'ADEME, chacun avec sa fourchette et sa page.

RAYFLECT NE SUPPOSE TOUJOURS AUCUN COÛT. Ces prix ne s'appliquent jamais seuls : une étude les demande, mesure par
mesure, dans [scenario.cout], avec la quantité qu'ELLE donne (rayflect.rentabilite) :

    [scenario.cout]
    prix_de_reference = { isolation_murs_par_l_exterieur_m2 = 420, fenetres = 24 }

La quantité est celle de l'unité de la mesure : m² d'isolant posé, nombre de fenêtres ou d'installations, kWc.
Rayflect ne la lit pas dans le modèle : l'aire d'isolant posé n'est pas l'aire des murs du modèle (tableaux, retours,
débords), le nombre de fenêtres n'y est pas (seulement leur surface vitrée).

CE SONT DES CITATIONS, PAS UNE BASE. Les 2 études ne sont pas sous licence ouverte : seules quelques valeurs en sont
reprises, chacune avec son titre, son éditeur, son année, sa page et l'adresse de la copie lue, comme le permet la
courte citation (code de la propriété intellectuelle, art. L122-5). Aucun tableau n'est recopié en entier.

  - ADEME, I Care & Consult, EP, EMENDA, « Rénovation énergétique des logements : étude des prix », rapport de
    synthèse, 47 p. (le rapport se cite lui-même en 2018 ; la copie lue est mise en ligne en 2019). Des prix observés
    en 2018 sur des gestes de rénovation de ménages, recueillis par les conseillers FAIRE : l'habitat individuel,
    l'habitat collectif fait moins de 5 % des données (p. 15). « Tous les prix s'entendent en hors taxe » (p. 12) ;
    les prix de l'isolation sont redressés par l'indice IPEA au 2e trimestre 2018 (p. 15). Le quartile bas, la
    médiane et le quartile haut (C25, médiane, C75) sont repris : la moitié des opérations y tient.
  - ADEME, « Évolution des coûts des énergies renouvelables et de récupération en France entre 2012 et 2022 »,
    rapport final, édition 2024, 188 p. Des coûts d'investissement en euros courants de 2022. Une seule valeur par
    mesure : la fourchette est alors réduite à ce point, et c'est dit.

Aucune actualisation n'est faite : aucune des 2 études ne donne de coefficient pour porter ses prix à une autre
année, et Rayflect n'en invente pas. Le compte rendu dit l'année des prix et qu'ils ne sont pas actualisés.

SANS SOURCE PUBLIQUE TROUVÉE (recherche du 12/12/2026) : les protections solaires (brise-soleil, BSO, stores, volets,
casquettes, lames), le toit frais, la végétation et les arbres, le triple vitrage, et tout le tertiaire mesure par
mesure. Pour elles, le coût se donne : investissement_eur.

Chaque valeur porte sa marque : [S] lue dans la source, à la page dite ; [H] supposée. Une valeur sans marque est
refusée au chargement du module (controler_les_marques).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, Optional, Tuple

ETUDE_DES_PRIX = ("ADEME, I Care & Consult, EP, EMENDA, « Rénovation énergétique des logements : étude des prix », "
                  "rapport de synthèse, 2018 (mis en ligne en 2019), 47 p., copie lue : https://www.precarite-energie.org"
                  "/wp-content/uploads/2019/11/renovation-energetique-logements-etude-prix-2019.pdf")
COUTS_DES_RENOUVELABLES = ("ADEME, « Évolution des coûts des énergies renouvelables et de récupération en France entre "
                           "2012 et 2022 », rapport final, édition 2024, 188 p., copie lue : https://images."
                           "connaissancedesenergies.org/articles/pdf-actualites/evolution-cout-energies-renouvelables-"
                           "et-recuperation-entre-2012-2022-rapport-final-web.pdf")
LU_LE = "lu le 12/12/2026"

_LOGEMENT_2018 = ("[S] logement, habitat individuel (moins de 5 % de collectif dans les données, p. 15), gestes de "
                  "rénovation de ménages, hors travaux induits (p. 12)")
_HT_2018 = "HT [S] (« tous les prix », p. 12)"


@dataclass(frozen=True)
class Reference:
    """Le prix d'une mesure, cité : par unité posée, en euros de son année."""
    mesure: str                         # en clair
    unite: str                          # l'unité de la quantité que l'étude donne
    bas: float                          # quartile bas, ou la valeur seule
    median: float
    haut: float                         # quartile haut, ou la valeur seule
    marque: str                         # [S] lue, [H] supposée : d'où viennent bas, médian et haut
    ou: str                             # le tableau ou le graphique, la page, l'effectif
    annee_des_prix: int
    taxes: str                          # HT, TTC, ou ce que la source en dit, avec sa marque
    perimetre: str                      # à quoi la source s'applique, avec sa marque
    source: str
    logement: bool                      # vrai : relevé sur des logements ; ailleurs, c'est un emprunt [H]
    puissance_kwc: Optional[Tuple[float, float]] = None     # la classe de puissance de la source, pour le PV

    @property
    def une_seule_valeur(self) -> bool:
        return self.bas == self.median == self.haut


def _isolation(mesure: str, bas: float, median: float, haut: float, n: int) -> Reference:
    return Reference(mesure, "m² d'isolant posé", bas, median, haut, "[S]",
                     f"tableau 4, p. 18, quartile bas, médiane, quartile haut, {n} données", 2018,
                     _HT_2018 + " ; le tableau 4 ne le répète pas",
                     _LOGEMENT_2018 + " ; prix de 2018 redressés par l'indice IPEA au 2e trimestre 2018 (p. 15)",
                     ETUDE_DES_PRIX, True)


def _ventilation(mesure: str, bas: float, median: float, haut: float, n: int) -> Reference:
    return Reference(mesure, "installation", bas, median, haut, "[S]",
                     f"tableau 21, p. 34, quartile bas, médiane, quartile haut, {n} données", 2018, _HT_2018,
                     _LOGEMENT_2018 + " ; changement ou installation de l'appareil", ETUDE_DES_PRIX, True)


# La clé que l'étude écrit dans prix_de_reference, et ce qu'elle demande.
REFERENCES: Dict[str, Reference] = {
    "isolation_murs_par_l_exterieur_m2": _isolation("isolation des murs par l'extérieur", 111, 148, 181, 372),
    "isolation_murs_par_l_interieur_m2": _isolation("isolation des murs par l'intérieur", 42, 55, 71, 102),
    "isolation_combles_perdus_m2": _isolation("isolation des combles perdus", 26, 40, 57, 715),
    "isolation_rampants_m2": _isolation("isolation des rampants", 48, 65, 89, 204),
    "isolation_plancher_bas_m2": _isolation("isolation du plancher bas", 40, 49, 60, 104),
    "fenetres": Reference(
        "changement de fenêtre", "fenêtre posée", 381, 563, 850, "[S]",
        "tableau 17, p. 30, quartile bas, médiane, quartile haut, 471 données ; 1,55 m² de vitrage en médiane (p. 30)",
        2018, _HT_2018, _LOGEMENT_2018 + " ; prix unitaire, une fenêtre (ni porte-fenêtre, ni fenêtre de toit)",
        ETUDE_DES_PRIX, True),
    "ventilation_simple_flux": _ventilation("ventilation simple flux", 672, 876, 1193, 27),
    "ventilation_hygro_b": _ventilation("ventilation hygro B", 870, 1155, 1426, 144),
    "ventilation_double_flux": _ventilation("ventilation double flux", 3508, 4493, 5504, 19),
    "pompe_a_chaleur_air_eau": Reference(
        "pompe à chaleur air-eau", "installation", 9797, 12668, 14846, "[S]",
        "tableau 11, p. 24, quartile bas, médiane, quartile haut, 48 données ; puissance médiane 11 kW (tableau 12, "
        "p. 24)", 2018, _HT_2018, _LOGEMENT_2018 + " ; changement d'appareil de chauffage", ETUDE_DES_PRIX, True),
    "photovoltaique_toiture_36_a_100_kwc": Reference(
        "photovoltaïque sur toiture, de 36 à 100 kWc, en injection", "kWc", 1115, 1115, 1115, "[S]",
        "graphique 29, p. 43, année 2022 ; une seule valeur, pas de fourchette ; la valeur de 2022 est celle de 2020 "
        "extrapolée par l'ADEME (tableau 6, p. 44)", 2022, "HT [S] (graphique 29)",
        "[S] installations de 36 à 100 kWc sur toiture, en injection, tous usages ; euros courants de 2022",
        COUTS_DES_RENOUVELABLES, False, (36.0, 100.0)),
    "photovoltaique_surimpose_3_kwc": Reference(
        "photovoltaïque résidentiel de 3 kWc surimposé, en injection", "kWc", 3321, 3321, 3321, "[S]",
        "tableau 5, p. 40, année 2022 ; une seule valeur, pas de fourchette ; les valeurs de 2021 et 2022 sont celles "
        "de 2020 extrapolées par l'ADEME (p. 40)", 2022, "TTC [S] (tableau 5)",
        "[S] résidentiel, installation de 3 kWc surimposée, en injection ; euros courants de 2022",
        COUTS_DES_RENOUVELABLES, True, (3.0, 3.0)),
    "photovoltaique_surimpose_9_kwc": Reference(
        "photovoltaïque résidentiel de 9 kWc surimposé, en injection", "kWc", 2547, 2547, 2547, "[S]",
        "tableau 5, p. 40, année 2022 ; une seule valeur, pas de fourchette ; les valeurs de 2021 et 2022 sont celles "
        "de 2020 extrapolées par l'ADEME (p. 40)", 2022, "TTC [S] (tableau 5)",
        "[S] résidentiel, installation de 9 kWc surimposée, en injection ; euros courants de 2022",
        COUTS_DES_RENOUVELABLES, True, (9.0, 9.0)),
    "pompe_a_chaleur_geothermique_sondes": Reference(
        "pompe à chaleur eau glycolée-eau sur sonde verticale, 7 à 8 kW thermiques", "installation", 29080, 29080,
        29080, "[S]",
        "graphiques 91, p. 115, année 2022, dont 10 000 € liés aux captages (le forage) ; une seule valeur, pas de "
        "fourchette", 2022, "HT [S] (graphiques 91)",
        "[S] PAC géothermique individuelle de 7 à 8 kW thermiques, chez le particulier ; euros courants de 2022",
        COUTS_DES_RENOUVELABLES, True),
}

# Ce qu'une étude pourrait demander et qu'aucune source publique lue ne chiffre : refusé, le coût se donne.
SANS_SOURCE: Dict[str, str] = {
    "bso": "les brise-soleil orientables", "brise_soleil": "les brise-soleil", "stores": "les stores",
    "store_toile": "les stores en toile", "volets": "les volets", "volets_roulants": "les volets roulants",
    "casquette": "les casquettes", "casquettes": "les casquettes", "lames": "les lames",
    "protections_solaires": "les protections solaires", "toit_frais": "le toit frais",
    "vegetation": "la végétation", "arbres": "les arbres", "mur_vegetal": "les murs végétaux",
    "triple_vitrage": "le triple vitrage",
}

_MARQUE = re.compile(r"\[(S|H)\b")


def controler_les_marques(references: Dict[str, Reference]) -> None:
    """Refuse une référence dont la valeur, les taxes ou le périmètre ne portent pas de marque [S] ou [H]."""
    for cle, ref in references.items():
        for quoi, texte in (("marque", ref.marque), ("taxes", ref.taxes), ("perimetre", ref.perimetre)):
            if not _MARQUE.search(texte):
                raise ValueError(f"coût de référence « {cle} » : {quoi} sans marque [S] ou [H] : {texte!r}")
        if not ref.bas <= ref.median <= ref.haut:
            raise ValueError(f"coût de référence « {cle} » : bas, médian, haut dans le désordre")


controler_les_marques(REFERENCES)


def refus(cle: str) -> str:
    """Pourquoi une mesure ne se chiffre pas par référence : sans source publique, ou inconnue."""
    if cle in SANS_SOURCE:
        return (f"« {cle} » : aucune source publique n'a été trouvée pour le coût de {SANS_SOURCE[cle]} ; donner ce "
                f"coût dans investissement_eur (le devis, ou un prix connu)")
    return f"« {cle} » : mesure inconnue ; coûts de référence connus : {', '.join(REFERENCES)}"


def emprunt(ref: Reference, usage: Optional[str]) -> Optional[str]:
    """Le mot à dire quand une référence relevée sur des logements sert à un autre usage."""
    if ref.logement and usage is not None and usage != "logement":
        return f"emprunté aux logements pour un usage {usage} [H]"
    return None


def hors_classe(ref: Reference, quantite: float) -> Optional[str]:
    """Le mot à dire quand une puissance demandée sort de la classe de la source."""
    if ref.puissance_kwc is None:
        return None
    bas, haut = ref.puissance_kwc
    if bas <= quantite <= haut:
        return None
    classe = f"{bas:g} kWc" if bas == haut else f"{bas:g} à {haut:g} kWc"
    return f"{quantite:g} kWc demandés, hors de la classe de la source ({classe}) : prix par kWc emprunté [H]"

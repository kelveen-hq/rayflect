"""Des coûts de référence, à la demande : quelques prix publiés, chacun avec sa nature (quartiles, ou valeur seule) et sa page.

RAYFLECT NE SUPPOSE TOUJOURS AUCUN COÛT. Ces prix ne s'appliquent jamais seuls : une étude les demande, mesure par
mesure, dans [scenario.cout], avec la quantité qu'ELLE donne (rayflect.rentabilite) :

    [scenario.cout]
    prix_de_reference = { isolation_murs_par_l_exterieur_m2 = 420, fenetres = 24 }

La quantité est celle de l'unité de la mesure : m² d'isolant posé, nombre de fenêtres ou d'installations, kWc.
Rayflect ne la lit pas dans le modèle : l'aire d'isolant posé n'est pas l'aire des murs du modèle (tableaux, retours,
débords), le nombre de fenêtres n'y est pas (seulement leur surface vitrée).

CE SONT DES CITATIONS, PAS UNE BASE. Les études citées ne sont pas sous licence ouverte : seules quelques valeurs en sont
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

Aucune actualisation n'est faite : aucune des études ne donne de coefficient pour porter ses prix à une autre
année, et Rayflect n'en invente pas. Le compte rendu dit l'année des prix et qu'ils ne sont pas actualisés.

LA VÉGÉTATION ET LE TOIT CLAIR (ajoutés après la recherche du 16/12/2026) : 6 prix, tous à UNE SEULE VALEUR. Aucun n'est
un quartile : la source donne un chiffre, jamais bas, médiane et haut. Le retour ne s'élargit donc pas. Leur année et
leurs taxes sont dites « non dit par la source » quand elles ne le sont pas ; jamais supposées.
  - Plante & Cité, « murs végétalisés », mars 2013 (enquête de 2012) : 700 € HT/m² pour végétaliser une façade ; l'entretien
    lu (environ 60 € HT/m² par an) n'est pas ajouté au calcul : il se donne dans entretien_eur_an.
  - ADEME, « Rafraîchir les villes », 2021 : toiture extensive 60 €/m², arbre planté 1 000 € ; ESPACE URBAIN PUBLIC, pas un
    bâtiment ; ni l'année des prix ni les taxes ne sont dites.
  - CSTB, rapport de 2024 pour la DHUP : toit clair à 20, 25 et 35 € HT/m². Ce sont des PRIX DE FOURNISSEUR, tirés d'un
    article commercial et repris par le rapport, avec des durées de vie de 5, 8 et 20 ans que le fournisseur annonce (le
    rapport juge la dernière excessive) : une hypothèse de calcul, pas un prix observé de chantier.

SANS SOURCE PUBLIQUE TROUVÉE (recherche refaite le 16/12/2026) : les protections solaires (brise-soleil, casquette,
BSO, stores, volets roulants, lames) et les serres ou vérandas accolées, le triple vitrage, et tout le tertiaire mesure
par mesure. Aucun prix français ouvert ; les seuls prix lus sont américains, ou hors bâtiment, ou une fourniture sans
pose, et ne sont pas repris. Pour elles, le coût se donne : investissement_eur.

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
PLANTE_ET_CITE = ("Plante & Cité, Arrdhor, Critt Horticole, « Enquête et retour d'expériences de gestionnaires de murs "
                  "végétalisés », extrait de l'étude, mars 2013 (enquête de 2012), 5 p., copie lue : https://www."
                  "plante-et-cite.fr/files/ressource/file:883")
ADEME_RAFRAICHIR = ("ADEME (rédacteurs TRIBU et Cerema), « Rafraîchir les villes, des solutions variées », réf. 011441, "
                    "mars 2021, 80 p., copie lue : https://www.nature-en-ville.com/sites/nature-en-ville/files/document/"
                    "2021-06/recueil_rafraichissement_urbain_011441.pdf")
CSTB_PEINTURES = ("CSTB, « Étude d'impact des peintures réfléchissantes mises en œuvre en toiture de bâtiments tertiaires », "
                  "version 1, 25/06/2024, réf. DEB/R2EB 2024-105-BeR/EH, pour la DHUP, 112 p., copie lue : https://rt-re-"
                  "batiment.developpement-durable.gouv.fr/IMG/pdf/rapport_-_impact_des_peintures_reflechissantes_en_"
                  "toiture_de_batiments_tertiaires.pdf")
LU_LE = "lu le 12/12/2026"
RELU_LE = "relu le 16/12/2026"
NON_DIT = "non dit par la source"

_LOGEMENT_2018 = ("[S] logement, habitat individuel (moins de 5 % de collectif dans les données, p. 15), gestes de "
                  "rénovation de ménages, hors travaux induits (p. 12)")
_HT_2018 = "HT [S] (« tous les prix », p. 12)"


@dataclass(frozen=True)
class Reference:
    """Le prix d'une mesure, cité : par unité posée, en euros de son année."""
    mesure: str                         # en clair
    unite: str                          # l'unité de la quantité que l'étude donne
    bas: float                          # quartile bas, ou la valeur seule
    median: float                       # la médiane ; la valeur seule si la source n'en donne qu'une
    haut: float                         # quartile haut, ou la valeur seule
    marque: str                         # [S] lue, [H] supposée : d'où viennent bas, médian et haut
    ou: str                             # le tableau ou le graphique, la page, l'effectif
    annee_des_prix: Optional[int]       # None : l'année des prix n'est pas dite par la source, jamais supposée
    taxes: str                          # HT, TTC, ou ce que la source en dit, avec sa marque
    perimetre: str                      # à quoi la source s'applique, avec sa marque
    source: str
    logement: bool                      # vrai : relevé sur des logements ; ailleurs, c'est un emprunt [H]
    puissance_kwc: Optional[Tuple[float, float]] = None     # la classe de puissance de la source, pour le PV
    lecture: str = ""                   # ce qu'est la valeur seule : chiffre rond, hypothèse de rapport, prix de fournisseur

    @property
    def une_seule_valeur(self) -> bool:
        """Vrai : la source donne UN chiffre, ni quartiles ni fourchette ; bas, médian et haut en sont la copie."""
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
    # La végétation et le toit clair (relu le 16/12/2026) : des valeurs seules, jamais des quartiles.
    "mur_vegetalise_m2": Reference(
        "mur végétalisé, réalisation", "m² de mur végétalisé", 700, 700, 700, "[S]",
        "p. 3 de l'extrait (« de l'ordre de 700 € HT/m² » pour végétaliser une façade) ; une seule valeur, ni quartiles ni "
        "fourchette ; la source ne dit pas d'où vient ce chiffre (le recensement et l'enquête portent sur l'entretien) ; "
        "L'ENTRETIEN LU, environ 60 € HT/m² par an (p. 4, moyenne de 20 questionnaires, main-d'œuvre ou sous-traitance, hors "
        "eau et électricité), N'EST PAS AJOUTÉ : il se donne dans entretien_eur_an", None, "HT [S] (« 700 € HT/m² », p. 3)",
        "[S] murs végétalisés extérieurs de France, hors gabions et murs séparatifs (p. 2), tels qu'ils étaient en 2012 ; "
        "posé ou fourni, année des prix : " + NON_DIT + " [S]", PLANTE_ET_CITE, False, None,
        "chiffre rond (« de l'ordre de ») tiré d'une enquête de gestionnaires, publiée en 2013"),
    "toiture_vegetalisee_extensive_m2": Reference(
        "toiture végétalisée extensive, investissement", "m² de toiture", 60, 60, 60, "[S]",
        "p. 35, rubrique « Coût global » (« systèmes extensifs 60 €/m² » ; les systèmes intensifs, 100 à 200 €/m², ne sont "
        "pas repris) ; une seule valeur", None, NON_DIT + " [S] (p. 35)",
        "[S] ESPACE URBAIN, brochure sur le rafraîchissement des villes, pas un bâtiment précis ; coût d'investissement, "
        "posé ou fourni : " + NON_DIT + " ; année des prix : " + NON_DIT + " (brochure de 2021) [S]", ADEME_RAFRAICHIR, False,
        None, "chiffre unique d'une brochure de synthèse, sans méthode ni année dites"),
    "arbre_plante_espace_urbain": Reference(
        "arbre planté (espace urbain)", "arbre", 1000, 1000, 1000, "[S]",
        "p. 31, rubrique « Coût global » (« Coût d'investissement : 1000 €/arbre (plantation, fosse..) » ; l'exploitation, "
        "élagage 50 € par arbre et par an, n'est pas reprise) ; une seule valeur", None, NON_DIT + " [S] (p. 31)",
        "[S] ESPACE URBAIN PUBLIC (rues, places), pas le terrain d'un bâtiment ; plantation et fosse comprises ; année des "
        "prix : " + NON_DIT + " (brochure de 2021) [S]", ADEME_RAFRAICHIR, False, None,
        "chiffre unique d'une brochure de synthèse ; une autre source publique donne 300 à 3 500 € l'unité selon la taille "
        "et l'essence, non reprise : une fourchette sans médiane"),
    "toit_clair_entree_de_gamme_m2": Reference(
        "toit clair, entrée de gamme", "m² de toiture", 20, 20, 20, "[S]",
        "p. 71/112, § 4.2 « Les hypothèses de calcul » (« entrée de gamme », durée de vie 5 ans, 20 € HT/m²) ; une "
        "seule valeur", None, "HT [S] (« 20 € HT/m² », p. 71)",
        "[S] toiture de bâtiment tertiaire, peinture réfléchissante ; PRIX DE FOURNISSEUR tiré d'un article commercial "
        "(non nommé ici) et repris par le rapport, pas un prix de chantier ; durée de vie annoncée par ce fournisseur : "
        "5 ans ; entretien 1 € par m² dans le rapport, non ajouté ; posé ou fourni, année des prix : " + NON_DIT +
        " [S]", CSTB_PEINTURES, False, None,
        "hypothèse économique d'un rapport public, prix de fournisseur"),
    "toit_clair_moyenne_gamme_m2": Reference(
        "toit clair, moyen de gamme", "m² de toiture", 25, 25, 25, "[S]",
        "p. 71/112, § 4.2 « Les hypothèses de calcul » (« moyen de gamme », durée de vie 8 ans, 25 € HT/m²) ; une "
        "seule valeur", None, "HT [S] (« 25 € HT/m² », p. 71)",
        "[S] toiture de bâtiment tertiaire, peinture réfléchissante ; PRIX DE FOURNISSEUR tiré d'un article commercial "
        "(non nommé ici) et repris par le rapport, pas un prix de chantier ; durée de vie annoncée par ce fournisseur : "
        "8 ans ; entretien 1 € par m² dans le rapport, non ajouté ; posé ou fourni, année des prix : " + NON_DIT +
        " [S]", CSTB_PEINTURES, False, None,
        "hypothèse économique d'un rapport public, prix de fournisseur"),
    "toit_clair_haut_de_gamme_m2": Reference(
        "toit clair, haut de gamme", "m² de toiture", 35, 35, 35, "[S]",
        "p. 71/112, § 4.2 « Les hypothèses de calcul » (« haut de gamme », durée de vie 20 ans, 35 € HT/m²) ; une "
        "seule valeur ; le rapport juge cette durée de vie de 20 ans excessive selon ses experts", None,
        "HT [S] (« 35 € HT/m² », p. 71)",
        "[S] toiture de bâtiment tertiaire, peinture réfléchissante ; PRIX DE FOURNISSEUR tiré d'un article commercial "
        "(non nommé ici) et repris par le rapport, pas un prix de chantier ; durée de vie annoncée par ce fournisseur : "
        "20 ans ; entretien 1 € par m² dans le rapport, non ajouté ; posé ou fourni, année des prix : " + NON_DIT +
        " [S]", CSTB_PEINTURES, False, None,
        "hypothèse économique d'un rapport public, prix de fournisseur"),
}

# Ce qu'une étude pourrait demander et qu'aucune source publique lue ne chiffre : refusé, le coût se donne.
SANS_SOURCE: Dict[str, str] = {
    "bso": "les brise-soleil orientables", "brise_soleil": "les brise-soleil", "stores": "les stores",
    "store_toile": "les stores en toile", "volets": "les volets", "volets_roulants": "les volets roulants",
    "casquette": "les casquettes", "casquettes": "les casquettes", "lames": "les lames",
    "protections_solaires": "les protections solaires", "serre": "les serres accolées", "veranda": "les vérandas",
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
        if ref.annee_des_prix is None and NON_DIT not in ref.perimetre:
            raise ValueError(f"coût de référence « {cle} » : année des prix absente, à dire « {NON_DIT} »")


controler_les_marques(REFERENCES)


def refus(cle: str) -> str:
    """Pourquoi une mesure ne se chiffre pas par référence : sans source publique, ou inconnue."""
    if cle in SANS_SOURCE:
        return (f"« {cle} » : aucune source publique n'a été trouvée pour le coût de {SANS_SOURCE[cle]} (recherche "
                f"refaite le 16/12/2026) ; donner ce coût dans investissement_eur (le devis, ou un prix connu)")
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

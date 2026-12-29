# D'où viennent les données

Ce que Rayflect demande à des services publics, ce qu'il en fait, et les choix de calendrier, de climat et d'usage
qui en découlent. Chaque valeur d'une étude porte sa marque : `[S]` lue dans une source citée, `[D]` déduite d'une
valeur lue, `[H]` hypothèse à remplacer. Le résumé est dans le [README](../README.md#doù-viennent-les-valeurs).

Rayflect ne redistribue aucune donnée. Il les demande à des services publics, les contrôle, et les garde dans
un cache hors du dépôt (`rayflect cache` dit où).

| Donnée | Service | Module |
|---|---|---|
| Météo d'une année type, heure par heure, partout en Europe, lue en temps universel et écrite en heure normale du lieu | [PVGIS](https://re.jrc.ec.europa.eu/pvg_tools/fr/) 5.3 de la Commission européenne, par son interface de programmation | `io/meteo` |
| Position d'une adresse, commune, altitude | Géocodeur et altimétrie de l'[IGN](https://geoservices.ign.fr), France | `lieu` |
| Bâtiments voisins et leur hauteur | BD TOPO de l'IGN, France | `environnement` |
| Le bâtiment d'une adresse : contour, hauteur, étages, usage, date, murs mitoyens, part vitrée d'un DPE | Géocodeur de l'IGN (BAN), [RNB](https://rnb.beta.gouv.fr), BD TOPO de l'IGN, [BDNB](https://bdnb.io) du CSTB par son API ouverte, France | `io/depuis_adresse` |
| Prix de l'électricité et du gaz | [Eurostat](https://ec.europa.eu/eurostat) | `energie` |
| Coûts de référence de quelques mesures, seulement à la demande de l'étude : des citations, pas une base | 2 études de l'ADEME, lues le 12/12/2026 (ci-dessous) | `couts_de_reference` |
| Carbone des matériaux | [Base Empreinte](https://base-empreinte.ademe.fr) de l'ADEME, et ICE V3 cité par l'IStructE ; les isolants, par m² et par résistance, dans les données environnementales par défaut du ministère (INIES) ; à remplacer par une FDES de la base [INIES](https://www.base-inies.fr) | `carbone` |
| Une année réelle heure par heure, depuis 1950 | Réanalyses ERA5-Land et ERA5 de [Copernicus](https://climate.copernicus.eu), par l'API d'archives d'[Open-Meteo](https://open-meteo.com) | `io/climats` |
| Le climat de 2040 à 2049 | 7 modèles CMIP6 HighResMIP, par l'API climatique d'[Open-Meteo](https://open-meteo.com) | `io/climats` |
| Une année réelle mesurée, heure par heure (`source_de_l_annee_reelle = "station"`) | Données climatologiques de base horaires de [Météo-France](https://www.data.gouv.fr/datasets/donnees-climatologiques-de-base-horaires/) à la station la plus proche, complétées par l'API horaire de [NASA POWER](https://power.larc.nasa.gov) (partage direct / diffus, rayonnement du ciel, nébulosité) | `io/annee_mesuree` |
| Une année type de 12 mois mesurés, 2010-2024 (`climat = "type_mesuree"`) | Les mêmes mesures de Météo-France et NASA POWER, mois choisis par la statistique de Finkelstein-Schafer (EN ISO 15927-4) | `io/annee_type_mesuree` |

**Les coûts de référence sont des citations, pas une base redistribuée.** Rayflect ne suppose aucun coût ; une étude
peut en demander, mesure par mesure, dans `[scenario.cout] prix_de_reference = { mesure = quantité }`, la quantité
étant celle de l'étude (m² d'isolant posé, fenêtres, installations, kWc). Les études d'où ils viennent (2 de l'ADEME, une brochure de l'ADEME de 2021, un rapport du CSTB de 2024, un extrait de
Plante & Cité de 2013) ne sont pas sous licence ouverte : seules quelques valeurs en sont reprises, au titre de la courte citation (code de la propriété
intellectuelle, art. L122-5), chacune avec son titre, son éditeur, son année, son tableau et sa page ; aucun tableau
n'est recopié en entier, aucun texte des études non plus. Les valeurs elles-mêmes ne sont pas reproduites ici :
elles se lisent dans les études, au tableau et à la page donnés, et le compte rendu d'une étude cite celles qu'elle
a demandées.

| Mesure (clé) | Unité du prix | Où le lire | Année des prix, taxes |
|---|---|---|---|
| Isolation des murs par l'extérieur (`isolation_murs_par_l_exterieur_m2`) | par m² d'isolant posé ; quartile bas, médiane, quartile haut | ADEME 2018, tableau 4, p. 18 | 2018, HT |
| Isolation des murs par l'intérieur (`isolation_murs_par_l_interieur_m2`) | par m² d'isolant posé ; quartile bas, médiane, quartile haut | id. | 2018, HT |
| Combles perdus (`isolation_combles_perdus_m2`) | par m² d'isolant posé ; quartile bas, médiane, quartile haut | id. | 2018, HT |
| Rampants (`isolation_rampants_m2`) | par m² d'isolant posé ; quartile bas, médiane, quartile haut | id. | 2018, HT |
| Plancher bas (`isolation_plancher_bas_m2`) | par m² d'isolant posé ; quartile bas, médiane, quartile haut | id. | 2018, HT |
| Fenêtre (`fenetres`) | par fenêtre posée ; quartile bas, médiane, quartile haut | ADEME 2018, tableau 17, p. 30 | 2018, HT |
| Ventilation simple flux (`ventilation_simple_flux`) | par installation ; quartile bas, médiane, quartile haut | ADEME 2018, tableau 21, p. 34 | 2018, HT |
| Ventilation hygro B (`ventilation_hygro_b`) | par installation ; quartile bas, médiane, quartile haut | id. | 2018, HT |
| Ventilation double flux (`ventilation_double_flux`) | par installation ; quartile bas, médiane, quartile haut | id. | 2018, HT |
| Pompe à chaleur air-eau (`pompe_a_chaleur_air_eau`) | par installation ; quartile bas, médiane, quartile haut | ADEME 2018, tableau 11, p. 24 | 2018, HT |
| Photovoltaïque sur toiture de 36 à 100 kWc, en injection (`photovoltaique_toiture_36_a_100_kwc`) | par kWc ; une seule valeur | ADEME 2024, graphique 29, p. 43 | 2022, HT |
| Photovoltaïque résidentiel de 3 kWc surimposé (`photovoltaique_surimpose_3_kwc`) | par kWc ; une seule valeur | ADEME 2024, tableau 5, p. 40 | 2022, TTC |
| Photovoltaïque résidentiel de 9 kWc surimposé (`photovoltaique_surimpose_9_kwc`) | par kWc ; une seule valeur | id. | 2022, TTC |
| PAC eau glycolée-eau sur sonde verticale, 7 à 8 kW thermiques (`pompe_a_chaleur_geothermique_sondes`) | par installation ; une seule valeur | ADEME 2024, graphiques 91, p. 115 | 2022, HT |

- ADEME 2018 : ADEME, I Care & Consult, EP, EMENDA, « Rénovation énergétique des logements : étude des prix »,
  rapport de synthèse, 47 p. ; le rapport se cite en 2018, la copie lue a été mise en ligne en 2019
  ([copie lue](https://www.precarite-energie.org/wp-content/uploads/2019/11/renovation-energetique-logements-etude-prix-2019.pdf)).
  Des gestes de rénovation de ménages recueillis en 2018 : l'habitat individuel, moins de 5 % de collectif (p. 15).
  « Tous les prix s'entendent en hors taxe » (p. 12), ce que les tableaux ne répètent pas ; les prix de l'isolation
  sont redressés par l'indice IPEA au 2e trimestre 2018 (p. 15).
- ADEME 2024 : ADEME, « Évolution des coûts des énergies renouvelables et de récupération en France entre 2012 et
  2022 », rapport final, édition 2024, 188 p.
  ([copie lue](https://images.connaissancedesenergies.org/articles/pdf-actualites/evolution-cout-energies-renouvelables-et-recuperation-entre-2012-2022-rapport-final-web.pdf)),
  euros courants de 2022. Les valeurs de 2022 du photovoltaïque sont celles de 2020 extrapolées par l'ADEME (p. 40
  et 44).

Le retour sort en fourchette : bas avec le quartile bas, haut avec le quartile haut ; une valeur seule ne s'élargit
pas. **Les prix ne sont pas actualisés** : aucune des études ne donne de coefficient pour les porter à une autre
année, et Rayflect n'en suppose aucun ; ils sont comparés tels quels aux prix de l'énergie de l'étude (Eurostat, ou
ceux donnés). Une référence relevée sur des logements, demandée pour un autre usage, est acceptée et dite empruntée
[H], comme les ponts thermiques hors logement. Depuis la recherche du 16/12/2026, 6 prix **à une seule valeur** (jamais des quartiles : le retour ne s'élargit pas) se
demandent aussi : un mur végétalisé (Plante & Cité, 2013, enquête de 2012, HT ; l'entretien lu n'est pas ajouté, il se
donne), une toiture végétalisée extensive et un arbre planté (ADEME, 2021, espace urbain public, année et taxes non
dites par la source), et le toit clair en 3 gammes (CSTB, 2024, HT : des **prix de fournisseur** repris par un rapport
public, avec des durées de vie de 5, 8 et 20 ans, la dernière jugée excessive). Une année ou des taxes non dites par
la source restent dites ainsi, jamais supposées. Aucune source publique n'a été trouvée (recherche refaite le
16/12/2026) pour les protections solaires (brise-soleil, casquette, BSO, stores, volets roulants, lames), les serres
ou vérandas accolées, le triple vitrage, ni pour le tertiaire mesure par mesure : pour elles, Rayflect refuse `prix_de_reference` et
demande le coût (`investissement_eur`). Exemple : [exemples/couts_de_reference](../exemples/couts_de_reference/LISEZMOI.md).

Le géocodeur et la BD TOPO de l'IGN, le RNB et la BDNB du CSTB sont publiés sous la Licence Ouverte 2.0 (Etalab) :
un bâtiment écrit depuis eux les cite, avec la date de la demande ; le compte rendu de `rayflect releve --adresse`
donne la source, la licence et la page lue de chacun.

La part vitrée d'un DPE (`pourcentage_surface_baie_vitree_exterieur`, table `batiment_groupe_dpe_representatif_logement`
de la BDNB) est, d'après le dictionnaire de la BDNB (millésime 2026-02.b), « rapportée à la surface totale des murs
extérieurs ». Recalculée le 10/12/2026 sur 32 DPE de l'API, elle vaut toutes les baies (horizontales comprises)
divisées par la somme des murs extérieurs opaques, de ces baies et des portes : une part de l'aire brute des parois,
comme la part vitrée de Rayflect, qui la reprend telle quelle [D]. Sans elle, une maison ou un logement collectif
reçoit des baies de 1/6 de sa surface habitable [S : arrêté du 26 octobre 2010 (RT2012), article 20, un minimum du
neuf pris par défaut], estimée à emprise × niveaux × un coefficient du type et du nombre de niveaux, réparties sur ses
façades libres et plafonnées à 1/3 de la façade. Le coefficient [S] est la médiane, arrondie à 0,05, de surface
habitable du DPE / (`s_geom_groupe` × `nb_niveau`) sur un tirage du 20/12/2026 qui joint la table des DPE à
`batiment_groupe_complet` et `batiment_groupe` (groupes d'un seul polygone, un seul logement pour une maison) : maison
à 1 niveau 0,80 (109 maisons, quartiles 0,66 et 0,95), à 2 niveaux 0,55 (144 ; 0,47 et 0,69), à 3 et plus 0,50 (84 ;
0,41 et 0,61) ; logement collectif de 1 à 4 niveaux 0,55 (73 immeubles ; 0,46 et 0,76), de 5 et plus 0,60 (31 ; 0,35 et
0,71). `nb_niveau` vient des fichiers fonciers (`batiment_groupe_ffo_bat`) ; Rayflect prend d'abord `nombre_d_etages`
de la BD TOPO, dont la définition n'est pas relue. Repère [D] : sur un tirage de 400 DPE dans la même table le 20/12/2026, les médianes de baies / surface
habitable valent 0,158 (maisons), 0,153 (appartements) et 0,164 (immeubles) ; pas un recensement, et le critère posé
avant ce tirage n'y est pas tenu (`verification/part_vitree_bdnb.py`, rejouable, qui le dit). Pour le tertiaire, aucune source française n'a été
lue : 0,2 reste une hypothèse ; seul repère, américain, les bâtiments de référence du DOE (Deru et al.,
NREL/TP-5500-46861, 2011, tableau 13 : 0,21 à 0,38 pour les bureaux, 0,33 à 0,35 pour les écoles, sans écart par époque).

L'année type de PVGIS est demandée au format JSON, horodatée en temps universel, et Rayflect écrit lui-même le
fichier EPW en heure normale du lieu, comme EnergyPlus le lit : la température de la ligne h à l'instant h, le
rayonnement au milieu de l'heure. Le fichier EPW de PVGIS se déclare à l'heure locale sans l'être : à Bordeaux son
rayonnement tombait 40 minutes après l'heure où EnergyPlus le place, à Athènes sa température était celle de l'heure
d'avant (mesuré les 29/11 et 01/12/2026, voir l'en-tête de `io/meteo`). Il n'en sert plus que la ligne LOCATION, pour
le fuseau du lieu. Le fichier écrit porte une marque dans son en-tête. Un fichier météo donné (`meteo = "fichier.epw"`) remplace celui de PVGIS : une station proche, un fichier de
bureau d'études. Il est cru tel qu'il se déclare, sans réécriture. Les limites d'une année type sont écrites dans la
feuille de route, branche 0.

Une année type est un tirage de 12 mois : passer de PVGIS 5.2 à 5.3 (SARAH3, 2005 à 2023) a déplacé le chauffage de
l'étude du guide de 17 % à Bordeaux (20 941 à 17 436 kWh, mesuré le 01/12/2026) sans changer le classement des
scénarios ; il faut lire les chiffres absolus sous l'année type comme un ordre de grandeur et comparer des scénarios
entre eux, et jouer des années réelles (`climat = 2022`) donne la dispersion.

Les usages (`usage`) sont ceux des scénarios conventionnels de la RE2020 : bureau, enseignement, logement, santé
(`sante`, un établissement avec hébergement, occupé jour et nuit) et local d'activité (`activite`, un atelier ou un
entrepôt chauffé occupé de 8 h à 18 h en semaine, chauffé à 15 °C comme le veut la RE2020, sans apport de procédé :
ses machines se donnent par `[usage_regle] apports_w_m2`, un élément `appareil` à heures fixes ou un élément `apport_horaire`),
hébergement (`hebergement`, la partie nuit d'un hôtel de 0 à 2 étoiles, usage 8 de la RE2020), commerce (`commerce`,
ouvert du lundi au samedi de 7 h à 22 h, usage 17, fermé seulement le 1er janvier, le 1er mai et le 25 décembre) et
industrie en 3 × 8 h (`industrie_3x8`, usage 23, occupée jour et nuit, chauffée à 15 °C, sans apport de procédé lui
non plus). Les valeurs, leur page et leurs hypothèses sont dans `hypotheses` et `config/consignes`.

Une école (`enseignement`) ferme pendant les vacances scolaires de sa zone, aux dates du calendrier scolaire publié par
le ministère de l'Éducation nationale (jeu `fr-en-calendrier-scolaire`, zones A, B et C, de 2017-2018 à 2026-2027) ;
la zone se déduit du département par son académie, ou se donne par `[lieu] zone_scolaire = "B"` (la Corse et
l'outre-mer ont leur propre calendrier, non couvert : la zone y est demandée). Pendant les vacances, la RE2020 met
l'école en réduit de plus de 48 h (Th-BCE 2020, p. 24, et son classeur des scénarios) : chauffage à 7 °C,
climatisation à 30 °C ; `[usage_regle] chauffage_vacances_c` change le chauffage. `[lieu] vacances_scolaires = false`
redonne l'ancien calcul : fermée du 7 juillet au 31 août seulement, chauffée comme en classe le reste de l'année.

Le chauffage d'une étude n'est pas seulement de l'air soufflé : un radiateur cède une part de sa chaleur en
rayonnement, qui arrive sur les parois et les fait perdre davantage. L'émetteur type de l'usage est pris par défaut
(radiateurs à eau à 0,3 de part rayonnante dans des bureaux non climatisés, une école, un logement, un établissement
de santé ; soufflage dans des bureaux climatisés et dans un local d'activité, par aérothermes ou roof-top), et se
change par `emetteur = "plancher_chauffant"` ou `part_rayonnante = 0.5` (`emetteur`). À
consigne d'air égale, une part de 0,3 ajoute environ 7 % au chauffage d'un soufflage.

La puissance d'une pompe à chaleur air-eau baisse quand il fait froid dehors et quand l'eau qu'elle chauffe est chaude.
Rayflect la lit, par défaut, dans la régression de [hplib](https://github.com/FZJ-IEK3-VSA/hplib) (Tjaden, Hoops et
Rösken, doi:10.5281/zenodo.5521597 ; base sous licence CC BY 4.0, tirée des mesures de certification Heat Pump Keymark),
son modèle générique air-eau à vitesse fixe (tout-ou-rien), rapportée à 7 °C dehors et 35 °C de départ : 0,63 par -7 °C
à 35 °C, 0,63 par -5 °C à 45 °C. Elle n'est lue que de -15 à 20 °C dehors et de 35 à 55 °C de départ. Sous 35 °C de
départ (un plancher), la valeur de 35 °C est prise : la puissance un peu sous-estimée, du côté prudent. Au-dessus de
55 °C (des radiateurs anciens) ou sous -15 °C dehors, la valeur du bord serait optimiste (par -5 °C : 0,53 à 55 °C,
quand la régression prolongée donnerait 0,38 à 65 °C) : la convention de la Th-BCE la remplace, plafonnée par la valeur
du bord (par -5 °C : 0,26 juste au-dessus de 55 °C, 0,19 à 65 °C). Le saut au bord de 55 °C est assumé : au-delà, la
seule source lue est la convention. La règle vaut à chaque heure comme au jour de base, et le compte rendu le dit. hplib n'est pas une dépendance : ses 8 coefficients sont recopiés dans
`systemes`. À côté, la puissance requise est rendue par la convention réglementaire, la matrice par défaut de la méthode
Th-BCE 2020 (annexe III de l'arrêté du 4 août 2021, §8.23.3.3.1, p. 762 à 765 ; les mêmes coefficients que la Th-BCE
2012) : puissance absorbée × COP, 0,43 par -7 °C à 35 °C, 0,36 par -5 °C à 45 °C (0,41 au-delà de 100 kW). Elle tient
lieu d'essai et pénalise une machine qui n'en a pas : c'est un majorant, pas une estimation. `[energie.installation]
puissance_par_la_convention = true` la prend pour le calcul ; `puissance_par_la_courbe_air_air = true` redonne l'ancien
calcul, la courbe d'une PAC air-air d'EnergyPlus (0,65 par -5 °C, quel que soit le départ).

Les occupants, eux, vivent à l'heure légale : un bureau ouvert de 8 h à 18 h l'est à 8 h légales, soit 7 h en heure
normale l'été, et ferme les 11 jours fériés du code du travail (art. L3133-1). Le fuseau se déduit du lieu en France
(base IANA), se donne ailleurs par `[lieu] fuseau`. Les week-ends, les jours fériés et l'heure d'été sont ceux de
l'année de la météo quand elle en a une seule (une année réelle, l'été le plus chaud, ce même été vers 2040-2049), et
ceux de 2017, la convention de Honeybee, sous l'année type, qui mêle 12 années ; `[lieu] annee_du_calendrier = 2019`
les donne. `[lieu] heure_des_horaires = "normale"` et `jours_feries = false` redonnent l'ancien calcul (`horloge`).

Ce que font les occupants de leurs fenêtres vient de campagnes de mesure publiées, chacune citée avec sa page
(`comportements`) : la nuit et le jour en logement collectif l'été (CSTB, RENOPTIM, 76 logements, 2023) ; en bureaux,
la loi de Rijal et al. 2008 (Oxford et Aberdeen, mars 1996 à septembre 1997, 35 764 réponses de 219 personnes dans
10 bâtiments à ventilation naturelle), la part des fenêtres ouvertes selon la température de la pièce et celle du
dehors, logit(p) = -6,43 + 0,171 T pièce + 0,166 T dehors (p. 12, équation 3, et p. 35). Le point
« mesuré » de la fourchette des occupants (`--fourchette`) la joue dans un bureau non climatisé en option
(`fourchette_bureaux_loi_de_rijal = true`) ; par défaut, il garde les 60 % des jours du logement l'été. Elle relève
un état ouvert ou fermé, pas une aire ouverte : traduite en part de l'aire ouvrable [H], elle ouvre 14 % de cette aire
l'hiver aux heures de bureau à Bordeaux, et le chauffage des bureaux du guide passe de 20 837 à 31 449 kWh (mesuré le
10/12/2026), une borne haute.

Climatisé (`climatisation = true`), le bâtiment tient 26 °C à toute heure, nuit et week-end compris : c'est le défaut,
et le compte rendu le dit. Le calcul réglementaire ne climatise qu'en occupation, à 30 °C le reste du temps (méthode
Th-BCE 2020, p. 24 et 25) : `[usage_regle] froid_reduit_c = "re2020"` le joue, aux heures des occupants, ou
`froid_reduit_c = 28.0` une autre consigne. Sur l'étude du guide, le froid de l'année baisse de 33 % ; sur l'exemple du
toit frais, le froid évité par un toit blanc est divisé par 2 ([exemples/toit_frais](../exemples/toit_frais/LISEZMOI.md)).

Le climat se choisit aussi, sous la table `[lieu]` : `climat = 2022` (une année réelle), `"ete_le_plus_chaud"`
(l'été le plus chaud depuis 2000), `"futur"` (l'année type déformée vers 2040-2049 par la méthode de Belcher, 2005 :
température, humidité, soleil et vent) ou `"futur_chaud"` (l'été le plus chaud depuis 2000, décalé vers 2040-2049 :
une canicule réelle, dans le climat qui vient). Une liste, `climat = ["type", "futur", "futur_chaud"]`, joue la même
étude sous chacun et les compare :
c'est sous un été chaud et sous le climat qui vient que la ventilation de nuit, l'inertie et les protections se
départagent. Les données d'Open-Meteo sont sous licence CC BY 4.0, **gratuites pour un usage non commercial** ; un
usage commercial demande un abonnement à Open-Meteo. L'API gratuite limite aussi le volume par heure : un climat futur
demande les données quotidiennes de 7 modèles sur 25 ans, ce qui en consomme une grande part. Chaque réponse est
gardée en cache ; si l'API refuse, attendre une heure.

Une année réelle peut aussi venir de mesures, sans compte ni clé : `[lieu] source_de_l_annee_reelle = "station"`
prend l'année de `climat = 2022` à la station Météo-France la plus proche du lieu, dans son département, à moins de
25 km [H], qui mesure la température, l'humidité, le vent et le rayonnement global cette année-là. Ces mesures sont
sous la Licence Ouverte 2.0 (Etalab). Le partage du global entre direct et diffus, recalé sur le global mesuré, le
rayonnement du ciel et la nébulosité viennent de NASA POWER, sous licence CC BY 4.0 ; POWER demande d'être cité (le
projet POWER du centre de recherche Langley de la NASA, financé par la NASA Earth Science Division, avec la version des
données et la date) [S : power.larc.nasa.gov/docs/referencing, lu le 12/12/2026]. **Non vérifié** : POWER n'écrit pas
en toutes lettres que l'usage commercial est permis, ni le contraire. Le compte rendu dit la station, sa distance, son
altitude et celle du lieu, les stations plus proches écartées et pourquoi, et les heures manquantes comblées
(interpolées sur 3 h au plus, sinon prises à POWER) ; au-delà de 2 % d'heures manquantes [H], la station est écartée.
Le fichier de Météo-France (12 à 60 Mo par département et par période) est trouvé par l'API de data.gouv.fr et gardé en
cache. Cette clé ne vaut que pour une année donnée par son numéro : `"ete_le_plus_chaud"`, `"futur"` et `"futur_chaud"`
restent sur Open-Meteo, gratuit pour un usage non commercial seulement, et le compte rendu le dit. Une station voit son
terrain, souvent un aéroport : en 2022, les degrés-heures au-dessus de 26 °C de l'air extérieur valent 3 537 °C.h à
Mérignac contre 3 448 par Open-Meteo pour Bordeaux, 2 250 à Entzheim contre 1 102 pour Strasbourg, 5 073 à Marignane
contre 3 094 pour Marseille, où la station de Marseille-Observatoire, sans rayonnement, en mesure 3 746 [M :
`verification/annee_mesuree.py`, 12/12/2026].

Par défaut depuis le 16/12/2026 avec `source_de_l_annee_reelle = "station"` (la clé
`[lieu] temperature_a_la_station_la_plus_proche = true`, refusée avec une autre source), l'étude prend la température de l'air à la station Météo-France la plus proche qui la mesure, même
sans rayonnement, dans le même département et à moins de 25 km ; le reste (humidité, vent, pression, rayonnement) vient
toujours de la station complète. La rosée de la station complète est gardée et l'humidité relative recalculée (100 % au
plus) ; le rayonnement du ciel de NASA POWER n'est pas recalé. Une station de température qui manque plus de 10 % des
heures de l'année [H] est écartée et la suivante prise ; ses trous sont comblés par la station complète décalée de
l'écart moyen de la même heure. Le compte rendu dit la station, sa distance, son altitude, l'écart d'altitude avec le
lieu et sa part de bâti dans le km² centré sur elle (BD TOPO, gardée en cache), et rappelle qu'une station de centre
peut être dans un parc et que l'îlot de chaleur du bâtiment n'est pas corrigé. `temperature_a_la_station_la_plus_proche = false` prend aussi la température à la
station complète. Mesuré sur
6 villes de 2020 à 2024, la station de centre est plus chaude que celle de périphérie de 0,7 à 1,2 °C les nuits d'été ;
le jour, l'écart dépend de son site (parc, jardin, brise de mer) : de +26 % à -25 % de degrés-heures au-dessus de
26 °C. À Bordeaux en 2022, la température de Bordeaux-Paulin au lieu de Mérignac donne 23 à 25 % d'inconfort d'été et 18 %
de froid en plus, 8 % de chauffage en moins dans `exemples/volets_roulants` [M :
`verification/ilot_de_chaleur/LISEZMOI.md`, 24/12/2026].

`[lieu] climat = "type_mesuree"` remplace l'année type de PVGIS par une année type faite de 12 mois réels mesurés, en
option : aucune étude existante ne change. Les mois sont choisis à la station complète la plus proche (température,
humidité, vent, rayonnement global), dans le même département et à moins de 25 km, parmi ses années entières de 2010 à
2024 (2 % d'heures manquantes au plus par grandeur [H]) : pour chaque mois, la statistique de Finkelstein-Schafer
compare la distribution des valeurs journalières de l'année à celle de toutes les années, pour la température,
l'humidité et le rayonnement ; les rangs s'additionnent et le vent départage les 3 meilleurs. C'est la méthode de la
norme EN ISO 15927-4, d'après ses résumés publics : **le texte de la norme n'a pas été lu** (payant) ; les 10 années au
moins, le raccord sur 8 h et l'humidité relative comme variable sont des choix [H]. Les stations de centre ne mesurent
pas assez longtemps (souvent depuis 2018 ou 2020) pour choisir les mois elles-mêmes : la température vient, comme pour
une année mesurée, de la station la plus proche qui la mesure, quand elle mesure le mois retenu ; sinon, de la station
complète décalée de l'écart moyen entre les 2 stations, mois par mois et heure par heure, sur les années communes.
Les raccords entre mois sont lissés sur 8 h (température, rosée, pression, vent). Le compte rendu dit les stations, les
années entières, les mois retenus et leurs années, les heures mesurées ou décalées et l'écart moyen. Sans station
complète de 10 années entières [H], l'étude est refusée : garder `climat = "type"`. Le 1er calcul télécharge les 2
fichiers du département (de 23 Mo à Paris à 107 Mo à Marseille) et une année de POWER par année retenue (1,8 Mo, 12 au
plus), puis prend de 96 à 279 s, fichiers de Météo-France déjà en cache [M, 17/12/2026] ; tout est gardé en cache.

Le climat se réchauffe : les mois viennent de 2010 à 2024, plus récents que ceux de PVGIS (2005 à 2023). Les étés
retenus sont surtout récents (à Bordeaux juin 2018, juillet 2016, août 2017 ; à Marseille juillet 2024) ; l'année est
celle d'un climat des 15 dernières années, pas de celui de 2040. Une année type reste une année ordinaire : elle ne
remplace pas `"ete_le_plus_chaud"` pour une canicule. Mesuré sur 6 villes, contre la moyenne des années mesurées de
2010 à 2024 à la température du lieu (DH : degrés-heures au-dessus de 26 °C ; N20 : nuits au-dessus de 20 °C ; DJU 18)
[M : `verification/annee_type_mesuree.py`, 17/12/2026] :

| Ville | moyenne des années DH / N20 / DJU | année type mesurée | PVGIS |
|---|---|---|---|
| Bordeaux | 2 036 / 11,8 / 1 640 | 1 675 (-18 %) / 10 (-15 %) / 1 631 (-1 %) | 1 141 (-44 %) / 5 (-58 %) / 1 883 (+15 %) |
| Strasbourg | 1 177 / 5,3 / 2 422 | 963 (-18 %) / 4 (-24 %) / 2 462 (+2 %) | 460 (-61 %) / 3 (-43 %) / 2 785 (+15 %) |
| Marseille | 2 174 / 55,7 / 1 275 | 1 981 (-9 %) / 57 (+2 %) / 1 328 (+4 %) | 624 (-71 %) / 55 (-1 %) / 1 330 (+4 %) |
| Paris | 1 251 / 4,2 / 2 028 | 1 388 (+11 %) / 4 (-5 %) / 2 081 (+3 %) | 353 (-72 %) / 3 (-29 %) / 2 614 (+29 %) |
| Lyon | 2 473 / 19,8 / 2 023 | 2 297 (-7 %) / 21 (+6 %) / 1 943 (-4 %) | 879 (-64 %) / 6 (-70 %) / 2 410 (+19 %) |
| Nantes | 873 / 3,2 / 1 892 | 1 450 (+66 %) / 6 (+87 %) / 1 822 (-4 %) | 517 (-41 %) / 0 (-100 %) / 2 182 (+15 %) |

L'écart absolu moyen à la moyenne des années est de 16 % pour l'année type mesurée, 42 % pour PVGIS. Biais dans les 2
sens : l'année type mesurée sous-estime encore les degrés-heures dans 4 villes sur 6 (de 7 à 18 %), car la statistique
choisit des mois au milieu de la distribution et les degrés-heures viennent de la queue chaude ; à Nantes, juillet 2017
et août 2020 en donnent 66 % de trop. Les années varient beaucoup (de 879 à 4 227 °C.h à Bordeaux) : une année type
n'en donne qu'une. Le modèle ne compte pas l'îlot de chaleur du bâtiment lui-même, ni un mois manquant au thermomètre
autrement que par l'écart moyen. Le bureau de `docs/INSTALLATION.md`, partie 4, à Bordeaux, sous l'année type mesurée
plutôt que celle de PVGIS : de 26 à 35 % de degrés-heures d'inconfort en plus selon le scénario (1 041 contre 811 tel
quel), de 27 à 32 % de froid en plus en climatisé, 13 % de chauffage en moins ; l'ordre des scénarios ne change pas
[M : `verification/annee_type_mesuree.py --epw`, ombres tous les 30 jours, 17/12/2026].

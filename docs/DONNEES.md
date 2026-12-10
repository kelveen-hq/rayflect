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
| Carbone des matériaux | [Base Empreinte](https://base-empreinte.ademe.fr) de l'ADEME, et ICE V3 cité par l'IStructE ; les isolants, par m² et par résistance, dans les données environnementales par défaut du ministère (INIES) ; à remplacer par une FDES de la base [INIES](https://www.base-inies.fr) | `carbone` |
| Une année réelle heure par heure, depuis 1950 | Réanalyses ERA5-Land et ERA5 de [Copernicus](https://climate.copernicus.eu), par l'API d'archives d'[Open-Meteo](https://open-meteo.com) | `io/climats` |
| Le climat de 2040 à 2049 | 7 modèles CMIP6 HighResMIP, par l'API climatique d'[Open-Meteo](https://open-meteo.com) | `io/climats` |

Le géocodeur et la BD TOPO de l'IGN, le RNB et la BDNB du CSTB sont publiés sous la Licence Ouverte 2.0 (Etalab) :
un bâtiment écrit depuis eux les cite, avec la date de la demande ; le compte rendu de `rayflect releve --adresse`
donne la source, la licence et la page lue de chacun.

La part vitrée d'un DPE (`pourcentage_surface_baie_vitree_exterieur`, table `batiment_groupe_dpe_representatif_logement`
de la BDNB) est, d'après le dictionnaire de la BDNB (millésime 2026-02.b), « rapportée à la surface totale des murs
extérieurs ». Recalculée le 10/12/2026 sur 32 DPE de l'API, elle vaut toutes les baies (horizontales comprises)
divisées par la somme des murs extérieurs opaques, de ces baies et des portes : une part de l'aire brute des parois,
comme la part vitrée de Rayflect, qui la reprend telle quelle [D]. Sans elle, la part supposée d'une maison (0,14) et
d'un logement collectif (0,19) est la médiane d'un tirage de 80 DPE de chaque type dans la même table, le même jour :
pas un recensement (`verification/part_vitree_bdnb.py`, rejouable). Pour le tertiaire, aucune source française n'a été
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

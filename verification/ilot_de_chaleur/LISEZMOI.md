# L'îlot de chaleur : ce que les stations en mesurent, et ce que Rayflect peut en faire

La source « station » de Rayflect (`io/annee_mesuree`) prend l'année à la station la plus proche qui mesure tout
(température, humidité, vent et rayonnement global). En ville, c'est presque toujours l'aéroport : les stations de
centre ne mesurent pas le rayonnement. Ce banc mesure l'écart entre la station de centre et celle de périphérie sur 6
villes et 5 ans, cherche d'autres mesures de ville en licence ouverte, et fait l'état de 3 pistes pour approcher la
météo de la ville sans mesure de ville. Mesuré le 12/12/2026 ; rien dans `src/` n'a changé.

**Pas rejoué depuis le plancher bas du 19/12/2026.** Depuis ce jour, une étude sans `[sol]` ni local sous le
plancher prend pour le plancher sur terre-plein le Ue de la 3CL contre la loi `air_amorti` (rayflect.exterieur), au
lieu de Upb contre 18 °C. Les chiffres calculés ici par Rayflect datent d'avant ; une table `[sol]` avec
`loi = "constante"` dans l'étude les rend. Les mesures des stations ne changent pas.

- Le script, rejouable : `verification/ilot_de_chaleur.py` (environ 5 minutes au 1er passage, puis 2 minutes depuis le
  cache, dont les 4 études EnergyPlus). `--epw DOSSIER` ajoute la partie EnergyPlus ; prendre un dossier au chemin
  court (EnergyPlus échoue à 260 caractères). Toutes les valeurs ci-dessous sont [M] et sortent de ce script, sauf
  mention.
- Données : Météo-France, données climatologiques de base horaires, Licence Ouverte 2.0 [S :
  https://www.data.gouv.fr/datasets/donnees-climatologiques-de-base-horaires/], fichiers des départements 13, 33, 44,
  67, 69, 75, 91, 92, 93, 94 pour 2020 à 2024 (92, 93 et 94 : 2,2 Mo en tout, téléchargés pour ce banc) ; BD TOPO de
  l'IGN par le service WFS que Rayflect emploie déjà (`environnement.SERVICE`), couches `batiment`,
  `surface_hydrographique` et `limite_terre_mer`, demandées autour des stations seulement (coordonnées des stations,
  rien d'autre). Tout est gardé dans le cache de Rayflect, rien dans le dépôt.

## 1. Les couples de stations, et ce qui n'est pas de l'îlot

Part bâtie : surface des bâtiments de la BD TOPO dans un carré de 200 m et de 1 km de côté centré sur la station. Eau :
la surface en eau de 1 ha ou plus la plus proche (morceaux contigus réunis), cherchée à 2 km. Mer : la limite
terre-mer, cherchée à 10 km.

| Ville | Station | Au lieu | Altitude | Bâti 200 m | Bâti 1 km | Eau de 1 ha | Mer | T manquante, 5 ans |
|---|---|---|---|---|---|---|---|---|
| Bordeaux | C : Bordeaux-Paulin | 1,5 km | 10 m | 37 % | 46 % | 734 m | 1,5 km | 0 h |
| Bordeaux | P : Bordeaux-Mérignac | 8,9 km | 47 m | 5 % | 10 % | 72 m | 9,7 km | 1 h |
| Strasbourg | C : Strasbourg-Botanique | 1,5 km | 139 m | 17 % | 32 % | 727 m | plus de 10 km | 0 h |
| Strasbourg | P : Strasbourg-Entzheim | 8,6 km | 150 m | 0 % | 1 % | 765 m | plus de 10 km | 4 h |
| Marseille | C : Marseille-Obs | 2,2 km | 75 m | 16 % | 37 % | 2,0 km | 2,0 km | 0 h |
| Marseille | P : Marignane | 20,2 km | 6 m | 0 % | 1 % | 799 m | 794 m | 1 h |
| Paris | C : Paris-Montsouris | 4,0 km | 75 m | 2 % | 22 % | 165 m | plus de 10 km | 0 h |
| Paris | P : Orly | 15,8 km | 86 m | 0 % | 9 % | 737 m | plus de 10 km | 0 h |
| Lyon | C : Lyon-Tête d'Or | 1,8 km | 170 m | 26 % | 27 % | 637 m | plus de 10 km | 5 003 h |
| Lyon | P : Lyon-Bron | 10,0 km | 202 m | 0 % | 1 % | 592 m | plus de 10 km | 5 h |
| Nantes | C : Nantes-Ville | 3,8 km | 8 m | 6 % | 7 % | 784 m | 754 m | 1 h |
| Nantes | P : Nantes-Bouguenais | 8,7 km | 26 m | 1 % | 2 % | 1,7 km | 4,3 km | 0 h |

Ce qui, dans chaque couple, n'est pas de l'îlot (l'effet du relief compté à 6,5 K/km, le gradient de l'atmosphère type
[H], faux par nuit d'inversion) :

- **Bordeaux** : C est 37 m plus bas (+0,24 K du seul relief) et à 1,5 km de la Garonne estuarienne, ce que la BD TOPO
  classe en limite terre-mer ; C est la seule des 12 stations vraiment entourée de ville (46 % de bâti au km²).
- **Strasbourg** : C est dans le jardin botanique (17 % de bâti à 200 m) ; 11 m d'écart d'altitude, négligeable.
- **Marseille** : C est 69 m plus haute (-0,45 K du seul relief) et à 2 km de la mer ; P est au bord de l'étang de Berre
  (794 m de la limite terre-mer) dans une plaine. Ce couple mêle îlot, altitude et brise de mer.
- **Paris** : C est dans le parc Montsouris (2 % de bâti à 200 m, 22 % au km²), à 165 m d'un plan d'eau ; ce n'est pas
  une station de tissu dense. 11 m d'écart d'altitude.
- **Lyon** : C est dans le parc de la Tête d'Or, à 637 m d'une eau (le lac du parc ou le Rhône, non distingué) ; 32 m
  plus bas (+0,21 K) ; 11 % des heures manquent sur 5 ans (2020 n'atteint pas les 98 % d'une année).
- **Nantes** : C n'est pas en ville au sens de la BD TOPO (7 % de bâti au km²) ; 18 m plus bas (+0,12 K).

## 2. L'écart C - P heure par heure

En K, moyenne par heure UTC (heure légale d'été = UTC + 2, d'hiver = UTC + 1), sur les heures mesurées aux 2 stations.
Été : juin à août ; hiver : décembre à février. Jour chaud [H] : la station de périphérie atteint 32 °C ou plus dans la
journée (jour en heure normale) ; la définition officielle de la canicule (moyennes sur 3 jours de seuils
départementaux) n'est pas reprise ici, faute de jours en nombre suffisant dans certaines villes.

| Ville, saison | 0 h | 2 h | 4 h | 6 h | 8 h | 10 h | 12 h | 14 h | 16 h | 18 h | 20 h | 22 h | moyenne |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Bordeaux, été | +0,9 | +0,8 | +0,8 | +0,3 | +0,5 | +0,5 | +0,6 | +0,7 | +0,8 | +0,9 | +0,7 | +0,8 | +0,71 |
| Bordeaux, 75 jours chauds | +0,7 | +0,6 | +0,7 | -0,3 | +0,5 | +0,4 | +0,7 | +1,0 | +1,1 | +1,3 | +0,6 | +0,7 | +0,69 |
| Bordeaux, hiver | +0,7 | +0,7 | +0,6 | +0,6 | +0,4 | -0,2 | +0,3 | +0,2 | +0,2 | +0,5 | +0,6 | +0,7 | +0,45 |
| Strasbourg, été | +1,0 | +1,2 | +1,2 | -0,5 | -0,7 | +0,1 | -0,0 | -0,6 | -0,9 | -0,5 | +0,2 | +0,8 | +0,11 |
| Strasbourg, 52 jours chauds | +1,6 | +1,8 | +2,0 | -0,7 | -1,0 | +0,5 | +0,4 | -0,6 | -1,1 | -0,9 | +0,2 | +0,8 | +0,25 |
| Strasbourg, hiver | +1,0 | +1,0 | +0,9 | +0,9 | +0,7 | +0,4 | +0,3 | +0,2 | +0,4 | +0,6 | +0,8 | +0,9 | +0,68 |
| Marseille, été | +0,7 | +0,8 | +0,9 | -0,4 | -0,3 | -1,0 | -1,4 | -1,5 | -1,1 | -0,4 | +0,0 | +0,4 | -0,27 |
| Marseille, 159 jours chauds | +1,0 | +1,2 | +1,4 | -0,1 | -0,2 | -1,2 | -1,8 | -2,1 | -1,4 | -0,6 | -0,0 | +0,5 | -0,28 |
| Marseille, hiver | +1,7 | +1,7 | +1,8 | +1,7 | +1,5 | +1,5 | +1,3 | +0,8 | +0,7 | +1,1 | +1,2 | +1,3 | +1,36 |
| Paris, été | +0,8 | +1,0 | +1,0 | +0,0 | +0,1 | +0,0 | -0,0 | -0,0 | +0,0 | +0,3 | +0,4 | +0,7 | +0,36 |
| Paris, 32 jours chauds | +0,9 | +1,5 | +1,7 | -0,2 | +1,0 | +0,2 | +0,2 | -0,0 | +0,2 | +0,2 | +0,2 | +0,7 | +0,54 |
| Paris, hiver | +0,8 | +0,8 | +0,8 | +0,8 | +0,7 | +0,4 | +0,3 | +0,3 | +0,4 | +0,6 | +0,7 | +0,8 | +0,59 |
| Lyon, été | +0,9 | +1,1 | +1,0 | +0,4 | +0,2 | +0,2 | +0,4 | +0,6 | +0,6 | +0,2 | +0,5 | +0,8 | +0,59 |
| Lyon, 109 jours chauds | +1,0 | +1,2 | +1,2 | +0,2 | +0,0 | +0,0 | +0,3 | +0,6 | +0,6 | -0,0 | +0,2 | +0,7 | +0,49 |
| Lyon, hiver | +0,6 | +0,6 | +0,6 | +0,6 | +0,3 | +0,1 | +0,0 | +0,1 | +0,3 | +0,5 | +0,5 | +0,6 | +0,40 |
| Nantes, été | +1,1 | +1,0 | +0,8 | +0,5 | +0,3 | +0,2 | +0,3 | +0,3 | +0,5 | +0,8 | +1,1 | +1,2 | +0,67 |
| Nantes, 33 jours chauds | +0,5 | +0,3 | +0,1 | -0,1 | -0,3 | -0,4 | -0,4 | -0,2 | +0,3 | +0,7 | +1,2 | +0,8 | +0,19 |
| Nantes, hiver | +0,4 | +0,4 | +0,4 | +0,4 | +0,3 | +0,2 | +0,2 | +0,2 | +0,4 | +0,5 | +0,5 | +0,4 | +0,37 |

Le même écart l'après-midi d'été (12 à 15 h UTC) selon le soleil et le vent mesurés à P, et la nuit (0 à 3 h UTC) selon
le vent. Couvert : global horaire sous 1 000 kJ/m² ; ensoleillé : au-dessus de 2 500 kJ/m² ; calme : vent sous 3 m/s ;
venté : 5 m/s ou plus [H].

| Ville | Après-midi couvert | ensoleillé | calme | venté | Nuit calme | Nuit ventée |
|---|---|---|---|---|---|---|
| Bordeaux | +0,70 (132 h) | +0,69 (948 h) | +0,46 | +0,85 | +0,90 (1 477 h) | +0,68 (38 h) |
| Strasbourg | -0,26 (280 h) | -0,26 (697 h) | -0,41 | -0,31 | +1,26 (1 588 h) | -0,11 (33 h) |
| Marseille | +0,00 (59 h) | -1,61 (1 423 h) | -1,16 | -1,33 | +1,19 (1 055 h) | -0,03 (430 h) |
| Paris | +0,25 (196 h) | -0,06 (740 h) | -0,08 | -0,01 | +1,18 (1 191 h) | +0,28 (137 h) |
| Lyon | +0,47 (128 h) | +0,55 (882 h) | +0,50 | +0,54 | +1,14 (1 205 h) | +0,45 (100 h) |
| Nantes | +0,54 (184 h) | +0,19 (864 h) | +0,22 | +0,38 | +1,25 (1 353 h) | +0,11 (40 h) |

Lecture :

- **La nuit, l'îlot est partout, de +0,7 à +1,2 K entre 0 et 4 h UTC en été, jusqu'à +1,4 à +2,0 K les jours chauds à
  Strasbourg, Paris et Marseille.** Il disparaît quand le vent souffle (nuit ventée : -0,1 à +0,7 K), ce qui est la signature attendue d'un
  îlot de chaleur plutôt que d'un défaut de capteur.
- **Le jour, il dépend du site.** Bordeaux-Paulin, la seule station en tissu dense, reste plus chaude toute la journée
  (+0,5 à +1,3 K) ; Paris-Montsouris (un parc) est égale à Orly de 6 à 16 h UTC ; Strasbourg-Botanique et Marseille-Obs
  sont plus fraîches l'après-midi.
- **L'hiver**, l'écart est plus régulier sur 24 h (+0,4 à +0,7 K ; Marseille +1,4 K, en partie l'étang et la plaine de
  Marignane, plus froids par nuit claire, non séparé ici).
- Vers 6 h UTC, l'écart baisse dans toutes les villes : la périphérie dégagée se réchauffe plus vite au lever du soleil.

**Strasbourg, pourquoi le centre a moins de degrés-heures que l'aéroport.** Les données disent : Botanique est plus
chaude la nuit (+1,0 à +1,2 K, et +1,26 K par nuit calme contre -0,11 K par nuit ventée : un îlot) et plus fraîche le
jour, de -0,5 à -1,1 K entre 6 et 8 h UTC puis entre 14 et 18 h UTC, ce qui fait 16 % de degrés-heures de moins sur 5
ans (le seuil de 26 °C n'est franchi que l'après-midi). Ce déficit de l'après-midi ne dépend ni du soleil (-0,26 K par
temps couvert comme ensoleillé) ni du vent (-0,41 calme, -0,31 venté) : ce n'est donc pas un ombrage du capteur par
grand soleil ni un effet de brise. La station est dans un jardin (17 % de bâti à 200 m) ; l'évaporation de la
végétation arrosée, ou un abri à l'ombre d'arbres une partie de la journée (le creux de 6 à 8 h UTC le suggère), sont
des explications possibles [H]. **Les données ne permettent pas de trancher : on ne sait pas.** Ce qui est sûr : la
station Botanique décrit un jardin dans la ville, pas une rue.

**Marseille**, de même : Obs est plus fraîche l'après-midi seulement par soleil (-1,61 K ensoleillé, +0,00 couvert) ;
ce qui va avec une brise de mer qui atteindrait Obs (à 2 km de la mer) et pas Marignane, plus l'altitude (-0,45 K)
[H]. La direction du vent n'a pas été analysée : non vérifié.

## 3. Les effets sur 5 ans

Heures et jours mesurés aux 2 stations. DH : degrés-heures au-dessus de 26 °C ; nuit chaude : minimum des 24 heures
du jour au-dessus de 20 °C ; DJU 18 : degrés-jours de chauffage, base 18 °C [H], sur la moyenne des 24 heures du jour.

| Ville | DH C | DH P | C/P | Nuits > 20 °C, C | P | DJU 18 par an, C | P | C/P |
|---|---|---|---|---|---|---|---|---|
| Bordeaux | 12 351 | 9 817 | +26 % | 76 | 47 | 1 527 | 1 651 | -8 % |
| Strasbourg | 5 843 | 6 956 | -16 % | 29 | 10 | 2 274 | 2 392 | -5 % |
| Marseille | 12 984 | 17 348 | -25 % | 350 | 277 | 1 208 | 1 398 | -14 % |
| Paris | 5 478 | 5 255 | +4 % | 41 | 20 | 1 983 | 2 124 | -7 % |
| Lyon | 13 497 | 11 912 | +13 % | 104 | 67 | 1 948 | 2 061 | -5 % |
| Nantes | 5 214 | 4 772 | +9 % | 18 | 11 | 1 794 | 1 928 | -7 % |

(Lyon : 38 840 heures communes sur 43 848, Tête d'Or ayant des trous ; les autres couples ont 43 843 heures ou plus.)

Lecture : **les nuits chaudes et le chauffage vont tous dans le même sens** (nuits au-dessus de 20 °C : 1,3 à 2,9 fois
plus au centre ; degrés-jours de chauffage : 5 à 8 % de moins, 14 % à Marseille). **Les degrés-heures, non** : ils
suivent le maximum de l'après-midi, que le site de la station de centre (parc, jardin, brise) commande plus que
l'îlot. Prendre « le centre » n'est donc pas une correction en soi : c'est prendre un autre site, qui n'est pas forcément
celui du bâtiment étudié.

## 4. Les mesures de ville en licence ouverte

### Météo-France, stations horaires à 25 km des 6 lieux

Une station « mesure T » si elle en a 90 % des heures de 2020 à 2024 ; « en tissu urbain » [H] : 20 % ou plus de bâti
dans le km² centré sur elle. Départements lus : ceux du tableau (une station d'un département voisin n'est pas
comptée).

| Ville (départements) | Stations à 25 km | mesurent T | dont GLO | T en tissu urbain | Lesquelles en tissu urbain (bâti 1 km, bâti 200 m) |
|---|---|---|---|---|---|
| Bordeaux (33) | 8 | 6 | 4 | 1 | Paulin (46 %, 37 %) |
| Strasbourg (67) | 7 | 4 | 1 | 1 | Botanique (32 %, 17 %) |
| Marseille (13) | 10 | 8 | 1 | 1 | Obs (37 %, 16 %) |
| Paris (75, 91, 92, 93, 94) | 15 | 9 | 3 | 4 | Luxembourg (38 %, 33 %), Lariboisière (51 %, 60 %), Montsouris et son doublon (22 %, 2 %) |
| Lyon (69) | 11 | 5 | 1 | 0 | aucune (Tête d'Or, 27 %, manque 11 % des heures et sort du compte) |
| Nantes (44) | 9 | 5 | 1 | 0 | aucune |

Sur 6 agglomérations, **une seule station en tissu urbain par ville au mieux hors Paris, et aucune ne mesure le
rayonnement global** (Montsouris le mesure, mais elle est dans un parc). La Tour Eiffel (17 % au km²) mesure T,
probablement en hauteur sur la tour : son altitude de capteur n'a pas été vérifiée, ne pas s'en servir sans la lire.

### Les autres réseaux

| Réseau | Ce qu'il mesure | Licence | Compte ou clé | Utilisable par un outil libre, usage commercial |
|---|---|---|---|---|
| Toulouse Métropole, réseau de stations pour l'îlot de chaleur | 96 jeux trouvés par la recherche « station meteo » (stations, archives annuelles, liste des stations) ; T, humidité, vent, pression, pluie au pas de 15 min, depuis 2019, sans rayonnement [M : API du portail, 12/12/2026] ; 77 stations, co-construit avec Météo-France [S : Hamdi et al., 2024, https://www.mdpi.com/2076-3417/14/1/185] | Licence Ouverte 2.0 pour 94 jeux, ODbL pour 1 (09, La Salade), Open License 1.0 pour 1 (SYNOP) [M : catalogue https://data.toulouse-metropole.fr/api/explore/v2.1/catalog/datasets] | non (API Opendatasoft ouverte) | oui sous Licence Ouverte (citer la source) ; l'ODbL demande le partage à l'identique des bases dérivées. Une partie des stations ne sont plus à jour (dernière modification de 2021 à 2025 pour certaines). Le champ `heure_de_paris` vaut `heure_utc` dans les dernières lignes lues : à vérifier avant usage |
| Infoclimat | réseau StatIC et stations de contributeurs | Licence Ouverte pour les stations officielles et celles installées par Infoclimat ; CC BY ou CC BY-NC selon le contributeur [S : https://www.data.gouv.fr/datasets/liste-des-stations-en-open-data-du-reseau-meteorologique-infoclimat-static-et-meteo-france-synop/informations] | **oui** : clé d'API, donc compte, pour un usage automatisé ; 7 jours au plus par demande [S : https://www.infoclimat.fr/opendata] | non sans compte ; la page écarte explicitement les « calculs » énergétiques commerciaux pour une partie des données. Exclu par la règle « aucun compte » |
| Netatmo (stations d'amateurs) | T, humidité | conditions non lues : les pages développeur (https://dev.netatmo.com/guideline, /legal, /apidocumentation/weather) ne rendent pas leur texte à la lecture automatique | une application déclarée et un jeton OAuth sont nécessaires (non lu dans le texte de Netatmo, donc non vérifié) | non vérifié ; exclu de fait par la règle « aucun compte » |
| Métropole de Lyon | campagnes de capteurs fixes ponctuelles (2016 à 2019) citées par des études, cartes de température de surface (pas de l'air) | non trouvé de jeu de mesures de l'air en continu | | non trouvé |
| Rennes | 19 capteurs, été 2013, campagne ponctuelle [S : https://pndb.opendatasoft.com/explore/dataset/reseau-de-capteurs-de-temperature-espace-intra-urbain-rennais-2013-zone-atelier-armorique-zaar] | licence non lue | | trop court pour une année |
| Paris | carte des îlots de fraîcheur (lieux), pas de mesures ouvertes trouvées | | | non trouvé |

## 5. Trois pistes sans mesure de ville

### (a) La température à la station la plus proche qui la mesure, le reste à celle qui mesure tout

Ce qu'elle demande : rien de nouveau, les fichiers de Météo-France sont déjà lus. Dans `io/annee_mesuree.py` : une
recherche de la plus proche station dont T manque à 2 % au plus, `combler` sur sa série, la rosée de la station
complète gardée et l'humidité recalculée par la formule de Magnus déjà dans `meteo._rosee`, et une remarque. Estimation
[H] : 30 lignes dans le module et 2 ou 3 essais ; non écrit (rien dans `src/`).

Mesure, année par année, sur les stations du département du lieu (comme le module ; 2 % d'heures manquantes au plus,
comptées en heures UTC de l'année civile, une approximation) :

| Ville | Aujourd'hui (tout) | Piste (a) (T) | DH 5 ans, aujourd'hui | piste (a) | écart | Nuits > 20 °C | piste (a) | DJU 18, 5 ans | piste (a) |
|---|---|---|---|---|---|---|---|---|---|
| Bordeaux | Mérignac, 8,9 km | Paulin, 1,5 km | 9 817 | 12 351 | +26 % | 47 | 76 | 8 249 | 7 629 |
| Strasbourg | Entzheim, 8,6 km | Botanique, 1,5 km | 6 956 | 5 843 | -16 % | 10 | 29 | 11 933 | 11 342 |
| Marseille | Marignane, 20,2 km | Obs, 2,2 km | 17 348 | 12 984 | -25 % | 277 | 350 | 6 984 | 6 035 |
| Paris | Montsouris, 4,0 km | Luxembourg, 1,6 km | 5 478 | 7 018 | +28 % | 41 | 19 | 9 901 | 9 467 |
| Lyon | Bron, 10,0 km | Tête d'Or, 1,8 km (2021 à 2024 ; Bron en 2020) | 12 818 | 14 436 | +13 % | 71 | 108 | 10 157 | 9 669 |
| Nantes | Bouguenais, 8,7 km | Nantes-Ville, 3,8 km | 4 772 | 5 214 | +9 % | 11 | 18 | 9 634 | 8 966 |

L'écart d'une année à l'autre reste du même signe (Bordeaux +20 à +32 %, Marseille -14 à -40 %) ; le détail est dans
la sortie du script. À Paris, la station complète est déjà dans Paris (Montsouris) : la piste (a) prend le Luxembourg,
plus chaud l'après-midi (+28 % de DH) mais avec moitié moins de nuits au-dessus de 20 °C, autre signe que chaque
station de centre décrit son propre site.

**Dans EnergyPlus, Bordeaux 2022.** Le fichier de Mérignac 2022 tel que la source « station » l'écrit (lieu 44,84,
-0,58), et sa copie où la température horaire est celle de Paulin (0 heure manquante), la rosée de Mérignac gardée (66
heures abaissées à la température) et l'humidité recalculée ; le rayonnement, le vent, la pression et le ciel ne
changent pas. Étude : `exemples/volets_roulants/etude.toml` posée à Bordeaux avec `meteo = ` ce fichier, puis sa
variante climatisée (scénario volets ouverts seul). Dehors : DH au-dessus de 26 °C 3 537 contre 4 227, moyenne
annuelle 15,51 contre 16,08 °C.

| Résultat | Mérignac | Paulin (piste a) | écart |
|---|---|---|---|
| DH d'inconfort, niveau 0, volets ouverts | 835 | 978 | +17 % |
| DH d'inconfort, niveau 1, volets ouverts | 2 709 | 3 331 | +23 % |
| DH d'inconfort, niveau 1, fermés la nuit | 2 761 | 3 375 | +22 % |
| DH d'inconfort, niveau 1, fermés la nuit et à la chaleur | 2 064 | 2 560 | +24 % |
| Heures au-dessus de 26 °C, niveau 1, volets ouverts | 1 683 | 1 864 | +11 % |
| Chauffage (kWh), volets ouverts | 16 835 | 15 590 | -7 % |
| Froid (kWh), climatisé, volets ouverts | 4 510 | 5 286 | +17 % |

Un bâtiment du centre de Bordeaux, joué avec la température de Paulin, a environ 20 % d'inconfort et 17 % de froid en
plus, 7 % de chauffage en moins, qu'avec celle de l'aéroport : du même ordre que l'écart entre Open-Meteo et la station
mesuré au banc précédent. L'écart entre les scénarios de volets, lui, bouge peu (la fermeture à la chaleur gagne 645 DH
avec Mérignac, 771 avec Paulin, au niveau 1).

### (b) Les zones climatiques locales (LCZ)

- Le Cerema publie la carte LCZ des 93 territoires de plus de 50 000 habitants (dont Bordeaux, Lyon, Marseille,
  Nantes, Paris, Strasbourg, Toulouse : 97 à 457 Mo chacun), sous Licence Ouverte 2.0, sans compte, en vecteur (.shp,
  polygones « îlots morphologiques » issus de l'Urban Atlas 2018) et en raster à 1,5 m, d'après les images SPOT 2022
  et la BD TOPO 3.3 [S : https://www.data.gouv.fr/datasets/6641c562e5acdb35c0e6051d/ ; liste et tailles par l'API du
  jeu, lue le 12/12/2026]. La licence permet l'usage commercial avec citation.
- **Pas de relation LCZ vers écart de température dans la donnée.** Le guide du Cerema le dit : la méthode « ne
  consiste toutefois pas en une cartographie de l'îlot de chaleur urbain », et « une même classe LCZ n'aura pas le
  même effet » d'une ville à l'autre [S : guide utilisateur, p. 5 et 7,
  https://static.data.gouv.fr/resources/cartographie-des-zones-climatiques-locales-lcz-des-88-aires-urbaines-de-plus-de-50-000-habitants-de-france-metropolitaine/20260716-122737/faq-guide-utilisateur-vf4-260707.pdf].
- Dans la littérature : Stewart, Oke et Krayenhoff (2014) justifient l'écart de température entre classes comme mesure
  de l'îlot, à partir de mesures à Uppsala, Nagano et Vancouver [S : résumé, https://doi.org/10.1002/joc.3746] ; un
  écart nocturne de 2,8 à 5 K entre LCZ 2 et LCZ D à Uppsala est rapporté par une étude de Nancy qui les cite [S :
  https://hal.univ-lorraine.fr/hal-01599791/document]. Le texte de 2014 n'a pas été lu : pas de table classe par classe
  utilisable, et le Cerema prévient qu'elle ne se transpose pas.
- Ce que la piste demande : 100 à 460 Mo par agglomération à télécharger, une lecture de shapefile (fiona ou geopandas,
  nouvelles dépendances) et une table d'écarts qu'aucune source lue ne fournit pour la France. **Non prouvée.** Utile en
  revanche pour dire à l'utilisateur dans quelle classe est son bâtiment, et à quelle classe ressemble la station.

### (c) Urban Weather Generator (uwg, dragonfly-uwg)

- **Licences** : `uwg` est sous GPL-3.0 [S : https://github.com/ladybug-tools/uwg] ; `dragonfly-uwg` sous AGPL-3.0
  et dépend de `dragonfly-core>=1.67.11` et `uwg==5.8.13` [S : https://github.com/ladybug-tools/dragonfly-uwg et son
  `requirements.txt`]. Compatibles avec l'AGPL de Rayflect ; dragonfly-core est une dépendance de plus (Rayflect
  s'appuie déjà sur honeybee, pas sur dragonfly).
- **Entrées** [S : README de uwg] : un EPW « rural » (celui de la station de périphérie, que Rayflect a déjà), la densité
  bâtie (`blddensity`), le rapport façades sur sol (`vertohor`), la hauteur moyenne (`bldheight`), la couverture
  d'herbe et d'arbres (`grasscover`, `treecover`), la zone climatique, la chaleur anthropique du trafic, les usages et
  les matériaux urbains.
- **Ce que Rayflect a déjà** : `environnement.telecharger` lit les bâtiments de la BD TOPO autour d'un site, avec leur
  hauteur (ou le nombre d'étages) et leur emprise : densité bâtie, hauteur moyenne et surface de façades se calculent
  sur un rayon donné (ce banc fait déjà la densité). La BD TOPO porte aussi une couche `zone_de_vegetation`, non
  essayée. Manquent : la chaleur anthropique, l'herbe en ville, les matériaux de voirie (valeurs par défaut de uwg).
- **Validation publiée** : l'article d'origine (Bueno et al., 2013) l'évalue à Bâle et Toulouse et conclut que l'erreur
  reste dans la variabilité observée entre sites d'une même ville [S : https://doi.org/10.1080/19401493.2012.718797,
  résumé ; chiffres non lus]. À Toulouse, sur 4 jours d'août 2020, contre le réseau de Toulouse Métropole, avec la BD
  TOPO pour la morphologie : biais 0,02 K et RMSE 1,73 K à la station Carmes (LCZ 2) avec la meilleure station rurale,
  mais biais -2,2 K et RMSE 3,4 K avec 2 autres stations rurales ; les auteurs notent que la hauteur de couche limite
  nocturne domine le résultat et que la sensibilité aux paramètres de surface est faible [S : Hamdi et al., 2024,
  https://www.mdpi.com/2076-3417/14/1/185]. À Paris, contre un modèle de méso-échelle (pas des mesures) : biais 0,35 K,
  RMSE 1,01 K sur l'îlot de 3 h UTC [S : Le Bras et Masson, 2015, https://doi.org/10.3389/feart.2015.00027].
- Ce que la piste demande : 2 paquets, une passerelle BD TOPO vers les paramètres de uwg, et un réglage de la couche
  limite que la littérature lue dit déterminant et peu documenté. Non installé, non essayé.

## 6. Recommandation

1. **Ne pas présenter la station de centre comme « la ville ».** Les 6 stations de centre sont 4 parcs ou jardins, une
   station hors ville (Nantes) et une seule en tissu dense (Bordeaux-Paulin). Leur écart avec l'aéroport est fiable la
   nuit (+1 K environ en été, absent quand il vente) et propre au site le jour.
2. **Faire la piste (a) en option, pas par défaut**, par exemple `[lieu] temperature_de_la_station = "plus_proche"` :
   30 lignes, aucune dépendance, et un effet mesuré de +20 % sur l'inconfort et +17 % sur le froid à Bordeaux. La
   remarque de l'étude doit dire la station de température, sa part bâtie (la BD TOPO est déjà interrogée) et l'écart
   d'altitude. Par défaut, elle ferait baisser les degrés-heures à Strasbourg et Marseille, ce qui serait trompeur pour un
   bâtiment de rue. **Fait le 12/12/2026** : `[lieu] temperature_a_la_station_la_plus_proche = true`
   (`io/annee_mesuree`). Rejouée par la clé, l'étude de Bordeaux 2022 redonne les chiffres de la partie 5 : 3 331
   degrés-heures au niveau 1, 5 286 kWh de froid ; 979 au lieu de 978 au niveau 0, l'humidité relative étant
   recalculée sur la rosée non arrondie (1 057 heures diffèrent de 1 %).
   **Par défaut depuis le 16/12/2026**, par décision du propriétaire, contre la recommandation ci-dessus ; `= false` la
   retire.
3. **Dire l'îlot sans le corriger** dans chaque étude : la part bâtie autour du bâtiment contre celle autour de la
   station, et l'ordre de grandeur nocturne mesuré ici. C'est ce que la donnée publique prouve aujourd'hui.
4. **LCZ et uwg** : pas avant une validation sur des mesures françaises de ville ; le réseau ouvert de Toulouse
   Métropole (Licence Ouverte, sans compte, 15 min, depuis 2019) est le banc naturel pour essayer uwg avec la BD TOPO,
   contre Blagnac comme station rurale.

## 7. Ce qui n'a pas été lu ou vérifié

- Le texte des conditions de Netatmo (pages illisibles en lecture automatique) ; la licence du jeu de Rennes ; un jeu
  ouvert de mesures continues à Lyon ou Paris (non trouvé, ce qui ne prouve pas qu'il n'existe pas).
- Les chiffres de l'article de Bueno et al. (2013) et le texte de Stewart, Oke et Krayenhoff (2014) : résumés seulement.
- L'emplacement exact des capteurs (hauteur, ombre d'arbres) : la part bâtie de la BD TOPO ne dit pas si l'abri est à
  l'ombre ; la Tour Eiffel n'a pas été examinée.
- La direction du vent à Marseille (brise de mer) ; le rôle de l'étang de Berre l'hiver.
- La part bâtie ne compte ni la voirie ni le sol imperméable : le seuil de 20 % est une [H] de ce banc, pas une classe
  LCZ.
- Les stations des départements voisins (77, 78, 95 pour Paris ; 01 et 38 pour Lyon, etc.) ne sont pas comptées, comme
  dans le module.
- La piste (a) dans EnergyPlus n'est jouée que sur Bordeaux 2022 ; le ciel (rayonnement infrarouge de NASA POWER) n'est
  pas recalé sur la température de Paulin.

## 8. L'îlot dans l'ANNÉE TYPE : la méthode essayée, et pourquoi elle n'est pas ajoutée (16-17/12/2026)

La question : l'année type de PVGIS ne porte pas l'îlot. Méthode proposée : ajouter heure par heure à sa température
l'écart moyen, par mois et heure UTC, entre la station la plus proche du lieu et la station complète de référence
(souvent l'aéroport), mesuré sur 5 ans ; rosée gardée, humidité recalculée. Elle suppose que **l'année type ressemble à
la station de référence** ; sinon l'écart n'est pas celui qui manque. Script : `ilot_dans_l_annee_type.py` (ce dossier),
`--open-meteo` pour la partie 2, `--epw DOSSIER` pour Bordeaux. Toutes les valeurs ci-dessous sont [M] et en sortent.

Données en plus de la partie 1 : les fichiers horaires de Météo-France 2010-2019 des départements 13, 33, 44, 67, 69, 75
et 91 (294 Mo en tout, Licence Ouverte 2.0, par `annee_mesuree.fichier_du_departement`) ; l'année type de PVGIS 5.3
des 6 mairies (`meteo.preparer`), dont le JSON garde l'heure UTC et l'année de chaque mois retenu ; ERA5-Land par
Open-Meteo, 2020 à 2024 (`climats.annee_reelle`). Les stations de centre ne mesurent que depuis 2018 à 2020, sauf
Strasbourg-Botanique et Paris-Montsouris : à Bordeaux, aucun mois d'été de l'année type (2010, 2016) n'a de mesure à
Paulin.

### 8.1 L'année type ressemble-t-elle à la campagne ou à la ville ?

Chaque mois de l'année type pris de 2010 à 2023 comparé heure par heure aux mesures du même mois (l'écart d'une année à
l'autre et la tendance du climat s'annulent). En K ; nuit : 0 à 4 h UTC, après-midi : 12 à 15 h UTC, d'été.

| Ville | heures d'été comparées | nuit, type - P | après-midi, type - P | hiver, type - P | DH > 26 °C type / P | nuit, C - P (5 ans) |
|---|---|---|---|---|---|---|
| Bordeaux | 2 208 | +0,48 | +0,27 | -0,43 | 859 / 821 | +0,85 |
| Strasbourg | 2 208 | +0,57 | -1,34 | -0,26 | 448 / 905 | +1,14 |
| Marseille | 1 488 | +0,63 | -3,71 | +2,03 | 527 / 2 239 | +0,78 |
| Paris (P : Orly) | 2 208 | -0,14 | -0,40 | -0,24 | 319 / 437 | +0,93 |
| Lyon | 1 464 | -1,17 | -1,07 | -0,71 | 460 / 728 | +1,04 |
| Nantes | 1 464 | +0,70 | -0,19 | -0,10 | 289 / 353 | +0,94 |

ERA5-Land d'Open-Meteo sur 5 ans entiers (11 040 heures d'été) dit la même chose : la nuit -0,52 à +0,69 K de
l'aéroport, l'après-midi -0,21 à -1,64 K, 55 à 92 % de ses degrés-heures.

**Réponse : ni l'un ni l'autre.** L'année type (ERA5, maille de 0,25°) a un cycle du jour écrasé : la nuit, elle est
déjà plus chaude que l'aéroport dans 4 villes sur 6 (de +0,5 à +0,7 K, soit la moitié de l'îlot nocturne mesuré) ;
l'après-midi, plus fraîche dans 5 sur 6, jusqu'à -3,7 K à Marseille, dont la maille touche la mer (+2,0 K l'hiver).
L'écart entre l'année type et l'aéroport est du même ordre que l'écart à ajouter, ou plus grand.

### 8.2 Avant et après la correction, contre la station de centre C

Biais moyen à C sur les heures où C mesure : avant = type - C ; après = type + écart C - P (2020 à 2024) - C. « Mieux » :
le biais baisse en valeur absolue, sur 4 cases (nuit, après-midi, été 24 h, hiver).

| Ville | nuit avant | après | après-midi avant | après | été 24 h avant | après | hiver avant | après | DH type / corrigé / C | mieux |
|---|---|---|---|---|---|---|---|---|---|---|
| Bordeaux | n.d. | n.d. | n.d. | n.d. | n.d. | n.d. | -0,79 | -0,38 | n.d. | 1 sur 1 |
| Strasbourg | -0,49 | +0,66 | -1,34 | -1,74 | -0,69 | -0,58 | -0,84 | -0,16 | 448 / 374 / 957 | 2 sur 4 |
| Marseille | +0,13 | +1,09 | -1,74 | -3,24 | -0,81 | -0,93 | +0,78 | +2,28 | 330 / 164 / 829 | 0 sur 4 |
| Paris (C : Montsouris) | -1,27 | -0,34 | -0,54 | -0,56 | -0,91 | -0,55 | -1,02 | -0,43 | 319 / 313 / 447 | 3 sur 4 |
| Lyon | -2,38 | -1,09 | -2,16 | -1,41 | -2,08 | -1,22 | n.d. | n.d. | 164 / 229 / 523 | 3 sur 3 |
| Nantes | -0,40 | +0,54 | -0,54 | -0,23 | -0,45 | +0,24 | n.d. | n.d. | 200 / 235 / 263 | 2 sur 3 |

Sur l'année type : **11 cas mieux sur 19**. Sur ERA5-Land, 5 ans : 18 sur 24 (Bordeaux 4 sur 4, Marseille 1 sur 4).

- **Double compte la nuit** : à Strasbourg, Marseille et Nantes, l'année type corrigée devient plus chaude que le centre
  la nuit (+0,54 à +1,09 K), alors qu'elle en était à -0,49 à +0,13 K : la moitié de l'îlot y était déjà.
- **L'après-midi**, ce qui manque surtout à l'année type, c'est le chaud de l'aéroport lui-même : ses degrés-heures
  restent à 20 à 70 % de ceux du centre après correction.
- **Le jour négatif** (Strasbourg -0,40 K, Marseille -1,45 K l'après-midi d'été) baisse encore des degrés-heures déjà trop
  bas (448 à 374, 330 à 164). Le couper à 0 ne garderait que ce qui arrange et ne corrigerait pas l'année type non plus.

### 8.3 Ce que coûte un écart moyen (les nuits fortes lissées)

P de l'année Y + l'écart moyen des 4 autres années de 2020 à 2024, contre C mesurée l'année Y, sommé sur les 5 ans.
« Part » : la part de l'écart C - P retrouvée.

| Ville | DH > 26 °C P / P + écart / C | part | DH de nuit > 20 °C, part | nuits > 20 °C P / P + écart / C | DJU 18 par an P / P + écart / C | erreur horaire P / P + écart |
|---|---|---|---|---|---|---|
| Bordeaux | 9 817 / 11 993 / 12 351 | 86 % | 114 % | 47 / 79 / 76 | 1 652 / 1 526 / 1 527 | 0,90 / 0,66 K |
| Strasbourg | 6 956 / 5 950 / 5 843 | 90 % | 114 % | 10 / 26 / 29 | 2 391 / 2 272 / 2 272 | 1,13 / 0,88 K |
| Marseille | 17 348 / 13 274 / 12 984 | 93 % | 106 % | 277 / 324 / 350 | 1 399 / 1 209 / 1 209 | 1,75 / 1,45 K |
| Paris | 5 255 / 5 381 / 5 478 | 57 % | 109 % | 20 / 29 / 41 | 2 126 / 1 986 / 1 986 | 0,93 / 0,74 K |
| Lyon | 11 912 / 13 348 / 13 497 | 91 % | 102 % | 67 / 98 / 104 | 1 820 / 1 720 / 1 720 | 1,14 / 0,96 K |
| Nantes | 4 772 / 5 620 / 5 214 | 192 % | 168 % | 11 / 27 / 18 | 1 928 / 1 800 / 1 795 | 0,95 / 0,76 K |

**Ajouté à une année MESURÉE à l'aéroport, l'écart moyen marche** : 86 à 93 % des degrés-heures retrouvés dans 4 villes,
les degrés-jours au degré près, l'erreur horaire réduite d'un quart. Le lissage des nuits fortes coûte peu sur l'année
(Paris 57 % ; Nantes 192 %, l'écart d'une année à l'autre y dépassant l'écart moyen, non analysé). Le défaut n'est donc pas l'écart moyen : c'est la base à
laquelle on l'ajoute (8.1).

### 8.4 L'altitude

C - P : Bordeaux -37 m (+0,24 K du seul relief à 6,5 K/km [H]), Strasbourg -11 m, Marseille +69 m (-0,45 K), Paris
-11 m, Lyon -32 m (+0,21 K), Nantes -9 m. Le relief est dans l'écart ; il vaut pour un bâtiment à l'altitude de la
station proche, faux par nuit d'inversion. À Bordeaux et Lyon, il peut faire le quart à la moitié de l'écart de nuit.

### 8.5 Ce que la méthode ferait à l'étude de docs/INSTALLATION.md (Bordeaux)

Construite dans le script, non ajoutée. Au lieu 44,841, -0,570, les règles proposées (la plus proche qui mesure T à 90 %
3 années sur 5 ; la référence, la plus proche qui mesure aussi le rayonnement) prennent Bordeaux-Paulin (1,8 km, 10 m)
et **Villenave-d'Ornon-INRAE** (5,7 km, 25 m), pas Mérignac : écart nuit d'été +0,60 K, après-midi +0,49 K, hiver
+0,46 K. Dehors : 1 141 °C.h au-dessus de 26 °C contre 1 344, nuits au-dessus de 20 °C 5 contre 8. Ombres tous les
30 jours, les 2 fichiers donnés par `[lieu] meteo` :

| Scénario | DH d'inconfort, type / corrigé | froid climatisé (kWh) | chauffage (kWh) |
|---|---|---|---|
| tel quel | 811 / 932 (+15 %) | 6 466 / 7 345 (+14 %) | 20 591 / 19 187 (-7 %) |
| casquettes | 489 / 576 (+18 %) | 4 578 / 5 265 (+15 %) | 22 902 / 21 362 (-7 %) |
| nuit ouverte | 435 / 505 (+16 %) | 3 622 / 4 181 (+15 %) | 20 595 / 19 191 (-7 %) |
| les 2 | 303 / 354 (+17 %) | 2 851 / 3 296 (+16 %) | 22 905 / 21 364 (-7 %) |

Le classement des scénarios ne bouge pas. L'effet est du même ordre que celui de Paulin sur une année mesurée (partie 5 :
+17 % de froid, -7 % de chauffage), mais à Bordeaux l'été de l'année type ne peut pas être comparé à Paulin (8.1).

### 8.6 Décision : pas d'option

L'option n'est pas ajoutée à `src/`. La méthode repose sur « l'année type = l'aéroport », que les mesures démentent : le
biais de l'année type à l'aéroport (-3,7 à +0,7 K selon l'heure et la ville) vaut ou dépasse l'écart qu'on ajouterait ;
la nuit, la correction compte 2 fois l'îlot dans 3 villes sur 5 ; elle ne rapproche l'année type du centre que dans 11
cas sur 19, aucun à Marseille. Un compte rendu qui dirait « îlot de chaleur mesuré » promettrait plus que cela.

Ce qui reste défendable aujourd'hui : pour un bâtiment de ville, une année MESURÉE (`source_de_l_annee_reelle =
"station"`, température à la station la plus proche par défaut), où l'écart s'ajoute à ce qu'il suppose (8.3). Piste
non essayée : recaler l'année type sur la station proche par l'écart moyen station moins ERA5 **de la même source**
(il faudrait la série horaire d'ERA5 de PVGIS, que Rayflect ne lit pas ; non vérifié qu'elle donne la température), ce
qui corrige à la fois le cycle écrasé d'ERA5 et l'îlot, sans supposer que l'année type est l'aéroport. ERA5-Land
d'Open-Meteo n'en est pas un substitut : autre maille, et gratuit pour un usage non commercial seulement.

Non vérifié : l'été de l'année type à Bordeaux contre Paulin ; Lyon et Nantes contre C, 1 mois d'été chacun ; les
stations des départements voisins ; Paris, où la référence que prendrait la méthode est Montsouris (elle-même en
ville), pas Orly.

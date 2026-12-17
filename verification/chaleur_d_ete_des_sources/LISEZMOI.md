# La chaleur d'été d'Open-Meteo contre les stations de Météo-France

Les années réelles de Rayflect viennent par défaut de l'archive d'Open-Meteo (`io/climats`, modèle `era5_seamless`).
Sur 2022, la source « station » (`io/annee_mesuree`) donnait 2 fois plus de degrés-heures au-dessus de 26 °C
qu'Open-Meteo à Strasbourg et 1,6 fois plus à Marseille. Ce banc mesure si c'est systématique, d'où ça vient, et ce
qu'une correction coûterait. Mesuré le 12/12/2026 ; rien dans `src/` n'a changé.

- Le script, rejouable : `verification/chaleur_d_ete_des_sources.py` (environ 10 minutes au 1er passage, puis
  quelques secondes depuis le cache). Ses sorties complètes sont plus longues que les tableaux ci-dessous.
- L'essai EnergyPlus de la partie 5 se rejoue à la main ; ses 4 fichiers d'étude sont décrits plus bas.

## 1. Les données, et leur droit

| Donnée | Source | Licence |
|---|---|---|
| Température horaire des stations (T, « sous abri instantanée ») | Météo-France, données climatologiques de base horaires, un fichier par département pour 2020 à 2024 [S : https://www.data.gouv.fr/datasets/donnees-climatologiques-de-base-horaires/ ; définition de T dans `H_descriptif_champs.csv` du même jeu] | Licence Ouverte 2.0 |
| Température horaire des réanalyses | API d'archives d'Open-Meteo, sans clé [S : https://open-meteo.com/en/docs/historical-weather-api] | CC BY 4.0, gratuite pour un usage non commercial |

Les fichiers (9 à 39 Mo par département, 9 départements) et les réponses d'Open-Meteo sont gardés dans le cache de
Rayflect, jamais dans le dépôt. Les demandes à Open-Meteo sont groupées (23 points par appel), limitées à mai à
septembre et espacées selon le poids que le service leur compte [S : https://open-meteo.com/en/pricing, 600 appels par
minute, une demande de plus de 2 semaines comptée pour plusieurs]. Aucune n'a été refusée pour une limite atteinte [M].

Ce que dit la documentation d'Open-Meteo [S : https://open-meteo.com/en/docs/historical-weather-api, lue le
12/12/2026] : `era5_seamless` combine « temperature and humidity from ERA5-Land with wind and solar radiation from
ERA5 » ; ERA5 a une maille de 25 km, ERA5-Land de 10 km, CERRA de 5 km (Europe, 1985 à juin 2021), ECMWF IFS de 9 km
(depuis 2017) ; `best_match` « combines IFS HRES, ERA5 and ERA5-Land » ; `temperature_2m` est une valeur instantanée ;
`elevation` sert à une « statistical downscaling », par défaut sur un modèle numérique de terrain de 90 m, et
`elevation=nan` la coupe ; `cell_selection=land` (le défaut) cherche une maille terrestre d'altitude proche.

## 2. Les points comparés

Rayflect demande `latitude` et `longitude` du lieu à 4 décimales, `models=era5_seamless`, `timezone=GMT`, sans
`elevation` ni `cell_selection` (`climats.annee_reelle`). Le banc prend la mairie de chaque ville comme lieu, et
compare aussi Open-Meteo au point exact de la station de périphérie (OM(P)), pour séparer l'effet du point de celui de
la source.

| Ville | Maille rendue au lieu, altitude d'Open-Meteo | Station de centre (C) | Station de périphérie (P) |
|---|---|---|---|
| Bordeaux | 44,800, −0,600 ; 16 m | Bordeaux-Paulin, 1,5 km, 10 m | Bordeaux-Mérignac, 8,9 km, 47 m |
| Strasbourg | 48,600, 7,800 ; 142 m | Strasbourg-Botanique, 1,5 km, 139 m | Strasbourg-Entzheim, 8,6 km, 150 m |
| Marseille | 43,300, 5,400 ; 6 m | Marseille-Observatoire, 2,2 km, 75 m | Marignane, 20,2 km, 6 m |
| Paris | 48,900, 2,400 ; 36 m | Paris-Montsouris, 4,0 km, 75 m | Orly, 15,8 km, 86 m |
| Lyon | 45,800, 4,800 ; 184 m | Lyon-Tête d'Or, 1,8 km, 170 m (2 099 h manquantes) | Lyon-Bron, 10,0 km, 202 m |
| Toulouse | 43,600, 1,400 ; 153 m | aucune à moins de 25 km | Toulouse-Blagnac, 5,6 km, 151 m |
| Nantes | 47,200, −1,600 ; 19 m | Nantes-Ville, 3,8 km, 8 m | Nantes-Bouguenais, 8,7 km, 26 m |
| Lille | 50,600, 3,100 ; 27 m | aucune à moins de 25 km | Lille-Lesquin, 7,2 km, 47 m |

Toutes les valeurs [M]. Au point de chaque station, l'altitude rendue par Open-Meteo est à 4 m près celle de la
station. Les autres stations ont au plus 3 heures manquantes sur 18 360.

## 3. Villes x années

Degrés-heures au-dessus de 26 °C de l'air extérieur, mai à septembre (°C.h) ; moyennes des maximales et minimales
quotidiennes, jours à 30 °C ou plus et nuits au-dessus de 20 °C, juin à août, sur 5 ans. OM = Open-Meteo au lieu,
comme Rayflect [M]. Le tableau complet (DH > 28 °C, chaque année, OM(P)) est dans la sortie du script.

| Ville | Source | 2020 | 2021 | 2022 | 2023 | 2024 | Tmax JJA | Tmin JJA | Jours ≥ 30 °C | Nuits > 20 °C |
|---|---|---|---|---|---|---|---|---|---|---|
| Bordeaux | C | 2516 | 1216 | 4189 | 2611 | 1541 | 28,0 | 17,2 | 134 | 63 |
| Bordeaux | P | 1947 | 933 | 3509 | 2005 | 1201 | 27,2 | 16,4 | 116 | 41 |
| Bordeaux | OM | 1844 | 834 | 3440 | 2005 | 919 | 26,5 | 16,8 | 97 | 50 |
| Strasbourg | C | 1262 | 447 | 2001 | 1336 | 777 | 26,3 | 16,2 | 85 | 29 |
| Strasbourg | P | 1361 | 594 | 2250 | 1709 | 997 | 26,9 | 15,0 | 103 | 11 |
| Strasbourg | OM | 1088 | 186 | 1122 | 939 | 544 | 24,9 | 15,5 | 54 | 24 |
| Marseille | C | 2001 | 1490 | 3738 | 2988 | 2752 | 29,4 | 21,0 | 210 | 303 |
| Marseille | P | 2906 | 2486 | 5056 | 3682 | 3187 | 30,6 | 20,0 | 278 | 252 |
| Marseille | OM | 1740 | 1213 | 3273 | 2446 | 2230 | 28,4 | 20,7 | 144 | 296 |
| Paris | C | 1412 | 467 | 1628 | 1218 | 739 | 25,6 | 16,2 | 70 | 38 |
| Paris | P | 1431 | 461 | 1562 | 1168 | 610 | 25,6 | 15,2 | 65 | 20 |
| Paris | OM | 1190 | 211 | 1279 | 708 | 375 | 24,4 | 14,9 | 40 | 17 |
| Lyon | C | 1886 | 1371 | 4046 | 3730 | 2413 | 29,7 | 18,3 | 184 | 96 |
| Lyon | P | 2826 | 1089 | 3465 | 3248 | 2120 | 28,6 | 17,0 | 174 | 69 |
| Lyon | OM | 2058 | 505 | 2859 | 2605 | 1259 | 27,1 | 17,0 | 125 | 68 |
| Toulouse | P | 2535 | 1406 | 4689 | 3025 | 1999 | 28,7 | 17,5 | 171 | 96 |
| Toulouse | OM | 2750 | 1452 | 4770 | 2927 | 1527 | 28,1 | 17,8 | 163 | 106 |
| Nantes | C | 990 | 548 | 2140 | 1000 | 456 | 25,2 | 15,5 | 67 | 15 |
| Nantes | P | 872 | 501 | 2080 | 886 | 373 | 24,8 | 14,5 | 61 | 11 |
| Nantes | OM | 706 | 302 | 1777 | 614 | 270 | 23,9 | 15,5 | 44 | 22 |
| Lille | P | 1025 | 110 | 885 | 599 | 397 | 23,9 | 14,2 | 39 | 7 |
| Lille | OM | 657 | 40 | 554 | 281 | 191 | 22,6 | 14,0 | 20 | 6 |

Lyon-Tête d'Or manque 2 099 heures, surtout en 2020 : sa ligne 2020 est basse pour cette raison [M].

Cumul 2020 à 2024 des degrés-heures au-dessus de 26 °C [M] :

| Ville | OM / C | OM / P | OM(P) / P |
|---|---|---|---|
| Bordeaux | 0,75 | 0,94 | 0,91 |
| Strasbourg | 0,67 | 0,56 | 0,62 |
| Marseille | 0,84 | 0,63 | 1,24 |
| Paris | 0,69 | 0,72 | 0,64 |
| Lyon | 0,69 | 0,73 | 0,71 |
| Toulouse | | 0,98 | 0,98 |
| Nantes | 0,71 | 0,78 | 0,81 |
| Lille | | 0,57 | 0,55 |

## 4. Le biais par heure du jour

Open-Meteo au lieu moins la station de périphérie, juin à août 2020 à 2024, °C, heure UTC (le soleil est au plus haut
vers 12 h UTC en France) [M] :

| Ville | 0 h | 4 h | 8 h | 12 h | 14 h | 16 h | 20 h | Moyenne | EQM | r |
|---|---|---|---|---|---|---|---|---|---|---|
| Bordeaux | +0,5 | +0,3 | −0,2 | −0,2 | −0,2 | −0,4 | +0,3 | +0,04 | 1,21 | 0,972 |
| Strasbourg | +0,2 | +0,3 | −0,9 | −1,4 | −1,5 | −1,6 | −0,2 | −0,67 | 1,80 | 0,946 |
| Marseille | +0,2 | +0,5 | −0,4 | −1,5 | −1,7 | −1,5 | −0,4 | −0,60 | 1,52 | 0,950 |
| Paris | −0,7 | −0,4 | −0,5 | −0,5 | −0,7 | −0,9 | −0,5 | −0,60 | 1,44 | 0,962 |
| Lyon | −0,3 | −0,2 | −0,5 | −1,0 | −1,1 | −1,2 | −0,5 | −0,64 | 1,69 | 0,956 |
| Toulouse | 0,0 | +0,3 | 0,0 | 0,0 | −0,2 | −0,2 | −0,2 | −0,06 | 1,32 | 0,969 |
| Nantes | +0,7 | +0,7 | −0,1 | −0,3 | −0,5 | −0,6 | +0,3 | +0,10 | 1,26 | 0,969 |
| Lille | −0,4 | −0,3 | −0,7 | −0,6 | −0,7 | −0,9 | −0,6 | −0,60 | 1,28 | 0,971 |

Contre la station de centre, le biais est négatif à toute heure dans les 6 villes qui en ont une, de −0,3 °C
(Marseille) à −1,2 °C (Lyon) en moyenne, avec le même creux l'après-midi [M].

## 5. Les modèles et les réglages de l'archive

Au point de chaque station, juin à août 2022 (2020 pour CERRA, qui s'arrête en juin 2021). Biais et écart quadratique
(EQM) horaires en °C ; entre parenthèses, la station [M].

| Essai | Station | Biais | EQM | DH > 26 °C (station) | Tmax moy. (station) |
|---|---|---|---|---|---|
| era5_seamless (le défaut) | Mérignac | −0,16 | 1,24 | 3332 (3509) | 28,9 (29,7) |
| | Entzheim | −0,57 | 1,89 | 1222 (2250) | 27,0 (28,9) |
| | Marignane | +0,27 | 1,58 | 5811 (5056) | 32,8 (32,3) |
| | Paulin / Botanique / Observatoire | −0,49 / −0,99 / −0,74 | 1,31 / 1,80 / 1,58 | 3480 / 1122 / 2761 (4189 / 2001 / 3738) | |
| era5_land | les 6 stations | identique à era5_seamless, à la décimale près | | | |
| era5 | Mérignac | −0,14 | 1,16 | 3789 (3509) | 29,6 (29,7) |
| | Entzheim | −0,24 | 1,19 | 1777 (2250) | 28,0 (28,9) |
| | Marignane | +0,62 | 1,56 | 6688 (5056) | 33,5 (32,3) |
| | Paulin / Botanique / Observatoire | −0,46 / −0,43 / +0,58 | 1,21 / 1,30 / 2,44 | 3898 / 1805 / 6031 | |
| best_match | les 6 stations | identique à ecmwf_ifs en 2022 | | | |
| ecmwf_ifs | Mérignac / Entzheim / Marignane | −0,69 / −0,41 / −1,61 | 1,30 / 1,54 / 2,24 | 2864 / 1439 / 2727 | |
| era5_seamless, `elevation` = altitude de la station | les 6 stations | identique au défaut | | | |
| era5_seamless, `elevation=nan` | Paulin / Observatoire / Marignane | −0,64 / −0,98 / +0,67 | 1,37 / 1,71 / 1,58 | 3359 / 2507 / 6762 | |
| era5_seamless, `cell_selection=nearest` | Marignane | +0,62 | 1,56 | 6688 | identique au défaut ailleurs |
| cerra (2020) | Mérignac / Entzheim / Marignane | −0,26 / −0,06 / +0,18 | 1,15 / 1,44 / 1,12 | 1901 / 1423 / 3262 (1947 / 1361 / 2906) | |
| era5_seamless (2020), pour comparer | Mérignac / Entzheim / Marignane | −0,10 / +0,17 / +0,39 | 1,23 / 1,82 / 1,41 | 1804 / 1226 / 3760 | |

era5 contre era5_seamless, au lieu, sur les 8 villes et les 5 ans : degrés-heures cumulés et écart horaire de juin à
août à la station de périphérie [M] :

| Ville | DH C | DH P | DH era5_seamless | DH era5 | EQM seamless | EQM era5 | Biais seamless | Biais era5 |
|---|---|---|---|---|---|---|---|---|
| Bordeaux | 12073 | 9595 | 9041 | 10420 | 1,21 | 1,10 | +0,04 | +0,10 |
| Strasbourg | 5822 | 6911 | 3878 | 6270 | 1,80 | 1,15 | −0,67 | +0,04 |
| Marseille | 12970 | 17318 | 10903 | 24144 | 1,52 | 1,47 | −0,60 | +0,55 |
| Paris | 5464 | 5233 | 3764 | 4841 | 1,44 | 1,09 | −0,60 | −0,41 |
| Lyon | 13446 | 12748 | 9286 | 13013 | 1,69 | 1,18 | −0,64 | −0,10 |
| Toulouse | | 13655 | 13426 | 15066 | 1,32 | 1,22 | −0,06 | +0,19 |
| Nantes | 5134 | 4712 | 3670 | 4496 | 1,26 | 0,97 | +0,10 | −0,01 |
| Lille | | 3016 | 1722 | 1500 | 1,28 | 1,32 | −0,60 | −0,80 |

`era5` rend les 10 grandeurs horaires que Rayflect demande, sans valeur manquante, à Strasbourg sur 2 jours de juillet
2022 [M]. Avec `era5`, seules la température, l'humidité et la rosée changeraient : le vent et le soleil
d'`era5_seamless` viennent déjà d'ERA5 [S : la documentation citée au point 1].

## 6. La portée dans une étude : Strasbourg 2022 dans EnergyPlus

L'exemple `exemples/volets_roulants/etude.toml` (un petit collectif de 2 niveaux, 3 scénarios de volets), posé à
Strasbourg (48,5734, 7,7521), `climat = 2022`, joué 2 fois : `source_de_l_annee_reelle = "open_meteo"` puis
`"station"`. Puis le même, climatisé (`climatisation = true`), scénario « volets ouverts » seul, pour le froid.
EnergyPlus 25.2, ombres tous les 30 jours. Les 4 études ont abouti sans erreur : c'est le 1er essai de bout en bout de
la source « station », qui a retenu Strasbourg-Entzheim à 8,6 km et écarté Strasbourg-Botanique, sans rayonnement [M]. Depuis le 16/12/2026, la température vient par défaut de la station la
plus proche : pour rejouer ce tableau, ajouter `temperature_a_la_station_la_plus_proche = false` à `[lieu]`.

| Résultat (niveau 1, le plus chaud) | Open-Meteo | Station | Écart |
|---|---|---|---|
| Degrés-heures d'inconfort, volets ouverts (°C.h) | 849 | 1169 | +38 % |
| Degrés-heures, fermés la nuit et à la chaleur | 508 | 679 | +34 % |
| Gain des volets fermés à la chaleur | −341 (−40 %) | −490 (−42 %) | même rang des scénarios |
| Heures au-dessus de 26 °C, volets ouverts | 1107 | 1311 | +18 % |
| Degrés-heures du niveau 0, volets ouverts | 119 | 176 | +48 % |
| Besoin de froid, climatisé à 26 °C (kWh) | 2090 | 2744 | +31 % |
| Chauffage (kWh) | 29 988 | 30 250 | +0,9 % |

Toutes les valeurs [M]. Les fichiers d'étude et les sorties sont restés dans le dossier de travail de la mesure, pas
dans le dépôt.

## 7. Lecture

1. L'écart est systématique : sur 40 couples ville x année, Open-Meteo donne moins de degrés-heures au-dessus de
   26 °C que la station de périphérie 36 fois, autant 1 fois, plus 3 fois (Toulouse 2020 à 2022) [M].
2. Sur 5 ans, Open-Meteo au lieu fait 56 à 98 % des degrés-heures de la station de périphérie, 67 à 84 % de ceux du
   centre ; Toulouse (0,98) et Bordeaux (0,94) sont les exceptions, pas la règle [M].
3. Ce sont les après-midi : de 12 à 16 h UTC, −1,0 à −1,7 °C à Strasbourg, Marseille et Lyon, alors que les nuits sont
   justes ou plus chaudes. Les maximales d'été sont trop basses de 0,6 à 2,2 °C dans les 8 villes, les minimales à
   1 °C près : l'amplitude du jour est écrasée, ce n'est pas un décalage d'heure [M].
4. Ce n'est pas l'altitude : au point de chaque station, Open-Meteo prend l'altitude de la station à 4 m près, et
   imposer `elevation` ne change rien ; `elevation=nan` (l'altitude moyenne de la maille, sans correction) change
   les degrés-heures des stations de ville de −9 à +4 %, et `cell_selection=nearest` ne change que Marignane, au bord de
   l'eau, où il prend une autre maille [M].
5. Ce n'est pas l'instant de mesure : station et Open-Meteo donnent tous 2 une température instantanée [S], et le biais
   ne change pas de signe entre le matin et le soir comme le ferait un décalage [M].
6. C'est le modèle : `era5_seamless` prend sa température à ERA5-Land, identique à `era5_land` à la décimale [M].
   `era5`, à 25 km, fait mieux en écart horaire dans 7 villes sur 8 et ramène Strasbourg de 0,56 à 0,91 de la station,
   Lyon de 0,73 à 1,02 [M].
7. Mais `era5` n'est pas une correction sûre : il dépasse la station de 39 % à Marseille (une maille de 25 km mêlée de
   mer et de collines), de 10 % à Toulouse, et fait pire à Lille [M]. CERRA (5 km) est le meilleur des modèles essayés
   sur 2020, mais il s'arrête en juin 2021 [S, M].
8. Le point de la station compte autant que la source : à Bordeaux, le centre (Paulin) fait 26 % de degrés-heures de
   plus que Mérignac, à Marseille, Marignane 34 % de plus que l'Observatoire ; à Strasbourg, le centre est plus frais
   que l'aéroport [M].
9. Pour une étude : sous Open-Meteo, l'inconfort d'été d'un logement de Strasbourg en 2022 sort 34 à 48 % plus bas
   que sous la station, le froid 31 % plus bas ; le classement des scénarios ne change pas [M].
10. Niveau de preuve : l'écart et sa forme (les après-midi) sont mesurés sur 8 villes et 5 ans ; l'attribution à la
    température d'ERA5-Land vient d'un essai direct (`era5_land` = `era5_seamless`, `era5` plus proche) ; POURQUOI
    ERA5-Land écrase les après-midi n'est pas établi ici [H : un schéma de surface trop humide ou une maille de 10 km
    qui mêle ville, campagne et eau ; aucune source lue].

## 8. Ce qu'une correction coûterait

Passer l'archive à `era5` : `MODELE_DU_PASSE` dans `climats.py` (1 ligne), le préfixe des fichiers du cache pour ne
pas relire les anciennes réponses (2 lignes : `era5s_`), le texte du docstring et de la remarque du compte rendu
(environ 6 lignes), et les noms de fichiers posés par les essais (`era5s_`, 3 fois dans `tests/test_climats.py`, 2 fois
dans `tests/test_annee_mesuree.py`) : une quinzaine de lignes en tout [M : lu dans le code]. La période couverte
passerait de 1950 à 1940 (ERA5-Land commence en 1950 [S]). `etes()` prendrait le même modèle. Le gain n'est pas uniforme (point 7) :
non recommandé sans un essai plus large, des villes côtières surtout. Une autre piste, non essayée : garder
`era5_seamless` et proposer la source « station » quand une station mesure le global à moins de 25 km.

## 9. Ce qui n'est pas vérifié

- Le mécanisme du biais d'ERA5-Land : aucune publication lue.
- Les modèles de l'archive que la documentation nomme et que ce banc n'a pas essayés : `ecmwf_ifs_analysis_long_window`
  (depuis 2024, toutes les 6 heures) et l'ensemble ERA5 (3 heures, 55 km).
- Les années avant 2020 : un seul fichier par département a été lu.
- La représentativité des stations : chacune voit son terrain ; Lyon-Tête d'Or a 2 099 h manquantes ; Toulouse et Lille
  n'ont pas de station de centre.
- La correction d'altitude d'Open-Meteo : sa méthode n'est pas décrite dans la documentation lue [S].
- L'étude EnergyPlus est une seule étude, une seule année, une seule ville.

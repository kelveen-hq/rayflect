# Calculé contre mesuré : les maisons jumelles de Holzkirchen

Le banc de Gironde (`verification/consommations_mesurees/`) confronte Rayflect à des compteurs, mais il mélange 3
choses : le moteur, les valeurs par défaut et ce que le compteur mesure vraiment. Ce cas retire les 2 dernières : un
bâtiment réel dont l'enveloppe, la ventilation, les apports et la météo sont mesurés, pour ne laisser que l'erreur du
calcul et de la façon dont Rayflect décrit le bâtiment.

Ce plan est écrit le 12/12/2026 AVANT tout calcul de ces maisons par Rayflect. Les parties 1 à 6 se figent au
premier calcul ; la partie 7 (les résultats) s'écrira après. Un critère qui changerait se daterait à côté, avec sa
raison. Ce qui a été lu dans les mesures pour écrire ce plan est dit en partie 2 : les bornes des phases et les
totaux d'énergie mesurés, rien d'autre.

## 1. La source, et son droit

| Donnée | Source | Licence |
|---|---|---|
| Spécification de l'expérience (61 pages) | M. Kersken et P. Strachan, « Twin House Experiment IEA EBC Annex 71, Validation of Building Energy Simulation Tools, Specifications and dataset », Fraunhofer IBP, version 1.0 du 27/04/2020, dépôt Fordatis, `fordatis.fraunhofer.de/handle/fordatis/161.2` | CC BY-SA 4.0 |
| Mesures de l'expérience principale (45 Mo) | même dépôt, `03_Data_Main_Experiment.zip` | CC BY-SA 4.0 |
| Documents annexes (306 Mo) : plans cotés, compositions des parois, masques, liste des canaux | même dépôt, `02_Additional Documents.zip` | CC BY-SA 4.0 |
| Mesures de l'expérience étendue (52 Mo) | même dépôt, `04_Data_Extended_Experiment.zip` | CC BY-SA 4.0 |

- Le partage à l'identique interdit de verser ces fichiers dans le dépôt, qui a une autre licence. Ils restent hors
  dépôt, dans `verification/meteo/holzkirchen_annexe71/` (dossier non suivi), téléchargés par le script à la demande.
  Le dépôt ne reçoit que le script, ce plan et le tableau des écarts, avec la citation de la source.
- Téléchargés le 12/12/2026 : la spécification, l'expérience principale et les documents annexes. Pas encore :
  l'expérience étendue. (Ajout du 12/12/2026 : l'expérience étendue est téléchargée à son tour, dans
  `mesures_etendues/`, voir partie 7.)
- Le DOI à citer n'est pas tranché : la spécification écrit `10.24406/fordatis/75` (§1.1), la page du dépôt
  affiche `10.24406/fordatis/76.2`. À régler avant toute publication.

## 2. Le bâtiment et l'expérience [S : spécification, sections entre parenthèses]

2 maisons identiques, N2 (référence) et O5 (essai), à Holzkirchen : 47,874 °N, 11,728 °E, 680 m, heures en UTC+1
toute l'année (§3.1). Un rez-de-chaussée et des combles habités, 165,75 m² et 364,15 m³ en 4 volumes d'air (§3.8,
tableau 12), sur une cave dont la température est mesurée.

| Grandeur | Valeur | Où |
|---|---|---|
| U des murs | 0,24 ouest et est ; 0,21 sud et nord au rez-de-chaussée ; 0,28 et 0,29 en pied de comble | tableau 3 |
| U du plafond, du plancher, du toit | 0,51 ; 0,29 ; 0,22 W/m².K | tableau 3 |
| Fenêtres | Uw 1,20 ; Ug 1,1 ; Uf 1,0 ; ψ du bord de vitrage 0,05 W/m.K ; g 0,602 à incidence normale (EN 410), 0,525 hémisphérique | §3.5, tableau 5 |
| Porte d'entrée | U 0,94 W/m².K | tableau 3 |
| Ponts thermiques | ψ de chaque liaison, calculés par HEAT2 et TRISCO | §3.7, tableaux 6 à 11 |
| Étanchéité | n50 0,87 par heure (N2), 1,10 (O5) ; soit 0,061 et 0,077 par heure en moyenne par la règle des 7 % de la DIN V 18599-2 | §3.2.1, tableau 1 |
| Traceur | 0,04 par heure pour O5, ventilation arrêtée et bouches scellées | §3.2.2 |
| Coefficient de déperdition mesuré | 107 W/K (N2), 103 W/K (O5) | §3.2.3 |
| Écart entre les 2 maisons | 4,25 % d'énergie cumulée sur 12 jours | §3.2.3 |
| Ventilation mécanique | 100 m³/h soufflés au séjour, 50 extraits en salle de bain, 50 en salle à manger, 50 soufflés et extraits aux combles ; débits mesurés heure par heure | §3.8, tableau 13 |
| Chauffage de N2 | convecteurs électriques, 30 % rayonnés et 70 % convectés, puissance mesurée par pièce | §3.10 |
| Absorption des parois | 0,23 dehors, 0,17 dedans | §3.4 |
| Albédo du sol | 0,23 sur herbe ; mesuré en continu devant les fenêtres sud | §3.17 |
| Volets roulants | fermés à l'ouest du rez-de-chaussée, ouverts ailleurs ; absorption 0,32 | §3.6, §3.15.7 |

**Les phases de l'expérience principale**, du 07/12/2018 18:00 au 01/03/2019 00:00, 1 998 heures de mesures. Le
tableau 17 de la spécification ne s'extrait pas en texte : les bornes ci-dessous viennent du texte (§3.2.3, §4) et
ont été retrouvées dans les mesures de N2.

| Phase | Du | Au | Ce qui s'y passe | Chauffage mesuré de N2 | Apports injectés |
|---|---|---|---|---|---|
| Chauffe constante | 07/12/2018 18:00 | 19/12/2018 09:00 | 21 °C partout, ventilation arrêtée et scellée, aucun occupant, un brasseur d'air par pièce, trappe des combles ouverte | 494 kWh, plus 83 kWh de 10 brasseurs (corrigé le 12/12/2026 : 8 kWh lus d'abord, voir partie 7) | 0 |
| Occupants 1 | 19/12/2018 09:00 | 01/02/2019 10:30 | 21 °C, réduit à 17 °C de 23 h à 6 h, ventilation en marche, apports simulés, trappe fermée | 2 676 kWh | 741 kWh |
| Occupants 2 | 01/02/2019 10:30 | 01/03/2019 00:00 | consignes par pièce, fenêtre d'une chambre des combles basculée et porte de cuisine manœuvrées, trappe ouverte | 1 269 kWh | 464 kWh |

Accidents signalés par la source (§6.2), à écarter de la comparaison : le profil « occupants 2 » lancé par erreur
pendant environ 1,5 jour en phase 1 (retrouvé dans les mesures : fenêtre ouverte le 23/01/2019 à 10:00) ; des bouches
d'air givrées, par exemple le matin du 01/01/2019 (les débits mesurés le portent) ; la panne d'automate du 24 au
25/12/2018 ne touche que O5.

## 3. Ce qu'on compare, et ce qu'on ne compare pas

**Retenu : la maison N2**, chauffée par convecteurs. Sa puissance de chauffage est mesurée pièce par pièce, sans
système à modéliser entre le besoin et la mesure.

**Écarté, et pourquoi.**

- La maison O5 en expérience principale : pompe à chaleur et plancher chauffant. Elle mesurerait le système, pas le
  besoin ; à reprendre quand le besoin de N2 tient.
- La phase « occupants 2 » en critère : la fenêtre basculée et la porte manœuvrée demandent un débit d'ouvrant que
  rien ne mesure directement. Elle est calculée et montrée, sans verdict.
- L'expérience étendue (humidité, évolution libre d'avril à juin) : c'est le seul jeu d'été, donc le plus utile au
  confort d'été de Rayflect, mais il n'est pas téléchargé. Étape suivante, avec son propre plan.

**2 façons de jouer le calcul**, celles de la source (§6.1) :

- **Besoin prédit.** La consigne de chaque niveau est la température mesurée, heure par heure ; Rayflect rend le
  chauffage. C'est la grandeur que Rayflect publie, donc le critère principal.
- **Température prédite.** La puissance de chauffage mesurée est injectée comme un apport, sans consigne ; Rayflect
  rend la température. Elle dit si l'inertie et les apports solaires sont justes.

**2 niveaux de description**, pour séparer le moteur des valeurs par défaut :

- **Tout connu.** Chaque valeur de la partie 2 est donnée à Rayflect. C'est le niveau qui porte les critères.
- **Par défaut.** La maison décrite comme le ferait un utilisateur pressé : emprise, niveaux, période, usage, le
  reste aux valeurs par défaut. Sans critère : il mesure ce que coûtent les défauts sur un bâtiment où la vérité est
  connue, à rapprocher du banc de Gironde. Il lui manque l'année de construction, que la spécification ne donne pas.

## 4. Comment la maison est décrite à Rayflect

- **Par une étude**, aussi loin que ses clés vont : contour et niveaux, U des parois, fenêtres, étanchéité, ponts
  thermiques, fichier météo du site, température sous le plancher. Ce que l'étude ne sait pas dire est ajouté par
  le script sur le modèle, une ligne par ajout, et listé dans les résultats : cette liste est un résultat du cas.
  Attendus dans cette liste [H, à vérifier dans le code] : apports mesurés heure par heure, débits de ventilation
  mesurés, consigne horaire lue dans un fichier, ψ donnés liaison par liaison.
- **2 zones**, une par niveau, comme Rayflect découpe un bâtiment. Les mesures par pièce sont ramenées au niveau par
  la moyenne pondérée des volumes. La phase de chauffe constante s'y prête : toutes les pièces à 21 °C, air brassé,
  trappe ouverte. En phase « occupants 1 », couloir, entrée et escalier ne sont pas chauffés : l'écart que cela
  crée est une limite du découpage, à chiffrer et non à corriger.
- **Sous le plancher** : la température mesurée de la cave (2 sondes), imposée comme condition de l'autre face.
- **La météo** : un fichier écrit depuis la station du site (température, humidité, pression, vent, rayonnement
  global et diffus horizontaux, infrarouge du ciel), le direct tiré du global et du diffus par la hauteur du soleil.
  Hors des dates mesurées, l'année est complétée par ERA5 pour que le fichier soit entier ; seule la période
  mesurée est calculée, après une mise en température à 21 °C (§6.1).
- **L'air** : en chauffe constante, l'infiltration seule (0,061 par heure [S]) ; ensuite les débits mesurés, plus
  l'infiltration.
- **Les apports** : en chauffe constante, la puissance mesurée des brasseurs ; ensuite les apports injectés mesurés
  par pièce, sommés par niveau. Précisé le 12/12/2026 : les brasseurs font 10 fois le canal `sockets_elP`, « somme
  des prises divisée par 10 » [S : liste des canaux de mesure], soit 300 W, un par pièce (§5.2).
- **Les masques proches et les compositions des parois** (donc l'inertie) sont dans les documents annexes.
- **Les U qui font foi, décidé le 12/12/2026 par le propriétaire du dépôt, avant tout calcul EnergyPlus** : ceux du
  classeur des parois (`01_Constructions_TwinHouses.xlsx`), couche par couche, et non ceux du tableau 3 de la
  spécification quand les 2 diffèrent. Le classeur porte les couches, donc l'inertie, et s'accorde avec les calculs
  de ponts thermiques. Le contrôle 3 donne 105,9 W/K avec ces U, 107,9 avec ceux du tableau 3.
- **L'albédo du sol, précisé le 12/12/2026 avant tout calcul EnergyPlus** : le contrôle 2 (partie 7) a montré de la
  neige au sol pendant 1 624 des 1 998 heures. Le calcul prendra l'albédo mesuré heure par heure devant les fenêtres
  sud, qui est une condition aux limites mesurée comme la météo, et non le 0,23 de l'herbe. Le 0,23 est joué à côté,
  pour dire ce que coûte de l'ignorer.

## 5. Les contrôles avant le calcul, sur les données seules

Ils ne demandent pas EnergyPlus et se jouent d'abord. S'ils échouent, c'est la lecture des données ou la
description qui est fausse, et le calcul n'a pas de sens.

1. **Le calage de l'heure.** L'horodatage est-il le début ou la fin de l'heure moyennée ? Le midi solaire du
   rayonnement global par ciel clair doit tomber à 15 minutes près du midi calculé.
2. **Le soleil sur les façades.** La station mesure le rayonnement vertical au nord, à l'est, au sud et à l'ouest.
   La transposition de Rayflect (global et diffus horizontaux vers chaque façade) est comparée à ces 4 mesures, en
   cumul par phase. Attendu : ±10 % au sud [H]. Le banc de Würzburg avait montré 15 à 24 % de trop sans pouvoir
   dire si la faute venait de la réanalyse ou de la transposition ; ici la réanalyse est hors de cause.
3. **Le coefficient de déperdition de la description.** La somme des U × aires, des ψ × longueurs et de
   l'infiltration, calculée à la main depuis la description donnée à Rayflect, doit tomber à ±10 % des 107 W/K
   mesurés [H]. Hors de cette fenêtre, on cherche l'erreur de description (une aire, une paroi oubliée) ; on ne
   règle aucune valeur pour y entrer.

## 6. Les critères, fixés avant le calcul

Niveau « tout connu », maison N2. Les 3 premiers jours de chaque phase sont calculés mais sortis du verdict, comme
la source le fait pour la chauffe constante (§6.1).

| Phase | Façon | Grandeur | Tient si | D'où vient le seuil |
|---|---|---|---|---|
| Chauffe constante | besoin prédit | énergie de chauffage de la phase, calculée / mesurée | 0,90 à 1,10 | [H] 2 fois l'écart entre les 2 maisons (4,25 % [S]) |
| Chauffe constante | besoin prédit | coefficient de déperdition tiré du calcul par la même régression que la mesure | 96 à 118 W/K | [H] ±10 % de 107 W/K [S] |
| Occupants 1 | besoin prédit | énergie de chauffage de la phase, calculée / mesurée | 0,90 à 1,10 | [H] même règle |
| Occupants 1 | besoin prédit | puissance heure par heure : biais moyen et écart type relatif | ±10 % et 30 % | [S à relire dans le texte : ASHRAE Guideline 14-2014, calage horaire, cité de mémoire] |
| Occupants 1 | température prédite | écart moyen de température par niveau | ±1 °C | [S] ordre de grandeur des bons logiciels de la campagne de 2013 (rapport de l'annexe 58, sous-tâche 4a) |
| Occupants 1 | température prédite | écart quadratique moyen par niveau | 1,5 °C | [H] |
| Occupants 2 | les 2 | les mêmes grandeurs | sans verdict | fenêtre et porte manœuvrées |

**Critère ajouté le 12/12/2026, après le calcul de la chauffe constante, par décision du propriétaire du dépôt.**
Les 107 W/K de la source ne se retrouvent pas dans ses mesures publiées (partie 7, ticket 28 du dépôt public) : une
bande centrée sur eux ne juge pas le calcul. Le critère écrit plus haut reste, avec son verdict « ne tient pas ».
S'y ajoute : coefficient de déperdition du calcul / coefficient de la mesure, tirés par la même régression des
mêmes heures, entre 0,90 et 1,10 [H : même règle que l'énergie]. Ce critère a été écrit en connaissant le résultat
de la chauffe constante (0,99) ; il ne vaut preuve que pour les phases suivantes. Ajout du 12/12/2026 : ce 0,99
venait des brasseurs lus 10 fois trop bas ; corrigé, la chauffe constante donne 0,875 et ce critère ne tient pas
pour elle (partie 7).

Ce que le cas ne dira pas, quel que soit le résultat :

- rien sur un immeuble collectif, une chaufferie ou des occupants réels : le facteur 2 des logements récents du banc
  de Gironde reste entier ;
- rien sur l'été tant que l'expérience étendue n'est pas jouée ;
- rien sur un bâti ancien : la maison est isolée par l'extérieur et étanche.

Si un critère ne tient pas, l'ordre des causes à examiner est écrit d'avance : le soleil sur les façades (contrôle
2), le découpage en 2 zones, la condition sous le plancher, l'infiltration (0,061 de la règle contre 0,04 du
traceur), la part rayonnée du convecteur. Aucune valeur de la partie 2 ne se retouche pour faire passer un critère.

## 7. Les résultats

### Les 3 contrôles sans EnergyPlus (12/12/2026, `verification/maisons_jumelles.py`)

**1. Le calage de l'heure tient.** Sur 18 jours clairs, le centre de gravité du rayonnement global horaire tombe
29,2 minutes après le midi solaire : l'horodatage est la FIN de l'heure moyennée, et l'horloge est juste à 1 minute
près. Le soleil d'une heure se prend 30 minutes avant son horodatage.

**2. Le soleil sur les façades : le sud tient sur 2 phases sur 3, et la neige explique le reste.** Rapport du
calculé (direct tiré du global et du diffus, ciel de Perez 1990, albédo 0,23) au mesuré, en cumul par phase :

| Phase | Nord | Est | Sud | Ouest | Heures de neige au sol | Albédo mesuré |
|---|---|---|---|---|---|---|
| Chauffe constante | 0,77 | 0,91 | 0,98 | 0,81 | 144 sur 279 | 0,65 |
| Occupants 1 | 0,73 | 0,84 | 0,94 | 0,77 | 818 sur 1 057 | 0,72 |
| Occupants 2 | 0,65 | 0,87 | 0,89 | 0,74 | 662 sur 662 | 0,53 |

Le calcul manque de soleil partout, le plus au nord et à l'ouest, où le sol fait 16 à 44 % du rayonnement calculé.
Avec l'albédo mesuré heure par heure au lieu de 0,23, les 12 rapports passent entre 0,90 et 1,15 (sud : 1,03, 1,06,
0,97). La transposition elle-même est donc juste à 15 % près sur toutes les façades et à 6 % près au sud ; l'écart
venait du sol enneigé. Ce n'est pas l'excès de 15 à 24 % vu à Würzburg : ici, avec la météo du site, rien ne
montre un excès. Non vérifié : l'orientation exacte des pyranomètres (prise plein nord, est, sud, ouest), les
masques lointains, et le fait qu'EnergyPlus applique bien ce ciel de Perez.

**3. Le coefficient de déperdition de la description tient : 107,9 W/K pour 107 mesurés.** Murs 37,9 ; fenêtres
28,2 ; toit 26,5 ; infiltration 7,0 ; plancher sur cave 3,5 ; ponts thermiques 3,0 ; porte 1,9. La cave est restée
à 18,4 °C en moyenne pendant la chauffe constante : le plancher et ses ponts ne comptent que pour 11 % de leur
valeur (144,7 W/K si la cave était au dehors). L'accord à 1 % est en partie fortuit : les hypothèses listées par le
script (caisson de volet roulant, ligne d'égout, ψ de pose des portes) pèsent quelques W/K, et la source donne
elle-même 111,7 W/K par une autre régression. Avec les U du classeur des parois au lieu de ceux du tableau 3 :
105,9 W/K.

**Incohérences trouvées dans la source**, à trancher avant le modèle EnergyPlus : U des murs est et ouest 0,24
(tableau 3) contre 0,22 (classeur des parois et calculs de ponts) ; plancher des combles 0,51 contre 0,41 ; toit
0,22 contre 0,18 dans un calcul de pont révisé ; volume d'air 337 m³ (§3.2.1) contre 364,15 m³ (tableau 12) ;
l'ordre des 2 infiltrations inversé au §3.2.1 (0,061 est bien 7 % du n50 de N2).

### La chauffe constante, calcul EnergyPlus (12/12/2026, `verification/maisons_jumelles_phases.py`)

Maison N2, « tout connu », besoin prédit, 2 zones, albédo mesuré, U du classeur. Verdict sur 207 heures (les 3
premiers jours écartés).

**Erreur de lecture corrigée le 12/12/2026 (ticket 28).** Le canal `n2_sockets_elP` a d'abord été pris pour la
puissance des brasseurs : 30 W, 8 kWh sur la phase. La liste des canaux de mesure le définit comme « la somme des
prises divisée par 10 (10 brasseurs pendant le coheating) » [S] : les brasseurs font 300 W, 83 kWh sur la phase. Le
premier calcul, fait avec 30 W, donnait 411,6 kWh, un rapport de 1,073, 0,96 au rez-de-chaussée et 1,22 aux
combles, et un coefficient de 84,0 W/K pour 84,6 mesurés (0,99) ; ces chiffres sont retirés. Le chauffage mesuré
par pièce, qui sert de comparaison, ne change pas. Le partage 7/10 au rez-de-chaussée et 3/10 aux combles est
sourcé : un brasseur par pièce (§5.2), 7 pièces en bas et 3 en haut, ce que montrent les photos du coheating.

| Grandeur | Calculé | Mesuré | Rapport | Verdict |
|---|---|---|---|---|
| Énergie de chauffage | 355,0 kWh | 383,8 kWh | 0,925 | tient (0,90 à 1,10) |
| dont rez-de-chaussée | 165,9 kWh | 215,2 kWh | 0,77 | |
| dont combles | 189,1 kWh | 168,6 kWh | 1,12 | |
| Coefficient de déperdition, régression horaire, chauffage + brasseurs, 3 premiers jours écartés, global | 83,7 W/K | 95,8 W/K | 0,875 | NE TIENT PAS (96 à 118 W/K ; 0,90 à 1,10) |
| idem, régression journalière | 92,8 W/K | 106,0 W/K | 0,875 | NE TIENT PAS |
| Coefficient par la régression de la source (07/12 18:00 au 17/12 14:00, chauffage + brasseurs, diffus, pas horaire) | 87,8 W/K | 104,6 W/K | 0,839 | NE TIENT PAS (96 à 118 W/K ; 0,90 à 1,10) |

La mesure sans les brasseurs dans la puissance donne 83,4 W/K (94,1 en journalier) : les 12 W/K d'écart sont les
300 W des brasseurs. Le critère d'origine, rejugé avec la définition documentée de la puissance, ne tient pas par
aucune des 2 formes : le calcul passé par la régression de la source donne 87,8 W/K (bande de 96 à 118), et 83,7
W/K par la forme du verdict.

**Le critère d'énergie tient, et le calcul manque maintenant de besoin.** Avec 270 W de plus dedans, le calcul
chauffe 57 kWh de moins ; le rapport passe de 1,073 à 0,925. Avec l'albédo de l'herbe (0,23), 0,940. Les masques
proches retireraient du soleil au calcul et relèveraient le rapport.

**D'où viennent les 107 W/K de la source (ticket 28, enquête du 12/12/2026).** Les graphiques du résumé d'essai sont vectoriels : leurs points ont été relevés (945 par maison au pas de 15 min, 9 journaliers) et comparés aux mesures publiées. La régression des points relevés redonne 106,76 W/K pour N2 et 102,99 pour O5 [D], contre 106,79 et 103,00 annoncés [S]. La source a pris : la fenêtre du 07/12/2018 18:00 au 17/12/2018 14:00, 3 premiers jours compris [D] ; pour puissance, la somme des 10 chauffages plus 336 W constants dans chaque maison [D], qui sont les 10 brasseurs ; pour « Solar », le rayonnement diffus horizontal et non le global [D, R² 0,994] ; pour écart de température, la moyenne des 10 sondes à 110 cm moins le dehors, à 0,18 K près [D] ; aucune correction de cave [D]. Le canal `sockets_elP` vaut 30 W parce qu'il est « la somme des prises divisée par 10 » [S : liste des canaux de mesure] : les brasseurs font 300 W par maison [S], soit 84 kWh sur les 279 h de la phase et non 8 kWh [D]. Avec les seules définitions documentées (chauffages + 10 × `sockets_elP`, diffus, fenêtre de la source, pas de 15 min), les mesures publiées donnent 104,1 W/K pour N2 et 100,4 pour O5 [D], soit 2,5 % sous la source ; avec les 336 W et les 0,18 K lus dans ses propres points, 106,7 et 103,0 [D, ajustement après coup]. Le chiffre de la source dépend de ses choix : sur la phase publiée, 3 premiers jours écartés comme le demande la spécification, global, brasseurs à 300 W, la même régression donne 95,6 W/K en horaire et 105,8 en journalier pour N2 (92,7 et 103,2 pour O5) [D]. Les 84 à 88 W/K trouvés d'abord ici venaient pour 14 W/K des brasseurs comptés 10 fois trop bas, pour 4 à 5 W/K de la fenêtre [D].

**Ce qui ne s'explique pas : le calcul perd environ 12 % de chaleur de moins que la maison.** Par la même
régression des 2 côtés, il donne 0,875 de la mesure (0,839 par la forme de la source). Son bilan sur la fenêtre du
verdict : murs 33,8 W/K, toit 25,0, baies 22,0, infiltration 7,0, plancher sur cave 4,3, porte 1,8, parois entre
niveaux 1,0, soit 94,9 W/K de pertes, contre 9,8 W/K de soleil transmis et 12,5 W/K de brasseurs. Le contrôle 3
(105,9 à 107,9 W/K) se faisait contre les 107 W/K de la source ; il dit que la description est cohérente avec la
source. L'ordre des causes de la partie 6 vient ensuite (voir les variantes) ; aucune n'apporte 12 %.

**Le partage : le rez-de-chaussée à 0,77, les combles à 1,12.** Il s'est aggravé en bas et réduit en haut : les
brasseurs pèsent 10 fois plus, 43 kWh posés au rez-de-chaussée et 18 aux combles. Si l'on prend les puissances
probables des brasseurs vus sur les photos (2 sur pied et 5 de table en bas, 2 sur pied et une colonne en haut, à
45, 20 et 35 W [H], soit 190 et 125 W) au lieu d'un partage par nombre : 0,80 et 1,08 (variante
`brasseurs_photos`). L'écart des combles ne s'explique donc pas par les brasseurs. Il resterait expliqué si tous
étaient aux combles, ce que les photos démentent.

**Variantes, dans l'ordre écrit en partie 6, sans toucher la base** (rapport d'énergie ; coefficient horaire du
calcul) : albédo 0,23 : 0,940 ; 84,5. Une zone : 0,918 ; 84,0. Cave 1 K plus froide [H] : 0,946 ; 85,3.
Infiltration du traceur (0,04 par heure) : 0,893 (ne tient pas) ; 81,3. Convecteur tout convectif : 0,913 ; 82,6.
Stratification : 0,923 (0,78 / 1,10). Brasseurs à 336 W constants [D : points de la source] : 0,905 (0,75 / 1,11) ;
la mesure passe à 97,3 W/K (106,3 par la forme de la source), le calcul reste à 83,7.

**Ce que l'étude de Rayflect sait dire de cette maison, relu le 12/12/2026** (le modèle reste construit en
Honeybee, avec les fonctions de Rayflect). Depuis les tickets 20 à 25, elle sait dire : le toit à 2 pans sur combles
chauffés et le châssis de toit ; une hauteur par niveau ; les baies une par une ; les parois couche par couche, par
orientation et par niveau ; les ponts liaison par liaison ; la cave à température horaire ; la consigne, les apports
et l'albédo horaires ; les volets par niveau ou par baie. Il lui manque encore : la porte opaque, les tableaux des
baies, la masse des cloisons par niveau, le plancher couplé entre 2 niveaux chauffés, le chauffage horaire par
niveau, et des masques donnés par leurs cotes (seuls les voisins de la BD TOPO, en France).

**Non vérifié** : la contradiction de la source sur le volet de la cuisine (§3.15.7 contre §3.6, le §3.15.7 est
suivi) ; la mise en température, faite sous ERA5 depuis le 01/11 ; la place des brasseurs sur la figure 36 de la
spécification (non extraite en texte ; les photos la remplacent) et leur puissance une à une.

### L'air entre les 2 niveaux en chauffe constante (12/12/2026, ticket 26 du dépôt public ; rejoué après la correction des brasseurs)

Aucun débit à travers la trappe n'est mesuré ni sourcé : une plage [H] est jouée, par un mélange croisé entre les 2
zones. À 50, 200 et 800 m³/h, le rapport passe de 0,771 à 0,773, 0,781 et 0,810 au rez-de-chaussée, de 1,122 à
1,119, 1,110 et 1,074 aux combles ; le total reste à 0,925. Les consignes imposées ne laissent que 0,16 K d'écart
entre les niveaux : même 800 m³/h ne déplacent que 7,7 kWh sur 20 d'excès aux combles. L'échange d'air n'explique
donc pas le partage ; l'explication d'abord écrite (la chaleur qui monte par la trappe) reste retirée. Avant la
correction : 0,957 à 0,996 en bas, 1,220 à 1,172 en haut.

**Un débit sourcé, ajouté le 12/12/2026 (variante `echange_cooper`).** L'échange par flottabilité à travers une
ouverture horizontale de Cooper (NISTIR 89-4052, 1989, équation 8, d'après Epstein 1988), repris par EnergyPlus
(Engineering Reference 25.2, § 13.1.3.3, équation 13.38, diamètre hydraulique) [S], pour la trappe de 1,39 × 0,57 m
et 40,5 cm d'épaisseur [S : spéc. § 3.4.2] et l'écart mesuré de 0,155 K, donne 8,4 m³/h dans chaque sens (14,4 avec
le diamètre d'un cercle de même aire) [D]. Joué : 0,771 / 1,121, le total à 0,925 (avant la correction des
brasseurs : 0,957 / 1,219). C'est un ordre de grandeur, qui ne compte ni les brasseurs en marche (ils poussent de
l'air sans écart de température) ni l'effet de la profondeur de la trappe ; il confirme que la trappe, à ces écarts
de température, ne déplace presque rien.

### La phase « occupants 1 » (12/12/2026, `verification/maisons_jumelles_phases.py --phase occupants_1`)

Maison N2, « tout connu ». Verdict sur 955 heures : les 3 premiers jours et l'accident signalé par la source (30
heures, du 23/01/2019 10:00 au 24/01/2019 15:00, bornes lues dans les mesures) sont écartés. Un second écart au
profil, que la source ne signale pas, est gardé dans le verdict : la fenêtre de la chambre des combles ouverte du
30/01/2019 16:00 à la fin de la phase (44 heures) ; les chiffres sans lui sont donnés entre parenthèses.

**Décision du propriétaire du dépôt, 12/12/2026 : la base des phases à occupants change, en connaissant le
résultat.** L'air soufflé entre à la température du dehors, plus la puissance électrique mesurée du ventilateur et
du préchauffage (la variante d'abord nommée `soufflage_electrique`). L'ancienne base, qui comptait tout le
réchauffement mesuré de l'air soufflé (6,2 K au rez-de-chaussée, 7,5 K aux combles au-dessus du dehors) comme une
chaleur venue d'ailleurs, devient la variante `soufflage_mesure`. Ce choix a été fait après avoir vu les 2
résultats : il ne vaut pas preuve pour cette phase, seulement pour les suivantes. Il suit la lecture stricte de la
partie 4 (« les débits mesurés, plus l'infiltration ») et ce que la mesure appuie : le ventilateur et le
préchauffage n'expliquent que 2,3 et 1,3 K du réchauffement, le reste est pris à la maison, dont les gaines
traversent la cuisine et l'escalier (§3.8).

**La base, rejouée le 12/12/2026 : les critères d'énergie tiennent, pas l'écart type horaire ni la température.**

| Façon | Grandeur | Calculé | Mesuré | Résultat | Verdict |
|---|---|---|---|---|---|
| Besoin prédit | énergie de chauffage | 2 224,8 kWh | 2 404,9 kWh | 0,925 (0,942) | tient |
| | dont rez-de-chaussée | 866,5 kWh | 1 198,0 kWh | 0,72 | |
| | dont combles | 1 358,3 kWh | 1 206,9 kWh | 1,13 | |
| | biais horaire | | | −7,5 % (−5,8 %) | tient |
| | écart type relatif horaire | | | 45,0 % (44,0 %) | ne tient pas |
| | coefficient de déperdition, même régression | 138,7 W/K | 152,2 W/K | 0,911 | tient |
| Température prédite | rez-de-chaussée, écart moyen et quadratique | | | +1,59 et 1,82 K | ne tient pas |
| | combles, écart moyen et quadratique | | | −1,18 et 1,64 K | ne tient pas |

L'ancienne base (`soufflage_mesure`), pour mémoire : énergie 0,785 (0,801), rez-de-chaussée 0,62, combles 0,95,
biais −21,5 %, écart type 49,8 %, coefficient 0,800 ; température prédite +2,68 et 2,88 K au rez-de-chaussée,
+0,86 et 1,47 K aux combles (écarts moyen et quadratique). Aucun critère d'énergie n'y tenait.

Les variantes de la partie 6, sur la nouvelle base (énergie ; biais ; coefficient) : albédo 0,23 : 0,950 ; −5,0 % ;
0,924. Une zone : 0,919 ; −8,1 % ; 0,906. Pièces chauffées seules : 0,928 ; −7,2 % ; 0,909. Cave 1 K plus froide :
0,941 ; −5,9 % ; 0,923. Infiltration du traceur : 0,903 ; −9,7 % ; 0,894 (ne tient pas). Convecteur tout
convectif : 0,914 ; −8,6 % ; 0,905. L'écart type horaire reste entre 44 et 49 % partout ; la stratification le
descend à 35,5 % (énergie 0,957), sans le faire tenir.

**Ce que la mesure dit de l'air soufflé, corrigé le 12/12/2026.** Le coefficient mesuré passe de 95,8 W/K en
chauffe constante (ventilation arrêtée, brasseurs comptés à 300 W) à 152,2 W/K, soit 56 W/K de plus, pour 68 W/K
que coûtent 200 m³/h d'air pris à la température du dehors (200 × 0,34). Écrit d'abord avec 84,6 W/K (brasseurs à
30 W), l'accord semblait exact ; il est de 82 %, et la régression n'est pas la même sur les 2 phases (apports et
ventilation dans la seconde).

**Ce qui reste inexpliqué dans les 2 lectures : le partage entre niveaux.** (Ajout du 13/12/2026 : la stratification
l'explique pour l'essentiel, voir « Les fluxmètres, la convection et la stratification ».) Le rez-de-chaussée est trop bas (0,72,
ou 0,62 avec l'ancienne base) et les combles trop hauts (1,13, ou 0,95), comme en chauffe constante (0,77 et 1,12
depuis la correction des brasseurs). L'échange d'air
entre niveaux ne l'explique pas (voir plus haut). Pistes non essayées : la stratification sans brasseurs (la
consigne suit la sonde à 110 cm, les 4 hauteurs sont mesurées), les pertes des gaines, l'air qui passe entre les
pièces, les aires de toit et de murs d'égout attribuées aux combles.

**Un piège corrigé avant le verdict** : EnergyPlus compte un débit volumique à la masse volumique de l'altitude
(1,110 kg/m³ à 680 m), la source à celle du niveau de la mer (1,204 [S §3.8]). Le débit est corrigé de 1,085 et la
masse d'air contrôlée : 252 382 kg calculés pour 252 350 mesurés.

**Non vérifié** : l'emplacement de la prise d'air et des sondes de soufflage ; le sens du canal de la porte de
cuisine (0 lu comme « fermée ») ; les heures de janvier 2019 hors mesures, prises dans ERA5.

### Le partage entre niveaux, diagnostic (12/12/2026)

Contrôles et variantes nommées, sans toucher la base. Rapport calculé / mesuré, rez-de-chaussée / combles. La
colonne de la chauffe constante est rejouée le 12/12/2026 avec les brasseurs à 300 W (avant : départ 0,96 / 1,22,
stratification 0,97 / 1,20, échange de 800 m³/h 1,00 / 1,17).

| Contrôle ou variante | Chauffe constante | Occupants 1, base (air soufflé au dehors) |
|---|---|---|
| Départ | 0,77 / 1,12 | 0,72 / 1,13 |
| Stratification : consigne sur la moyenne des 4 hauteurs mesurées | 0,78 / 1,10 | 0,75 / 1,16 |
| Échange d'air de 800 m³/h entre niveaux [H] | 0,81 / 1,07 | sans objet |
| Échange de Cooper, 8,4 m³/h [S, débit D] | 0,77 / 1,12 | sans objet |
| Brasseurs partagés par leurs puissances probables [H] | 0,80 / 1,08 | sans objet |
| `gaines_au_rdc` [H] : le réchauffement non électrique de l'air des combles pris au rez-de-chaussée | sans objet | 0,90 / 0,95 |

- **Aucune erreur d'aire ni d'attribution trouvée.** Les pertes du modèle par niveau valent celles de la
  description découpée à la main : 90,0 W/K pour 89,8 au rez-de-chaussée, 46,4 pour 46,3 aux combles. Le plafond
  entre niveaux laisse déjà monter la chaleur (44 kWh en occupants 1), l'escalier est compté aux combles comme
  dans la source, et le compter au rez-de-chaussée aggraverait l'écart.
- **La stratification** est mesurée : la moyenne sur la hauteur est 0,47 K au-dessus de la sonde à 110 cm dans
  les 2 niveaux en occupants 1 (0,15 et −0,18 K avec les brasseurs). Elle relève le total de 3 points sans
  corriger le partage.
- **Occupants 1 : les gaines sont la piste.** L'air des combles arrive 7,5 K au-dessus du dehors dont 1,3 K
  d'électricité ; ses gaines passent par l'escalier, qui part du rez-de-chaussée (§3.8). Si cette chaleur est
  prise au rez-de-chaussée, l'énergie tient (0,923), le biais tient (−7,7 %), le coefficient tient (0,91), et la
  température prédite tient ses 2 critères aux 2 niveaux (+0,66 et +0,34 K en moyenne ; 1,05 et 1,16 K en écart
  quadratique). C'est une hypothèse et non une correction : la source ne donne ni le tracé des gaines ni la place
  des caissons de ventilation. À demander aux auteurs.
- **Ce qui ne tient dans aucune lecture** : l'écart type relatif horaire (45 % pour 30 %), porté par le
  rez-de-chaussée (66 %). La dynamique heure par heure du rez-de-chaussée n'est pas comprise.
- **La chauffe constante reste inexpliquée** : sans ventilation, 20 kWh de trop aux combles et 49 de moins au
  rez-de-chaussée depuis la correction des brasseurs (37 de trop et 9 de moins avant), que ni la stratification,
  ni l'échange d'air, ni les aires, ni le partage des brasseurs n'expliquent.

### La phase « occupants 2 » (12/12/2026, `--phase occupants_2`)

La partie 3 l'annonçait « calculée et montrée, sans verdict », faute de mesure du débit de la fenêtre basculée.
Elle est jouée de la même façon qu'occupants 1 (base du 12/12/2026, masques, consignes par niveau mesurées), sans
recherche d'accident (les consignes par pièce et la fenêtre manœuvrée sont le profil de la phase), et les critères
de la partie 6 sont donnés tels qu'ils tombent, pour information. Verdict : 590 heures, du 04/02/2019 10:30 au
01/03/2019 00:00. Mesuré sur la phase : 1 268,7 kWh de chauffage et 464,5 kWh d'apports (la source : 1 269 et 464).

| Façon | Grandeur | Calculé | Mesuré | Résultat | Critère |
|---|---|---|---|---|---|
| Besoin prédit | énergie de chauffage | 882,6 kWh | 1 099,2 kWh | 0,803 | ne tient pas |
| | dont rez-de-chaussée | 201,4 kWh | 376,0 kWh | 0,54 | |
| | dont combles | 681,2 kWh | 723,2 kWh | 0,94 | |
| | biais horaire | | | −19,7 % | ne tient pas |
| | écart type relatif horaire | | | 63,1 % | ne tient pas |
| | coefficient de déperdition, même régression | 111,5 W/K | 143,4 W/K | 0,777 | ne tient pas |
| Température prédite | rez-de-chaussée, écart moyen et quadratique | | | +1,88 et 2,06 K | ne tient pas |
| | combles, écart moyen et quadratique | | | +0,81 et 1,68 K | le moyen tient, pas le quadratique |

Variantes (énergie ; rez-de-chaussée / combles ; température prédite rez-de-chaussée / combles) : albédo 0,23 :
0,865 ; 0,66 / 0,97 ; +1,30 / +0,35 K. Une zone : 0,819. Pièces chauffées seules : 0,808. Cave 1 K plus froide :
0,823. Infiltration du traceur : 0,778. Tout convectif : 0,799. Stratification : 0,833, combles 0,99 ; température
+1,77 / +0,30 K, les combles tiennent alors les 2 critères (1,23 K). `gaines_au_rdc` : 0,799, rez-de-chaussée 0,87,
combles 0,77 ; température +0,91 / +2,40 K. `soufflage_mesure` (ancienne base) : 0,637. Sans masques : 0,800.

**Lecture.** Rien ne tient. Il manque 216 kWh, dont 175 au rez-de-chaussée, et le coefficient calculé est 32 W/K
sous le mesuré. C'est le sens attendu de ce que le calcul ne compte pas : la fenêtre basculée de la chambre 1 (un
débit d'air froid que rien ne mesure ; la fenêtre est aux combles, mais la trappe est ouverte et l'air froid
descend, ce qui pourrait porter le manque au rez-de-chaussée, non vérifié) et la porte de la cuisine. Ce n'est donc pas une mesure du moteur. L'albédo pèse ici plus qu'ailleurs (de 0,803 à 0,865) : le sol
est enneigé toute la phase (contrôle 2) et l'albédo mesuré, 0,53, renvoie plus de soleil sur les façades.
Commande : `... --phase occupants_2 base albedo_023 une_zone pieces_chauffees cave_moins_1k infiltration_004
convectif soufflage_mesure gaines_au_rdc stratification sans_masques` (750 s, 2 calculs en parallèle).

### Les masques proches (12/12/2026, ticket 29 ; dans la base depuis ce jour, `sans_masques` en variante)

**Le plan se mesure.** `External Shading/ExternalShading_TwinHouses_Annex71.pdf` est un dessin vectoriel au 1:500
(0,1764 m par point) ; les hauteurs sont des annotations de texte, les contours des segments. Les 2 pavillons de
la taille des maisons y mesurent 58,0 × 58,0 points, soit 10,23 m (10,24 × 10,30 m décrits) [D]. Le fichier
SketchUp voisin est au format binaire de SketchUp 8 : on y lit seulement que les masques ont été saisis en
« Shading:Building:Detailed » par l'extension OpenStudio, pas leur géométrie sans SketchUp.

**Lequel est N2, et où est le nord** [D, pas de flèche du nord trouvée sur le plan] : O5 est à droite sur la vue
depuis l'ouest (§1.1), donc au sud de N2 ; les photos de O5 montrent l'appentis de son pignon est et la clôture au
sud, celles de N2 l'abri bas au nord-est et la tour au sud ; le bâtiment d'essai neuf, qui n'est que sur le plan de
l'expérience étendue, tombe plein ouest de N2, comme le dit §3.15.7 (« une nouvelle installation » qui ombre l'ouest
en hiver) ; les faîtages lus sur les pignons sont est-ouest, comme ceux des maisons. Le nord est donc le haut de la
page tournée, et N2 le pavillon du sud-est.

**Ce qui est posé** (`OBSTACLES` du script, en pavés, toits à 2 pans ou rampe, hauteurs du plan) : la tour au sud
(5,3 m, à 21 m), la rampe au sud (jusqu'à 3,0 m, à 13 m), l'abri au nord-est (2,3 m, à 3 à 6 m), O5 et son appentis
(4,0 m à l'égout, 6,7 m au faîtage, à 21 m au sud et 37 m à l'ouest), 3 pavillons à l'ouest et au nord-ouest (2,0 à
3,8 m, à 37 à 46 m), la halle de l'ouest (6,8 et 7,3 m, 5,5 m pour sa partie nord, à 55 à 62 m), et le bâtiment
d'essai neuf de 3,4 m à 47 m à l'ouest, dans l'expérience étendue seulement. Les obstacles à plus de 70 m (moins
de 2,7° au-dessus de l'horizon) ne sont pas posés.

**L'effet, calculé sans réglage** : soleil reçu par les murs extérieurs de N2 (moyenne pondérée par l'aire, kWh/m²),
contre les pyranomètres verticaux de la station, qui ne voient pas les mêmes obstacles.

| Phase, heures | Façade | Station | Sans masques | Avec masques |
|---|---|---|---|---|
| Chauffe, 207 h du jour | sud | 11,15 | 11,43 (1,025) | 11,22 (1,007) |
| | ouest | 5,22 | 4,92 (0,943) | 4,78 (0,916) |
| | nord | 3,18 | 3,16 (0,991) | 3,11 (0,976) |
| | est | 4,63 | 4,68 (1,011) | 4,68 (1,011) |
| Occupants 1, 985 h | sud | 65,21 | 68,61 (1,052) | 67,71 (1,038) |
| | ouest | 32,96 | 33,66 (1,021) | 32,54 (0,987) |
| | nord | 19,04 | 22,61 (1,188) | 22,31 (1,172) |
| | est | 28,52 | 32,35 (1,134) | 32,35 (1,134) |

Sur les verdicts : chauffe constante 355,0 kWh sans masques, 355,3 avec (rapport 0,925 puis 0,926) ; occupants 1,
2 224,8 puis 2 227,5 kWh (0,925 puis 0,926), températures prédites changées de 0,01 K. Les masques retirent 1 à 3 %
du soleil des façades sud et ouest en hiver ; c'est trop peu pour peser sur les écarts. Les tableaux de la
chauffe constante et d'occupants 1 plus haut ont été calculés avant les masques ; ils ne changent qu'au millième
sur les rapports et au centième de kelvin, et ne sont pas réécrits.

**Incertitude** [D] : ±0,5 m sur les positions relevées (2,8 points), ±5° sur l'orientation déduite, ±0,5 % sur
l'échelle. Sur la tour du sud à 21 m, ±5° déplacent l'obstacle de ±1,8 m de côté et changent sa hauteur angulaire
de moins de 0,2° ; ils ne changent pas l'ordre de grandeur d'un effet qui vaut en tout 0,1 % de l'énergie. Le
calcul n'a pas été rejoué tourné de ±5°. L'écart qui reste entre le calcul et la station sur les façades nord et est
en occupants 1 (+17 et +13 %) ne vient pas des masques, qui n'y touchent presque pas ; il est dans la fourchette du
contrôle 2 avec l'albédo mesuré (0,90 à 1,15), un peu au-dessus. Le calcul EnergyPlus et la transposition du
contrôle 2 n'ont pas été comparés heure par heure.

### L'expérience étendue : le plan, écrit le 12/12/2026 AVANT tout calcul de cette phase

**Ce que dit la source.** L'expérience étendue suit l'expérience principale (§4, tableau 17 ; figure 35) :
défauts provoqués des systèmes jusqu'au 16/03/2019 13:30, remise en condition jusqu'au 22/03 10:30, occupants 3
avec humidité dans O5 seule jusqu'au 25/04 10:30, impulsions de chauffage PRBS de 700 W jusqu'au 26/05 22:20, puis
**évolution libre de 20 jours jusqu'au 18/06/2019 7:00** et un essai au gaz traceur dans O5 seule [S]. En évolution
libre (§4.8) : aucun chauffage, occupants synthétiques, « des apports dominés par le soleil en conditions d'été »
[S]. Le tableau 17 donne pour cette phase : ventilation en marche, trappe des combles ouverte, fenêtre de la
chambre 1 fermée, portes des chambres fermées, porte de la cuisine fermée de 0:00 à 6:00, volets roulants « sans
changement » (ceux de l'ouest du rez-de-chaussée baissés, §3.15.7) [S]. L'humidité ne concerne que O5 [S]. Le
débit soufflé du séjour de N2 baisse vers la fin (ventilateur défaillant, laissé en l'état, §6.3) : il est dans les
mesures [S].

**Ce que les fichiers en disent** (`mesures_etendues/04_Data_Extended_Experiment/`, lus le 12/12/2026) [D] : N2
horaire du 17/03/2019 19:00 au 18/06/2019 17:00, mêmes canaux que l'expérience principale (températures à 110 cm,
chauffage et apports injectés par pièce, débits et températures soufflés, électricité des ventilateurs, consignes,
fenêtre de la chambre 1, porte de la cuisine, trappe des combles, cave, rayonnement réfléchi par le sol), plus
l'humidité des pièces ; les sondes sur la hauteur (« full2 ») ; la météo de la station sur la même période, avec les
4 pyranomètres verticaux. Chauffage nul du 27/05 au 18/06 (0,1 kWh le 02/06), apports injectés de 8 à 23 kWh par
jour, trappe ouverte, fenêtre de la chambre 1 fermée, débit du séjour de 100 à 82 m³/h. Le traceur (gaz de la
ventilation, `TracerGas`) et la fin de l'essai (`TracerEnd`) ne servent pas ici.

**Ce qu'on compare.** La température prédite de N2, niveau par niveau (rez-de-chaussée et combles, moyennes
pondérées des pièces à 110 cm, comme en partie 6), heure par heure, du 29/05/2019 23:00 (3 jours écartés après le
début, comme partout) au 18/06/2019 7:00. Le calcul part du 01/04/2019 ; jusqu'au début de la phase, la température
mesurée sert de consigne de chauffage pour mettre la maison dans son état [H]. Pendant la phase : apports injectés
mesurés, ventilation mesurée (air du dehors plus l'électricité des ventilateurs, la base décidée le 12/12/2026),
cave mesurée, albédo mesuré, volets de l'ouest du rez-de-chaussée baissés, masques proches avec le bâtiment d'essai
neuf (plan de l'expérience étendue).

**Les critères.** Ceux de la température prédite de la partie 6 : écart moyen à ±1 K et écart quadratique à 1,5 K
au plus, pour chaque niveau. Proposés le 12/12/2026, avant le calcul, pour l'été [H] : la température maximale de la
phase de chaque niveau à ±1 K de la mesurée ; les heures au-dessus de 26 °C et de 27 °C à 20 % près des heures
mesurées, ou à 10 h près quand la mesure en compte moins de 50. Les seuils sont pris là où la mesure passe (les
pièces montent à 27 à 30 °C en fin mai, d'après la lecture des fichiers ci-dessus) ; ce sont des seuils de
comparaison, pas de confort. Aucun réglage après le calcul.

**Ce qui est décrit et ce qui manque.** Décrit : tout ce que les phases d'hiver demandaient, dans les mêmes
canaux. Manque, et le calcul se fait sans : les portes intérieures dans le rez-de-chaussée (le modèle n'a qu'une zone
par niveau) ; la place des occupants synthétiques dans les pièces (les apports sont donnés par niveau) ; l'état des
volets de l'expérience étendue au-delà de « sans changement » (lu comme dans l'expérience principale) ; aucune
mesure du soleil sur les façades de N2 elle-même (les pyranomètres sont ceux de la station).

### L'évolution libre, calculée le 12/12/2026 après le plan ci-dessus, sans réglage

`--phase evolution_libre`, 464 heures de verdict, du 29/05/2019 23:00 au 18/06/2019 7:00. Chauffage mesuré sur la
phase 0,1 kWh, apports injectés 354,7 kWh, masse d'air ventilée 122 492 kg calculés pour 122 477 mesurés.

| Variante | Niveau | Écart moyen | Écart quadratique | Maximum calculé / mesuré | Heures > 26 °C calc. / mes. | Heures > 27 °C calc. / mes. |
|---|---|---|---|---|---|---|
| base | rez-de-chaussée | +0,90 K, tient | 0,98 K, tient | 28,5 / 27,6, tient | 311 / 173, ne tient pas | 170 / 22, ne tient pas |
| | combles | −0,77 K, tient | 0,95 K, tient | 29,1 / 28,8, tient | 136 / 210, ne tient pas | 77 / 90, tient |
| sans masques | rez-de-chaussée | +0,94 K | 1,02 K | 28,6 / 27,6 | 318 / 173 | 181 / 22 |
| | combles | −0,76 K | 0,94 K | 29,1 / 28,8 | 137 / 210 | 77 / 90 |
| albédo 0,23 | rez-de-chaussée / combles | +0,90 / −0,77 K | 0,99 / 0,95 K | | | |
| une zone | rez-de-chaussée / combles | +0,95 / −0,73 K | 1,04 / 0,91 K | | | |
| convecteur tout convectif | rez-de-chaussée / combles | +0,88 / −0,79 K | 0,96 / 0,96 K | | | |
| stratification (référence sur la hauteur) | rez-de-chaussée / combles | +0,76 / −0,83 K | 0,85 / 0,99 K | 28,6 / 27,7 ; 29,1 / 29,1 | 318 / 218 | 180 / 39 |
| `soufflage_mesure` (ancienne base) | rez-de-chaussée / combles | +1,08 (ne tient pas) / −0,33 K | 1,17 / 0,54 K | 28,6 / 27,6 ; 29,2 / 28,8 | 346 / 173 ; 177 / 210 | 202 / 22 ; 86 / 90 |

**Les critères de la partie 6 tiennent aux 2 niveaux, la température maximale aussi ; les heures chaudes ne
tiennent pas.** Le même partage qu'en hiver revient, sans chauffage cette fois : le rez-de-chaussée est trop chaud
de 0,9 K, les combles trop froids de 0,8 K. Le rez-de-chaussée calculé passe 170 heures au-dessus de 27 °C quand la
mesure en compte 22 : un écart moyen de 0,9 K, sur une maison qui oscille autour de 26 à 27 °C, suffit à changer
le compte des heures par 8. Ce critère est donc dur pour un écart moyen qui tient ; il est gardé tel qu'il a été
écrit avant le calcul.

**La trappe est ouverte dans cette phase** (tableau 17, et le canal de la trappe) : l'échange d'air entre niveaux,
joué en variante de diagnostic, va dans le bon sens. Débit de Cooper (8,4 m³/h) : +0,87 / −0,74 K, presque rien ;
200 m³/h [H] : +0,58 / −0,35 K ; 800 m³/h [H] : +0,37 / −0,06 K, les combles tiennent alors tous les critères d'été,
le rez-de-chaussée garde 100 heures au-dessus de 27 °C pour 22. Ces débits ne sont pas mesurés et ne sont pas pris
en base : ils disent seulement qu'un échange par la trappe et l'escalier de quelques centaines de m³/h, que le
calcul de Cooper ne donne pas (il ne compte qu'une ouverture horizontale sans brasseur ni escalier), expliquerait la
plus grande part de l'écart d'été, et peut-être une part de celui d'hiver. À mesurer ou à demander aux auteurs
(gaz traceur entre niveaux).

Bilan du rez-de-chaussée sur le verdict (kWh, + = gain) : soleil transmis +177,8, apports injectés +249,4,
soufflage électrique +27,6 ; murs −108,1, plancher sur cave −136,3, ventilation −134,2, plafond vers les combles
−20,2. Commande : `python verification/maisons_jumelles_phases.py <données> <sortie> --phase evolution_libre base
albedo_023 une_zone sans_masques soufflage_mesure stratification convectif` (240 s) ; les échanges :
`... --phase evolution_libre echange_cooper echange_200 echange_800` (130 s).

**Non vérifié** : les volets de l'expérience étendue (lus « sans changement » : ouest du rez-de-chaussée baissés) ;
les portes intérieures ; la place réelle du bâtiment d'essai neuf (un seul plan, sans cote) ; la mise en
température par la consigne mesurée avant la phase (sans refroidissement, la maison calculée peut entrer plus chaude
que la mesurée).

### Les fluxmètres, la convection et la stratification (enquête du 13/12/2026, sans toucher la base)

**Ce qui était inexpliqué** : en chauffe constante le calcul perd 12 % de moins que la maison (0,875), et dans les 4
phases il échange trop peu de chaleur entre le rez-de-chaussée et les combles. Cette enquête est faite en
connaissant tous les résultats de la partie 7. Elle n'ajoute que des variantes nommées ; aucune n'entre dans la
base, et les tableaux plus haut ne changent pas. Rien n'a été réglé pour approcher la mesure : chaque valeur vient
d'une mesure de la source autre que le chauffage, ou d'une référence, et ce qui reste une hypothèse est marqué [H].

**Vérifié d'abord.** Le plancher entre les 2 niveaux du modèle n'est pas adiabatique : `rdc_plafond` et
`co_plancher` sont liés (ticket 30), avec les couches du classeur (feuille « ceiling »), 0,449 W/m².K de surface à
surface, 43,4 W/K avec les 2 résistances superficielles [D]. Les ponts thermiques posés sont ceux des tableaux 6 à
11 (0,9 W/K au rez-de-chaussée, 0,9 aux combles, 10,9 vers la cave). La sonde de la cave est « à 10 cm sous le
plafond de la cave » [S : liste des canaux].

**Des mesures de la source non exploitées jusqu'ici** (classeur « full2 » de N2, liste des canaux) : 5 fluxmètres
sur la face intérieure des parois (2 sur le mur ouest du séjour, 1 sous le pan sud du toit de la chambre 1, 1 au
plafond du séjour, 1 au plafond de la cave sous le séjour), les températures de surface du mur ouest et une sonde
dans son épaisseur, la température de globe et la température rayonnante de chaque pièce, 3 anémomètres dans la
porte entre séjour et couloir. Flux moyens sur les heures du verdict, en W/m² sortant de la pièce, contre la même
face du modèle de base (besoin prédit ; l'été en température prédite) :

| Paroi | Chauffe constante | Occupants 1 | Occupants 2 | Évolution libre |
|---|---|---|---|---|
| Mur ouest du séjour, mesuré (2 fluxmètres) / modèle | 6,31 / 4,88 | 6,25 / 4,83 | 6,45 / 4,82 | 2,76 / 2,05 |
| Toit sud, mesuré entre chevrons / modèle (chevrons compris) | 4,02 / 4,79 | 4,34 / 4,28 | 3,77 / 3,27 | 1,18 / 0,53 |
| Plafond du séjour vers la chambre 1, mesuré / modèle | 1,08 / 0,42 | 1,90 / 0,45 | 2,81 / 0,88 | 0,64 / 0,41 |
| Plancher du séjour vers la cave, mesuré / modèle (ponts compris) | −0,07 / 0,98 | 0,45 / 0,80 | 0,68 / 0,82 | 1,60 / 2,78 |

Précision annoncée des fluxmètres : 5 %, 0,38 W/m² [S : liste des canaux].

- **Le toit est juste.** Entre chevrons le classeur donne 0,18 W/m².K pour 0,216 chevrons compris, soit 0,83 [D] ;
  le fluxmètre lit 0,84 du modèle en chauffe constante. Le fluxmètre est donc juste à quelques pour cent près là où
  on peut le contrôler. Sans brasseurs il lit plus (1,01 en occupants 1) : l'air sous le toit est plus chaud que la
  sonde à 110 cm (22,3 °C sous le plafond pour 20,0 à 110 cm).
- **Le mur ouest perd 1,29 fois ce que le modèle calcule, dans les 4 phases** (1,29 ; 1,29 ; 1,34 ; 1,35). De
  surface à surface, sa résistance mesurée est 3,60 m².K/W en chauffe constante et 3,34 en occupants 1, pour 4,41
  au classeur [D]. La sonde dans le mur partage l'écart de température comme le classeur (0,47 de l'écart côté
  brique, mesuré et calculé) : ou bien tout le mur conduit 1,28 fois plus (brique humide, chevilles et joints de
  l'isolant, que le classeur ne compte pas), ou bien les 2 fluxmètres lisent trop fort ; le contrôle sur le toit
  plaide pour la première lecture, sans la prouver. Un seul mur est mesuré, en 2 points près d'une baie.
- **Le plancher entre niveaux laisse monter 2 à 4 fois plus de chaleur que le modèle.** Le modèle ne voit que
  l'écart entre les 2 sondes à 110 cm (0,10 K en chauffe constante, 0,60 K en occupants 1). La dalle voit l'air sous
  le plafond du rez-de-chaussée et l'air au sol des combles : 0,77 K d'écart en chauffe constante, 4,11 K en
  occupants 1, 2,90 K en occupants 2, 0,91 K en évolution libre (moyennes des pièces pondérées par leur volume)
  [S : sondes à 10 cm et 10 cm sous le plafond]. En occupants 1, 0,41 W/m².K fois l'écart local (4,76 K entre le
  haut du séjour et le sol de la chambre 1) donne 1,95 W/m² pour 1,90 mesurés : la composition du classeur est
  confirmée, c'est la stratification que le modèle à 2 zones mélangées ne voit pas. Dans les autres phases le
  fluxmètre lit 2 fois ce produit (1,08 pour 0,50 ; 2,81 pour 1,44 ; 0,64 pour 0,28) : non expliqué.
- **La cave n'est pas la cause.** Le modèle perd plutôt plus vers la cave que le fluxmètre ne le mesure.
- **Les parois réelles sont plus chaudes que celles du modèle, à air égal.** Mesuré à 110 cm en chauffe constante,
  la température rayonnante dépasse l'air de 0,56 K au rez-de-chaussée et de 0,19 K aux combles (globe : 0,32 et
  0,10 K). Dans le modèle elle est 1,16 et 1,49 K SOUS l'air : l'algorithme de convection intérieure par défaut
  d'EnergyPlus (TARP, convection naturelle) rend 1,2 à 1,7 W/m².K sur ces parois, quand les U de la source sont
  définis avec 2,5 (Rsi 0,13, NF EN ISO 6946) et que 10 brasseurs tournent. La face intérieure du mur ouest est à
  20,27 °C mesurée pour 19,68 calculée. Les baies du modèle perdent 0,93 W/m².K en chauffe constante pour 1,2
  déclarés. Les 2 grandeurs ne sont pas tout à fait les mêmes (la sonde voit aussi le convecteur) [H].

**Les variantes ajoutées** (`maisons_jumelles_phases.py`, composables par « + ») :

| Variante | Ce qu'elle joue | Source |
|---|---|---|
| `plafond_stratifie` | le plancher entre niveaux voit l'air mesuré à 10 cm sous le plafond du bas et à 10 cm du sol du haut : 43,4 W/K fois l'écart, retiré au rez-de-chaussée et donné aux combles | [S] sondes ; [D] U × A du modèle |
| `parois_stratifiees` | de même pour toutes les parois : plancher sur cave (air à 10 cm du sol), murs et baies (moyenne sur la hauteur), toit (sondes à 110, 170 cm et sous plafond [H]) | [S] sondes ; [D] |
| `tirage_thermique` | toute l'infiltration (0,061 par heure) entre au rez-de-chaussée, monte et sort par les combles | [S] ASHRAE Fundamentals 2021, ch. 16 ; n50 du rez-de-chaussée seul 1,19 pour 0,87 (spéc. tableau 1) ; cas limite [H] |
| `convection_simple` | coefficients intérieurs constants d'EnergyPlus (3,076 W/m².K sur une paroi verticale) au lieu de TARP | [S] Engineering Reference 25.2 |
| `convection_brassee` | 4,56 W/m².K sur toutes les faces intérieures : 4 + 4 v, v = 0,14 m/s mesurés dans la porte | [S] NF EN ISO 6946 (formule d'une face extérieure), anémomètres ; emploi dedans [H] |
| `murs_fluxmetres` | chaque couche des murs extérieurs conduit 1,28 fois plus | [D] 2 fluxmètres et 2 températures de surface ; étendu à tous les murs [H] |
| `volet_cuisine_ouvert` | le volet de la cuisine levé (§3.6 et tableau 17, contre le §3.15.7 que suit la base) | [S] |

**La chauffe constante** (énergie ; rez-de-chaussée / combles ; coefficient horaire calculé pour 95,8 W/K mesurés, et
rapport ; coefficient journalier pour 106,0 ; forme de la source pour 104,6) :

| Variante | Énergie | Rdc / combles | Horaire | Journalier | Forme de la source |
|---|---|---|---|---|---|
| base | 0,926 | 0,772 / 1,122 | 83,8 (0,875) | 92,7 | 87,9 |
| `volet_cuisine_ouvert` | 0,928 | 0,776 / 1,122 | 84,0 (0,877) | 93,2 | 88,2 |
| `plafond_stratifie` | 0,926 | 0,802 / 1,085 | 83,8 (0,875) | 92,8 | 87,9 |
| `parois_stratifiees` | 0,926 | 0,807 / 1,077 | 83,7 (0,875) | 92,7 | 87,9 |
| `tirage_thermique` | 0,927 | 0,844 / 1,033 | 83,9 (0,876) | 92,9 | 88,0 |
| `tirage_thermique+parois_stratifiees` | 0,927 | 0,878 / 0,989 | 83,9 (0,876) | 92,8 | 88,0 |
| `convection_simple` | 0,969 | 0,816 / 1,164 | 87,0 (0,908) | 98,7 | 92,7 |
| `convection_brassee` | 0,987 | 0,828 / 1,190 | 89,3 (0,932) | 101,5 | 95,6 |
| `murs_fluxmetres` | 1,040 | 0,907 / 1,211 | 92,5 (0,966) | 101,2 | 96,5 |
| tirage + parois + `convection_simple` | 0,969 | 0,917 / 1,034 | 86,9 (0,908) | 99,1 | 92,9 |
| tirage + parois + `convection_brassee` | 0,986 | 0,928 / 1,061 | 89,2 (0,932) | 101,9 | 95,7 |
| tirage + parois + `murs_fluxmetres` | 1,042 | 1,014 / 1,077 | 92,6 (0,967) | 101,2 | 96,6 |
| tirage + parois + brassée + murs | 1,112 (ne tient pas) | 1,076 / 1,157 | 98,7 (1,031) | 111,7 | 105,2 |

**Les autres phases.** Occupants 1 et 2 : énergie ; rez-de-chaussée / combles ; biais ; écart type horaire ; rapport
des coefficients ; température prédite du rez-de-chaussée puis des combles (écart moyen / quadratique, K).
`convection_brassee` n'y est pas jouée (pas de brasseurs) ; `tirage_thermique` est sans objet en occupants 1 (trappe
fermée), donné pour mémoire.

| Occupants 1 | Énergie | Rdc / combles | Biais | Écart type | Coefficient | T rdc | T combles |
|---|---|---|---|---|---|---|---|
| base | 0,926 | 0,725 / 1,126 | −7,4 % | 45,0 % | 0,912 | +1,58 / 1,81 | −1,19 / 1,64 |
| `plafond_stratifie` | 0,924 | 0,849 / 0,999 | −7,6 % | 45,6 % | 0,909 | +0,88 / 1,18 | −0,09 / 1,13 |
| `parois_stratifiees` | 0,939 | 0,846 / 1,032 | −6,1 % | 44,8 % | 0,921 | +0,84 / 1,15 | −0,44 / 1,16 |
| `convection_simple` | 0,916 | 0,728 / 1,104 | −8,4 % | 30,8 % | 0,882 | +1,38 / 1,47 | −1,29 / 1,66 |
| `murs_fluxmetres` | 1,004 | 0,828 / 1,179 | +0,4 % | 43,6 % | 0,970 | +0,67 / 1,03 | −1,94 / 2,24 |
| `volet_cuisine_ouvert` | 0,925 | 0,724 / 1,126 | −7,5 % | 45,0 % | 0,912 | +1,58 / 1,81 | −1,19 / 1,64 |
| `tirage_thermique` | 0,924 | 0,778 / 1,070 | −7,6 % | 45,3 % | 0,910 | +1,28 / 1,54 | −0,62 / 1,27 |
| parois + `convection_simple` | 0,931 | 0,843 / 1,019 | −6,9 % | 30,1 % | 0,892 | +0,70 / 0,81 | −0,58 / 1,13 |
| parois + `murs_fluxmetres` | 1,019 | 0,951 / 1,087 | +1,9 % | 43,5 % | 0,981 | −0,07 / 0,73 | −1,22 / 1,61 |

| Occupants 2 (sans verdict) | Énergie | Rdc / combles | Biais | Écart type | Coefficient | T rdc | T combles |
|---|---|---|---|---|---|---|---|
| base | 0,803 | 0,536 / 0,942 | −19,7 % | 63,1 % | 0,777 | +1,88 / 2,06 | +0,81 / 1,68 |
| `plafond_stratifie` | 0,800 | 0,715 / 0,844 | −20,0 % | 63,6 % | 0,773 | +1,34 / 1,57 | +1,69 / 2,25 |
| `parois_stratifiees` | 0,821 | 0,703 / 0,882 | −17,9 % | 62,1 % | 0,789 | +1,31 / 1,54 | +1,28 / 1,93 |
| `tirage_thermique` | 0,801 | 0,625 / 0,892 | −19,9 % | 63,3 % | 0,775 | +1,59 / 1,80 | +1,29 / 1,94 |
| `convection_simple` | 0,804 | 0,540 / 0,941 | −19,6 % | 56,5 % | 0,779 | +1,90 / 1,98 | +0,76 / 1,43 |
| `murs_fluxmetres` | 0,897 | 0,712 / 0,994 | −10,3 % | 61,2 % | 0,830 | +1,04 / 1,34 | +0,07 / 1,46 |
| tirage + parois | 0,820 | 0,796 / 0,832 | −18,0 % | 62,2 % | 0,788 | +1,02 / 1,30 | +1,73 / 2,24 |
| tirage + parois + `convection_simple` | 0,816 | 0,768 / 0,841 | −18,4 % | 56,1 % | 0,774 | +1,10 / 1,21 | +1,61 / 2,01 |
| tirage + parois + `murs_fluxmetres` | 0,917 | 0,979 / 0,885 | −8,3 % | 60,4 % | 0,843 | +0,20 / 0,81 | +0,94 / 1,69 |

| Évolution libre | T rdc | Max rdc | > 26 °C rdc | > 27 °C rdc | T combles | Max combles | > 26 °C combles | > 27 °C combles |
|---|---|---|---|---|---|---|---|---|
| mesuré | | 27,6 | 173 | 22 | | 28,8 | 210 | 90 |
| base | +0,90 / 0,98 | 28,5 | 311 | 170 | −0,77 / 0,95 | 29,1 | 136 | 77 |
| `plafond_stratifie` | +0,65 / 0,76 | 28,3 | 277 | 124 | −0,45 / 0,70 | 29,4 | 167 | 92 |
| `parois_stratifiees` | +0,65 / 0,76 | 28,3 | 278 | 124 | −0,51 / 0,73 | 29,2 | 157 | 85 |
| `tirage_thermique` | +0,76 / 0,86 | 28,4 | 289 | 144 | −0,54 / 0,74 | 29,2 | 155 | 83 |
| `convection_simple` | +0,79 / 0,85 | 27,8 | 321 | 105 | −0,58 / 0,76 | 29,1 | 152 | 72 |
| `murs_fluxmetres` | +0,49 / 0,62 | 28,1 | 251 | 97 | −1,10 / 1,23 | 28,8 | 112 | 56 |
| tirage + parois | +0,52 / 0,66 | 28,2 | 256 | 111 | −0,28 / 0,57 | 29,3 | 183 | 97 |
| tirage + parois + `convection_simple` | +0,42 / 0,50 | 27,5 | 257 | 48 | −0,16 / 0,47 | 29,3 | 193 | 94 |
| tirage + parois + `murs_fluxmetres` | +0,13 / 0,41 | 27,8 | 205 | 52 | −0,63 / 0,79 | 29,0 | 148 | 75 |

**Lecture.**

- **Le partage entre niveaux a 2 causes, toutes 2 hors d'un modèle à 2 zones mélangées.** La stratification : la
  dalle non isolée entre les niveaux voit jusqu'à 4 K d'écart quand les sondes à 110 cm n'en voient que 0,6. Avec
  elle seule, occupants 1 passe de 0,725 / 1,126 à 0,846 / 1,032 et la température prédite tient ses 2 critères aux 2
  niveaux (+0,84 et −0,44 K ; 1,15 et 1,16 K), sans l'hypothèse des gaines du 12/12. Le tirage thermique, trappe
  ouverte : en chauffe constante, les 2 ensemble donnent 0,878 / 0,989 pour 0,772 / 1,122. En évolution libre ils
  réduisent l'écart de 0,90 / −0,77 K à 0,52 / −0,28 K ; les heures chaudes du rez-de-chaussée ne tiennent toujours
  pas (256 pour 173). Dans la température prédite, ces variantes reçoivent le gradient vertical mesuré : c'est un
  diagnostic de la structure du modèle, pas une prédiction.
- **Le coefficient de déperdition n'a pas de cause unique établie.** 2 pistes le relèvent, chacune appuyée par une
  mesure indépendante du chauffage : la convection intérieure (87,0 W/K avec les coefficients constants, 89,3 avec
  les brasseurs, rapport 0,908 et 0,932, le critère ajouté tient) et les murs (92,5 W/K, 0,966). Les 2 ensemble
  dépassent l'énergie (1,112). Aucune ne se prouve seule : la vitesse d'air le long des parois n'est pas mesurée,
  et 2 fluxmètres sur un mur ne disent pas les 5 autres. Le critère d'origine (96 à 118 W/K par la forme du
  verdict) ne tient qu'avec les 2 ensemble (98,7).
- **L'écart type horaire d'occupants 1 tombe de 45,0 % à 30,8 % avec `convection_simple`** (30,1 % avec la
  stratification, pour un seuil de 30 %) : la dynamique heure par heure du rez-de-chaussée, « non comprise » le
  12/12, tient surtout au couplage trop faible entre l'air et les parois sous TARP. L'énergie baisse en même temps
  (0,916) : l'air chauffé par à-coups cède plus vite sa chaleur aux murs.
- **Occupants 2 reste sans explication complète** (0,82 à 0,92) : la fenêtre basculée n'est toujours pas comptée.
- **Sans effet** : le volet de la cuisine (0,2 %).

**Ce qui n'entre pas dans la base, et pourquoi.** Chaque variante contient une hypothèse [H] : le cas limite du
tirage, la formule d'une face extérieure employée dedans, un mur étendu à tous, le gradient mesuré donné au
calcul. La décision appartient au propriétaire du dépôt, comme celle du 12/12 sur l'air soufflé. Décidé le 13/12/2026, en
connaissant le résultat : `parois_stratifiees` reste une variante, comme les autres. Elle reçoit le gradient
vertical mesuré : c'est un diagnostic de la structure du modèle, pas une prédiction.

**Pour le moteur (rien n'est changé dans `src`).** 2 limites, pas des erreurs : une zone par niveau ne voit pas la
stratification, qui pèse dès qu'une dalle non isolée sépare 2 niveaux chauffés par convecteurs ; l'algorithme TARP
rend des coefficients intérieurs 2 fois plus faibles que ceux qui définissent les U déclarés, ce qui baisse le
besoin de 4,6 % en chauffe constante à consigne d'air égale (0,926 pour 0,969) et amortit trop peu la puissance
horaire.

**Non vérifié, non rejoué** : la place exacte des fluxmètres et de la sonde dans le mur (lue dans le nom des
canaux) ; pourquoi le fluxmètre du plafond lit 2 fois le produit U × écart local hors d'occupants 1 ; la
comparaison pièce par pièce (le modèle n'a qu'une zone par niveau) ; les fluxmètres de O5 ; les variantes du 12/12
(`gaines_au_rdc`, `stratification`, `echange_*`) composées avec celles-ci ; le calcul d'occupants 1 sans la fenêtre
du 30/01. Commandes : `... [--phase P] parois_stratifiees plafond_stratifie tirage_thermique convection_simple
murs_fluxmetres tirage_thermique+parois_stratifiees` ; chauffe constante 192 s pour 14 variantes, les autres
phases environ 30 minutes chacune pour 9 variantes, 3 phases en parallèle.

## Ce qui manque avant le premier calcul

- **Les valeurs que le script liste « à demander »** : caisson de volet roulant, allège du séjour, ψ de pose des
  portes et du châssis de toit, ligne d'enveloppe à l'égout.
- **Le DOI à citer**, voir la partie 1.
- **À demander aux auteurs (ajout du 12/12/2026)** : le débit d'air entre les niveaux trappe ouverte (chauffe
  constante, occupants 2, évolution libre) ; le débit de la fenêtre basculée d'occupants 2 ; la flèche du nord et
  les coordonnées des obstacles du plan des masques (le nord et N2 sont déduits) ; le tracé des gaines de
  ventilation ; la place des fluxmètres et de la sonde dans le mur ouest, et l'étalonnage des fluxmètres en place
  (ajout du 13/12/2026).
- **Le seuil horaire de la Guideline 14**, à relire dans le texte avant de figer la partie 6.
- **L'année de construction**, pour le niveau « par défaut ».
- **Où range-t-on le tableau des écarts publié** : il dérive de données en partage à l'identique. Des chiffres
  agrégés cités avec leur source ne reprennent pas les données, mais la question est à trancher par le propriétaire
  du dépôt avant publication.

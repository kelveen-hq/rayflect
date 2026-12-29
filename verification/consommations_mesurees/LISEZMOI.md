# Calculé contre mesuré : des bâtiments réels et leur compteur de gaz

Rayflect est vérifié contre des cas de norme (ANSI/ASHRAE 140, dalle) et contre 2 bancs de mesure de composants
(mur Trombe, mur végétalisé). Ce banc le confronte pour la première fois à des CONSOMMATIONS RÉELLES de bâtiments
entiers : des immeubles de Gironde dont le gaz relevé est public, décrits à Rayflect par leurs seuls chiffres
publics, calculés sur l'année réelle du relevé.

- Les bâtiments et leurs compteurs : `banc.json`, extrait par `verification/consommations_mesurees_extraire.py` de
  la Base de données nationale des bâtiments (BDNB).
- Le calcul et le tableau des écarts : `verification/consommations_mesurees.py`.
- L'essai rapide, sans EnergyPlus : `tests/test_consommations_mesurees.py`.

**Rejoué en entier le 24/12/2026, partie 11**, avec les réglages par défaut (à jour de la 0.7.1). Tel que Rayflect se lance
aujourd'hui (ponts thermiques comptés), la médiane du rapport calculé / mesuré est 0,53 en Gironde et 0,90 en
Loire-Atlantique ; 27 % et 30 % des bâtiments tiennent le critère, pour 50 % visés : **le banc ne tient toujours pas**.
Les parties 6 à 10 gardent les chiffres de leur date.

Les parties 1 à 5 ont été écrites et figées le 09/12/2026 AVANT le premier calcul d'un seul de ces bâtiments par
Rayflect, et avant d'avoir ouvert les compteurs bâtiment par bâtiment au-delà de ce que la sélection lit. La
partie 6 (les résultats) a été écrite après. Un critère qui changerait se daterait à côté, avec sa raison ; celui-ci
ne se retouche pas pour faire passer un résultat.

## 1. Les données, et leur droit

| Donnée | Source | Licence |
|---|---|---|
| Bâtiments : contour, emprise, niveaux, année, usage, logements, hauteur | BDNB, millésime 2026-02-a, département 33 (export CSV), tables `batiment_groupe`, `batiment_groupe_ffo_bat`, `batiment_groupe_bdtopo_bat` | Licence Ouverte v2.0 d'Etalab |
| Gaz relevé des logements, par bâtiment et par année | BDNB, table `batiment_groupe_dle_gaz_multimillesime` : données locales de l'énergie du SDES | Licence Ouverte v2.0 d'Etalab |
| Gaz des bureaux, sur factures | BDNB, table `batiment_groupe_dpe_tertiaire` : DPE tertiaires de l'ADEME, méthode « facture » | Licence Ouverte v2.0 d'Etalab |
| Chauffage, eau chaude, part vitrée, consommation du DPE des logements | BDNB, table `batiment_groupe_dpe_representatif_logement` : DPE de l'ADEME | Licence Ouverte v2.0 d'Etalab |
| Météo de l'année du relevé | réanalyse ERA5 de Copernicus par Open-Meteo, téléchargée au calcul, jamais dans le dépôt (`io/climats`) | CC BY 4.0 |

`banc.json` est un extrait de quelques dizaines de valeurs par bâtiment, pas la base. Il ne porte aucune donnée
personnelle : ni adresse, ni propriétaire, ni SIREN, ni numéro de DPE, ni contour. Il garde l'identifiant BDNB du
groupe de bâtiments, la commune, l'année, les surfaces, et ce que le calcul tire du contour (longueur, largeur,
orientation, façades mitoyennes). Le point de calcul est celui de la COMMUNE (moyenne des bâtiments de la commune
dans la BDNB), arrondi au 0,05° (environ 5 km, la maille de la réanalyse) ; c'est la seule chose envoyée à un
service extérieur (la météo d'ERA5 par Open-Meteo, et l'en-tête de l'année type par PVGIS, que `io/climats` lit
pour écrire le fichier de l'année réelle).

## 2. Les bâtiments : 2 classes, tirées par une règle et non à la main

Chaque classe est tirée dans l'ordre de l'empreinte SHA-256 de l'identifiant BDNB, au plus 15 bâtiments par classe,
tous si la règle en trouve moins. Aucun bâtiment n'est choisi ni écarté à la main.

**Règles communes (ce qu'un pavé de Rayflect sait décrire).** Le contour, le plus grand s'il y en a plusieurs, remplit
au moins 70 % de son plus petit rectangle englobant [H : en dessous, un pavé ne le décrit plus] ; au moins 2 côtés du
rectangle ne sont pas mitoyens ; l'année de construction est connue ; la hauteur moyenne de la BD TOPO, divisée par
le nombre de niveaux, fait un étage plausible.

**Classe « logement collectif, chaufferie gaz ».** C'est celle où le compteur isole le mieux le chauffage : un
point de livraison pour tout l'immeuble, le chauffage pour l'essentiel.

- Usage BDNB « Résidentiel collectif », au moins 8 logements, de 2 à 12 niveaux, emprise de 100 à 4 000 m²,
  étage de 2,4 à 4,5 m.
- DPE représentatif : chauffage collectif au gaz.
- Compteur : un millésime des données locales de l'énergie avec 1 à 3 points de livraison résidentiels et une
  consommation positive, 2 ans au moins après l'année de construction (l'année de livraison et la suivante ne
  sont pas des années d'occupation pleine). Le plus récent de ces millésimes.
- **Contrôle de périmètre**, sur le compteur seul et avant tout calcul : le relevé par m² habitable doit être
  entre 1/3 et 3 fois la consommation 5 usages en énergie finale du DPE représentatif. Hors de cette fenêtre, le
  compteur ne mesure pas l'immeuble (une chaufferie qui sert plusieurs bâtiments, un compteur qui n'en sert
  qu'une partie) : le bâtiment est écarté, et compté. La fenêtre est large exprès : le DPE n'est pas une mesure,
  et un facteur 2 entre DPE et consommation est courant. Surface habitable : celle de l'immeuble dans le DPE si
  elle fait de 0,4 à 1 fois le plancher, sinon 0,8 fois le plancher [H].

**Classe « bureaux chauffés au gaz ».**

- Usage BDNB tertiaire, de 1 à 10 niveaux, emprise de 100 à 5 000 m², étage de 2,4 à 5 m (un seul niveau : 8 m
  au plus).
- DPE tertiaire de méthode « facture », type ERP de bureaux (« w : », « locaux d'entreprise (bureaux) », « ghw »),
  chauffage au gaz, gaz consommé positif, dernière année de consommation de 2016 à 2025 et 2 ans au moins après la
  construction ; surface du DPE (SHON, sinon surface utile × 1,1) de 0,5 à 1,5 fois le plancher (emprise × niveaux).
  Plusieurs DPE : le plus récent.

Hors banc, et dit comme tel : le chauffage électrique (le compteur porte tous les usages), les réseaux de chaleur,
les chaudières individuelles des logements (le compteur par logement porte aussi la cuisson, et le nombre de
points de livraison se lit mal), les autres usages tertiaires.

## 3. Ce que Rayflect reçoit : des chiffres publics, rien de calibré

La fiche de chaque bâtiment est faite de valeurs publiques, chacune avec son origine : [S] lue, [D] déduite par un
calcul écrit dans `consommations_mesurees_extraire.py`, [H] hypothèse.

| Entrée de Rayflect | Valeur | Origine |
|---|---|---|
| `usage` | `logement` ou `bureau` | [S] usage BDNB, type ERP du DPE |
| `periode` | la période de Rayflect qui contient l'année de construction | [D] de l'année [S] |
| `[batiment] niveaux` | nombre de niveaux | [S] BDNB |
| `[batiment] longueur_m`, `largeur_m` | les proportions du plus petit rectangle englobant le contour, à l'aire de l'emprise | [D] du contour et de l'emprise [S] |
| `[batiment] azimut_avant_deg` | la normale du grand côté qui regarde vers le sud (de 90 à 270°) | [D] du contour (Lambert-93, sans la convergence des méridiens, 2 à 3° en Gironde) |
| `[batiment] hauteur_d_etage_m` | hauteur moyenne de la BD TOPO / niveaux | [D] de [S] |
| `[batiment] mitoyennes` | les côtés dont au moins la moitié du contour touche un voisin (à 1 m près) | [D] des contours voisins de la BDNB [H : seuils] |
| `[batiment] vitrage_m2` | part vitrée × aire des façades non mitoyennes, au prorata de leur longueur | part vitrée du DPE représentatif [S] si elle est entre 0,05 et 0,60, sinon 0,20 [H] ; aire [D] |
| `[energie] chauffage` | `gaz` (0,90) pour une chaudière à condensation, `gaz_ancien` (0,75) pour une chaudière standard ou basse température, `gaz` sinon (le système par défaut de Rayflect) | [D] du générateur du DPE [S], rendements de Rayflect [H] |
| `[lieu]` | point de la commune, arrondi au 0,05° ; département 33 | [D] de la BDNB |
| `[lieu] climat` | l'année du relevé, réelle (ERA5) | [S] millésime du compteur |

**Tout le reste est la valeur par défaut de Rayflect, et c'est voulu** : les parois de la période (U des murs, du
toit, du plancher, vitrage), l'étanchéité à l'air de la 3CL, les apports internes, la consigne et les horaires de
l'usage, la ventilation simple flux, l'émetteur type de l'usage, les fenêtres ouvrables, tous les niveaux chauffés,
aucun voisin qui fasse de l'ombre, la répartition du vitrage. Le banc mesure donc Rayflect tel qu'un utilisateur le
lance avec ce qu'il trouve en données ouvertes, pas un modèle réglé. Aucune constante n'est calibrée, ni ici ni
ailleurs : un tiers rejoue le banc avec Rayflect, l'export CSV de la BDNB et Open-Meteo.

Ce que le DPE dit et que le banc NE reprend PAS, exprès : les U des parois, la surface vitrée par orientation, le
type de vitrage, la ventilation. Ce sont des valeurs du DPE, pas des mesures ; une variante du banc qui les donnerait
à Rayflect dirait ce qu'elles valent.

## 4. Ce qui se compare : la part chauffage du compteur, en kWh PCS

**Rayflect rend** un besoin de chauffage (la chaleur à fournir aux pièces), converti en énergie achetée par le
rendement du système (`energie`), puis en kWh PCS par le rapport PCS/PCI que lit `energie.PCS_SUR_PCI_DU_GAZ` : le
gaz se compte au pouvoir calorifique supérieur [C]. Il ne connaît NI l'eau chaude, NI la cuisson, NI les pertes de
la boucle de distribution d'une chaufferie, NI les usages réels (consignes, horaires, logements vacants).

**Le compteur porte plus que le chauffage.** On en retire ce qu'on sait estimer, en fourchette, et toutes les bornes
sont larges exprès : le banc juge Rayflect sur ce que le compteur AUTORISE.

- Logements, chaufferie : M = gaz résidentiel du millésime [S], en kWh PCS [C : les gestionnaires de réseau
  comptent au PCS]. Quand le DPE dit l'eau chaude collective au gaz, elle est sur le même compteur : retrait de
  1 500 à 3 500 kWh PCS par logement et par an, 2 500 au centre [H : ordre de grandeur d'une production collective
  avec sa boucle, ni lu ni calibré ; à remplacer par le besoin de la 3CL-DPE 2021, §11, et un rendement lu]. Eau
  chaude électrique ou solaire : aucun retrait. La cuisson n'est pas sur le compteur de la chaufferie.
  Part chauffage H = M − 2 500 n ; fourchette [M − 3 500 n ; M − 1 500 n]. *Remplacé par l'amendement plus bas,
  avant tout calcul.*
- Bureaux, sur factures : M = gaz de la dernière année [S], en « kWh d'énergie finale » sans que le DPE dise si
  c'est le PCS de la facture ou le PCI : facteur u de 1,00 à 1,11, 1,055 au centre. Eau chaude au gaz : retrait de
  0 à 8 kWh PCS par m² du DPE, 3 au centre [H]. Comparaison par m² : Rayflect sur le plancher qu'il modélise, le
  compteur sur la surface du DPE. H = 1,055 M − 3 S ; fourchette [1,00 M − 8 S ; 1,11 M].

**L'année** est celle du relevé, jouée telle qu'elle a été (ERA5) : aucune correction de degrés-jours.

**Amendement du 09/12/2026, écrit AVANT le premier calcul de Rayflect** (le banc était extrait, aucun bâtiment
calculé). Le retrait d'eau chaude par logement annule la part chauffage de 3 immeubles à petits logements : 202
logements de 25 m² habitables en moyenne relèvent 429 400 kWh, moins que 202 × 2 500 ; 296 logements de 26 m² en
relèvent 798 540. Un retrait par logement ne suit pas la taille des logements, alors que le besoin d'eau chaude suit le
nombre d'occupants, qui suit la surface. Le retrait passe donc au m² habitable (la surface de la partie 2) : **15 à 40
kWh PCS par m² habitable et par an, 25 au centre** [H : un besoin de l'ordre de 15 à 25 kWh/m² pour un logement
collectif, divisé par un rendement de production et de boucle de 0,5 à 0,8 ; ni lu ni calibré, à remplacer par la
3CL-DPE 2021, §11]. Part chauffage H = M − 25 Sh ; fourchette [M − 40 Sh ; M − 15 Sh]. Le reste ne change pas.

## 5. Le critère, fixé avant le calcul

Pour chaque bâtiment, r = calculé / part chauffage centrale du compteur.

- **Un bâtiment tient le critère** quand r est entre 2/3 et 3/2.
- **C1, le biais** : la médiane de r est entre 0,80 et 1,25.
- **C2, la dispersion** : au moins la moitié des bâtiments tient le critère.
- Rapportés, non jugés : la part des bâtiments dont le calcul tombe dans la fourchette du compteur, la part entre
  ×0,5 et ×2, les quartiles de r et l'écart interquartile rapporté à la médiane.

Le banc tient quand C1 et C2 tiennent sur l'ensemble des bâtiments. Chaque classe est rapportée ; elle n'est
jugée seule que si elle compte au moins 10 bâtiments.

**Pourquoi ces seuils.** Un modèle calé sur des relevés vise quelques pour cent (le guide ASHRAE 14 demande 5 % de
biais en mensuel). Rayflect n'est pas calé et ne reçoit que des valeurs par défaut : l'étanchéité seule, divisée par
2 ou doublée, déplace le chauffage de −18 à +38 % (`poids_des_hypotheses.py`, remesuré le 19/12/2026 ; −19 à +41 % avant), et l'occupation réelle d'un immeuble
autant. ×1,5 par bâtiment est l'écart qu'une hypothèse lourde explique à elle seule ; 25 % de biais médian est ce
qu'un outil d'aide à la conception peut se permettre sans tromper sur un ordre de grandeur.

**Ce que le banc ne prouve pas, même s'il tient.** Qu'un bâtiment donné soit bien calculé : la médiane peut tenir par
compensation d'erreurs (des parois trop isolantes et une étanchéité trop mauvaise, par exemple). Que Rayflect compare
bien des protections solaires, le confort d'été ou le froid : seul le chauffage d'hiver est confronté. Qu'il vaille
ailleurs qu'en Gironde, sous climat océanique, ni pour d'autres usages. Que les valeurs par défaut soient justes :
seulement que leur ensemble, sur ce parc, donne ou non le bon ordre de grandeur. Et s'il ne tient pas, il ne dit pas
seul pourquoi : la partie 6 classe les causes probables, sans les avoir mesurées une à une.

## 6. Les résultats (premier passage, 09/12/2026)

Rayflect 0.0.1 sur la branche de ce banc, EnergyPlus 25.2.0, 30 bâtiments (15 par classe), 2 calculs à la fois,
2 h 50 en tout. **Le banc ne tient pas** : ni C1, ni C2, ni sur l'ensemble, ni dans une classe. Rien n'a été réglé
pour réduire l'écart.

| Bâtiment | Classe | Commune | Construit | Relevé | Calculé | Mesuré (fourchette) | Rapport |
|---|---|---|---|---|---|---|---|
| bdnb-bg-2AZN-PJ46-5D4Q | logement | Floirac | 2013 | 2020 | 14 617 | 265 220 (237 050 à 284 000) | 0,06 |
| bdnb-bg-BDMU-NRVN-97AM | logement | Pessac | 1968 | 2020 | 536 256 | 645 810 (645 810 à 645 810) | 0,83 |
| bdnb-bg-C79T-2NSD-B3WT | logement | Bordeaux | 1900 | 2020 | 139 457 | 316 960 (298 720 à 329 120) | 0,44 |
| bdnb-bg-F4MS-CMWY-YUPN | logement | Bordeaux | 1993 | 2020 | 103 490 | 303 450 (227 880 à 353 830) | 0,34 |
| bdnb-bg-KZ2J-NKLY-XCAN | logement | Bordeaux | 1916 | 2020 | 224 771 | 491 655 (456 120 à 515 345) | 0,46 |
| bdnb-bg-LCBY-GWAB-WGHP | logement | Bordeaux | 1973 | 2020 | 339 264 | 721 210 (649 660 à 768 910) | 0,47 |
| bdnb-bg-LVTH-2V8S-1EZU | logement | Bordeaux | 2009 | 2020 | 14 318 | 259 250 (222 350 à 283 850) | 0,06 |
| bdnb-bg-M4KG-BLVJ-MXU3 | logement | Bordeaux | 1972 | 2020 | 230 812 | 254 680 (210 520 à 284 120) | 0,91 |
| bdnb-bg-MCGV-DS8V-8RKT | logement | Bègles | 2012 | 2020 | 59 460 | 430 800 (346 050 à 487 300) | 0,14 |
| bdnb-bg-T674-RTNU-155B | logement | Bordeaux | 1951 | 2020 | 329 526 | 249 430 (249 430 à 249 430) | 1,32 |
| bdnb-bg-V2FK-EKFL-SWQW | logement | Bordeaux | 1993 | 2020 | 33 341 | 360 320 (333 890 à 377 940) | 0,09 |
| bdnb-bg-VJUA-9USL-SFN2 | logement | Bordeaux | 2008 | 2020 | 61 744 | 607 240 (492 460 à 683 760) | 0,10 |
| bdnb-bg-XM9M-4SDJ-U5F9 | logement | Pessac | 2012 | 2020 | 27 744 | 376 435 (349 390 à 394 465) | 0,07 |
| bdnb-bg-Z231-Y8J7-XXBP | logement | Bègles | 2017 | 2020 | 17 739 | 272 675 (232 430 à 299 505) | 0,07 |
| bdnb-bg-ZJAC-HG9P-KHZ7 | logement | Talence | 1972 | 2020 | 148 918 | 233 450 (201 620 à 254 670) | 0,64 |
| bdnb-bg-1HAG-UA1T-3EVP | bureau | Gradignan | 1949 | 2025 | 131,0 | 99,0 (94 à 104) | 1,32 |
| bdnb-bg-1YK7-NYKX-9MNE | bureau | Saint-Médard-en-Jalles | 1997 | 2022 | 30,5 | 69,1 (60 à 76) | 0,44 |
| bdnb-bg-3Y9R-FPE7-4VRE | bureau | Cenon | 2009 | 2023 | 23,4 | 91,8 (82 à 100) | 0,25 |
| bdnb-bg-48MZ-AQ1C-16DV | bureau | Bordeaux | 1960 | 2022 | 183,0 | 140,3 (128 à 151) | 1,30 |
| bdnb-bg-9BZB-4FCS-KK9Q | bureau | Pessac | 1993 | 2022 | 29,0 | 87,6 (78 à 95) | 0,33 |
| bdnb-bg-CE9J-XZVS-HELE | bureau | Bordeaux | 1870 | 2022 | 109,2 | 81,4 (72 à 89) | 1,34 |
| bdnb-bg-DRHJ-DLDG-2NVY | bureau | Cadaujac | 1850 | 2022 | 252,4 | 50,7 (43 à 57) | 4,98 |
| bdnb-bg-JCPD-RR7K-8P75 | bureau | Blaye | 2010 | 2024 | 18,8 | 49,1 (41 à 55) | 0,38 |
| bdnb-bg-KJTB-LGAX-PW6V | bureau | Cadaujac | 2011 | 2022 | 15,1 | 46,1 (39 à 52) | 0,33 |
| bdnb-bg-RHDE-7VWN-ZNEX | bureau | Mérignac | 1968 | 2021 | 117,2 | 72,7 (64 à 80) | 1,61 |
| bdnb-bg-TNAL-K9S5-T4ZT | bureau | Saint-André-de-Cubzac | 2014 | 2024 | 8,2 | 63,6 (55 à 70) | 0,13 |
| bdnb-bg-UMB4-NFH2-K15S | bureau | Arcachon | 1914 | 2022 | 148,6 | 245,2 (227 à 261) | 0,61 |
| bdnb-bg-V3T2-KPXT-JW9W | bureau | Pessac | 2016 | 2024 | 12,6 | 50,9 (43 à 57) | 0,25 |
| bdnb-bg-W8ZM-P7KG-UHQR | bureau | Cenon | 1931 | 2021 | 243,4 | 147,7 (135 à 159) | 1,65 |
| bdnb-bg-X27U-YC9H-QATZ | bureau | Saint-Médard-en-Jalles | 1905 | 2019 | 202,1 | 83,3 (79 à 88) | 2,43 |

Logement : kWh PCS par an pour l'immeuble. Bureau : kWh PCS par an et par m². Rapport : calculé / mesuré central.

| | Bâtiments | Médiane (C1 : 0,80 à 1,25) | Quartiles | Extrêmes | Dans le critère (C2 : 50 %) | Dans la fourchette | Entre ×0,5 et ×2 |
|---|---|---|---|---|---|---|---|
| Ensemble | 30 | **0,44** | 0,17 et 1,21 | 0,06 et 4,98 | **20 %** | 3 % | 33 % |
| Logements | 15 | 0,34 | 0,08 et 0,55 | 0,06 et 1,32 | 20 % | 7 % | 27 % |
| Bureaux | 15 | 0,61 | 0,33 et 1,48 | 0,13 et 4,98 | 20 % | 0 % | 40 % |

L'écart interquartile vaut 2,4 fois la médiane : la dispersion est aussi grande que le biais.

### Où Rayflect est bon, où il est mauvais

**L'écart suit la période de construction, et c'est le résultat principal.** Construits avant 1975 : médiane 0,64 en
logement (7 bâtiments), 1,48 en bureau (8). Construits en 1975 et après : 0,08 en logement (8), 0,33 en bureau (7).
Rayflect est dans le bon ordre de grandeur pour le bâti ancien (les 6 bâtiments dans le critère sont tous d'avant 1975 ;
les bureaux anciens sont surestimés, jusqu'à ×5 sur un bureau de 1850) et il est très en dessous pour le bâti récent :
3 à 10 kWh de besoin par m² modélisé pour les 6 immeubles de 2008 à 2017, dont le compteur dit 76 à 209 kWh PCS de
chauffage par m² habitable. D'un bâtiment à l'autre, le gaz calculé par m² varie d'un facteur 50 en logement et 30 en
bureau ; le gaz relevé, d'un facteur 4 à 5. Le classement des bâtiments entre eux n'est que faiblement tenu (corrélation
de rang de 0,40 en logement, 0,53 en bureau, par m²).

### Causes probables, classées (non mesurées une à une)

1. **Les valeurs par défaut par période, qui écartent trop les périodes entre elles** (hypothèses par défaut). Les
   parois de la 3CL vont d'un U de mur de 2,5 W/m².K avant 1948 à 0,23 en 2013-2020, l'étanchéité de 4,6 à 1 m³/h.m².
   Le parc réel s'écarte des 2 bouts : le bâti ancien a souvent été doublé, ses fenêtres changées, ses murs épais
   sont moins mauvais que 2,5 ; le bâti récent ne tient pas la performance de sa réglementation. Ce sont aussi les
   hypothèses que `poids_des_hypotheses.py` dit lourdes (U des murs : de −27 à +46 % ; étanchéité : de −18 à +38 %, remesurés le 19/12/2026).
2. **Les apports internes du logement, posés sur tout le plancher modélisé** (hypothèses par défaut). 4,9 W/m²
   jour et nuit, soit 43 kWh/m² par an, sur l'emprise multipliée par les niveaux (circulations et murs compris) : dans
   un immeuble récent, ils couvrent presque toutes les pertes d'hiver. Le besoin qui reste est la petite différence de
   2 grands nombres, d'où des rapports de 0,06.
3. **La consigne de 19 °C** (hypothèses par défaut). Un chauffage collectif chauffe souvent plus, et partout :
   chaque degré pèse d'autant plus que le besoin est petit.
4. **Ce que le compteur porte et que Rayflect ne connaît pas** (périmètre de la mesure). Les pertes de la chaudière
   et de la boucle de distribution d'une chaufferie, presque fixes, pèsent lourd quand le besoin est petit ;
   l'eau chaude n'est retirée que par une fourchette [H] ; le gaz des bureaux est d'unité incertaine (PCS ou PCI,
   11 %). Les 15 relevés des logements sont de 2020, année de confinement : plus de présence, plus de chauffage.
5. **Les données d'entrée** (données d'entrée). Une part vitrée prise à 0,20 [H] pour tous les bureaux et 3
   logements ; un plancher modélisé brut (emprise × niveaux) ; des bureaux de plain-pied hauts de 5 à 8 m pour 1
   niveau (le plancher bas et le toit y perdent plus de 100 kWh/m² par an dans le calcul des 7 bureaux d'avant 1975) ; un pavé pour un contour qui
   n'en est pas un tout à fait ; aucun voisin qui fasse de l'ombre.

Ce que le banc ne départage pas : la part de chaque cause. La prochaine étape utile est de rejouer le même banc en
ne changeant qu'une chose à la fois (les U et l'étanchéité du DPE, la consigne, des apports sur la surface habitable,
une perte de chaufferie lue), chacune déclarée avant de la jouer, pour dire laquelle porte l'écart.

### Rejouer

    python verification/consommations_mesurees_extraire.py open_data_millesime_2026-02-a_dep33_csv.zip
    python verification/consommations_mesurees.py

Le premier refait `banc.json` à l'identique depuis l'export de la BDNB (vérifié le 09/12/2026). Le second écrit le
tableau et `resultats.json`, avec le bilan de chaleur de chaque bâtiment, dans `verification/sorties/`.

## 7. Les causes, une à une : le plan, écrit avant de jouer (09/12/2026)

Le résultat de la partie 6 reste tel quel. Cette partie cherche ses causes sans rien régler dans Rayflect : chaque
variante change une seule hypothèse, par les clés d'étude qui existent déjà, sur les mêmes bâtiments, face au premier
passage. Le script est `verification/consommations_mesurees_variantes.py`.

### Le sous-banc : 10 bâtiments, choisis par une règle

Par classe, les bâtiments sont rangés en 2 groupes : construits avant 1975, et en 1975 et après. Dans chaque groupe,
le plus petit plancher modélisé (emprise × niveaux) d'abord, pour tenir le temps de calcul (un immeuble de 10 000 m²
demande plus d'une heure par variante) ; le groupe le plus nombreux de la classe en donne 3, l'autre 2. Ce choix
ignore le rapport du premier passage. Il penche vers les petits bâtiments : c'est une limite, dite ici.

| Classe | Avant 1975 | 1975 et après |
|---|---|---|
| Logement (7 et 8 bâtiments) | C79T, ZJAC | XM9M, 2AZN, V2FK |
| Bureau (8 et 7) | W8ZM, UMB4, DRHJ | JCPD, TNAL |

La base est le premier passage (même code, mêmes fiches) : elle n'est pas rejouée.

### La source des valeurs de la 3CL

Les pages citées dans cette partie sont celles de la version OFFICIELLE consolidée de la méthode : annexe 1 de
l'arrêté du 31 mars 2021, « Dernière mise à jour - Octobre 2021 », publiée sur rt-re-batiment.developpement-durable.gouv.fr.
Le plan du 09/12/2026 citait une copie de février 2021 obtenue sur un site tiers ; relue contre l'officielle le
10/12/2026, table par table, ses valeurs sont les mêmes pour tout ce que ce banc emploie (consigne, apports, Qvarep et
Q4Pa du §4, Re, Rd et Rr du §12, ψ du §3.4, PCS/PCI du gaz) ; ses pages sont décalées de 1 à 2, corrigées ici. Une
seule valeur diffère entre les 2 versions, que ce banc n'emploie pas : la « ventilation par ouverture des fenêtres »
du §4, 2,60 m³/h.m² en février, 1,2 en octobre. La relecture a trouvé une erreur de libellé dans la variante c : la
valeur jouée, 1,97, est celle d'une VMC autoréglable d'AVANT 1982 (celle de 1982 à 2000 vaut 1,65) ; le libellé est
corrigé, les chiffres sont ceux qui ont été joués.

### Les variantes

Chacune seule face à la base, puis toutes ensemble. Sh : surface habitable du DPE [S] ; plancher : emprise × niveaux,
celui du modèle [D].

| | Ce qui change | Valeur | Origine | Ce qu'elle teste |
|---|---|---|---|---|
| a | `[usage_regle] apports_w_m2` | la valeur de l'usage divisée par 2 (logement 2,45 au lieu de 4,9 ; bureau 10,05 au lieu de 20,1 W/m²) | [H] | le poids des apports intérieurs |
| b | `[usage_regle] chauffage_c` | 21 °C au lieu de 19 | [S] la 3CL-DPE 2021 (§6, p. 43) appelle 21 °C le « comportement dépensier » ; la température mesurée en chambre (CNL2, catalogue `comportements.py`) a une médiane de 19,1 °C et un P90 de 21,8 : 21 °C est un majorant du parc, pas sa moyenne | la consigne |
| c | `[usage_regle] air_neuf_m3_h_m2` (logement) et `[parois] n50` (les 2 classes) | air neuf : 1,97 m³/h par m² habitable, ramené au plancher du modèle (× Sh / plancher) ; infiltrations : la perméabilité sous 4 Pa de la période précédente (avant 1948 garde la sienne, la plus forte), traduite en n50 par la formule de Rayflect | [S] 3CL-DPE 2021, §4, p. 40 : Qvarep conventionnel d'une « VMC SF autoréglable < 1982 » (écrit « de 1982 à 2000 » jusqu'au 10/12/2026 : c'est la ligne d'avant 1982 qui vaut 1,97, celle de 1982 à 2000 vaut 1,65 ; la valeur jouée est 1,97) ; [S] 3CL §4, p. 39, pour la perméabilité ; [H] le choix de la ligne et de la période | l'air |
| d | `[parois] u_mur, u_toit, u_plancher, u_vitrage, g_vitrage` | celles de la période précédente pour le bâti de 1975 et après (isolation réelle moins bonne que la règle) ; celles de 1975-1988 pour le bâti d'avant 1975 (rénové depuis) | [S] les tableaux de la 3CL que Rayflect lit déjà ; [H] le décalage d'une période | les parois |
| e | rien dans Rayflect : le gaz calculé est divisé en plus par Re × Rd × Rr, à la main | Re 0,95 (« autres équipements », radiateurs à eau) ; Rd 0,90 (réseau collectif moyenne ou basse température, isolé) pour 1975 et après, 0,85 (haute température, non isolé) avant ; Rr 0,95 (radiateur avec robinet thermostatique) pour 1975 et après, 0,90 (sans) avant. Soit 0,81 et 0,73 | [S] 3CL-DPE 2021, §12.1 à 12.3, p. 76 ; [H] le choix des lignes. Le rendement de la chaudière (0,90 ou 0,75 de Rayflect) est pris comme rendement de génération ; les pertes à l'arrêt (§13) ne sont pas calculées | les pertes de la chaufferie et de son réseau, logements seuls (les bureaux n'ont aucune donnée de leur installation) |
| f | `[usage_regle] apports_w_m2` et `air_neuf_m3_h_m2` | la valeur de l'usage × Sh / plancher (logement) ; × surface du DPE / plancher (bureau), et le gaz des bureaux rapporté à la surface du DPE plutôt qu'au plancher modélisé | [D] | la surface : les apports et l'air d'occupants ne vivent que sur la surface habitable, l'enveloppe reste celle du bâtiment entier |
| tout | a, b, c, d, e et f ensemble | apports : a × f ; air neuf : celui de c (déjà ramené à la surface habitable) | | si les causes s'additionnent |

Une remarque lue avant de jouer, qui ne change pas la variante a : la 3CL-DPE 2021 (§6, p. 43) pose en logement
(3,18 + 0,34) W/m² d'équipements et d'éclairage plus 90 W × 132/168 par adulte équivalent, par m² HABITABLE ; pour un
logement moyen de 60 m², c'est plus que les 4,9 W/m² de Rayflect. Elle ne soutient donc pas des apports plus faibles
par m² habitable ; seule la surface (f) les réduit par m² de plancher.

Ce que le sous-banc rend, par variante : la médiane du rapport dans chacun des 4 groupes et la part des 10 bâtiments
dans le critère (2/3 à 3/2). Le critère de la partie 5 ne se juge pas sur ce sous-banc : 10 bâtiments choisis pour le
temps de calcul ne sont pas le banc.

### Avant les variantes : le bilan de 2 immeubles récents (rapport 0,06)

Le bilan de chaleur que Rayflect rend déjà, relu mois par mois dans le calcul du premier passage, en kWh par m²
habitable (Sh du DPE). L'hiver va de novembre à mars (`rayflect.bilan.HIVER`) ; l'année compte aussi l'été, où les
fenêtres ouvertes évacuent la chaleur.

| Poste, kWh/m² habitable | 2AZN (2013), hiver | 2AZN, année | LVTH (2009 au cadastre), hiver | LVTH, année |
|---|---|---|---|---|
| murs | −5,1 | −7,0 | −4,3 | −6,6 |
| baies, conduction | −3,6 | −3,6 | −11,0 | −14,3 |
| toiture et plancher bas | −2,1 | −4,6 | −5,1 | −9,3 |
| infiltrations | −5,6 | −9,9 | −8,2 | −13,9 |
| ventilation et fenêtres ouvertes | −23,8 | −67,6 | −27,1 | −83,5 |
| baies, soleil | +8,3 | +26,0 | +26,9 | +65,1 |
| apports intérieurs | +25,5 | +61,6 | +25,4 | +61,3 |
| **chauffage calculé (besoin)** | **+6,3** | **+6,3** | **+3,9** | **+4,0** |
| chaleur utile tirée du compteur (part chauffage × rendement de Rayflect / 1,11) | | 114,5 | | 71,2 |

Ce que la décomposition montre :

- **Aucun terme n'est hors d'échelle face aux conventions publiées, et aucun ne suffit.** Même sans aucun apport,
  ni soleil ni occupants, toutes les pertes d'hiver du modèle font 40 kWh/m² habitable pour 2AZN et 56 pour LVTH ; le
  compteur dit 115 et 71 de chaleur utile. L'écart ne peut donc pas venir des seuls apports : il faut, ou des pertes
  2 à 3 fois plus fortes, ou un compteur qui porte plus que ce bâtiment chauffé à 19 °C.
- **Les apports** : 7,0 W/m² habitable pour 2AZN (4,9 W/m² posés sur un plancher brut 1,43 fois plus grand) ; la 3CL
  (§6, p. 43 ; Nadeq du §11.1) en donne 5,5 pour la même taille de logement (27 logements, 1 878 m²). Pour LVTH (84
  petits logements), 7,0 dans Rayflect et 6,8 dans la 3CL. Ils sont du bon ordre.
- **L'air** : 1,25 m³/h par m² de plancher brut, soit 1,79 par m² habitable pour 2AZN ; la 3CL donne 1,09 pour une
  VMC hygroréglable B posée après 2012 (§4, p. 40 ; le DPE de 2AZN dit « hygroréglable »). Rayflect ventile déjà plus
  que la convention.
- **L'enveloppe** : Rayflect n'a pas de ponts thermiques. Le DPE de 2AZN (fait sur 1 logement de 48 m² sous le toit)
  compte 29,8 W/K de ponts thermiques pour 13,2 W/K de murs. Le DPE de LVTH (immeuble entier) donne 2 852 W/K de parois
  et de ponts thermiques ; le modèle en a 1 936 (U × A lus dans son calcul), 1,5 fois moins.
- **Une donnée d'entrée fausse** : LVTH est daté de 2009 par les fichiers fonciers, de 1972 par son DPE (période
  1948-1974, fenêtres à Uw 3,1 au lieu de 1,4 dans le modèle). Sur les 15 immeubles du banc, 3 ont une année du
  cadastre qui contredit leur DPE : LVTH (2009 contre 1972), C79T (1900 contre 1971), KZ2J (1916 contre une période
  1978-1982). Le banc a pris l'année du cadastre, comme écrit en partie 3 : il n'est pas corrigé ici. Depuis le
  10/12/2026, l'extraction écrit aussi ce que dit le DPE (`periode_du_dpe`, avec `desaccord`), par la même règle que
  `rayflect releve --adresse` ; `banc.json` n'est pas encore réextrait.
- **Le compteur au-dessus du DPE** : pour 2AZN, le gaz relevé fait 166 kWh PCS par m² habitable, 1,66 fois la
  consommation conventionnelle du DPE (100 kWh/m² en énergie finale, 5 usages, eau chaude comprise) ; pour XM9M, 1,79.
  La convention réglementaire elle-même est loin sous ces compteurs.

### Les résultats des variantes (10/12/2026)

60 calculs, 2 à la fois ; 3 ont échoué au premier tour sur un fichier météo lu pendant qu'un autre calcul le
réécrivait (voir plus bas) et ont été rejoués à l'identique. Médiane du rapport calculé / mesuré par groupe :

| Variante | Logement avant 1975 (2) | Logement 1975 et après (3) | Bureau avant 1975 (3) | Bureau 1975 et après (2) | Dans le critère |
|---|---|---|---|---|---|
| base (premier passage) | 0,54 | 0,07 | 1,65 | 0,26 | 0 sur 10 |
| a : apports ÷ 2 [H] | 0,64 | 0,15 | 1,75 | 0,43 | 1 sur 10 |
| b : consigne 21 °C | 0,81 | 0,14 | 2,27 | 0,44 | 2 sur 10 |
| c : air d'une VMC d'avant 1982, fuites de la période précédente | 0,66 | 0,09 | 1,65 | 0,30 | 1 sur 10 |
| d : parois décalées d'une période | 0,26 | 0,11 | 0,94 | 0,38 | 1 sur 10 |
| e : pertes de chaufferie de la 3CL | 0,74 | 0,09 | 1,65 | 0,26 | 1 sur 10 |
| f : surface habitable pour les apports et l'air | 0,54 | 0,07 | 1,71 | 0,33 | 1 sur 10 |
| tout ensemble | 0,97 | 0,47 | 1,48 | 1,09 | 5 sur 10 |

| Bâtiment | base | a | b | c | d | e | f | tout |
|---|---|---|---|---|---|---|---|---|
| XM9M (logement, 2012) | 0,07 | 0,12 | 0,14 | 0,10 | 0,11 | 0,09 | 0,07 | 0,39 |
| 2AZN (logement, 2013) | 0,06 | 0,15 | 0,12 | 0,09 | 0,08 | 0,07 | 0,05 | 0,47 |
| V2FK (logement, 1993) | 0,09 | 0,20 | 0,18 | 0,06 | 0,14 | 0,11 | 0,09 | 0,52 |
| C79T (logement, 1900) | 0,44 | 0,51 | 0,65 | 0,47 | 0,23 | 0,61 | 0,44 | 0,68 |
| ZJAC (logement, 1972) | 0,64 | 0,77 | 0,96 | 0,85 | 0,28 | 0,88 | 0,63 | 1,26 |
| W8ZM (bureau, 1931) | 1,65 | 1,75 | 2,27 | 1,65 | 0,94 | 1,65 | 1,71 | 1,48 |
| UMB4 (bureau, 1914) | 0,61 | 0,66 | 0,87 | 0,61 | 0,32 | 0,61 | 0,68 | 0,59 |
| DRHJ (bureau, 1850) | 4,98 | 5,25 | 6,79 | 4,98 | 2,85 | 4,98 | 6,21 | 5,22 |
| JCPD (bureau, 2010) | 0,38 | 0,59 | 0,63 | 0,38 | 0,52 | 0,38 | 0,49 | 1,30 |
| TNAL (bureau, 2014) | 0,13 | 0,26 | 0,26 | 0,21 | 0,24 | 0,13 | 0,17 | 0,88 |

Contrôle : c ne change rien aux 3 bâtiments d'avant 1948 (même perméabilité, passée par n50) ; leur besoin est
identique au premier passage, ce qui vérifie la traduction de la perméabilité en n50.

### Ce qui pèse, ce qui ne pèse pas

- **Dans le bâti récent, chaque cause seule pèse peu en valeur, beaucoup en proportion.** Le besoin y est la petite
  différence de 2 grands nombres : diviser les apports par 2 (a) ou chauffer à 21 °C (b) double le rapport des
  logements récents (0,07 à 0,15 et 0,14), sans l'approcher de 1. Les parois de la période précédente (d) le portent
  à 0,11, l'air (c) à 0,09, les pertes de chaufferie (e) à 0,09.
- **Toutes ensemble, les causes se multiplient plus qu'elles ne s'additionnent** : les logements récents passent de
  0,07 à 0,47, les bureaux récents de 0,26 à 1,09, et 5 bâtiments sur 10 entrent dans le critère au lieu de 0. Mais
  « tout ensemble » empile 6 hypothèses défavorables, dont 2 [H] (a, et le décalage d'une période en d) et une
  consigne de 21 °C que les mesures de CNL2 placent entre le P75 et le P90 du parc : c'est un majorant, pas un
  réglage.
- **Les logements récents restent à 0,39 à 0,52 même tout ensemble.** C'est l'écart inexpliqué principal : un facteur
  2 que ni les apports, ni la consigne, ni l'air, ni les parois de la période précédente, ni les pertes de chaufferie
  ne referment, chacun pris à une valeur publiée ou à un majorant.
- **La rénovation supposée du bâti ancien (d) ne tient pas pour les logements** : elle fait tomber les 2 logements
  anciens de 0,54 à 0,26. Leurs parois d'origine (U 2,5) sont plus proches de leur compteur que des parois rénovées.
  Pour les bureaux anciens, elle rapproche W8ZM (1,65 à 0,94) et DRHJ (4,98 à 2,85), et éloigne UMB4 (0,61 à 0,32).
- **La surface (f) ne pèse presque pas** : ramener les apports ET l'air neuf à la surface habitable baisse les 2 de la
  même part ; leurs effets se compensent (logements : médianes inchangées).
- **Les pertes de chaufferie (e)** relèvent les logements de 23 % (1975 et après) à 38 % (avant 1975), par
  construction : c'est un facteur fixe sur le gaz, lu dans la 3CL.

### Ce qui reste inexpliqué

1. **Les logements récents** (facteur 2 tout ensemble, 10 à 15 au premier passage). La décomposition montre qu'il
   faudrait des pertes 2 à 3 fois plus fortes que celles du modèle, ou un compteur qui porte plus que le bâtiment.
   Pistes non jouées ici, faute de clé d'étude ou de donnée : les ponts thermiques (absents de Rayflect ; le DPE de
   2AZN en compte plus que de murs), les pertes de la boucle d'eau chaude collective, comptées dans la part chauffage
   si le retrait de l'eau chaude (25 kWh PCS/m² [H]) est trop faible, et le périmètre du point de livraison (une
   chaufferie qui sert un autre bâtiment que le groupe de la BDNB).
2. **DRHJ, bureau de 1850** : de 2,85 à 6,79 selon la variante, jamais dans le critère. 5 855 kWh relevés pour 115 m²
   (50,7 kWh/m²), un seul niveau de 7 m de haut : le relevé est celui d'un bâtiment peu chauffé ou partiellement
   chauffé, ou la surface du DPE n'est pas celle du modèle. Aucune variante ne départage.
3. **L'année de construction** : 3 immeubles sur 15 ont une année du cadastre que leur DPE contredit (voir plus
   haut). Ce n'est pas une hypothèse de Rayflect : c'est la donnée d'entrée du banc.

Ce que ces variantes ne permettent pas de dire : qu'une valeur par défaut de Rayflect soit fausse. Celles qui ont été
comparées à une source publiée (apports et air face à la 3CL) sont du même ordre que la source, l'air même au-dessus.
Le seul manque relevé dans le modèle, chiffre à l'appui, est l'absence des ponts thermiques (DPE de LVTH : parois et
ponts 1,5 fois le U × A du modèle).

### Un défaut d'outillage relevé en passant (corrigé le 10/12/2026)

`rayflect.io.climats.preparer` réécrivait le fichier météo de l'année réelle à chaque calcul, dans le cache partagé
par tous les processus. 2 calculs lancés en même temps sur la même commune et la même année pouvaient lire un fichier
à moitié écrit : 3 calculs sur 60 ont échoué ainsi (« 0 heures au lieu de 8 760 », « Unexpected End-of-File on EPW »),
puis passé à l'identique au second tour. Un échec se voyait (le calcul s'arrêtait) ; aucun résultat faux n'a été relevé.
Corrigé dans `rayflect.cache.deposer`, par où passent désormais toutes les écritures du cache (météo, réponses des
services, prix, cartes) : un fichier n'est réécrit que s'il manque ou diffère, et il s'écrit dans un fichier
provisoire renommé d'un coup. Les essais de `tests/test_climats.py` (2 préparations et une lecture en même temps)
échouaient avant la correction et passent après.

## 8. Les ponts thermiques : le plan, écrit avant de jouer (10/12/2026)

Rayflect compte désormais, à la demande, les ponts thermiques de liaison (`rayflect.ponts_thermiques`, clé d'étude
`ponts_thermiques`). Sans la clé, rien ne change : la base et les variantes a à f restent celles de la partie 7. Les 2
variantes ci-dessous se jouent sur le même sous-banc de 10 bâtiments, avec le même script.

| | Ce qui change | Valeur | Origine | Ce qu'elle teste |
|---|---|---|---|---|
| g | une table `[ponts_thermiques]`, avec `logements` = le nombre de logements de la BDNB pour un logement, vide pour un bureau | les 5 liaisons de la 3CL : plancher bas, plancher intermédiaire, plancher haut, refend (immeubles de logements seuls) et menuiserie / mur ; le type d'isolation de la période ; les longueurs de la géométrie du modèle | [S] 3CL-DPE 2021, §3.4, p. 32 à 37 (ψ, longueur forfaitaire du refend, isolation inconnue selon la période p. 33) ; [S] BDNB, nombre de logements ; [H] la place des menuiseries, au nu intérieur d'un mur isolé par l'intérieur (ψ nul), en tunnel dans un mur non isolé, dormant de 5 cm, sans retour d'isolant | le seul manque du modèle relevé en partie 7 |
| tout + g | a, b, c, d, e, f et g ensemble | | | si les ponts referment l'écart qui reste |

Ce que le sous-banc rend : les mêmes médianes par groupe et la même part dans le critère que la partie 7, et pour
chaque bâtiment les ponts en W/K et leur part dans les pertes par l'enveloppe (parois + ponts), lues dans le compte
rendu de Rayflect. Ce banc ne décide pas si les ponts deviennent le comportement par défaut : il donne les chiffres.

### Les résultats (10/12/2026)

20 calculs, 2 à la fois, aucun échec (le cache météo corrigé, voir plus bas). La base et les variantes a à f sont
celles de la partie 7, inchangées.

| Variante | Logement avant 1975 (2) | Logement 1975 et après (3) | Bureau avant 1975 (3) | Bureau 1975 et après (2) | Dans le critère |
|---|---|---|---|---|---|
| base (premier passage) | 0,54 | 0,07 | 1,65 | 0,26 | 0 sur 10 |
| tout ensemble (a à f) | 0,97 | 0,47 | 1,48 | 1,09 | 5 sur 10 |
| g : ponts thermiques | 0,60 | 0,12 | 1,71 | 0,46 | 1 sur 10 |
| tout + g | 1,13 | 0,60 | 1,60 | 1,47 | 3 sur 10 |

| Bâtiment | base | g | tout | tout + g | Ponts (W/K) | Part des ponts dans les pertes par l'enveloppe | Part dans toutes les pertes de l'année | Besoin de chauffage, base puis g (kWh) |
|---|---|---|---|---|---|---|---|---|
| XM9M (logement, 2012) | 0,07 | 0,11 | 0,39 | 0,46 | 606 | 27 % | 7 % | 22 495 puis 34 226 |
| 2AZN (logement, 2013) | 0,06 | 0,12 | 0,47 | 0,60 | 620 | 43 % | 11 % | 11 852 puis 25 243 |
| V2FK (logement, 1993) | 0,09 | 0,15 | 0,52 | 0,62 | 722 | 30 % | 9 % | 22 528 puis 35 740 |
| C79T (logement, 1900) | 0,44 | 0,48 | 0,68 | 0,79 | 586 | 11 % | 3 % | 94 228 puis 102 787 |
| ZJAC (logement, 1972) | 0,64 | 0,72 | 1,26 | 1,47 | 1 028 | 12 % | 4 % | 120 744 puis 135 646 |
| W8ZM (bureau, 1931) | 1,65 | 1,71 | 1,48 | 1,60 | 65 | 6 % | 2 % | 24 279 puis 25 128 |
| UMB4 (bureau, 1914) | 0,61 | 0,63 | 0,59 | 0,64 | 39 | 4 % | 1 % | 15 173 puis 15 657 |
| DRHJ (bureau, 1850) | 4,98 | 5,09 | 5,22 | 5,50 | 49 | 3 % | 1 % | 29 057 puis 29 735 |
| JCPD (bureau, 2010) | 0,38 | 0,63 | 1,30 | 1,74 | 68 | 32 % | 15 % | 1 859 puis 3 070 |
| TNAL (bureau, 2014) | 0,13 | 0,29 | 0,88 | 1,19 | 77 | 33 % | 16 % | 1 068 puis 2 399 |

Les 2 parts se lisent ainsi. Pertes par l'enveloppe : les ponts face à la somme des U × A des parois et des baies plus
les ponts, en W/K, dans le compte rendu de Rayflect [D]. Toutes les pertes de l'année : ce que les murs perdent en plus
avec les ponts (bilan de chaleur, poste « murs », g moins la base) face à toutes les pertes du bilan de l'année en g,
air et fenêtres ouvertes de l'été compris [D] ; cette 2e part est donc petite par construction.

Ce que les chiffres disent, sans trancher le comportement par défaut :

- Dans le bâti de 1975 et après, les ponts font 27 à 43 % des pertes par l'enveloppe et multiplient le besoin de
  chauffage par 1,5 à 2,2. Le plancher intermédiaire d'un mur isolé par l'intérieur (0,92 W/m.K, sur chaque niveau)
  en fait la plus grande part, puis le refend forfaitaire des immeubles de logements.
- Seuls, ils ne rapprochent pas les logements récents de leur compteur : 0,07 à 0,12. Ajoutés à « tout », ils les
  portent de 0,47 à 0,60. Le facteur 2 de la partie 7 se réduit à 1,7 ; il ne se referme pas.
- Dans le bâti d'avant 1975, sans isolant, les ponts pèsent 3 à 12 % des pertes par l'enveloppe : peu de chose.
- Ajoutés à « tout », ils sortent du critère les 2 bureaux récents et ZJAC passe à 1,47 : 3 bâtiments sur 10 au lieu
  de 5. « Tout » empile déjà des majorants (partie 7) ; les ponts de la 3CL, eux, sont des valeurs par défaut
  conventionnelles, que la 3CL elle-même remplace par des valeurs justifiées quand on les connaît.

Les 2 immeubles décomposés en partie 7 : 2AZN, 620 W/K de ponts, 43 % des pertes par l'enveloppe (816 W/K de parois
et baies), 11 % de toutes les pertes de l'année, besoin de chauffage de 11 852 à 25 243 kWh ; LVTH (hors sous-banc,
joué seul avec g et 84 logements, le 10/12/2026), 968 W/K de ponts, 34 % des pertes par l'enveloppe (1 904 W/K de
parois et baies), 11 % de toutes les pertes de l'année, besoin de 9 674 à 21 501 kWh. Pour LVTH, le refend forfaitaire
en fait plus de la moitié (525 W/K) : 2 × 4,0 m × (84 − 4), avec une hauteur d'étage de 4,0 m déduite de la hauteur
BD TOPO, plancher compris, plus grande qu'une hauteur sous plafond ; c'est un doute sur ce chiffre. Parois et ponts
du modèle font alors 2 873 W/K, du même ordre que les 2 852 W/K de murs et de ponts que donne son DPE (partie 7), qui
ne comptent pourtant ni toit, ni plancher, ni baies : les 2 ne se comparent pas terme à terme.

Corrigé le 10/12/2026, après ce passage : la longueur du refend prend la hauteur sous plafond, celle de la pièce du
modèle moins l'épaisseur du plancher du modèle (20 cm [H], `rayflect.hypotheses`) ; la 3CL n'en donne pas par défaut.
Pour LVTH : 2 × 3,80 m × (84 − 4) = 608 m au lieu de 640, refend 499 W/K au lieu de 525, ponts 942 W/K au lieu de 968
(33 % des pertes par l'enveloppe au lieu de 34) [D]. Les tableaux ci-dessus sont ceux d'avant la correction : g et
« tout + g » n'ont pas été rejoués ; le refend des immeubles de logements y est surestimé de 0,2 m sur la hauteur
d'étage du modèle (5 % pour LVTH).

### Les ponts par défaut, et la base de ce banc (10/12/2026)

Depuis le 10/12/2026, Rayflect compte les ponts thermiques dans toute étude ; `ponts_thermiques = false` rend l'ancien
calcul, aux fichiers d'entrée identiques (empreinte des fichiers d'entrée d'EnergyPlus de 76 scénarios, avant et après).
La base de ce banc, et les variantes a à f, passent `ponts_thermiques = false` explicitement
(`verification/consommations_mesurees.py`) : le tableau de la partie 6 et celui de la partie 7 gardent leur sens, celui
du premier passage, sans ponts. Seules g et « tout + g » les comptent.

### Rejouer les variantes

    python verification/consommations_mesurees_variantes.py

Il lit la base dans `verification/sorties/consommations_mesurees/resultats.json`, reprend les calculs déjà faits
(`calculs.json`), et écrit `tableau.txt` et `resultats.json` dans `verification/sorties/consommations_mesurees_variantes/`.

## 9. Les 3 pistes du ticket 7 : le plan, écrit avant de jouer (10/12/2026)

Ticket 7 : les logements de 1975 et après restent 2 fois sous le gaz relevé. Cette partie mesure 3 pistes que les
parties 7 et 8 n'ont pas jouées. C'est une mesure, pas un réglage : aucune valeur de Rayflect ne change, aucune ne se
choisit d'après son effet, et « cette piste n'explique rien » est un résultat. Le script est
`verification/consommations_mesurees_compteur.py`. Les déclarations ci-dessous ne se retouchent pas après le
résultat ; une remarque venue après se date à côté.

### Le point de départ, rejoué sur main avant ce plan

- **La base se rejoue à l'identique.** Sur main (ponts thermiques par défaut depuis le 10/12/2026), le banc passe
  `ponts_thermiques = false` (partie 8) : XM9M, LVTH et TNAL, rejoués le 10/12/2026, rendent au kWh près le besoin
  du premier passage (22 495, 9 674 et 1 068 kWh). Les chiffres du ticket, médiane 0,44 et 20 % dans le critère,
  sont donc ceux de main pour la base.
- **Les 2 calculs que main change** se rejouent sur main, sans rien d'autre de neuf : g (les ponts de la 3CL, c'est-à-
  dire Rayflect tel qu'il se lance aujourd'hui) pour les 8 logements de 1975 et après, et « tout + g » pour les 3 du
  sous-banc (XM9M, 2AZN, V2FK). Ils ont changé depuis la partie 8 : la longueur du refend prend la hauteur sous
  plafond (partie 8, correction du 10/12/2026). Le 0,60 du ticket est d'avant cette correction.

Chaque piste se lit sur 3 jeux de calculs, sans nouveau calcul de Rayflect : **base** (sans ponts, les 15 logements),
**g** (le défaut d'aujourd'hui, les 8 logements récents) et **tout + g** (les 3 récents du sous-banc, le majorant de la
partie 8). Les 7 logements d'avant 1975 servent de **témoin** : une piste qui relève les récents ET les anciens de la
même part n'explique pas ce qui est propre aux récents.

**Comment se dit la part expliquée.** Sur la médiane du rapport des logements récents, r0 avant la piste, r1 après :
part = ln(r1 / r0) / ln(1 / r0). 0 % : rien ; 100 % : l'écart au compteur est refermé ; négatif : la piste
l'agrandit. Le critère, écrit ici : **une piste explique quelque chose** si elle déplace la médiane des récents d'au
moins 10 % (|ln(r1 / r0)| ≥ ln 1,1) ; **elle explique ce qui est propre aux récents** si, en plus, l'écart entre la
médiane des récents et celle du témoin se réduit d'au moins 10 %.

### Piste 1 : l'eau chaude collective et sa boucle, au retrait de la 3CL

Aujourd'hui (partie 4, amendement) : retrait de 25 kWh PCS par m² habitable [H], fourchette 15 à 40, ni lu ni
calibré. La piste le remplace, pour les immeubles dont le DPE dit l'eau chaude collective au gaz, par la
consommation d'eau chaude conventionnelle de la 3CL-DPE 2021, lue dans la version consolidée d'octobre 2021 (annexe 1
de l'arrêté du 31 mars 2021, `consolide_annexe_1_arrete_du_31_03_2021_relatif_aux_methodes_et_procedures_applicables.pdf`,
rt-re-batiment.developpement-durable.gouv.fr, lue le 10/12/2026) :

| Terme | Valeur | Origine |
|---|---|---|
| Besoin Becs | 1,163 × Nadeq × 56 × Σ (40 − Tefs) × njj, en Wh ; Nadeq des logements collectifs par la surface habitable moyenne (Sh / logements) | [S] §11.1, p. 71 et 72 ; Sh du DPE [S], logements de la BDNB [S] |
| Eau froide Tefs | zone H2c (Gironde), altitude ≤ 400 m, mois par mois | [S] §18.2, p. 123 |
| Rendement de distribution Rd | 0,55 : « réseau collectif isolé sans traçage », pièces contiguës | [S] §11.5.2, p. 74 ; [H] la ligne (le DPE de la BDNB ne dit pas l'isolation de la boucle) |
| Génération et stockage Rg × Rs | production mixte par la chaudière du chauffage : 1 / (1/Rpn + (1 790 × QP0 + Qg,w) / Becs) | [S] §14.1.2, p. 94 |
| Rpn, QP0 | chaudière gaz du DPE (condensation, standard, basse température), de l'année de construction, Pn [H] 60 W par m² habitable | [S] §13.2.2, p. 86 ; [H] Pn et l'âge de la chaudière |
| Stockage Qg,w | 67 662 × Vs^0,55 Wh, Vs [H] 25 litres par logement | [S] §11.6.1, p. 74 ; [H] Vs |
| Consommation | Cecs = Becs / (Rd × Rg × Rs), en kWh PCI, × 1,11 (`energie.PCS_SUR_PCI_DU_GAZ`) en kWh PCS | |

Fourchette, lue dans les mêmes tableaux : **basse** (moins de retrait) Rd 0,83, « isolé avec traçage » ; **haute** Rd
0,28, « réseau collectif non isolé », et le comportement « dépensier » de 79 litres par jour au lieu de 56 (§11.1,
p. 71). Le central est celui qui se juge ; la même ligne de Rd sert à toutes les périodes, pour ne rien choisir
d'après l'effet.

Ce qu'on en attend, calculé à la main avant de jouer pour 2AZN (27 logements, 1 878 m²) : Becs 31 MWh, soit 17 kWh
par m² habitable ; Rd × Rg × Rs de l'ordre de 0,42 ; un retrait de l'ordre de 45 kWh PCS par m², au lieu de 25. La part
chauffage du compteur baisse d'environ 14 %, le rapport des récents monte d'autant, de 0,07 à 0,08 en base, de 0,60
à 0,70 environ en « tout + g ». **Attendu : explique quelque chose (plus de 10 %), loin de refermer l'écart** ; seule
la borne haute (boucle non isolée et usage dépensier, plus de 100 kWh PCS par m²) pourrait le refermer, et elle
relèverait aussi le témoin. Le sens est rappelé : plus d'eau chaude retirée du compteur, moins de chauffage mesuré,
donc un rapport calculé / mesuré qui MONTE.

Ce que la piste ne compte pas, et qui jouerait dans l'autre sens : la part des pertes de boucle qui chauffe le
bâtiment en hiver (une boucle en volume chauffé est un apport) ; Rayflect ne la connaît pas, son besoin de chauffage
en serait encore plus petit.

### Piste 2 : le point de livraison sert-il un autre bâtiment ?

Avec les données enregistrées (export BDNB 2026-02-a du département 33, déjà lu par l'extraction) et le fichier
d'adresses du SDES de 2020 (piste 3), chaque logement du banc se classe, par une règle écrite ici :

- **R1, l'adresse** : l'adresse du point de livraison (la ligne résidentielle du fichier du SDES de 2020 dont
  l'identifiant BAN est une adresse du groupe BDNB, et dont la consommation est celle du banc à 1 % près) n'est
  rattachée, dans la BDNB, à aucun autre groupe de bâtiments.
- **R2, la parcelle** : aucun autre groupe de bâtiments qui partage une parcelle avec lui n'a de logements (fichiers
  fonciers, au moins 1) sans relevé de gaz résidentiel à lui en 2020 (un tel voisin peut être chauffé par la même
  chaufferie).
- **Sûr** : R1 et R2. **Douteux** : l'un des 2 manque, ou la ligne du SDES ne se retrouve pas.

Rapportés, non jugés, pour chaque bâtiment : le gaz par logement et par m² habitable, le rapport relevé / DPE (déjà
dans le banc), les logements des fichiers fonciers contre ceux du RPLS quand le bâtiment y est. Ce qu'on en attend :
si l'écart venait d'un compteur qui sert plus que le bâtiment, les récents sûrs auraient un rapport nettement plus
proche de 1 que les douteux. **La piste explique quelque chose** si la médiane des récents sûrs dépasse de 25 % au
moins celle de tous les récents ; avec moins de 3 récents sûrs, elle n'est pas jugée. Attendu : rien de net (le
contrôle de périmètre de la partie 2 a déjà écarté les compteurs hors de 1/3 à 3 fois le DPE).

### Piste 3 : l'année 2020

Le banc joue la météo réelle de 2020 (ERA5, partie 4) : la rigueur de l'hiver est déjà dans le calcul. Reste
l'occupation : 2 confinements (du 17 mars au 11 mai, du 30 octobre au 15 décembre 2020), plus de présence, donc plus de
chauffage et d'eau chaude, que Rayflect, avec ses horaires ordinaires, ne voit pas.

La source est celle d'où vient le compteur du banc : les données locales de consommation de gaz à l'adresse du SDES
(jeu « Données locales de consommation d'électricité et de gaz naturel et de chaleur et de froid - adresse (à partir
de 2018) », fichiers gaz de 2018 à 2025, Licence Ouverte), lues par l'API du catalogue du SDES, une requête par
commune et par année, filtrée sur le nom de la commune. Les lignes se rattachent aux bâtiments du banc par
l'identifiant BAN de l'adresse retrouvée en 2020 (piste 2). Les fichiers téléchargés contiennent des adresses : ils
restent dans `verification/sorties/`, hors du dépôt ; rien de ce qui s'écrit ici ne nomme une adresse.

- **3a, 2020 contre les autres années.** Pour chaque immeuble, le gaz de chaque année, sa part chauffage (moins le
  retrait central de la partie 4) ramenée aux degrés-jours de 2020 (base 18 °C, températures moyennes journalières
  d'ERA5 par Open-Meteo au point de Bordeaux du banc, une seule requête), et le rapport de 2020 à la moyenne de 2018,
  2019 et 2021 corrigées. 2022 et après sont rapportées à part : la hausse des prix et la sobriété de l'hiver 2022-2023
  y baissent les consignes.
- **3b, la signature.** Pour chaque immeuble qui a au moins 4 années, la droite gaz = a + b × degrés-jours, sur
  2018 à 2021 puis sur toutes les années : l'ordonnée a, par m² habitable, est la part du compteur qui ne suit pas le
  froid (eau chaude, boucle, pertes fixes) ; elle se compare au retrait de la partie 4 et à celui de la piste 1.
  Rapportée, non jugée : 4 à 8 points par droite.
- Ce qu'on en attend : 2020 au plus 5 à 10 % au-dessus des autres années corrigées. **La piste explique quelque
  chose** si le gaz de 2020 dépasse de 10 % au moins la moyenne des années voisines corrigées, médiane des récents.
  Jouer une autre année dans Rayflect n'est pas prévu : si 2020 n'est pas exceptionnelle au compteur, il n'y a rien à
  rejouer.

**Note du 10/12/2026, écrite après le plan et AVANT tout résultat des pistes 2 et 3.** Le téléchargement des fichiers
du SDES (`--telecharger`) a été refusé par le poste qui faisait tourner le banc : la piste 3 n'est pas jouée (le
script est prêt, sa commande est dans « Rejouer les pistes »), et R1 ne peut pas se lire comme déclaré. R1 se lit donc
**à défaut** sur la BDNB seule : aucune des adresses du groupe n'est rattachée à un autre groupe de bâtiments (plus
strict que R1, qui ne regarde que l'adresse du point de livraison). Les classements « sûr / douteux » qui suivent sont
ceux de cette règle à défaut ; ceux de la règle déclarée restent à faire, avec le fichier de 2020.

**Ajout du 10/12/2026, avant résultat : un 2e département, l'extraction seule.** L'export BDNB d'autres départements
est disponible sur le poste ; l'extraction ne prend que son chemin en paramètre. Elle est lancée, sans aucun calcul de
Rayflect, sur la Loire-Atlantique (44, climat océanique comme la Gironde), dans un fichier à part (pas `banc.json`).
Ce qu'on en lit, rien d'autre : combien de logements le tirage retient, et le rapport relevé / DPE (le contrôle de
périmètre de la partie 2) des logements de 1975 et après contre ceux d'avant. Ce qu'on en attend : si le compteur des
immeubles récents de Gironde porte plus que le bâtiment, le relevé y dépasse le DPE plus que pour les anciens ; voir si
c'est aussi le cas en 44. Ce n'est pas le rapport calculé / mesuré : celui-ci demande les 3 heures de calcul du banc.

### Les résultats des pistes (10/12/2026)

**Le point de départ sur main.** La base se rejoue au kWh près (plus haut). Rejoués sur main, 11 calculs, 2 à la fois,
sans échec : g sur les 8 logements récents (de 11 s à 22 min chacun), « tout + g » sur les 3 du sous-banc ; la
correction du refend baisse leur besoin de 1 à 2 % (LVTH 21 501 à 21 176 kWh, XM9M 114 661 à 114 507). Médiane du
rapport des logements de 1975 et après :

| Jeu de calculs | Récents | Témoin, avant 1975 |
|---|---|---|
| base, sans ponts (le chiffre du ticket) | 0,08 (8) | 0,64 (7) |
| g, Rayflect par défaut aujourd'hui | 0,16 (8) | non rejoué |
| « tout + g », le majorant de la partie 8 | 0,59 (3), 0,60 avant la correction du refend | non rejoué |

Avec les ponts par défaut, aucun des 8 logements récents n'entre dans le critère (de 0,11 à 0,52) ; l'écart à leur
compteur reste d'un facteur 6.

**Piste 1, l'eau chaude de la 3CL.** Retrait central de 41 à 81 kWh PCS par m² habitable selon l'immeuble, au lieu de
25 : 14 à 32 kWh/m² de besoin (plus par m² dans les petits logements, où la 3CL compte plus d'occupants par m²), divisé
par Rd 0,55 et Rg × Rs de 0,65 à 0,90. Il fait de 15 à 87 % du gaz relevé : 87 % pour F4MS (202 logements de 25 m²),
69 % pour VJUA (296 de 26 m²).

| Jeu | Récents, retrait de la partie 4 | Basse (Rd 0,83) | Centrale (Rd 0,55) | Haute (Rd 0,28, dépensier) | Part expliquée, centrale |
|---|---|---|---|---|---|
| base | 0,08 | 0,10 | 0,12 | infini | 16 % |
| g | 0,16 | 0,20 | 0,25 | infini | 25 % |
| « tout + g » | 0,59 | 0,60 | 0,67 | 1,48 | 23 % |
| témoin, base | 0,64 | 0,73 | 0,83 | 1,32 | |

- **Elle explique quelque chose** (plus de 10 % dans les 3 jeux), **pas ce qui est propre aux récents** : le témoin monte
  presque autant (0,64 à 0,83), l'écart entre récents et anciens ne se réduit que de 7 % (critère : 10 %).
- **La borne haute est contredite par les compteurs eux-mêmes** : une boucle non isolée et un usage dépensier
  retireraient plus que tout le gaz relevé dans 8 immeubles sur 13 (rapport infini). Le compteur borne donc le poids de
  l'eau chaude : pour la plupart de ces immeubles, Rd 0,28 n'est pas possible.
- La part expliquée dépend beaucoup de l'immeuble : de 0,34 à 1,91 pour F4MS (où le retrait central fait 87 % du gaz),
  de 0,07 à 0,08 pour XM9M (19 %).

**Piste 2, le rattachement (règle à défaut, note plus haut).** 4 logements récents sûrs (F4MS, VJUA, XM9M, Z231), 4
douteux (2AZN, LVTH, MCGV, V2FK : un groupe voisin de 18 à 90 logements sur la même parcelle, sans relevé de gaz à lui ;
V2FK partage aussi une adresse). Médiane des récents : base 0,09 sûrs contre 0,07 douteux (0,08 tous) ; g 0,19 contre
0,13 (0,16 tous, +19 %, sous les 25 % du critère). **La piste n'explique rien de net** : les sûrs ne sont pas plus
proches de leur compteur. Rapporté, non jugé : si les 4 douteux chauffaient aussi leur voisin, leur gaz par logement
tomberait de 3 800 à 11 600 kWh à 2 500 à 4 800, et leur rapport serait multiplié par 1,2 (LVTH) à 2,4 (2AZN) ; XM9M,
sûr, relève 14 050 kWh par logement et 234 kWh PCS par m² habitable, pour un immeuble de 2012. Ni les logements du
RPLS (les mêmes que les fichiers fonciers, à 1 près, pour les 3 récents qui y sont) ni le rapport relevé / DPE ne séparent les sûrs
des douteux.

**Piste 3, l'année 2020 : non jouée.** Le téléchargement a été refusé sur le poste. Le script est prêt (commande plus
bas). Ce qui se sait sans lui : la météo réelle de 2020 est déjà dans le calcul ; le seul effet manquant est
l'occupation des confinements. Dans la BDNB de la Gironde, les 15 immeubles n'ont de relevé qu'en 2020 (la table des
données locales n'y porte pas d'autre année pour eux) ; le SDES publie le gaz à l'adresse de 2018 à 2025.

**Le 2e département, extraction seule.** La Loire-Atlantique donne aussi 15 logements (8 récents, 7 anciens), avec des
relevés de 2018 à 2024. Rapport relevé / DPE, médiane : récents 0,51, anciens 0,70 ; en Gironde, récents 1,04,
anciens 0,66. En Gironde, le compteur des immeubles récents dépasse leur DPE ; en Loire-Atlantique, il en fait la
moitié, comme l'attendent les anciens des 2 départements. Les récents de la Gironde ont donc un compteur haut, pas
seulement un calcul bas ; ce n'est pas encore un rapport calculé / mesuré (3 heures de calcul, non jouées).

### Ce que les pistes expliquent

| Piste | Attendu | Obtenu | Part de l'écart des récents expliquée |
|---|---|---|---|
| Départ : ponts par défaut (g) | | 0,08 → 0,16 | 26 % (base → g) |
| 1, eau chaude de la 3CL, centrale | plus de 10 %, loin de refermer | 0,08 → 0,12 ; 0,16 → 0,25 ; 0,59 → 0,67 | 16 à 25 %, autant pour le témoin |
| 1, borne haute | refermerait, et relèverait le témoin | infini pour 8 immeubles sur 13 | exclue par les compteurs |
| 2, rattachement sûr ou douteux (à défaut) | rien de net | sûrs 0,09 et 0,19, tous 0,08 et 0,16 | non significatif (sous 25 %) |
| 3, année 2020 | 5 à 10 % | non jouée | inconnue |

**Ce qui reste inexpliqué.** Toutes causes ensemble, ponts et eau chaude de la 3CL compris, les 3 logements récents du
sous-banc sont à 0,67 : 2/3 du gaz relevé. Avec Rayflect tel qu'il se lance (g) et l'eau chaude de la 3CL, les 8 sont
à 0,25 : un facteur 4. Ni le retrait de l'eau chaude, ni le rattachement ne le referment ; l'année 2020 n'est pas
mesurée. Le relevé / DPE de la Loire-Atlantique dit que les compteurs des immeubles récents de Gironde sont hauts
pour leur DPE ; la cause n'est pas trouvée (occupation, réglage des chaufferies, périmètre, échantillon de 8).

**Ce que le lecteur doit en retenir, pour un logement récent chauffé par une chaufferie collective.** Le gaz de la
chaufferie n'est pas le chauffage : l'eau chaude et sa boucle en font de 19 à 87 % selon la taille des logements (3CL,
boucle isolée), et le chauffage seul en est la petite différence. Rayflect, avec ses valeurs par défaut, calcule un
besoin de chauffage de 4 à 6 fois plus petit que ce que le compteur laisse au chauffage : son chiffre absolu ne se
compare pas à une facture de chaufferie, même corrigée de l'eau chaude. Comparer des scénarios entre eux reste son
usage.

### Ce qui aiderait (non joué)

- **Une source ouverte de chauffage seul** : aucune trouvée. Le fichier à l'adresse du SDES ne sépare pas les usages ;
  les relevés de répartiteurs de frais de chauffage ne sont pas publics, à notre connaissance (non cherché au-delà).
  Le substitut ouvert est la signature de la piste 3 (plusieurs années, la part qui suit le froid contre celle qui n'en
  dépend pas), dès que les fichiers 2018 à 2025 sont là.
- **Un 2e département** : l'export BDNB en paramètre suffit à l'extraction (quelques minutes) ; le calcul des 30
  bâtiments demande environ 3 heures, 2 calculs à la fois, et la météo réelle d'Open-Meteo ; la zone d'eau froide
  de la piste 1 (H2c) se changerait (H2b en Loire-Atlantique). Non joué : plus de 30 minutes.

### Rejouer les pistes

    python verification/consommations_mesurees_compteur.py --depart <dossier court>    # g et tout + g sur main, 1 h environ
    python verification/consommations_mesurees_compteur.py --bdnb open_data_millesime_2026-02-a_dep33_csv.zip
    python verification/consommations_mesurees_compteur.py --telecharger              # SDES 2018 à 2025, degrés-jours : NON LANCÉ
    python verification/consommations_mesurees_compteur.py

La dernière commande écrit `tableau.txt` et `resultats.json` dans `verification/sorties/consommations_mesurees_compteur/` ;
avec les fichiers du SDES, elle joue aussi R1 tel que déclaré et la piste 3.

## 10. Un 2e département, la Loire-Atlantique : le plan, écrit avant le premier calcul (10/12/2026)

Question : l'écart des logements de 1975 et après (0,08 en base, 0,16 avec les ponts par défaut) est-il le même en
Loire-Atlantique ? Alors il vient du calcul ou de la méthode du banc. Ou est-il propre à la Gironde ? Alors il vient de
ses compteurs ou de son tirage. Accord du propriétaire pour cette mesure (environ 3 heures de calcul). Rien ne change
dans Rayflect ni dans les règles du banc.

**Le tirage.** Les parties 2 et 3 à la lettre, sur l'export BDNB 2026-02-a du département 44 (même script, l'export en
paramètre), écrit dans `banc_44.json` à côté de `banc.json`, avec les mêmes garanties (aucune donnée personnelle).
Il a été extrait avant ce plan (partie 9, « Le 2e département, extraction seule ») ; seul le rapport relevé / DPE en a
été lu, aucun calcul. Ce qui diffère de la Gironde, lu dans l'extrait :

- 15 logements (7 d'avant 1975, 8 de 1975 et après : les mêmes nombres qu'en Gironde) ; 15 bureaux, mais 1 seul
  d'avant 1975 (8 en Gironde) : la case « bureaux d'avant 1975 » n'est pas comparable, les bureaux se rapportent
  ensemble et sur les 14 récents.
- Les relevés des logements sont de 2018 à 2024 (tous de 2020 en Gironde) ; chacun est calculé sur la météo réelle de
  son année, comme en Gironde.
- La zone d'eau froide de la 3CL est H2b (H2c en Gironde) ; 4 logements ont l'eau chaude individuelle (2 en Gironde) :
  aucun retrait pour eux, comme en partie 4.
- 2 bâtiments ont une année du cadastre que leur DPE contredit (NFSL, BC8Q) ; l'année du cadastre est gardée, comme en
  Gironde.

**Ce qui est joué.** 3 jeux, les mêmes qu'en Gironde, pour pouvoir les poser côte à côte :

1. **base** : `verification/consommations_mesurees.py` tel quel sur les 30 bâtiments (sans ponts thermiques, la base de
   la Gironde, partie 6), 2 calculs à la fois ;
2. **g, réglages d'aujourd'hui** (ponts thermiques de la 3CL comptés) sur les 8 logements de 1975 et après, comme en
   partie 9 pour la Gironde (g n'y a été joué que sur eux et sur le sous-banc) ;
3. **l'eau chaude 3CL centrale** par-dessus (partie 9, piste 1, avec Tefs H2b lue dans le même tableau, §18.2, p. 123),
   sans nouveau calcul.

Météo : l'année réelle du relevé, téléchargée comme en Gironde (ERA5 par Open-Meteo, en-tête de l'année type par
PVGIS). Si le téléchargement est refusé, rien n'est contourné : le calcul s'arrête et le repli (l'année type) se
déclarerait d'abord ici.

**Ce qu'on en attend.** Le rapport relevé / DPE des logements récents vaut 0,51 en Loire-Atlantique et 1,04 en Gironde
(anciens : 0,70 et 0,66). Si Rayflect calcule pour eux à peu près le même besoin par m² dans les 2 départements, le
rapport calculé / mesuré des récents y sera environ 2 fois celui de la Gironde (de l'ordre de 0,15 en base), encore
loin de 1.

**Le critère, écrit ici.** Sur la médiane du rapport (base, retrait de la partie 4) :

- r44 et r33 les médianes des logements de 1975 et après ; q44 et q33 le quotient « médiane des récents / médiane des
  anciens » de chaque département (0,08 / 0,64 = 0,13 en Gironde).
- **Même écart** (il vient du calcul ou de la méthode) : r44 entre r33 / 1,5 et r33 × 1,5, ET q44 entre q33 / 1,5 et
  q33 × 1,5.
- **Propre à la Gironde** (il vient des compteurs ou du tirage) : r44 ≥ 1,5 × r33 ET q44 ≥ 1,5 × q33, et r44 reste
  pourtant sous 2/3 : une partie de l'écart est girondine, le reste commun ; s'il dépasse 2/3, l'écart est girondin
  pour l'essentiel.
- Sinon : indécis, dit tel quel.

Le même critère se lit, à titre de contrôle, sur g (récents seuls : r44 contre 0,16) et avec l'eau chaude 3CL
centrale. Les bureaux se rapportent, non jugés. Le critère de la partie 5 (C1, C2) est rapporté pour la Loire-Atlantique,
sans changer de seuils.

### Les résultats de la Loire-Atlantique (10/12/2026, après le plan ci-dessus)

Joué comme déclaré, sans écart au plan : base sur les 30 bâtiments (environ 3 heures, 2 calculs à la fois, aucun
échec), g sur les 8 logements récents (1 à 29 minutes chacun), eau chaude 3CL par-dessus. La météo réelle des années
2018 à 2025 s'est téléchargée sans refus : aucun repli sur l'année type. Rapport calculé / mesuré, médiane (nombre de
bâtiments, nombre dans le critère) :

| case                                  | Gironde      | Loire-Atlantique |
|---------------------------------------|--------------|------------------|
| logements d'avant 1975 (base)         | 0,64 (7, 3)  | 0,86 (7, 6)      |
| logements de 1975 et après (base)     | 0,08 (8, 0)  | 0,46 (8, 2)      |
| bureaux d'avant 1975 (base)           | 1,48 (8, 3)  | 2,22 (1, 0)      |
| bureaux de 1975 et après (base)       | 0,33 (7, 0)  | 0,91 (14, 2)     |
| bureaux (base)                        | 0,61 (15, 3) | 1,27 (15, 2)     |
| ensemble (base)                       | 0,44 (30, 6) | 0,72 (30, 10)    |
| récents, g                            | 0,16         | 0,61             |
| récents, g et eau chaude 3CL centrale | 0,25         | 0,99             |
| récents, base et eau chaude centrale  | 0,12         | 0,75             |
| anciens, base et eau chaude centrale  | 0,83         | 0,95             |
| relevé / DPE, logements récents       | 1,04         | 0,51             |
| relevé / DPE, logements anciens       | 0,66         | 0,70             |

En Loire-Atlantique, la partie 5 donne : ensemble 0,72, C1 non tenu, 33 % dans le critère, C2 non tenu ; logements
0,69, 53 % dans le critère (C2 tenu, C1 non tenu) ; bureaux 1,27, 13 % dans le critère. 2 bureaux ont un relevé nul
(rapport infini), comme en Gironde.

**Le critère de la partie 10.** r33 = 0,083, r44 = 0,46 ; q33 = 0,13, q44 = 0,53. r44 vaut 5,5 fois r33 et q44 4 fois
q33 : l'écart n'est pas le même dans les 2 départements. r44 reste sous 2/3 : verdict déclaré **« en partie propre à
la Gironde, le reste commun »**. Le contrôle sur g dit la même chose (0,61 contre 0,16).

**Ce que le verdict veut dire, lu dans les chiffres [D].** Médiane par m² habitable des logements récents : en
Gironde, 9 kWh calculés pour 104 relevés ; en Loire-Atlantique, 29 calculés pour 64 relevés (anciens : 94 pour 113,
et 103 pour 100). La part girondine vient donc des 2 côtés à la fois : un relevé plus haut pour des immeubles récents
(relevé / DPE 1,04 contre 0,51) et un besoin calculé 3 fois plus bas pour les immeubles tirés. 8 immeubles par case
ne disent pas lequel des 2 tient au tirage. La part commune demeure : dans les 2 départements, les récents sont
calculés à environ la moitié de ce que donnent les anciens rapportés au compteur (q 0,13 et 0,53, jamais près de 1).
L'eau chaude 3CL centrale en comble l'essentiel en Loire-Atlantique (0,46 à 0,75 en base, 0,61 à 0,99 avec g) mais
relève aussi les anciens (0,86 à 0,95) ; en Gironde elle n'en comblait qu'un quart.

**Ce qui n'a pas été joué.** « tout + g » (le sous-banc n'existe qu'en Gironde) ; les pistes 2 et 3 (fichiers du SDES
non téléchargés). Les bureaux d'avant 1975 ne se comparent pas (1 seul en Loire-Atlantique).

**Doutes.** 8 immeubles par case : 1 ou 2 immeubles déplacent la médiane (en Loire-Atlantique, de 0,45 à 0,47 au
centre). Les relevés de Loire-Atlantique s'étalent de 2018 à 2024 (tous de 2020 en Gironde), ce qui mêle la piste 3 à
la comparaison. NFSL est gardé avec l'année 1900 du cadastre que son DPE contredit.

Rejouer :

    python verification/consommations_mesurees.py <sortie courte> --banc verification/consommations_mesurees/banc_44.json
    python verification/consommations_mesurees_compteur.py --banc verification/consommations_mesurees/banc_44.json --depart <sortie courte>
    python verification/consommations_mesurees_compteur.py --banc verification/consommations_mesurees/banc_44.json
    python verification/consommations_mesurees_compteur.py --comparer

La dernière commande lit les résultats de la base copiés dans `verification/sorties/consommations_mesurees_44/` et
écrit `verification/sorties/consommations_mesurees_departements.json`.

## 11. Les 60 bâtiments rejoués avec les réglages de la 0.7.0 (24/12/2026)

Mêmes fiches, mêmes compteurs, mêmes critères ; rien n'a été réglé d'après les résultats. Ce qui a changé dans Rayflect
depuis les parties 6 à 10, et qui touche ces calculs : le plancher entre niveaux conduit la chaleur (13/12/2026) et le
plancher sur terre-plein prend le Ue de la 3CL contre la loi `air_amorti` (19/12/2026). Leurs effets ne sont pas séparés
ici. 190 calculs, 4 à la fois, environ 7 heures, aucun échec : base et g sur les 30 bâtiments de chaque département,
les variantes a, b, c, d, f, « tout » et « tout + g » sur le sous-banc de 10 (e se déduit de la base). C'est la première
fois que g, Rayflect tel qu'il se lance, est joué sur tous les bâtiments ; il ne l'était que sur les logements récents
et le sous-banc.

**Mis à jour le 29/12/2026 pour la 0.7.1** : après 2012, les ponts thermiques sont bornés par la RT2012 ou la RE2020
(`rayflect.ponts_thermiques`, PLAFONDS). Les 7 bâtiments d'après 2012 sont rejoués en g, et 2 en « tout + g » ; leur
besoin baisse de 5 à 21 % en g. Les tableaux ci-dessous en tiennent compte. Aucune médiane d'ensemble ni aucune part
dans le critère ne change ; ces bâtiments, déjà calculés trop bas, s'éloignent un peu plus de leur compteur.

Rapport calculé / mesuré [M] :

| Département | Jeu | Groupe | Médiane (C1 : 0,80 à 1,25) | Quartiles | Dans le critère (C2 : 50 %) |
|---|---|---|---|---|---|
| Gironde | base, sans ponts | ensemble (30) | 0,45 | 0,19 et 1,22 | 20 % |
| | | logements (15) | 0,34 | 0,08 et 0,55 | 20 % |
| | | bureaux (15) | 0,62 | 0,35 et 1,54 | 20 % |
| Gironde | **g, réglages par défaut** | **ensemble (30)** | **0,53** | 0,29 et 1,32 | **27 %** |
| | | logements (15) | 0,48 | 0,16 et 0,62 | 27 % |
| | | bureaux (15) | 0,69 | 0,43 et 1,58 | 27 % |
| Loire-Atlantique | base, sans ponts | ensemble (30) | 0,73 | 0,44 et 1,43 | 33 % |
| | | logements (15) | 0,71 | 0,47 et 0,90 | 53 % |
| | | bureaux (15) | 1,34 | 0,43 et 2,78 | 13 % |
| Loire-Atlantique | **g, réglages par défaut** | **ensemble (30)** | **0,90** | 0,57 et 1,59 | **30 %** |
| | | logements (15) | 0,85 | 0,59 et 1,13 | 47 % |
| | | bureaux (15) | 1,45 | 0,50 et 3,20 | 13 % |

**Le banc ne tient pas**, dans aucun des 2 départements : C1 et C2 sont manqués en Gironde ; en Loire-Atlantique, avec
g, C1 est tenu (0,90) et C2 manqué (30 %). Une médiane proche de 1 n'y dit pas que les bâtiments sont justes un par
un : des écarts vers le bas et vers le haut s'y compensent. 2 bureaux de Loire-Atlantique ont un relevé nul (rapport
infini), comptés comme les plus grands rapports.

Par période, médiane (nombre de bâtiments, nombre dans le critère) :

| Case | Gironde, base | Gironde, g | Loire-Atlantique, base | Loire-Atlantique, g |
|---|---|---|---|---|
| logements d'avant 1975 | 0,64 (7, 3) | 0,72 (7, 4) | 0,87 (7, 6) | 0,98 (7, 5) |
| logements de 1975 et après | 0,08 (8, 0) | 0,16 (8, 0) | 0,47 (8, 2) | 0,62 (8, 2) |
| bureaux d'avant 1975 | 1,54 (8, 3) | 1,58 (8, 3) | 2,30 (1, 0) | 2,36 (1, 0) |
| bureaux de 1975 et après | 0,34 (7, 0) | 0,42 (7, 1) | 0,98 (14, 2) | 1,09 (14, 2) |
| logements d'avant 1975, eau chaude 3CL centrale | 0,83 (7, 3) | 0,90 (7, 3) | 0,96 (7, 4) | 1,08 (7, 4) |
| logements de 1975 et après, eau chaude 3CL centrale | 0,13 (8, 0) | 0,25 (8, 0) | 0,77 (8, 2) | 1,02 (8, 3) |

### Ce que le nouveau calcul change, et ne change pas

- **La base bouge peu** : l'ensemble passe de 0,44 à 0,45 en Gironde et de 0,72 à 0,73 en Loire-Atlantique. Les 2
  corrections de décembre ne sont pas la cause de l'écart au compteur. Les bureaux montent un peu plus que les
  logements (0,61 à 0,62 et 1,27 à 1,34), ce qui éloigne ceux d'avant 1975, déjà surestimés (1,48 à 1,54 en Gironde).
- **Les ponts thermiques pèsent davantage** : de la base à g, l'ensemble gagne 0,08 en Gironde et 0,17 en
  Loire-Atlantique. Ils doublent presque le rapport des logements récents de Gironde (0,08 à 0,16), sans en faire
  entrer un seul dans le critère.
- **Le constat principal reste** : l'écart suit la période de construction. Les logements de 1975 et après de Gironde
  sont calculés à 1/6 de leur compteur, à 1/4 une fois l'eau chaude de la 3CL retirée.
- **Le verdict de la partie 10 reste** : r33 = 0,085 et r44 = 0,47, q33 = 0,13 et q44 = 0,54 ; r44 vaut 5,5 fois r33
  et q44 4 fois q33, r44 reste sous 2/3. L'écart est en partie propre à la Gironde, le reste commun. Le contrôle sur g
  dit la même chose (0,62 contre 0,16).

### Les variantes, sur le sous-banc de Gironde

| Variante | Logement avant 1975 (2) | Logement 1975 et après (3) | Bureau avant 1975 (3) | Bureau 1975 et après (2) | Dans le critère | Critère en parties 7 et 8 |
|---|---|---|---|---|---|---|
| base | 0,54 | 0,08 | 1,71 | 0,30 | 0 sur 10 | 0 |
| a : apports ÷ 2 | 0,64 | 0,15 | 1,81 | 0,48 | 2 sur 10 | 1 |
| b : consigne 21 °C | 0,78 | 0,14 | 2,26 | 0,49 | 3 sur 10 | 2 |
| c : air | 0,66 | 0,10 | 1,71 | 0,34 | 1 sur 10 | 1 |
| d : parois décalées d'une période | 0,26 | 0,12 | 0,99 | 0,43 | 1 sur 10 | 1 |
| e : pertes de chaufferie | 0,74 | 0,10 | 1,71 | 0,30 | 1 sur 10 | 1 |
| f : surface habitable | 0,54 | 0,08 | 1,77 | 0,39 | 1 sur 10 | 1 |
| tout ensemble | 0,97 | 0,48 | 1,51 | 1,16 | 4 sur 10 | 5 |
| g : ponts thermiques | 0,60 | 0,12 | 1,77 | 0,48 | 2 sur 10 | 1 |
| tout + g | 1,13 | 0,58 | 1,64 | 1,48 | 3 sur 10 | 3 |

Les lectures des parties 7 et 8 tiennent : aucune cause seule n'approche les logements récents de 1, et toutes
ensemble, ponts compris, les laissent à 0,58 (0,66 avec l'eau chaude 3CL centrale). « Tout ensemble » perd 1 bâtiment
parce que W8ZM passe de 1,48 à 1,51, juste au-dessus de la borne de 1,5 : à 10 bâtiments, ce compte est fragile.

**Pas rejoué** : les pistes 2 et 3 de la partie 9 (rattachement du compteur, année 2020), les ponts en W/K et leur part
dans les pertes (partie 8), et la décomposition des 2 immeubles de la partie 7.

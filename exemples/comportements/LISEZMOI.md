# Ce que font les occupants

Une solution ne donne pas un chiffre, mais une fourchette : celle des comportements de ceux qui vivent dans le
bâtiment. Cette étude joue un aléa par scénario contre le bâtiment tel quel, puis les classe.

## Le bâtiment

Celui du guide d'installation ([docs/INSTALLATION.md](../../docs/INSTALLATION.md), §4) : des bureaux de 2 niveaux à
Bordeaux, 30 × 12 m, construits entre 1975 et 1988, l'année type de PVGIS. Les puissances et les parts du fichier sont
des données d'exercice, pas des valeurs tirées d'une enquête : pour un vrai bâtiment, elles se mesurent ou se demandent.

## La rejouer

Rayflect installé, depuis la racine du dépôt :

```bash
rayflect etude exemples/comportements/etude.toml
```

14 simulations d'une année, les ombres recalculées chaque jour. Pour un premier essai, `ombres_tous_les_n_jours = 30`
va plus vite ; les chiffres du niveau 1 bougent alors de 0 à 3 °C.h.

## Ce qu'elle rend

Les chiffres de cet exemple sont ceux du calcul du 16/12/2026, EnergyPlus 25.2, avec les réglages par défaut : ponts
thermiques comptés et plancher entre niveaux qui conduit la chaleur (rayflect.ponts_thermiques, `planchers_adiabatiques`).
Pour retrouver ceux du 07/12/2026 (780 °C.h tel quel à l'étage), écrire `ponts_thermiques = false` et
`planchers_adiabatiques = true` en tête de l'étude ; pour ceux du 10/12/2026 (1204), `planchers_adiabatiques = true`
seul. Ces 2 retours n'ont pas été rejoués le 16/12/2026.

L'étage (niveau 1, sous le toit), en degrés-heures d'inconfort à la façon de la RE2020 (ordre de grandeur) et en
heures d'occupation au-dessus de 26 °C, classés par écart au bâtiment tel quel. Calculé le 16/12/2026, EnergyPlus 25.2,
ombres chaque jour.

| Scénario | Degrés-heures (°C.h) | Écart | Heures > 26 °C | Écart |
|---|---:|---:|---:|---:|
| nuits ouvertes, toutes | 321 | -190 | 386 | -108 |
| nuits ouvertes, part mesurée en canicule (50 %) | 344 | -167 | 397 | -97 |
| nuits ouvertes, part mesurée en été classique (37 %) | 355 | -156 | 403 | -91 |
| nuits ouvertes, 1 sur 2 | 384 | -127 | 423 | -71 |
| nuits ouvertes, 2 sur 7 | 430 | -81 | 446 | -48 |
| **tel quel** | **511** | 0 | **494** | 0 |
| nuits jamais ouvertes | 511 | 0 | 494 | 0 |
| en journée, même plus chaud dehors | 511 | 0 | 494 | 0 |
| un appareil le soir (2 kW, 18 h à 22 h, juin à août) | 531 | +20 | 503 | +9 |
| des machines en journée (3 kW, jours ouvrés) | 651 | +140 | 556 | +62 |
| en journée, ouvrants oscillo-battants (20 % de la baie) | 797 | +286 | 615 | +121 |
| l'après-midi seulement, s'il fait plus frais dehors | 818 | +307 | 647 | +153 |
| l'après-midi seulement, même plus chaud dehors | 839 | +328 | 648 | +154 |
| jamais ouvertes | 1374 | +863 | 753 | +259 |

## La fourchette

| | Parfait | Mesuré | Jamais |
|---|---:|---:|---:|
| La nuit, en plus de la journée (°C.h) | 321 (toutes les nuits) | 344 à 355 (50 % et 37 % des fenêtres) | 511 |

Les parts mesurées viennent du catalogue de Rayflect (`src/rayflect/comportements.py`), chacune avec sa source. Les
parts de nuit ont été mesurées en logement collectif (CSTB, RENOPTIM, 76 logements, été 2023) : sur ces bureaux, elles
sont transposées, et le compte rendu le dit.

## Ce qu'on en lit

- **Une part des fenêtres chaque nuit rend presque autant que toutes.** 37 % des fenêtres ouvertes chaque nuit
  retirent 156 °C.h, toutes en retirent 190 : la nuit, le débit qui suffit à décharger les murs est vite atteint. Ouvrir
  toutes les fenêtres 1 nuit sur 2 en retire moins (127), pour plus de fenêtres-nuits (0,5 contre 0,37) : mieux vaut un peu
  chaque nuit que tout une nuit sur deux.
- **La nuit ouverte vaut d'abord par l'assiduité.** Toutes les nuits, l'étage perd 190 °C.h ; 1 nuit sur 2 en garde
  127, 2 nuits sur 7 en garde 81. Le gain annoncé pour « nuits ouvertes » suppose qu'on y pense chaque soir.
- **Ne jamais ouvrir coûte plus que tout le reste** : 1374 °C.h, près de 3 fois (2,7) le bâtiment tel quel, qui ouvre ses
  fenêtres aux heures de bureau selon la règle de la RE2020.
- **L'idée fausse coûte peu ici.** Ouvrir l'après-midi même quand il fait plus chaud dehors ajoute 21 °C.h aux mêmes
  heures ouvertes avec une règle juste (839 contre 818). En journée, elle ne change rien à l'étage : sous
  cette météo, aucune de ses heures de bureau ne voit le dehors à plus de 3 °C au-dessus de dedans quand il fait plus de
  24 °C dedans, et la référence ouvre déjà jusqu'à 3 °C de plus dehors. Ce qui coûte, c'est de n'ouvrir que
  l'après-midi : 328 °C.h de plus que le bâtiment tel quel. Sous un été plus chaud, elle peut peser davantage, non calculé
  ici : à rejouer avec `[lieu] climat = "ete_le_plus_chaud"`.
- **Le type d'ouvrant pèse autant que le comportement.** Les mêmes fenêtres, ouvertes aux mêmes heures, mais en
  oscillo-battant (20 % de la baie, Th-BCE 2020) au lieu d'à la française (80 %) : 797 °C.h au lieu de 511.
- **Les appareils** : 736 kWh apportés l'été au soir ajoutent 20 °C.h ; 7 530 kWh de machines dans l'année en
  ajoutent 140, et retirent 2 363 kWh au chauffage (20 559 kWh tel quel, 18 196 avec les machines).

## Sous l'été le plus chaud

`ete_le_plus_chaud.toml` rejoue les nuits ouvertes sur le même bâtiment, sous l'été réel le plus chaud depuis 2000 à
Bordeaux : 2022 au 07/12/2026. Le compte rendu de la météo y trouve 14 jours de canicule, par les indicateurs
biométéorologiques de la Gironde (seuils de 2005 : 21 et 35 °C) : du 17 au 19 juin, du 15 au 19 juillet, du 8 au
13 août. L'année type n'en porte aucun. Rejoué le 16/12/2026, EnergyPlus 25.2, étage (niveau 1), comme le tableau ci-dessus.

| Scénario | Degrés-heures (°C.h) | Écart | Heures > 26 °C | Écart |
|---|---:|---:|---:|---:|
| nuits ouvertes, toutes | 996 | -511 | 651 | -138 |
| nuits ouvertes, 50 % (part mesurée en canicule) | 1071 | -436 | 663 | -126 |
| nuits ouvertes, 37 ou 50 % selon la canicule | 1102 | -405 | 669 | -120 |
| nuits ouvertes, 37 % (part mesurée en été classique) | 1111 | -396 | 669 | -120 |
| **tel quel** | **1507** | 0 | **789** | 0 |

La part qui suit la canicule se place entre les 2 parts fixes, plus près de 37 % : 14 nuits sur l'été prennent 50 %.
Rayflect repère ces canicules par les indicateurs biométéorologiques, la source par la méthode d'Ouzeau et al. [H].

## La fourchette des occupants, pour chaque scénario

`fourchette.toml` ne dit rien du comportement dans ses scénarios : la clé `fourchette_des_occupants = true` (ou
`rayflect etude etude.toml --fourchette`, pour n'importe quelle étude) joue chacun 3 fois.

- **jamais** : personne ne manœuvre ; fenêtres et ouvrants fermés, BSO manuels jamais baissés [D] ;
- **mesuré** : le catalogue (`src/rayflect/comportements.py`), la même valeur pour tous les usages : la nuit, 37 % des
  fenêtres ouvertes (50 % les nuits de canicule) ; le jour, les fenêtres ouvertes 60 % des jours ; mesurées en
  logement collectif l'été (CSTB, RENOPTIM) et transposées à ces bureaux [H], le compte rendu le dit ; les BSO
  manuels prennent la population du dépôt ;
- **toujours** : à chaque occasion ; les fenêtres suivent chaque jour la règle de la RE2020, les ouvrants de nuit
  s'ouvrent chaque nuit, les BSO manuels sont baissés à chaque heure de présence où le soleil direct et la chaleur sont
  là, relevés sinon [D].

```bash
rayflect etude exemples/comportements/fourchette.toml
```

12 simulations d'une année. Calculé le 16/12/2026, EnergyPlus 25.2, ombres chaque jour, ponts thermiques comptés,
l'étage (niveau 1, pièce la plus chaude) ; « mesuré », puis [jamais ; toujours] :

| Scénario | Chauffage (kWh) | Degrés-heures (°C.h) | Heures > 26 °C |
|---|---|---|---|
| tel quel | 20 554 [20 548 ; 20 559] | 784 [1374 ; 511] | 607 [753 ; 494] |
| nuits ouvertes | 20 555 [20 548 ; 20 559] | 473 [1374 ; 321] | 503 [753 ; 386] |
| BSO manuels au sud | 24 531 [20 548 ; 20 581], hors de l'étendue | 551 [1374 ; 344] | 529 [753 ; 407] |
| casquette au sud | 22 837 [22 833 ; 22 840] | 493 [816 ; 338] | 511 [649 ; 401] |

Le rez-de-chaussée (niveau 0), en degrés-heures : tel quel 488 [949 ; 299] ; nuits ouvertes 226 [949 ; 151] ; BSO
manuels 272 [949 ; 153] ; casquette 226 [417 ; 147].

- **Les nuits ouvertes contre la casquette.** Comme mesuré, les nuits ouvertes font un peu mieux (473 °C.h contre 493,
  503 h contre 511) ; quand personne ne manœuvre, la casquette fait nettement mieux (816 contre 1374, 649 h contre 753) :
  elle agit sans les occupants, les nuits ouvertes n'agissent que par eux. Le compte rendu le dit : le classement s'inverse.
- **Les BSO manuels et le chauffage.** La valeur mesurée sort de l'étendue : 24 531 kWh, quand ni « jamais »
  (20 548) ni « toujours » (20 581) ne dépassent 20 581. La population mesurée des bureaux garde 25 % des BSO baissés
  en permanence, hiver compris ; « à chaque occasion » ne baisse que s'il fait chaud. Rien n'impose jamais ≤ mesuré ≤
  toujours, et l'outil ne l'impose pas.

### En option : la loi de Rijal dans les bureaux non climatisés

**Les chiffres de cette section datent du 10/12/2026, avant que le plancher entre 2 niveaux conduise la chaleur.**
**Ils ne sont pas rejoués et ne se comparent pas aux tableaux ci-dessus.** Les « défaut » entre parenthèses sont ceux
du 10/12/2026 aussi.

`fourchette_bureaux_loi_de_rijal = true`, en tête d'une étude de bureau non climatisé avec la fourchette, remplace au
point mesuré, aux heures d'occupation, les 60 % des jours ouverts par la loi de Rijal et al. 2008, mesurée dans des
bureaux du Royaume-Uni en toutes saisons : la part des fenêtres ouvertes selon la température opérative de chaque
pièce et celle du dehors, évaluée par EnergyPlus à chaque pas de temps, sans les seuils de la RE2020. La nuit garde
sa part mesurée ; les 2 bornes ne changent pas. Elle est refusée sans fourchette, hors bureau ou sous climatisation
(la source exclut ses bâtiments climatisés).

Résultat de l'option sur la même étude, calcul du 10/12/2026, point mesuré seul. Les bornes du 10/12/2026
(« jamais » et « toujours », en °C.h à l'étage) : tel quel 2197 et 739, nuits ouvertes 2197 et 413, BSO manuels
2197 et 536, casquette 1524 et 528 :

| Scénario | Chauffage (kWh) | Degrés-heures (°C.h) | Heures > 26 °C |
|---|---|---|---|
| tel quel | 31 449 (défaut 20 837) | 733 (défaut 1204) | 559 (défaut 694) |
| nuits ouvertes | 31 454 (défaut 20 838) | 462 (défaut 663) | 447 (défaut 563) |
| BSO manuels au sud | 35 654 (défaut 24 688) | 565 (défaut 916) | 501 (défaut 625) |
| casquette au sud | 34 040 (défaut 23 023) | 522 (défaut 841) | 489 (défaut 612) |

Le rez-de-chaussée, en degrés-heures : tel quel 113, nuits ouvertes 85, BSO manuels 53, casquette 44.

- **La loi ouvre peu l'hiver, beaucoup l'été.** Relevé dans le calcul, aux heures où elle joue, sur le bâtiment tel
  quel : 14 % de l'aire ouvrable en hiver (décembre à février), 47 % en mi-saison, 80 % l'été (juin à août), 47 %
  sur l'année. La source le dit dans le même ordre (« le plus bas en hiver, le plus haut en été », p. 6) ; ses
  fenêtres étaient trouvées ouvertes 39 % du temps sur toute l'enquête (p. 22, tableau 1 : 8 784 sur 22 486 [D]),
  sous un climat plus frais que Bordeaux.
- **Le chauffage en sort à +51 %** (20 837 → 31 449 kWh tel quel, calcul du 10/12/2026), hors de l'étendue, par le
  haut : 14 % de l'aire ouvrable ouverte aux heures de bureau l'hiver, sans seuil, quand « toujours » ne s'ouvre qu'au-dessus de 24 °C
  dedans et de 14 °C dehors. C'est une BORNE HAUTE : la source relève un état ouvert ou fermé, pas un angle ; une
  fenêtre « ouverte » l'hiver est souvent un châssis entrebâillé, et Rayflect l'ouvre sur toute l'aire ouvrable [H].
  La bande morte de la source (±2 K autour de la température de confort, où chaque fenêtre garde son état) n'est pas
  jouée. C'est pourquoi la loi reste une option : pour en faire le défaut, il manque une part d'aire ouverte en
  hiver, mesurée en bureaux et sourcée.
- **L'été, le point mesuré rejoint « toujours ».** À l'étage, 733 °C.h contre 739 à chaque occasion : la loi ouvre
  80 % l'été, chaque jour, quand le défaut ferme 4 jours sur 10. Les heures au-dessus de 26 °C passent même sous
  « toujours » (559 contre 587) : la loi ouvre aussi sous 24 °C dedans, où « toujours » reste fermé. Au
  rez-de-chaussée de la casquette, elle sort de l'étendue par le haut (44 °C.h contre 33 et 20) : sans seuil, elle
  ouvre aussi quand il fait plus chaud dehors que dedans, la cause probable [H], non vérifiée.
- **Le classement s'inverse aussi** entre les nuits ouvertes et la casquette (462 °C.h contre 522 au point mesuré).

« jamais » et « toujours » sont écrits dans `occupants_jamais` et `occupants_toujours`, à côté de `resultats.json`,
qui est celui du point mesuré avec la clé `fourchette_des_occupants`.

## Les clés

- `ouvrants` : `assiduite` (la part des jours, ou des nuits quand la plage passe minuit, où l'on ouvre ; choisis sans
  hasard, bien répartis), `aussi_en_occupation` (la plage s'ajoute aux heures de bureau au lieu de les remplacer ;
  `assiduite_en_occupation` dit alors la part des jours occupés où l'on ouvre aussi le jour, 1 par défaut),
  `part_des_occupants` (la part des fenêtres ouvertes à chaque unité de la plage, un nombre ou une entrée du
  catalogue, dont « renoptim_nuit_selon_canicule ») et `type_d_ouvrant` (l'aire que l'ouvrant libère : francaise,
  anglaise, italienne, soufflet, oscillo_battant, coulissant). Les clés `loi` (« haldi_robinson_2009 » selon la
  température du dehors, « rijal_2008 » selon celle de la pièce et du dehors) et `loi_en_occupation` (la loi de la
  pièce aux heures d'occupation, la plage gardant sa part) existent aussi, à l'essai.
  Voir l'en-tête de `src/rayflect/aeration.py`.
- `fourchette_bureaux_loi_de_rijal = true` (en tête de l'étude), en option : le point « mesuré » d'un bureau non
  climatisé joue la loi de Rijal aux heures d'occupation, à la place des 60 % des jours ouverts ; le chauffage en sort
  en borne haute. Voir l'en-tête de `src/rayflect/fourchette.py`.
- `appareil` : `puissance_w`, `heures`, `jours`, `mois`, `niveau`, `part_radiative`, `nom`. Voir l'en-tête de
  `src/rayflect/appareils.py`.

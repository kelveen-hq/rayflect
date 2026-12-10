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

L'étage (niveau 1, sous le toit), en degrés-heures d'inconfort à la façon de la RE2020 (ordre de grandeur) et en
heures d'occupation au-dessus de 26 °C, classés par écart au bâtiment tel quel. Calculé le 07/12/2026, EnergyPlus 25.2,
ombres chaque jour.

| Scénario | Degrés-heures (°C.h) | Écart | Heures > 26 °C | Écart |
|---|---:|---:|---:|---:|
| nuits ouvertes, toutes | 398 | -382 | 444 | -179 |
| nuits ouvertes, part mesurée en canicule (50 %) | 437 | -343 | 469 | -154 |
| nuits ouvertes, part mesurée en été classique (37 %) | 459 | -321 | 476 | -147 |
| nuits ouvertes, 1 sur 2 | 511 | -269 | 515 | -108 |
| nuits ouvertes, 2 sur 7 | 595 | -185 | 554 | -69 |
| **tel quel** | **780** | 0 | **623** | 0 |
| nuits jamais ouvertes | 780 | 0 | 623 | 0 |
| en journée, même plus chaud dehors | 780 | 0 | 623 | 0 |
| un appareil le soir (2 kW, 18 h à 22 h, juin à août) | 835 | +55 | 637 | +14 |
| des machines en journée (3 kW, jours ouvrés) | 1034 | +254 | 694 | +71 |
| en journée, ouvrants oscillo-battants (20 % de la baie) | 1436 | +656 | 732 | +109 |
| l'après-midi seulement, s'il fait plus frais dehors | 1463 | +683 | 743 | +120 |
| l'après-midi seulement, même plus chaud dehors | 1471 | +691 | 743 | +120 |
| jamais ouvertes | 2611 | +1831 | 870 | +247 |

## La fourchette

| | Parfait | Mesuré | Jamais |
|---|---:|---:|---:|
| La nuit, en plus de la journée (°C.h) | 398 (toutes les nuits) | 437 à 459 (50 % et 37 % des fenêtres) | 780 |

Les parts mesurées viennent du catalogue de Rayflect (`src/rayflect/comportements.py`), chacune avec sa source. Les
parts de nuit ont été mesurées en logement collectif (CSTB, RENOPTIM, 76 logements, été 2023) : sur ces bureaux, elles
sont transposées, et le compte rendu le dit.

## Ce qu'on en lit

- **Une part des fenêtres chaque nuit rend presque autant que toutes.** 37 % des fenêtres ouvertes chaque nuit
  retirent 321 °C.h, toutes en retirent 382 : la nuit, le débit qui suffit à décharger les murs est vite atteint. Ouvrir
  toutes les fenêtres 1 nuit sur 2 en retire moins (269), pour plus de fenêtres-nuits (0,5 contre 0,37) : mieux vaut un peu
  chaque nuit que tout une nuit sur deux.
- **La nuit ouverte vaut d'abord par l'assiduité.** Toutes les nuits, l'étage perd 382 °C.h ; 1 nuit sur 2 en garde
  269, 2 nuits sur 7 en garde 185. Le gain annoncé pour « nuits ouvertes » suppose qu'on y pense chaque soir.
- **Ne jamais ouvrir coûte plus que tout le reste** : 2611 °C.h, plus de 3 fois le bâtiment tel quel, qui ouvre ses
  fenêtres aux heures de bureau selon la règle de la RE2020.
- **L'idée fausse coûte peu ici.** Ouvrir l'après-midi même quand il fait plus chaud dehors ajoute 8 °C.h aux mêmes
  heures ouvertes avec une règle juste (1471 contre 1463). En journée, elle ne change rien à l'étage : sous
  cette météo, aucune de ses heures de bureau ne voit le dehors à plus de 3 °C au-dessus de dedans quand il fait plus de
  24 °C dedans, et la référence ouvre déjà jusqu'à 3 °C de plus dehors. Ce qui coûte, c'est de n'ouvrir que
  l'après-midi : 683 °C.h de plus que le bâtiment tel quel. Sous un été plus chaud, elle peut peser davantage, non calculé ici :
  à rejouer avec `[lieu] climat = "ete_le_plus_chaud"`.
- **Le type d'ouvrant pèse autant que le comportement.** Les mêmes fenêtres, ouvertes aux mêmes heures, mais en
  oscillo-battant (20 % de la baie, Th-BCE 2020) au lieu d'à la française (80 %) : 1436 °C.h au lieu de 780.
- **Les appareils** : 736 kWh apportés l'été au soir ajoutent 55 °C.h ; 7 530 kWh de machines dans l'année en
  ajoutent 254, et retirent 2 409 kWh au chauffage (17 409 kWh tel quel, 15 000 avec les machines).

## Sous l'été le plus chaud

`ete_le_plus_chaud.toml` rejoue les nuits ouvertes sur le même bâtiment, sous l'été réel le plus chaud depuis 2000 à
Bordeaux : 2022 au 07/12/2026. Le compte rendu de la météo y trouve 14 jours de canicule, par les indicateurs
biométéorologiques de la Gironde (seuils de 2005 : 21 et 35 °C) : du 17 au 19 juin, du 15 au 19 juillet, du 8 au
13 août. L'année type n'en porte aucun.

| Scénario | Degrés-heures (°C.h) | Écart | Heures > 26 °C | Écart |
|---|---:|---:|---:|---:|
| nuits ouvertes, toutes | 1204 | -974 | 719 | -161 |
| nuits ouvertes, 50 % (part mesurée en canicule) | 1335 | -843 | 753 | -127 |
| nuits ouvertes, 37 ou 50 % selon la canicule | 1390 | -788 | 761 | -119 |
| nuits ouvertes, 37 % (part mesurée en été classique) | 1406 | -772 | 763 | -117 |
| **tel quel** | **2178** | 0 | **880** | 0 |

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

12 simulations d'une année. Calculé le 09/12/2026, EnergyPlus 25.2, ombres chaque jour, l'étage (pièce la plus
chaude) ; « mesuré », puis [jamais ; toujours] :

| Scénario | Chauffage (kWh) | Degrés-heures (°C.h) | Heures > 26 °C |
|---|---|---|---|
| tel quel | 17 403 [17 397 ; 17 409] | 1342 [2611 ; 780] | 734 [870 ; 623] |
| nuits ouvertes | 17 405 [17 397 ; 17 410] | 667 [2611 ; 398] | 600 [870 ; 444] |
| BSO manuels au sud | 21 227 [17 397 ; 17 430], hors de l'étendue | 992 [2611 ; 544] | 654 [870 ; 537] |
| casquette au sud | 19 533 [19 528 ; 19 536] | 924 [1814 ; 546] | 645 [766 ; 535] |

Le compte rendu le dit en une phrase : **le classement s'inverse** pour les 3 grandeurs.

- **Les nuits ouvertes contre la casquette.** Comme mesuré, les nuits ouvertes font mieux (667 °C.h contre 924, 600 h
  contre 645) ; quand personne ne manœuvre, la casquette fait mieux (1814 contre 2611, 766 h contre 870) : elle agit
  sans les occupants, les nuits ouvertes n'agissent que par eux.
- **Les BSO manuels et le chauffage.** La valeur mesurée sort de l'étendue : 21 227 kWh, quand ni « jamais »
  (17 397) ni « toujours » (17 430) ne dépassent 17 430. La population mesurée des bureaux garde 25 % des BSO baissés
  en permanence, hiver compris ; « à chaque occasion » ne baisse que s'il fait chaud. Rien n'impose jamais ≤ mesuré ≤
  toujours, et l'outil ne l'impose pas.
- **BSO manuels et casquette, l'été** : à égalité ou presque à chaque occasion (544 et 546 °C.h), la casquette
  devant comme mesuré (924 contre 992), loin devant quand personne ne baisse.
- **Les 2 bornes se recoupent avec la première étude.** « toujours » rejoue le bâtiment tel quel de `etude.toml`
  (17 409 kWh, 780 °C.h, 623 h) et ses nuits ouvertes toutes (398 °C.h, 444 h) ; « jamais » rejoue ses fenêtres
  jamais ouvertes (2611 °C.h, 870 h).
- Le jour, les fenêtres du bâtiment tel quel s'ouvrent 151 jours occupés sur 251 au point mesuré : 1342 °C.h, entre
  780 et 2611.

« jamais » et « toujours » sont écrits dans `occupants_jamais` et `occupants_toujours`, à côté de `resultats.json`,
qui est celui du point mesuré avec la clé `fourchette_des_occupants`.

## Les clés

- `ouvrants` : `assiduite` (la part des jours, ou des nuits quand la plage passe minuit, où l'on ouvre ; choisis sans
  hasard, bien répartis), `aussi_en_occupation` (la plage s'ajoute aux heures de bureau au lieu de les remplacer ;
  `assiduite_en_occupation` dit alors la part des jours occupés où l'on ouvre aussi le jour, 1 par défaut),
  `part_des_occupants` (la part des fenêtres ouvertes à chaque unité de la plage, un nombre ou une entrée du
  catalogue, dont « renoptim_nuit_selon_canicule ») et `type_d_ouvrant` (l'aire que l'ouvrant libère : francaise,
  anglaise, italienne, soufflet, oscillo_battant, coulissant). La clé `loi` existe aussi, à l'essai : voir l'en-tête
  de `src/rayflect/aeration.py`.
  Voir l'en-tête de `src/rayflect/aeration.py`.
- `appareil` : `puissance_w`, `heures`, `jours`, `mois`, `niveau`, `part_radiative`, `nom`. Voir l'en-tête de
  `src/rayflect/appareils.py`.

# Comparer les dispositifs d'un même bâtiment

Isoler, ombrer, planter, ouvrir la nuit : que gagne-t-on, l'été et l'hiver, et jusqu'à quel prix ? 6 études jouent 16
dispositifs et 10 combinaisons sur le même bâtiment, aux mêmes réglages.

## Le bâtiment

Celui du guide d'installation ([docs/INSTALLATION.md](../../docs/INSTALLATION.md), §4) : des bureaux de 2 niveaux à
Bordeaux, 30 × 12 m, construits entre 1975 et 1988, 60 m² de vitrage au sud et 40 m² au nord, chauffés au gaz, sous
l'année type de PVGIS. Le toit est plat (360 m²), les murs pleins font 404 m².

## La rejouer

Rayflect installé, depuis la racine du dépôt :

```bash
rayflect etude exemples/comparer_les_dispositifs/confort.toml
```

| Fichier | Ce qu'il compare |
|---|---|
| `confort.toml`, `energie.toml` | 11 dispositifs sans climatisation, 10 avec |
| `autres_confort.toml`, `autres_energie.toml` | toiture végétalisée, serre, et sans climatisation les ventilateurs de plafond |
| `combinaisons_confort.toml`, `combinaisons_energie.toml` | plusieurs dispositifs ensemble |

Les ombres sont recalculées chaque jour. Pour un premier essai, `ombres_tous_les_n_jours = 30` va plus vite.

Tous les chiffres de cette page sont calculés [M] : le 19/12/2026, EnergyPlus 25.2, réglages par défaut, dont le
plancher bas au Ue de la 3CL contre la loi `air_amorti` (rayflect.exterieur), sauf les 6 autres cas du tableau « Le
classement tient-il ailleurs ? », calculés le 17/12/2026 avec l'ancien plancher bas (Upb contre 18 °C) et pas
rejoués. Une table `[sol]` avec `loi = "constante"` rend les chiffres du 17/12/2026 (tel quel sans climatisation :
511 °C.h ; climatisé : 4 204 kWh de froid). Un prix public
porte sa source.

## Comment trier

1. **Sans climatisation, par les degrés-heures d'inconfort (°C.h)** du niveau le plus chaud : ils comptent la durée et
   l'intensité de la chaleur. Un retour sur investissement n'a pas de sens ici, aucune dépense d'énergie n'est évitée.
2. **Puis par ce que le dispositif coûte l'hiver** : le chauffage en plus ou en moins.
3. **Avec climatisation, par le prix maximal** : ce que le dispositif peut coûter pour se rembourser en 20 ans par
   l'énergie seule. Il se compare à un devis.

## Sans climatisation

L'étage, le niveau le plus chaud. Lumière : la part des heures d'occupation à 300 lux au moins, à l'étage.

| Dispositif | Inconfort, °C.h | Écart | Chauffage, kWh/an | Lumière |
|---|---:|---:|---:|---:|
| tel quel | 646 | | 21 679 | 74 % |
| plante grimpante adulte, tous les murs | 358 | -45 % | 24 506 | 74 % |
| nuits ouvertes, 18 h à 8 h | 366 | -43 % | 21 685 | 74 % |
| BSO automatiques au sud | 406 | -37 % | 21 707 | 50 % |
| pergola plantée au sud, adulte | 411 | -36 % | 23 379 | 72 % |
| murs plantés arrosés, tous les murs | 411 | -36 % | 21 460 | 74 % |
| toit clair vieilli | 412 | -36 % | 23 676 | 74 % |
| casquette au sud | 490 | -24 % | 23 132 | 73 % |
| toiture végétalisée arrosée | 525 | -19 % | 19 881 | |
| serre au sud, ouverte et ombrée | 540 | -16 % | 21 582 | |
| toiture végétalisée, pluie seule | 546 | -15 % | 19 881 | |
| toit isolé, 20 cm | 595 | -8 % | 16 048 | 74 % |
| serre au sud, ouverte sans store | 663 | +3 % | 21 582 | |
| mur Trombe au sud | 664 | +3 % | 19 393 | 74 % |
| murs isolés dehors, 14 cm | 699 | +8 % | 14 054 | 74 % |
| murs isolés dedans, 14 cm | 780 | +21 % | 15 345 | 74 % |

La serre est devant le rez-de-chaussée : c'est lui qu'elle protège, de 526 à 355 °C.h avec son store.

**Les ventilateurs de plafond se lisent à part.** Ils ne refroidissent pas la pièce, ils la rendent plus supportable.
L'inconfort ressenti tombe à 385 °C.h, et à 187 avec les nuits ouvertes ; la température seule, chaleur des moteurs
comprise, donne 717 et 407. Ils consomment 1 589 kWh par an (48 appareils de 45 W, une hypothèse de l'étude).

## Le classement tient-il ailleurs ?

**Calculé le 17/12/2026, pas rejoué depuis le plancher bas du 19/12/2026**, colonne de Bordeaux comprise : elle
se compare aux 6 autres, pas au premier tableau. Rejoué à Bordeaux, l'ordre bouge peu ; les nuits ouvertes passent de
-37 à -43 %, les murs isolés dehors de 0 à +8 %, le toit isolé de -13 à -8 %.

L'écart au bâtiment tel quel, au niveau le plus haut :

| Dispositif | Bordeaux | Été 2022 | Façade ouest | Logement, sud | Logement, ouest | Strasbourg | Marseille |
|---|---:|---:|---:|---:|---:|---:|---:|
| plante grimpante | -47 % | -29 % | -35 % | -63 % | -54 % | -57 % | -46 % |
| murs plantés arrosés | -40 % | -25 % | -30 % | -61 % | -52 % | -47 % | -40 % |
| toit clair vieilli | -39 % | -24 % | -34 % | -52 % | -48 % | -46 % | -39 % |
| BSO | -39 % | -25 % | -37 % | -32 % | -35 % | -46 % | -37 % |
| pergola | -38 % | -23 % | -28 % | -32 % | -32 % | -47 % | -35 % |
| nuits ouvertes | -37 % | -34 % | -41 % | déjà là | déjà là | -41 % | -51 % |
| casquette | -25 % | -16 % | -15 % | -22 % | -18 % | -36 % | -25 % |
| toit isolé | -13 % | -7 % | -8 % | -38 % | -33 % | -17 % | -18 % |
| murs isolés dehors | 0 % | +1 % | +10 % | -30 % | -18 % | -1 % | +2 % |
| mur Trombe | +2 % | +2 % | -1 % | +1 % | +5 % | +2 % | +1 % |
| murs isolés dedans | +17 % | +9 % | +20 % | +14 % | +15 % | +21 % | +7 % |

- **Été 2022** : `climat = 2022` et `source_de_l_annee_reelle = "station"`.
- **Façade ouest** : le bâtiment tourné d'un quart de tour, les protections à l'ouest.
- **Logement** : `usage = "logement"`, 3 niveaux ; ses fenêtres s'ouvrent déjà la nuit dans le cas de base.
- Ces variantes recalculent les ombres tous les 10 jours.

Ces 7 cas partagent la même construction, de 1975 à 1988. Un bâtiment neuf ou en pierre peut donner un autre ordre.

## Avec climatisation

26 °C en occupation, 30 °C hors occupation, prix de l'énergie par défaut de Rayflect. Le prix maximal est la dépense
évitée sur 20 ans, sans actualisation, sans hausse des prix et sans entretien.

| Dispositif | Froid, kWh/an | Chauffage, kWh/an | Évité, €/an | Prix maximal, € | Au m² |
|---|---:|---:|---:|---:|---|
| tel quel | 5 281 | 20 385 | | | |
| murs isolés dehors | 5 421 | 13 310 | 820 | 16 400 | 41 €/m² de mur |
| murs isolés dedans | 5 758 | 14 532 | 645 | 12 900 | 32 €/m² de mur |
| toit isolé | 5 045 | 15 134 | 640 | 12 800 | 36 €/m² de toit |
| mur Trombe au sud | 5 393 | 18 227 | 244 | 4 880 | |
| toiture végétalisée, pluie seule | 4 861 | 18 684 | 239 | 4 780 | 13 €/m² de toit |
| murs plantés arrosés | 3 879 | 20 257 | 145 | 2 900 | 7 €/m² de mur |
| BSO au sud | 3 761 | 20 409 | 136 | 2 720 | 45 €/m² de baie |
| serre ouverte et ombrée | 4 488 | 20 335 | 79 | 1 580 | |
| serre ouverte sans store | 5 600 | 20 335 | -24 | aucun | |
| pergola plantée | 3 725 | 22 012 | -49 | aucun | |
| casquette | 4 287 | 21 772 | -72 | aucun | |
| toit clair vieilli | 4 189 | 22 288 | -123 | aucun | |
| plante grimpante | 3 547 | 23 088 | -158 | aucun | |

À rapprocher des prix publics que Rayflect cite ([exemples/couts_de_reference](../couts_de_reference/LISEZMOI.md)) :
isolation des murs par l'extérieur, 148 €/m² en médiane, par l'intérieur, 55 €/m² [S : ADEME, 2018, logement] ; toiture
végétalisée extensive, 60 €/m² [S : ADEME]. **Ici, aucun des 3 ne se rembourse en 20 ans par l'énergie seule.** Le
confort d'été, l'entretien que l'on aurait fait de toute façon et les aides ne sont pas comptés.

## Ensemble

| Combinaison, sans climatisation | Inconfort, °C.h | Écart | Chauffage, kWh/an |
|---|---:|---:|---:|
| tel quel | 646 | | 21 651 |
| murs et toit isolés + BSO + nuits | 132 | -80 % | 8 582 |
| BSO + toit clair + nuits | 134 | -79 % | 23 675 |
| murs et toit isolés + casquette + nuits | 183 | -72 % | 9 657 |
| BSO + nuits | 235 | -64 % | 21 679 |
| pergola + nuits | 239 | -63 % | 23 355 |
| casquette + nuits | 281 | -57 % | 23 111 |
| murs et toit isolés + BSO | 313 | -52 % | 8 582 |
| murs isolés dehors + nuits | 342 | -47 % | 14 052 |
| murs isolés dehors + BSO | 395 | -39 % | 14 070 |

| Combinaison, avec climatisation | Froid, kWh/an | Chauffage, kWh/an | Évité, €/an | Prix maximal, € |
|---|---:|---:|---:|---:|
| murs et toit isolés + BSO | 3 331 | 8 138 | 1 621 | 32 420 |
| murs et toit isolés + casquette | 4 033 | 9 164 | 1 435 | 28 700 |
| murs isolés dehors + BSO | 3 654 | 13 326 | 979 | 19 580 |
| BSO + toit clair | 2 944 | 22 283 | -9 | aucun |

## Ce qu'on en retient

- **L'isolation et la protection solaire ne se remplacent pas.** L'isolation fait l'hiver, l'ombre et l'air de la nuit
  font l'été. Ensemble, elles gagnent sur les 2 saisons.
- **Isoler par l'intérieur aggrave l'été dans les 7 cas.** Prévoir une protection avec.
- **Ouvrir la nuit fait autant qu'une protection**, sans travaux sur l'enveloppe, si quelqu'un ou un automate ouvre.
- **La casquette fait moins que les BSO**, mais elle marche sans personne et laisse la lumière.

## Ce que ces chiffres ne disent pas

- **Un seul été mesuré les éprouve, et à moitié.** Dans une maison d'essai inoccupée de Loughborough (été 2021), l'étage
  tient 5 critères sur 7, et le calcul y compte moins de chaleur que la mesure (165 °C.h au-dessus de 26 °C contre
  307) ; le rez-de-chaussée tient 1 critère sur 7 :
  [verification/etes_mesures](../../verification/etes_mesures/LISEZMOI.md). Aucune protection solaire ni fenêtre
  ouverte n'y est confrontée à une mesure.
- **Les BSO et les nuits ouvertes sont au mieux** : automatiques, sans panne ni oubli. À la main, voir
  [exemples/comportements](../comportements/LISEZMOI.md).
- **Les plantes sont adultes.** Une grimpante de 2 ans fait 441 °C.h, pas 273. Le chauffage des plantes caduques est
  surestimé de 2 à 4 % ; leur fraîcheur par évaporation n'est pas comptée, sauf pour les murs plantés et la toiture.
- **La toiture végétalisée pèse** environ 120 kg/m² gorgée d'eau, sans le drainage : la structure est à faire vérifier.
- **L'année type de PVGIS sous-estime la chaleur** à Bordeaux : `climat = "type_mesuree"` donne des étés plus proches des
  mesures.

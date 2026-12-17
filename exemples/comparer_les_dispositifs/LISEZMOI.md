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

Tous les chiffres de cette page sont calculés [M] : le 17/12/2026, EnergyPlus 25.2, réglages par défaut. Un prix public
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
| tel quel | 511 | | 20 572 | 74 % |
| plante grimpante adulte, tous les murs | 273 | -47 % | 23 211 | 74 % |
| murs plantés arrosés, tous les murs | 308 | -40 % | 20 281 | 74 % |
| toit clair vieilli | 312 | -39 % | 22 503 | 74 % |
| BSO automatiques au sud | 314 | -39 % | 20 590 | 50 % |
| pergola plantée au sud, adulte | 318 | -38 % | 22 103 | 72 % |
| nuits ouvertes, 18 h à 8 h | 321 | -37 % | 20 573 | 74 % |
| casquette au sud | 382 | -25 % | 21 880 | 73 % |
| toiture végétalisée arrosée | 400 | -22 % | 18 794 | |
| toiture végétalisée, pluie seule | 417 | -18 % | 18 794 | |
| serre au sud, ouverte et ombrée | 428 | -16 % | 19 721 | |
| toit isolé, 20 cm | 444 | -13 % | 15 064 | 74 % |
| murs isolés dehors, 14 cm | 512 | 0 % | 13 209 | 74 % |
| serre au sud, ouverte sans store | 519 | +2 % | 19 721 | |
| mur Trombe au sud | 523 | +2 % | 18 390 | 74 % |
| murs isolés dedans, 14 cm | 600 | +17 % | 14 529 | 74 % |

La serre est devant le rez-de-chaussée : c'est lui qu'elle protège, de 298 à 147 °C.h avec son store.

**Les ventilateurs de plafond se lisent à part.** Ils ne refroidissent pas la pièce, ils la rendent plus supportable.
L'inconfort ressenti tombe à 287 °C.h, et à 158 avec les nuits ouvertes ; la température seule, chaleur des moteurs
comprise, donne 568 et 358. Ils consomment 1 432 kWh par an (48 appareils de 45 W, une hypothèse de l'étude).

## Le classement tient-il ailleurs ?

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
| tel quel | 4 204 | 19 133 | | | |
| murs isolés dehors | 4 149 | 12 365 | 802 | 16 040 | 40 €/m² de mur |
| toit isolé | 3 946 | 14 023 | 626 | 12 520 | 35 €/m² de toit |
| murs isolés dedans | 4 489 | 13 604 | 625 | 12 500 | 31 €/m² de mur |
| toiture végétalisée, pluie seule | 3 840 | 17 460 | 231 | 4 620 | 13 €/m² de toit |
| mur Trombe au sud | 4 287 | 17 094 | 233 | 4 660 | |
| serre ouverte et ombrée | 3 626 | 18 355 | 145 | 2 900 | |
| murs plantés arrosés | 3 124 | 18 923 | 125 | 2 500 | 6 €/m² de mur |
| BSO au sud | 3 090 | 19 148 | 101 | 2 020 | 34 €/m² de baie |
| serre ouverte sans store | 4 407 | 18 355 | 73 | 1 460 | |
| pergola plantée | 3 050 | 20 584 | -64 | aucun | |
| casquette | 3 452 | 20 368 | -76 | aucun | |
| toit clair vieilli | 3 351 | 20 958 | -136 | aucun | |
| plante grimpante | 2 912 | 21 634 | -175 | aucun | |

À rapprocher des prix publics que Rayflect cite ([exemples/couts_de_reference](../couts_de_reference/LISEZMOI.md)) :
isolation des murs par l'extérieur, 148 €/m² en médiane, par l'intérieur, 55 €/m² [S : ADEME, 2018, logement] ; toiture
végétalisée extensive, 60 €/m² [S : ADEME]. **Ici, aucun des 3 ne se rembourse en 20 ans par l'énergie seule.** Le
confort d'été, l'entretien que l'on aurait fait de toute façon et les aides ne sont pas comptés.

## Ensemble

| Combinaison, sans climatisation | Inconfort, °C.h | Écart | Chauffage, kWh/an |
|---|---:|---:|---:|
| tel quel | 511 | | 20 559 |
| murs et toit isolés + BSO + nuits | 102 | -80 % | 7 885 |
| BSO + toit clair + nuits | 110 | -78 % | 22 506 |
| murs et toit isolés + casquette + nuits | 142 | -72 % | 8 843 |
| murs et toit isolés + BSO | 186 | -64 % | 7 885 |
| BSO + nuits | 203 | -60 % | 20 577 |
| pergola + nuits | 207 | -59 % | 22 092 |
| casquette + nuits | 245 | -52 % | 21 869 |
| murs isolés dehors + BSO | 275 | -46 % | 13 228 |
| murs isolés dehors + nuits | 292 | -43 % | 13 213 |

| Combinaison, avec climatisation | Froid, kWh/an | Chauffage, kWh/an | Évité, €/an | Prix maximal, € |
|---|---:|---:|---:|---:|
| murs et toit isolés + BSO | 2 611 | 7 380 | 1 531 | 30 620 |
| murs et toit isolés + casquette | 3 047 | 8 281 | 1 385 | 27 700 |
| murs isolés dehors + BSO | 2 908 | 12 385 | 914 | 18 280 |
| BSO + toit clair | 2 446 | 20 960 | -53 | aucun |

## Ce qu'on en retient

- **L'isolation et la protection solaire ne se remplacent pas.** L'isolation fait l'hiver, l'ombre et l'air de la nuit
  font l'été. Ensemble, elles gagnent sur les 2 saisons.
- **Isoler par l'intérieur aggrave l'été dans les 7 cas.** Prévoir une protection avec.
- **Ouvrir la nuit fait autant qu'une protection**, sans travaux sur l'enveloppe, si quelqu'un ou un automate ouvre.
- **La casquette fait moins que les BSO**, mais elle marche sans personne et laisse la lumière.

## Ce que ces chiffres ne disent pas

- **Aucun été mesuré ne les confirme.** Rayflect n'a pas encore été confronté à des températures mesurées l'été dans un
  bâtiment réel.
- **Les BSO et les nuits ouvertes sont au mieux** : automatiques, sans panne ni oubli. À la main, voir
  [exemples/comportements](../comportements/LISEZMOI.md).
- **Les plantes sont adultes.** Une grimpante de 2 ans fait 441 °C.h, pas 273. Le chauffage des plantes caduques est
  surestimé de 2 à 4 % ; leur fraîcheur par évaporation n'est pas comptée, sauf pour les murs plantés et la toiture.
- **La toiture végétalisée pèse** environ 120 kg/m² gorgée d'eau, sans le drainage : la structure est à faire vérifier.
- **L'année type de PVGIS sous-estime la chaleur** à Bordeaux : `climat = "type_mesuree"` donne des étés plus proches des
  mesures.

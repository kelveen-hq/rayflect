# La toiture végétalisée : l'eau que voit le moteur, une étude réelle, et les mesures publiées

`verification/toiture_vegetalisee.py` relit une étude déjà calculée par Rayflect : l'eau de la toiture vue par
EnergyPlus, puis le poste « toiture » du bilan de chaleur, face aux mesures de Liu (Ottawa) et de Liu et Baskaran
(Toronto). Rien dans `src/` n'est changé par lui.

**Rejoué le 24/12/2026** avec les réglages par défaut de la 0.7.0 : le plancher sur terre-plein y prend le Ue de la 3CL
contre la loi `air_amorti` (rayflect.exterieur). Les chiffres du premier passage (16/12/2026, plancher à Upb contre
18 °C) se retrouvent avec une table `[sol]` et `loi = "constante"`. Le bâtiment est plus chaud l'été qu'alors (647 °C.h à
l'étage tel quel, contre 511) et le classement des toitures reste le même.

```bash
rayflect etude bureau.toml
python verification/toiture_vegetalisee.py sorties/bureau
```

## L'étude

Le bureau de [docs/INSTALLATION.md](../../docs/INSTALLATION.md) §4 (Bordeaux, 30 × 12 m, 2 niveaux, période 1975 à
1988, toit plat de U = 0,7 W/m².K et d'absorption 0,7 [H, défauts de la période]), avec 6 scénarios, sans puis avec
`climatisation = true`, `ombres_tous_les_n_jours = 30`, année type de PVGIS, EnergyPlus 25.2, calculé le 24/12/2026 :

```toml
[[scenario]]
nom = "toit clair vieilli"          # type = "toit", etat = "vieilli" : 0,20 neuf, 0,344 après 3 ans
[[scenario]]
nom = "vegetalisee seche"           # type = "toiture_vegetalisee" (eau = "seche", le défaut)
[[scenario]]
nom = "vegetalisee pluie"           # eau = "pluie", normales de Bordeaux-Mérignac 1991-2020
[[scenario]]
nom = "vegetalisee arrosee"         # eau = "arrosee", 5 mm par jour d'avril à octobre
[[scenario]]
nom = "toit isole 20 cm"            # [scenario.parois] isolant_du_toit_cm = 20
```

La pluie : 86,9 / 66,9 / 63,3 / 75,6 / 71,1 / 70,4 / 48,6 / 56,7 / 81,2 / 83,3 / 114,5 / 106,4 mm de janvier à
décembre, 924,9 mm par an [S : Météo-France, fiche climatologique de Bordeaux-Mérignac (33281001), « Statistiques
1991-2020 et records », https://donneespubliques.meteofrance.fr/FichesClim/FICHECLIM_33281001.pdf].

| Scénario | Sans clim. : degrés-heures de l'étage (°C.h) | heures > 26 °C de l'étage | chauffage (kWh) | Climatisé : froid (kWh) | chauffage (kWh) |
|---|---:|---:|---:|---:|---:|
| tel quel | 647 | 561 | 21 687 | 8 584 | 20 392 |
| toit clair vieilli | 414 | 456 | 23 702 | 6 295 | 22 311 |
| végétalisée sèche | 589 | 562 | 19 140 | 8 004 | 17 988 |
| végétalisée, pluie de Mérignac | 550 | 530 | 19 921 | 7 628 | 18 721 |
| végétalisée arrosée | 533 | 532 | 19 128 | 7 493 | 17 953 |
| toit isolé 20 cm | 598 | 579 | 16 075 | 7 867 | 15 160 |

Lecture [M] :

- L'été, la toiture végétalisée évite 58 (sèche) à 114 (arrosée) °C.h à l'étage, et 580 à 1 091 kWh de froid : moins que
  le toit clair vieilli (233 °C.h, 2 289 kWh). 20 cm d'isolant évitent 49 °C.h et 717 kWh : un peu moins que la toiture
  sous la pluie ou arrosée ; la sèche évite plus de degrés-heures que l'isolant, mais moins de froid.
- L'hiver, elle évite du chauffage (−1 766 à −2 559 kWh sans climatisation), là où le toit clair en coûte (+2 015) :
  elle isole un peu (substrat sec, 0,5 m².K/W) et coupe le toit du ciel froid des nuits claires.
- La pluie de Mérignac coûte 781 kWh de chauffage de plus que le substrat sec : l'hiver, le substrat mouillé évapore et
  se refroidit. L'arrosage, lui, s'arrête en novembre : son hiver est celui du substrat sec. L'hiver le plus juste est
  donc celui de la pluie.
- Le net de l'été et de l'hiver, climatisé, face au tel quel : la toiture évite 580 à 1 091 kWh de froid ET 1 671 à
  2 439 kWh de chauffage ; le toit clair évite 2 289 kWh de froid et coûte 1 919 kWh de chauffage.

## L'eau que voit le moteur

| Cas | Pluie (mm/an) | Arrosage | Évapotranspiration | Ruissellement | Teneur des racines, juillet |
|---|---:|---:|---:|---:|---:|
| sèche | 0 | 0 | 4 | 0 | 0,01 (résiduelle dès février) |
| pluie de Mérignac | 925 | 0 | 659 | 287 | 0,05 |
| arrosée | 0 | 518 | 531 | 0 | 0,14 |

Les fichiers météo de Rayflect (PVGIS, la station Météo-France complétée par NASA POWER, ERA5) portent 999, valeur
manquante, dans la colonne de la pluie : EnergyPlus ne compte alors aucune pluie (le cas sec le montre : 0 mm).
La pluie donnée par mois arrive en bruine continue : 71 % s'évapore, plus que sous de vraies averses, qui
ruissellent davantage [H, non mesuré ici] ; elle ne suffit pas à garder le substrat humide en juillet et août.

## Face aux mesures publiées

Mesures lues en entier, sous un climat plus froid que Bordeaux, sur des toits isolés :

- Liu, « Engineering performance of rooftop gardens through field evaluation », RCI 18th International Convention,
  2003 (NRCC-46294), https://nrc-publications.canada.ca/eng/view/accepted/?id=203f1a6a-1ab5-4256-8814-bb4af92782ea,
  tableau 3 : à Ottawa, 150 mm de substrat, 22 mois, les apports de chaleur par le toit passent de 19,3 à
  0,9 kWh/m² (−95 %) et les pertes de 44,1 à 32,8 kWh/m² (−26 %) ;
- Liu et Baskaran, « Thermal performance of extensive green roofs in cold climates », 2005,
  https://nrc-publications.canada.ca/eng/view/accepted/?id=11095d5f-ac30-41f3-9340-2f2382ba40de : à Toronto, 75 et
  100 mm, flux réduit de 70 à 90 % l'été et de 10 à 30 % l'hiver.

Rayflect, poste « toiture » du bilan (net par saison, pas l'apport brut mesuré) : pertes de novembre à mars −31 % (sèche),
−22 % (pluie), −32 % (arrosée). L'été, de juin à août, le net du toit passe de +383 kWh à −99 (sèche), −575 (pluie) et
−780 (arrosée) : le toit devient une perte dans les 3 cas. Au premier passage, il était à +723 kWh et la sèche en
gardait +160 (−78 %, l'ordre de grandeur des mesures) ; un net proche de 0 ne se compare plus en pourcentage. Reste ce
qui se compare : l'hiver est dans la fourchette mesurée (−10 à −30 %) ou juste au-dessus, et l'été a le bon SENS.

Contrôle à la main, dans les 2 sens [D] :

- vers le bas, l'hiver : la résistance du substrat seule, 0,10 / 0,20 = 0,5 m².K/W sur U = 0,7, donne U = 0,52, soit
  −26 % de conduction ; le calcul rend −22 à −32 %. Avec la conductivité d'un substrat mouillé (0,41 W/m.K [S :
  Mahmoodzadeh et al., Water 2020, tableau 5]), 0,24 m².K/W et −14 % seulement : le modèle, qui garde la conductivité
  sèche, SURESTIME le gain d'hiver. Rejoué sans climatisation, arrosée, avec le substrat saturé de cette source
  (0,41 W/m.K, 934 kg/m³, 1 853 J/kg.K) : chauffage 19 861 kWh au lieu de 19 128, soit −1 826 kWh face au tel quel au
  lieu de −2 559 (29 % de gain d'hiver en moins), 532 °C.h à l'étage au lieu de 533 [M] ;
- vers le haut, l'été : une isolation parfaite ramènerait le net du toit à 0, ce que font presque 20 cm d'isolant
  (−6 kWh). La toiture va au-delà (−99 à −780) : la sèche en coupant le soleil, les 2 autres en évaporant aussi. Un toit
  clair fait bien plus (−2 767) en renvoyant le soleil et en rayonnant la nuit : le calcul place la toiture végétalisée
  entre l'isolant et le toit clair, comme attendu.

## Les limites

- Aucune mesure OUVERTE sous climat océanique n'a été lue : les mesures de Lleida (Coma et al. 2016) n'ont pas pu être
  ouvertes ; Ottawa et Toronto ont des hivers à substrat gelé et sous la neige, que le modèle ne fait pas.
- Les réglages des sédums viennent de mesures canadiennes (un préprint non relu par les pairs) et d'une revue ; la
  résistance stomatique est au plafond d'EnergyPlus (300 s/m), sous les 500 calibrés pour un sédum.
- Une année type ; ombres tous les 30 jours.
</content>
</invoke>

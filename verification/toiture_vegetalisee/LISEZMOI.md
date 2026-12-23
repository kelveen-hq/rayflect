# La toiture végétalisée : l'eau que voit le moteur, une étude réelle, et les mesures publiées

`verification/toiture_vegetalisee.py` relit une étude déjà calculée par Rayflect : l'eau de la toiture vue par
EnergyPlus, puis le poste « toiture » du bilan de chaleur, face aux mesures de Liu (Ottawa) et de Liu et Baskaran
(Toronto). Rien dans `src/` n'est changé par lui.

**Pas rejoué depuis le plancher bas du 19/12/2026.** Depuis ce jour, une étude sans `[sol]` ni local sous le
plancher prend pour le plancher sur terre-plein le Ue de la 3CL contre la loi `air_amorti` (rayflect.exterieur), au
lieu de Upb contre 18 °C. Les chiffres calculés ici par Rayflect datent d'avant ; une table `[sol]` avec
`loi = "constante"` dans l'étude les rend. Les mesures publiées ne changent pas.

```bash
rayflect etude bureau.toml
python verification/toiture_vegetalisee.py sorties/bureau
```

## L'étude

Le bureau de [docs/INSTALLATION.md](../../docs/INSTALLATION.md) §4 (Bordeaux, 30 × 12 m, 2 niveaux, période 1975 à
1988, toit plat de U = 0,7 W/m².K et d'absorption 0,7 [H, défauts de la période]), avec 6 scénarios, sans puis avec
`climatisation = true`, `ombres_tous_les_n_jours = 30`, année type de PVGIS, EnergyPlus 25.2, calculé le 16/12/2026 :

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
| tel quel | 511 | 493 | 20 591 | 6 466 | 19 150 |
| toit clair vieilli | 314 | 388 | 22 540 | 4 607 | 20 993 |
| végétalisée sèche | 452 | 491 | 18 089 | 5 911 | 16 803 |
| végétalisée, pluie de Mérignac | 420 | 474 | 18 844 | 5 603 | 17 506 |
| végétalisée arrosée | 406 | 468 | 18 077 | 5 486 | 16 767 |
| toit isolé 20 cm | 447 | 505 | 15 101 | 5 734 | 14 059 |

Lecture [M] :

- L'été, la toiture végétalisée évite 59 (sèche) à 105 (arrosée) °C.h à l'étage, et 555 à 980 kWh de froid : moins que
  le toit clair vieilli (197 °C.h, 1 859 kWh), autant ou un peu plus que 20 cm d'isolant (64 °C.h, 732 kWh).
- L'hiver, elle évite du chauffage (−1 747 à −2 514 kWh sans climatisation), là où le toit clair en coûte (+1 949) :
  elle isole un peu (substrat sec, 0,5 m².K/W) et coupe le toit du ciel froid des nuits claires.
- La pluie de Mérignac coûte 755 kWh de chauffage de plus que le substrat sec : l'hiver, le substrat mouillé évapore et
  se refroidit. L'arrosage, lui, s'arrête en novembre : son hiver est celui du substrat sec. L'hiver le plus juste est
  donc celui de la pluie.
- Le net de l'été et de l'hiver, climatisé, face au tel quel : la toiture évite 555 à 980 kWh de froid ET 1 644 à
  2 383 kWh de chauffage ; le toit clair évite 1 859 kWh de froid et coûte 1 843 kWh de chauffage.

## L'eau que voit le moteur

| Cas | Pluie (mm/an) | Arrosage | Évapotranspiration | Ruissellement | Teneur des racines, juillet |
|---|---:|---:|---:|---:|---:|
| sèche | 0 | 0 | 4 | 0 | 0,01 (résiduelle dès février) |
| pluie de Mérignac | 925 | 0 | 659 | 287 | 0,05 |
| arrosée | 0 | 514 | 529 | 0 | 0,14 |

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
−21 % (pluie), −32 % (arrosée) ; l'apport net de juin à août passe de +723 kWh à +160 (sèche, −78 %), −316 (pluie) et
−521 (arrosée), le toit devenant une perte. Le SENS et l'ORDRE DE GRANDEUR tiennent dans les 2 saisons.

Contrôle à la main, dans les 2 sens [D] :

- vers le bas, l'hiver : la résistance du substrat seule, 0,10 / 0,20 = 0,5 m².K/W sur U = 0,7, donne U = 0,52, soit
  −26 % de conduction ; le calcul rend −21 à −32 %. Avec la conductivité d'un substrat mouillé (0,41 W/m.K [S :
  Mahmoodzadeh et al., Water 2020, tableau 5]), 0,24 m².K/W et −14 % seulement : le modèle, qui garde la conductivité
  sèche, SURESTIME le gain d'hiver. Rejoué sans climatisation, arrosée, avec le substrat saturé de cette source
  (0,41 W/m.K, 934 kg/m³, 1 853 J/kg.K) : chauffage 18 793 kWh au lieu de 18 077, soit −1 798 kWh face au tel quel au
  lieu de −2 514 (28 % de gain d'hiver en moins), 407 °C.h à l'étage au lieu de 406 [M] ;
- vers le haut, l'été : la toiture ne peut pas faire mieux que supprimer l'apport du toit (+723 kWh), et un toit
  clair fait plus en coupant le soleil au lieu de l'isoler : le calcul la place entre l'isolant et le toit clair,
  comme attendu ; l'arrosée retire un peu plus que l'apport, par l'évaporation.

## Les limites

- Aucune mesure OUVERTE sous climat océanique n'a été lue : les mesures de Lleida (Coma et al. 2016) n'ont pas pu être
  ouvertes ; Ottawa et Toronto ont des hivers à substrat gelé et sous la neige, que le modèle ne fait pas.
- Les réglages des sédums viennent de mesures canadiennes (un préprint non relu par les pairs) et d'une revue ; la
  résistance stomatique est au plafond d'EnergyPlus (300 s/m), sous les 500 calibrés pour un sédum.
- Une année type ; ombres tous les 30 jours.
</content>
</invoke>

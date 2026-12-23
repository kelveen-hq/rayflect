# Le toit frais : sous des panneaux, et face au rapport du CSTB

2 scripts rejouent les chiffres de 3 sections de [exemples/toit_frais/LISEZMOI.md](../../exemples/toit_frais/LISEZMOI.md) :
« Sous des panneaux photovoltaïques », « Face au rapport du CSTB » et « D'où vient l'écart ». Rien dans `src/` n'est
changé par eux ; ils écrivent leurs études, les font calculer par Rayflect, puis lisent ou rejouent ce qu'il a écrit.

**Pas rejoué depuis le plancher bas du 19/12/2026.** Depuis ce jour, une étude sans `[sol]` ni local sous le
plancher prend pour le plancher sur terre-plein le Ue de la 3CL contre la loi `air_amorti` (rayflect.exterieur), au
lieu de Upb contre 18 °C. Les chiffres calculés ici par Rayflect datent d'avant ; une table `[sol]` avec
`loi = "constante"` dans l'étude les rend. L'exemple lui-même est rejoué : [exemples/toit_frais](../../exemples/toit_frais/LISEZMOI.md).

| Script | Ce qu'il rejoue | Durée mesurée le 13/12/2026, les 2 lancés ensemble |
|---|---|---|
| `verification/toit_frais_cstb.py` | le froid évité par m² de toit, de l'exemple au bureau ancien du rapport, une cause à la fois | environ 5 minutes |
| `verification/toit_frais_panneaux.py` | le toit blanc sous une nappe à plat et sous des rangées à 30°, et le bilan d'hiver de la face du toit | environ 9 minutes |

## Les lancer

Rayflect installé (EnergyPlus 25.2), depuis la racine du dépôt :

```bash
python verification/toit_frais_cstb.py <dossier de sortie>
python verification/toit_frais_panneaux.py <dossier de sortie>
```

- Le dossier de sortie est hors du dépôt (le script refuse un dossier du dépôt), et son chemin est **court** :
  EnergyPlus échoue sans le dire quand un chemin dépasse 260 caractères (Windows), et les dossiers des calculs s'y
  ajoutent. Un dossier relancé reprend les calculs qui ont déjà abouti.
- La météo est demandée par Rayflect lui-même (`rayflect.io.meteo.preparer`) : l'année type de PVGIS 5.3, gardée dans
  le cache de Rayflect, son ciel réparé quand il est faux (c'est le cas à La Rochelle, et l'étude le dit). Chaque fichier
  d'EnergyPlus est rejoué sur la météo que son étude a jouée. Aucun fichier météo n'est dans le dépôt.
- Rayflect demande aussi au service de l'IGN la commune et l'altitude du lieu, comme pour toute étude.
- `--travailleurs N` (le banc du CSTB) : le nombre de calculs d'EnergyPlus en même temps, 4 par défaut.

## `toit_frais_cstb.py` : de l'exemple au rapport du CSTB

Le rapport : CSTB pour la DHUP, « Étude d'impact des peintures réfléchissantes mises en œuvre en toiture de bâtiments
tertiaires », DEB/R2EB 2024-105, 25/06/2024. Le script écrit 4 études et les fait calculer par Rayflect : l'exemple du
toit frais réduit à « tel quel » et « toit neuf » ; le même avec `convection_exterieure = "iso_6946"` ; le bureau
ancien du rapport rebâti, à Bordeaux (44,841 N ; 0,570 O) et à La Rochelle (46,160 N ; 1,150 O). Puis un banc reprend
le fichier d'EnergyPlus de la référence de chaque étude et le rejoue en changeant une cause à la fois, toit d'origine
puis toit peint, en cumulant les causes de l'exemple vers le rapport. Le froid et le chauffage se lisent par niveau.

### Le bureau ancien du rapport

| Valeur | Dans l'étude | D'où elle vient |
|---|---|---|
| Usage, niveaux | bureau, R+1 | [S : tableau 4, p. 31] |
| Surface au sol | 770 m² | [S : tableau 4] |
| Forme | 38,5 × 20 m, 3 m d'étage | [H] le rapport ne donne que l'aire |
| Murs, toit, plancher bas | U = 0,5 ; 0,5 ; 0,6 W/m².K | [S : tableau 4, bâtiment ancien] |
| Baies | Uw = 3,6 W/m².K, facteur solaire 0,5, sans protection mobile | [S : tableau 4] |
| Vitrage | 57 m² au sud, 35 à l'ouest, 32 au nord, 38 à l'est | [D] 23 % de vitrage en façade [S : tableau 9, p. 38], réparti comme les taux par façade du même tableau (27 % au sud, 32 % à l'ouest, 15 % au nord, 35 % à l'est), ramenés à 23 % des 702 m² de façades |
| Ventilation | double flux, échangeur à 50 % | [S : tableau 4] |
| Absorption du toit | 0,6, puis 0,1 peint | [S : p. 25] |
| Période de construction | 1989 à 2000 | [H] « bâtiment ancien (années 90) » ; les parois sont données |
| Chauffage | 19 °C en occupation, 16 °C hors occupation | [H] le rapport ne donne pas ses consignes |
| Climatisation | 26 °C en occupation, 30 °C hors occupation, au banc | [H] la convention de la méthode Th-BCE 2020, p. 24, que le rapport ne cite pas |
| Échange de la face du toit | 25 W/m².K, au banc (20 de convection, 5 de rayonnement) | [H] méthode Th-BCE, §5.17, sur laquelle repose COMETH ; aucune phrase du rapport ne le dit |
| Météo | année type de PVGIS à Bordeaux, puis à La Rochelle | [H] le rapport calcule en zone H2b sur une météo qu'il ne publie pas ; La Rochelle en est une approche |

Non retrouvé ou non repris : la perméabilité à l'air (1,7 m3/h.m²) et l'inertie (moyenne) du tableau 4 ne sont pas
données à l'étude, qui prend les valeurs par défaut de sa période ; les apports internes et les horaires du rapport
(« scénario conventionnel », tableau 9) ne sont pas décrits dans le rapport, l'étude prend ceux de l'usage bureau de
Rayflect ; la forme du bâtiment et la hauteur d'étage ne sont pas données. La répartition du vitrage est une lecture
du tableau 9, dont le texte extrait met côte à côte les orientations et les taux : elle redonne les 23 % du tableau,
pas une valeur écrite.

### Les chiffres obtenus le 13/12/2026

Froid évité par m² de toit du dernier étage, kWh par an (EnergyPlus 25.2, banc à ombres tous les 30 jours) :

| Cas | Ce qui change | Froid évité | Chauffage en plus |
|---|---|---:|---:|
| ref | l'exemple tel qu'il est calculé | 7,07 | 7,59 |
| he25 | l'exemple, échange du toit à 25 W/m².K | 3,16 | 3,39 |
| k1 | absorption 0,6 → 0,1 au lieu de 0,7 → 0,2 | 6,84 | 8,19 |
| k2 | et toit à U = 0,5 | 5,28 | 5,62 |
| k3 | et échange du toit à 25 W/m².K | 2,37 | 2,34 |
| k4 | et froid en occupation seule, chauffage réduit à 16 °C | 1,12 | 1,63 |
| bx | le bureau du CSTB rebâti, à Bordeaux (mêmes consignes, même échange) | 1,64 | 1,25 |
| lr | le même sur la météo de La Rochelle | 0,54 | 1,15 |
| | le rapport (fig. 17 et 19, p. 45-46) | environ 1,6 | environ 1,2 |

Sur la référence, le banc rend 2 544 kWh de froid évité et 2 734 kWh de chauffage en plus, pour 2 543 et 2 707 chez
Rayflect (ombres chaque jour) ; le dernier étage a 11,8 kWh/m² de froid, dont 47 % évités. Le même banc, les ombres
gardées chaque jour, rend 2 543 et 2 706 [M] : l'écart vient des ombres tous les 30 jours. Rayflect, avec
`convection_exterieure = "iso_6946"`, rend 2 123 kWh évités, 36,7 % du froid du bâtiment, au lieu de 2 543 (39,3 %).

## `toit_frais_panneaux.py` : un toit blanc sous des panneaux

Le bâtiment de l'exemple, sans climatisation, chauffé au gaz, à Bordeaux, ombres chaque jour : 6 scénarios, le toit
nu, une nappe de panneaux à plat, des rangées au sud à 30° couvrant la moitié du toit, chacun sans et avec le toit
blanc neuf. Le script lit le bilan de l'étude, puis rejoue le fichier d'EnergyPlus du toit nu, de la nappe et des
rangées avec les sorties mensuelles de la face extérieure du toit, de novembre à mars.

Les chiffres obtenus le 13/12/2026 :

| Toit blanc neuf posé... | Degrés-heures de l'étage (°C.h) | Degrés-heures évités | Chauffage en plus (kWh) |
|---|---|---:|---:|
| sur le toit nu | 511 → 234 | 277 | 2 861 |
| sous la nappe à plat | 399 → 257 | 142 | 1 497 |
| sous les rangées au sud à 30° | 393 → 248 | 145 | 1 224 |

Les panneaux seuls, face au toit nu : chauffage +661 kWh sous les rangées, −64 kWh sous la nappe. De novembre à mars,
face au toit nu : le coefficient d'échange infrarouge du toit avec le ciel baisse de 50 % sous la nappe, de 43 % sous
les rangées ; l'aire du toit au soleil est divisée par 1,9 sous la nappe, par 3,7 sous les rangées ; le soleil absorbé
par le toit baisse de 50 % sous la nappe, de 62 % sous les rangées [M].

## Les limites

- Le banc du CSTB calcule les ombres tous les 30 jours : 1 % de chauffage en plus de trop sur la référence, rien sur
  le froid (voir plus haut).
- Le « 1,6 » du rapport n'est pas un calcul de ce script : c'est la lecture de sa figure 17 (22,2 % du froid du
  dernier étage), environ.
- La météo de La Rochelle est l'année type de PVGIS au point 46,160 N ; 1,150 O, une approche de la zone H2b, pas la
  météo du rapport, qui n'est pas publiée : d'où la fourchette de 0,54 à 1,64 autour de son 1,6.
- L'échange de 25 W/m².K et les consignes sont une inférence sur les conventions de COMETH, pas une lecture du rapport.
- Une année type : les chiffres absolus bougent d'un tirage à l'autre, les écarts entre cas moins.

# Un toit frais sur l'année

Un revêtement clair renvoie le soleil : le dernier niveau chauffe moins l'été. Il le renvoie aussi l'hiver, quand ce
soleil aidait le chauffage. Cette étude met les 2 côte à côte, et dit quand le compte ne tient pas.

## Le bâtiment

Celui du guide d'installation ([docs/INSTALLATION.md](../../docs/INSTALLATION.md), §4) : des bureaux de 2 niveaux à
Bordeaux, 30 × 12 m, construits entre 1975 et 1988, l'année type de PVGIS. Ici climatisés à 26 °C et chauffés au gaz,
pour que l'été et l'hiver se comptent en kWh, en euros et en CO2. Le toit d'origine : U = 0,70 W/m².K (3CL-DPE 2021,
toiture terrasse, période 1975-1988), absorption solaire 0,7 (teinte moyenne [H]), émissivité 0,9 (défaut d'EnergyPlus).

6 scénarios : le toit tel quel ; un revêtement blanc neuf (absorption 0,20), vieilli 3 ans sans entretien (0,344, formule
de Sleiman), entretenu ; le toit isolé par 20 cm (U = 0,19), seul puis peint en blanc. Chaque toit peint se compare au
même bâtiment sans la peinture : « isolé, toit neuf » face à « isolé 20 cm ».

## Ce que les chiffres supposent

3 hypothèses de Rayflect tirent le gain de cet exemple vers le haut. Elles sont mesurées par une contre-étude
rejouée le 10/12/2026, en kWh par m² du dernier étage. Ces kWh par m² datent d'avant le 13/12/2026 : sans les ponts
thermiques, et quand le plancher entre les 2 niveaux ne conduisait pas la chaleur ; ils ne sont pas rejoués. Le sens
tient avec le calcul d'aujourd'hui pour la première (le tableau « 2 lectures de la climatisation », plus bas) ; les
2 autres ne sont pas remesurées :

- **la climatisation tient 26 °C à toute heure**, la nuit et le week-end compris, quand le calcul réglementaire ne
  climatise qu'en occupation (30 °C hors occupation, méthode Th-BCE 2020, p. 24). En occupation seule, le froid évité
  passe de 9,06 à 4,38 kWh/m² du dernier étage (contre-étude). Cette consigne se règle maintenant :
  `[usage_regle] froid_reduit_c = "re2020"` (le tableau plus bas, « 2 lectures de la climatisation ») ;
- **le terrain « City »**, pris par défaut, abrite le toit du vent, qui l'échange moins avec l'air. En terrain « Country »
  (`terrain = "Country"`), le froid évité passe de 9,06 à 6,46 kWh/m² ;
- **le chauffage tient 19 °C sans réduit**. Avec un réduit à 16 °C hors occupation (`[usage_regle]
  chauffage_reduit_c = 16.0`), le chauffage en plus passe de 8,46 à 6,62 kWh/m².

Les chiffres plus bas sont ceux de l'exemple tel qu'il est écrit, sans ces réglages, sauf le tableau des 2 lectures
de la climatisation.

## La rejouer

Rayflect installé, depuis la racine du dépôt :

```bash
rayflect etude exemples/toit_frais/etude.toml
```

6 simulations d'une année, les ombres recalculées chaque jour : 10 à 15 minutes sur le poste d'essai. Les prix
du gaz et de l'électricité viennent d'Eurostat (réseau) ; ils se donnent dans `[energie]` pour un vrai contrat.

## Ce qu'elle rend

Calculé le 13/12/2026 avec l'exemple tel qu'il est écrit, EnergyPlus 25.2, ombres chaque jour : les ponts thermiques
sont comptés (depuis le 10/12/2026), et le plancher entre les 2 niveaux conduit la chaleur (depuis le 13/12/2026).
Besoins en kWh par an ; « évité » face à la référence de chaque scénario ; euros et CO2 : chauffage au gaz (rendement
0,9 [H]) et climatisation électrique (3 kWh de froid par kWh [H]), prix Eurostat 2026-S1 hors TVA, facteurs d'émission
du DPE.

| Scénario | Absorption | Froid évité | Chauffage en plus | Net (besoins) | Euros évités par an | CO2 évité, kg par an | Heures > 26 °C ressentis évitées, étage |
|---|---:|---:|---:|---:|---:|---:|---:|
| toit neuf | 0,20 | 2 543 (−39 %) | 2 707 (+14 %) | −164 | −86 | −624 | 139 |
| toit vieilli | 0,344 | 1 861 (−29 %) | 1 825 (+10 %) | +36 | −46 | −418 | 90 |
| toit entretenu | 0,20, borne haute | 2 543 | 2 707 | −164 | −86 | −624 | 139 |
| isolé, toit neuf (face à isolé 20 cm) | 0,20 | 807 (−14 %) | 656 (+5 %) | +151 | −3 | −146 | 39 |

Le tel quel : 19 120 kWh de chauffage, 6 463 kWh de froid, 2 863 € et 4 977 kg CO2 par an. Isolé 20 cm : 14 010 kWh de
chauffage, 5 722 kWh de froid, 2 195 €. La puissance de chauffage à installer ne change avec aucun toit : le jour de base
se joue sans soleil.

Ce que les 2 changements du calcul ont déplacé, sur le toit neuf (rejoué le 13/12/2026) :

| Calcul | Froid évité | Chauffage en plus | Net (besoins) | Euros évités par an |
|---|---:|---:|---:|---:|
| avant : `ponts_thermiques = false` et `planchers_adiabatiques = true` | 3 263 | 3 047 | +216 | −62 |
| le plancher conduit : `ponts_thermiques = false` seul | 2 639 | 2 653 | −14 | −70 |
| tel qu'écrit : ponts comptés, le plancher conduit | 2 543 | 2 707 | −164 | −86 |

Le plancher qui conduit fait l'essentiel de l'écart : la chaleur que le toit donne au dernier étage passe en partie
au niveau du dessous, et le blanc en évite moins. Avec les 2 lignes d'avant en tête de l'étude, le tableau d'avant le
13/12/2026 se retrouve au kWh près.

Les sections « 2 lectures de la climatisation », le climat, l'isolation et l'émissivité sont rejouées le 13/12/2026
dans les mêmes conditions que ce tableau. « Sous des panneaux photovoltaïques » et « Face au rapport du CSTB » ne le
sont pas : leurs chiffres sont ceux du calcul d'avant, et chaque section le dit.

## Ce qu'on en lit

- **Ça marche pour l'été** : un toit blanc neuf évite 39 % du froid de ce bâtiment peu isolé, et 139 des 400 heures
  d'occupation où l'étage dépasse encore 26 °C ressentis. Sans climatisation (le même bâtiment, calculé à part), les
  degrés-heures de l'étage tombent de 511 à 234 °C.h.
- **Ça ne marche pas sur la facture** : sur ce toit peu isolé, le chauffage en plus (+2 707 kWh) dépasse le froid
  évité (net −164 kWh). Le froid s'achète en électricité divisée par 3, la chaleur en gaz : l'année coûte 86 € et
  624 kg CO2 de plus.
- **L'encrassement divise le gain** : vieilli 3 ans, le toit évite 27 % de froid de moins que neuf (1 861 contre 2 543
  kWh). « Entretenu » est une borne haute : aucune source lue ne dit ce qu'un nettoyage rend.
- **Le toit isolé fond le gain, et le coût plus vite encore** : isolé à U = 0,19, le même blanc évite 3 fois moins de
  froid (807 kWh), mais coûte 4 fois moins de chauffage : le seul cas de l'étude où l'année est presque à l'équilibre
  en euros (−3 €), pas en CO2 (−146 kg : le DPE compte 0,227 kg CO2 par kWh de gaz, 0,064 par kWh d'électricité de
  climatisation).

## 2 lectures de la climatisation

Le même exemple rejoué en occupation seule (`[usage_regle] froid_reduit_c = "re2020"` : 26 °C de 8 h à 18 h en jours
ouvrés, heure légale, jours fériés fermés ; 30 °C le reste du temps), calculé le 13/12/2026, EnergyPlus 25.2,
ombres chaque jour. Besoins en kWh par an, bâtiment entier :

| Scénario | Froid évité, à toute heure | Froid évité, en occupation | Chauffage en plus (les 2) | Net, à toute heure | Net, en occupation | Euros évités, à toute heure | Euros évités, en occupation |
|---|---:|---:|---:|---:|---:|---:|---:|
| toit neuf | 2 543 (−39 %) | 1 181 (−28 %) | 2 707 | −164 | −1 526 | −86 | −208 |
| toit vieilli | 1 861 (−29 %) | 852 (−20 %) | 1 825 | +36 | −973 | −46 | −135 |
| toit entretenu | 2 543 | 1 181 | 2 707 | −164 | −1 526 | −86 | −208 |
| isolé, toit neuf (face à isolé 20 cm) | 807 (−14 %) | 380 (−10 %) | 656 | +151 | −276 | −3 | −41 |

Le tel quel en occupation seule : 4 205 kWh de froid au lieu de 6 463 (−35 %), le même chauffage (19 120 kWh), 2 655 €
au lieu de 2 863. La pointe de froid monte de 26,9 à 28,9 kW (le 19/7 à 15 h dans les 2 cas) : le bâtiment qui a
chauffé la nuit en garde la chaleur. L'étage passe plus d'heures d'occupation au-dessus de 26 °C ressentis (453 au lieu
de 400) : le matin, il part de plus haut.

En occupation seule, le froid évité par le toit blanc est divisé par 2, et le chauffage en plus ne bouge pas : le net
est négatif dans tous les cas, et le compte rendu dit « à savoir : le chauffage en plus dépasse le froid évité ».
Sur ce bâtiment de Bordeaux, le toit blanc ne se défend plus que par le confort (171 heures au-dessus de 26 °C
ressentis évitées à l'étage au lieu de 139, sur plus d'heures chaudes).

## Le climat fait basculer le net

Le même bâtiment climatisé, toit de la période, toit blanc neuf, rejoué à Marseille (43,296 N ; 5,370 E) et à Lille
(50,629 N ; 3,057 E), l'année type de PVGIS de chaque lieu, calculé à part le 13/12/2026 :

| Lieu | Froid évité | Chauffage en plus | Net (besoins) | Euros évités | CO2 évité, kg |
|---|---:|---:|---:|---:|---:|
| Marseille | 3 763 (−34 %) | 1 774 (+23 %) | +1 989 | +161 | −354 |
| Bordeaux | 2 543 (−39 %) | 2 707 (+14 %) | −164 | −86 | −624 |
| Lille | 699 (−49 %) | 2 914 (+8 %) | −2 215 | −275 | −717 |

Le net bascule entre Marseille et Lille, Bordeaux est juste sous la ligne. En CO2, le toit blanc ne gagne nulle part avec un
chauffage au gaz : un kWh de chaleur en plus émet environ 12 fois plus qu'un kWh de froid évité (gaz à 0,227 kg CO2
par kWh et rendement 0,9 ; électricité à 0,064 kg CO2 par kWh et 3 kWh de froid par kWh ; facteurs du DPE).
Vieilli 3 ans, le même toit fait +1 518 kWh et +124 € à Marseille, −1 445 kWh et −181 € à Lille.

## L'isolation du toit change tout

Le même toit blanc neuf sur 3 isolations du toit, calculé à part le 13/12/2026 : climatisé (froid évité, chauffage en
plus, euros évités) et sans climatisation (degrés-heures de l'étage).

| Toit | U, W/m².K | Froid évité | Chauffage en plus | Net | Euros évités | Degrés-heures évités |
|---|---:|---:|---:|---:|---:|---:|
| de la période | 0,70 | 2 543 (−39 %) | 2 707 (+14 %) | −164 | −86 | 277 (511 → 234) |
| 10 cm d'isolant | 0,36 | 1 447 (−24 %) | 1 311 (+8 %) | +136 | −22 | 160 (466 → 306) |
| 20 cm d'isolant | 0,19 | 807 (−14 %) | 656 (+5 %) | +151 | −3 | 89 (444 → 355) |

Le gain d'été fond avec l'isolant, le coût d'hiver plus vite encore. Isoler le toit sans le peindre change peu
l'étage l'été (511, 466, 444 °C.h, soit −13 % à 20 cm, quand le blanc seul fait −54 %) : c'est le blanc qui fait le
confort, l'isolant qui fait l'hiver.

## Sous des panneaux photovoltaïques

Cette section n'est pas rejouée : ses chiffres datent d'avant le 13/12/2026, sans les ponts thermiques et quand le
plancher entre les 2 niveaux ne conduisait pas la chaleur. Avec le calcul d'aujourd'hui, le toit nu donne 511 → 234
°C.h et 2 861 kWh de chauffage en plus ; les 2 lignes sous les panneaux ne sont pas remesurées.

Le même bâtiment sans climatisation, avec les panneaux de [exemples/photovoltaique](../photovoltaique/LISEZMOI.md),
calculé à part le 07/12/2026, sans les ponts thermiques (degrés-heures de l'étage ; chauffage en kWh par an ; la
ligne du toit nu est rejouée le 10/12/2026, inchangée) :

| Toit blanc neuf posé... | Degrés-heures évités | Chauffage en plus |
|---|---:|---:|
| sur le toit nu (780 → 239 °C.h) | 541 | 3 176 |
| sous la nappe à plat (544 → 277) | 267 | 1 667 |
| sous les rangées au sud à 30° (536 → 262) | 274 | 1 378 |

Sous les panneaux, le toit reçoit 2 fois moins de soleil : le blanc y gagne 2 fois moins l'été, et coûte 2 fois moins
l'hiver.

L'hiver, les rangées montent le chauffage (+747 kWh) quand la nappe le laisse presque inchangé (−39 kWh). Le bilan de la
face extérieure du toit, de novembre à mars, dit pourquoi. Les 2 poses masquent le ciel à peu près autant : l'échange
infrarouge du toit avec le ciel baisse de 50 % sous la nappe, de 43 % sous les rangées. Mais le soleil bas de l'hiver
allonge l'ombre des rangées : l'aire du toit au soleil est divisée par 4 sous les rangées, par 2 sous la nappe, et le
toit absorbe 62 % de soleil en moins sous les rangées, 50 % sous la nappe. Sous la nappe, le soleil perdu et le froid
du ciel évité se compensent ; sous les rangées, le soleil perdu l'emporte.

## Face au rapport du CSTB

Cette section n'est pas rejouée : « l'exemple » y désigne le calcul d'avant le 13/12/2026 (sans les ponts thermiques,
plancher entre les 2 niveaux qui ne conduit pas), soit 3 263 kWh et 47 % de froid évité par le toit neuf, au lieu de
2 543 kWh et 39 % aujourd'hui. Les kWh par m² du dernier étage ne sont pas remesurés avec le calcul d'aujourd'hui.

Le rapport du CSTB pour la DHUP, « Étude d'impact des peintures réfléchissantes mises en œuvre en toiture de bâtiments
tertiaires » (DEB/R2EB 2024-105, 25/06/2024),
[rt-re-batiment.developpement-durable.gouv.fr](https://rt-re-batiment.developpement-durable.gouv.fr/IMG/pdf/rapport_-_impact_des_peintures_reflechissantes_en_toiture_de_batiments_tertiaires.pdf),
simule avec COMETH des bâtiments types en zone H2b, absorption du toit 0,6 → 0,1 (p. 25). Bordeaux est en zone H2c.

Le bâtiment qui se compare au nôtre est leur bureau ancien : R+1, toit U = 0,5 (p. 31). Au dernier étage, la peinture y
évite 22,2 % du froid, environ 1,6 kWh/m² par an (fig. 17, p. 45), et ajoute 2,4 % de chauffage, environ 1,2 kWh/m²
(fig. 19, p. 46). Leurs autres chiffres portent sur d'autres bâtiments : 0,9 kWh/m² sur leur bureau récent (toit
U = 0,1), 3,5 sur leur commerce ancien (p. 45).

Nos pourcentages ne portent pas sur la même base : les 47 % de froid évité de l'exemple portent sur les 2 niveaux. Sur
le dernier étage seul, comme dans le rapport, c'est 57 % : 9,05 kWh évités par m² de toit, sur 15,8 kWh/m² de froid à
l'étage (contre-étude du 07/12/2026, rebâtie à part : 3 259 kWh évités au lieu des 3 263 de l'exemple, soit 9,06 kWh/m²
rejoués le 10/12/2026 ; le 15,8 et le 57 % ne le sont pas).

Le sens est le même que dans le rapport : un gain bien plus fort sur un toit peu isolé (p. 4, p. 46), ici de 47 % du
froid du bâtiment à U = 0,70 à 18 % à U = 0,19 ; un chauffage en plus qui peut annuler le gain (p. 4, p. 47) ; un gain
qui ne tient pas sans entretien (p. 5).

### D'où vient l'écart

Une contre-étude du 07/12/2026 a rebâti dans Rayflect leur bureau ancien, hypothèse par hypothèse. Elle n'est pas rejouée :
sa construction (leurs parois, la météo de La Rochelle) n'est pas dans le dépôt, et ses chiffres datent de l'ancienne
règle, qui ouvrait les fenêtres jusqu'à 3 °C de plus dehors que dedans (`fenetres_ouvertes_sous_climatisation = true`).
Seuls son premier chiffre et les 2 réglages rejoués plus haut le sont. Le froid évité, en kWh par m² du
dernier étage, passe de nos chiffres aux leurs :

- l'exemple tel qu'il est calculé : 9,06 (9,05 le 07/12/2026) ;
- absorption 0,6 → 0,1 au lieu de 0,7 → 0,2 : 8,47 ;
- toit à U = 0,5 au lieu de 0,70 : 6,86 ;
- échange du toit avec le dehors à 25 W/m².K, une convention : 3,08 ;
- froid en occupation seule (26 °C, 30 °C hors occupation) et chauffage réduit à 16 °C hors occupation : 1,51 ;
- leur bâtiment entier (R+1, leurs parois), à Bordeaux : 1,92 ;
- le même sur la météo de La Rochelle (zone H2b) : 0,65 ;
- le rapport : environ 1,6.

Le chauffage en plus de leur bâtiment rebâti vaut 1,7 kWh/m² dans Rayflect, environ 1,2 dans le rapport.

L'échange de 25 W/m².K pèse le plus. Dans Rayflect, il vient du vent sur le toit : le terrain « City », pris par
défaut, ramène le vent de la météo à 0,38 fois sa valeur, soit 0,9 m/s l'été à Bordeaux. C'est pourquoi la loi
h = 4 + 4 v (`convection_exterieure = "iso_6946"`) ne change presque rien : le toit neuf évite encore 45 % du froid du
bâtiment au lieu de 47 % (rejoué le 10/12/2026). Avec un échange de 25 W/m².K, le froid évité tombe de 9,05 à 3,97 kWh/m² (du 07/12/2026).

Ce qui est une inférence : que le CSTB prenne 25 W/m².K pour le froid vient de la méthode Th-BCE (§5.17), sur laquelle
repose COMETH. Aucune phrase du rapport ne le dit. Ce qui reste ouvert : leur météo H2b, que nous n'avons pas. La
Rochelle n'en est qu'une approche, d'où la fourchette de 0,65 à 1,92 autour de leur 1,6. Aucun défaut n'a été trouvé
dans le modèle du toit : les 2 séries de chiffres sont justes, chacune avec ses conventions.

## Ce qui reste à vérifier

- Le coefficient de vieillissement β = 0,76 (Sleiman et al. 2011) est cité par le code, l'article n'a pas été relu.
- L'émissivité change beaucoup le résultat : le même toit neuf à 0,25 au lieu de 0,9 évite 1 110 kWh de froid au lieu
  de 2 543, et baisse le chauffage de 392 kWh au lieu de le monter (rejoué le 13/12/2026). Elle se donne (`emissivite`), aucune valeur par
  matériau n'est retenue.
- Une année type ; les résultats absolus bougent d'un tirage à l'autre, les écarts entre scénarios moins.

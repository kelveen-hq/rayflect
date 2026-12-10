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
rejouée le 10/12/2026, en kWh par m² du dernier étage :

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

Les chiffres de cet exemple datent d'avant le 10/12/2026, quand Rayflect ne comptait pas les ponts thermiques ; ils ne
sont pas rejoués. Pour les retrouver, écrire `ponts_thermiques = false` en tête de l'étude ; sans cette ligne, les
ponts sont comptés et les besoins changent (rayflect.ponts_thermiques).

Calculé le 09/12/2026 et rejoué à l'identique le 10/12/2026 (avec `ponts_thermiques = false`), EnergyPlus 25.2, ombres chaque jour. Besoins en kWh par an ; « évité » face à la référence de
chaque scénario ; euros et CO2 : chauffage au gaz (rendement 0,9 [H]) et climatisation électrique (3 kWh de froid par
kWh [H]), prix Eurostat 2026-S1 hors TVA, facteurs d'émission du DPE.

| Scénario | Absorption | Froid évité | Chauffage en plus | Net (besoins) | Euros évités par an | CO2 évité, kg par an | Heures > 26 °C ressentis évitées, étage |
|---|---:|---:|---:|---:|---:|---:|---:|
| toit neuf | 0,20 | 3 263 (−47 %) | 3 047 (+19 %) | +216 | −62 | −693 | 216 |
| toit vieilli | 0,344 | 2 438 (−35 %) | 2 036 (+12 %) | +402 | −20 | −458 | 136 |
| toit entretenu | 0,20, borne haute | 3 263 | 3 047 | +216 | −62 | −693 | 216 |
| isolé, toit neuf (face à isolé 20 cm) | 0,20 | 1 142 (−18 %) | 673 (+6 %) | +469 | +23 | −144 | 88 |

Le tel quel : 16 338 kWh de chauffage, 6 886 kWh de froid, 2 572 € et 4 285 kg CO2 par an. Isolé 20 cm : 10 883 kWh de
chauffage, 6 191 kWh de froid, 1 867 €. La puissance de chauffage à installer ne change avec aucun toit : le jour de base
se joue sans soleil.

Les fenêtres restent fermées quand il fait plus chaud dehors que 26 °C (rayflect.aeration, depuis le 09/12/2026) : le
froid du tel quel baisse de 7 335 à 6 886 kWh, le froid évité par le toit ne bouge pas (3 264 kWh avant). Les sections
suivantes (« 2 lectures de la climatisation », le climat, l'isolation, l'émissivité, et les kWh/m² de la contre-étude
plus haut) sont rejouées le 10/12/2026 dans les mêmes conditions que ce tableau : sans les ponts thermiques
(`ponts_thermiques = false`), fenêtres fermées au-dessus de la consigne de froid. Seul l'enchaînement de « D'où vient
l'écart », plus bas, ne l'est pas.

## Ce qu'on en lit

- **Ça marche pour l'été** : un toit blanc neuf évite 47 % du froid de ce bâtiment peu isolé, et 216 des 489 heures
  d'occupation où l'étage dépasse encore 26 °C ressentis. Sans climatisation (le même bâtiment, calculé à part), les
  degrés-heures de l'étage tombent de 780 à 239 °C.h.
- **Ça ne marche pas sur la facture** : sur ce toit peu isolé, le chauffage en plus (+3 047 kWh) mange presque tout le
  froid évité (net +216 kWh, « proche de 0 »). Le froid s'achète en électricité divisée par 3, la chaleur en gaz :
  l'année coûte 62 € et 693 kg CO2 de plus.
- **L'encrassement divise le gain** : vieilli 3 ans, le toit évite 25 % de froid de moins que neuf (2 438 contre 3 263
  kWh). « Entretenu » est une borne haute : aucune source lue ne dit ce qu'un nettoyage rend.
- **Le toit isolé fond le gain, et le coût plus vite encore** : isolé à U = 0,19, le même blanc évite 3 fois moins de
  froid (1 142 kWh), mais coûte 4,5 fois moins de chauffage : le seul cas de l'étude où l'année se solde en euros
  (+23 €), pas en CO2 (−144 kg : le DPE compte 0,227 kg CO2 par kWh de gaz, 0,064 par kWh d'électricité de
  climatisation).

## 2 lectures de la climatisation

Le même exemple rejoué en occupation seule (`[usage_regle] froid_reduit_c = "re2020"` : 26 °C de 8 h à 18 h en jours
ouvrés, heure légale, jours fériés fermés ; 30 °C le reste du temps), calculé le 10/12/2026 sans les ponts thermiques, EnergyPlus 25.2,
ombres chaque jour. Besoins en kWh par an, bâtiment entier :

| Scénario | Froid évité, à toute heure | Froid évité, en occupation | Chauffage en plus (les 2) | Net, à toute heure | Net, en occupation | Euros évités, à toute heure | Euros évités, en occupation |
|---|---:|---:|---:|---:|---:|---:|---:|
| toit neuf | 3 263 (−47 %) | 1 578 (−35 %) | 3 047 | +216 | −1 469 | −62 | −212 |
| toit vieilli | 2 438 (−35 %) | 1 174 (−26 %) | 2 036 | +402 | −862 | −20 | −131 |
| toit entretenu | 3 263 | 1 578 | 3 047 | +216 | −1 469 | −62 | −212 |
| isolé, toit neuf (face à isolé 20 cm) | 1 142 (−18 %) | 577 (−13 %) | 673 | +469 | −96 | +23 | −26 |

Le tel quel en occupation seule : 4 494 kWh de froid au lieu de 6 886 (−35 %), le même chauffage (16 338 kWh), 2 353 €
au lieu de 2 572. La pointe de froid monte de 25,7 à 28,2 kW (le 19/7 à 14 h dans les 2 cas) : le bâtiment qui a
chauffé la nuit en garde la chaleur. L'étage passe plus d'heures d'occupation au-dessus de 26 °C ressentis (585 au lieu
de 489) : le matin, il part de plus haut.

En occupation seule, le froid évité par le toit blanc est divisé par 2, et le chauffage en plus ne bouge pas : le net
devient négatif dans tous les cas, et le compte rendu dit « à savoir : le chauffage en plus dépasse le froid évité ».
Sur ce bâtiment de Bordeaux, le toit blanc ne se défend plus que par le confort (285 heures au-dessus de 26 °C
ressentis évitées à l'étage au lieu de 216, sur plus d'heures chaudes).

## Le climat fait basculer le net

Le même bâtiment climatisé, toit de la période, toit blanc neuf, rejoué à Marseille (43,296 N ; 5,370 E) et à Lille
(50,629 N ; 3,057 E), l'année type de PVGIS de chaque lieu, calculé à part le 10/12/2026, sans les ponts thermiques :

| Lieu | Froid évité | Chauffage en plus | Net (besoins) | Euros évités | CO2 évité, kg |
|---|---:|---:|---:|---:|---:|
| Marseille | 4 645 (−40 %) | 2 173 (+35 %) | +2 472 | +191 | −435 |
| Bordeaux | 3 263 (−47 %) | 3 047 (+19 %) | +216 | −62 | −693 |
| Lille | 1 011 (−61 %) | 3 318 (+11 %) | −2 307 | −294 | −812 |

Le net bascule entre Marseille et Lille, Bordeaux est sur la ligne. En CO2, le toit blanc ne gagne nulle part avec un
chauffage au gaz : un kWh de chaleur en plus émet environ 12 fois plus qu'un kWh de froid évité (gaz à 0,227 kg CO2
par kWh et rendement 0,9 ; électricité à 0,064 kg CO2 par kWh et 3 kWh de froid par kWh ; facteurs du DPE).
Vieilli 3 ans, le même toit fait +1 978 kWh et +156 € à Marseille, −1 419 kWh et −186 € à Lille.

## L'isolation du toit change tout

Le même toit blanc neuf sur 3 isolations du toit, calculé à part le 10/12/2026, sans les ponts thermiques : climatisé (froid évité, chauffage en
plus, euros évités) et sans climatisation (degrés-heures de l'étage).

| Toit | U, W/m².K | Froid évité | Chauffage en plus | Net | Euros évités | Degrés-heures évités |
|---|---:|---:|---:|---:|---:|---:|
| de la période | 0,70 | 3 263 (−47 %) | 3 047 (+19 %) | +216 | −62 | 541 (780 → 239) |
| 10 cm d'isolant | 0,36 | 1 973 (−31 %) | 1 438 (+11 %) | +535 | +10 | 356 (749 → 393) |
| 20 cm d'isolant | 0,19 | 1 142 (−18 %) | 673 (+6 %) | +469 | +23 | 222 (741 → 519) |

Le gain d'été fond avec l'isolant, le coût d'hiver plus vite encore. Isoler le toit sans le peindre ne change presque
rien à l'étage l'été (780, 749, 741 °C.h) : c'est le blanc qui fait le confort, l'isolant qui fait l'hiver.

## Sous des panneaux photovoltaïques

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
- L'émissivité change beaucoup le résultat : le même toit neuf à 0,25 au lieu de 0,9 évite 1 454 kWh de froid au lieu
  de 3 263, et baisse le chauffage de 388 kWh au lieu de le monter. Elle se donne (`emissivite`), aucune valeur par
  matériau n'est retenue.
- Une année type ; les résultats absolus bougent d'un tirage à l'autre, les écarts entre scénarios moins.

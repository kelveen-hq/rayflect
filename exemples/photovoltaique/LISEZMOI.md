# Du photovoltaïque sur le toit, heure par heure

Ce que des panneaux produisent sur un bâtiment, ce que le bâtiment en consomme à la même heure, ce qui part sur le
réseau, et ce que les panneaux changent à l'été du dernier niveau, dont ils ombrent le toit.

## Le bâtiment

Celui du guide d'installation ([docs/INSTALLATION.md](../../docs/INSTALLATION.md), §4) : des bureaux de 2 niveaux à
Bordeaux, 30 × 12 m, construits entre 1975 et 1988, l'année type de PVGIS. 4 poses sur le même toit de 360 m² :

- **à plat** : l'élément sans réglage, une nappe horizontale à 0,3 m au-dessus du toit, sur la moitié de son aire ;
- **sud 30°** : des rangées de 1 m dans la pente, inclinées à 30° vers le sud, une tous les 2 m (couverture 0,5) ;
- **sud 30°, serré** : les mêmes, une tous les 1,1 m (couverture 0,9) ;
- **est-ouest 10°** : des rangées à 2 pans dos à dos, 10° vers l'est et vers l'ouest, serrées (couverture 0,9).

La profondeur des rangées (1 m) et leur retrait des bords (0,5 m) sont des hypothèses [H], à régler sur le projet.

## La rejouer

Rayflect installé, depuis la racine du dépôt :

```bash
rayflect etude exemples/photovoltaique/etude.toml
```

5 simulations d'une année, les ombres recalculées chaque jour : un peu plus de 10 minutes sur le poste d'essai, dont
près de 8 pour l'est-ouest et ses 26 pans. Chaque scénario photovoltaïque écrit `photovoltaique_horaire_<scénario>.csv`
à côté de `resultats.json` : les 8 760 heures de la production, de la consommation, du consommé sur place et du surplus.

## Ce qu'elle rend

Les chiffres de cet exemple datent d'avant le 10/12/2026, quand Rayflect ne comptait pas les ponts thermiques ; ils ne
sont pas rejoués. Pour les retrouver, écrire `ponts_thermiques = false` en tête de l'étude ; sans cette ligne, les
ponts sont comptés et les besoins changent (rayflect.ponts_thermiques).

Calculé le 07/12/2026, EnergyPlus 25.2, ombres chaque jour. Production après l'onduleur ; consommation : les
équipements des bureaux seuls (voir plus bas) ; sans batterie. Degrés-heures et heures au-dessus de 26 °C : le dernier
niveau, sous le toit.

| Scénario | kWc | Production, kWh | kWh par kWc | Consommé sur place, kWh | Surplus, kWh | Autoconsommation | Autoproduction | Degrés-heures (°C.h) | Heures > 26 °C | Chauffage, kWh |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| tel quel | | | | | | | | 780 | 623 | 17 409 |
| à plat | 32,4 | 34 058 | 1 051 | 15 714 | 18 345 | 46 % | 65 % | 544 | 532 | 17 370 |
| sud 30° | 31,3 | 38 693 | 1 235 | 16 246 | 22 447 | 42 % | 67 % | 536 | 536 | 18 156 |
| sud 30°, serré | 52,2 | 59 903 | 1 148 | 17 787 | 42 116 | 30 % | 74 % | 382 | 474 | 18 021 |
| est-ouest 10° | 51,5 | 53 860 | 1 046 | 17 583 | 36 277 | 33 % | 73 % | 418 | 488 | 17 407 |

L'autoconsommation est la part de la production consommée sur place ; l'autoproduction, la part de la consommation
couverte par la production. La consommation comptée vaut 24 169 kWh par an dans les 4 cas.

Par mois, pour la nappe à plat, l'autoconsommation va de 80 % en janvier à 35 % en juillet ; l'autoproduction, de 34 %
en décembre à 83 % en juillet.

## Ce qu'on en lit

- **Incliner au sud produit plus par kWc** : 1 235 kWh contre 1 051 à plat, +18 %. Un calcul pvlib (modèle PVWatts) sur
  la même météo, sans aucune ombre, donne 1 055 à plat et 1 247 au sud à 30° : les rangées espacées perdent environ 1 %
  à leur propre ombre.
- **Serrer les rangées remplit le toit, pas chaque panneau** : au sud à 30°, passer d'une rangée tous les 2 m à une
  tous les 1,1 m fait 67 % de kWc en plus, 55 % de production en plus, et 7 % de moins par kWc (1 148 contre 1 235),
  l'ombre d'une rangée sur la suivante en hiver.
- **Le surplus grandit plus vite que le consommé sur place.** Des bureaux consomment en semaine, de jour ; le soleil
  de l'été et des week-ends part sur le réseau. Doubler la puissance (de 31 à 52 kWc) ne fait consommer sur place que
  1 541 kWh de plus, et envoie 19 669 kWh de plus sur le réseau.
- **L'est-ouest étale la production**, mais sur ces bureaux il ne fait pas mieux que le sud serré : autoconsommation
  33 % contre 30 %, pour 6 043 kWh produits de moins.
- **Les panneaux ombrent le toit** : les degrés-heures du dernier niveau baissent de 780 à 544 avec la nappe, à 382 avec
  les rangées serrées. Ils ombrent aussi le toit l'hiver : le chauffage monte jusqu'à +747 kWh (+4 %) avec les
  rangées au sud ; la nappe, posée à plat au-dessus du toit, le laisse presque inchangé (−39 kWh). Les 2 poses
  masquent autant le ciel froid (l'échange infrarouge du toit avec le ciel baisse de 50 % sous la nappe, de 43 % sous
  les rangées), mais le soleil bas de l'hiver allonge l'ombre des rangées : de novembre à mars, le toit absorbe 62 % de
  soleil en moins sous les rangées, 50 % sous la nappe (bilan de sa face extérieure, recalculé le 07/12/2026 ; voir
  [exemples/toit_frais](../toit_frais/LISEZMOI.md)).

## Ce qui est compté, et ce qui ne l'est pas

Compté : les équipements des bureaux, d'après les scénarios conventionnels de la RE2020 (10,7 W/m² en occupation,
1,1 W/m² hors occupation, sans la chaleur des occupants), aux heures d'occupation que joue le calcul, à l'heure légale.

Pas compté ici : le chauffage (sans table `[energie]`, son énergie n'est pas connue ; avec `chauffage = "pac"` ou
`"electrique"`, il s'ajoute heure par heure), l'éclairage, les ventilateurs, l'eau chaude, les ascenseurs, les
serveurs. Ils se donnent par `consommation_en_plus_kw` (une puissance constante) ou par un `appareil` avec
`electrique = true`. La part consommée sur place est donc une borne basse pour un vrai bâtiment de bureaux.

Les euros : avec une table `[energie]`, l'achat évité se compte au prix de l'électricité de l'étude. Le surplus ne vaut
que le tarif qu'on donne (`tarif_du_surplus_eur_kwh`) : aucun tarif n'est supposé, sans lui il compte pour 0 €. Ni le
prix d'une installation, ni un temps de retour.

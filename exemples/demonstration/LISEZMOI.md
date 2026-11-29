# L'étude de démonstration

Un bâtiment de bureaux réel, 3 scénarios, 3 climats : de quoi voir en une figure ce que Rayflect compare.

![Degrés-heures d'inconfort par scénario et par climat](demonstration.svg)

## Ce qu'elle montre

- **Le bâtiment :** la maquette IFC du DigitalHub d'Aix-la-Chapelle, publiée par l'université RWTH. Pour l'exercice,
  il est posé à Bordeaux et supposé construit entre 1975 et 1988 : ce n'est pas l'étude du bâtiment réel.
- **Les 3 scénarios :** le bâtiment tel quel, des brise-soleil orientables pilotés sur la chaleur, des fenêtres
  ouvertes jour et nuit quand il fait plus frais dehors.
- **Les 3 climats :** l'année type, l'été réel le plus chaud depuis 2000, et ce même été décalé vers le climat de
  2040 à 2049.
- **L'indicateur :** les degrés-heures d'inconfort d'été de la pièce la plus chaude, à la façon de la RE2020. C'est
  un ordre de grandeur pour comparer des choix, pas le calcul réglementaire.

## La rejouer

Rayflect installé (voir [docs/INSTALLATION.md](../../docs/INSTALLATION.md)), depuis la racine du dépôt :

```bash
curl -L -o exemples/demonstration/DigitalHub_FM-ARC_v2.ifc https://raw.githubusercontent.com/RWTH-E3D/DigitalHub/master/Version_2/DigitalHub_FM-ARC_v2.ifc
```

```bash
rayflect etude exemples/demonstration/etude.toml
```

```bash
python exemples/demonstration/figure.py
```

Le calcul joue 9 simulations d'une année, en 4 minutes environ sur le poste d'essai. La météo est demandée à PVGIS et à Open-Meteo,
puis gardée en cache. Les données d'Open-Meteo sont gratuites pour un usage non commercial, et leur volume par heure
est limité : si le service refuse, attendre une heure.

Les résultats complets sont dans `exemples/demonstration/sorties/etude`, un dossier par climat, avec
`comparaison_des_climats.txt`. Vos chiffres peuvent s'écarter un peu de la figure : l'été le plus chaud est cherché
jusqu'à la dernière année entière, et les données des services évoluent.

# L'étude de démonstration

Des bureaux, 3 scénarios, 3 météos : de quoi voir en une figure ce que Rayflect compare.

![Degrés-heures d'inconfort par scénario et par météo](demonstration.svg)

La figure est rejouée avec la version 0.7.0. Le plancher bas y suit le nouveau défaut (Ue de la 3CL contre la loi
`air_amorti`, rayflect.exterieur) : l'inconfort du bâtiment tel quel monte, le classement des 3 scénarios ne change
pas. Les chiffres de la 0.6.2 reviennent avec `[sol]` et `loi = "constante"` dans les 2 études (vérifié pour l'étude
en ville).

## Ce qu'elle montre

- **Le bâtiment :** la maquette IFC du DigitalHub d'Aix-la-Chapelle, publiée par l'université RWTH. Pour l'exercice,
  il est posé à Bordeaux et supposé construit entre 1975 et 1988 : ce n'est pas l'étude du bâtiment réel.
- **Les 3 scénarios :** le bâtiment tel quel, des brise-soleil orientables pilotés sur la chaleur, des fenêtres
  ouvertes jour et nuit quand il fait plus frais dehors.
- **Les 3 météos :** l'année type de PVGIS ; l'année 2022 mesurée par Météo-France à l'aéroport de
  Bordeaux-Mérignac ; la même année, la température de l'air prise à la station de Bordeaux-Paulin, plus près du
  centre. Le partage du soleil entre direct et diffus et le rayonnement du ciel de 2022 viennent de NASA POWER.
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
rayflect etude exemples/demonstration/etude_en_ville.toml
```

```bash
python exemples/demonstration/figure.py
```

Les 2 études jouent 9 simulations d'une année, en 4 minutes environ sur le poste d'essai. La météo est demandée à PVGIS,
à Météo-France (data.gouv.fr, un fichier de 32 Mo pour la Gironde) et à NASA POWER, sans compte, puis gardée en cache.

Les résultats complets sont dans `exemples/demonstration/sorties` : un dossier par météo dans `etude`, avec
`comparaison_des_climats.txt`, et `etude_en_ville`. Vos chiffres peuvent s'écarter un peu de la figure, les données des
services évoluent. Si une version d'avant y a laissé des résultats, vider ce dossier d'abord : la figure lit tout ce
qu'elle y trouve.

Pour le climat de 2040 à 2049, écrire `climat = ["type", "ete_le_plus_chaud", "futur_chaud"]` et retirer
`source_de_l_annee_reelle` : ces climats viennent d'Open-Meteo, gratuit pour un usage non commercial seulement.

## D'où vient la météo

- PVGIS 5.3 (SARAH3, 2005 à 2023), © Union européenne, Centre commun de recherche.
- Météo-France, données climatologiques de base horaires, Gironde 2020 à 2024, mise à jour du 01/12/2026, Licence
  Ouverte 2.0 [S : https://www.data.gouv.fr/datasets/donnees-climatologiques-de-base-horaires/].
- NASA POWER, projet du centre de recherche Langley de la NASA, financé par la NASA Earth Science Division, CC BY 4.0,
  lu le 16/12/2026 [S : https://power.larc.nasa.gov/llms.txt].

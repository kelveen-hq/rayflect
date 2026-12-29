# Rayflect

Rayflect compare des choix de conception sobres sur un bâtiment, heure par heure, pour les architectes et les bureaux
d'études en esquisse et en avant-projet : il prépare le bâtiment, puis confie le calcul à EnergyPlus.

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24728036.svg)](https://doi.org/10.5281/zenodo.24728036)
[![Licence AGPL-3.0](https://img.shields.io/badge/licence-AGPL--3.0-blue.svg)](LICENSE)
[![Dernière version](https://img.shields.io/github/v/release/kelveen-hq/rayflect?label=version)](https://github.com/kelveen-hq/rayflect/releases/latest)

*[English version](README.en.md)*

![Le même bâtiment, 3 scénarios, 3 météos : degrés-heures d'inconfort](exemples/demonstration/demonstration.svg)

Des bureaux posés à Bordeaux pour l'exercice (la maquette est celle d'un bâtiment d'Aix-la-Chapelle), tels quels, avec
des brise-soleil orientables, puis avec les fenêtres ouvertes jour et nuit ; sous l'année type, puis sous l'année 2022
mesurée par Météo-France, à l'aéroport et en ville. Ouvrir les fenêtres fait mieux que les brise-soleil sous les 3
météos, et aucun des 2 ne suffit seul en 2022. L'étude se rejoue en 4 commandes :
[exemples/demonstration](exemples/demonstration/LISEZMOI.md).

## Essayer

Les commandes tiennent en quelques lignes ; le guide compte 20 minutes d'un poste vierge, surtout en téléchargements.
Il faut Python 3.11 ou plus récent, Git et [EnergyPlus 25.2](https://github.com/NREL/EnergyPlus/releases/tag/v25.2.0),
pas la plus récente. Dans un terminal, depuis le dossier où ranger le code :

```bash
git clone https://github.com/kelveen-hq/rayflect.git rayflect
cd rayflect
python -m venv .venv
```

Sous Windows, puis sous Linux et macOS :

```bash
.venv\Scripts\python -m pip install -e ".[essais,energyplus,maquette]"
.venv/bin/python -m pip install -e ".[essais,energyplus,maquette]"
```

Puis `rayflect cache` : si une ligne s'affiche, Rayflect est installé (sous Windows, la commande est
`.venv\Scripts\rayflect` ; ailleurs, `.venv/bin/rayflect`). La première étude, un immeuble de bureaux de 2 niveaux à
Bordeaux décrit par ses chiffres et 4 façons de le tenir au frais, est écrite en entier dans le
[guide d'installation](docs/INSTALLATION.md#4-une-première-étude-sans-maquette). Une fois son fichier `essai.toml`
créé :

```bash
rayflect etude essai.toml
```

Avec une maquette IFC : `rayflect releve batiment.ifc` dit ce qui a été lu et ce qui manque, puis
`rayflect modele mon_etude.toml` écrit un fichier d'étude à remplir.

## Ce qu'on peut comparer

- **Protections solaires** : casquettes, joues, lames fixes, saisonnières ou pilotées, brise-soleil orientables
  manœuvrés par des occupants, balcons, stores en toile ; et les fermetures que le bâtiment a déjà.
- **Végétation** : arbres, pergolas, plantes grimpantes, murs végétalisés, avec une plantation âge par âge.
- **Enveloppe** : vitrage, parois, ponts thermiques de la 3CL-DPE 2021, toit frais, mur Trombe, serre accolée, toiture végétalisée.
- **Air** : fenêtres qu'on ouvre, ventilation mécanique et de nuit, capteur solaire à air en façade.
- **Énergie** : photovoltaïque heure par heure, systèmes de chauffage et de froid, sondes géothermiques.
- **Ce qu'on lit** : degrés-heures d'inconfort, besoins de chauffage et de froid, d'où vient la chaleur et où elle
  part, lumière du jour et éblouissement, carbone des matériaux ajoutés, retour sur les coûts que l'étude donne.
- **Sous quel climat** : l'année type, une année réelle, l'été le plus chaud depuis 2000, le climat des années 2040.
  `rayflect proposer` part des objectifs et cherche les mesures qui les tiennent.

Le détail, les modules et les vérifications : [docs/CONTENU.md](docs/CONTENU.md).
Quelle entrée suffit pour quelle question (chiffres, emprise et hauteur, maquette) :
[docs/NIVEAU_DE_DETAIL.md](docs/NIVEAU_DE_DETAIL.md).
## Un compte rendu réel

Extrait de [exemples/ponts_thermiques](exemples/ponts_thermiques/LISEZMOI.md) : 16 logements sur 4 niveaux à
Bordeaux, construits entre 1989 et 2000, tels quels puis avec les murs isolés par 12 cm à l'extérieur (calcul du
19/12/2026, EnergyPlus 25.2).

| | tel quel | murs isolés par l'extérieur |
|---|---:|---:|
| ponts thermiques, W/K | 370 | 130 |
| besoin de chauffage sans ponts, kWh | 31 019 | 26 103 |
| besoin de chauffage avec ponts, kWh | 40 553 | 29 723 |
| gain de l'isolation par l'extérieur, sans ponts | | 4 916 kWh (16 %) |
| gain de l'isolation par l'extérieur, avec ponts | | 10 830 kWh (27 %) |

Compter les ponts double le gain de l'isolation par l'extérieur dans cet immeuble. Le compte rendu dit aussi ce qui
est supposé, comme la place des fenêtres dans le mur, marquée `[H]`.

## Ce que Rayflect ne fait pas

- **Il n'atteste pas.** C'est un outil pour choisir, pas un calcul réglementaire : il donne l'ordre de grandeur des
  indicateurs de la RE2020, jamais une attestation.
- **Son calcul absolu s'écarte des consommations relevées.** Sur le gaz de 30 bâtiments de Gironde et de
  30 de Loire-Atlantique, la médiane du rapport calculé / mesuré est 0,53 et 0,90 ; 27 % et 30 % des bâtiments
  tiennent le critère posé avant le calcul, pour 50 % visés (rejoué le 24/12/2026) :
  [verification/consommations_mesurees](verification/consommations_mesurees/LISEZMOI.md). Lire les chiffres
  absolus comme un ordre de grandeur, et comparer les scénarios entre eux.
- **Ses années réelles par défaut sous-estiment la chaleur d'été.** Les années d'Open-Meteo donnent 0,56 à 0,98 fois
  les degrés-heures au-dessus de 26 °C de la station Météo-France voisine (8 villes, 2020 à 2024), surtout l'après-midi ;
  à Strasbourg en 2022, l'inconfort d'été sort 38 % plus haut sous la station de l'aéroport, le classement des scénarios restant le
  même. Pour le confort d'été, la source `station` est conseillée quand une station est à moins de 25 km. L'îlot de
  chaleur, environ +1 °C les nuits d'été en centre-ville, n'est pas calculé ; avec cette source, la température vient
  par défaut de la station la plus proche, souvent en centre-ville, parfois dans un parc :
  [verification/chaleur_d_ete_des_sources](verification/chaleur_d_ete_des_sources/LISEZMOI.md),
  [verification/ilot_de_chaleur](verification/ilot_de_chaleur/LISEZMOI.md).
- **Il ne suppose aucun coût.** Sans coût saisi dans l'étude, aucun retour en euros ne sort. Des coûts de référence
  publiés (ADEME, CSTB, Plante & Cité : isolation, fenêtres, ventilation, pompes à chaleur, photovoltaïque, végétation,
  toit clair ; prix non actualisés) existent à la demande, mesure par mesure, et rendent alors le retour en fourchette ; jamais en
  silence, et aucun pour les protections solaires, faute de source publique : [exemples/couts_de_reference](exemples/couts_de_reference/LISEZMOI.md).
- **Il a des trous connus** : pas de lumière point par point, ni de murs-rideaux ou de fenêtres de toit dans les
  maquettes ; la liste : [docs/CONTENU.md](docs/CONTENU.md#ce-qui-ny-est-pas-encore), [feuille de route](docs/FEUILLE_DE_ROUTE.md).
- **Il n'a pas d'interface** : tout se lance par la commande `rayflect`.

## D'où viennent les valeurs

Chaque valeur d'une étude porte sa marque : `[S]` lue dans une source citée, `[D]` déduite d'une valeur lue, `[H]`
hypothèse à remplacer. Une valeur sans marque est refusée, et ce qui manque se demande au lieu de se deviner. Une
hypothèse lourde prise par défaut dit son poids dans le compte rendu. C'est l'argument de Rayflect : on voit ce qui
tient le résultat, et on peut le contester.

Rayflect ne redistribue aucune donnée : il les demande à des services publics (PVGIS, IGN et BD TOPO, RNB, BDNB,
Eurostat, Open-Meteo, Météo-France, NASA POWER, Base Empreinte de l'ADEME), les contrôle et les garde dans un cache
hors du dépôt. Les données d'Open-Meteo, utilisées par défaut pour les années réelles, et toujours pour l'été le plus
chaud et le climat de 2040, sont gratuites pour un usage non commercial seulement ; une année réelle peut aussi venir
de la station Météo-France la plus proche et de NASA POWER, sans compte (`source_de_l_annee_reelle = "station"`), et
prend alors par défaut la température de la station la plus proche, souvent celle du centre-ville
(`temperature_a_la_station_la_plus_proche = false` la retire). Le tableau complet, les licences et les choix de calendrier sont dans [docs/DONNEES.md](docs/DONNEES.md).

## Participer

- **Une question, une idée, une étude à partager** : les [Discussions](https://github.com/kelveen-hq/rayflect/discussions).
- **Une erreur, un plantage** : un [ticket](https://github.com/kelveen-hq/rayflect/issues/new/choose), avec le fichier d'étude.
- **Un premier pas** : les tickets [good first issue](https://github.com/kelveen-hq/rayflect/labels/good%20first%20issue)
  (sourcer une valeur, traduire un guide). Ce qui est prévu est dans les tickets et dans la
  [feuille de route](docs/FEUILLE_DE_ROUTE.md).
- **Une contribution** : lire [CONTRIBUER.md](CONTRIBUER.md), puis proposer une demande de fusion.
- Une faille de sécurité : [SECURITY.md](SECURITY.md). Les [règles de conduite](CODE_OF_CONDUCT.md) valent pour tous.
- **Les versions** : le [journal des versions](CHANGELOG.md). Ce dont Rayflect a le plus besoin : des architectes et
  des bureaux d'études qui l'éprouvent sur de vrais projets.

## Citer et licence

Pour citer Rayflect : [CITATION.cff](CITATION.cff), ou le DOI
[10.5281/zenodo.24728036](https://doi.org/10.5281/zenodo.24728036), qui renvoie à toutes les versions archivées.

Copyright (C) 2025-2026 Paul Trément. Logiciel libre sous licence publique générale GNU Affero, version 3 ou
ultérieure (AGPL-3.0-or-later), fourni sans aucune garantie : [LICENSE](LICENSE). Ce choix découle de Honeybee, sous
AGPL-3.0, sur lequel Rayflect s'appuie : les modifications se redistribuent sous la même licence, y compris en service
en ligne.

Ce logiciel est porté par Kelveen, à Bordeaux : [kelveen.com](https://kelveen.com).

# Installer Rayflect et jouer une première étude

Ce guide part d'un poste vierge et finit sur un tableau de résultats. Compter 20 minutes, dont l'essentiel en
téléchargements. Il a été rejoué depuis un dossier neuf le 28/11/2026, sur un poste où Python, Git et EnergyPlus étaient
déjà là : 13 secondes pour récupérer le code, 6 minutes pour l'installer, 75 secondes pour la première étude. La
première étude (point 4) et le tableau de ses résultats ont été rejoués le 10/12/2026 sur un autre poste Windows 11 :
2 minutes 54 pour l'étude telle qu'écrite, et les chiffres du tableau retrouvés à l'identique.

Rayflect se lance en ligne de commande : il n'a pas encore de fenêtre ni de boutons. Il a été joué sous
Windows 11 avec Python 3.13 et EnergyPlus 25.2. Les commandes pour Linux et macOS sont données quand elles
diffèrent ; elles n'ont pas été essayées sur ces systèmes.

## 1. Ce qu'il faut sur le poste

| Logiciel | Version | Où le prendre | À quoi il sert |
|---|---|---|---|
| Python | 3.11 ou plus récent ; essayé en 3.13 | [python.org](https://www.python.org/downloads/) | Faire tourner Rayflect |
| EnergyPlus | 25.2, pas la plus récente | [version 25.2.0](https://github.com/NREL/EnergyPlus/releases/tag/v25.2.0) | Le calcul thermique et lumineux |
| Git | toute version récente | [git-scm.com](https://git-scm.com) | Récupérer le code |

Sous Windows, prendre de préférence le Python de python.org. Celui du Microsoft Store fonctionne aussi (c'est avec
lui que ce guide a été rejoué), mais il range le cache dans un dossier à lui : le chemin que rend `rayflect cache`
n'est alors pas le vrai, qui est sous `AppData\Local\Packages\PythonSoftwareFoundation...\LocalCache\Local\rayflect`.

EnergyPlus s'installe à son emplacement par défaut (`C:\EnergyPlusV25-2-0` sous Windows). Rayflect le trouve
là sans réglage. La page de téléchargement d'energyplus.net propose une version plus récente (26.2 au
01/12/2026) : prendre la 25.2 par le lien du tableau, choisir le fichier de son système. Si plusieurs versions sont
installées, la plus récente est prise. Une autre version peut marcher, mais les résultats ne sont vérifiés qu'avec la
25.2 : le compte rendu d'une étude le signale.

## 2. Installer

Dans un terminal, depuis le dossier où ranger le code :

```bash
git clone https://github.com/kelveen-hq/rayflect.git rayflect
```

```bash
cd rayflect
```

```bash
python -m venv .venv
```

Sous Windows :

```bash
.venv\Scripts\python -m pip install -e ".[essais,energyplus,maquette]"
```

Sous Linux et macOS :

```bash
.venv/bin/python -m pip install -e ".[essais,energyplus,maquette]"
```

Les 3 groupes entre crochets : `energyplus` pour calculer, `maquette` pour lire les fichiers IFC et DXF,
`essais` pour rejouer les essais du dépôt. Pour retrouver exactement les versions du poste d'essai :

```bash
.venv\Scripts\python -m pip install -r verrouillage.txt
```

## 3. Vérifier que tout est en place

Sous Windows, la commande est `.venv\Scripts\rayflect` ; ailleurs, `.venv/bin/rayflect`. La suite du guide
écrit `rayflect` tout court (pour l'écrire ainsi, activer l'environnement : `.venv\Scripts\activate` sous Windows,
`source .venv/bin/activate` ailleurs).

```bash
rayflect cache
```

rend le dossier où seront rangées la météo et les cartes téléchargées. Si cette ligne s'affiche, Rayflect est
installé.

```bash
.venv\Scripts\python -m pytest
```

(ailleurs : `.venv/bin/python -m pytest`)

rejoue les essais du dépôt, en 8 minutes environ ; le premier passage prend sur le réseau la météo de référence des
cas d'épreuve. Une trentaine d'essais « skipped » est normale : ils lisent des maquettes d'essai qui ne sont pas dans
le dépôt. Sans EnergyPlus, ceux qui en dépendent sont sautés aussi : plusieurs centaines d'essais « skipped » veulent
dire qu'EnergyPlus n'a pas été trouvé.

Si presque tous les essais finissent en erreur avec `PermissionError` sur un dossier `pytest-of-...`, pytest n'a pas le
droit d'écrire dans son dossier temporaire : lui en donner un autre par `--basetemp un_dossier_a_vous`.

## 4. Une première étude, sans maquette

Créer un fichier `essai.toml` avec ce contenu (le tableau de résultats plus bas demande 2 changements, dits après la
commande). Il décrit un immeuble de bureaux de 2 niveaux à Bordeaux par
ses chiffres, et compare 4 façons de le tenir au frais.

```toml
usage = "bureau"
periode = "1975_1988"
ombres_tous_les_n_jours = 30        # un calcul rapide pour un premier essai ; 1 par défaut

[lieu]
latitude = 44.841
longitude = -0.570

[batiment]
longueur_m = 30.0
largeur_m = 12.0
niveaux = 2
hauteur_d_etage_m = 3.0
vitrage_m2 = { S = 60.0, N = 40.0 }

[[scenario]]
nom = "tel quel"

[[scenario]]
nom = "casquettes"
[[scenario.element]]
type = "casquette"
profondeur_m = 1.0
orientations = ["S"]

[[scenario]]
nom = "nuit ouverte"
[[scenario.element]]
type = "ouvrants"
heures = [0, 24]
traversant = true

[[scenario]]
nom = "les 2"
[[scenario.element]]
type = "casquette"
profondeur_m = 1.0
orientations = ["S"]
[[scenario.element]]
type = "ouvrants"
heures = [0, 24]
traversant = true
```

Puis :

```bash
rayflect etude essai.toml
```

Le premier lancement demande le réseau : la météo du lieu est prise à PVGIS, le service de la Commission
européenne, puis gardée dans le cache. La commande annonce ses étapes, puis un pourcentage et le temps restant.
Cette étude prend de 1 à 3 minutes selon le poste.

À la fin s'affichent : ce qui a été supposé et d'où vient chaque valeur, ce qui reste à demander, puis les
tableaux. Les mêmes résultats sont écrits dans `sorties/essai/resultats.json`, à côté du fichier d'étude.

Telle qu'écrite, cette étude ne climatise pas : elle rend le besoin de chauffage et les degrés-heures d'inconfort d'été,
pas de besoin de froid. Pour retrouver le tableau ci-dessous, ajouter `climatisation = true` en haut du fichier (avant
`[lieu]`) et retirer la ligne `ombres_tous_les_n_jours` ; ce calcul, ombres chaque jour, est bien plus long (de 6 à
12 minutes pour les 4 scénarios, selon le poste). Pour la colonne « en occupation seule », ajouter aussi `[usage_regle]`
et `froid_reduit_c = "re2020"` (voir plus bas).

Climatisée (`climatisation = true`), l'étude tient 26 °C à toute heure, nuit et week-end compris, et le compte rendu le
dit. Le calcul réglementaire ne climatise qu'en occupation : `[usage_regle] froid_reduit_c = "re2020"` monte la
consigne à 30 °C hors occupation (méthode Th-BCE 2020, p. 24). Sur cette étude, ombres chaque jour, calculée le
19/12/2026 avec EnergyPlus 25.2, ponts thermiques comptés et plancher bas sur terre-plein (par défaut), le besoin de
froid en kWh par an :

| Scénario | Froid à toute heure | Froid en occupation seule | Pointe de froid, kW |
|---|---:|---:|---:|
| tel quel | 8 578 | 5 285 (−38 %) | 28,8 → 32,1 |
| casquettes | 6 046 | 3 929 (−35 %) | 26,0 → 28,1 |
| nuit ouverte | 4 106 | 3 334 (−19 %) | 26,7 → 27,6 |
| les 2 | 3 217 | 2 722 (−15 %) | 24,1 → 24,7 |

Le chauffage est le même dans les 2 colonnes (20 357 kWh tel quel ; 49,5 kW au jour de base) ; les casquettes le
montent à 22 776 kWh, car elles prennent du soleil de novembre à avril. Une casquette de 1 m est profonde pour une baie
de 1,40 m : le compte rendu le signale et la joue telle quelle. Avec 0,55 m, la même étude rend 6 723 kWh de froid à
toute heure et 21 748 kWh de chauffage. L'étude telle qu'écrite plus haut (ombres tous les 30 jours, sans
climatisation) donne un chauffage un peu différent : 21 687 kWh tel quel, 49,6 kW au jour de base. La pointe de froid
monte quand on ne climatise qu'en occupation : le bâtiment qui a chauffé la nuit en garde la chaleur. Tel quel, elle
tombe le 19/7 à 15 h, 38,3 °C dehors.

Depuis le 19/12/2026, le plancher sur terre-plein prend le Ue de la 3CL contre la loi `air_amorti`, au lieu de Upb
contre 18 °C (rayflect.exterieur, `verification/plancher_bas`). Le calcul du 16/12/2026 donnait 6 463, 4 567, 3 625 et
2 854 kWh de froid à toute heure, 4 205, 3 195, 3 015 et 2 477 en occupation seule, 19 120 kWh de chauffage et 48,6 kW
au jour de base tel quel ; une table `[sol]` avec `loi = "constante"` le rend. Les chiffres publiés ici jusqu'à la
version 0.6.1 (6 988 kWh de froid et 19 461 de chauffage tel quel) dataient d'avant la 0.6.0, où le plancher entre 2
niveaux chauffés s'est mis à conduire la chaleur ; `planchers_adiabatiques = true` les rendait au kWh près avant le
19/12/2026 (pas vérifié depuis, avec la table `[sol]`).

Les ponts thermiques (166 W/K, 14 % des pertes par l'enveloppe, ψ de la 3CL empruntés aux logements [H]) montent le
chauffage de 19 % et la puissance au jour de base de 9 % ; le froid à toute heure monte de 1 à 5 %, celui en occupation
seule de −1 à +3 %. Avec `ponts_thermiques = false`, la même étude rend : froid à toute heure 8 458, 5 883, 3 933 et
3 061 kWh, en occupation seule 5 315, 3 916, 3 257 et 2 655 kWh, chauffage 17 153 kWh et 45,6 kW au jour de base tel
quel.

Climatisée, l'étude ferme les fenêtres tant qu'il fait plus chaud dehors que la consigne de froid de l'heure : elles ne
laissent entrer que de l'air plus frais que ce que tient la climatisation (rayflect.aeration). Avant le 09/12/2026,
elles s'ouvraient selon la seule règle de la RE2020, jusqu'à 3 °C de plus dehors que dedans [S], climatisation en
marche. Sur cette étude, sans ponts thermiques, à toute heure, l'ancienne règle donne 8 907, 6 331, 5 809 et 4 907 kWh
de froid, et une pointe de 73,1 kW pour la nuit ouverte (le 13/9 à 11 h ; calcul du 19/12/2026). Le détail, compté le
09/12/2026 avec l'ancien plancher : 12,8 m³/s d'air à 28,5 °C entraient par des ouvrants traversants, que la
climatisation refroidissait et séchait. Les heures à la fois fenêtres ouvertes et froid appelé passent de 340 à 231 tel
quel, de 452 à 232 nuit ouverte : il en reste, quand l'air du dehors, plus frais que 26 °C, ne suffit pas à tenir la
consigne. `fenetres_ouvertes_sous_climatisation = true` rend l'ancienne règle.

## 5. Avec une vraie maquette

```bash
rayflect releve batiment.ifc
```

dit ce qui a été lu dans la maquette, et ce qui y manque. Puis :

```bash
rayflect modele mon_etude.toml
```

écrit un fichier d'étude commenté, à remplir : la maquette, l'adresse, l'usage, les scénarios. Tout ce qu'une
étude peut régler est décrit en tête de `src/rayflect/etude.py`.

Sans maquette, une emprise suffit : un polygone GeoJSON en WGS 84 avec sa hauteur et ses niveaux en attributs
(`hauteur` ou `height`, `nombre_d_etages` ou `building:levels`) devient un bâtiment commun, sans réseau, que l'étude
joue par `maquette = "batiment.json"` :

```bash
rayflect releve emprise.geojson --sortie batiment.json
```

Ce qui manque au fichier est à demander ; le compte rendu dit les noms d'attributs à ajouter
([docs/CONTENU.md](CONTENU.md), `rayflect releve --adresse` pour partir d'une adresse française).

## 6. L'étude de démonstration

Le dépôt porte une étude complète à rejouer : des bureaux, 3 scénarios, 3 météos, et la figure du
README. Elle demande de télécharger une maquette publique, et son calcul prend 4 minutes sur le poste d'essai :
[exemples/demonstration](../exemples/demonstration/LISEZMOI.md).

## 7. Quand ça ne marche pas

| Ce qui s'affiche | Ce que ça veut dire | Quoi faire |
|---|---|---|
| `ÉTUDE NON JOUÉE : ...` | Le fichier d'étude a un défaut ; la suite du message dit lequel | Corriger la ligne nommée |
| `EnergyPlus est introuvable sur ce poste` | EnergyPlus n'est pas installé, ou pas à son emplacement par défaut | L'installer comme au point 1 |
| `météo inutilisable` | Le fichier rendu par PVGIS a un défaut que le contrôle n'a pas pu réparer | Donner un fichier météo par `meteo = "fichier.epw"` dans `[lieu]` |
| `lieu à demander` | L'adresse n'a pas été trouvée | Donner `latitude` et `longitude` |
| `EnergyPlus a rendu un calcul fautif` | EnergyPlus a signalé une erreur grave | Lire le fichier `eplusout.err` du scénario, dont le chemin est donné |
| `Open-Meteo refuse` | Le volume gratuit de l'heure est épuisé (climats réels et futurs) | Attendre une heure ; ce qui est déjà reçu est gardé dans le cache |
| Un calcul très long | Les ombres sont recalculées chaque jour, et le bâtiment a beaucoup de masques | `ombres_tous_les_n_jours = 7` dans le fichier d'étude |

## 8. Ce que Rayflect va chercher sur le réseau

Rien n'est envoyé d'autre que la position du bâtiment ou l'adresse tapée. Tout ce qui est reçu est gardé dans
le cache et n'est pas redemandé.

| Donnée | Service | Quand |
|---|---|---|
| Météo d'une année type | [PVGIS](https://re.jrc.ec.europa.eu/pvg_tools/fr/), Commission européenne | À chaque nouveau lieu, sauf si un fichier météo est donné |
| Position d'une adresse | Géocodeur de l'[IGN](https://geoservices.ign.fr), France | Si le lieu est donné par une adresse |
| Commune, altitude | Services de l'IGN | Pour compléter le lieu ; sans réponse, le calcul continue |
| Bâtiments voisins | BD TOPO de l'IGN, France | Si l'étude demande `voisins = true` |
| Prix de l'énergie | Eurostat | Si l'étude porte une table `[energie]` sans prix |
| Une année réelle, le climat de 2040 à 2049 | [Open-Meteo](https://open-meteo.com) (ERA5, CMIP6) | Si l'étude demande un `climat` autre que l'année type ; gratuit pour un usage non commercial seulement |
| Une année réelle mesurée | [Météo-France](https://www.data.gouv.fr/datasets/donnees-climatologiques-de-base-horaires/) par data.gouv.fr (un fichier de 12 à 60 Mo par département), [NASA POWER](https://power.larc.nasa.gov) | Si l'étude demande `source_de_l_annee_reelle = "station"` ; sans compte |

Sans réseau, une étude se joue avec des coordonnées, un fichier météo donné et `voisins = false`.

## 9. Brancher un assistant par MCP

Un assistant qui parle le protocole MCP (Model Context Protocol) peut lire un relevé, écrire une étude, la jouer et lire
son compte rendu, sur un seul dossier de travail du poste. Le serveur demande un paquet de plus :

```bash
.venv\Scripts\python -m pip install -e ".[mcp]"      # Windows
.venv/bin/python -m pip install -e ".[mcp]"          # Linux, macOS
```

Il se lance par `rayflect mcp <dossier de travail>` et parle par l'entrée et la sortie du programme (stdio) : aucun
port n'est ouvert. C'est le client MCP qui le lance ; la plupart se règlent par un fichier JSON de cette forme (le nom
et l'emplacement du fichier dépendent du client) :

```json
{
  "mcpServers": {
    "rayflect": {
      "command": "C:/chemin/vers/rayflect/.venv/Scripts/rayflect.exe",
      "args": ["mcp", "C:/chemin/vers/mon_dossier_d_etudes"]
    }
  }
}
```

Le serveur offre 4 outils :

| Outil | Ce qu'il fait |
|---|---|
| `releve` | Lit une maquette IFC, des plans DXF, une emprise GeoJSON ou un bâtiment commun du dossier ; rend le relevé, ce qui manque et, pour une emprise, la note de confiance. Avec `sortie`, une emprise s'écrit en bâtiment commun |
| `ecrire_etude` | Écrit un fichier d'étude (TOML) dans le dossier, lu avant d'être écrit : une clé inconnue est refusée avec la liste des clés connues |
| `jouer_etude` | Lance le calcul en arrière-plan et rend un identifiant |
| `etat_ou_resultats` | L'avancement (étape, part faite, temps restant) ; à la fin, le compte rendu de `rayflect etude` : ce qui est à demander, les hypothèses, puis les chiffres |

Les chiffres sont ceux de `rayflect etude` sur le même fichier : le 11/12/2026, `exemples/volets_roulants` joué par le
serveur (lancé en stdio par le client du paquet `mcp`) et par `rayflect etude` a donné un `resultats.json` identique à
la durée du calcul près ; 80 secondes de bout en bout par le serveur, lancement compris, et 78 secondes par la
commande [S : mesuré sur le poste d'essai, Windows 11, EnergyPlus 25.2].

**Les garde-fous.**

- Le serveur ne lit et n'écrit que dans le dossier donné au lancement. Tout chemin reçu est résolu, liens compris, et
  refusé s'il en sort (par `..`, par un chemin absolu ou par un lien) ; de même les fichiers qu'une étude désigne
  (maquette, plans, météo, fichier d'un élément).
- Rien n'est remplacé : un fichier existant est refusé, et l'assistant choisit un autre nom ; une étude rejouée écrit
  ses résultats dans un nouveau dossier (`sorties/etude_2`, `sorties/etude_3`...).
- Un seul calcul à la fois : un second `jouer_etude` est refusé en disant lequel tourne.
- Une erreur revient à l'assistant en texte clair, qui dit quoi corriger, jamais en trace Python.
- Aucun outil n'appelle le réseau de lui-même : pas de relevé par adresse par le serveur (le faire par
  `rayflect releve --adresse`, puis donner le bâtiment commun écrit). Le calcul, lui, va chercher ce que dit le point 8
  quand l'étude le demande, à commencer par l'année type de PVGIS quand elle ne donne pas de fichier météo. Sans
  réseau, le calcul s'arrête sur une erreur qui dit de donner un fichier météo du dossier par `[lieu] meteo`, des
  coordonnées plutôt qu'une adresse, et `voisins = false`.

**Les limites.** Le calcul vit dans le processus du serveur : il n'y a pas de reprise, et une étude en cours est perdue
si le serveur s'arrête (client fermé, poste éteint) ; il faut la rejouer. Les calculs lancés ne sont connus que du
serveur qui les a lancés : après un redémarrage, les résultats restent dans `sorties/`, mais `etat_ou_resultats` ne les
connaît plus. `rayflect proposer` n'a pas encore d'outil.

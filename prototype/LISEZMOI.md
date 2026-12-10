# Prototype

Les 7 scripts de ce dossier sont les premiers essais de bout en bout de Rayflect, écrits avant la commande `rayflect` :
chacun lance un calcul EnergyPlus sur un cas à part (composants, IFC, implantation, lames est-ouest, protections, VMC, voisins).
Ils se lancent à la main, `python prototype/<script>.py`, avec l'usage écrit en tête de chacun ; aucun essai ni outil du dépôt ne les appelle.
Les études d'aujourd'hui se jouent par `rayflect etude` : voir [docs/INSTALLATION.md](../docs/INSTALLATION.md).
Les sous-dossiers `ifc_exemples/`, `meteo/`, `sorties/` et `voisins/` sont des dossiers de données locaux, non versionnés ; certains essais y lisent des maquettes et des météos s'ils existent, et sont sautés sinon.

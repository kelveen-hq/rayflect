"""Les seuils d'alerte canicule par département : SEUILS DE 2005. Des seuils plus récents existent et n'ont pas été lus.

[S] Institut de veille sanitaire (InVS), « Système d'alerte canicule et santé 2005 (Sacs 2005), Rapport
opérationnel », juin 2005, annexe 2 : « Les seuils d'alerte canicule définis à partir des indicateurs
biométéorologiques IBMn et IBMx », pages imprimées 46 et 47, https://www.vie-publique.fr/files/rapport/pdf/054000553.pdf.
Relu le 07/12/2026 : les 96 couples,
dans l'ordre du tableau, sont identiques dans 2 extractions du texte (en lignes et en colonnes).

LES INDICATEURS (rayflect.canicule) : IBMn, la moyenne glissante sur 3 jours des températures minimales du jour ;
IBMx, celle des maximales. La note sous l'annexe dit l'origine des seuils : pour les grandes métropoles (en rouge
dans l'original : Paris, Lyon, Marseille), des études de l'InVS ; pour les autres départements, le percentile 99,5
des IBM, sauf l'IBMx de Limoges. Les 4 départements de Paris et de la petite couronne partagent la station de Paris
Montsouris.

CE QUI N'EST PAS ICI : l'outre-mer (le tableau ne couvre que les 96 départements métropolitains) ; les seuils
réévalués depuis 2005 (des sources web citent un arrêté du 27 mai 2025, non lu). Une étude qui voudrait les seuils
d'aujourd'hui les donnera quand ils auront été lus.

Par code de département : (nom, commune de la station de référence, seuil IBMn, seuil IBMx), en °C.
"""

ANNEE_DES_SEUILS = 2005
SOURCE = ("[S] InVS, « Système d'alerte canicule et santé 2005 (Sacs 2005), Rapport opérationnel », juin 2005, "
          "annexe 2, pages imprimées 46-47, https://www.vie-publique.fr/files/rapport/pdf/054000553.pdf ; seuils de "
          "2005, des seuils plus récents existent et n'ont pas été lus")

SEUILS = {
    "01": ("Ain", "Ambérieu (Château-Gaillard)", 20, 35),
    "02": ("Aisne", "Saint-Quentin (Fontaine-lès-Clercs)", 18, 33),
    "03": ("Allier", "Vichy (Charmeil)", 18, 34),
    "04": ("Alpes-de-Haute-Provence", "Saint-Auban-sur-Durance", 19, 36),
    "05": ("Hautes-Alpes", "Embrun", 18, 33),
    "06": ("Alpes-Maritimes", "Nice", 24, 31),
    "07": ("Ardèche", "Aubenas (Lanas)", 20, 35),
    "08": ("Ardennes", "Charleville", 18, 33),
    "09": ("Ariège", "Saint-Girons (Lorp-Sentaraill)", 19, 34),
    "10": ("Aube", "Troyes (Barberey-Saint-Sulpice)", 18, 35),
    "11": ("Aude", "Carcassonne", 22, 35),
    "12": ("Aveyron", "Salles-la-Source (Rodez)", 19, 36),
    "13": ("Bouches-du-Rhône", "Marseille (Marignane)", 22, 34),
    "14": ("Calvados", "Caen (Carpiquet)", 18, 31),
    "15": ("Cantal", "Aurillac", 18, 32),
    "16": ("Charente", "Cognac (Châteaubernard)", 20, 36),
    "17": ("Charente-Maritime", "La Rochelle", 21, 34),
    "18": ("Cher", "Bourges", 19, 35),
    "19": ("Corrèze", "Brive-la-Gaillarde", 19, 36),
    "2B": ("Haute-Corse", "Bastia (Lucciana)", 23, 34),
    "2A": ("Corse-du-Sud", "Ajaccio", 23, 33),
    "21": ("Côte-d’Or", "Dijon (Ouges)", 19, 34),
    "22": ("Côtes-d’Armor", "Saint-Brieuc (Trémuson)", 18, 31),
    "23": ("Creuse", "Guéret (Lepaud)", 20, 34),
    "24": ("Dordogne", "Périgueux", 20, 36),
    "25": ("Doubs", "Besançon", 19, 33),
    "26": ("Drôme", "Montélimar", 21, 36),
    "27": ("Eure", "Evreux (Huest)", 19, 34),
    "28": ("Eure-et-Loir", "Chartres (Champhol)", 18, 34),
    "29": ("Finistère", "Quimper (Pluguffan)", 19, 32),
    "30": ("Gard", "Nîmes (Courbessac)", 23, 36),
    "31": ("Haute-Garonne", "Toulouse (Blagnac)", 21, 36),
    "32": ("Gers", "Auch", 20, 36),
    "33": ("Gironde", "Bordeaux (Mérignac)", 21, 35),
    "34": ("Hérault", "Montpellier (Mauguio)", 22, 35),
    "35": ("Ille-et-Vilaine", "Rennes (Saint-Jacques-de-la-Lande)", 19, 34),
    "36": ("Indre", "Châteauroux (Deols)", 19, 35),
    "37": ("Indre-et-Loire", "Tours (Parcay-Meslay)", 19, 35),
    "38": ("Isère", "Grenoble (Le Versoud)", 19, 34),
    "39": ("Jura", "Lons-le-Saunier (Montmorot)", 20, 34),
    "40": ("Landes", "Mont-de-Marsan", 20, 34),
    "41": ("Loir-et-Cher", "Blois", 19, 35),
    "42": ("Loire", "Saint-Etienne (Boutheon)", 19, 35),
    "43": ("Haute-Loire", "Le Puy (Chaspuzac)", 18, 32),
    "44": ("Loire-Atlantique", "Nantes (Bouguenais)", 20, 34),
    "45": ("Loiret", "Orléans (Bricy)", 19, 34),
    "46": ("Lot", "Gourdon", 20, 36),
    "47": ("Lot-et-Garonne", "Agen (Estillac)", 20, 36),
    "48": ("Lozère", "Saint-Pierre-des-Tripiers", 18, 32),
    "49": ("Maine-et-Loire", "Angers (Beaucouze)", 19, 34),
    "50": ("Manche", "Valognes", 18, 31),
    "51": ("Marne", "Reims (Courcy)", 18, 34),
    "52": ("Haute-Marne", "Langres", 19, 34),
    "53": ("Mayenne", "Laval (Entrammes)", 19, 34),
    "54": ("Meurthe-et-Moselle", "Nancy/Essey (Tomblaine)", 18, 34),
    "55": ("Meuse", "Nancy/Essey (Tomblaine)", 18, 34),
    "56": ("Morbihan", "Vannes (Séné)", 19, 32),
    "57": ("Moselle", "Metz/Frescaty (Augny)", 19, 34),
    "58": ("Nièvre", "Nevers (Marzy)", 18, 34),
    "59": ("Nord", "Lille (Lesquin)", 18, 33),
    "60": ("Oise", "Beauvais (Tille)", 18, 34),
    "61": ("Orne", "Alençon", 18, 34),
    "62": ("Pas-de-Calais", "Cambrai (Epinoy)", 18, 33),
    "63": ("Puy-de-Dôme", "Clermont-Ferrand", 19, 34),
    "64": ("Pyrénées-Atlantiques", "Pau (Uzerche)", 20, 34),
    "65": ("Hautes-Pyrénées", "Tarbes (Ossun)", 19, 34),
    "66": ("Pyrénées-Orientales", "Perpignan", 23, 35),
    "67": ("Bas-Rhin", "Strasbourg (Entzheim)", 19, 34),
    "68": ("Haut-Rhin", "Colmar (Meyenheim)", 19, 35),
    "69": ("Rhône", "Lyon (Bron)", 20, 34),
    "70": ("Haute-Saône", "Luxeuil (Saint-Sauveur)", 18, 34),
    "71": ("Saône-et-Loire", "Mâcon (Charnay-lès-Mâcon)", 20, 34),
    "72": ("Sarthe", "Le Mans", 20, 35),
    "73": ("Savoie", "Chambéry (Voglans)", 19, 34),
    "74": ("Haute-Savoie", "Chamonix", 18, 32),
    "75": ("Paris", "Paris/Montsouris", 21, 31),
    "76": ("Seine-Maritime", "Rouen (Boos)", 19, 33),
    "77": ("Seine-et-Marne", "Melun (Montereau-sur-le-Jard)", 18, 34),
    "78": ("Yvelines", "Trappes", 20, 33),
    "79": ("Deux-Sèvres", "Niort", 20, 35),
    "80": ("Somme", "Abbeville", 18, 33),
    "81": ("Tarn", "Albi (Le Sequestre)", 21, 36),
    "82": ("Tarn-et-Garonne", "Montauban", 21, 36),
    "83": ("Var", "Toulon", 23, 35),
    "84": ("Vaucluse", "Avignon", 21, 36),
    "85": ("Vendée", "La Roche-sur-Yon", 20, 34),
    "86": ("Vienne", "Poitiers (Biard)", 19, 35),
    "87": ("Haute-Vienne", "Limoges", 20, 34),
    "88": ("Vosges", "Epinal (Dogneville)", 18, 34),
    "89": ("Yonne", "Auxerre (Saint-Georges-sur-Baulche)", 19, 35),
    "90": ("Territoire-de-Belfort", "Belfort", 18, 33),
    "91": ("Essonne", "Paris/Orly", 20, 35),
    "92": ("Hauts-de-Seine", "Paris/Montsouris", 21, 31),
    "93": ("Seine-Saint-Denis", "Paris/Montsouris", 21, 31),
    "94": ("Val-de-Marne", "Paris/Montsouris", 21, 31),
    "95": ("Val-d'Oise", "Paris/Roissy", 20, 35),
}

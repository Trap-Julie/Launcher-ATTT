# API publique de données ATTT • 0.1.0

## Contrat et portée

L’API de paquets est indépendante du schéma de diagnostic P1 et des versions du jeu. Les clients utilisent attt.public.read(dossier), puis attt.public.resolve(manifestes). Le premier renvoie le manifeste et les ressources vérifiées. Le second calcule un ordre et des valeurs proposées par champ. La sortie can_activate est toujours fausse à ce stade. Le plan ne lance aucun code provenant d’un mod.

Dépose chaque mod dans un sous-dossier de Mods, avec attt.json à sa racine. Deux exemples fonctionnels se trouvent dans examples/base et examples/dependent. Le second déclare le premier comme dépendance.

| Champ | Règle |
|---|---|
| id | Identifiant permanent de forme auteur.mod en minuscules ASCII. Chaque segment commence par une lettre et accepte chiffres et traits d’union. |
| version | Trois entiers sans zéros initiaux. Les suffixes de préversion sont exclus. |
| api | Comparateurs séparés par des espaces, tous obligatoires. Par exemple `>=0.1.0 <0.2.0`. |
| name, author, description | Chaînes non vides destinées à l’interface. |
| requires, optional | Dictionnaires identifiant vers intervalle de versions. Une dépendance facultative présente doit respecter la version demandée. |
| priority | Entier facultatif, zéro par défaut. Les dépendances passent en premier, puis les valeurs croissantes et enfin l’ordre lexical des identifiants. |
| conflicts | Liste de paquets incompatibles. |
| overrides | Liste des sources dont le paquet peut remplacer explicitement les valeurs. Ces sources passent avant lui si elles sont présentes. |
| capabilities | Liste des capacités nécessaires. Seules map.project, map.flags et data.patch sont comprises par cette version hors jeu. |
| resources | Objet associant chaque chemin relatif JSON ou PNG à son SHA-256 hexadécimal. Les fichiers déclarés doivent rester dans leur dossier, avec une limite de 32 Mio par ressource. |
| operations | Liste facultative de modifications de champs avec target, field et value. Une référence suit le format auteur.mod/type/clé. Les clés natives Unity et Steam restent dans l’adaptateur. |

La lecture refuse les doubles clés JSON, les ressources divergentes et les capacités inconnues. L’ordre ne tranche pas silencieusement les conflits de valeurs. Le plan signale les doubles identifiants, les cycles, les dépendances manquantes et les modifications incompatibles. Un plan invalide ne doit jamais être exécuté. L’interface choisit la dernière version de chaque mod avant résolution, sans recherche automatique d’une autre combinaison.

## Cartes

Un paquet map.project possède un map.json au format attt.map/0.1. Les tableaux countries et cities contiennent une seule vue combinée. Les identifiants internes de projet restent stables quand les noms changent. La section references contient les références qualifiées dérivées de l’espace du projet, les propriétaires et les capitales. Les champs historiques attt_* sont conservés comme indices de migration. La future résolution vers le moteur s’effectuera par profil.

Les coordonnées d’origine, les calques, les remplacements, les suppressions et les données supplémentaires du document sont conservés. Une ville est un point de l’éditeur. Son association éventuelle à un territoire du moteur est enregistrée séparément. La projection attt_world_y_up utilise X moins world_min_x et world_max_y moins Y. Un projet historique sans référentiel est interprété en pixels pour éviter une conversion implicite. Les exports historiques avec fichiers combined_* utilisent exclusivement cette vue pour éviter les doubles ajouts.

Les chemins locaux absolus sont neutralisés à l’export. Les drapeaux déclarés utilisent flags/ID.png. Le fond par défaut est une référence locale du Planner. Un fond importé est intégré au paquet sous background.png. Les anciens chemins absolus vers les drapeaux ne sont pas suivis. Une ressource manquante doit être fournie dans l’éditeur avant export. Les sauvegardes locales conservent les champs historiques et les images encodées.

Le plan traite deux snapshots complets différents comme une collision. L’outil + Calque sait agréger des ajouts cohérents et refuser les divergences, sans répartir automatiquement une vue combinée entre plusieurs mods. Les opérations data.patch sont résolues dans le plan, sans modification automatique du document ouvert.

## Évolution

### Extensions géographiques facultatives

Une ville peut contenir un tableau `boundary` de 3 à 512 couples numériques [x, y] dans le référentiel du projet. Le premier sommet ne doit pas être répété à la fin. Le polygone doit avoir une surface non nulle, contenir le marqueur et ne pas se croiser. La fermeture est implicite. Cet attribut est conservé par le Planner. L’adaptateur ATTT ne le convertit pas en limites politiques natives.

Le module attt.preview compare un export sab.extended-nations à sa référence 0.1.0 par identifiants permanents. Il produit un compte rendu des champs convertis et signale les autres modifications. Le profil de travail local associe les 697 villes aux territoires natifs. Six territoires australiens sans marqueur restent présents dans les fichiers de laboratoire. L’intégrité du JSON et des tables Unity est vérifiée par relecture. Le format identique à la lecture par le framework ne garantit pas la compatibilité avec le moteur du jeu.

### Capacités suivantes

Les futures capacités de scénarios, démarrage national, technologies, économie, usine, modèles, ergonomie et interface devront fournir leurs validateurs et adaptateurs avant d’être reconnues. Les comparaisons de version de Steam restent dans attt/profile.py. Les données natives propres à Extended Nations restent dans le laboratoire local et ne font pas partie du contrat de l’auteur.

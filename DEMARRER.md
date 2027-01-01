# ATTT • Utiliser les deux applications

Version locale intermédiaire du 16 décembre 2026 pour Windows, build Steam 23853469.

## Jouer à Extended Nations

1. Ouvre Steam puis **ATTT Modloader.exe**. Choisis la ligne **Extended Nations • carte API** de la bibliothèque, version **0.1.0** pour la carte initiale. La ligne historique 1.1 est incompatible.
2. Clique sur **Activer et lancer • essai privé**. Seul le paquet sélectionné est appliqué à la copie locale v/c/g. L’avertissement du bas concerne le lancement direct de l’installation Steam. La copie modifiée fait ses propres contrôles avant de démarrer.
3. Crée une nouvelle partie pour une carte différente. Une carte dont les ressources changent utilise son propre profil de sauvegarde. Sélectionne à nouveau l’ancienne version dans le Modloader pour retrouver sa campagne. Les premières expériences X et 2 conservent leurs profils séparés. Le profil de référence actuel est ATTT Extended Nations 3.

**Paramètres / Settings** est disponible dans les deux applications. Sélectionne Français ou English, enregistre puis redémarre les deux logiciels. Le choix est partagé. Les noms que tu saisis dans ta carte sont conservés tels quels. Dans le jeu, choisis la langue dans ses propres paramètres. La copie modifiée peut te proposer de sauvegarder et de recharger automatiquement la campagne pour appliquer le changement.

## Ouvrir la carte

Double-clique sur **ATTT Map Planner.exe** dans le dossier du projet. Les deux exécutables utilisent Python 3.12 déjà installé sur ce PC et la copie locale de Pillow. Garde-les avec leurs sous-dossiers. Aucune commande à saisir.

La carte de départ est **Cartes/Extended Nations.json**. C’est une copie de travail. Utilise **Enregistrer sous…** dans le dossier Cartes si tu souhaites plusieurs versions. Pour retrouver une copie nommée au prochain lancement, utilise **Ouvrir**. Le démarrage ouvre toujours Extended Nations par défaut.

| Action | Utilisation |
|---|---|
| Naviguer | Molette pour zoomer autour du pointeur, glisser pour déplacer la carte, Ajuster pour revenir à la vue mondiale. |
| Rechercher | Choisis Nations ou Villes puis saisis un nom ou un identifiant. Double-clique sur la ligne pour centrer la carte. |
| Sélectionner | Clique sur un marqueur pour sa ville. Maj + clic sélectionne la nation. Les capitales ont un contour doré. |
| Déplacer | Sur la fiche d’une ville, choisis Placer sur la carte, clique à la destination et applique la fiche. Les champs X et Y acceptent les décimales avec point ou virgule. |
| Créer | Clique sur une zone vide ou fais un clic droit pour créer une ville. Pour une nation, utilise Ajouter puis applique sa fiche avant de créer sa première ville. Cette ville devient sa capitale. |
| Propriétaire | Change la nation de la ville dans sa fiche. Pour transférer une capitale, choisis d’abord une autre capitale pour son pays. |
| Frontières | Sélectionne une ville et clique sur Tracer le contour. Place les sommets autour du marqueur puis clique sur Fermer le contour. Le clic droit retire le dernier point. Échap abandonne le tracé. Redessiner remplace le contour existant. |
| Voisins | Coche Voisins puis sélectionne une ville. Les flèches représentent les liens sortants de la projection initiale, sans supposer de réciprocité. |
| Scénarios | Dans Vue, choisis l’une des huit variantes Era2 ou Era3. Les couleurs et les capitales de la carte suivent le scénario. La fiche de droite et les modifications restent celles du projet. Reviens à Projet pour afficher tes propriétaires. |
| Personnaliser | Importe un drapeau ou choisis une couleur dans la fiche nationale. Fond change l’image. Projet règle le nom, l’ère et l’alignement du fond sans déplacer les villes. |
| Calques | Les cases en bas masquent les points par origine. Calques montre les références, suppressions et remplacements. + Calque ajoute les fiches du projet importé et bloque les collisions. |
| Conserver | Appliquer la fiche enregistre la modification en mémoire. Ctrl + Z et Ctrl + Y annulent et rétablissent jusqu’à 50 actions. Ctrl + S enregistre le projet. |
| Récupérer | Les changements appliqués actualisent une copie de secours après 0,9 seconde. Récupérer la rouvre comme document indépendant. Cette copie est commune aux fenêtres. |
| Exporter | Valider contrôle la carte. Exporter crée un dossier versionné dans Mods et le relit. Utilise Ouvrir sur attt.json pour réimporter la vue complète. L’ancien export s’ouvre par scenario_info.json. |

L’export de départ **Mods/sab.extended-nations-0.1.0** contient 49 nations, 697 villes, les 19 PNG du projet et deux PNG supplémentaires provenant d’Extended Nations. Les PNG supplémentaires ne prouvent pas le rendu en jeu. L’ère de départ est laissée non précisée. La carte combinée n’est pas attribuée automatiquement à un scénario historique. Modifier l’identifiant permanent dans Projet crée une nouvelle famille de références.

Les contours sont dessinés par l’auteur et enregistrés dans la carte et son export. Les données natives fournissent des points et des voisins. Elles ne fournissent pas ici de frontières détaillées. Le Planner refuse les contours croisés ou qui excluent leur ville. Il autorise les recouvrements entre territoires. Ces contours ne modifient pas le rendu du jeu.

## Ouvrir le Modloader

Double-clique sur **ATTT Modloader.exe**. Le logiciel recherche le jeu via Steam et analyse automatiquement ses données. **Choisir le jeu** permet de choisir manuellement le dossier qui contient le fichier EXE du jeu. **Actualiser** relit les paquets après un export. **Analyse complète** inclut le gros CRC et peut prendre plusieurs minutes. **Voir les anomalies** présente les résultats. Les détails JSON et les traces sont dans Journaux.

Les mods historiques et les paquets API restent séparés. Les versions archivées restent consultables. Le dernier paquet API de chaque identifiant participe au plan de compatibilité. Le bouton d’ouverture d’une carte importe la version sélectionnée comme document indépendant. L’accès principal Map Planner ouvre le projet éditable par défaut.

### Synchroniser une carte

- **Enregistrer** ou Ctrl + S conserve le brouillon. **Enregistrer sous…** permet de le nommer.
- **Enregistrer et mettre à jour le mod** applique la fiche en cours, valide la carte, enregistre le brouillon et crée un nouveau dossier versionné dans Mods. Une copie importée reçoit automatiquement un nouveau fichier de travail dans Cartes. Le Modloader ouvert détecte la publication et sélectionne sa ligne après analyse. Si le jeu tourne déjà, quitte-le avant de lancer une autre version.
- **Historique** liste les versions locales de l’identifiant permanent courant. Ouvre une version en copie et republie-la pour la remettre en tête. L’export antérieur reste intact. Les numéros 0.1.1 et 0.1.2 ont servi aux essais isolés et la prochaine mise à jour automatique commence à 0.1.3.
- **Exporter** reste disponible pour imposer un numéro. **Simuler cet export hors jeu** reconstruit les données de scénario en laboratoire, sans activer le mod.

Garde l’identifiant sab.extended-nations pour utiliser l’adaptateur du build 23853469. Les changements pris en charge sont les noms et coordonnées des villes connues, leurs propriétaires, les capitales et les noms affichés des 19 nations ajoutées. Les changements de propriétaires et capitales doivent rester cohérents dans les scénarios. Laisse l’ère non précisée pour toutes les variantes. Era2 et Era3 restreignent les états concernés, avec une configuration commune. Era1 seule ne fournit aucun état pour ces changements.

**Compatibilité en jeu** rappelle les limites. Les ajouts ou suppressions sans correspondance native, les nouveaux PNG, contours, couleurs, catégories de ville hors changement de capitale, statistiques, paramètres économiques et calques modifiés restent dans le Planner. Une version incompatible est conservée et signalée. Le lancement est bloqué pour éviter une application partielle. Les 21 drapeaux intégrés au mod utilisent l’atlas fourni.

### Lancer la copie sans mods

**Lancer la copie sans mods ATTT** contrôle la copie locale s/c/g puis démarre son exécutable en fenêtre 1280 × 720. La vérification préalable peut prendre quelques secondes. Elle refuse les fichiers inattendus, les changements d’empreintes et un nouveau build Steam. Les paquets de Mods ne sont pas appliqués. Steam conserve la gestion de ses abonnements Workshop.

La copie occupe environ 4,66 Go et se trouve hors de Steam. Les fichiers d’atlas et d’états correspondent aux témoins historiques dont la provenance Steam exacte reste non certifiée. La copie partage le compte Steam et le profil Windows, dont l’emplacement des parties. Évite les parties personnelles pour les essais. L’installation Steam existante reste inchangée et demeure incohérente. Le bouton ne la restaure jamais.

Les essais d’Extended Nations utilisent une autre copie et leur propre profil. Les résultats des essais de campagne figurent dans PROGRESS.md.

## English quick start

Open **ATTT Modloader.exe** and choose **Paramètres / Settings → English → Enregistrer**. Restart both apps. Keep Steam open, select **Extended Nations • API map** and click **Enable and launch • private test**. Choose the game language in the game itself.

In **ATTT Map Planner.exe**, use **Save** for drafts and **Save and update mod** for an automatically numbered release. Keep the permanent ID sab.extended-nations. The open Modloader detects the new release. Start a new game for a changed map. To resume an older campaign, select its release in the Modloader. To republish a previous map, open a copy in **History** and use **Save and update mod**. See **In-game compatibility** for supported edits.

## Repères

- Le [contrat des paquets](docs/API-0.1.md) explique le format et les exemples.
- [PROGRESS.md](PROGRESS.md) décrit les résultats techniques et les prochaines étapes.
- Les documents P0/P1 décrivent la première livraison. Le diagnostic historique en ligne de commande reste disponible.
- Ne distribue pas le répertoire du projet en entier. Il contient l’archive privée, des fichiers du jeu et des données de travail locales.

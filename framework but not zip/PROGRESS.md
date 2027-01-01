# ATTT • Journal de reprise • 16 décembre 2026

## Dernier état • 60 tests réussis

Les notes ci-dessous conservent aussi les jalons antérieurs. Utiliser DEMARRER.md pour les commandes actuelles et Journaux/tests-P2-P3.txt pour la dernière exécution.

Les 47 tests antérieurs et les 13 contrôles supplémentaires ont réussi. L’avertissement de rappel Tk à la fermeture de la carte a été corrigé. Les contrôles portent sur les contours manuels, l’export, les huit variantes d’état, les collisions, les budgets, la diplomatie et la relecture des bundles. Le test de projection avec modifications utilise une version temporaire 0.9.9 puis supprime sa copie d’essai. L’export de départ 0.1.0 et le projet original ne sont pas modifiés.

Les fichiers de travail passent par attt/rebase.py, puis attt/preview.py pour les modifications utilisateur. Les 16 identifiants 34 à 49 restent réservés aux titulaires d’origine. La projection attribue de nouveaux identifiants 65 à 80, dont le 70 pour Cuba. Le passage au-delà de 64 reste expérimental. Les huit états contiennent au total 4 402 relations diplomatiques contrôlées. Les 1 785 liens de voisinage entre les marqueurs sont orientés. L’éventuelle géométrie dessinée à la main ne modifie pas les liens natifs.

Le second essai réel a appelé le contrôleur du Modloader via tools/smoke_game.py avec l’option explicite --launch-verified-copy, sans clic physique. Le système a identifié la fenêtre du jeu sous s/c/g pendant plus de cinq minutes. Le journal Unity-20261216-203317.log et test-lancement.json confirment l’initialisation graphique, sept erreurs réseau Curl 6, l’arrêt Unity et le code 0. Les demandes de contrôle visuel des deux fenêtres ont expiré. Aucun menu, rendu de drapeau ou partie temporaire confirmé. Aucun paquet ATTT activé. Nouvelle comparaison P0 après cet essai, 22 272 originaux identiques, 22 128 copies contrôlées, inventaire et archive privés inchangés.

### Reprise conseillée

1. Prévoir 30 à 60 minutes pour confirmer le menu et l’accès à une session de test qui ne partage pas les parties personnelles, si les autorisations graphiques sont disponibles.
2. Prévoir une à trois séances pour qualifier le chargement des données, d’abord sur un ajout minimal puis avec les 16 nouveaux numéros. Le chargement expérimental doit rester indépendant de s/c/g, de Steam et de LocalLow personnel.
3. Après qualification seulement, tester les paires d’atlas IRN, CUB, paire, préchargement, six et vingt et un. Les résultats visuels et le délai dépendent du moteur. Les correspondances de villes créées ou supprimées et les variantes supplémentaires du contrat restent ouvertes.

## Reprise après les 47 tests

Les fichiers et le journal précédents sont présents. Les six territoires australiens sans marqueur ne doivent pas disparaître de la conversion des 697 villes vers les 703 territoires. Les liens ClientCountry conservent des noms historiques même dans les bundles modifiés. Une substitution globale de 34 à 49 serait erronée. Travaux en cours sur une projection séparée, les frontières du Planner et le contrôle de lancement. Conserver les paquets déjà exportés et les documents personnels.

### Point de contrôle • projection

attt/rebase.py relit la carte API 0.1.0, les définitions courantes et les témoins historiques. Deux bundles UnityFS de laboratoire ont été générés sous .local/projection, puis décodés intégralement. Ils restent absents de la copie de lancement. Le rapport Journaux/projection-80.json documente 80 définitions et 78 pays par scénario, 703 territoires et 697 affectations. Les 16 identités historiques conservent leurs numéros. Dans cette projection les nouveaux pays utilisent 65 à 80. Porto Rico suit le projet et l’Albanie sans territoire du scénario Era2_2 perd sa capitale résiduelle 189. La table .local/scenarios.json alimente huit aperçus et les liens de voisinage. Nouvel outil de dessin manuel dans attt/borders.py. Poursuivre les essais graphiques et la validation de la persistance.

## Point de départ
P0/P1 validés. Sources dans ce dossier. Ne jamais écrire dans Steam, les anciens projets, les parties, ni private. Les 83 bundles du catalogue sont présents mais deux sont modifiés et fe27 est hors catalogue.

## En cours
- Préparer une copie locale distincte en vérifiant les empreintes des fichiers. Les deux témoins de Backup restent non certifiés. Aucun lancement avant contrôle.
- Contrat JSON 0.1, projet autonome et deux interfaces Windows. Python 3.12 et Tk testés. Pillow 13 disponible localement.
- Reprendre la projection PowerShell à axe Y ascendant et alignement séparé. Le modèle Python historique arrondissait les coordonnées.

## Suite
Tester le cycle édition, export et réouverture puis le chemin de lancement. Étudier les écarts Extended Nations et les atlas sans toucher aux originaux.

## Deuxième point
Contrat public, API de lecture et résolution, éditeur et gestionnaire graphiques implémentés. Carte ouverte et réimportée, 697 marqueurs visibles, 19 PNG du projet et deux externes. Le nom de couleur PURPLE est pris en charge. La copie sous s/c/g passe les 116 empreintes, les 13 CRC, les 8 scénarios et la comparaison des définitions historiques. L’installation directe reste bloquée. La copie partage le profil Windows, ne pas charger de sauvegarde.

Le premier démarrage Windows a rencontré un chemin LocalAppData redirigé. Le lanceur utilise maintenant le dossier de profil Python 3.12. Contrôler les deux exécutables puis poursuivre les essais visuels.

## Troisième point
Le Modloader recompilé ouvre sa fenêtre. Les demandes d’accès graphique ont expiré. Le moteur de lancement du Modloader a lancé s/c/g en mode fenêtré sans application des paquets ATTT. Le journal Unity-20261216-195405.log confirme Direct3D, puis un arrêt propre, code 0, quatre erreurs Curl 6. Menu non confirmé visuellement. Aucun accès à une partie demandé au jeu. Aucun essai visuel d’atlas.

Les 45 premiers tests ont réussi. L’éditeur modifie et relit une copie de Téhéran. La répétition du même import est idempotente. Répétition de fusion à trois entrées dans attt/nations.py. La simulation préserve les champs récents et détecte les 16 réaffectations et la divergence de propriétaire de Porto Rico. Six expériences sur les atlas sous .local/atlas. Les recherches simulées réussissent après tri, les octets hors table sont inchangés.

## État de livraison • 16 décembre

Les deux exécutables Windows ont été ouverts séparément. Leurs journaux d’ouverture confirment 697 marqueurs, 49 pays et 21 drapeaux dans le Planner et la détection de trois paquets dans le Modloader. Les contrôles automatisés de fenêtres utilisent Tk et les actions de l’application. La saisie dans les boîtes de fichier est simulée et les écritures sont réelles sur un document temporaire. Deux essais d’accès à l’interface via le contrôle du bureau ont expiré. Le bouton de lancement n’a pas été cliqué physiquement. La fonction qu’il appelle a été exécutée directement. Le journal du jeu est dans Journaux/Unity-20261216-195405.log.

47 tests réussis, dont les 25 contrôles P0/P1. Résultats dans Journaux/tests.txt. Les deux tests ajoutés après la première passe portent sur le cycle création/suppression et la composition des calques. Le diagnostic et les cas historiques ont été vérifiés avec les données locales. La copie de test a fait l’objet d’un contrôle intégral des CRC et d’une vérification SHA-256 avant lancement. La comparaison finale de tools/preserve.py compare retrouve 22 272 originaux identiques, 22 128 entrées d’archive relues et les deux empreintes du coffre identiques au relevé de P0.

### Résultats reproductibles

- **Carte.** Le document de départ est dans Cartes. L’export initial est dans Mods/sab.extended-nations-0.1.0. Les 687 paires de coordonnées avec au moins une fraction sont conservées. Les 13 villes du projet qui référencent des pays hors des 19 ajouts sont distinguées des 13 villes de la couche mod. Le remplacement de T189_MONTENEGRO par TERR_189 est maintenu.
- **Extended Nations.** Le module attt.nations reconstruit localement les différences sur quatre collections, conserve les 95 autres et génère .local/nations-delta.json. Les 64 pays et 703 territoires satisfont les contrôles de présence des huit scénarios uniquement dans la projection hypothétique qui accepte les anciennes réaffectations. Les 16 substitutions bloquent l’activation. Les 19 Decal et 249 DecalSlots sont préservés. Pour Porto Rico, le Planner conserve C001_BRITAIN alors que le générateur impose C002_USA. Aucune réattribution silencieuse.
- **Atlas.** tools/flags_lab.py lit les témoins archivés, reconstruit deux enveloppes UnityFS brutes identiques et trie uniquement les entrées de 24 octets de la table B selon les PathID signés. Les deux sorties sont relues et chaque objet est comparé par SHA-256. Les octets hors table et les données de texture sont identiques au témoin décompressé de chaque variante. Le contrôle ne compare pas le rendu entre variantes. Les fichiers de laboratoire ne sont pas déployés.

| Variante | Échecs simulés A | Échecs simulés B | Rendu en jeu |
|---|---:|---:|---|
| Iran seul | 0 | 0 | Non vérifié |
| Cuba seul | 0 | 0 | Non vérifié |
| Paire | 2 | 0 | Non vérifié |
| Paire préchargée | 2 | 0 | Non vérifié |
| Six | 6 | 0 | Non vérifié |
| Vingt et un | 21 | 0 | Non vérifié |

### Relancer les contrôles depuis la racine

```powershell
$env:ATTT_GAME = 'D:\SteamLibrary\steamapps\common\Arms Trade Tycoon Tanks'
$env:ATTT_PLANNER = "$env:USERPROFILE\Documents\New project 4\ATTT-Map-Editor\ATTTMapEditor_Data"
$env:ATTT_GUI = '1'
python -B -m unittest discover -v
```

Le dossier tools contient le code C# et build.ps1 pour reconstruire les lanceurs. Le module de préparation de la copie est à usage unique et refuse le dossier s existant. Ne pas supprimer ce dossier ni modifier private pour relancer les tests. Les tests de référence du projet supposent le contenu initial de la copie de travail. Utiliser Enregistrer sous pour travailler sans modifier ce témoin.

### Prochaines étapes, estimations indicatives

1. Confirmer visuellement le menu de la copie et qualifier un profil de parties distinct. Prévoir une séance de 30 à 60 minutes si les accès au bureau et à Steam sont disponibles. La copie actuelle partage le profil Windows. Ne pas tester de migration sur une partie personnelle.
2. Construire une table de correspondance sans réutilisation implicite des 16 identifiants, traiter les références croisées et expliciter le propriétaire de Porto Rico. Prévoir une à trois séances de développement et de tests. Explorer la compatibilité des identifiants au-delà de 64 dans un profil de test.
3. Qualifier une voie de chargement pour les huit états et l’atlas, puis vérifier Iran, Cuba, la paire et les lots en jeu. Prévoir plusieurs séances. Le délai dépend du mécanisme de chargement disponible et aucune date de résolution des drapeaux ne peut être garantie.

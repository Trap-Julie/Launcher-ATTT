# Décisions d’architecture

## Un seul diagnostic pour tous les clients

Le lanceur, le Map Planner et un outil en ligne de commande peuvent appeler le même service ou lire le même JSON. La version 0.1 porte sur le diagnostic. Le contrat de création de mods, les migrations de projet et l’activation suivent des cycles séparés et restent à définir à partir de P2.

```python
from attt.api import analyze

report = analyze(game, full=False, mods=[extended_nations], planner=map_data)
for finding in report["findings"]:
    print(finding["scope"], finding["code"])
```

Les paramètres de chemin acceptent des chaînes ou des objets Path. Une liste de mods vide permet d’isoler l’installation. Dans ce cas, sans source appariée, l’identification des pays reste indéterminée. Le client consomme des codes et des champs structurés. Il ne doit pas interpréter le texte de la console, les noms physiques des bundles ou les numéros d’entrée comme des identifiants stables.

| Module | Responsabilité | Changement à isoler |
|---|---|---|
| attt/api.py | Orchestre le diagnostic et sépare installation, plan conjoint et carte | Nouveau consommateur ou enrichissement du rapport |
| attt/catalog.py | Lit le manifeste, les réglages, les tables binaires et les options Addressables | Nouvelle sérialisation du catalogue |
| attt/unity.py | Décode les blocs UnityFS, les objets MonoBehaviour et les JSON embarqués | Nouveau format Unity ou compression |
| attt/inventory.py | Vérifie les tailles, les en-têtes et les CRC non nuls | Nouveaux contrôles d’intégrité |
| attt/profile.py | Reconnaît le build, projette les données natives et détecte les écarts de structure | Nouvelle version du jeu |
| attt/domain.py | Compare les ensembles de définitions, les capitales, les territoires et les identités | Règles communes aux adaptateurs |
| attt/legacy.py | Observe les anciens paquets et leurs cibles, associe les états par SHA-256 | Autre format historique |
| attt/planner.py | Préanalyse le projet et les vues exportées | Futur import P3 |
| attt/__main__.py | Présente le rapport en texte ou JSON | Interface utilisateur |

Le code historique d’iran1914_builder.js a servi de référence pour les champs Unity, la chaîne de décompression et les objets d’état. Les fonctions de reconstruction et de copie ne sont pas importées. Le lecteur Python travaille sur les tables et les objets délimités, ce qui évite de lancer le générateur. L’option complète calcule le CRC sur la suite des blocs décompressés, y compris les ressources internes. Les gros fichiers passent par un flux de blocs. Seuls les petits bundles de configuration et d’états sont assemblés en mémoire.

## Interpréter le rapport 0.1

- **schema** identifie la version du rapport. Les clients doivent accepter les champs supplémentaires et refuser une version majeure inconnue. Le schéma tolère les sections vides si une étape de lecture échoue.
- **steam** conserve uniquement AppID, BuildID et dossier. **profile** exige le BuildID, la version Addressables et le SHA-256 du catalogue connus. Le SHA-256 du GameConfig fait l’objet d’un contrôle distinct. Un profil inconnu conserve les diagnostics structurels qui restent lisibles. Les comparaisons propres au build sont suspendues.
- **catalog.assets** relie les ressources aux dépendances résolues par index de groupe. Une ressource critique à plusieurs bundles distincts est signalée comme ambiguë. **catalog.files** distingue CRC désactivé, non vérifié, valide et divergent. La taille et le CRC proviennent des options du catalogue. Le champ historical se rapporte au répertoire Backup du lanceur.
- **scenarios** contient les listes complètes d’identifiants absents et les références internes manquantes. La capitale −1 indique l’absence de capitale. Les comparaisons utilisent ConfigId pour les instances, Id pour les définitions et Name comme indice d’identité propre à ce profil.
- **state_sources** documente le SHA-256 des états. Un changement de nom est rapporté si les états sur disque sont identiques à ceux d’un paquet dont le GameConfig associé est identifiable sans ambiguïté. Ce rapprochement documente une cohérence de fichiers. Il ne prouve ni l’auteur ni le rendu. Une valeur identity_changes nulle indique une provenance indéterminée. Un tableau vide signifie qu’aucun changement de nom n’a été observé pour les identifiants communs comparés.
- **findings** regroupe les codes, la gravité et les preuves. Le champ scope sépare installation, joint_mod_plan et planner. Les erreurs des candidats contribuent au blocage du plan conjoint même si le mod n’a jamais été activé. Les alertes historiques ne bloquent pas à elles seules le plan.
- **plan** ne contient aucune instruction d’écriture. Le statut blocked prime sur partial. Le champ partial signale un CRC différé, un profil inconnu ou une attribution d’identité indéterminée. Une erreur de lecture apparaît dans blockers. Même un statut checked ne certifie ni la provenance Steam ni une capacité de chargement.

## Prochaine mise à jour du jeu

1. Relever le nouveau manifeste et le catalogue, puis conserver le diagnostic hors jeu. Examiner les différences de format avant d’ajouter une référence au profil.
2. Adapter les lecteurs concernés. Comparer les collections natives, les références des scénarios et les changements de sens à des témoins indépendants. Conserver les anciens tests.
3. Déclarer un nouveau profil après validation. Maintenir les modèles logiques indépendants du BuildID. Les changements facultatifs de diagnostic restent compatibles, les ruptures imposent une nouvelle version et une migration documentée.
4. Pour P2, introduire des références qualifiées par auteur et mod, par exemple `sab.extended-nations/country/irn`. Conserver séparément les correspondances natives par profil. Traiter la création, la modification et le remplacement comme des opérations distinctes.

## Limites de cette livraison

Le lecteur vise le catalogue compact local Windows 64 bits, UnityFS 7/8 brut ou LZ4 et SerializedFile 22 little-endian avec objets ATTT reconnus. Un format différent doit produire un diagnostic. Les contrôles de schéma couvrent les collections et références consommées, sans validation exhaustive de la diplomatie, des textures, des relations de voisinage ou du rendu des drapeaux. Le traitement est prévu pour les installations locales et projets de confiance. Il ne constitue pas un environnement isolé pour paquets hostiles.

Le Map Planner est lu uniquement pour vérifier les identifiants, les volumes, les propriétaires et les ressources portables du projet v1 unique et de son export associé. Le lecteur ne suit aucun chemin absolu enregistré dans le projet. Il ne fusionne aucune vue, n’importe aucun calque et ne modifie aucune coordonnée. L’aller-retour, la gestion de plusieurs projets et la comparaison approfondie de chaque champ relèvent de P3. La composition des changements par champ relève de P4.

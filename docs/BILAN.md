# Bilan P0 et P1 • 16 décembre 2026

**Décision pour le build Steam 23853469 — bloquer le plan conjoint.** Le catalogue sélectionne GameConfig 19d85bc6 alors que les états en place sont identiques à ceux d’Extended Nations 1.1. Le paquet fournit un autre GameConfig, fe27a144, ignoré par le catalogue. Le jeu et les sauvegardes personnelles n’ont fait l’objet d’aucune intervention.

## P0 • Conservation locale

L’archive privée history.zip rassemble les six arbres historiques complets, répertoires Git présents et expérimentations inclus, les deux documents de l’audit et les métadonnées, images et rapports du lanceur sous Mods et Backup. Les fichiers de jeu et le manifeste Steam sont inventoriés en lecture seule. Les bundles historiques déjà inclus dans les projets restent dans l’archive privée. Celle-ci ne doit être ni publiée ni exécutée. Les anciens scripts peuvent encore pointer vers l’installation réelle.

| Groupe de l’archive | Origine sous Documents, sauf mention | Fichiers inventoriés |
|---|---|---:|
| launcher/main | New project | 8 179 |
| launcher/presentation | ATTT/Launcher-ATTT | 8 036 |
| noarms/main | New project 2 | 168 |
| noarms/presentation | ATTT/no canon restriction mod | 49 |
| nations | New project 3 | 4 313 |
| planner | New project 4 | 1 039 |
| audit | Dossier outputs adjacent au nouveau projet | 2 |
| installation | Dossier du jeu Steam, dont 342 fichiers de documentation et ressources annexes archivés | 485 |
| steam | Manifeste 1662210 | 1 |

Sur **22 272 fichiers inventoriés**, les **22 128 copies** ont été relues depuis le ZIP et comparées par SHA-256. Une seconde lecture des originaux a confirmé la même liste de fichiers, les mêmes tailles, dates de modification et empreintes. Les fichiers personnels de LocalLow sont hors périmètre et n’ont pas été consultés. La conservation locale protège des modifications du projet, sans fournir de redondance en cas de panne du disque.

Le dossier privé du nouveau projet contient l’archive et l’inventaire par chemin avec les racines absolues. L’index portable reports/provenance.json contient leurs empreintes globales, les versions et les correspondances établies. La distribution exclut le dossier privé.

- Les deux launcher.py sont identiques. Les historiques, configurations et journaux distincts sont conservés.
- Iran 1914 et les deux dossiers NoArmsIncompatibility historiques annoncent la version 1.0. Les deux sorties de noarms/main/out correspondent aux fichiers installés de No Arms Incompatibility 1.2.
- Les trois bundles d’Extended Nations 1.1 et les 19 PNG du Map Planner correspondent à leurs copies respectives. Aucune variante n’a été fusionnée.

**Réserve P0.** Les bibliothèques Steam locales sur C et D n’ont fourni qu’une installation du build. Les tailles de l’atlas et des états de Backup correspondent aux valeurs du catalogue, avec un CRC déclaré nul. Ces indices ne certifient pas leurs octets d’origine. La qualification d’une référence propre reste ouverte jusqu’à disponibilité d’une copie indépendante du même build. Aucune restauration ou vérification Steam susceptible de réécrire les fichiers n’a été déclenchée.

### Recontrôler le fonds privé

Ces commandes sont réservées au projet local d’origine. La première relit uniquement l’archive et son inventaire. La seconde compare également les sources et l’installation actuelles. Toute évolution des fichiers depuis le 16 décembre peut produire une divergence. L’option create de l’outil d’archivage refuse un dossier private existant.

```powershell
python -B tools/preserve.py check
python -B tools/preserve.py compare
python -B tools/provenance.py
```

## P1 • Résultats mesurés

| Contrôle complet | Résultat |
|---|---|
| Addressables 1.25.0 | 8 516 entrées, 83 bundles attendus, 83 présents, 1 supplémentaire |
| Dépendances critiques | GameConfig 353 → 25, huit états 374 à 381 → 52, atlas 4693 et 4694 → 1 |
| Taille de l’atlas | 5 214 459 octets sur disque pour 4 982 669 attendus |
| Taille des états | 2 162 129 octets sur disque pour 2 170 045 attendus |
| CRC sur les blocs décompressés | 13 sur 13 concordent, dont les huit localisations comparées lors de l’audit |
| Copies historiques des localisations | 8 sur 8 divergent du catalogue actuel |
| Chaque état Era2 et Era3 | 62 pays, 703 territoires, pays 6, 11 et 64 absents des définitions et 88 territoires manquants |
| Identités réaffectées par état | 16 numéros de 34 à 49, dont Gambia et Cuba pour le 39 avec la capitale 665 |
| Chaque état historique | 57 pays et 615 territoires, aucune référence de définition manquante sur ces deux ensembles |
| Simulation conjointe | Trois cibles obsolètes en comptant chaque mod séparément, deux schémas anciens et un conflit d’écriture potentiel sur fe27a144 |

Les états associés au GameConfig d’Extended Nations n’ont plus de pays ni de territoires manquants sur ces deux contrôles. Leur configuration reste ancienne. La remplacer telle quelle ferait perdre les 19 entrées Decal et les champs DecalSlots des 249 composants récents. La future composition devra conserver ces données. Les tests ne certifient aucune capacité visuelle ou de lancement.

Le contrôle Map Planner retrouve 49 pays dont 19 ajouts du projet, 697 villes dont 76 ajouts et 13 références de mod, 19 drapeaux et la suppression T189_MONTENEGRO. Les listes combinées servent à vérifier les identifiants. Elles ne sont jamais ajoutées une seconde fois.

## Validation et limites

Le contrôle complet en ligne de commande a produit reports/diagnostic.json avec le code 2 et un plan vide. Les 25 tests ont réussi sous Python 3.12.9. Ils se répartissent entre 14 tests synthétiques du lecteur et des règles, 6 contrôles des rapports conservés et 5 tests en lecture seule contre l’installation réelle en mode rapide. Le contrôle intégral des 13 CRC a été réalisé séparément et vérifié dans le rapport. Le mode rapide diffère explicitement le gros CRC.

Les critères fonctionnels de P1 sont reproduits. Le rapport, l’adaptateur et les tests constituent la base du futur contrat. Les correspondances stables entre identifiants de mod et numéros du moteur, les migrations et la composition des modifications restent des travaux ultérieurs.

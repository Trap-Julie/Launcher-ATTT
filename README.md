# ATTT Framework • Modloader 2.0 et Map Planner

Pour ouvrir les applications Windows, lire [DEMARRER.md](DEMARRER.md). Le [contrat des paquets 0.1](docs/API-0.1.md) et le [journal de développement](PROGRESS.md) complètent les documents initiaux. Les instructions ci-dessous concernent uniquement l’analyseur en ligne de commande de P1. La fonction de lancement de la copie de test est séparée.

## Documentation historique de P0 et P1

**Diagnostic hors jeu en lecture seule** pour Arms Trade Tycoon: Tanks sous Windows. Python 3.12 standard suffit. Aucun accès réseau, installation de dépendance, lancement de programme historique ou privilège administrateur n’est nécessaire.

Le diagnostic du 16 décembre 2026 classe le plan **bloqué**. Le jeu sélectionne une configuration différente de celle fournie avec les états d’Extended Nations. Le détail des écarts et des limites figure dans [le bilan](docs/BILAN.md). Les données structurées sont dans [le rapport complet](reports/diagnostic.json) et [l’index des témoins](reports/provenance.json).

## Lancer le diagnostic

Ouvrir PowerShell dans le dossier contenant ce fichier. La première commande recalcule douze CRC sur cette installation. La seconde recalcule les treize et écrit le résultat à l’écran. Le contrôle intégral peut prendre plusieurs minutes à cause du bundle de 2,76 Go.

```powershell
$jeu = 'D:\SteamLibrary\steamapps\common\Arms Trade Tycoon Tanks'
python -B -m attt "$jeu" --quick
python -B -m attt "$jeu" --json
```

Le code de sortie **2** est attendu pour l’installation auditée. Il indique des incompatibilités ou une entrée illisible. Le code **1** indique un diagnostic partiel sans blocage détecté. Le code **0** indique que les contrôles implémentés ont abouti sans blocage ni contrôle essentiel différé. Aucune valeur n’autorise un chargement en jeu. Le programme écrit exclusivement sur la sortie standard et les erreurs de syntaxe de commande sur la sortie d’erreur. Pour conserver un résultat, rediriger la sortie JSON vers un nouveau fichier du projet.

### Cibler un mod et le Map Planner

Par défaut, tous les sous-dossiers directs de Mods contenant un mod.json sont examinés comme candidats à une application conjointe. Chaque option `--mod` ajoute un candidat à une sélection explicite qui remplace la découverte automatique. Le dossier attendu contient le manifeste et le sous-dossier files. Le contrôle du projet de carte est facultatif.

```powershell
$carte = "$env:USERPROFILE\Documents\New project 4\ATTT-Map-Editor\ATTTMapEditor_Data"
python -B -m attt "$jeu" --mod "$jeu\Mods\extended nations" --planner "$carte" --quick
```

## Vérifier

Les tests hors ligne utilisent des données synthétiques et les rapports fournis. Les tests locaux comparent ensuite l’installation à la situation datée de l’audit. Ils peuvent donc signaler une évolution légitime après mise à jour. Pour inclure le gros CRC dans ces tests, définir `$env:ATTT_FULL = '1'`.

```powershell
python -B -m unittest tests.test_core tests.test_audit.ArchivedReport -v
$env:ATTT_GAME = $jeu
$env:ATTT_PLANNER = $carte
python -B -m unittest discover -v
```

## Développer

- [Architecture et contrat de diagnostic](docs/ARCHITECTURE.md) décrit les limites entre le noyau, les adaptateurs, l’API et les clients.
- [Schéma JSON du rapport](schemas/diagnostic-0.1.schema.json) décrit la sortie 0.1 expérimentale.
- [Conservation des originaux](docs/BILAN.md) indique comment vérifier l’archive locale. Le dossier privé est exclu de la distribution. Il contient les anciennes sources, leur historique et des fichiers volumineux.
- Le projet n’expose aucune commande d’application, de restauration ou de lancement. Les opérations du plan restent vides.

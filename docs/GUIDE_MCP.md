# Guide : brancher le serveur MCP à Claude

Ce guide suppose que le dépôt est cloné dans un dossier, par exemple `~/ifc-audit-mcp`, et que `pip install -r requirements.txt` a été exécuté.

## 1. Vérifier que le serveur démarre

```bash
cd ~/ifc-audit-mcp
IFC_PATH=examples/maquette_test.ifc python3 ifc_mcp_server.py
```

Aucune erreur ne doit s'afficher ; le serveur attend. Arrêt : `Ctrl + C` (le message `KeyboardInterrupt` est normal).

## 2. Trouver deux chemins absolus

```bash
which python3     # macOS / Linux  (Windows : where python)
pwd               # dossier du dépôt
```

Utilisez le Python **dans lequel** vous avez fait `pip install` (si vous utilisez un environnement virtuel, le chemin est `.venv/bin/python`).

## 3A. Claude Desktop

1. Menu Claude > Réglages > Développeur > Modifier la configuration. Le fichier `claude_desktop_config.json` s'ouvre.
   - macOS : `~/Library/Application Support/Claude/claude_desktop_config.json`
   - Windows : `%APPDATA%\Claude\claude_desktop_config.json`
2. Ajoutez le bloc `ifc-audit` dans `mcpServers` (adaptez les chemins) :

```json
{
  "mcpServers": {
    "ifc-audit": {
      "command": "/chemin/vers/python3",
      "args": ["/chemin/vers/ifc-audit-mcp/ifc_mcp_server.py"],
      "env": {
        "IFC_PATH": "/chemin/vers/ifc-audit-mcp/examples/maquette_test.ifc"
      }
    }
  }
}
```

3. Quittez complètement Claude Desktop (`Cmd + Q`), puis relancez-le.
4. Dans une nouvelle conversation, l'icône d'outils doit lister `ifc-audit`.

## 3B. Claude Code

```bash
claude mcp add ifc-audit -e IFC_PATH="$HOME/ifc-audit-mcp/examples/maquette_test.ifc" -- python3 "$HOME/ifc-audit-mcp/ifc_mcp_server.py"
```

Ouvrez `claude`, puis tapez `/mcp` pour vérifier que le serveur est connecté.

## 4. Essayer avec la maquette réelle ou la sienne

Pour la maquette réelle allégée du dépôt, utilisez `examples/proyecto_sans_geometrie.ifc` comme `IFC_PATH`.

Pour votre propre maquette, remplacez `IFC_PATH` par le chemin de votre fichier `.ifc`, ou demandez à l'assistant d'utiliser l'outil `charger_modele` avec ce chemin. **Ne publiez pas un IFC de projet confidentiel** (le `.gitignore` exclut par défaut tout IFC hors du dossier `examples/`).

## 5. Questions pour une démonstration

- « Résume le modèle : combien d'éléments par catégorie et par niveau ? »
- « Quel est le niveau de complétude et quelle information manque le plus ? »
- « Quels éléments `IfcBeam` sont incomplets ? Donne leurs identifiants. »
- « Combien de portes y a-t-il par niveau ? »
- « Donne toutes les propriétés de l'élément dont le GlobalId est … »
- « Rédige un message à l'équipe de modélisation avec les types à compléter, par priorité. »

L'assistant demande l'autorisation avant chaque appel d'outil : c'est le comportement attendu, vous gardez le contrôle de ce que l'IA peut faire.

## 6. Dépannage

- **Le serveur n'apparaît pas** : chemin incorrect ou erreur de virgule dans le JSON. Vérifiez le fichier avec `python3 -m json.tool claude_desktop_config.json`. Journaux macOS : `~/Library/Logs/Claude/`.
- **`ModuleNotFoundError: ifcopenshell` ou `mcp`** : le Python de la configuration n'est pas celui où vous avez installé les dépendances.
- **« Aucun modele charge »** : `IFC_PATH` est absent ou incorrect ; utilisez `charger_modele`.

# ifc-audit-mcp

Prototype d'audit de maquettes IFC en Python, avec un serveur MCP pour interroger une maquette en langage naturel depuis un assistant IA (Claude Desktop, Claude Code).

*English summary at the bottom.*

## À quoi ça sert

Une maquette BIM peut être « jolie » en 3D et pourtant incomplète : propriétés vides, éléments sans matériau, objets rattachés à aucun niveau. Ces manques passent souvent inaperçus. Ce prototype les rend **visibles**, avec la même logique qu'un contrôle de convention BIM :

1. **`ifc_audit.py`** : un audit en ligne de commande. Il compte les éléments par catégorie, calcule un taux de complétude, classe les principaux manques et regroupe les anomalies par type d'objet (corriger un type corrige tous ses éléments).
2. **`ifc_mcp_server.py`** : un serveur [MCP](https://modelcontextprotocol.io) en **lecture seule**. Il expose les mêmes contrôles comme outils, pour poser des questions à la maquette en français, en anglais ou en espagnol.

L'idée : l'IA ne devine pas, elle interroge le modèle IFC avec des outils déterministes (IfcOpenShell) et cite les `GlobalId`, que l'on peut vérifier dans son logiciel.

## Démarrage rapide

Prérequis : Python 3.10 ou plus.

```bash
git clone https://github.com/Tucachapa/ifc-audit-mcp.git
cd ifc-audit-mcp
python3 -m pip install -r requirements.txt
```

Deux maquettes sont fournies dans `examples/` :

| Fichier | Contenu |
|---|---|
| `maquette_test.ifc` | petite maquette de test (19 éléments), volontairement incomplète |
| `proyecto_sans_geometrie.ifc` | maquette réelle exportée d'ArchiCAD 30 (IFC2X3, 6 728 éléments), issue de mon projet de fin d'études *La Colmena*, **sans la géométrie** (voir ci-dessous) |

```bash
python3 ifc_audit.py examples/maquette_test.ifc
python3 ifc_audit.py examples/proyecto_sans_geometrie.ifc
```

Résultat attendu sur la maquette réelle :

```
Bilan : 671 element(s) incomplet(s) sur 6728 (90 % complets)
```

La liste complète des anomalies correspondante est dans [`examples/anomalies_proyecto.csv`](examples/anomalies_proyecto.csv) ; la sortie sur la maquette de test est dans [`examples/sortie_audit.txt`](examples/sortie_audit.txt).

Extrait de la maquette de test :

```
Bilan : 10 element(s) incomplet(s) sur 19 (47 % complets)

Categorie  Information manquante              Occurrences
IfcWall    Pset_WallCommon.FireRating vide    6
IfcWall    Pset_WallCommon.LoadBearing vide   3
IfcBeam    Non rattache a un niveau           1
...
```

### Pourquoi « sans géométrie »

Le fichier IFC d'origine pèse plus de 400 Mo, presque entièrement de la géométrie. L'audit et le serveur MCP ne lisent que la structure, les noms, les types, les propriétés et les matériaux : ils donnent les mêmes résultats sur la version allégée. Elle a été produite avec [`tools/strip_geometry.py`](tools/strip_geometry.py), qui retire les représentations géométriques et conserve tout le reste (identifiants `GlobalId` compris). L'en-tête du fichier a été nettoyé (chemin local, auteur). Le script peut s'appliquer à n'importe quel IFC :

```bash
python3 tools/strip_geometry.py modele.ifc modele_sans_geometrie.ifc
```

Conséquence : cette maquette ne s'ouvre pas en 3D dans un visualiseur ; elle sert à tester l'audit.

Options :

| Option | Effet |
|---|---|
| `--detail` | liste élément par élément |
| `--csv anomalies.csv` | export CSV (séparateur `;`, ouvrable dans Excel) |
| `--regles regles.json` | remplace les règles par défaut (voir [`examples/regles_exemple.json`](examples/regles_exemple.json)) |

## Ce qui est contrôlé

Pour chaque élément (`IfcElement`, hors structure spatiale) :

- nom renseigné (sauf `IfcBuildingElementPart`, sous-composants générés par certains logiciels) ;
- élément rattaché à un niveau ;
- matériau assigné (murs, dalles, poteaux, poutres) ;
- propriétés attendues par catégorie :

| Catégorie | Jeu de propriétés | Propriétés |
|---|---|---|
| `IfcWall`, `IfcSlab` | `Pset_WallCommon`, `Pset_SlabCommon` | `FireRating`, `IsExternal`, `LoadBearing` |
| `IfcDoor`, `IfcWindow` | `Pset_DoorCommon`, `Pset_WindowCommon` | `FireRating`, `IsExternal` |
| `IfcColumn`, `IfcBeam` | `Pset_ColumnCommon`, `Pset_BeamCommon` | `FireRating`, `LoadBearing` |

Ces règles sont un **point de départ** : dans un vrai projet, elles se déduisent de la convention BIM et des exigences du maître d'ouvrage (EIR).

## Utiliser le serveur MCP

Guide pas à pas (Claude Desktop et Claude Code) : [`docs/GUIDE_MCP.md`](docs/GUIDE_MCP.md).

Outils exposés :

| Outil | Rôle |
|---|---|
| `charger_modele(chemin)` | charge un fichier IFC |
| `resume_modele()` | éléments par catégorie et par niveau |
| `audit_completude(categorie?)` | taux de complétude, principaux manques, types concernés |
| `elements_incomplets(categorie, limite)` | éléments incomplets avec leurs manques |
| `compter_par_niveau(categorie)` | comptage par niveau |
| `proprietes_element(global_id)` | propriétés complètes d'un élément |

Exemples de questions :

- « Résume le modèle : combien d'éléments par catégorie et par niveau ? »
- « Quel est le niveau de complétude et quelle information manque le plus ? »
- « Quels poteaux n'ont pas de matériau ? Donne leurs identifiants. »
- « Rédige un message à l'équipe de modélisation avec les types à compléter, par priorité. »

## Limites (à lire avant de s'en servir)

- **C'est un prototype**, pas un outil de production. Il ne remplace ni Solibri ni un contrôle par IDS (Information Delivery Specification) : les règles sont codées dans le script, pas lues depuis une spécification normalisée.
- **Lecture seule** : le serveur ne modifie jamais la maquette.
- Le serveur MCP utilise les règles par défaut ; seule la ligne de commande accepte `--regles`.
- Testé sur la maquette de test et sur la maquette réelle fournie (6 728 éléments, ArchiCAD 30, IFC2X3). Pas testé sur de très gros modèles ni sur d'autres logiciels d'export.
- Les manques détectés sont des **écarts à une convention**, pas forcément des erreurs de modélisation : une propriété vide peut simplement ne pas être exigée sur votre projet.
- **Confidentialité** : avec un assistant IA, le fichier IFC reste sur votre machine, mais les résultats des outils (noms, propriétés, identifiants) sont transmis au modèle d'IA. Vérifiez ce qui est permis avant de l'utiliser sur une maquette confidentielle.
- Un assistant IA peut se tromper en reformulant les résultats : recoupez les chiffres importants avec la ligne de commande.

## Comment il a été développé

Écrit en Python avec IfcOpenShell, avec l'aide d'un agent IA (Claude) pour le code, puis relu, exécuté et testé par l'auteur sur ses propres maquettes. Les tests (`python -m pytest`, après `pip install -r requirements-dev.txt`) couvrent les règles d'audit et les outils MCP sur la maquette d'exemple.

## Pistes

- règles lues depuis un fichier IDS ;
- règles personnalisées pour le serveur MCP ;
- export du rapport vers BCF pour le suivi des corrections.

## Auteur

Marcus Bautista, architecte diplômé d'État (ENSA Montpellier), Mastère Spécialisé Management de Projets de Construction - BIM (CESI Nanterre).
Portfolio : <https://architecturemarcusbp.com> · architecturemarcusbp@gmail.com

Licence : [MIT](LICENSE).

---

## English summary

A Python prototype that audits IFC models (completeness of names, levels, materials and common property sets) and an MCP server that lets an AI assistant query a model in natural language through read-only, deterministic IfcOpenShell tools. Quick start: `pip install -r requirements.txt`, then `python3 ifc_audit.py examples/maquette_test.ifc`. It is a prototype: rules are hard-coded (no IDS support), the server is read-only, and tool results are sent to the AI model, so check confidentiality before using it on a real project. MIT licence.

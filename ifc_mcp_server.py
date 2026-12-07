#!/usr/bin/env python3
"""
ifc_mcp_server.py - Serveur MCP pour interroger une maquette IFC en langage naturel

Expose a un assistant IA (Claude Desktop, Claude Code...) des outils en LECTURE SEULE
construits sur IfcOpenShell et sur les regles de ifc_audit.py.

Lancement manuel (test) :  python3 ifc_mcp_server.py
Le fichier IFC peut etre fourni :
  - par la variable d'environnement IFC_PATH, ou
  - en demandant a l'assistant d'utiliser l'outil `charger_modele`.

Dependances :  pip install ifcopenshell mcp
"""
import os
from collections import Counter, defaultdict

import ifcopenshell
import ifcopenshell.util.element as el

from ifc_audit import (
    REGLES_PAR_DEFAUT,
    elements_du_modele,
    nom_du_type,
    verifier,
)

try:  # MCP SDK v2
    from mcp.server.mcpserver import MCPServer as _Server
except ImportError:  # MCP SDK v1
    from mcp.server.fastmcp import FastMCP as _Server

mcp = _Server(
    "ifc-audit",
    instructions=(
        "Outils d'audit d'une maquette IFC (lecture seule). Commence par `charger_modele` "
        "si aucun modele n'est charge, puis `resume_modele` ou `audit_completude`. "
        "Reponds dans la langue de l'utilisateur et cite les GlobalId quand c'est utile."
    ),
)

_etat = {"modele": None, "chemin": None}


def _modele():
    if _etat["modele"] is None:
        chemin = os.environ.get("IFC_PATH")
        if not chemin:
            raise ValueError("Aucun modele charge. Utilise d'abord `charger_modele` avec le chemin du fichier .ifc.")
        _charger(chemin)
    return _etat["modele"]


def _charger(chemin):
    chemin = os.path.expanduser(chemin)
    if not os.path.isfile(chemin):
        raise ValueError(f"Fichier introuvable : {chemin}")
    _etat["modele"] = ifcopenshell.open(chemin)
    _etat["chemin"] = chemin


def _niveau(element):
    conteneur = el.get_container(element)
    return conteneur.Name if conteneur is not None and conteneur.Name else "(sans niveau)"


@mcp.tool()
def charger_modele(chemin: str) -> dict:
    """Charge un fichier IFC (chemin absolu ou commencant par ~) et renvoie un apercu."""
    _charger(chemin)
    m = _etat["modele"]
    return {
        "fichier": _etat["chemin"],
        "schema": m.schema,
        "nombre_elements": len(elements_du_modele(m)),
    }


@mcp.tool()
def resume_modele() -> dict:
    """Resume du modele : schema, nombre d'elements par categorie IFC et par niveau."""
    m = _modele()
    elements = elements_du_modele(m)
    par_niveau = Counter(_niveau(e) for e in elements)
    return {
        "fichier": _etat["chemin"],
        "schema": m.schema,
        "nombre_elements": len(elements),
        "par_categorie": dict(Counter(e.is_a() for e in elements).most_common()),
        "par_niveau": dict(par_niveau.most_common()),
    }


@mcp.tool()
def audit_completude(categorie: str | None = None) -> dict:
    """Audit de completude : taux d'elements complets, principaux manques et types concernes.
    Verifie nom, niveau, materiau et proprietes attendues (regles de ifc_audit.py).
    `categorie` optionnelle, par exemple 'IfcWall' ou 'IfcDoor'."""
    m = _modele()
    elements = [e for e in elements_du_modele(m) if categorie is None or e.is_a() == categorie]
    manques = Counter()
    types = defaultdict(lambda: [0, set()])
    incomplets = 0
    for e in elements:
        liste = verifier(e, REGLES_PAR_DEFAUT)
        if not liste:
            continue
        incomplets += 1
        for x in liste:
            manques[(e.is_a(), x)] += 1
        cle = (e.is_a(), nom_du_type(e))
        types[cle][0] += 1
        types[cle][1].update(liste)
    total = len(elements)
    return {
        "elements_analyses": total,
        "elements_incomplets": incomplets,
        "taux_completude_pct": round(100 * (total - incomplets) / total, 1) if total else None,
        "principaux_manques": [
            {"categorie": c, "manque": x, "occurrences": n} for (c, x), n in manques.most_common(10)
        ],
        "types_concernes": len(types),
        "types_les_plus_touches": [
            {"categorie": c, "type": t, "elements": nb, "manques": sorted(ms)}
            for (c, t), (nb, ms) in sorted(types.items(), key=lambda kv: -kv[1][0])[:10]
        ],
    }


@mcp.tool()
def elements_incomplets(categorie: str, limite: int = 20) -> dict:
    """Liste des elements incomplets d'une categorie IFC (ex. 'IfcColumn') avec leurs manques."""
    m = _modele()
    trouves = []
    total = 0
    for e in elements_du_modele(m):
        if e.is_a() != categorie:
            continue
        liste = verifier(e, REGLES_PAR_DEFAUT)
        if liste:
            total += 1
            if len(trouves) < limite:
                trouves.append(
                    {
                        "global_id": e.GlobalId,
                        "nom": e.Name,
                        "type": nom_du_type(e),
                        "niveau": _niveau(e),
                        "manques": liste,
                    }
                )
    return {"categorie": categorie, "total_incomplets": total, "affiches": len(trouves), "elements": trouves}


@mcp.tool()
def compter_par_niveau(categorie: str) -> dict:
    """Nombre d'elements d'une categorie IFC (ex. 'IfcDoor') pour chaque niveau."""
    m = _modele()
    c = Counter(_niveau(e) for e in elements_du_modele(m) if e.is_a() == categorie)
    return {"categorie": categorie, "par_niveau": dict(c.most_common()), "total": sum(c.values())}


@mcp.tool()
def proprietes_element(global_id: str) -> dict:
    """Toutes les proprietes (jeux de proprietes, quantites) d'un element a partir de son GlobalId."""
    m = _modele()
    try:
        e = m.by_guid(global_id)
    except RuntimeError:
        return {"erreur": f"GlobalId introuvable : {global_id}"}
    materiau = el.get_material(e)
    return {
        "classe": e.is_a(),
        "nom": e.Name,
        "type": nom_du_type(e),
        "niveau": _niveau(e),
        "materiau": materiau.Name if materiau is not None and hasattr(materiau, "Name") else None,
        "proprietes": {
            nom: {k: v for k, v in props.items() if k != "id"}
            for nom, props in el.get_psets(e).items()
        },
    }


if __name__ == "__main__":
    mcp.run()

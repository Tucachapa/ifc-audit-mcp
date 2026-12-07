#!/usr/bin/env python3
"""
strip_geometry.py - Retire la géométrie d'un IFC en conservant tout le reste
(hiérarchie spatiale, noms, types, jeux de propriétés, matériaux, classifications).

L'audit (ifc_audit.py) et le serveur MCP ne lisent pas la géométrie : leurs
résultats sont identiques sur l'IFC allégé, qui est beaucoup plus petit
(utile pour publier un exemple sans dépasser la limite de taille de GitHub).

Principe :
  1. détacher les représentations des produits, supprimer les objets qui les
     référencent (aspects de forme, styles de géométrie, calques) ;
  2. supprimer les représentations, puis les entités géométriques qui ne sont
     plus référencées (solides, faces, boucles, points...), de haut en bas.
Les placements des éléments (positions) sont conservés.

Usage :
  python3 tools/strip_geometry.py modele.ifc modele_sans_geometrie.ifc
"""
import sys
from collections import Counter

import ifcopenshell

# Entités géométriques supprimées si plus aucune entité ne les référence,
# classées de haut en bas (un parent doit disparaître avant ses enfants).
GEOMETRIE = [
    # solides, surfaces, courbes de haut niveau
    "IfcFacetedBrepWithVoids", "IfcFacetedBrep", "IfcAdvancedBrep",
    "IfcFaceBasedSurfaceModel", "IfcShellBasedSurfaceModel",
    "IfcBooleanClippingResult", "IfcBooleanResult",
    "IfcExtrudedAreaSolid", "IfcRevolvedAreaSolid", "IfcMappedItem",
    "IfcPolygonalFaceSet", "IfcTriangulatedFaceSet", "IfcCartesianPointList3D",
    "IfcGeometricCurveSet", "IfcGeometricSet",
    "IfcPolyline", "IfcCompositeCurve", "IfcCompositeCurveSegment",
    "IfcTrimmedCurve", "IfcCircle", "IfcEllipse",
    "IfcPolygonalBoundedHalfSpace", "IfcHalfSpaceSolid", "IfcPlane",
    # coques, faces, bords, boucles
    "IfcClosedShell", "IfcOpenShell", "IfcConnectedFaceSet",
    "IfcFaceSurface", "IfcFace", "IfcFaceOuterBound", "IfcFaceBound",
    "IfcPolyLoop", "IfcEdgeLoop",
    # profils
    "IfcArbitraryProfileDefWithVoids", "IfcArbitraryClosedProfileDef",
    "IfcRectangleProfileDef", "IfcCircleProfileDef",
    # bas niveau
    "IfcAxis2Placement3D", "IfcAxis2Placement2D", "IfcDirection", "IfcCartesianPoint",
]


def supprimer_tout(m, classe):
    n = 0
    try:
        instances = m.by_type(classe)
    except RuntimeError:  # classe absente du schéma
        return 0
    for e in instances:
        m.remove(e)
        n += 1
    return n


def supprimer_orphelines(m, classe):
    """Supprime les instances de `classe` (sans sous-types) qui ne sont plus référencées."""
    n = 0
    try:
        instances = m.by_type(classe, include_subtypes=False)
    except RuntimeError:
        return 0
    for e in instances:
        if m.get_total_inverses(e) == 0:
            m.remove(e)
            n += 1
    return n


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    src, dst = sys.argv[1], sys.argv[2]

    m = ifcopenshell.open(src)
    print(f"Ouvert : {src} ({m.schema})", flush=True)

    # 1. Détacher les représentations et supprimer ce qui les référence
    for p in m.by_type("IfcProduct"):
        p.Representation = None
    for classe in ("IfcTypeProduct",):
        for t in m.by_type(classe):
            t.RepresentationMaps = None
    n = supprimer_tout(m, "IfcShapeAspect")
    print(f"Aspects de forme supprimés : {n}", flush=True)
    n = supprimer_tout(m, "IfcPresentationLayerAssignment")
    print(f"Affectations de calques supprimées : {n}", flush=True)
    n = 0
    for s in m.by_type("IfcStyledItem"):
        if s.Item is not None:  # les styles de matériaux (Item vide) sont conservés
            m.remove(s)
            n += 1
    print(f"Styles de géométrie supprimés : {n}", flush=True)

    # 2. Supprimer les représentations
    n = supprimer_tout(m, "IfcProductDefinitionShape")
    n += supprimer_tout(m, "IfcRepresentationMap")
    for r in m.by_type("IfcShapeRepresentation"):
        m.remove(r)
        n += 1
    print(f"Représentations supprimées : {n}", flush=True)

    # 3. Supprimer les entités géométriques orphelines, de haut en bas
    for passe in (1, 2):
        total = 0
        for classe in GEOMETRIE:
            total += supprimer_orphelines(m, classe)
        print(f"Passe {passe} : {total} entités géométriques supprimées", flush=True)

    # En-tête : retire le chemin local d'origine et les mentions de personne / organisation
    try:
        h = m.header if hasattr(m, "header") else m.wrapped_data.header
        h.file_name.name = "proyecto_sans_geometrie.ifc"
        h.file_name.author = [""]
        h.file_name.organization = [""]
        h.file_name.authorization = ""
        h.file_description.description = [
            "Géométrie retirée pour publication ; hiérarchie, propriétés et matériaux conservés"
        ]
    except Exception as e:  # l'en-tête n'est pas critique pour l'audit
        print(f"Attention : en-tête non modifié ({e}). Vérifiez-le avant de publier.", flush=True)

    m.write(dst)
    print(f"Écrit : {dst}", flush=True)

    # Contrôle : ce qui reste le plus volumineux
    restes = Counter(e.is_a() for e in m)
    print("Entités les plus nombreuses restantes :", restes.most_common(5), flush=True)


if __name__ == "__main__":
    main()

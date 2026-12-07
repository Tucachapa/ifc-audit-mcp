#!/usr/bin/env python3
"""
ifc_audit.py - Audit rapide d'une maquette IFC

Sortie (lisible sur un seul ecran) :
  1. Nombre d'elements par categorie, avec le taux de completude
  2. Principaux manques (quelle information manque, combien de fois)
  3. Anomalies regroupees par type (corriger un type = corriger N elements)

Usage :
  python ifc_audit.py maquette.ifc
  python ifc_audit.py maquette.ifc --detail          (liste element par element)
  python ifc_audit.py maquette.ifc --csv anomalies.csv
  python ifc_audit.py maquette.ifc --regles regles.json

Les regles par defaut sont modifiables : c'est le point d'entree "metier"
(on y traduit un cahier des charges BIM / une convention BIM).
"""
import argparse
import csv
import json
import sys
from collections import Counter, defaultdict

import ifcopenshell
import ifcopenshell.util.element as el

# Regles par defaut : categorie IFC -> {pset: [proprietes attendues]}
REGLES_PAR_DEFAUT = {
    "IfcWall": {"Pset_WallCommon": ["FireRating", "IsExternal", "LoadBearing"]},
    "IfcSlab": {"Pset_SlabCommon": ["FireRating", "IsExternal", "LoadBearing"]},
    "IfcDoor": {"Pset_DoorCommon": ["FireRating", "IsExternal"]},
    "IfcWindow": {"Pset_WindowCommon": ["FireRating", "IsExternal"]},
    "IfcColumn": {"Pset_ColumnCommon": ["FireRating", "LoadBearing"]},
    "IfcBeam": {"Pset_BeamCommon": ["FireRating", "LoadBearing"]},
}

# Categories pour lesquelles un materiau est attendu
MATERIAU_ATTENDU = {"IfcWall", "IfcSlab", "IfcColumn", "IfcBeam"}

# Classes pour lesquelles le nom n'est pas exige (sous-composants generes
# automatiquement par certains logiciels, par exemple les couches d'une dalle)
NOM_NON_EXIGE = {"IfcBuildingElementPart"}

# Classes ignorees dans le comptage (structure spatiale, relations...)
IGNOREES = {"IfcProject", "IfcSite", "IfcBuilding", "IfcBuildingStorey", "IfcSpace"}


def vide(valeur):
    return valeur is None or (isinstance(valeur, str) and valeur.strip() == "")


def elements_du_modele(modele):
    """Tous les elements physiques (IfcElement), hors structure spatiale."""
    return [e for e in modele.by_type("IfcElement") if e.is_a() not in IGNOREES]


def verifier(element, regles):
    """Retourne la liste des manques pour un element."""
    manques = []
    classe = element.is_a()

    if classe not in NOM_NON_EXIGE and vide(element.Name):
        manques.append("Nom manquant")

    if el.get_container(element) is None:
        manques.append("Non rattache a un niveau")

    if classe in MATERIAU_ATTENDU and el.get_material(element) is None:
        manques.append("Materiau non assigne")

    psets = el.get_psets(element)
    for pset, props in regles.get(classe, {}).items():
        existant = psets.get(pset)
        if existant is None:
            manques.append(f"{pset} absent")
            continue
        for p in props:
            if vide(existant.get(p)):
                manques.append(f"{pset}.{p} vide")
    return manques


def nom_du_type(element):
    """Nom du type d'objet s'il existe, sinon le nom de l'element."""
    t = el.get_type(element)
    nom = (t.Name if t is not None else None) or element.Name
    return nom if not vide(nom) else "(sans nom)"


def tableau(lignes, entetes):
    largeurs = [max(len(str(x)) for x in col) for col in zip(entetes, *lignes)]
    fmt = "  ".join(f"{{:<{w}}}" for w in largeurs)
    sortie = [fmt.format(*entetes), fmt.format(*["-" * w for w in largeurs])]
    sortie += [fmt.format(*[str(c) for c in l]) for l in lignes]
    return "\n".join(sortie)


def main():
    ap = argparse.ArgumentParser(description="Audit rapide d'une maquette IFC")
    ap.add_argument("ifc", help="chemin du fichier .ifc")
    ap.add_argument("--csv", help="exporter les anomalies (element par element) dans un CSV")
    ap.add_argument("--detail", action="store_true", help="afficher la liste element par element")
    ap.add_argument("--regles", help="fichier JSON de regles (remplace les regles par defaut)")
    args = ap.parse_args()

    regles = REGLES_PAR_DEFAUT
    if args.regles:
        with open(args.regles, encoding="utf-8") as f:
            regles = json.load(f)

    try:
        modele = ifcopenshell.open(args.ifc)
    except Exception as e:
        sys.exit(f"Impossible d'ouvrir {args.ifc} : {e}")

    elements = elements_du_modele(modele)
    comptes = Counter(e.is_a() for e in elements)
    anomalies = []                      # (classe, type, GlobalId, nom, manques)
    par_classe_ko = defaultdict(int)
    par_manque = Counter()              # (classe, manque) -> nombre
    par_type = defaultdict(lambda: [0, set()])  # (classe, type) -> [nb, manques]

    for e in elements:
        manques = verifier(e, regles)
        if not manques:
            continue
        classe, tnom = e.is_a(), nom_du_type(e)
        par_classe_ko[classe] += 1
        anomalies.append((classe, tnom, e.GlobalId, e.Name or "(sans nom)", "; ".join(manques)))
        for m in manques:
            par_manque[(classe, m)] += 1
        par_type[(classe, tnom)][0] += 1
        par_type[(classe, tnom)][1].update(manques)

    total_ko = sum(par_classe_ko.values())
    pct = round(100 * (len(elements) - total_ko) / max(len(elements), 1))
    print(f"\nFichier : {args.ifc}  |  Schema : {modele.schema}  |  Elements : {len(elements)}")
    print(f"Bilan : {total_ko} element(s) incomplet(s) sur {len(elements)} ({pct} % complets)\n")

    print("1. ELEMENTS PAR CATEGORIE\n")
    lignes = []
    for classe, n in comptes.most_common():
        ko = par_classe_ko[classe]
        lignes.append((classe, n, ko, f"{round(100 * (n - ko) / n)} %"))
    print(tableau(lignes, ("Categorie", "Nombre", "Incomplets", "Completude")))

    print("\n2. PRINCIPAUX MANQUES\n")
    if par_manque:
        lignes = [(c, m, n) for (c, m), n in par_manque.most_common(10)]
        print(tableau(lignes, ("Categorie", "Information manquante", "Occurrences")))
        if len(par_manque) > 10:
            print(f"... et {len(par_manque) - 10} autre(s) type(s) de manque (voir --csv)")
    else:
        print("Aucune anomalie detectee.")

    print("\n3. ANOMALIES PAR TYPE (corriger un type corrige tous ses elements)\n")
    if par_type:
        tries = sorted(par_type.items(), key=lambda kv: -kv[1][0])
        lignes = [(c, t, nb, " ; ".join(sorted(ms))) for (c, t), (nb, ms) in tries[:12]]
        print(tableau(lignes, ("Categorie", "Type", "Elements", "Manques")))
        print(f"\n{len(par_type)} type(s) concerne(s) pour {total_ko} element(s)"
              + (f" (12 premiers affiches)" if len(par_type) > 12 else ""))

    if args.detail and anomalies:
        print("\nDETAIL ELEMENT PAR ELEMENT\n")
        print(tableau(sorted(anomalies), ("Categorie", "Type", "GlobalId", "Nom", "Manques")))

    if args.csv:
        with open(args.csv, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["Categorie", "Type", "GlobalId", "Nom", "Manques"])
            w.writerows(sorted(anomalies))
        print(f"\nAnomalies exportees : {args.csv}")


if __name__ == "__main__":
    main()

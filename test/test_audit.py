"""Tests de base sur la maquette d'exemple (examples/maquette_test.ifc).

Lancer :  python -m pytest
"""
import os
import sys

import ifcopenshell
import pytest

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

import ifc_audit  # noqa: E402

IFC = os.path.join(RACINE, "examples", "maquette_test.ifc")


@pytest.fixture(scope="module")
def modele():
    return ifcopenshell.open(IFC)


def test_nombre_elements(modele):
    assert len(ifc_audit.elements_du_modele(modele)) == 19


def test_element_complet_sans_manque(modele):
    mur = next(e for e in modele.by_type("IfcWall") if e.Name == "Mur ext 0A")
    assert ifc_audit.verifier(mur, ifc_audit.REGLES_PAR_DEFAUT) == []


def test_propriete_vide_signalee(modele):
    mur = next(e for e in modele.by_type("IfcWall") if e.Name == "Mur ext 0B")
    assert ifc_audit.verifier(mur, ifc_audit.REGLES_PAR_DEFAUT) == ["Pset_WallCommon.FireRating vide"]


def test_element_orphelin(modele):
    poutre = modele.by_type("IfcBeam")[0]
    manques = ifc_audit.verifier(poutre, ifc_audit.REGLES_PAR_DEFAUT)
    assert "Non rattache a un niveau" in manques
    assert "Materiau non assigne" in manques


def test_nom_manquant(modele):
    porte = next(e for e in modele.by_type("IfcDoor") if e.Name is None)
    assert "Nom manquant" in ifc_audit.verifier(porte, ifc_audit.REGLES_PAR_DEFAUT)


def test_outils_mcp():
    os.environ["IFC_PATH"] = IFC
    import ifc_mcp_server as srv

    resume = srv.resume_modele()
    assert resume["nombre_elements"] == 19
    audit = srv.audit_completude()
    assert audit["elements_incomplets"] == 10
    inconnu = srv.proprietes_element("0000000000000000000000")
    assert "erreur" in inconnu


REEL = os.path.join(RACINE, "examples", "proyecto_sans_geometrie.ifc")


@pytest.mark.skipif(not os.path.isfile(REEL), reason="maquette réelle allégée absente")
def test_maquette_reelle_bilan():
    m = ifcopenshell.open(REEL)
    elements = ifc_audit.elements_du_modele(m)
    incomplets = [e for e in elements if ifc_audit.verifier(e, ifc_audit.REGLES_PAR_DEFAUT)]
    assert len(elements) == 6728
    assert len(incomplets) == 671

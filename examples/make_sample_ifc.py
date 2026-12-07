"""Genere un petit IFC de test (volontairement incomplet) pour la demo."""
import sys
import ifcopenshell
import ifcopenshell.api.root
import ifcopenshell.api.unit
import ifcopenshell.api.context
import ifcopenshell.api.project
import ifcopenshell.api.aggregate
import ifcopenshell.api.spatial
import ifcopenshell.api.pset
import ifcopenshell.api.material

out = sys.argv[1] if len(sys.argv) > 1 else "maquette_test.ifc"

m = ifcopenshell.api.project.create_file(version="IFC4")
project = ifcopenshell.api.root.create_entity(m, ifc_class="IfcProject", name="Projet test")
ifcopenshell.api.unit.assign_unit(m)
ifcopenshell.api.context.add_context(m, context_type="Model")

site = ifcopenshell.api.root.create_entity(m, ifc_class="IfcSite", name="Site")
building = ifcopenshell.api.root.create_entity(m, ifc_class="IfcBuilding", name="Batiment A")
ifcopenshell.api.aggregate.assign_object(m, products=[site], relating_object=project)
ifcopenshell.api.aggregate.assign_object(m, products=[building], relating_object=site)

storeys = []
for i, name in enumerate(["RDC", "R+1", "R+2"]):
    s = ifcopenshell.api.root.create_entity(m, ifc_class="IfcBuildingStorey", name=name)
    s.Elevation = 3.0 * i
    ifcopenshell.api.aggregate.assign_object(m, products=[s], relating_object=building)
    storeys.append(s)

concrete = ifcopenshell.api.material.add_material(m, name="Beton C25/30", category="concrete")


def add(ifc_class, name, storey, props=None, material=True):
    e = ifcopenshell.api.root.create_entity(m, ifc_class=ifc_class, name=name)
    ifcopenshell.api.spatial.assign_container(m, products=[e], relating_structure=storey)
    if props:
        pset_name, values = props
        pset = ifcopenshell.api.pset.add_pset(m, product=e, name=pset_name)
        ifcopenshell.api.pset.edit_pset(m, pset=pset, properties=values)
    if material:
        ifcopenshell.api.material.assign_material(m, products=[e], material=concrete)
    return e


# Murs : quelques-uns bien renseignes, d'autres incomplets
for i, st in enumerate(storeys):
    add("IfcWall", f"Mur ext {i}A", st, ("Pset_WallCommon", {"FireRating": "REI60", "IsExternal": True, "LoadBearing": True}))
    add("IfcWall", f"Mur ext {i}B", st, ("Pset_WallCommon", {"FireRating": "", "IsExternal": True, "LoadBearing": True}))
    add("IfcWall", f"Mur int {i}", st, ("Pset_WallCommon", {"IsExternal": False}), material=(i != 2))
    add("IfcSlab", f"Dalle {i}", st, ("Pset_SlabCommon", {"FireRating": "REI60", "IsExternal": False, "LoadBearing": True}))

# Portes : une partie sans resistance au feu, une sans nom
add("IfcDoor", "Porte 01", storeys[0], ("Pset_DoorCommon", {"FireRating": "EI30", "IsExternal": False}))
add("IfcDoor", "Porte 02", storeys[0], ("Pset_DoorCommon", {"IsExternal": False}))
d = add("IfcDoor", "Porte 03", storeys[1])
d.Name = None
add("IfcWindow", "Fenetre 01", storeys[0], ("Pset_WindowCommon", {"IsExternal": True, "FireRating": "NR"}))
add("IfcWindow", "Fenetre 02", storeys[1], ("Pset_WindowCommon", {"IsExternal": True}))
add("IfcColumn", "Poteau 01", storeys[0], ("Pset_ColumnCommon", {"LoadBearing": True, "FireRating": "R60"}))

# Un element non rattache a un niveau
orphan = ifcopenshell.api.root.create_entity(m, ifc_class="IfcBeam", name="Poutre orpheline")

m.write(out)
print(f"IFC ecrit : {out}")

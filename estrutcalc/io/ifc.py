"""Exportação e importação IFC4 (IfcOpenShell): sólidos extrudados de perfil retangular ou I."""
import numpy as np

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.project
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.unit
import ifcopenshell.util.placement

from estrutcalc.core.cena3d import Elemento3D, base_local

CLASSE_DE = {"pilar": "IfcColumn", "viga": "IfcBeam", "laje": "IfcSlab", "parede": "IfcWall", "barra": "IfcMember"}
CATEGORIA_DE = {v: k for k, v in CLASSE_DE.items()}


def _comprimento(e: Elemento3D) -> float:
    return float(np.linalg.norm(np.array(e.p1, float) - np.array(e.p0, float)))


def exportar_ifc(cena: list, caminho: str, nome_projeto: str = "EstrutCALC") -> None:
    f = ifcopenshell.api.project.create_file(version="IFC4")
    projeto = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name=nome_projeto)
    ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "METERS"})  # coordenadas em metros
    modelo = ifcopenshell.api.context.add_context(f, context_type="Model")
    corpo = ifcopenshell.api.context.add_context(f, context_type="Model", context_identifier="Body",
                                                 target_view="MODEL_VIEW", parent=modelo)
    terreno = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSite", name="Terreno")
    predio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="Edificação")
    pavimento = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="Pavimento")
    ifcopenshell.api.aggregate.assign_object(f, products=[terreno], relating_object=projeto)
    ifcopenshell.api.aggregate.assign_object(f, products=[predio], relating_object=terreno)
    ifcopenshell.api.aggregate.assign_object(f, products=[pavimento], relating_object=predio)
    origem2d = f.createIfcAxis2Placement2D(f.createIfcCartesianPoint((0.0, 0.0)))
    for e in cena:
        comp = _comprimento(e)
        if comp <= 1e-9:
            raise ValueError(f"O elemento {e.nome} tem comprimento zero.")
        ex, ey, ez = base_local(e.p0, e.p1)
        if e.perfil[0] == "ret":
            _, larg, alt = e.perfil
            perfil = f.createIfcRectangleProfileDef("AREA", e.nome, origem2d, float(larg), float(alt))
        elif e.perfil[0] == "I":
            _, d, bf, tf, tw = e.perfil
            perfil = f.createIfcIShapeProfileDef("AREA", e.nome, origem2d, float(bf), float(d), float(tw), float(tf))
        else:
            raise ValueError(f'Perfil desconhecido no elemento {e.nome}: "{e.perfil[0]}".')
        posicao = f.createIfcAxis2Placement3D(f.createIfcCartesianPoint(tuple(map(float, e.p0))),
                                              f.createIfcDirection(tuple(map(float, ez))),
                                              f.createIfcDirection(tuple(map(float, ex))))
        solido = f.createIfcExtrudedAreaSolid(perfil, posicao, f.createIfcDirection((0.0, 0.0, 1.0)), comp)
        el = ifcopenshell.api.root.create_entity(f, ifc_class=CLASSE_DE.get(e.categoria, "IfcMember"), name=e.nome)
        el.Description = e.material or None
        el.ObjectPlacement = f.createIfcLocalPlacement(
            None, f.createIfcAxis2Placement3D(f.createIfcCartesianPoint((0.0, 0.0, 0.0))))
        el.Representation = f.createIfcProductDefinitionShape(
            None, None, [f.createIfcShapeRepresentation(corpo, "Body", "SweptSolid", [solido])])
        ifcopenshell.api.spatial.assign_container(f, products=[el], relating_structure=pavimento)
    try:
        f.write(caminho)
    except OSError as err:
        raise ValueError(f"Não foi possível gravar o IFC: {err}") from err


def importar_ifc(caminho: str):
    try:
        m = ifcopenshell.open(caminho)
    except Exception as err:   # IfcOpenShell levanta tipos próprios para arquivo inexistente ou inválido
        raise ValueError(f"Não foi possível ler o IFC: {err}") from err
    elementos, avisos = [], []
    for el in m.by_type("IfcElement"):
        categoria = CATEGORIA_DE.get(el.is_a())
        if categoria is None:
            continue
        solido = None
        for rep in (el.Representation.Representations if el.Representation else []):
            for item in rep.Items:
                if item.is_a("IfcExtrudedAreaSolid"):
                    solido = item
        if solido is None or not (solido.SweptArea.is_a("IfcRectangleProfileDef") or
                                  solido.SweptArea.is_a("IfcIShapeProfileDef")):
            avisos.append(f"{el.is_a()} \"{el.Name}\": geometria não suportada (só extrusão de perfil retangular ou I).")
            continue
        base = (ifcopenshell.util.placement.get_local_placement(el.ObjectPlacement) if el.ObjectPlacement
                else np.eye(4))
        mat = base @ ifcopenshell.util.placement.get_axis2placement(solido.Position)
        d_local = np.array(solido.ExtrudedDirection.DirectionRatios, float)
        d_local /= np.linalg.norm(d_local)
        p0 = mat[:3, 3]
        p1 = p0 + (mat[:3, :3] @ d_local) * float(solido.Depth)
        pf = solido.SweptArea
        perfil = (("ret", float(pf.XDim), float(pf.YDim)) if pf.is_a("IfcRectangleProfileDef") else
                  ("I", float(pf.OverallDepth), float(pf.OverallWidth), float(pf.FlangeThickness),
                   float(pf.WebThickness)))
        elementos.append(Elemento3D(el.Name or categoria, categoria, tuple(map(float, p0)), tuple(map(float, p1)),
                                    perfil, el.Description or ""))
    if not elementos:
        avisos.append("Nenhum elemento suportado (pilar, viga, laje, parede ou barra com extrusão) encontrado no IFC.")
    return elementos, avisos

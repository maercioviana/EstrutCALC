import ifcopenshell
import numpy as np
import pytest
from estrutcalc.core.barra_aco import BarraAco
from estrutcalc.core.cena3d import (cena_da_barra_aco, cena_da_laje, cena_da_parede, cena_do_portico)
from estrutcalc.core.laje import Laje
from estrutcalc.core.parede_alvenaria import ParedeAlvenaria
from estrutcalc.core.portico import Portico
from estrutcalc.io.ifc import exportar_ifc, importar_ifc


@pytest.fixture
def cena():
    return cena_do_portico(Portico(vaos=[5.0, 4.0], n_pavimentos=2, pe_direito=3.0))


def test_exporta_estrutura_espacial_e_classes(cena, tmp_path):
    f = str(tmp_path / "a.ifc")
    exportar_ifc(cena, f, nome_projeto="Teste")
    m = ifcopenshell.open(f)
    assert m.schema == "IFC4"
    assert len(m.by_type("IfcProject")) == 1 and len(m.by_type("IfcSite")) == 1
    assert len(m.by_type("IfcBuilding")) == 1 and len(m.by_type("IfcBuildingStorey")) == 1
    assert len(m.by_type("IfcColumn")) == 6 and len(m.by_type("IfcBeam")) == 4
    assert len(m.by_type("IfcExtrudedAreaSolid")) == 10
    assert {c.Name for c in m.by_type("IfcColumn")} == {f"P{k}-{a}" for k in (1, 2, 3) for a in (1, 2)}


def test_ida_e_volta_preserva_tudo(cena, tmp_path):
    f = str(tmp_path / "a.ifc")
    exportar_ifc(cena, f)
    lidos, avisos = importar_ifc(f)
    assert not avisos and len(lidos) == len(cena)
    por_nome = {e.nome: e for e in lidos}
    for orig in cena:
        e = por_nome[orig.nome]
        assert e.categoria == orig.categoria
        assert np.allclose(e.p0, orig.p0, atol=1e-6) and np.allclose(e.p1, orig.p1, atol=1e-6)
        assert e.perfil[0] == orig.perfil[0] and np.allclose(e.perfil[1:], orig.perfil[1:])
        assert e.material == orig.material


def test_perfil_i_laje_e_parede(tmp_path):
    cena = cena_da_barra_aco(BarraAco(), 6.0) + cena_da_laje(Laje(lx=4.0, ly=5.0, h=0.12)) + \
        cena_da_parede(ParedeAlvenaria(L=2.0, t=0.14, h=2.6))
    f = str(tmp_path / "b.ifc")
    exportar_ifc(cena, f)
    m = ifcopenshell.open(f)
    assert len(m.by_type("IfcIShapeProfileDef")) == 1 and len(m.by_type("IfcSlab")) == 1 and len(m.by_type("IfcWall")) == 1
    lidos, _ = importar_ifc(f)
    cats = sorted(e.categoria for e in lidos)
    assert cats == ["barra", "laje", "parede"]
    barra = next(e for e in lidos if e.categoria == "barra")
    assert barra.perfil[0] == "I" and np.allclose(barra.perfil[1:], (0.40, 0.20, 0.0125, 0.008))


def test_importacao_ignora_o_que_nao_suporta(tmp_path):
    import ifcopenshell.api.root, ifcopenshell.api.project
    m = ifcopenshell.api.project.create_file(version="IFC4")
    ifcopenshell.api.root.create_entity(m, ifc_class="IfcProject", name="p")
    ifcopenshell.api.root.create_entity(m, ifc_class="IfcColumn", name="sem geometria")
    f = str(tmp_path / "c.ifc")
    m.write(f)
    lidos, avisos = importar_ifc(f)
    assert lidos == [] and avisos


def test_arquivos_invalidos(tmp_path):
    ruim = tmp_path / "ruim.ifc"
    ruim.write_text("isto não é IFC", encoding="utf-8")
    with pytest.raises(ValueError):
        importar_ifc(str(ruim))
    with pytest.raises(ValueError):
        importar_ifc(str(tmp_path / "nao_existe.ifc"))


def test_cena_vazia_exporta_estrutura_sem_elementos(tmp_path):
    f = str(tmp_path / "v.ifc")
    exportar_ifc([], f)
    assert len(ifcopenshell.open(f).by_type("IfcProject")) == 1

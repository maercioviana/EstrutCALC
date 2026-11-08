import ezdxf
import pytest
from estrutcalc.core.cena3d import cena_do_portico
from estrutcalc.core.portico import Portico
from estrutcalc.io.dxf import exportar_dxf, importar_dxf


@pytest.fixture
def cena():
    return cena_do_portico(Portico(vaos=[5.0, 4.0], n_pavimentos=2, pe_direito=3.0))


def entidades(caminho, tipo, layer=None):
    msp = ezdxf.readfile(caminho).modelspace()
    return [e for e in msp.query(tipo) if layer is None or e.dxf.layer == layer]


def test_exporta_elevacao_com_camadas_e_eixos(cena, tmp_path):
    f = str(tmp_path / "a.dxf")
    exportar_dxf(cena, f, vista="elevacao")
    assert len(entidades(f, "LWPOLYLINE", "PILARES")) == 6
    assert len(entidades(f, "LWPOLYLINE", "VIGAS")) == 4
    assert len(entidades(f, "LINE", "EIXOS")) == 10
    assert len(entidades(f, "TEXT", "TEXTOS")) == 10
    p = entidades(f, "LWPOLYLINE", "PILARES")[0]
    xs = [pt[0] for pt in p.get_points()]
    assert max(xs) - min(xs) == pytest.approx(0.40) and p.closed       # h do pilar no plano


def test_exporta_planta_e_3d(cena, tmp_path):
    fp, f3 = str(tmp_path / "p.dxf"), str(tmp_path / "t.dxf")
    exportar_dxf(cena, fp, vista="planta")
    assert len(entidades(fp, "LWPOLYLINE")) == 10
    exportar_dxf(cena, f3, vista="3d")
    assert len(entidades(f3, "MESH")) == 10


def test_ida_e_volta_dos_eixos(cena, tmp_path):
    f = str(tmp_path / "a.dxf")
    exportar_dxf(cena, f, vista="elevacao")
    novos, avisos = importar_dxf(f)
    assert len(novos) == 10 and [e.categoria for e in novos].count("pilar") == 6 and not avisos
    originais = sorted((tuple(round(c, 6) for c in e.p0 + e.p1)) for e in cena)
    lidos = sorted((tuple(round(c, 6) for c in e.p0 + e.p1)) for e in novos)
    assert originais == lidos


def test_unidades_na_importacao(cena, tmp_path):
    f = str(tmp_path / "a.dxf")
    exportar_dxf(cena, f, vista="elevacao")
    em_cm, _ = importar_dxf(f, unidade="cm")
    assert max(e.p1[0] for e in em_cm) == pytest.approx(9.0 * 0.01)


def test_importa_polilinha_aberta_e_plano_xy(tmp_path):
    doc = ezdxf.new("R2018")
    doc.modelspace().add_lwpolyline([(0, 0), (4, 0), (4, 3)])
    f = str(tmp_path / "pl.dxf")
    doc.saveas(f)
    xz, _ = importar_dxf(f)
    assert len(xz) == 2 and [e.categoria for e in xz] == ["viga", "pilar"]
    xy, _ = importar_dxf(f, plano="xy")
    assert xy[1].p1 == pytest.approx((4.0, 3.0, 0.0)) and all(e.categoria == "viga" for e in xy)


def test_dxf_vazio_e_arquivo_invalido(tmp_path):
    doc = ezdxf.new("R2018")
    f = str(tmp_path / "vazio.dxf")
    doc.saveas(f)
    elementos, avisos = importar_dxf(f)
    assert elementos == [] and avisos
    ruim = tmp_path / "ruim.dxf"
    ruim.write_text("isto não é dxf", encoding="utf-8")
    with pytest.raises(ValueError):
        importar_dxf(str(ruim))
    with pytest.raises(ValueError):
        importar_dxf(str(tmp_path / "nao_existe.dxf"))


def test_vista_invalida(cena, tmp_path):
    with pytest.raises(ValueError):
        exportar_dxf(cena, str(tmp_path / "x.dxf"), vista="corte")

import ezdxf
import pytest

from estrutcalc.cad import base
from estrutcalc.cad import geom as g
from estrutcalc.cad.dxf_io import importar_dxf
from estrutcalc.cad.modelo import Desenho
from estrutcalc.io import dwg


def salvar(doc, tmp_path, nome="a.dxf"):
    p = tmp_path / nome
    doc.saveas(p)
    return str(p)


@pytest.mark.parametrize("unidade, fator", [(4, 0.001), (5, 0.01), (6, 1.0), (1, 0.0254)])
def test_unidade_do_arquivo_vira_metro(tmp_path, unidade, fator):
    doc = ezdxf.new(units=unidade)
    doc.modelspace().add_line((0, 0), (1000, 0))
    d, avisos = importar_dxf(salvar(doc, tmp_path))
    assert d.limites()[2] == pytest.approx(1000 * fator) and not avisos
    assert d.fator_declarado == pytest.approx(fator)


def test_sem_unidade_avisa_e_escala_manual_prevalece(tmp_path):
    doc = ezdxf.new(units=0)
    doc.modelspace().add_line((0, 0), (500, 0))
    arq = salvar(doc, tmp_path)
    d, avisos = importar_dxf(arq)
    assert d.limites()[2] == 500 and "não declara a unidade" in avisos[0] and d.fator_declarado is None
    assert importar_dxf(arq, 0.01)[0].limites()[2] == pytest.approx(5.0)


def test_bloco_espelhado_arco_de_polilinha_elipse_spline_e_cota(tmp_path):
    doc = ezdxf.new(setup=True, units=6)
    bloco = doc.blocks.new("PORTA")
    bloco.add_arc((1, 0), 0.5, 0, 90)
    msp = doc.modelspace()
    msp.add_blockref("PORTA", (0, 0), dxfattribs={"xscale": -1, "layer": "PORTAS"})
    d, _ = importar_dxf(salvar(doc, tmp_path))
    x0, y0, x1, y1 = d.limites()
    assert (x0, x1) == (pytest.approx(-1.5), pytest.approx(-1.0)) and y1 == pytest.approx(0.5)
    assert {e.camada for e in d.entidades.values()} == {"PORTAS"}          # camada 0 do bloco herda a da inserção

    doc = ezdxf.new(setup=True, units=6)
    msp = doc.modelspace()
    msp.add_lwpolyline([(0, 0, 1.0), (2, 0, 0.0)], format="xyb")            # semicírculo de raio 1
    msp.add_ellipse((10, 0), major_axis=(2, 0), ratio=0.5)
    msp.add_spline([(20, 0), (21, 1), (22, 0)])
    msp.add_linear_dim(base=(30, 1), p1=(30, 0), p2=(32, 0), dimstyle="EZDXF").render()
    d, avisos = importar_dxf(salvar(doc, tmp_path, "b.dxf"))
    ys = [p[1] for e in d.entidades.values() if e.tipo == "polilinha" for p in e.pts if p[0] <= 2.01]
    assert min(ys) == pytest.approx(-1.0, abs=0.01)
    assert d.limites()[2] > 31 and any(e.tipo == "texto" for e in d.entidades.values())
    assert not avisos


def test_arquivo_invalido_vira_mensagem(tmp_path):
    p = tmp_path / "x.dxf"
    p.write_text("isto não é um dxf")
    with pytest.raises(ValueError, match="DXF"):
        base.abrir_base(str(p))


def test_dwg_sem_conversor_e_dwg_corrompido(tmp_path, monkeypatch):
    p = tmp_path / "x.dwg"
    p.write_bytes(b"lixo")
    if dwg.conversor():
        with pytest.raises(ValueError, match="conversor"):
            base.abrir_base(str(p))
    monkeypatch.setattr(dwg, "conversor", lambda: None)
    with pytest.raises(ValueError, match="DXF"):
        base.abrir_base(str(p))


@pytest.mark.skipif(dwg.conversor() is None, reason="sem conversor de DWG nesta máquina")
def test_dwg_ida_e_volta_mantem_a_escala(tmp_path):
    import subprocess
    doc = ezdxf.new("R2018", units=5)
    doc.modelspace().add_line((0, 0), (400, 300))
    origem = salvar(doc, tmp_path, "planta com acentuação.dxf")
    destino = str(tmp_path / "planta com acentuação.dwg")
    if dwg.conversor() == "cadcraft":
        subprocess.run([dwg._cadcraft(), "convert", origem, destino], check=True, capture_output=True)
    else:
        from ezdxf.addons import odafc
        odafc.convert(origem, destino)
    d, _ = base.abrir_base(destino)
    assert d.limites() == pytest.approx((0, 0, 4, 3))


def test_calibrar_alinhar_e_origem():
    d = Desenho()
    d.linha((10, 10), (13, 14))
    base.mover_para_origem(d)
    assert d.limites() == pytest.approx((0, 0, 3, 4))
    assert base.calibrar(d, (0, 0), (3, 4), 10.0) == pytest.approx(2.0)
    with pytest.raises(ValueError):
        base.calibrar(d, (0, 0), (0, 0), 1.0)
    d = Desenho()
    d.linha((0, 0), g.polar((0, 0), 5, 93.0))
    assert base.alinhar(d, (0, 0), d.entidades[1].p2) == pytest.approx(-3.0)
    assert d.entidades[1].p2 == pytest.approx((0, 5), abs=1e-9)


def test_captura_extremidade_intersecao_medio_proximo():
    ind = base.IndiceCaptura([((0, 0), (10, 0)), ((3, -2), (3, 5)), ((-5000, 40), (5000, 40))])
    assert ind.capturar((0.05, 0.05), 0.2) == ((0, 0), "fim")
    assert ind.capturar((3.05, 0.05), 0.2)[1] == "inter"
    assert ind.capturar((5.05, 0.05), 0.2) == ((5.0, 0.0), "medio")
    assert ind.capturar((7.0, 0.1), 0.2) == ((7.0, 0.0), "prox")
    assert ind.capturar((100.0, 40.05), 0.2)[1] == "prox"                 # segmento longo continua capturável
    assert ind.capturar((7.0, 2.0), 0.2) is None

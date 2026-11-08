import ezdxf
import pytest
from estrutcalc.core.calculo_sapata import calcular_sapata
from estrutcalc.core.prancha_sapata import escolher_escala, montar_prancha
from estrutcalc.core.sapata import Sapata
from estrutcalc.io.dxf_sapata import exportar_dxf_sapata
from estrutcalc.report.prancha_pdf import gerar_prancha_pdf


@pytest.fixture()
def r():
    return calcular_sapata(Sapata())


def test_prancha_barras_conferem(r):
    q = {x["pos"]: x for x in montar_prancha(r)["quadro_ferros"]}
    assert q["N1"]["n"] == r.armadura_x["n"] and q["N1"]["bitola_mm"] == r.armadura_x["bitola_mm"]
    assert q["N2"]["n"] == r.armadura_y["n"] and q["N2"]["bitola_mm"] == r.armadura_y["bitola_mm"]
    assert q["N1"]["comp"] == pytest.approx(r.armadura_x["comp_barra"])


def test_peso_do_quadro(r):
    pr = montar_prancha(r)
    esperado = sum(x["n"] * x["comp"] * 0.00617 * x["bitola_mm"] ** 2 for x in pr["quadro_ferros"])
    assert pr["peso_total"] == pytest.approx(esperado)


def test_escala_escolhida(r):
    assert escolher_escala(r) == 20 and montar_prancha(r)["escala"] == 20
    assert montar_prancha(r, escala=25)["escala"] == 25
    assert escolher_escala(calcular_sapata(Sapata(A=3.0, B=3.0))) == 30


def test_papel_invalido(r):
    with pytest.raises(ValueError, match="Papel"):
        montar_prancha(r, papel="A0")


def test_dxf_reaberto(r, tmp_path):
    f = tmp_path / "s.dxf"
    exportar_dxf_sapata(r, str(f))
    msp = ezdxf.readfile(str(f)).modelspace()
    camadas = {e.dxf.layer for e in msp}
    assert {"CONTORNO", "ARMADURA", "COTAS", "TEXTOS", "CARIMBO", "EIXOS"} <= camadas
    circulos = [e for e in msp if e.dxftype() == "CIRCLE"]
    assert len(circulos) == r.armadura_x["n"] + r.armadura_y["n"]       # um corte mostra N2 em círculos, o outro N1
    textos = " ".join(e.dxf.text for e in msp if e.dxftype() == "TEXT")
    assert "N1" in textos and "N2" in textos and "CORTE A-A" in textos and "QUADRO DE FERROS" in textos


def test_pdf_gerado(r, tmp_path):
    f = tmp_path / "s.pdf"
    gerar_prancha_pdf(r, str(f))
    assert f.stat().st_size > 1000 and f.read_bytes()[:4] == b"%PDF"

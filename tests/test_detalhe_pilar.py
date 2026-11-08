import math

import ezdxf
import pytest
from estrutcalc.core.calculo_pilar import calcular_pilar
from estrutcalc.core.detalhe_pilar import detalhar_pilar, montar_prancha_pilar
from estrutcalc.core.pilar import Pilar
from estrutcalc.io.dxf_prancha import exportar_dxf_prancha
from estrutcalc.report.prancha_pdf import gerar_pdf_prancha


def test_pilar_referencia():
    r = calcular_pilar(Pilar())
    e = detalhar_pilar(r)
    n1, n2 = e.ferros
    assert n1.n == len(r.barras) and n1.bitola_mm == r.config[0]
    assert e.concreto_m3 == pytest.approx(0.25 * 0.40 * 3.0) and e.forma_m2 == pytest.approx(2 * (0.25 + 0.40) * 3.0)
    assert n1.comp == pytest.approx(3.0 + 40 * n1.bitola_mm / 1000)


def test_estribos_do_calculo():
    r = calcular_pilar(Pilar())
    chk = next(c for c in r.checks_por_grupo["Estribos"])
    e = detalhar_pilar(r)
    n2 = e.ferros[1]
    s = chk.valores["s [cm]"] / 100
    assert n2.bitola_mm == chk.resultado and n2.descricao == f"estribos c/ {chk.valores['s [cm]']:g} cm"
    assert n2.n == math.ceil(3.0 / s) + 1
    c = 0.03
    assert n2.comp == pytest.approx(2 * ((0.25 - 2 * c) + (0.40 - 2 * c)) + 2 * max(8 * n2.bitola_mm / 1000, 0.07))


def test_altura_informada():
    e = detalhar_pilar(calcular_pilar(Pilar()), altura=2.8)
    assert e.concreto_m3 == pytest.approx(0.25 * 0.40 * 2.8)


def test_pilar_sem_barras_levanta():
    r = calcular_pilar(Pilar(nk=20000e3, b=0.20, h=0.20, ma_h=500e3, mb_h=500e3))
    assert not r.barras
    with pytest.raises(ValueError, match="não foi dimensionado"):
        detalhar_pilar(r)


def test_prancha_pilar_dxf(tmp_path):
    r = calcular_pilar(Pilar())
    pr = montar_prancha_pilar(detalhar_pilar(r))
    exportar_dxf_prancha(pr, str(tmp_path / "p.dxf"))
    gerar_pdf_prancha(pr, str(tmp_path / "p.pdf"))
    msp = ezdxf.readfile(str(tmp_path / "p.dxf")).modelspace()
    assert len([c for c in msp if c.dxftype() == "CIRCLE"]) == len(r.barras)
    assert "SEÇÃO" in " ".join(t.dxf.text for t in msp if t.dxftype() == "TEXT")
    assert (tmp_path / "p.pdf").read_bytes()[:4] == b"%PDF"

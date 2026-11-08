import math

import ezdxf
import pytest
from estrutcalc.core.fundacao_corrida import (SapataCorrida, calcular_corrida, elemento_corrida, montar_prancha_corrida)
from estrutcalc.design.fundacoes2 import barras_por_metro, cisalhamento_unidirecional
from estrutcalc.io.dxf_prancha import exportar_dxf_prancha
from estrutcalc.report.prancha_pdf import gerar_pdf_prancha


def test_barras_por_metro():
    fi, s = barras_por_metro(5e-4)                      # 5 cm²/m
    assert fi == 8.0 and s == pytest.approx(0.10) or fi == 10.0
    a1 = math.pi * (fi / 1000) ** 2 / 4
    assert a1 / s >= 5e-4 - 1e-12 and 0.10 <= s <= 0.20
    with pytest.raises(ValueError, match="excessiva"):
        barras_por_metro(1.0)


def test_cisalhamento_unidirecional():
    c = cisalhamento_unidirecional(50e3, 0.3, 1.0, 0.003, 25.0)
    fctd = 0.21 * 25 ** (2 / 3) / 1.4 * 1e6
    assert c["vrd1"] == pytest.approx(0.25 * fctd * 1.3 * (1.2 + 40 * 0.003) * 1.0 * 0.3)
    assert c["util"] == pytest.approx(50e3 / c["vrd1"])


def test_referencia():
    r = calcular_corrida(SapataCorrida())
    # Nk = 200 kN/m: B ≥ 1,05·200e3/0,25e6 = 0,84 → com pesos reais o pré-dimensionamento fecha em múltiplo de 5 cm
    assert r.B >= 0.85 and r.B == pytest.approx(round(r.B / 0.05) * 0.05) and r.ok
    assert r.n_base / r.B <= 0.25e6 + 1
    assert r.rigida == (r.h >= (r.B - 0.20) / 3 - 1e-9)


def test_dimensoes_informadas():
    r = calcular_corrida(SapataCorrida(B=1.2, h=0.30))
    assert (r.B, r.h) == (1.2, 0.30)


def test_flexivel_tem_cisalhamento():
    r = calcular_corrida(SapataCorrida(B=1.5, h=0.20, nk=150e3))
    assert not r.rigida and "Cisalhamento" in r.checks_por_grupo


def test_momento_aumenta_largura():
    assert calcular_corrida(SapataCorrida(mk=30e3)).B > calcular_corrida(SapataCorrida()).B


def test_erros():
    with pytest.raises(ValueError, match="compress"):
        calcular_corrida(SapataCorrida(nk=0))
    with pytest.raises(ValueError, match="não cabe"):
        calcular_corrida(SapataCorrida(B=0.3, ap=0.5))


def test_elemento_e_quadro():
    r = calcular_corrida(SapataCorrida(L=10.0))
    e = elemento_corrida(r)
    assert e.concreto_m3 == pytest.approx(r.B * r.h * 10.0) and e.forma_m2 == pytest.approx(2 * r.h * 10.0)
    n1 = e.ferros[0]
    assert n1.n == math.floor((10.0 - 0.08) / r.principal["espac"] + 1e-9) + 1
    assert n1.n * math.pi * (n1.bitola_mm / 1000) ** 2 / 4 / 10.0 >= 0.9 * r.principal["as_efetivo"]


def test_prancha_dxf_pdf(tmp_path):
    r = calcular_corrida(SapataCorrida())
    pr = montar_prancha_corrida(r)
    exportar_dxf_prancha(pr, str(tmp_path / "c.dxf"))
    gerar_pdf_prancha(pr, str(tmp_path / "c.pdf"))
    msp = ezdxf.readfile(str(tmp_path / "c.dxf")).modelspace()
    assert "CORTE TRANSVERSAL" in " ".join(t.dxf.text for t in msp if t.dxftype() == "TEXT")
    assert (tmp_path / "c.pdf").read_bytes()[:4] == b"%PDF"
    assert pr["peso_total"] == pytest.approx(elemento_corrida(r).peso_aco)

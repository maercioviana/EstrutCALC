import math

import ezdxf
import numpy as np
import pytest
from estrutcalc.core.fundacao_radier import Radier, calcular_radier, elemento_radier, montar_prancha_radier
from estrutcalc.design.fundacoes2 import viga_sobre_molas
from estrutcalc.io.dxf_prancha import exportar_dxf_prancha
from estrutcalc.report.prancha_pdf import gerar_pdf_prancha


def test_viga_sobre_molas_equilibrio():
    L, ei, k = 6.0, 20e6, 5e6
    r = viga_sobre_molas(L, ei, k, [(1.0, 300e3), (5.0, 300e3)])
    assert np.trapezoid(r["p"], r["x"]) == pytest.approx(600e3, rel=2e-3)      # Σ pressão = Σ cargas
    assert r["w"][0] > 0 and abs(r["M"][0]) < 1e3 and abs(r["M"][-1]) < 1e3     # bordas livres: M ≈ 0


def test_viga_rigida_pressao_uniforme():
    L = 4.0
    r = viga_sobre_molas(L, 1e12, 1e6, [(0.0, 100e3), (4.0, 100e3)])           # praticamente rígida
    assert r["p"].max() / r["p"].min() == pytest.approx(1.0, abs=0.02)
    assert r["p"].mean() == pytest.approx(200e3 / L, rel=0.02)


def test_viga_flexivel_concentra_sob_a_carga():
    r = viga_sobre_molas(10.0, 1e6, 20e6, [(5.0, 100e3)])
    assert r["w"].argmax() == len(r["w"]) // 2 and r["w"][0] < 0.1 * r["w"].max()
    # solução de Hetenyi: w0 = P·β/(2k), β = (k/(4EI))^(1/4)
    beta = (20e6 / (4 * 1e6)) ** 0.25
    assert r["w"].max() == pytest.approx(100e3 * beta / (2 * 20e6), rel=0.03)


def test_parametros_invalidos():
    with pytest.raises(ValueError):
        viga_sobre_molas(0, 1, 1, [])


def test_referencia():
    r = calcular_radier(Radier())
    assert r.lx == pytest.approx(2 * 4.0 + 1.6) and r.ly == pytest.approx(9.6)
    assert r.ok and r.sigma_max <= 0.15e6 + 1
    assert r.h == pytest.approx(round(r.h / 0.05) * 0.05)
    assert all(m["espac"] >= 0.10 - 1e-9 and m["espac"] <= 0.20 + 1e-9 for m in r.malhas.values())


def test_simetria_x_y():
    r = calcular_radier(Radier())
    assert r.momentos["x_pos"] == pytest.approx(r.momentos["y_pos"], rel=0.02)


def test_mais_carga_mais_espessura_ou_armadura():
    a = calcular_radier(Radier())
    b = calcular_radier(Radier(n_pilar=1500e3, sigma_adm_MPa=0.30))
    assert b.h >= a.h and b.momentos["x_pos"] > a.momentos["x_pos"]


def test_erros():
    with pytest.raises(ValueError):
        calcular_radier(Radier(nx=0))
    with pytest.raises(ValueError, match="não cabe"):
        calcular_radier(Radier(nx=1, ny=1, bx=0.1, by=0.1, ap=0.5))


def test_elemento_e_prancha(tmp_path):
    r = calcular_radier(Radier())
    e = elemento_radier(r)
    assert [f.pos for f in e.ferros] == ["N1", "N2", "N3", "N4"]
    m = r.malhas["x_pos"]
    assert e.ferros[0].n == math.floor((r.ly - 0.08) / m["espac"] + 1e-9) + 1
    assert e.concreto_m3 == pytest.approx(r.lx * r.ly * r.h)
    pr = montar_prancha_radier(r)
    exportar_dxf_prancha(pr, str(tmp_path / "r.dxf"))
    gerar_pdf_prancha(pr, str(tmp_path / "r.pdf"))
    msp = ezdxf.readfile(str(tmp_path / "r.dxf")).modelspace()
    textos = " ".join(t.dxf.text for t in msp if t.dxftype() == "TEXT")
    assert "ARMADURA INFERIOR" in textos and "ARMADURA SUPERIOR" in textos
    assert (tmp_path / "r.pdf").read_bytes()[:4] == b"%PDF" and pr["peso_total"] == pytest.approx(e.peso_aco)

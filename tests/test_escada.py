import math

import ezdxf
import pytest
from estrutcalc.core.escada import Escada, _cargas, _esforcos, calcular_escada, elemento_escada, montar_prancha_escada
from estrutcalc.io.dxf_prancha import exportar_dxf_prancha
from estrutcalc.report.prancha_pdf import gerar_pdf_prancha


def test_geometria():
    r = calcular_escada(Escada())
    assert r.n_degraus == 11 and r.piso == pytest.approx(3.0 / 11)
    assert r.alfa == pytest.approx(math.atan2(0.18, 3.0 / 11)) and r.l_inclinado == pytest.approx(3.0 / math.cos(r.alfa))


def test_esforcos_biapoiada_carga_uniforme():
    sp = Escada()
    g_l, g_p = _cargas(sp, 0.5)
    x, M, V, ra = _esforcos(sp, g_l, g_p, 1.0, 1.0)
    w = g_l + sp.q
    assert M.max() == pytest.approx(w * 3.0**2 / 8, rel=2e-3) and ra == pytest.approx(w * 3.0 / 2, rel=1e-3)
    assert abs(V).max() == pytest.approx(w * 3.0 / 2, rel=2e-3)


def test_peso_proprio():
    g_l, g_p = _cargas(Escada(g_rev=0.0), math.radians(30))
    assert g_l == pytest.approx(25e3 * (0.12 / math.cos(math.radians(30)) + 0.09)) and g_p == pytest.approx(25e3 * 0.12)


def test_referencia_atende():
    r = calcular_escada(Escada())
    assert r.ok and r.md > 0
    a1 = math.pi * (r.principal["bitola_mm"] / 1000) ** 2 / 4 / r.principal["espac"]
    assert a1 >= 0.0015 * 0.12 * 0.9 and 0.06 <= r.principal["espac"] <= 0.20


def test_patamar_aumenta_vao():
    assert calcular_escada(Escada(pat_i=1.0, pat_f=1.0, h=0.16)).L == pytest.approx(5.0)
    assert calcular_escada(Escada(pat_i=1.0, h=0.16)).md > calcular_escada(Escada(h=0.16)).md


def test_secao_insuficiente_e_entradas():
    with pytest.raises(ValueError, match="insuficiente"):
        calcular_escada(Escada(h=0.06, lx=6.0, q=5000))
    with pytest.raises(ValueError):
        calcular_escada(Escada(lx=0))


def test_blondel_reprova_piso_espelho_ruins():
    r = calcular_escada(Escada(espelho=0.20, piso=0.35, lx=2.1))
    assert not r.ok


def test_elemento_e_prancha(tmp_path):
    r = calcular_escada(Escada(pat_i=0.8, h=0.14))
    e = elemento_escada(r)
    n1 = e.ferros[0]
    assert n1.n == math.floor((1.2 - 0.05) / r.principal["espac"] + 1e-9) + 1
    assert n1.comp == pytest.approx(r.l_inclinado + 0.8 - 0.05 + 2 * 10 * n1.bitola_mm / 1000)
    assert e.concreto_m3 == pytest.approx(1.2 * ((r.l_inclinado + 0.8) * 0.14 + r.n_degraus * r.piso * 0.18 / 2))
    pr = montar_prancha_escada(r)
    exportar_dxf_prancha(pr, str(tmp_path / "e.dxf"))
    gerar_pdf_prancha(pr, str(tmp_path / "e.pdf"))
    msp = ezdxf.readfile(str(tmp_path / "e.dxf")).modelspace()
    assert "CORTE LONGITUDINAL" in " ".join(t.dxf.text for t in msp if t.dxftype() == "TEXT")
    assert (tmp_path / "e.pdf").read_bytes()[:4] == b"%PDF" and pr["peso_total"] == pytest.approx(e.peso_aco)

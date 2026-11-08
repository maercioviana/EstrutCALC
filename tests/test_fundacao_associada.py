import math

import ezdxf
import pytest
from estrutcalc.core.fundacao_associada import (SapataAssociada, calcular_associada, elemento_associada,
                                                montar_prancha_associada, _esforcos)
from estrutcalc.io.dxf_prancha import exportar_dxf_prancha
from estrutcalc.report.prancha_pdf import gerar_pdf_prancha


def test_centro_de_cargas_e_equilibrio():
    sp = SapataAssociada()
    r = calcular_associada(sp)
    assert r.x_cg == pytest.approx(700e3 * 3.0 / 1600e3)
    # a sapata é centrada no centro de cargas: s1 = A/2 − x_cg
    assert r.s_pilares[0] == pytest.approx(r.A / 2 - r.x_cg) and r.s_pilares[1] - r.s_pilares[0] == pytest.approx(3.0)
    ss, M, V, pr, nd1, nd2 = _esforcos(sp, r.A, *r.s_pilares)
    assert M[-1] == pytest.approx(0.0, abs=1e-3 * nd1) and V[-1] == pytest.approx(0.0, abs=1e-3 * nd1)   # equilíbrio


def test_referencia_atende():
    r = calcular_associada(SapataAssociada())
    assert r.ok and r.n_base / (r.A * r.B) <= 0.25e6 + 1
    assert r.A == pytest.approx(round(r.A / 0.05) * 0.05)
    assert r.md_neg > 0 and r.md_pos > 0


def test_armadura_cobre_calculada():
    r = calcular_associada(SapataAssociada())
    for lado in (r.inferior, r.superior):
        assert lado["as_efetivo"] > 0 and 0.10 <= lado["espac"] <= 0.20


def test_pilar_fora_da_sapata():
    with pytest.raises(ValueError, match="não cabem"):
        calcular_associada(SapataAssociada(A=1.0))


def test_entradas_invalidas():
    with pytest.raises(ValueError):
        calcular_associada(SapataAssociada(n1k=0))
    with pytest.raises(ValueError):
        calcular_associada(SapataAssociada(dist=0.2))


def test_h_informada_insuficiente_levanta():
    with pytest.raises(ValueError):
        calcular_associada(SapataAssociada(h=0.20, n1k=3000e3, n2k=3000e3, sigma_adm_MPa=0.4))


def test_elemento_e_prancha(tmp_path):
    r = calcular_associada(SapataAssociada())
    e = elemento_associada(r)
    assert [f.pos for f in e.ferros] == ["N1", "N2", "N3", "N4"]
    assert e.concreto_m3 == pytest.approx(r.A * r.B * r.h)
    pr = montar_prancha_associada(r)
    exportar_dxf_prancha(pr, str(tmp_path / "a.dxf"))
    gerar_pdf_prancha(pr, str(tmp_path / "a.pdf"))
    msp = ezdxf.readfile(str(tmp_path / "a.dxf")).modelspace()
    assert "CORTE LONGITUDINAL" in " ".join(t.dxf.text for t in msp if t.dxftype() == "TEXT")
    assert (tmp_path / "a.pdf").read_bytes()[:4] == b"%PDF" and pr["peso_total"] == pytest.approx(e.peso_aco)

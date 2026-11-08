import math

import ezdxf
import pytest
from estrutcalc.core.fundacao_bloco import BlocoEstacas, calcular_bloco, elemento_bloco, montar_prancha_bloco
from estrutcalc.design import fundacoes2 as f2
from estrutcalc.io.dxf_prancha import exportar_dxf_prancha
from estrutcalc.report.prancha_pdf import gerar_pdf_prancha


def test_arranjos_e_reacoes():
    for n in range(1, 7):
        c = f2.arranjo_estacas(n, 1.0)
        assert len(c) == n
        assert sum(x for x, _ in c) == pytest.approx(0, abs=1e-12) and sum(y for _, y in c) == pytest.approx(0, abs=1e-12)
        rs = f2.reacoes_estacas(c, 1000e3, 0, 0)
        assert sum(rs) == pytest.approx(1000e3) and max(rs) == pytest.approx(1000e3 / n)
    with pytest.raises(ValueError):
        f2.arranjo_estacas(7, 1.0)
    assert f2.espacamento_estaca("hélice contínua", 0.30) == pytest.approx(0.90)
    assert f2.espacamento_estaca("pré-moldada", 0.30) == pytest.approx(0.75)


def test_reacao_com_momento():
    c = f2.arranjo_estacas(2, 1.0)
    rs = f2.reacoes_estacas(c, 1000e3, 0, 100e3)             # My·x/Σx² = 100e3·0,5/0,5 = ±100 kN
    assert rs == pytest.approx([400e3, 600e3])


def test_bielas_blevot_duas_estacas():
    c = f2.arranjo_estacas(2, 1.0)
    rd = [700e3, 700e3]                                       # P = 1400 kN
    d = 0.5
    t = f2.tirantes(c, rd, 0.4, 0.4, d)
    assert t["tx"] == pytest.approx(1400e3 * (2 * 1.0 - 0.4) / (8 * d)) and t["ty"] == 0
    assert f2.altura_util_minima(c, 0.4, 0.4) == pytest.approx(1.0 / 2 - 0.4 / 4)
    assert f2.angulos_bielas(c, 0.4, 0.4, 0.4) == pytest.approx(45.0)


def test_bielas_quatro_estacas():
    c = f2.arranjo_estacas(4, 1.0)
    P = 2000e3
    t = f2.tirantes(c, [P / 4] * 4, 0.4, 0.4, 0.6)
    assert t["tx"] == pytest.approx(P * (2 * 1.0 - 0.4) / (16 * 0.6)) and t["ty"] == pytest.approx(t["tx"])


def test_automatico_escolhe_n_pela_carga():
    r = calcular_bloco(BlocoEstacas())                       # 1200 kN / 600 kN por estaca
    assert r.n == 3 or r.n == 2 or r.n == 4
    assert max(r.reacoes) <= 600e3 + 1e-6 and r.ok
    r1 = calcular_bloco(BlocoEstacas(nk=400e3))
    assert r1.n == 1


def test_mais_de_seis_estacas():
    with pytest.raises(ValueError, match="mais de 6"):
        calcular_bloco(BlocoEstacas(nk=8000e3))


def test_estaca_acima_da_admissivel_reprova():
    r = calcular_bloco(BlocoEstacas(n=2, nk=2000e3))
    assert not r.ok and any("admiss" in c.mensagem for cs in r.checks_por_grupo.values() for c in cs)


def test_n_invalido_e_tipo_invalido():
    with pytest.raises(ValueError):
        calcular_bloco(BlocoEstacas(n=7))
    with pytest.raises(ValueError, match="desconhecido"):
        calcular_bloco(BlocoEstacas(tipo_estaca="xyz"))


def test_tirante_cobre_armadura():
    r = calcular_bloco(BlocoEstacas(n=4, nk=2000e3, ap=0.5, bp=0.5))
    rd = [1.4 * x for x in f2.reacoes_estacas(r.coords, 2000e3, 0, 0)]
    t = f2.tirantes(r.coords, rd, 0.5, 0.5, r.d)
    assert r.tir_x["as_efetivo"] >= t["tx"] / (500e6 / 1.15) - 1e-12


def test_elemento_e_prancha(tmp_path):
    r = calcular_bloco(BlocoEstacas(n=4, nk=2000e3, ap=0.5, bp=0.5, mkx=0, mky=0))
    e = elemento_bloco(r)
    assert e.concreto_m3 == pytest.approx(r.A * r.B * r.h) and e.ferros[0].n == r.tir_x["n"] * r.tir_x["linhas"]
    pr = montar_prancha_bloco(r)
    exportar_dxf_prancha(pr, str(tmp_path / "b.dxf"))
    gerar_pdf_prancha(pr, str(tmp_path / "b.pdf"))
    msp = ezdxf.readfile(str(tmp_path / "b.dxf")).modelspace()
    assert len([x for x in msp if x.dxftype() == "CIRCLE"]) == 4
    assert (tmp_path / "b.pdf").read_bytes()[:4] == b"%PDF" and pr["peso_total"] == pytest.approx(e.peso_aco)


def test_um_a_seis_estacas_geram_elemento():
    for n in range(1, 7):
        r = calcular_bloco(BlocoEstacas(n=n, nk=300e3 * n, ap=0.5, bp=0.5))
        assert elemento_bloco(r).ferros

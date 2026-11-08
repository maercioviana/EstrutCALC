import math

import numpy as np
import pytest
from estrutcalc.analysis.portico2d import (ApoioNo, Barra, CargaBarra, CargaNo, No, Portico2D, combinar,
                                           resolver_portico)

EI, EA = 1e7, 1e12


def modelo(nos, barras, apoios, cargas_nos=(), cargas_barras=()):
    return Portico2D([No(*n) for n in nos], list(barras), list(apoios), list(cargas_nos), list(cargas_barras))


def test_coluna_em_balanco_com_carga_horizontal():
    m = modelo([(0, 0), (0, 3)], [Barra(0, 1, EA, EI)], [ApoioNo(0, True, True, True)], [CargaNo(1, fx=10e3)])
    r = resolver_portico(m)
    assert r.u[1][0] == pytest.approx(10e3 * 27 / (3 * EI), rel=1e-6)
    rx, ry, mz = r.reacoes[0]
    assert rx == pytest.approx(-10e3) and ry == pytest.approx(0, abs=1e-6) and mz == pytest.approx(30e3)
    b = r.barras[0]
    assert abs(b.M[0]) == pytest.approx(30e3, rel=1e-6) and abs(b.M[-1]) == pytest.approx(0, abs=1e-3)
    assert np.allclose(abs(b.V), 10e3)


def test_viga_biapoiada_carga_uniforme_vertical():
    m = modelo([(0, 0), (2.5, 0), (5, 0)], [Barra(0, 1, EA, EI), Barra(1, 2, EA, EI)],
               [ApoioNo(0, True, True, False), ApoioNo(2, False, True, False)],
               cargas_barras=[CargaBarra(0, qv=10e3), CargaBarra(1, qv=10e3)])
    r = resolver_portico(m)
    assert r.reacoes[0][1] == pytest.approx(25e3, rel=1e-9) and r.reacoes[2][1] == pytest.approx(25e3, rel=1e-9)
    assert r.u[1][1] == pytest.approx(-5 * 10e3 * 5**4 / (384 * EI), rel=1e-9)
    mm = max(b.M.max() for b in r.barras)
    assert mm == pytest.approx(10e3 * 25 / 8, rel=1e-9)


def test_portico_simetrico_engastado_contra_solucao_analitica():
    L = 4.0
    barras = [Barra(0, 1, EA, EI), Barra(1, 2, EA, EI), Barra(3, 2, EA, EI)]
    m = modelo([(0, 0), (0, L), (L, L), (L, 0)], barras,
               [ApoioNo(0, True, True, True), ApoioNo(3, True, True, True)],
               cargas_barras=[CargaBarra(1, qv=10e3)])
    r = resolver_portico(m)
    viga = r.barras[1]
    q = 10e3
    assert viga.M[0] == pytest.approx(-q * L**2 / 18, rel=5e-3)
    assert viga.M[len(viga.M) // 2] == pytest.approx(5 * q * L**2 / 72, rel=5e-3)
    assert viga.M[-1] == pytest.approx(-q * L**2 / 18, rel=5e-3)
    assert r.reacoes[0][1] == pytest.approx(q * L / 2, rel=1e-6)


def test_equilibrio_com_barra_inclinada():
    nos = [(0, 0), (0, 3), (4, 4), (4, 0)]
    barras = [Barra(0, 1, EA, EI), Barra(1, 2, EA, EI), Barra(3, 2, EA, EI)]
    qv, fx = 10e3, 5e3
    m = modelo(nos, barras, [ApoioNo(0, True, True, True), ApoioNo(3, True, True, False)],
               [CargaNo(1, fx=fx)], [CargaBarra(1, qv=qv)])
    r = resolver_portico(m)
    comp = math.hypot(4, 1)
    rx = sum(v[0] for v in r.reacoes.values())
    ry = sum(v[1] for v in r.reacoes.values())
    assert rx == pytest.approx(-fx, rel=1e-9)
    assert ry == pytest.approx(qv * comp, rel=1e-9)
    # equilíbrio de momentos em relação à origem
    mom_reac = sum(nos[k][0] * v[1] - nos[k][1] * v[0] + v[2] for k, v in r.reacoes.items())
    mom_carga = (2.0 * (-qv * comp) - 3.5 * 0.0) + (0 * 0 - 3.0 * fx)
    assert mom_reac + mom_carga == pytest.approx(0, abs=1e-3)


def test_rotula_no_meio_da_viga():
    L = 3.0
    m = modelo([(0, 0), (L, 0), (2 * L, 0)], [Barra(0, 1, EA, EI, lib_j=True), Barra(1, 2, EA, EI)],
               [ApoioNo(0, True, True, True), ApoioNo(2, False, True, False)],
               cargas_barras=[CargaBarra(0, qv=10e3), CargaBarra(1, qv=10e3)])
    r = resolver_portico(m)
    q = 10e3
    a, b = r.barras
    assert a.M[-1] == pytest.approx(0, abs=1e-3) and b.M[0] == pytest.approx(0, abs=1e-3)
    assert r.reacoes[2][1] == pytest.approx(q * L / 2, rel=1e-9)
    assert a.M[0] == pytest.approx(-(q * L**2 / 2 + q * L / 2 * L), rel=1e-9)


def test_combinar_soma_linear():
    m = modelo([(0, 0), (5, 0)], [Barra(0, 1, EA, EI)],
               [ApoioNo(0, True, True, False), ApoioNo(1, False, True, False)], cargas_barras=[CargaBarra(0, qv=10e3)])
    r = resolver_portico(m)
    c = combinar([(1.4, r), (0.5, r)])
    assert c.barras[0].M.max() == pytest.approx(1.9 * r.barras[0].M.max())
    assert c.reacoes[0][1] == pytest.approx(1.9 * r.reacoes[0][1])


def test_estrutura_instavel():
    m = modelo([(0, 0), (5, 0)], [Barra(0, 1, EA, EI)], [ApoioNo(0, True, True, False)])
    with pytest.raises(ValueError, match="instável"):
        resolver_portico(m)


def test_barra_de_comprimento_zero():
    m = modelo([(0, 0), (0, 0)], [Barra(0, 1, EA, EI)], [ApoioNo(0, True, True, True)])
    with pytest.raises(ValueError):
        resolver_portico(m)

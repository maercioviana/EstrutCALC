import numpy as np
import pytest
from estrutcalc.analysis.laje_fd import resolver_laje

APOIADA = {"x0": "apoiada", "x1": "apoiada", "y0": "apoiada", "y1": "apoiada"}
ENGASTADA = {"x0": "engastada", "x1": "engastada", "y0": "engastada", "y1": "engastada"}


def navier(lx, ly, nu, x, y, q=1.0, D=1.0, termos=99):
    """Solução em série de Navier (placa simplesmente apoiada, carga uniforme), independente do solver."""
    w = mx = my = 0.0
    for m in range(1, termos + 1, 2):
        for n in range(1, termos + 1, 2):
            a, b = m * np.pi / lx, n * np.pi / ly
            wmn = 16 * q / (np.pi**2 * m * n * D * (a**2 + b**2) ** 2)
            s = np.sin(a * x) * np.sin(b * y)
            w += wmn * s
            mx += D * (a**2 + nu * b**2) * wmn * s
            my += D * (b**2 + nu * a**2) * wmn * s
    return w, mx, my


def centro(r):
    return r.w.shape[0] // 2, r.w.shape[1] // 2


@pytest.mark.parametrize("lx,ly", [(4.0, 4.0), (6.0, 4.0)])
def test_apoiada_contra_navier(lx, ly):
    r = resolver_laje(lx, ly, APOIADA, nu=0.2, n=40)
    j, i = centro(r)
    w, mx, my = navier(lx, ly, 0.2, lx / 2, ly / 2)
    assert r.w[j, i] == pytest.approx(w, rel=0.015)
    assert r.mx[j, i] == pytest.approx(mx, rel=0.015)
    assert r.my[j, i] == pytest.approx(my, rel=0.015)


def test_engastada_quadrada_contra_timoshenko():
    a = 4.0
    r = resolver_laje(a, a, ENGASTADA, nu=0.2, n=40)
    j, i = centro(r)
    assert r.w[j, i] == pytest.approx(0.00126 * a**4, rel=0.03)
    assert r.mx[j, 0] == pytest.approx(-0.0513 * a**2, rel=0.03)  # meio da borda x0
    assert r.mx.min() >= -0.0513 * a**2 * 1.03


def test_simetria_quadrada_engastada():
    r = resolver_laje(4.0, 4.0, ENGASTADA, n=40)
    assert np.allclose(r.mx, r.my.T, rtol=1e-6, atol=1e-9)
    assert np.allclose(r.w, r.w[::-1, ::-1], rtol=1e-6, atol=1e-12)


def test_borda_apoiada_tem_momento_normal_nulo():
    r = resolver_laje(4.0, 3.0, APOIADA, n=40)
    assert np.allclose(r.mx[:, 0], 0, atol=1e-9)
    assert np.allclose(r.my[0, :], 0, atol=1e-9)


def test_uma_borda_engastada_gera_momento_negativo_nela():
    bordas = dict(APOIADA, x0="engastada")
    r = resolver_laje(4.0, 4.0, bordas, n=40)
    j, _ = centro(r)
    assert r.mx[j, 0] < 0
    assert r.mx[j, -1] == pytest.approx(0.0, abs=1e-9)


@pytest.mark.parametrize("lx,ly", [(0, 4), (4, -1)])
def test_dimensoes_invalidas(lx, ly):
    with pytest.raises(ValueError):
        resolver_laje(lx, ly, APOIADA)


def test_condicao_de_borda_invalida():
    with pytest.raises(ValueError):
        resolver_laje(4, 4, dict(APOIADA, x0="livre"))

import math

import pytest
from estrutcalc.design.pilar import (alfa_b, curvatura_aproximada, esbeltez, lambda1, m1d_min,
                                     momento_total_padrao)
from estrutcalc.materials.concreto import Concreto


def test_esbeltez():
    assert esbeltez(3.0, 0.30) == pytest.approx(3.0 * math.sqrt(12) / 0.30)


@pytest.mark.parametrize("ma,mb,esperado", [(20, 10, 0.8), (20, -10, 0.4), (20, -20, 0.4), (20, 20, 1.0), (10, 20, 0.8)])
def test_alfa_b(ma, mb, esperado):
    # |MA| ≥ |MB|; o mais solicitado é MA (a função ordena)
    assert alfa_b(ma, mb) == pytest.approx(esperado)


def test_alfa_b_sem_momento():
    assert alfa_b(0.0, 0.0) == 1.0


def test_lambda1_dentro_dos_limites():
    # e1/h = 100/1000/0,30 = 1/3 ; αb = 0,8 -> (25 + 12,5/3)/0,8
    assert lambda1(1000e3, 100e3, 0.30, 0.8) == pytest.approx((25 + 12.5 / 3) / 0.8)


def test_lambda1_limite_inferior_35_e_superior_90():
    assert lambda1(1000e3, 0.0, 0.30, 1.0) == 35.0       # (25)/1 = 25 -> 35
    assert lambda1(1000e3, 5000e3, 0.30, 0.4) == 90.0    # muito grande -> 90


def test_momento_minimo():
    assert m1d_min(1000e3, 0.30) == pytest.approx(1000e3 * (0.015 + 0.03 * 0.30))


def test_curvatura_aproximada():
    c = Concreto(25)
    nd, ac, h = 1000e3, 0.30 * 0.30, 0.30
    nu = nd / (ac * c.fcd)
    assert curvatura_aproximada(nd, ac, h, c) == pytest.approx(0.005 / (h * (nu + 0.5)))


def test_curvatura_limitada_a_0_005_sobre_h():
    c = Concreto(25)
    assert curvatura_aproximada(1.0, 0.09, 0.30, c) == pytest.approx(0.005 / 0.30)


def test_momento_total_padrao_valor_a_mao():
    # 30 × 30; le = 4 m; Nd = 1000 kN; M1dA = 50 kN·m; αb = 1
    c = Concreto(25)
    nd, h, le, ac = 1000e3, 0.30, 4.0, 0.09
    nu = nd / (ac * c.fcd)
    inv_r = min(0.005 / (h * (nu + 0.5)), 0.005 / h)
    esperado = 1.0 * 50e3 + nd * le**2 / 10 * inv_r
    assert momento_total_padrao(nd, 50e3, 1.0, ac, h, le, c) == pytest.approx(esperado)


def test_momento_total_nao_menor_que_primeira_ordem():
    c = Concreto(25)
    assert momento_total_padrao(100e3, 50e3, 0.4, 0.09, 0.30, 0.5, c) >= 50e3

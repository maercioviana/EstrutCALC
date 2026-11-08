import math

import pytest
from estrutcalc.design.perfil_i import PerfilI

MM = 1e-3


def perfil():
    return PerfilI(d=300 * MM, bf=150 * MM, tf=10 * MM, tw=6 * MM)


def test_propriedades_a_mao():
    p = perfil()
    assert p.h == pytest.approx(280 * MM)
    assert p.area == pytest.approx(4680 * MM**2)
    assert p.Ix == pytest.approx(7.40688e7 * MM**4, rel=1e-4)
    assert p.Iy == pytest.approx(5.63e6 * MM**4, rel=1e-3)
    assert p.Zx == pytest.approx(552_600 * MM**3)
    assert p.Zy == pytest.approx((10 * 150**2 / 2 + 280 * 6**2 / 4) * MM**3)
    assert p.J == pytest.approx(120_160 * MM**4)
    assert p.Cw == pytest.approx(10 * 150**3 * 290**2 / 24 * MM**6)


def test_derivadas():
    p = perfil()
    assert p.Wx == pytest.approx(p.Ix / (0.150))
    assert p.Wy == pytest.approx(p.Iy / (0.075))
    assert p.rx == pytest.approx(math.sqrt(p.Ix / p.area))
    assert p.ry == pytest.approx(math.sqrt(p.Iy / p.area))
    assert p.r0_quadrado == pytest.approx(p.rx**2 + p.ry**2)


@pytest.mark.parametrize("kw", [dict(d=0.0), dict(tw=0.2), dict(tf=0.16), dict(bf=-1.0), dict(tw=0.0)])
def test_dimensoes_invalidas(kw):
    base = dict(d=0.300, bf=0.150, tf=0.010, tw=0.006)
    base.update(kw)
    with pytest.raises(ValueError):
        PerfilI(**base)

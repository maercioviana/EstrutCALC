import numpy as np
import pytest
from estrutcalc.core.cena3d import (Elemento3D, base_local, cena_da_barra_aco, cena_da_laje, cena_da_parede,
                                    cena_do_pilar, cena_do_portico, malha)
from estrutcalc.core.barra_aco import BarraAco
from estrutcalc.core.laje import Laje
from estrutcalc.core.parede_alvenaria import ParedeAlvenaria
from estrutcalc.core.pilar import Pilar
from estrutcalc.core.portico import Portico


def test_base_local_eixo_vertical_e_horizontal():
    ex, ey, ez = base_local((0, 0, 0), (0, 0, 3))
    assert np.allclose(ex, (1, 0, 0)) and np.allclose(ey, (0, 1, 0)) and np.allclose(ez, (0, 0, 1))
    ex, ey, ez = base_local((0, 0, 0), (5, 0, 0))
    assert np.allclose(ez, (1, 0, 0)) and np.allclose(ey, (0, 0, 1)) and np.allclose(ex, (0, -1, 0))
    assert np.allclose(np.cross(ex, ey), ez)


def test_malha_retangular_de_pilar():
    e = Elemento3D("P1", "pilar", (1, 2, 0), (1, 2, 3), ("ret", 0.25, 0.40))
    v, f = malha(e)
    assert v.shape == (8, 3) and len(f) == 6
    assert v.min(axis=0) == pytest.approx((1 - 0.125, 2 - 0.20, 0.0)) and v.max(axis=0) == pytest.approx((1.125, 2.2, 3.0))


def test_malha_de_perfil_i():
    e = Elemento3D("B", "barra", (0, 0, 0), (4, 0, 0), ("I", 0.40, 0.20, 0.0125, 0.008))
    v, f = malha(e)
    assert v.shape == (24, 3)
    assert v[:, 0].max() - v[:, 0].min() == pytest.approx(4.0)
    assert v[:, 2].max() - v[:, 2].min() == pytest.approx(0.40)       # altura do perfil = d
    assert v[:, 1].max() - v[:, 1].min() == pytest.approx(0.20)       # largura = bf


def test_elemento_invalido():
    with pytest.raises(ValueError):
        malha(Elemento3D("x", "viga", (0, 0, 0), (0, 0, 0), ("ret", 0.2, 0.5)))
    with pytest.raises(ValueError):
        malha(Elemento3D("x", "viga", (0, 0, 0), (1, 0, 0), ("ret", 0.0, 0.5)))
    with pytest.raises(ValueError):
        malha(Elemento3D("x", "viga", (0, 0, 0), (1, 0, 0), ("tubo", 1.0)))


def test_cena_do_portico():
    cena = cena_do_portico(Portico(vaos=[5.0, 4.0], n_pavimentos=2, pe_direito=3.0))
    cats = [e.categoria for e in cena]
    assert cats.count("pilar") == 6 and cats.count("viga") == 4
    pilar = next(e for e in cena if e.nome == "P1-1")
    assert pilar.p0 == pytest.approx((0, 0, 0)) and pilar.p1 == pytest.approx((0, 0, 3.0)) and pilar.perfil == ("ret", 0.25, 0.40)
    viga = next(e for e in cena if e.nome == "V2-2")
    assert viga.p0 == pytest.approx((5.0, 0, 6.0)) and viga.p1 == pytest.approx((9.0, 0, 6.0))


def test_cenas_dos_outros_modulos():
    p = cena_do_pilar(Pilar(b=0.25, h=0.40, le_h=3.0))
    assert p[0].categoria == "pilar" and p[0].p1[2] == pytest.approx(3.0)
    lj = cena_da_laje(Laje(lx=4.0, ly=5.0, h=0.12))
    assert lj[0].categoria == "laje" and lj[0].perfil == ("ret", 4.0, 5.0) and lj[0].p1[2] == pytest.approx(0.12)
    pa = cena_da_parede(ParedeAlvenaria(L=2.0, t=0.14, h=2.6))
    assert pa[0].categoria == "parede" and pa[0].perfil == ("ret", 2.0, 0.14)
    ba = cena_da_barra_aco(BarraAco(), comprimento=6.0)
    assert ba[0].perfil[0] == "I" and ba[0].p1[0] == pytest.approx(6.0)

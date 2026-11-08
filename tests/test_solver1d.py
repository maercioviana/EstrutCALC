import numpy as np
import pytest
from estrutcalc.core.viga import Apoio, CargaDistribuida, CargaPontual, Viga
from estrutcalc.analysis.solver1d import resolver

EI = 1e7


def viga(L, apoios, dist=(), pont=()):
    return Viga(L, EI, list(apoios), list(dist), list(pont))


def test_biapoiada_carga_uniforme():
    v = viga(5, [Apoio(0, "articulado"), Apoio(5, "articulado")], [CargaDistribuida(0, 5, 10e3)])
    r = resolver(v)
    assert r.M.max() == pytest.approx(10e3 * 25 / 8, rel=1e-6)
    assert r.reacoes[0] == pytest.approx(25e3, rel=1e-6)
    assert r.reacoes[5] == pytest.approx(25e3, rel=1e-6)
    # flecha máxima 5qL^4/(384EI), para baixo (negativa)
    assert abs(r.flecha).max() == pytest.approx(5 * 10e3 * 5**4 / (384 * EI), rel=1e-3)


def test_biapoiada_carga_pontual_no_meio():
    v = viga(4, [Apoio(0, "articulado"), Apoio(4, "articulado")], pont=[CargaPontual(2, 20e3)])
    r = resolver(v)
    assert r.M.max() == pytest.approx(20e3 * 4 / 4, rel=1e-6)
    assert abs(r.V).max() == pytest.approx(10e3, rel=1e-6)


def test_dois_vaos_iguais():
    v = viga(8, [Apoio(0, "articulado"), Apoio(4, "articulado"), Apoio(8, "articulado")],
             [CargaDistribuida(0, 8, 10e3)])
    r = resolver(v)
    assert r.M.min() == pytest.approx(-10e3 * 16 / 8, rel=1e-6)
    assert r.reacoes[4] == pytest.approx(5 * 10e3 * 4 / 4, rel=1e-6)
    assert r.reacoes[0] == pytest.approx(3 * 10e3 * 4 / 8, rel=1e-6)


def test_balanco():
    v = viga(2, [Apoio(0, "engaste")], [CargaDistribuida(0, 2, 10e3)])
    r = resolver(v)
    assert r.M.min() == pytest.approx(-10e3 * 4 / 2, rel=1e-6)
    assert r.reacoes[0] == pytest.approx(20e3, rel=1e-6)


def test_sem_carga_tudo_zero():
    v = viga(5, [Apoio(0, "articulado"), Apoio(5, "articulado")])
    r = resolver(v)
    assert np.allclose(r.M, 0) and np.allclose(r.V, 0) and np.allclose(r.flecha, 0)


def test_comprimento_invalido():
    with pytest.raises(ValueError):
        resolver(viga(0, [Apoio(0, "engaste")]))


def test_viga_instavel():
    with pytest.raises(ValueError):
        resolver(viga(5, [Apoio(0, "articulado")], [CargaDistribuida(0, 5, 1e3)]))


def test_carga_fora_da_viga():
    with pytest.raises(ValueError):
        resolver(viga(5, [Apoio(0, "engaste")], pont=[CargaPontual(7, 1e3)]))

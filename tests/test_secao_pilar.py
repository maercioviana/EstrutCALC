import math

import pytest
from estrutcalc.design.secao_pilar import curva_NM, layout_barras, momento_resistente
from estrutcalc.materials.aco import Aco
from estrutcalc.materials.concreto import Concreto

B, H = 0.30, 0.40
DLINHA = 0.04


def barras(n_b=2, n_h=2, phi=16.0):
    return layout_barras(B, H, n_b, n_h, phi, DLINHA)


def test_layout_conta_barras_e_simetria():
    bs = layout_barras(0.30, 0.50, 3, 4, 20.0, 0.04)
    assert len(bs) == 2 * 3 + 2 * 4 - 4
    assert sum(b.area for b in bs) == pytest.approx(len(bs) * math.pi * 0.020**2 / 4)
    assert sum(b.x for b in bs) == pytest.approx(0.0, abs=1e-12)
    assert sum(b.y for b in bs) == pytest.approx(0.0, abs=1e-12)
    assert max(b.x for b in bs) == pytest.approx(0.15 - 0.04)
    assert max(b.y for b in bs) == pytest.approx(0.25 - 0.04)


def test_compressao_pura_analitica():
    c, a = Concreto(25), Aco()
    bs = barras()
    N, _ = curva_NM(B, H, bs, c, a, "h")
    as_total = sum(b.area for b in bs)
    n0 = 0.85 * c.fcd * B * H + as_total * min(a.es * 0.002, a.fyd)
    assert N.max() == pytest.approx(n0, rel=0.005)


def test_acima_de_n0_nao_ha_momento_resistente():
    c, a = Concreto(25), Aco()
    assert momento_resistente(B, H, barras(), c, a, 1e9, "h") == 0.0


def test_flexao_pura_contra_bloco_retangular_independente():
    c, a = Concreto(25), Aco()
    bs = barras(2, 2, 16.0)
    asf = sum(b.area for b in bs) / 2  # área por face
    d = H - DLINHA
    fcd = c.fcd

    def residuo(x):
        es_c = 0.0035 * (x - DLINHA) / x
        es_t = 0.0035 * (d - x) / x
        sc = max(-a.fyd, min(a.fyd, a.es * es_c))
        st = max(-a.fyd, min(a.fyd, a.es * es_t))
        return 0.85 * fcd * B * 0.8 * x + asf * sc - asf * st

    lo, hi = 0.02, 0.4
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if residuo(mid) < 0 else (lo, mid)
    x = (lo + hi) / 2
    es_c = 0.0035 * (x - DLINHA) / x
    es_t = 0.0035 * (d - x) / x
    sc = max(-a.fyd, min(a.fyd, a.es * es_c))
    st = max(-a.fyd, min(a.fyd, a.es * es_t))
    m_ref = 0.85 * fcd * B * 0.8 * x * (H / 2 - 0.4 * x) + asf * sc * (H / 2 - DLINHA) + asf * st * (H / 2 - DLINHA)
    m = momento_resistente(B, H, bs, c, a, 0.0, "h")
    assert m == pytest.approx(m_ref, rel=0.05)


def test_compressao_aumenta_o_momento_resistente_antes_do_balanceado():
    c, a = Concreto(25), Aco()
    bs = barras(3, 3, 16.0)
    assert momento_resistente(B, H, bs, c, a, 300e3, "h") > momento_resistente(B, H, bs, c, a, 0.0, "h")


def test_quadrada_simetrica_nas_duas_direcoes():
    c, a = Concreto(30), Aco()
    bs = layout_barras(0.30, 0.30, 3, 3, 16.0, 0.04)
    mh = momento_resistente(0.30, 0.30, bs, c, a, 800e3, "h")
    mb = momento_resistente(0.30, 0.30, bs, c, a, 800e3, "b")
    assert mh == pytest.approx(mb, rel=1e-9)
    assert mh > 0


def test_direcao_com_dimensao_maior_resiste_mais():
    c, a = Concreto(25), Aco()
    bs = barras(3, 3, 16.0)
    assert momento_resistente(B, H, bs, c, a, 600e3, "h") > momento_resistente(B, H, bs, c, a, 600e3, "b")

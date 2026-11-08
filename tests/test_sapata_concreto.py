import math

import pytest
from estrutcalc.design.sapata import (altura_minima_rigida, armadura_bielas, armadura_flexao, biela_compressao,
                                      e_rigida, puncao)

FYD = 500e6 / 1.15
FCD = 25e6 / 1.4


def test_rigidez():
    assert altura_minima_rigida(1.85, 0.30) == pytest.approx(0.51667, abs=1e-4)
    assert e_rigida(0.55, 1.85, 0.30) and not e_rigida(0.50, 1.85, 0.30)


def test_bielas_referencia():
    r = armadura_bielas(1120e3, 1.85, 0.30, 0.50, FYD)
    assert r["rs"] == pytest.approx(434e3) and r["as_nec"] * 1e4 == pytest.approx(9.982, abs=1e-3)


def test_biela_compressao():
    r = biela_compressao(1120e3, 0.30, 0.30, 0.50, 25.0, FCD)
    assert r["tensao"] == pytest.approx(1120e3 / (1.2 * 0.5))                 # 1,867 MPa
    assert r["limite"] == pytest.approx(0.27 * 0.9 * FCD) and r["util"] < 1


def test_flexao_coerente():
    r = armadura_flexao(300e3, 1.85, 0.30, 1.85, 0.40, 0.45, FCD, FYD)
    assert r["md"] == pytest.approx(300e3 * 1.85 * 0.82**2 / 2)
    # equilíbrio: Md = As·fyd·(d − 0,4x), com x = As·fyd/(0,68·b·fcd)
    x = r["as_nec"] * FYD / (0.68 * 1.85 * FCD)
    assert x == pytest.approx(r["x"]) and r["as_nec"] * FYD * (0.40 - 0.4 * x) == pytest.approx(r["md"])
    assert r["as_min"] == pytest.approx(0.0015 * 1.85 * 0.45) and r["ok"]


def test_flexao_excessiva():
    r = armadura_flexao(3e6, 1.85, 0.30, 1.85, 0.20, 0.25, FCD, FYD)
    assert not r["ok"]


def test_puncao():
    nd, sig, ap, bp, d, rho = 1120e3, 330e3, 0.30, 0.30, 0.30, 0.001
    r = puncao(nd, sig, ap, bp, d, 25.0, rho)
    u = 4 * 0.30 + 4 * math.pi * 0.30
    ac = 0.09 + 4 * 0.30 * 0.60 + math.pi * 0.6**2
    assert r["u"] == pytest.approx(u) and r["tau_sd"] == pytest.approx((nd - sig * ac) / (u * d))
    assert r["tau_rd1"] == pytest.approx(0.13 * (1 + math.sqrt(20 / 30)) * (100 * 0.001 * 25) ** (1 / 3) * 1e6)

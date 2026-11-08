import math

import pytest
from estrutcalc.design.detalhe_sapata import comprimento_basico, detalhar

FYD = 500e6 / 1.15


def test_detalhar_cobre_a_area_e_respeita_espacamento():
    r = detalhar(10.63e-4, 1.95, 1.95, 0.04, 0.55, 0.30, 25.0, FYD)
    assert r["as_efetivo"] >= 10.63e-4 and 0.10 <= r["espac"] <= 0.20
    assert r["n"] * math.pi * (r["bitola_mm"] / 1000) ** 2 / 4 == pytest.approx(r["as_efetivo"])
    assert r["comp_barra"] == pytest.approx(1.95 - 0.08 + 2 * 0.47)


def test_comprimento_basico():
    fbd = 2.25 * 0.21 * 25 ** (2 / 3) / 1.4 * 1e6
    assert comprimento_basico(12.5, 25.0, FYD) == pytest.approx(0.0125 / 4 * FYD / fbd)


def test_sapata_estreita():
    with pytest.raises(ValueError):
        detalhar(1e-3, 0.05, 1.0, 0.04, 0.3, 0.2, 25.0, FYD)

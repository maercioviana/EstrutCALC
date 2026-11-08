import math

import pytest
from estrutcalc.design.sapata import (arredondar_5cm, area_necessaria, deslizamento, tensoes_solo, tombamento)


def test_area_necessaria_referencia():
    assert area_necessaria(800e3, 0.05, 0.25e6) == pytest.approx(3.36)


def test_arredondar_5cm():
    assert arredondar_5cm(math.sqrt(3.36)) == pytest.approx(1.85)
    assert arredondar_5cm(1.85) == pytest.approx(1.85)


def test_tensoes_centrada():
    t = tensoes_solo(840e3, 0, 0, 1.85, 1.85)
    assert t["sigma_max"] == pytest.approx(840e3 / 1.85**2) and not t["parcial"]
    assert t["sigma_min"] == pytest.approx(t["sigma_max"])


def test_tensoes_excentrica_trapezio():
    t = tensoes_solo(840e3, 0, 100e3, 1.85, 1.85)      # ex = 0,119 m < A/6 = 0,308
    m = 840e3 / 1.85**2
    assert t["sigma_max"] == pytest.approx(m * (1 + 6 * (100e3 / 840e3) / 1.85))
    assert t["sigma_min"] == pytest.approx(m * (1 - 6 * (100e3 / 840e3) / 1.85)) and not t["parcial"]


def test_contato_parcial():
    t = tensoes_solo(840e3, 0, 420e3, 1.85, 1.85)      # ex = 0,5 m > A/6
    assert t["parcial"] and t["sigma_min"] == 0.0
    c = 3 * (1.85 / 2 - 0.5)
    assert t["sigma_max"] == pytest.approx(2 * 840e3 / (c * 1.85))
    assert t["area_comprimida"] == pytest.approx(c * 1.85)


def test_excentricidade_fora():
    with pytest.raises(ValueError, match="Excentricidade"):
        tensoes_solo(840e3, 0, 840e3 * 1.0, 1.85, 1.85)


def test_biaxial_fora_do_nucleo():
    with pytest.raises(ValueError, match="duas direções"):
        tensoes_solo(840e3, 300e3, 300e3, 1.85, 1.85)


def test_carga_invalida():
    with pytest.raises(ValueError, match="compress"):
        tensoes_solo(0, 0, 0, 1.85, 1.85)
    with pytest.raises(ValueError):
        area_necessaria(-1, 0.05, 0.25e6)


def test_tombamento_e_deslizamento():
    assert tombamento(840e3, 200e3, 1.85) == pytest.approx(840e3 * 0.925 / 200e3)
    assert tombamento(840e3, 0, 1.85) == math.inf
    assert deslizamento(840e3, 100e3, 25, 0, 1.85, 1.85) == pytest.approx(840e3 * math.tan(math.radians(25)) / 100e3)
    assert deslizamento(840e3, 0, 25, 0, 1.85, 1.85) == math.inf

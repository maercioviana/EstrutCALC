import pytest
from estrutcalc.materials.concreto import Concreto
from estrutcalc.materials.aco import Aco


def test_fcd():
    assert Concreto(30).fcd == pytest.approx(30e6 / 1.4)


def test_lambda_e_sigma_cd_ate_50():
    c = Concreto(30)
    assert c.lam == 0.8
    assert c.eta == 1.0
    assert c.eta_cc == 1.0  # (40/30)^(1/3) > 1 -> limitado a 1,0
    assert c.sigma_cd == pytest.approx(0.85 * 30e6 / 1.4)


def test_parametros_acima_de_50():
    c = Concreto(70)
    assert c.lam == pytest.approx(0.8 - (70 - 50) / 400)
    assert c.eta == pytest.approx(1 - (70 - 50) / 200)
    assert c.eta_cc == pytest.approx((40 / 70) ** (1 / 3))
    assert c.sigma_cd == pytest.approx(0.85 * c.eta * c.eta_cc * 70e6 / 1.4)


def test_resistencia_a_tracao():
    c = Concreto(30)
    assert c.fct_m == pytest.approx(0.3 * 30 ** (2 / 3) * 1e6)
    assert c.fct_inf == pytest.approx(0.7 * c.fct_m)
    assert c.fctd == pytest.approx(c.fct_inf / 1.4)


def test_modulos():
    c = Concreto(30)
    assert c.eci == pytest.approx(5600 * 30 ** 0.5 * 1e6)
    assert c.ecs == pytest.approx((0.8 + 0.2 * 30 / 80) * c.eci)


def test_aco():
    a = Aco()
    assert a.fyd == pytest.approx(500e6 / 1.15)
    assert a.es == 210e9
    assert a.nome == "CA-50"


@pytest.mark.parametrize("fck", [15, 95])
def test_fck_fora_da_faixa(fck):
    with pytest.raises(ValueError):
        Concreto(fck)

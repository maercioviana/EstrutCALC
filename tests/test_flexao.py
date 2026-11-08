import pytest
from estrutcalc.design.flexao import dimensionar_flexao
from estrutcalc.materials.aco import Aco
from estrutcalc.materials.concreto import Concreto


def por_nome(checks, trecho):
    return next(c for c in checks if trecho in c.nome)


@pytest.mark.xfail(reason="aguardando confirmação do autor (valor calculado pelo construtor)", strict=False)
def test_exemplo_do_spec_secao_12():
    checks = dimensionar_flexao(200e3, 0.30, 0.65, 0.61, Concreto(30), Aco())
    assert por_nome(checks, "calculada").resultado == pytest.approx(7.95e-4, rel=0.005)
    assert por_nome(checks, "x/d").resultado == pytest.approx(0.13, abs=0.005)


def test_momento_zero_usa_armadura_minima():
    checks = dimensionar_flexao(0.0, 0.20, 0.50, 0.45, Concreto(25), Aco())
    adotada = por_nome(checks, "adotada")
    minima = por_nome(checks, "mínima")
    assert adotada.resultado == pytest.approx(minima.resultado)
    assert minima.resultado == pytest.approx(0.0015 * 0.20 * 0.50)


def test_secao_insuficiente():
    checks = dimensionar_flexao(2000e3, 0.30, 0.65, 0.61, Concreto(30), Aco())
    lim = por_nome(checks, "x/d")
    assert lim.ok is False
    assert "insuficiente" in lim.mensagem
    assert not any("calculada" in c.nome for c in checks)


def test_secao_insuficiente_sem_raiz_real():
    checks = dimensionar_flexao(1e9, 0.30, 0.65, 0.61, Concreto(30), Aco())
    assert any(c.ok is False and "insuficiente" in c.mensagem for c in checks)


def test_fck_70_usa_lambda_075():
    checks = dimensionar_flexao(200e3, 0.30, 0.65, 0.61, Concreto(70), Aco())
    assert por_nome(checks, "λ").resultado == pytest.approx(0.75)
    assert por_nome(checks, "x/d").ok is True


@pytest.mark.parametrize("b,h,d", [(0, 0.5, 0.45), (0.2, 0, 0.45), (0.2, 0.5, 0.5), (0.2, 0.5, 0.6)])
def test_dimensoes_invalidas(b, h, d):
    with pytest.raises(ValueError):
        dimensionar_flexao(100e3, b, h, d, Concreto(25), Aco())


def test_fator_as_min_reduz_armadura_minima():
    c1 = dimensionar_flexao(0.0, 1.0, 0.12, 0.105, Concreto(25), Aco())
    c2 = dimensionar_flexao(0.0, 1.0, 0.12, 0.105, Concreto(25), Aco(), fator_as_min=0.67)
    assert por_nome(c2, "mínima").resultado == pytest.approx(0.67 * por_nome(c1, "mínima").resultado)

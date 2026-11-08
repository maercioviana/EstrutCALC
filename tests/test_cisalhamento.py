import pytest
from estrutcalc.design.cisalhamento import dimensionar_cisalhamento
from estrutcalc.materials.aco import Aco
from estrutcalc.materials.concreto import Concreto

B, D = 0.20, 0.45


def get(checks, trecho):
    return next(c for c in checks if trecho in c.nome)


def test_vd_pequeno_usa_armadura_minima():
    checks = dimensionar_cisalhamento(30e3, B, D, Concreto(25), Aco())
    assert get(checks, "adotada").resultado == pytest.approx(2.0519711e-4, rel=1e-4)
    assert get(checks, "biela").ok is True


def test_vd_150kn():
    checks = dimensionar_cisalhamento(150e3, B, D, Concreto(25), Aco())
    assert get(checks, "Vc").resultado == pytest.approx(69254.03, rel=1e-5)
    assert get(checks, "calculada").resultado == pytest.approx(4.5855738e-4, rel=1e-5)
    assert get(checks, "adotada").resultado == pytest.approx(4.5855738e-4, rel=1e-5)


def test_biela_esmagada():
    checks = dimensionar_cisalhamento(600e3, B, D, Concreto(25), Aco())
    biela = get(checks, "biela")
    assert biela.ok is False and "biela" in biela.mensagem.lower()
    assert biela.resultado == pytest.approx(390535.7, rel=1e-5)
    assert not any("calculada" in c.nome for c in checks)


def test_dimensoes_invalidas():
    with pytest.raises(ValueError):
        dimensionar_cisalhamento(100e3, 0, D, Concreto(25), Aco())

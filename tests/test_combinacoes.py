import pytest
from estrutcalc.design.check import Check
from estrutcalc.design.combinacoes import combinar_ultima, combinar_ELS_quase_permanente


def test_combinacao_ultima():
    assert combinar_ultima(10, 5) == pytest.approx(1.4 * 10 + 1.4 * 5)


def test_combinacao_els_quase_permanente():
    assert combinar_ELS_quase_permanente(10, 5, 0.3) == pytest.approx(11.5)


def test_check_padrao():
    c = Check("x", "a+b", {"a": 1.0}, 2.0, "cm²", "NBR 6118:2023 17.3")
    assert c.ok is None and c.mensagem == ""

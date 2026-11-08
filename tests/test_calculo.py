import pytest
from estrutcalc.core.calculo import calcular_projeto, projeto_padrao


def test_projeto_padrao_biapoiada():
    r = calcular_projeto(projeto_padrao())
    # qd = 1,4*10 + 1,4*5 = 21 kN/m ; L = 5 m -> M = 65,625 kN·m
    assert r.md_pos == pytest.approx(21e3 * 25 / 8, rel=1e-6)
    assert r.vd == pytest.approx(21e3 * 5 / 2, rel=1e-6)
    assert r.md_neg == pytest.approx(0.0, abs=1e-6)
    assert any("positivo" in g for g in r.checks_por_grupo)
    assert not any("negativo" in g for g in r.checks_por_grupo)
    assert any("Cisalhamento" in g for g in r.checks_por_grupo)


def test_sem_carga():
    p = projeto_padrao()
    p.cargas_g = p.cargas_q = 0.0
    r = calcular_projeto(p)
    assert r.md_pos == 0 and r.vd == 0


def test_vao_zero_levanta_erro_legivel():
    p = projeto_padrao()
    p.viga.comprimento = 0
    with pytest.raises(ValueError):
        calcular_projeto(p)


def test_continua_tem_momento_negativo():
    from estrutcalc.core.calculo import viga_de_vaos
    p = projeto_padrao()
    p.viga = viga_de_vaos([4.0, 4.0], 0.0, "articulado")
    r = calcular_projeto(p)
    assert r.md_neg == pytest.approx(21e3 * 16 / 8, rel=1e-4)
    assert any("negativo" in g for g in r.checks_por_grupo)


def test_balanco_gera_momento_negativo_no_apoio():
    from estrutcalc.core.calculo import viga_de_vaos
    p = projeto_padrao()
    p.viga = viga_de_vaos([4.0], 2.0, "articulado")
    r = calcular_projeto(p)
    assert r.md_neg == pytest.approx(21e3 * 4 / 2, rel=1e-4)  # q·a²/2 no apoio


def test_engaste_inicial_com_um_vao():
    from estrutcalc.core.calculo import viga_de_vaos
    p = projeto_padrao()
    p.viga = viga_de_vaos([4.0], 0.0, "engaste")
    r = calcular_projeto(p)
    assert r.md_neg == pytest.approx(21e3 * 16 / 8, rel=1e-4)  # engaste-apoio: q·L²/8 no engaste

import math

import pytest
from estrutcalc.core.calculo_pilar import calcular_pilar
from estrutcalc.core.pilar import Pilar
from estrutcalc.design.pilar import m1d_min


def pilar(**kw):
    base = dict(nome="P", b=0.30, h=0.30, le_h=3.0, le_b=3.0, nk=1000e3, ma_h=0.0, mb_h=0.0, ma_b=0.0, mb_b=0.0,
                fck_MPa=25.0, classe="II")
    base.update(kw)
    return Pilar(**base)


def achar(r, trecho):
    return next(c for cs in r.checks_por_grupo.values() for c in cs if trecho in c.nome)


def grupos_com(r, trecho):
    return [g for g in r.checks_por_grupo if trecho in g]


def test_pilar_curto_so_com_momento_minimo():
    r = calcular_pilar(pilar())
    nd = 1.4 * 1000e3
    assert r.nd == pytest.approx(nd)
    assert r.md_tot["h"] == pytest.approx(m1d_min(nd, 0.30))   # λ = 34,6 ≤ 35: sem 2ª ordem
    assert r.interacao <= 1.0
    adotada = achar(r, "Armadura adotada")
    as_min = max(0.15 * nd / (500e6 / 1.15), 0.004 * 0.09)
    assert adotada.resultado >= as_min - 1e-12
    assert adotada.ok is True


def test_pilar_esbelto_tem_momento_de_segunda_ordem():
    r = calcular_pilar(pilar(le_h=6.0, le_b=6.0, ma_h=20e3, mb_h=10e3))
    assert r.lambdas["h"] == pytest.approx(6.0 * math.sqrt(12) / 0.30)
    assert r.md_tot["h"] > 1.4 * 20e3
    assert r.interacao <= 1.0


def test_flexao_obliqua_exige_mais_armadura_que_uma_direcao():
    so_h = calcular_pilar(pilar(ma_h=40e3, mb_h=20e3))
    ambas = calcular_pilar(pilar(ma_h=40e3, mb_h=20e3, ma_b=40e3, mb_b=20e3))
    assert achar(ambas, "Armadura adotada").resultado >= achar(so_h, "Armadura adotada").resultado


def test_dimensao_entre_14_e_19_reprova_mas_calcula():
    r = calcular_pilar(pilar(b=0.17, h=0.40))
    c = achar(r, "Dimensão mínima")
    assert c.ok is False and "19 cm" in c.mensagem
    assert r.md_tot


def test_lambda_acima_de_90_reprova_sem_armadura():
    r = calcular_pilar(pilar(le_h=12.0, le_b=3.0))
    c = achar(r, "Esbeltez direção h")
    assert c.ok is False and "90" in c.mensagem
    assert not grupos_com(r, "Armadura")


def test_secao_insuficiente():
    r = calcular_pilar(pilar(b=0.25, h=0.25, nk=6000e3))
    assert any(c.ok is False and "insuficiente" in c.mensagem for cs in r.checks_por_grupo.values() for c in cs)


@pytest.mark.parametrize("kw", [dict(nk=0), dict(nk=-5e3), dict(fck_MPa=60), dict(b=0.12), dict(le_h=0), dict(h=-1)])
def test_entradas_invalidas(kw):
    with pytest.raises(ValueError):
        calcular_pilar(pilar(**kw))


def test_estribos_sugeridos():
    r = calcular_pilar(pilar())
    e = achar(r, "Estribos")
    assert e.resultado >= 5.0                    # φt ≥ 5 mm
    assert e.ok is True

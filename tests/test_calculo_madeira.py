import math

import pytest
from estrutcalc.core.barra_madeira import BarraMadeira
from estrutcalc.core.calculo_madeira import calcular_barra_madeira
from estrutcalc.design.madeira_nbr7190 import ED_1997, ED_2022, SecaoRet, flecha, resistencias_de_calculo
from estrutcalc.materials.madeira import CLASSES

MPA = 1e6
C30 = CLASSES["C30 (dicotiledônea)"]


def barra(**kw):
    base = dict(nome="M", b=0.10, h=0.20, classe_nome="C30 (dicotiledônea)", fc0k_MPa=30.0, ft0k_MPa=30.0,
                fv0k_MPa=5.0, ec0m_MPa=14500.0, carregamento="longa duração", umidade="1", nd=0.0, mx=0.0, my=0.0,
                vd=0.0, l0x=1.0, l0y=1.0, vao=0.0, q_servico=0.0)
    base.update(kw)
    return BarraMadeira(**base)


def achar(r, trecho):
    return next(c for cs in r.checks_por_grupo.values() for c in cs if trecho in c.nome)


def test_viga_flexao_e_cisalhamento():
    r = calcular_barra_madeira(barra(mx=5e3, vd=10e3))
    assert r.kmod == pytest.approx(0.70)
    assert r.utilizacao["Flexão"] == pytest.approx(0.5)
    assert r.utilizacao["Cisalhamento"] == pytest.approx(0.75 * MPA / (0.7 * 5 * MPA / 1.8))
    assert r.ok


def test_tracao_e_flexo_tracao():
    r = calcular_barra_madeira(barra(nd=-100e3))
    assert r.utilizacao["Tração"] == pytest.approx(5 * MPA / (0.7 * 30 * MPA / 1.8))
    r2 = calcular_barra_madeira(barra(nd=-50e3, mx=3e3))
    assert "Flexo-tração" in r2.utilizacao and "Tração" not in r2.utilizacao


def test_compressao_curta_e_medianamente_esbelta():
    curta = calcular_barra_madeira(barra(nd=120e3))
    assert curta.utilizacao["Compressão"] == pytest.approx(6 * MPA / (15 * MPA))
    med = calcular_barra_madeira(barra(nd=50e3, l0x=2.0, l0y=2.0))
    assert med.utilizacao["Compressão"] > 50e3 / 0.02 / (15 * MPA)     # excentricidade acidental aumenta a razão


def test_esbelta_fora_do_escopo_reprova_com_mensagem():
    r = calcular_barra_madeira(barra(nd=10e3, l0x=3.5, l0y=3.5))
    c = achar(r, "compressão")
    assert c.ok is False and "7190-1:2022" in c.mensagem
    assert not r.ok


def test_flecha():
    r = calcular_barra_madeira(barra(vao=4.0, q_servico=2e3))
    p = resistencias_de_calculo(C30, 0.70)
    esperado = flecha(2e3, 4.0, p["ec0ef"], SecaoRet(0.10, 0.20).Ix)["delta"]
    assert achar(r, "Flecha").resultado == pytest.approx(esperado)


def test_esforcos_nulos_e_etiquetas_de_edicao():
    r = calcular_barra_madeira(barra())
    assert all(v == 0 for v in r.utilizacao.values()) and r.ok
    r2 = calcular_barra_madeira(barra(mx=5e3, vd=10e3))
    assert ED_2022 in achar(r2, "flexão").item_norma
    assert ED_1997 in achar(r2, "cisalhamento").item_norma


def test_sobrecarregada():
    r = calcular_barra_madeira(barra(mx=20e3))
    assert not r.ok and r.utilizacao["Flexão"] > 1


@pytest.mark.parametrize("kw", [dict(b=0), dict(fc0k_MPa=0), dict(l0x=0), dict(carregamento="eterna")])
def test_entradas_invalidas(kw):
    with pytest.raises(ValueError):
        calcular_barra_madeira(barra(**kw))

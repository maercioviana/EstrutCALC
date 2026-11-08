import math

import pytest
from estrutcalc.core.barra_aco import BarraAco
from estrutcalc.core.calculo_aco import calcular_barra_aco
from estrutcalc.design.aco_nbr8800 import E_ACO, interacao, momento_x, resistencia_compressao
from estrutcalc.design.perfil_i import PerfilI
from estrutcalc.materials.aco_estrutural import A36

MM = 1e-3


def barra(**kw):
    base = dict(nome="B", d=0.400, bf=0.200, tf=0.0125, tw=0.008, laminado=False, aco_nome=A36.nome,
                fy_MPa=250.0, fu_MPa=400.0, nsd=0.0, mx_sd=0.0, my_sd=0.0, vsd=0.0, klx=3.0, kly=3.0, klz=3.0,
                lb=2.0, cb=1.0, area_furos=0.0, vao=0.0, q_servico=0.0)
    base.update(kw)
    return BarraAco(**base)


def perfil_de(b):
    return PerfilI(b.d, b.bf, b.tf, b.tw)


def achar(r, trecho):
    return next(c for cs in r.checks_por_grupo.values() for c in cs if trecho in c.nome)


def test_viga_so_com_momento_e_cortante():
    b = barra(mx_sd=100e3, vsd=80e3)
    r = calcular_barra_aco(b)
    mrd = momento_x(perfil_de(b), A36, False, 2.0, 1.0)["M_rd"]
    assert achar(r, "Momento resistente Mx").resultado == pytest.approx(mrd)
    assert r.utilizacao["Flexão Mx"] == pytest.approx(100e3 / mrd)
    assert r.utilizacao["Cortante"] < 1 and r.ok


def test_compressao_simples():
    b = barra(nsd=500e3)
    r = calcular_barra_aco(b)
    nrd = resistencia_compressao(perfil_de(b), A36, False, 3.0, 3.0, 3.0)["N_rd"]
    assert r.utilizacao["Compressão"] == pytest.approx(500e3 / nrd)
    assert "Tração" not in r.utilizacao


def test_tracao_simples():
    r = calcular_barra_aco(barra(nsd=-300e3))
    assert "Tração" in r.utilizacao and "Compressão" not in r.utilizacao
    assert r.utilizacao["Tração"] == pytest.approx(300e3 / (perfil_de(barra()).area * 250e6 / 1.10))


def test_interacao_flexo_compressao():
    b = barra(nsd=300e3, mx_sd=50e3)
    r = calcular_barra_aco(b)
    p = perfil_de(b)
    nrd = resistencia_compressao(p, A36, False, 3.0, 3.0, 3.0)["N_rd"]
    mxrd = momento_x(p, A36, False, 2.0, 1.0)["M_rd"]
    assert r.utilizacao["Interação N+M"] == pytest.approx(interacao(300e3, nrd, 50e3, mxrd, 0, 1.0))


def test_esforcos_nulos():
    r = calcular_barra_aco(barra())
    assert all(v == 0 for v in r.utilizacao.values())
    assert r.ok


def test_alma_esbelta_na_flexao_reprova_sem_derrubar():
    r = calcular_barra_aco(barra(d=1.0, tw=0.004, mx_sd=100e3))
    c = achar(r, "Flexão")
    assert c.ok is False and "alma esbelta" in c.mensagem
    assert not r.ok


def test_sobrecarregada_nao_ok():
    r = calcular_barra_aco(barra(nsd=5000e3))
    assert not r.ok and r.utilizacao["Compressão"] > 1


def test_flecha_biapoiada():
    b = barra(vao=6.0, q_servico=10e3)
    r = calcular_barra_aco(b)
    esperado = 5 * 10e3 * 6**4 / (384 * E_ACO * perfil_de(b).Ix)
    c = achar(r, "Flecha")
    assert c.resultado == pytest.approx(esperado) and c.ok is (esperado <= 6 / 350)


def test_esbeltez_acima_de_200_reprova_compressao():
    r = calcular_barra_aco(barra(nsd=10e3, klx=40.0, kly=40.0, klz=40.0))
    assert achar(r, "Esbeltez").ok is False


@pytest.mark.parametrize("kw", [dict(d=0), dict(tw=0.3), dict(fy_MPa=0), dict(klx=0), dict(lb=0)])
def test_entradas_invalidas(kw):
    with pytest.raises(ValueError):
        calcular_barra_aco(barra(**kw))

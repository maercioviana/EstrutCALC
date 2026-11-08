import pytest
from estrutcalc.core.calculo_alvenaria import calcular_parede
from estrutcalc.core.parede_alvenaria import ParedeAlvenaria
from estrutcalc.design.alvenaria_nbr16868 import ED_CONF, ED_MEM, compressao_simples, flexo_compressao_armada

MPA = 1e6


def parede(**kw):
    base = dict(nome="PA", L=2.0, t=0.14, h=2.6, topo="travado", armada=False, d=1.8, fbk_MPa=8.0, fpk_MPa=0.0,
                material="bloco", argamassamento="total", fyk_MPa=500.0, nd=300e3, md=0.0, vd=0.0, n_perm=0.0,
                fvk0_MPa=0.15, fvk_limite_MPa=1.4)
    base.update(kw)
    return ParedeAlvenaria(**base)


def achar(r, trecho):
    return next(c for cs in r.checks_por_grupo.values() for c in cs if trecho in c.nome)


def test_resistencias_a_partir_do_fbk():
    r = calcular_parede(parede())
    assert r.fpk == pytest.approx(6.0 * MPA) and r.fk == pytest.approx(4.2 * MPA) and r.fd == pytest.approx(2.1 * MPA)


def test_fpk_informado_prevalece_sobre_fbk():
    r = calcular_parede(parede(fpk_MPa=5.0, fbk_MPa=99.0))
    assert r.fpk == pytest.approx(5.0 * MPA)


def test_compressao_simples():
    r = calcular_parede(parede())
    ref = compressao_simples(300e3, 2.0, 0.14, 2.6, "travado", 2.1 * MPA)
    assert r.utilizacao["Compressão simples"] == pytest.approx(ref["util"]) and r.ok


def test_esbeltez_acima_do_limite_reprova():
    r = calcular_parede(parede(h=4.0, topo="livre"))
    c = achar(r, "Esbeltez")
    assert c.ok is False and "24" in c.mensagem and not r.ok


def test_nao_armada_com_tracao_pede_armadura():
    r = calcular_parede(parede(nd=100e3, md=200e3))
    c = achar(r, "Tensões")
    assert c.ok is False and "armadura" in c.mensagem.lower()


def test_nao_armada_sem_tracao():
    r = calcular_parede(parede(nd=300e3, md=10e3))
    assert achar(r, "Tensões").ok is True and "Flexo-compressão" in r.utilizacao


def test_armada_calcula_a_armadura_igual_a_funcao_pura():
    b = parede(armada=True, L=4.0, d=3.6, nd=200e3, md=400e3)
    r = calcular_parede(b)
    ref = flexo_compressao_armada(200e3, 400e3, 4.0, 0.14, 3.6, 2.1 * MPA, 500 * MPA / 1.15)
    c = achar(r, "Armadura calculada")
    assert c.resultado == pytest.approx(ref["as_nec"]) and c.ok is True
    assert ED_CONF in c.item_norma


def test_armada_insuficiente_reprova_sem_derrubar():
    r = calcular_parede(parede(armada=True, L=4.0, d=3.6, nd=200e3, md=5000e3))
    assert not r.ok and any("insuficiente" in c.mensagem for cs in r.checks_por_grupo.values() for c in cs)


def test_cisalhamento():
    r = calcular_parede(parede(vd=30e3, n_perm=0.5 * MPA * 2.0 * 0.14))
    assert r.utilizacao["Cisalhamento"] == pytest.approx(30e3 / (0.40 * MPA / 2 * 0.14 * 2.0))
    assert ED_MEM in achar(r, "isalhamento").item_norma


def test_esforcos_nulos():
    r = calcular_parede(parede(nd=0.0))
    assert all(v == 0 for v in r.utilizacao.values()) and r.ok


@pytest.mark.parametrize("kw", [dict(L=0), dict(t=0), dict(h=-1), dict(fbk_MPa=30.0), dict(armada=True, d=3.0),
                                dict(topo="solto")])
def test_entradas_invalidas(kw):
    with pytest.raises(ValueError):
        calcular_parede(parede(**kw))

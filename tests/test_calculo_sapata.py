import pytest
from estrutcalc.core.calculo_sapata import calcular_sapata
from estrutcalc.core.sapata import Sapata


def achar(r, trecho):
    return next(c for cs in r.checks_por_grupo.values() for c in cs if trecho in c.nome)


def test_referencia():
    r = calcular_sapata(Sapata())
    assert (r.A, r.B) == (pytest.approx(1.95), pytest.approx(1.95))
    assert r.h == pytest.approx(0.55) and r.rigida and r.ok
    # Nd = 1,4·800 kN; Rs = Nd(a−ap)/(8d) = 1120e3·1,65/(8·0,50); As = Rs/(500e6/1,15)
    assert achar(r, "Armadura x (bielas)").resultado == pytest.approx(1120e3 * 1.65 / 4 / (500e6 / 1.15))
    assert r.armadura_x["as_efetivo"] >= achar(r, "Armadura x (bielas)").resultado


def test_dimensoes_informadas_respeitadas():
    r = calcular_sapata(Sapata(A=2.2, B=2.0, h=0.60))
    assert (r.A, r.B, r.h) == (2.2, 2.0, 0.60)


def test_um_lado_informado_calcula_o_outro():
    r = calcular_sapata(Sapata(A=2.5))
    assert r.A == 2.5 and r.A * r.B >= 3.36


def test_h_insuficiente_vira_flexivel_e_pune():
    r = calcular_sapata(Sapata(A=1.95, B=1.95, h=0.35))
    assert not r.rigida and "Punção" in r.utilizacao
    assert any("flexão" in c.nome for c in r.checks_por_grupo["Armadura x"])


def test_ap_maior_que_sapata():
    with pytest.raises(ValueError, match="não cabe"):
        calcular_sapata(Sapata(A=0.3, B=1.0, ap=0.5))


def test_nk_zero():
    with pytest.raises(ValueError, match="compress"):
        calcular_sapata(Sapata(nk=0))


def test_momento_aumenta_a_sapata():
    r0 = calcular_sapata(Sapata())
    r1 = calcular_sapata(Sapata(mky=150e3))
    assert r1.A > r0.A or r1.B > r0.B
    assert r1.tensoes["sigma_max"] <= 1.3 * 0.25e6 + 1


def test_contato_parcial_informado_reprova():
    r = calcular_sapata(Sapata(A=1.5, B=1.5, mky=300e3))
    assert not r.ok


def test_solo_ruim_nao_trava():
    r = calcular_sapata(Sapata(nk=1500e3, sigma_adm_MPa=0.1))
    assert r.n_base / (r.A * r.B) <= 0.1e6 + 1

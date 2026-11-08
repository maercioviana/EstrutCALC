import pytest
from estrutcalc.core.calculo_laje import calcular_laje
from estrutcalc.core.laje import Laje
from estrutcalc.design.armadura import sugerir_barras
from tests.test_laje_fd import navier

TODAS_APOIADAS = {"x0": "apoiada", "x1": "apoiada", "y0": "apoiada", "y1": "apoiada"}


def laje(**kw):
    base = dict(nome="L", lx=4.0, ly=4.0, h=0.12, bordas=dict(TODAS_APOIADAS), g_adicional=3000.0, q=2000.0,
                peso_proprio=False, fck_MPa=25.0, classe="II")
    base.update(kw)
    return Laje(**base)


def checks(r, trecho):
    return next(c for g, cs in r.checks_por_grupo.items() if trecho in g for c in cs)


def test_apoiada_quadrada_momento_positivo_contra_navier():
    r = calcular_laje(laje())
    qd = 1.4 * 5000.0
    _, mx, _ = navier(4.0, 4.0, 0.2, 2.0, 2.0)
    assert r.md_x_pos == pytest.approx(mx * qd, rel=0.015)
    assert r.md_y_pos == pytest.approx(r.md_x_pos, rel=1e-6)
    assert r.md_neg == {}
    assert not any("negativa" in g for g in r.checks_por_grupo)


def test_peso_proprio_soma_25kn_m3():
    r = calcular_laje(laje(peso_proprio=True, g_adicional=0.0, q=0.0))
    assert r.g_total == pytest.approx(25e3 * 0.12)


def test_bordas_engastadas_geram_grupos_negativos():
    r = calcular_laje(laje(bordas=dict(TODAS_APOIADAS, x0="engastada", y1="engastada")))
    assert set(r.md_neg) == {"x0", "y1"}
    assert sum("negativa" in g for g in r.checks_por_grupo) == 2
    assert all(v > 0 for v in r.md_neg.values())


def test_espessura_abaixo_de_8cm_reprova_mas_calcula():
    r = calcular_laje(laje(h=0.07))
    c = checks(r, "Espessura")
    assert c.ok is False and "8 cm" in c.mensagem
    assert r.md_x_pos > 0


def test_secao_insuficiente_nao_derruba_o_calculo():
    r = calcular_laje(laje(h=0.08, q=60000.0))
    assert any(c.ok is False and "insuficiente" in c.mensagem
               for cs in r.checks_por_grupo.values() for c in cs)


def test_laje_esbelta_armadura_principal_na_direcao_curta():
    r = calcular_laje(laje(lx=2.0, ly=10.0))
    qd = 1.4 * 5000.0
    assert r.md_x_pos == pytest.approx(qd * 2.0**2 / 8, rel=0.02)  # comportamento de faixa (1 direção)
    assert r.md_x_pos > 3 * r.md_y_pos


@pytest.mark.parametrize("kw", [dict(lx=0), dict(ly=-1), dict(h=0)])
def test_dimensoes_invalidas(kw):
    with pytest.raises(ValueError):
        calcular_laje(laje(**kw))


def test_flecha_informativa_presente():
    r = calcular_laje(laje())
    assert r.flecha_max > 0
    assert any("Flecha" in g for g in r.checks_por_grupo)


@pytest.mark.parametrize("as_cm2,esperado", [(3.5, (6.3, 8.5)), (10.0, (12.5, 12.0)), (1.0, (6.3, 20.0))])
def test_sugerir_barras(as_cm2, esperado):
    assert sugerir_barras(as_cm2 * 1e-4, 0.12) == esperado

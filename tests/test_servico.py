import math

import pytest
from estrutcalc.design import servico as sv


def test_estadio2_equilibrio_e_limites():
    b, d, as_, ecs = 0.20, 0.45, 8e-4, 28e9
    x, i2 = sv.estadio2(b, d, as_, ecs)
    ae = 210e9 / ecs
    assert b * x * x / 2 == pytest.approx(ae * as_ * (d - x), rel=1e-9)          # momento estático nulo na linha neutra
    assert i2 == pytest.approx(b * x**3 / 3 + ae * as_ * (d - x) ** 2)
    assert 0 < x < d and i2 < b * 0.5**3 / 12


def test_tensao_no_aco_equilibrio():
    b, d, as_, ecs = 0.20, 0.45, 8e-4, 28e9
    x, i2 = sv.estadio2(b, d, as_, ecs)
    M = 60e3
    ss = sv.tensao_aco(M, d, x, i2, ecs)
    z = d - x / 3                                           # braço de alavanca no estádio II (triangular)
    assert ss == pytest.approx(M / (as_ * z), rel=1e-6)


def test_abertura_de_fissura_formulas():
    r = sv.abertura_fissura(200e6, 0.016, 0.02, 2.56e6)
    f = 0.016 / (12.5 * 2.25) * 200e6 / 210e9
    assert r["w1"] == pytest.approx(f * 3 * 200e6 / 2.56e6) and r["w2"] == pytest.approx(f * (4 / 0.02 + 45))
    assert r["wk"] == min(r["w1"], r["w2"])
    assert sv.abertura_fissura(100e6, 0.016, 0.02, 2.56e6)["wk"] < r["wk"]       # menos tensão, menos fissura


def test_rho_ri():
    assert sv.rho_ri(2e-4, 0.10, 0.03, 0.016, 0.5, 0.1) == pytest.approx(2e-4 / (min(0.10, 0.24) * (0.03 + 0.008 + 0.12)))
    assert sv.rho_ri(2e-4, 0.50, 0.03, 0.016, 0.5, 0.1) == pytest.approx(2e-4 / (0.24 * 0.158))


def test_branson():
    mr, ic = sv.momento_fissuracao(0.2, 0.5, 2.56e6)
    assert mr == pytest.approx(1.5 * 2.56e6 * (0.2 * 0.5**3 / 12) / 0.25) and ic == pytest.approx(0.2 * 0.5**3 / 12)
    assert sv.rigidez_equivalente(0.5 * mr, mr, ic, ic / 4) == ic                 # não fissurada: Ic
    ie = sv.rigidez_equivalente(2 * mr, mr, ic, ic / 4)
    assert ie == pytest.approx(0.125 * ic + 0.875 * ic / 4) and ic / 4 < ie < ic
    assert sv.rigidez_equivalente(1e9 * mr, mr, ic, ic / 4) == pytest.approx(ic / 4, rel=1e-6)


def test_flecha_diferida():
    r = sv.flecha_fissurada(0.002, 1.0, 0.5)
    assert r["imediata"] == pytest.approx(0.004) and r["alfa_f"] == pytest.approx(1.32) and r["total"] == pytest.approx(0.004 * 2.32)
    assert sv.flecha_fissurada(0.002, 1.0, 0.5, 0.01)["alfa_f"] == pytest.approx(1.32 / 1.5)


def test_parametros_invalidos():
    with pytest.raises(ValueError):
        sv.estadio2(0, 0.4, 1e-3, 28e9)


def _grupo_els(r):
    return next(cs for g, cs in r.checks_por_grupo.items() if g.startswith("Fissuração e flecha"))


def test_viga_padrao_traz_els_coerente():
    from estrutcalc.core.calculo import calcular_projeto, projeto_padrao
    p = projeto_padrao()
    r = calcular_projeto(p)
    cs = _grupo_els(r)
    nomes = [c.nome for c in cs]
    assert any("Abertura de fissuras" in n for n in nomes) and any("Flecha total" in n for n in nomes)
    ss = next(c for c in cs if "Tensão no aço" in c.nome).resultado
    assert 50 < ss < 435                                          # MPa, plausível
    fl_el = next(c for g, x in r.checks_por_grupo.items() if g.startswith("Flecha elástica") for c in x).resultado
    fl_fis = next(c for c in cs if "Flecha total" in c.nome).resultado
    assert fl_fis > fl_el                                         # fissurada e diferida é maior que a elástica bruta


def test_viga_esbelta_reprova_a_flecha_total():
    from dataclasses import replace
    from estrutcalc.core.calculo import calcular_projeto, projeto_padrao
    p = projeto_padrao()
    p = replace(p, cargas_g=12e3, cargas_q=6e3, secao={**p.secao, "h": 0.40, "d": 0.355})
    cs = _grupo_els(calcular_projeto(p))
    assert next(c for c in cs if "Flecha total" in c.nome).ok is False


def test_viga_wk_limite_depende_da_classe():
    from estrutcalc.core.calculo import calcular_projeto, projeto_padrao
    p = projeto_padrao()
    r = calcular_projeto(p)
    assert "limite 0.3 mm" in next(c.nome for c in _grupo_els(r) if "Abertura" in c.nome)


def test_laje_traz_els():
    from estrutcalc.core.calculo_laje import calcular_laje
    from estrutcalc.core.laje import Laje
    r = calcular_laje(Laje())
    cs = _grupo_els(r)
    assert sum("Abertura de fissuras" in c.nome for c in cs) == 2 and any("Flecha total" in c.nome for c in cs)
    fl_el = next(c for g, x in r.checks_por_grupo.items() if g.startswith("Flecha elástica") for c in x).resultado
    assert next(c for c in cs if "Flecha total" in c.nome).resultado > fl_el


def test_reservatorio_traz_wk_da_parede():
    from estrutcalc.core.reservatorio import Reservatorio, calcular_reservatorio
    r = calcular_reservatorio(Reservatorio())
    c = next(c for g, x in r.checks_por_grupo.items() if "fissuração" in g for c in x)
    assert c.ok and c.resultado * 1000 <= 0.2
    r2 = calcular_reservatorio(Reservatorio(wk_lim_mm=0.02))
    assert not r2.ok

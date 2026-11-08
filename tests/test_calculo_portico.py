import time

import numpy as np
import pytest
from estrutcalc.analysis.portico2d import resolver_portico
from estrutcalc.core.calculo_portico import COMBINACOES_ELU, calcular_portico
from estrutcalc.core.portico import Portico, montar_modelo


def portico(**kw):
    base = dict(nome="P", vaos=[5.0, 4.0], n_pavimentos=3, pe_direito=3.0, b_viga=0.20, h_viga=0.50, b_pilar=0.25,
                h_pilar=0.40, g_viga=12e3, q_viga=5e3, vento=8e3, base="engastada", fck_MPa=25.0, classe="II",
                peso_proprio=True)
    base.update(kw)
    return Portico(**base)


def test_modelo_regular_contagens():
    m = montar_modelo(portico())
    caso = m.casos["g"]
    assert len(caso.nos) == 3 * 4
    assert len(caso.barras) == 9 + 6
    assert m.tipos.count("pilar") == 9 and m.tipos.count("viga") == 6
    assert len(caso.apoios) == 3
    assert m.nomes[0].startswith("P1") and any(n.startswith("V1") for n in m.nomes)


def test_equilibrio_vertical_do_caso_g():
    p = portico()
    m = montar_modelo(p)
    r = resolver_portico(m.casos["g"])
    pp_v, pp_p = 25e3 * 0.20 * 0.50, 25e3 * 0.25 * 0.40
    total = (12e3 + pp_v) * 9.0 * 3 + pp_p * 3.0 * 3 * 3
    assert sum(v[1] for v in r.reacoes.values()) == pytest.approx(total, rel=1e-9)


def test_vento_so_gera_forca_horizontal():
    m = montar_modelo(portico())
    r = resolver_portico(m.casos["w"])
    assert sum(v[0] for v in r.reacoes.values()) == pytest.approx(-3 * 8e3, rel=1e-9)
    assert sum(v[1] for v in r.reacoes.values()) == pytest.approx(0, abs=1e-6)


def test_calculo_completo_do_exemplo_e_tempo():
    t0 = time.time()
    r = calcular_portico(portico())
    assert time.time() - t0 < 20
    assert len(r.resumo_vigas) == 6 and len(r.resumo_pilares) == 9
    assert any("Viga" in g for g in r.checks_por_grupo) and any("Pilar" in g for g in r.checks_por_grupo)
    assert all(v["as_pos"] >= 0 for v in r.resumo_vigas)
    assert r.deslocamento_lateral > 0


def test_vento_aumenta_momento_nas_bases_dos_pilares():
    sem = calcular_portico(portico(vento=0.0))
    com = calcular_portico(portico(vento=20e3))
    assert com.envoltoria_M_max_pilares > sem.envoltoria_M_max_pilares


def test_sem_cargas_tudo_zero_e_armadura_minima():
    r = calcular_portico(portico(g_viga=0.0, q_viga=0.0, vento=0.0, peso_proprio=False, n_pavimentos=1, vaos=[4.0]))
    assert r.envoltoria_M_max_vigas == pytest.approx(0, abs=1e-6)
    assert all(v["md_pos"] == pytest.approx(0, abs=1e-6) for v in r.resumo_vigas)


def test_um_vao_um_pavimento():
    r = calcular_portico(portico(vaos=[4.0], n_pavimentos=1))
    assert len(r.resumo_vigas) == 1 and len(r.resumo_pilares) == 2


def test_pilar_tracionado_e_avisado_sem_derrubar():
    r = calcular_portico(portico(vaos=[3.0], n_pavimentos=1, g_viga=0.0, q_viga=0.0, peso_proprio=False,
                                 vento=300e3, base="articulada"))
    assert any("tração" in a for a in r.avisos)


def test_combinacoes_elu_cobrem_vento_nos_dois_sentidos():
    nomes = [c[0] for c in COMBINACOES_ELU]
    assert any("+w" in n for n in nomes) and any("−w" in n for n in nomes)


def test_entradas_invalidas():
    with pytest.raises(ValueError):
        calcular_portico(portico(vaos=[]))
    with pytest.raises(ValueError):
        calcular_portico(portico(n_pavimentos=0))
    with pytest.raises(ValueError):
        calcular_portico(portico(vaos=[4.0, -1.0]))

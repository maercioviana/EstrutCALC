import numpy as np
import pytest
from estrutcalc.analysis.portico2d import resolver_portico
from estrutcalc.core.calculo_portico import GZ_FIXO, GZ_MAX, calcular_gamma_z, calcular_portico
from estrutcalc.core.portico import Portico, montar_modelo


def test_sem_vento_nao_ha_gamma_z():
    p = Portico(vento=0.0)
    assert calcular_gamma_z(p, montar_modelo(p)) is None and calcular_portico(p).gamma_z is None


def test_gamma_z_maior_que_um_e_cresce_com_a_esbeltez():
    a = calcular_portico(Portico(n_pavimentos=3)).gamma_z["gamma_z"]
    b = calcular_portico(Portico(n_pavimentos=12, h_pilar=0.25, vento=15e3)).gamma_z["gamma_z"]
    assert 1.0 < a < b


def test_gamma_z_formula():
    r = calcular_portico(Portico(n_pavimentos=12, h_pilar=0.25, vento=15e3))
    g = r.gamma_z
    assert g["gamma_z"] == pytest.approx(1 / (1 - g["dm"] / g["m1"]))
    assert g["m1"] == pytest.approx(1.4 * 15e3 * sum(f * 3.0 for f in range(1, 13)))      # Σ F·altura dos pavimentos
    assert len(g["deslocamentos"]) == 13 and g["deslocamentos"][0] == pytest.approx(0.0, abs=1e-12)


def test_independe_da_intensidade_do_vento():
    a = calcular_portico(Portico(n_pavimentos=8, vento=8e3)).gamma_z["gamma_z"]
    b = calcular_portico(Portico(n_pavimentos=8, vento=24e3)).gamma_z["gamma_z"]
    assert a == pytest.approx(b, rel=1e-6)                              # análise linear: ΔM e M1 crescem juntos


def test_nos_fixos_nao_majora_e_nos_moveis_majora():
    p_fixo = Portico(n_pavimentos=3)
    r = calcular_portico(p_fixo)
    assert r.gamma_z["gamma_z"] <= GZ_FIXO
    base = r.por_caso["w"]
    nome = "1,0g+1,4w (+w)"
    esperado = r.por_caso["g"].u + 1.4 * base.u
    assert np.allclose(r.combos[nome].u, esperado)
    p_mov = Portico(n_pavimentos=12, h_pilar=0.25, vento=15e3)
    r2 = calcular_portico(p_mov)
    g2 = r2.gamma_z["gamma_z"]
    assert GZ_FIXO < g2 <= GZ_MAX
    esperado2 = r2.por_caso["g"].u + 1.4 * 0.95 * g2 * r2.por_caso["w"].u
    assert np.allclose(r2.combos[nome].u, esperado2)


def test_grupo_gamma_z_nos_resultados():
    r = calcular_portico(Portico(n_pavimentos=12, h_pilar=0.25, vento=15e3))
    cs = r.checks_por_grupo["Efeitos globais de 2ª ordem (γz)"]
    assert cs[0].ok and "nós móveis" in cs[0].nome
    assert "Efeitos globais de 2ª ordem (γz)" in calcular_portico(Portico()).checks_por_grupo


def test_estrutura_muito_deslocavel_reprova_ou_levanta():
    try:
        r = calcular_portico(Portico(n_pavimentos=25, h_pilar=0.20, b_pilar=0.20, vento=20e3))
    except ValueError as e:
        assert "instável" in str(e)
        return
    assert r.gamma_z["gamma_z"] > GZ_MAX
    assert not r.checks_por_grupo["Efeitos globais de 2ª ordem (γz)"][0].ok and any("γz" in a for a in r.avisos)


# ---- pórtico com variação por pavimento ----
def test_pavimentos_diferentes_geometria_e_secoes():
    from estrutcalc.core.portico import cotas_pavimentos
    p = Portico(n_pavimentos=3, pes_direitos=[4.0, 3.0, 3.0], h_vigas=[0.60, 0.50, 0.40], h_pilares=[0.50, 0.40, 0.30],
                g_vigas=[15e3, 12e3, 10e3], q_vigas=[5e3, 5e3, 3e3], ventos=[8e3, 10e3, 12e3])
    assert cotas_pavimentos(p) == pytest.approx([0.0, 4.0, 7.0, 10.0])
    m = montar_modelo(p)
    ys = sorted({n.y for n in m.casos["g"].nos})
    assert ys == pytest.approx([0.0, 4.0, 7.0, 10.0])
    secoes = dict(zip(m.nomes, m.secoes))
    assert secoes["P1-1"] == (0.25, 0.50) and secoes["P1-3"] == (0.25, 0.30) and secoes["V1-1"] == (0.20, 0.60) and secoes["V3-1"] == (0.20, 0.40)
    cargas_g = {c.barra: c.qv for c in m.casos["g"].cargas_barras}
    iv1, iv3 = m.nomes.index("V1-1"), m.nomes.index("V3-1")
    assert cargas_g[iv1] == pytest.approx(15e3 + 25e3 * 0.20 * 0.60) and cargas_g[iv3] == pytest.approx(10e3 + 25e3 * 0.20 * 0.40)
    assert [c.fx for c in m.casos["w"].cargas_nos] == [8e3, 10e3, 12e3]


def test_calculo_com_pavimentos_diferentes_e_gamma_z():
    p = Portico(n_pavimentos=3, pes_direitos=[4.0, 3.0, 3.0], ventos=[8e3, 10e3, 12e3])
    r = calcular_portico(p)
    g = r.gamma_z
    assert g["m1"] == pytest.approx(1.4 * (8e3 * 4.0 + 10e3 * 7.0 + 12e3 * 10.0))
    assert g["gamma_z"] > 1.0 and len(r.resumo_vigas) == 6
    assert r.deslocamento_lateral > 0


def test_lista_com_tamanho_errado_levanta():
    with pytest.raises(ValueError, match="um por pavimento"):
        calcular_portico(Portico(n_pavimentos=3, pes_direitos=[3.0, 3.0]))
    with pytest.raises(ValueError):
        calcular_portico(Portico(n_pavimentos=2, h_vigas=[0.5, -0.1]))


def test_portico_uniforme_igual_ao_de_listas_iguais():
    a = calcular_portico(Portico(n_pavimentos=3))
    b = calcular_portico(Portico(n_pavimentos=3, pes_direitos=[3.0] * 3, h_vigas=[0.5] * 3, ventos=[8e3] * 3))
    assert a.gamma_z["gamma_z"] == pytest.approx(b.gamma_z["gamma_z"]) and a.envoltoria_M_max_vigas == pytest.approx(b.envoltoria_M_max_vigas)


def test_painel_le_e_escreve_listas(qtbot):
    from estrutcalc.ui.painel_portico import PainelPortico
    pan = PainelPortico()
    qtbot.addWidget(pan)
    p = Portico(n_pavimentos=2, pes_direitos=[3.5, 3.0], h_vigas=[0.6, 0.5], ventos=[9e3, 11e3])
    pan.escrever(p)
    lido = pan.ler()
    assert lido.pes_direitos == pytest.approx([3.5, 3.0]) and lido.h_vigas == pytest.approx([0.6, 0.5]) and lido.ventos == pytest.approx([9e3, 11e3])
    assert lido.g_vigas == []
    pan.campos_pav["ventos"].setText("9; x")
    with pytest.raises(ValueError, match="não é um número"):
        pan.ler()

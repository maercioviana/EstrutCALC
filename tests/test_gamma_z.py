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

import pytest

from estrutcalc.core import modelo_estrutural as me
from estrutcalc.core import pavimento as pv
from estrutcalc.core.edificio_calculo import calcular_edificio


def sala(m, i=0):
    """Quatro pilares, quatro vigas e uma laje de 4 × 3 m no pavimento i."""
    nomes = [me.adicionar_pilar(m, i, x, y, 0.2, 0.3).nome for x, y in ((0, 0), (4, 0), (4, 3), (0, 3))]
    planta = m.planta(i)
    for a, b in zip(nomes, nomes[1:] + nomes[:1]):
        pv.adicionar_viga(planta, a, b)
    pv.adicionar_laje(planta, 0, 0, 4, 3)
    return nomes


def test_modelo_novo_e_vazio():
    assert me.Modelo().vazio


def test_eixos_nomeados_e_intersecoes():
    m = me.Modelo()
    me.definir_eixos(m, [4.0, 3.0], [5.0])
    assert [(e.nome, e.pos) for e in m.eixos] == [("1", 0.0), ("2", 4.0), ("3", 7.0), ("A", 0.0), ("B", 5.0)]
    assert (7.0, 5.0) in me.intersecoes(m) and len(me.intersecoes(m)) == 6
    with pytest.raises(ValueError):
        me.definir_eixos(m, [-1.0], [])


def test_eixos_com_letras_nos_verticais():
    m = me.Modelo()
    me.definir_eixos(m, [4.0], [5.0], letras_em="x")
    assert [(e.nome, e.direcao) for e in m.eixos] == [("A", "x"), ("B", "x"), ("1", "y"), ("2", "y")]


def test_pilar_em_outro_pavimento_reaproveita_nome():
    m = me.Modelo()
    sala(m)
    me.copiar_pavimento(m, 0)
    m.pavimentos[1].pilares.clear()
    assert me.adicionar_pilar(m, 1, 4.02, 0.0, 0.2, 0.2).nome == "P2"
    assert me.adicionar_pilar(m, 1, 9.0, 9.0, 0.2, 0.2).nome == "P5"
    with pytest.raises(ValueError):
        me.adicionar_pilar(m, 0, 0, 0, 0.2, 0.2)


def test_copiar_pavimento_nao_compartilha_objetos():
    m = me.Modelo()
    sala(m)
    me.copiar_pavimento(m, 0)
    m.pavimentos[1].vigas[0].h = 0.7
    assert m.pavimentos[0].vigas[0].h == 0.5


def test_mover_pilar_vale_em_todos_e_desfaz_se_entortar_viga():
    m = me.Modelo()
    sala(m)
    me.copiar_pavimento(m, 0)
    with pytest.raises(ValueError):
        me.mover_pilar(m, 0, "P2", 5.0, 0.0)             # entorta a viga P2–P3
    assert m.pavimentos[1].pilares[1].x == 4.0
    for pav in m.pavimentos:
        pav.vigas[:] = [v for v in pav.vigas if "P2" not in (v.p1, v.p2)]
    me.mover_pilar(m, 0, "P2", 5.0, 0.0)
    assert [pav.pilares[1].x for pav in m.pavimentos] == [5.0, 5.0]


def test_verificacao_aponta_pilar_que_nao_desce_laje_solta_e_sobreposta():
    m = me.Modelo()
    sala(m)
    me.copiar_pavimento(m, 0)
    me.adicionar_pilar(m, 1, 8, 0, 0.2, 0.2)
    pv.adicionar_laje(m.planta(1), 1, 1, 3, 2)
    textos = " | ".join(a.texto for a in me.verificar(m) if a.grave)
    assert "P5 não desce" in textos and "sem viga na borda" in textos and "sobrepõem" in textos
    with pytest.raises(ValueError, match="Pavimento 2"):
        me.calcular(m)


def test_calculo_de_um_pavimento_igual_ao_pavimento_tipo_e_cargas_somam():
    m = me.Modelo()
    sala(m)
    um = me.calcular(m)
    assert um.base["P1"] == pytest.approx(calcular_edificio(_tipo(m, 1)).base["P1"])
    me.copiar_pavimento(m, 0)
    m.pavimentos[1].q = 0.5
    dois = me.calcular(m)
    assert dois.total_g == pytest.approx(2 * um.total_g)
    assert dois.total_q == pytest.approx(um.total_q * (1 + 0.5 / 2.0))
    assert sum(g for g, _ in dois.base.values()) == pytest.approx(dois.total_g, rel=0.02)
    assert len(dois.do_tipo("viga", 2)) == 4 and dois.edificio.n_pavimentos == 2


def _tipo(m, n):
    ed = m.planta(0)
    ed.n_pavimentos = n
    return ed


def test_ida_e_volta_em_dicionario():
    m = me.Modelo()
    sala(m)
    me.definir_eixos(m, [4.0], [3.0])
    m.parametros["fck_MPa"] = 30.0
    assert me.de_dict(me.para_dict(m)) == m
    d = me.para_dict(m)
    d["pavimentos"][0]["pilares"].pop()
    with pytest.raises(ValueError, match="pilar que não existe"):
        me.de_dict(d)

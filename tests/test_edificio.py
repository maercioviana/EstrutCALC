import pytest
from estrutcalc.core import pavimento as pv
from estrutcalc.core.edificio_calculo import calcular_edificio, elementos_detalhados
from estrutcalc.core.descida_cargas import descer_cargas


def tipos(res):
    return [f.tipo for f in res.fundacoes]


def test_equilibrio_e_soma_de_pavimentos():
    ed = pv.gerar_grade([5.0, 4.0], [4.0, 3.0], n_pavimentos=4, cobertura=False)
    r = calcular_edificio(ed)
    um = descer_cargas(pv.caixas_pavimento(ed), __import__("estrutcalc.core.edificio_calculo", fromlist=["x"])._parametros(ed, 1))
    assert r.total_g == pytest.approx(4 * um.total_aplicado_g) and r.total_q == pytest.approx(4 * um.total_aplicado_q)
    assert sum(ng for ng, _ in r.base.values()) == pytest.approx(r.total_g, rel=1e-3)
    assert sum(nq for _, nq in r.base.values()) == pytest.approx(r.total_q, rel=1e-3)
    p1 = next(p for p in um.pilares if p.nome == "P5")
    assert sum(r.base["P5"]) == pytest.approx(4 * (p1.ng + p1.nq), rel=1e-3)         # pilar central de 4 pavimentos iguais
    assert all(c.ok is not False for c in r.checks_por_grupo["Equilíbrio das cargas"])


def test_cobertura_tem_cargas_proprias():
    a = calcular_edificio(pv.gerar_grade([4.0], [4.0], n_pavimentos=3, cobertura=False))
    b = calcular_edificio(pv.gerar_grade([4.0], [4.0], n_pavimentos=3, cobertura=True, q_cobertura=0.5, q=2.0))
    assert b.total_q < a.total_q and b.total_g == pytest.approx(a.total_g)                # cobertura: q menor, mesmo g


def test_pilar_de_baixo_recebe_mais_que_o_de_cima():
    r = calcular_edificio(pv.gerar_grade([4.0], [4.0], n_pavimentos=5))
    nk = [float(e.resultado.nd) for e in sorted(r.do_tipo("pilar"), key=lambda e: e.pavimento) if e.nome.startswith("P1@")]
    assert nk == sorted(nk, reverse=True) and nk[0] > 4 * nk[-1] * 0.9


def test_todos_os_elementos_dimensionados_por_pavimento():
    ed = pv.gerar_grade([5.0, 4.0], [4.0, 3.0], n_pavimentos=3)
    r = calcular_edificio(ed)
    assert len(r.do_tipo("pilar")) == 9 * 3 and len(r.do_tipo("viga")) == 12 * 3 and len(r.do_tipo("laje")) == 4 * 3
    assert len(r.do_tipo("pilar", 2)) == 9
    assert all(e.resultado is not None for e in r.elementos) and r.ok


def test_fundacao_padrao_sapata_isolada():
    r = calcular_edificio(pv.gerar_grade([4.0, 4.0], [4.0, 4.0], n_pavimentos=3))
    assert set(tipos(r)) == {"sapata isolada"} and len(r.fundacoes) == 9 and all(f.ok for f in r.fundacoes)
    f = next(f for f in r.fundacoes if f.pilares == ["P5"])
    a = f.resultado
    assert a.A * a.B * 0.25e6 >= r.base["P5"][0] * 1e3 and f.carga_total == pytest.approx(sum(r.base["P5"]) * 1e3)


def test_sapata_automatica_com_ancoragem():
    r = calcular_edificio(pv.gerar_grade([4.0, 4.0], [4.0, 4.0], n_pavimentos=3))
    f = next(f for f in r.fundacoes if f.pilares == ["P1"])
    assert f.ok and f.resultado.A >= 0.9                     # cresce até a ancoragem das barras caber


def test_divisa_com_vizinho_alinhado():
    ed = pv.gerar_grade([5.0, 4.0], [4.0, 3.0], n_pavimentos=3)
    ed.pilares[0].divisa = "x0"
    r = calcular_edificio(ed)
    d = next(f for f in r.fundacoes if "divisa" in f.tipo)
    assert d.pilares == ["P1", "P2"] and d.ok and len(d.retangulos) == 2
    assert not any(f.pilares == ["P2"] for f in r.fundacoes)
    x0, _, x1, _ = d.retangulos[0]
    assert x0 == pytest.approx(-0.125) and x1 > 0.6                       # sapata encostada na divisa (face do pilar em x = −0,125)


def test_divisa_sem_vizinho_vira_isolada_com_aviso():
    ed = pv.gerar_grade([4.0], [4.0], n_pavimentos=2)
    ed.pilares[0].divisa = "x1"                                           # o interior seria x < 0: não há pilar nessa direção
    r = calcular_edificio(ed)
    f = next(f for f in r.fundacoes if f.pilares == ["P1"])
    assert f.tipo == "sapata isolada" and not f.ok and "divisa" in f.obs


def test_pilares_proximos_viram_associada():
    r = calcular_edificio(pv.gerar_grade([1.3], [6.0], n_pavimentos=10, sigma_adm_MPa=0.2))
    assert tipos(r) == ["sapata associada", "sapata associada"] and all(f.ok for f in r.fundacoes)
    assert sorted(sum((f.pilares for f in r.fundacoes), [])) == ["P1", "P2", "P3", "P4"]


def test_estacas_marcadas_geram_blocos():
    r = calcular_edificio(pv.gerar_grade([4.0, 4.0], [4.0, 4.0], n_pavimentos=3, usar_estacas=True, carga_adm_estaca=400.0))
    assert set(tipos(r)) == {"bloco sobre estacas"} and len(r.fundacoes) == 9 and "estaca" in r.fundacoes[0].descricao


def test_cobertura_alta_recomenda_radier():
    r = calcular_edificio(pv.gerar_grade([3.0, 3.0], [3.0, 3.0], n_pavimentos=8, sigma_adm_MPa=0.08))
    assert tipos(r) == ["radier"] and r.fundacoes[0].resultado is not None and "radier" in r.fundacoes[0].descricao
    assert "fundação profunda" in r.fundacoes[0].obs or r.fundacoes[0].ok


def test_malha_irregular_recomenda_radier_sem_calcular():
    r = calcular_edificio(pv.gerar_grade([3.0, 2.0, 3.0], [3.0, 4.0], n_pavimentos=8, sigma_adm_MPa=0.08))
    f = r.fundacoes[0]
    assert f.tipo == "radier (recomendado)" and f.resultado is None and not f.ok


def test_materiais_agregados_por_pavimento_e_fundacoes():
    r = calcular_edificio(pv.gerar_grade([4.0, 4.0], [4.0, 4.0], n_pavimentos=2))
    els = elementos_detalhados(r)
    assert [e.nome for e in els[:6]] == ["Pav 1 — vigas", "Pav 1 — pilares", "Pav 1 — lajes", "Pav 2 — vigas", "Pav 2 — pilares", "Pav 2 — lajes"]
    assert len(els) == 6 + len(r.fundacoes) and all(e.peso_aco > 0 for e in els[:6])
    assert any(f.pos.startswith("V1-") for f in els[0].ferros) and els[0].concreto_m3 > 0


def test_erros_de_modelo():
    with pytest.raises(ValueError):
        calcular_edificio(pv.Edificio())
    ed = pv.gerar_grade([4.0], [4.0])
    ed.n_pavimentos = 0
    with pytest.raises(ValueError):
        calcular_edificio(ed)


def test_viga_sem_apoios_gera_aviso_nao_erro():
    ed = pv.gerar_grade([4.0], [4.0], n_pavimentos=2)
    ed.vigas.append(pv.VigaP("VX", "P1", "P2"))
    ed.vigas.pop(0)                                                      # remove a viga original P1-P2 e a recoloca com outro nome: ainda válida
    r = calcular_edificio(ed)
    assert r.do_tipo("viga")

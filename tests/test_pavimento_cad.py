import pytest
from estrutcalc.cad.comandos import Selecao
from estrutcalc.cad.comandos_edificio import SessaoEdificio
from estrutcalc.core import pavimento as pv
from estrutcalc.core import pavimento_cad as pc


def baia():
    return pv.gerar_grade([5.0], [4.0])


def xy(ed):
    return {p.nome: (p.x, p.y) for p in ed.pilares}


def test_mover_viga_move_os_dois_pilares():
    ed = baia()
    pc.mover(ed, ["V1"], 0.0, 2.0)                                    # V1 é P1–P2 (y = 0): sobem os dois; as vigas verticais só encurtam
    assert xy(ed)["P1"][1] == 2.0 and xy(ed)["P2"][1] == 2.0 and xy(ed)["P3"][1] == 4.0
    ed2 = pv.gerar_grade([5.0, 5.0], [4.0])
    with pytest.raises(ValueError, match="nem a y"):                  # P2 sobe mas P3 não: a viga P2–P3 deixaria de ser horizontal
        pc.mover(ed2, ["V1"], 0.0, 2.0)


def test_mover_invalido_volta_ao_estado_anterior():
    ed = baia()
    antes = xy(ed)
    with pytest.raises(ValueError, match="nem a y"):
        pc.mover(ed, ["P4"], 1.0, 0.5)
    assert xy(ed) == antes
    with pytest.raises(ValueError, match="mesma posição"):
        pc.mover(ed, ["P2"], -5.0, 0.0)
    assert xy(ed) == antes


def test_mover_conjunto_inteiro_e_laje():
    ed = baia()
    todos = [e for e in pc.na_janela(ed, (-1, -1), (10, 10))]
    assert len(todos) == 4 + 4 + 1
    pc.mover(ed, todos, 10.0, 5.0)
    assert xy(ed)["P1"] == (10.0, 5.0) and (ed.lajes[0].x0, ed.lajes[0].y1) == (10.0, 9.0)
    pv.validar(ed)


def test_copiar_baia_vizinha_reaproveita_pilares():
    ed = baia()
    todos = pc.na_janela(ed, (-1, -1), (10, 10))
    novos = pc.copiar(ed, todos, 5.0, 0.0)                            # a baia ao lado: 2 pilares novos, 2 já existiam
    assert len(ed.pilares) == 6 and len(ed.vigas) == 7 and len(ed.lajes) == 2
    assert {xy(ed)[n] for n in novos if n.startswith("P")} == {(10.0, 0.0), (10.0, 4.0)}
    pv.validar(ed)


def test_copiar_so_pilar_e_laje():
    ed = baia()
    novos = pc.copiar(ed, ["P1", "L1"], 0.0, 8.0)
    assert len(ed.pilares) == 5 and len(ed.lajes) == 2 and len(novos) == 2
    assert pc.copiar(ed, ["P1"], 0.0, 4.0) == []                      # cai sobre o P3 existente: reaproveita
    with pytest.raises(ValueError, match="Selecione"):
        pc.copiar(ed, [], 1, 1)
    with pytest.raises(ValueError, match="não existe"):
        pc.copiar(ed, ["X9"], 1, 1)
    assert pc.copiar(ed, ["L1"], 0.0, 0.0) == []                       # laje idêntica no mesmo lugar: ignorada


def test_matriz_cria_malha():
    ed = baia()
    todos = pc.na_janela(ed, (-1, -1), (10, 10))
    pc.matriz(ed, todos, 2, 3, 4.0, 5.0)                               # 2 linhas × 3 colunas de baias
    assert len(ed.lajes) == 6 and len(ed.pilares) == 12 and len(ed.vigas) == 17
    pv.validar(ed)
    with pytest.raises(ValueError, match="duas posições"):
        pc.matriz(ed, ["P1"], 1, 1, 1, 1)


def test_rotacionar_90():
    ed = pv.gerar_grade([5.0], [4.0], bx=0.2, by=0.5)
    todos = pc.na_janela(ed, (-1, -1), (10, 10))
    pc.rotacionar(ed, todos, (0.0, 0.0), 90.0)
    p = {x.nome: x for x in ed.pilares}
    assert (p["P2"].x, p["P2"].y) == pytest.approx((0.0, 5.0)) and (p["P2"].bx, p["P2"].by) == (0.5, 0.2)
    assert (ed.lajes[0].x0, ed.lajes[0].x1, ed.lajes[0].y0, ed.lajes[0].y1) == pytest.approx((-4.0, 0.0, 0.0, 5.0))
    pv.validar(ed)
    with pytest.raises(ValueError, match="múltiplos de 90"):
        pc.rotacionar(ed, todos, (0, 0), 45.0)
    with pytest.raises(ValueError, match="nula"):
        pc.rotacionar(ed, todos, (0, 0), 360.0)


def test_rotacionar_com_copia():
    ed = baia()
    n0 = len(ed.pilares)
    pc.rotacionar(ed, ["P1", "P2", "V1"], (0.0, 0.0), 90.0, True)
    assert len(ed.pilares) > n0 and any(abs(p.x) < 1e-9 and abs(p.y - 5.0) < 1e-9 for p in ed.pilares)


def test_espelhar_com_copia_e_no_lugar():
    ed = baia()
    todos = pc.na_janela(ed, (-1, -1), (10, 10))
    pc.espelhar(ed, todos, "x", 5.0, True)                              # espelho em x = 5: nova baia de 5 a 10
    assert len(ed.lajes) == 2 and len(ed.pilares) == 6
    ed2 = baia()
    ed2.pilares[0].divisa = "x0"
    pc.espelhar(ed2, pc.na_janela(ed2, (-1, -1), (10, 10)), "x", 2.5, False)
    assert xy(ed2)["P1"] == (5.0, 0.0) and ed2.pilares[0].divisa == "x1"
    with pytest.raises(ValueError, match="eixo de simetria"):
        pc.espelhar(ed2, ["P1"], "z", 0.0)


def test_esticar_acompanha_vigas_e_lajes():
    ed = pv.gerar_grade([5.0, 5.0], [4.0])                              # 2 baias, 6 pilares
    ids = pc.na_janela(ed, (9.0, -1.0), (11.0, 5.0), True)             # janela cruzando só a coluna x = 10
    pilares = [i for i in ids if i.startswith("P")]
    assert sorted(pilares) == ["P3", "P6"]
    pc.esticar(ed, pilares, 2.0, 0.0)
    assert xy(ed)["P3"] == (12.0, 0.0) and xy(ed)["P1"] == (0.0, 0.0)
    assert ed.lajes[1].x1 == 12.0 and ed.lajes[0].x1 == 5.0
    pv.validar(ed)
    with pytest.raises(ValueError, match="ao menos um pilar"):
        pc.esticar(ed, ["V1"], 1, 0)


def test_apagar_e_janela():
    ed = baia()
    assert pc.apagar(ed, ["P1"]) >= 1 and len(ed.pilares) == 3 and len(ed.vigas) == 2
    assert pc.apagar(ed, pc.na_janela(ed, (-5, -5), (50, 50))) >= 1 and not ed.pilares and not ed.lajes      # apagar tudo é permitido
    with pytest.raises(ValueError):
        pc.apagar(ed, [])
    ed = baia()
    assert set(pc.na_janela(ed, (-0.5, -0.5), (0.5, 0.5))) == {"P1"}              # esquerda→direita: só o que está dentro
    assert {"P1", "V1", "V3", "L1"} <= set(pc.na_janela(ed, (0.5, 0.5), (-0.5, -0.5)))   # direita→esquerda: também o que cruza


# ---------------------------------------------------------------- comandos
def sessao():
    ed = baia()
    ed2 = pv.Edificio(pilares=ed.pilares, vigas=ed.vigas, lajes=ed.lajes)
    return ed2, SessaoEdificio(ed2)


def test_comando_copiar_baia_e_desfazer():
    ed, s = sessao()
    s.iniciar("CO")
    s.entrada(Selecao(pc.na_janela(ed, (-1, -1), (10, 10))))
    s.entrada("")
    s.entrada((0, 0))
    s.entrada((5, 0))
    r = s.entrada("")
    assert "1 cópia(s)" in r.mensagem and len(ed.lajes) == 2
    assert "Desfeito" in s.digitar("U").mensagem and len(ed.lajes) == 1 and len(ed.pilares) == 4
    assert "Refeito" in s.digitar("REDO").mensagem and len(ed.lajes) == 2


def test_comando_mover_digitando_deslocamento_e_erro():
    ed, s = sessao()
    s.iniciar("M")
    s.entrada(Selecao(["P4"]))
    s.entrada("")
    s.entrada((0, 0))
    r = s.digitar("@1,0.5")
    assert "nem a y" in r.mensagem and xy(ed)["P4"] == (5.0, 4.0)       # erro: nada mudou
    s.iniciar("M")
    s.entrada(Selecao(pc.na_janela(ed, (-1, -1), (10, 10))))
    s.entrada("")
    s.entrada((0, 0))
    s.digitar("@0,10")
    assert xy(ed)["P1"] == (0.0, 10.0)


def test_comando_rotacionar_espelhar_matriz_esticar_apagar():
    ed, s = sessao()
    s.iniciar("RO")
    s.entrada(Selecao(pc.na_janela(ed, (-1, -1), (10, 10))))
    s.entrada("")
    s.entrada((0, 0))
    s.digitar("90")
    assert xy(ed)["P2"] == pytest.approx((0.0, 5.0))
    s.iniciar("MI")
    s.entrada(Selecao(pc.na_janela(ed, (-10, -1), (10, 10))))
    s.entrada("")
    s.entrada((0, 0))
    s.entrada((0, 1))                                                    # eixo vertical x = 0
    s.digitar("N")
    assert len(ed.lajes) == 2
    s.iniciar("MI")
    s.entrada(Selecao(["P1"]))
    s.entrada("")
    s.entrada((0, 0))
    r = s.entrada((1, 1))                                                # diagonal: erro
    s.digitar("N")
    assert len(ed.lajes) == 2
    s.iniciar("AR")
    s.entrada(Selecao(pc.na_janela(ed, (-10, -1), (10, 10))))
    s.entrada("")
    for v in ("2", "1", "6", "1"):
        s.digitar(v)
    assert len(ed.lajes) == 4
    s.iniciar("E")
    s.entrada(Selecao(["L1"]))
    s.entrada("")
    assert len([x for x in ed.lajes if x.nome == "L1"]) == 0


def test_comando_desenhar_pilar_viga_laje():
    ed = pv.Edificio()
    s = SessaoEdificio(ed)
    s.iniciar("PILAR")
    for p in ((0, 0), (5, 0), (5, 4), (0, 4)):
        s.entrada(p)
    s.entrada("")
    assert len(ed.pilares) == 4
    s.iniciar("V")
    for a, b in (("P1", "P2"), ("P2", "P3"), ("P3", "P4"), ("P4", "P1")):
        s.entrada(Selecao([a]))
        s.entrada(Selecao([b]))
    s.entrada("")
    assert len(ed.vigas) == 4
    s.iniciar("LAJE")
    s.entrada((0, 0))
    s.entrada((5, 4))
    s.entrada("")
    assert len(ed.lajes) == 1
    pv.validar(ed)
    assert "não disponível" in s.iniciar("LINHA").mensagem


def test_previa_nao_altera_o_pavimento():
    ed, s = sessao()
    s.iniciar("M")
    s.entrada(Selecao(["P1"]))
    s.entrada("")
    s.entrada((0, 0))
    pv_ = s.preview((3, 0))
    assert sum(p[0] == "linha" for p in pv_) >= 4       # contorno do pilar
    assert xy(ed)["P1"] == (0.0, 0.0)

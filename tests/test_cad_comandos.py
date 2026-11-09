import pytest
from estrutcalc.cad.comandos import Selecao, Sessao
from estrutcalc.cad.modelo import Arco, Cota, Desenho, Polilinha, Texto


def nova():
    d = Desenho()
    return d, Sessao(d)


def pontos(s, *pts):
    for p in pts:
        s.entrada(tuple(p))


def test_linha_por_cliques_e_digitando():
    d, s = nova()
    r = s.digitar("L")
    assert r.ativo and "Primeiro ponto" in r.prompt.texto
    s.digitar("0,0")
    s.digitar("5,0")
    s.digitar("@0,4")
    s.digitar("@3<0")
    r = s.digitar("")
    assert not r.ativo and "3 linha(s)" in r.mensagem
    assert [(e.p1, e.p2) for e in d.entidades.values()] == [((0, 0), (5, 0)), ((5, 0), (5, 4)), ((5, 4), (8, 4))]


def test_linha_fechar_e_desfazer_ponto():
    d, s = nova()
    s.iniciar("LINHA")
    pontos(s, (0, 0), (4, 0), (4, 3))
    s.digitar("D")                                                   # desfaz o último segmento
    assert len(d.entidades) == 1
    pontos(s, (4, 3), (0, 3))
    s.digitar("F")
    assert len(d.entidades) == 4 and not s.ativo


def test_distancia_direta_com_direcao_do_cursor():
    d, s = nova()
    s.iniciar("L")
    s.entrada((0, 0))
    s.digitar("7", direcao=90.0)
    s.digitar("")
    assert d.entidades[1].p2 == pytest.approx((0, 7), abs=1e-9)
    s.iniciar("L")
    s.entrada((0, 0))
    r = s.digitar("7")                                               # sem direção: erro e continua no mesmo prompt
    assert "direção do cursor" in r.mensagem and s.ativo


def test_polilinha_retangulo_circulo_arco_texto_cota():
    d, s = nova()
    s.iniciar("PL")
    pontos(s, (0, 0), (2, 0), (2, 2))
    s.digitar("F")
    assert d.entidades[1].fechada and len(d.entidades[1].pts) == 3
    s.iniciar("REC")
    pontos(s, (10, 0), (14, 3))
    assert isinstance(d.entidades[2], Polilinha) and len(d.entidades[2].pts) == 4
    s.iniciar("C")
    s.entrada((20, 0))
    s.digitar("2,5")
    assert d.entidades[3].r == 2.5
    s.iniciar("C")
    s.entrada((30, 0))
    s.entrada((33, 4))                                               # raio por clique = distância
    assert d.entidades[4].r == pytest.approx(5.0)
    s.iniciar("ARCO")
    pontos(s, (1, 0), (0, 1), (-1, 0))
    assert isinstance(d.entidades[5], Arco)
    s.iniciar("TEXTO")
    s.entrada((0, 0))
    s.digitar("0,5")
    s.digitar("Pilar P1")
    assert isinstance(d.entidades[6], Texto) and d.entidades[6].texto == "Pilar P1" and d.entidades[6].altura == 0.5
    s.iniciar("COTA")
    pontos(s, (0, 0), (4, 0), (2, -1.5))                             # linha de cota abaixo
    c = d.entidades[7]
    assert isinstance(c, Cota) and c.desloc == pytest.approx(-1.5)


def test_mover_copiar_com_selecao_previa_e_depois():
    d, s = nova()
    a = d.linha((0, 0), (2, 0))
    s.entrada(Selecao([a]))                                          # seleciona antes do comando
    r = s.iniciar("M")
    assert "base" in r.prompt.texto.lower()                          # pulou a seleção
    s.entrada((0, 0))
    s.digitar("@3,4")
    assert d.entidades[a].p1 == (3, 4) and not s.sel
    s.iniciar("CO")
    s.entrada(Selecao([a]))
    s.entrada("")                                                    # conclui a seleção
    s.entrada((0, 0))
    s.entrada((0, 10))
    s.entrada((0, 20))
    r = s.entrada("")
    assert "2 cópia(s)" in r.mensagem and len(d.entidades) == 3


def test_selecao_todos_e_apagar():
    d, s = nova()
    d.linha((0, 0), (1, 0))
    d.circulo((5, 5), 1)
    s.iniciar("E")
    s.digitar("T")
    r = s.digitar("")
    assert "2 objeto(s) apagado(s)" in r.mensagem and not d.entidades


def test_rotacionar_escala_espelhar():
    d, s = nova()
    a = d.linha((1, 0), (3, 0))
    s.iniciar("RO")
    s.entrada(Selecao([a]))
    s.entrada("")
    s.entrada((0, 0))
    s.digitar("90")
    assert d.entidades[a].p1 == pytest.approx((0, 1), abs=1e-9)
    s.iniciar("ESC")
    s.entrada(Selecao([a]))
    s.entrada("")
    s.entrada((0, 0))
    s.digitar("2")
    assert d.entidades[a].p2 == pytest.approx((0, 6), abs=1e-9)
    s.iniciar("MI")
    s.entrada(Selecao([a]))
    s.entrada("")
    s.entrada((0, 0))
    s.entrada((1, 0))
    s.digitar("N")
    assert len(d.entidades) == 2 and any(e.p1[1] < 0 for e in d.entidades.values())
    s.iniciar("MI")
    s.entrada(Selecao([a]))
    s.entrada("")
    s.entrada((0, 0))
    s.entrada((1, 0))
    s.digitar("S")
    assert len(d.entidades) == 2


def test_rotacionar_com_copia():
    d, s = nova()
    a = d.linha((1, 0), (3, 0))
    s.iniciar("RO")
    s.entrada(Selecao([a]))
    s.entrada("")
    s.entrada((0, 0))
    s.digitar("C")
    s.digitar("180")
    assert len(d.entidades) == 2 and d.entidades[2].p1 == pytest.approx((-1, 0), abs=1e-9)


def test_deslocar():
    d, s = nova()
    a = d.linha((0, 0), (4, 0))
    s.iniciar("O")
    s.digitar("1,5")
    s.entrada(Selecao([a]))
    s.entrada((2, 3))
    s.entrada(Selecao([a]))
    s.entrada((2, -3))
    r = s.entrada("")
    assert "2 objeto(s)" in r.mensagem and {e.p1[1] for e in d.entidades.values()} == {0, 1.5, -1.5}


def test_aparar_e_estender_pelo_comando():
    d, s = nova()
    h = d.linha((0, 0), (10, 0))
    lim = d.linha((4, -1), (4, 1))
    s.iniciar("TR")
    s.entrada(Selecao([lim]))
    s.entrada("")
    s.entrada(Selecao([h], ponto=(1, 0)))
    r = s.entrada("")
    assert "1 trecho" in r.mensagem and d.entidades[h].p1 == pytest.approx((4, 0))
    e = Desenho()
    se = Sessao(e)
    a = e.linha((0, 0), (3, 0))
    b = e.linha((8, -3), (8, 3))
    se.iniciar("EX")
    se.entrada(Selecao([b]))
    se.entrada("")
    se.entrada(Selecao([a], ponto=(2.8, 0)))
    se.entrada("")
    assert e.entidades[a].p2 == pytest.approx((8, 0))


def test_matriz_explodir_juntar_canto():
    d, s = nova()
    c = d.circulo((0, 0), 1)
    s.iniciar("AR")
    s.entrada(Selecao([c]))
    s.entrada("")
    s.digitar("R")
    for v in ("2", "3", "5", "6"):
        s.digitar(v)
    assert len(d.entidades) == 6
    d2, s2 = nova()
    r = d2.retangulo((0, 0), (2, 1))
    s2.iniciar("X")
    s2.entrada(Selecao([r]))
    s2.entrada("")
    assert len(d2.entidades) == 4
    s2.iniciar("J")
    s2.digitar("T")
    s2.digitar("")
    assert len(d2.entidades) == 1 and next(iter(d2.entidades.values())).fechada
    d3, s3 = nova()
    a, b = d3.linha((0, 0), (3, 0)), d3.linha((5, 2), (5, 8))
    s3.iniciar("F")
    s3.entrada(Selecao([a]))
    s3.entrada(Selecao([b]))
    assert d3.entidades[a].p2 == pytest.approx((5, 0))


def test_matriz_polar():
    d, s = nova()
    c = d.circulo((2, 0), 0.1)
    s.iniciar("AR")
    s.entrada(Selecao([c]))
    s.entrada("")
    s.digitar("P")
    s.entrada((0, 0))
    s.digitar("6")
    s.digitar("")
    assert len(d.entidades) == 6


def test_cancelar_desfazer_e_erros():
    d, s = nova()
    s.iniciar("L")
    s.entrada((0, 0))
    r = s.cancelar()
    assert not r.ativo and "Cancelado" in r.mensagem and not d.entidades
    assert "desconhecido" in s.iniciar("XYZ").mensagem
    s.iniciar("L")
    s.entrada((1, 1))
    s.entrada((2, 2))
    s.entrada("")
    assert len(d.entidades) == 1
    assert "Desfeito" in s.digitar("U").mensagem and not d.entidades
    assert "Refeito" in s.digitar("REDO").mensagem and len(d.entidades) == 1
    assert "Nada" in Sessao(Desenho()).digitar("U").mensagem
    s.iniciar("C")
    s.entrada((0, 0))
    r = s.digitar("abc")
    assert "não é um ponto válido" in r.mensagem and s.ativo
    s.digitar("0")
    assert s.ativo is False and len(d.entidades) == 1                 # raio zero: erro tratado, comando termina sem criar


def test_prompt_numero_e_opcao_invalidos():
    d, s = nova()
    a = d.linha((0, 0), (1, 0))
    s.iniciar("ESC")
    s.entrada(Selecao([a]))
    s.entrada("")
    s.entrada((0, 0))
    r = s.digitar("x")
    assert "não é um número" in r.mensagem and s.ativo
    s.digitar("0")                                                    # fator inválido: mensagem, comando termina
    s.iniciar("MI")
    s.entrada(Selecao([a]))
    s.entrada("")
    s.entrada((0, 0))
    s.entrada((1, 0))
    r = s.digitar("Q")
    assert "Opção inválida" in r.mensagem and s.ativo


def test_previews():
    d, s = nova()
    a = d.linha((0, 0), (2, 0))
    s.iniciar("L")
    s.entrada((1, 1))
    assert s.preview((4, 4)) == [("linha", (1, 1), (4, 4))]
    s.cancelar()
    s.iniciar("M")
    s.entrada(Selecao([a]))
    s.entrada("")
    s.entrada((0, 0))
    pv = s.preview((3, 3))
    assert any(p[0] == "entidade" and p[1].p1 == (3, 3) for p in pv) and d.entidades[a].p1 == (0, 0)      # não altera o desenho
    s.cancelar()
    s.iniciar("C")
    s.entrada((0, 0))
    assert s.preview((3, 4)) == [("circulo", (0, 0), 5.0)]
    assert Sessao(Desenho()).preview((1, 1)) == []

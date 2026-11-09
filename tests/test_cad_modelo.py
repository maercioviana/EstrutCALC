import math

import pytest
from estrutcalc.cad import geom as g
from estrutcalc.cad.dxf_io import exportar_dxf, importar_dxf
from estrutcalc.cad.modelo import Arco, Circulo, Cota, Desenho, Linha, Polilinha, Texto


def ap(a, b, tol=1e-6):
    return a == pytest.approx(b, abs=tol)


def test_geometria_basica():
    assert g.dist((0, 0), (3, 4)) == 5 and g.angulo((0, 0), (0, 2)) == pytest.approx(90)
    assert ap(g.girar((1, 0), (0, 0), 90), (0, 1)) and ap(g.espelhar((1, 2), (0, 0), (1, 0)), (1, -2))
    assert ap(g.inter_segmentos((0, 0), (4, 4), (0, 4), (4, 0)), (2, 2)) and g.inter_segmentos((0, 0), (1, 0), (0, 1), (1, 1)) is None
    assert g.inter_segmentos((0, 0), (1, 0), (2, -1), (2, 1)) is None and g.inter_retas((0, 0), (1, 0), (0, 1), (1, 1)) is None
    ts = g.inter_reta_circulo((-2, 0), (2, 0), (0, 0), 1.0)
    assert ts == pytest.approx([0.25, 0.75]) and g.inter_reta_circulo((0, 5), (1, 5), (0, 0), 1) == []
    assert g.no_arco(45, 0, 90) and not g.no_arco(180, 0, 90) and g.no_arco(10, 350, 20)
    assert ap(g.deslocar_segmento((0, 0), (4, 0), 1, 1)[0], (0, 1)) and ap(g.deslocar_segmento((0, 0), (4, 0), 1, -1)[1], (4, -1))


def test_criacao_e_erros():
    d = Desenho()
    assert d.linha((0, 0), (3, 4)) == 1 and d.circulo((0, 0), 2) == 2 and d.retangulo((0, 0), (4, 3)) == 3
    assert isinstance(d.entidades[3], Polilinha) and d.entidades[3].fechada and len(d.entidades[3].pts) == 4
    for f in (lambda: d.linha((0, 0), (0, 0)), lambda: d.circulo((0, 0), 0), lambda: d.retangulo((0, 0), (0, 3)), lambda: d.polilinha([(0, 0)]),
              lambda: d.texto((0, 0), ""), lambda: d.cota((1, 1), (1, 1))):
        with pytest.raises(ValueError):
            f()


def test_mover_copiar_rotacionar_escalar():
    d = Desenho()
    i = d.linha((0, 0), (2, 0))
    d.mover([i], 1, 1)
    assert d.entidades[i].p1 == (1, 1) and d.entidades[i].p2 == (3, 1)
    novos = d.copiar([i], 0, 5)
    assert len(d.entidades) == 2 and d.entidades[novos[0]].p1 == (1, 6) and d.entidades[i].p1 == (1, 1)
    d.rotacionar([i], (1, 1), 90)
    assert ap(d.entidades[i].p2, (1, 3))
    d.escalar([i], (1, 1), 2)
    assert ap(d.entidades[i].p2, (1, 5))
    c = d.circulo((0, 0), 1)
    d.escalar([c], (0, 0), 3)
    assert d.entidades[c].r == pytest.approx(3)
    with pytest.raises(ValueError):
        d.escalar([c], (0, 0), 0)


def test_espelhar_inclui_arco_e_texto():
    d = Desenho()
    a = d.arco((0, 0), 1, 0, 90)
    t = d.texto((1, 1), "ab", 0.5)
    novos = d.espelhar([a, t], (0, 0), (0, 1))                   # espelho no eixo y
    arco = d.entidades[novos[0]]
    assert ap(arco.c, (0, 0)) and ap(arco.r, 1.0) and g.no_arco(135, arco.a0, arco.a1) and not g.no_arco(45, arco.a0, arco.a1)
    assert ap(d.entidades[novos[1]].p, (-1, 1))
    assert len(d.entidades) == 4
    with pytest.raises(ValueError):
        d.espelhar([a], (1, 1), (1, 1))


def test_cota_espelhada_mantem_o_lado():
    d = Desenho()
    c = d.cota((0, 0), (4, 0), 1.0)
    a1, b1, txt = d.entidades[c].geometria()
    assert a1[1] == pytest.approx(1.0) and txt == "4.00"
    n = d.espelhar([c], (0, 0), (1, 0))[0]
    a2, _, _ = d.entidades[n].geometria()
    assert a2[1] == pytest.approx(-1.0)                          # a linha de cota também foi para baixo


def test_matrizes():
    d = Desenho()
    i = d.circulo((0, 0), 0.5)
    novos = d.matriz_retangular([i], 2, 3, 4, 5)
    assert len(novos) == 5 and {d.entidades[n].c for n in novos} == {(5, 0), (10, 0), (0, 4), (5, 4), (10, 4)}
    d2 = Desenho()
    j = d2.circulo((2, 0), 0.1)
    novos = d2.matriz_polar([j], (0, 0), 4)
    assert len(novos) == 3 and {tuple(round(v, 6) for v in d2.entidades[n].c) for n in novos} == {(0, 2), (-2, 0), (0, -2)}
    with pytest.raises(ValueError):
        d.matriz_retangular([i], 1, 1, 1, 1)


def test_explodir_e_juntar():
    d = Desenho()
    r = d.retangulo((0, 0), (2, 1))
    ls = d.explodir(r)
    assert len(ls) == 4 and all(isinstance(d.entidades[i], Linha) for i in ls)
    j = d.juntar(ls)
    assert d.entidades[j].fechada and len(d.entidades[j].pts) == 4 and len(d.entidades) == 1
    with pytest.raises(ValueError):
        d.explodir(j + 99)
    x = d.linha((0, 0), (1, 0))
    y = d.linha((5, 5), (6, 5))
    with pytest.raises(ValueError, match="contínua"):
        d.juntar([x, y])


def test_deslocar():
    d = Desenho()
    i = d.linha((0, 0), (4, 0))
    n = d.deslocar(i, 1, (2, 5))
    assert ap(d.entidades[n].p1, (0, 1)) and ap(d.entidades[n].p2, (4, 1))
    n2 = d.deslocar(i, 1, (2, -5))
    assert ap(d.entidades[n2].p1, (0, -1))
    c = d.circulo((0, 0), 5)
    assert d.entidades[d.deslocar(c, 1, (0, 0))].r == pytest.approx(4) and d.entidades[d.deslocar(c, 1, (9, 9))].r == pytest.approx(6)
    r = d.retangulo((0, 0), (4, 2))
    dentro = d.entidades[d.deslocar(r, 0.5, (2, 1))]
    xs = sorted({round(p[0], 6) for p in dentro.pts})
    ys = sorted({round(p[1], 6) for p in dentro.pts})
    assert xs == [0.5, 3.5] and ys == [0.5, 1.5] and dentro.fechada
    fora = d.entidades[d.deslocar(r, 0.5, (-3, 1))]
    assert sorted({round(p[0], 6) for p in fora.pts}) == [-0.5, 4.5]
    with pytest.raises(ValueError, match="anula"):
        d.deslocar(c, 6, (0, 0))
    with pytest.raises(ValueError):
        d.deslocar(i, 0, (0, 1))


def test_aparar():
    d = Desenho()
    h = d.linha((0, 0), (10, 0))
    a = d.linha((3, -1), (3, 1))
    b = d.linha((7, -1), (7, 1))
    d.aparar(h, (1, 0), [a, b])                                   # remove o trecho de 0 a 3
    assert ap(d.entidades[h].p1, (3, 0)) and ap(d.entidades[h].p2, (10, 0))
    d.aparar(h, (9, 0), [a, b])                                   # remove de 7 a 10
    assert ap(d.entidades[h].p2, (7, 0))
    h2 = d.linha((0, 5), (10, 5))
    c1, c2 = d.linha((3, 4), (3, 6)), d.linha((7, 4), (7, 6))
    d.aparar(h2, (5, 5), [c1, c2])                                # trecho do meio: divide em duas
    horizontais = [e for e in d.entidades.values() if isinstance(e, Linha) and e.p1[1] == 5 and e.p2[1] == 5]
    assert len(horizontais) == 2 and sorted((min(e.p1[0], e.p2[0]), max(e.p1[0], e.p2[0])) for e in horizontais) == [(0, 3), (7, 10)]
    with pytest.raises(ValueError, match="não cruza"):
        d.aparar(h, (4, 0), [d.linha((50, 50), (51, 50))])


def test_aparar_com_circulo_e_estender():
    d = Desenho()
    h = d.linha((-5, 0), (5, 0))
    c = d.circulo((0, 0), 2)
    d.aparar(h, (0, 0), [c])                                      # trecho dentro do círculo some: sobram duas linhas
    restantes = sorted((min(e.p1[0], e.p2[0]), max(e.p1[0], e.p2[0])) for e in d.entidades.values() if isinstance(e, Linha))
    assert restantes == [(-5, -2), (2, 5)]
    e = Desenho()
    a = e.linha((0, 0), (3, 0))
    lim = e.linha((8, -5), (8, 5))
    e.estender(a, (2.9, 0), [lim])
    assert ap(e.entidades[a].p2, (8, 0)) and ap(e.entidades[a].p1, (0, 0))
    e.estender(a, (0.1, 0), [e.linha((-4, -1), (-4, 1))])         # estende o lado esquerdo
    assert ap(e.entidades[a].p1, (-4, 0))
    with pytest.raises(ValueError, match="limite"):
        e.estender(a, (7.9, 0), [e.linha((1, 1), (2, 1))])


def test_canto():
    d = Desenho()
    a = d.linha((0, 0), (3, 0))
    b = d.linha((5, 2), (5, 8))
    d.canto(a, b)
    assert ap(d.entidades[a].p2, (5, 0)) and ap(d.entidades[b].p1, (5, 0))
    p = d.linha((0, 1), (4, 1))
    q = d.linha((0, 2), (4, 2))
    with pytest.raises(ValueError, match="paralelas"):
        d.canto(p, q)


def test_camadas_travada_e_oculta():
    d = Desenho()
    d.nova_camada("EIXOS", 1)
    d.definir_camada_ativa("EIXOS")
    i = d.linha((0, 0), (1, 0))
    assert d.entidades[i].camada == "EIXOS"
    d.alterar_camada("EIXOS", travada=True)
    with pytest.raises(ValueError, match="editável"):
        d.mover([i], 1, 0)
    with pytest.raises(ValueError, match="travada"):
        d.definir_camada_ativa("EIXOS")
    d.alterar_camada("EIXOS", travada=False, visivel=False)
    assert d.mais_proxima((0.5, 0), 0.1) is None
    with pytest.raises(ValueError, match="tem objetos"):
        d.excluir_camada("EIXOS")
    with pytest.raises(ValueError):
        d.excluir_camada("0")
    with pytest.raises(ValueError, match="já existe"):
        d.nova_camada("EIXOS")
    d.move_para_camada([i], "0")
    d.excluir_camada("EIXOS")
    assert "EIXOS" not in d.camadas and d.camada_ativa == "0"


def test_desfazer_refazer():
    d = Desenho()
    i = d.linha((0, 0), (1, 0))
    d.mover([i], 5, 0)
    d.apagar([i])
    assert not d.entidades
    assert d.desfazer() and d.entidades[i].p1 == (5, 0)
    assert d.desfazer() and d.entidades[i].p1 == (0, 0)
    assert d.refazer() and d.entidades[i].p1 == (5, 0)
    d.linha((9, 9), (8, 8))
    assert not d.refazer()                                        # nova ação limpa o "refazer"
    while d.desfazer():
        pass
    assert not d.entidades and not d.desfazer()


def test_selecao_por_janela_e_proximidade():
    d = Desenho()
    a = d.linha((0, 0), (1, 0))
    b = d.linha((0, 0), (5, 5))
    c = d.circulo((10, 10), 1)
    assert set(d.na_janela((-1, -1), (2, 2))) == {a}              # esquerda → direita: só o que está dentro
    assert set(d.na_janela((2, 2), (-1, -1))) == {a, b}           # direita → esquerda: também o que cruza
    assert set(d.na_janela((-1, -1), (20, 20))) == {a, b, c}
    assert d.mais_proxima((0.5, 0.05), 0.2).id == a and d.mais_proxima((0, 5), 0.2) is None and d.mais_proxima((10, 11.05), 0.2).id == c
    assert d.limites() == (0, 0, 11, 11)


def test_snap():
    d = Desenho()
    d.linha((0, 0), (10, 0))
    d.linha((5, -3), (5, 3))
    d.circulo((20, 0), 2)
    assert d.snap((0.1, 0.1), 0.5)[1] == "fim" and d.snap((0.1, 0.1), 0.5)[0] == (0, 0)
    assert d.snap((4.9, 0.1), 0.5)[1] in ("inter", "medio")
    assert d.snap((5.0, 0.0), 0.2)[0] == (5, 0)
    assert d.snap((20.1, 0.1), 0.5)[1] == "centro" and d.snap((22.05, 0.0), 0.3)[1] == "quad"
    q, t = d.snap((7.0, 0.3), 0.5)
    assert t == "prox" and q == pytest.approx((7.0, 0.0))
    assert d.snap((7.0, 0.3), 0.5, modos=("fim",)) is None
    q, t = d.snap((7.0, 0.2), 0.5, modos=("perp",), base=(7.0, 4.0))
    assert t == "perp" and q == pytest.approx((7.0, 0.0))
    assert d.snap((50, 50), 0.5) is None


def test_arco_3_pontos_e_texto():
    d = Desenho()
    a = d.arco_3_pontos((1, 0), (0, 1), (-1, 0))
    arco = d.entidades[a]
    assert ap(arco.c, (0, 0)) and ap(arco.r, 1.0) and g.no_arco(90, arco.a0, arco.a1) and not g.no_arco(270, arco.a0, arco.a1)
    with pytest.raises(ValueError, match="colineares"):
        d.arco_3_pontos((0, 0), (1, 1), (2, 2))
    t = d.texto((0, 0), "OLÁ", 1.0, 0)
    d.rotacionar([t], (0, 0), 90)
    assert ap(d.entidades[t].ang, 90)
    d.escalar([t], (0, 0), 2)
    assert ap(d.entidades[t].altura, 2.0)


def test_serializacao_ida_e_volta():
    d = Desenho()
    d.nova_camada("A", 3)
    d.linha((0, 0), (1, 1))
    d.polilinha([(0, 0), (1, 0), (1, 1)], True)
    d.circulo((2, 2), 1)
    d.arco((0, 0), 1, 10, 80)
    d.texto((1, 1), "x", 0.3, 15)
    d.cota((0, 0), (3, 0), 0.4)
    d2 = Desenho.de_dict(d.para_dict())
    assert d2.para_dict() == d.para_dict() and len(d2.entidades) == 6 and d2.camadas["A"].cor == 3
    novo = d2.linha((5, 5), (6, 6))
    assert novo == 7                                              # ids não colidem


def test_dxf_ida_e_volta(tmp_path):
    d = Desenho()
    d.nova_camada("EIXOS", 1)
    d.linha((0, 0), (5, 0))
    d.polilinha([(0, 0), (2, 0), (2, 2)], False)
    d.retangulo((0, 0), (3, 3))
    d.circulo((4, 4), 1.5)
    d.arco((1, 1), 2, 30, 120)
    d.texto((0.5, 0.5), "Pilar P1", 0.25, 30)
    d.definir_camada_ativa("EIXOS")
    d.linha((0, 1), (4, 1))
    d.cota((0, 0), (5, 0), 0.8)
    f = str(tmp_path / "d.dxf")
    exportar_dxf(d, f)
    d2, avisos = importar_dxf(f)
    assert avisos == []
    tipos = [e.tipo for e in d2.entidades.values()]
    assert tipos.count("linha") == 5 and tipos.count("polilinha") == 2 and tipos.count("circulo") == 1 and tipos.count("arco") == 1
    assert tipos.count("texto") == 2                                # o texto e o valor da cota
    arco = next(e for e in d2.entidades.values() if e.tipo == "arco")
    assert ap(arco.c, (1, 1)) and ap(arco.r, 2) and ap(arco.a0, 30) and ap(arco.a1, 120)
    fechada = next(e for e in d2.entidades.values() if e.tipo == "polilinha" and e.fechada)
    assert len(fechada.pts) == 4
    texto = next(e for e in d2.entidades.values() if e.tipo == "texto" and e.texto == "Pilar P1")
    assert ap(texto.ang, 30) and ap(texto.altura, 0.25)
    assert "EIXOS" in d2.camadas and sum(e.camada == "EIXOS" for e in d2.entidades.values()) >= 2


def test_dxf_invalido(tmp_path):
    f = tmp_path / "x.dxf"
    f.write_text("isto não é um dxf", encoding="utf-8")
    with pytest.raises(ValueError, match="Não foi possível abrir"):
        importar_dxf(str(f))
    with pytest.raises(ValueError):
        importar_dxf(str(tmp_path / "nao_existe.dxf"))

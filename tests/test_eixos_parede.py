"""Eixos pelo centro das paredes: detecção, eixo ortogonal e livre, e a ferramenta na tela."""
import json
import math
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QPoint, Qt

from estrutcalc.cad import geom as g
from estrutcalc.cad.base import IndiceCaptura, parede_em
from estrutcalc.cad.modelo import Desenho, Linha
from estrutcalc.core import modelo_estrutural as me
from estrutcalc.ui.janela import JanelaPrincipal
from estrutcalc.ui.painel_lancamento import EIXO


def parede(a, b, esp=0.15):
    return [g.deslocar_segmento(a, b, esp / 2, lado) for lado in (1, -1)]


# sala 6 × 4 m (eixos), parede interna inclinada; o canto em L tem faces internas mais curtas
L_CANTO = [((-0.1, -0.1), (6, -0.1)), ((0.1, 0.1), (6, 0.1)), ((-0.1, -0.1), (-0.1, 4)), ((0.1, 0.1), (0.1, 4))]
INCLINADA = parede((2, 1), (5, 3))


@pytest.fixture
def indice():
    return IndiceCaptura(L_CANTO + INCLINADA)


def test_centro_da_parede_dentro_e_sobre_a_face(indice):
    for y in (0.0, 0.06, 0.1, 0.15):
        p = parede_em(indice, (3, y), 0.25)
        assert p.centro == pytest.approx((3, 0)) and p.espessura == pytest.approx(0.2)


def test_canto_usa_o_cruzamento_dos_centros(indice):
    p = parede_em(indice, (0.05, -0.04), 0.25)
    assert p.centro == pytest.approx((0, 0)) and len(p.direcoes) == 2


def test_sem_parede_nao_adivinha(indice):
    assert parede_em(indice, (1.5, 2.8), 0.25) is None                   # no vazio da sala
    assert parede_em(IndiceCaptura([((0, 0), (5, 0))]), (2, 0), 0.25) is None      # linha solta
    assert parede_em(IndiceCaptura(parede((0, 0), (5, 0), 0.8)), (2, 0), 0.25) is None      # corredor, não parede


def test_eixo_ortogonal_pega_a_parede_da_direcao_do_segundo_clique(indice):
    baixo, esquerda = parede_em(indice, (3, 0.03), 0.2), parede_em(indice, (0.02, 2), 0.2)
    assert me.eixo_das_paredes(baixo, (5, 0.8), None, True) == me.Eixo("", "y", 0.0)
    perto = parede_em(indice, (1, 0.03), 0.2)
    assert me.eixo_das_paredes(perto, (0.02, 2), esquerda, True) == me.Eixo("", "x", 0.0)      # só a segunda parede é vertical
    with pytest.raises(ValueError, match="vertical"):
        me.eixo_das_paredes(baixo, (3, 3), None, True)
    with pytest.raises(ValueError, match="próximos"):
        me.eixo_das_paredes(baixo, (3, 0.01), baixo, True)


def test_eixo_livre_segue_a_parede_inclinada(indice):
    a, b = (parede_em(indice, p, 0.05) for p in ((2.6, 1.42), (4.4, 2.58)))
    e = me.eixo_das_paredes(a, (4.4, 2.58), b, False)
    assert e.direcao == "livre" and g.angulo(e.p1, e.p2) == pytest.approx(math.degrees(math.atan2(2, 3)), abs=0.02)
    assert g.dist((2, 1), g.pe_da_perpendicular((2, 1), e.p1, e.p2)) < 0.001
    with pytest.raises(ValueError, match="parede"):
        me.eixo_das_paredes(a, (3, 3.5), None, False)


def test_nomes_repetidos_intersecao_e_ida_e_volta():
    m = me.Modelo()
    x = me.adicionar_eixo(m, me.Eixo("", "x", 2.0))
    y = me.adicionar_eixo(m, me.Eixo("", "y", 1.0))
    i = me.adicionar_eixo(m, me.Eixo("", "livre", 0.0, [0, 0], [4, 1]))
    assert [x.nome, y.nome, i.nome] == ["1", "A", "B"]
    assert (2.0, 1.0) in me.intersecoes(m) and any(p == pytest.approx((2, 0.5)) for p in me.intersecoes(m)) and len(me.intersecoes(m)) == 3
    with pytest.raises(ValueError, match="já passa"):
        me.adicionar_eixo(m, me.Eixo("", "livre", 0.0, [8, 2], [12, 3]))
    with pytest.raises(ValueError, match="repetir"):
        me.renomear_eixo(m, 0, "A")
    me.renomear_eixo(m, 0, "E1")
    d = json.loads(json.dumps(me.para_dict(m)))
    assert me.para_dict(me.de_dict(d)) == d
    assert me.de_dict({"eixos": [{"nome": "1", "direcao": "x", "pos": 3.0}]}).eixos == [me.Eixo("1", "x", 3.0)]      # projeto da 0.1
    with pytest.raises(ValueError, match="direção"):
        me.de_dict({"eixos": [{"nome": "1", "direcao": "livre"}]})


def test_trecho_do_eixo_fica_dentro_da_planta():
    a, b = me.trecho(me.Eixo("C", "livre", 0.0, [2, 1], [5, 3]), -1, -1, 7, 5)
    assert all(-1 - 1e-9 <= p[0] <= 7 + 1e-9 and -1 - 1e-9 <= p[1] <= 5 + 1e-9 for p in (a, b)) and g.dist(a, b) > 8
    assert me.trecho(me.Eixo("1", "x", 2.0), 0, 0, 4, 3) == ((2, 0), (2, 3))


@pytest.fixture
def pan(qtbot):
    j = JanelaPrincipal(interativo=False)
    qtbot.addWidget(j)
    j.resize(1280, 800)
    j.show()
    d = Desenho()
    for a, b in L_CANTO + INCLINADA:
        d.adicionar(Linha(camada="0", p1=a, p2=b), empilhar=False)
    j.painel_lancamento.definir_base(d)
    j.painel_lancamento.janela_teste = j
    return j.painel_lancamento


def test_ferramenta_com_cliques_reais_ortogonal_livre_e_desfazer(pan, qtbot):
    def clique(x, y):
        qtbot.mouseMove(pan.tela.viewport(), pan.tela.mapFromScene(x, y))
        qtbot.mouseClick(pan.tela.viewport(), Qt.LeftButton, pos=QPoint(pan.tela.mapFromScene(x, y)))

    pan.definir_ferramenta(EIXO)
    pan.chk_ortho.setChecked(True)
    clique(3, 0.03)
    clique(5, 0.5)
    clique(0.02, 2)
    clique(0.3, 3.5)
    pan.chk_ortho.setChecked(False)
    clique(2.75, 1.5)
    clique(4.25, 2.5)
    assert [(e.nome, e.direcao) for e in pan.modelo.eixos] == [("A", "y"), ("1", "x"), ("B", "livre")]
    assert [e.pos for e in pan.modelo.eixos[:2]] == [0.0, 0.0] and pan.lista_eixos.count() == 3
    pan.definir_ferramenta("Pilar")                                  # captura o encontro e a extensão do eixo inclinado
    clique(0, 0)
    pan._lancar_pilar(3.5, 2.0, exato=True)
    assert [(p.x, p.y) for p in pan.modelo.pavimentos[0].pilares] == [(0, 0), (3.5, 2.0)]
    pan.lista_eixos.item(2).setSelected(True)
    pan.apagar_eixos()
    assert len(pan.modelo.eixos) == 2
    pan.desfazer()
    assert pan.modelo.eixos[2].direcao == "livre"


def test_ferramenta_avisa_mantem_o_primeiro_ponto_e_esc_volta_a_seta(pan):
    pan.definir_ferramenta(EIXO)
    pan.chk_ortho.setChecked(False)
    pan.clicar(1.5, 2.8)
    assert pan._pendente is None and "Não encontrei uma parede" in pan.rotulo_status.text()
    pan.clicar(3, 0)
    pan.clicar(1.5, 2.8)
    assert pan._pendente is not None and not pan.modelo.eixos
    pan.mover_cursor(1.5, 2.8)
    pan.tecla("esc")
    assert pan._pendente is None and pan.ferramenta == "Selecionar"


def test_sem_base_nao_ativa(pan):
    pan.definir_base(None)
    pan.definir_ferramenta("Selecionar")
    pan.definir_ferramenta(EIXO)
    assert pan.ferramenta == "Selecionar" and not pan.botoes[EIXO].isChecked()

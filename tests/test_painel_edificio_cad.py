import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from estrutcalc.core import pavimento as pv
from estrutcalc.ui.painel_edificio import PainelEdificio


@pytest.fixture
def pan(qtbot):
    p = PainelEdificio()
    qtbot.addWidget(p)
    p.resize(1200, 800)
    p.show()
    p.gerar()                                                         # o painel abre em branco: grade 3×3 como ponto de partida
    p.campo_vaos_x.setText("5")
    p.campo_vaos_y.setText("4")
    p.gerar()                                                         # uma baia: 4 pilares, 4 vigas, 1 laje
    return p


def digitar(pan, *textos):
    for t in textos:
        pan.linha_cmd.setText(t)
        pan.linha_cmd.returnPressed.emit()


def xy(pan):
    return {p.nome: (p.x, p.y) for p in pan.ed.pilares}


def test_selecao_por_janela_e_mover_pela_linha_de_comando(pan):
    pan.canvas_planta.janela_em((-1, -1), (6, 5))                     # janela esquerda → direita: tudo
    assert len(pan.selecao_multipla) == 9
    digitar(pan, "M", "0,0", "@10,0")
    assert xy(pan)["P1"] == (10.0, 0.0) and len(pan.ed.vigas) == 4 and not pan.selecao_multipla
    pv.validar(pan.ed)


def test_comando_com_erro_mantem_o_pavimento(pan):
    from estrutcalc.cad.comandos import Selecao
    antes = xy(pan)
    pan.comando("MOVER")
    pan.sessao.entrada(Selecao(["P2", "P4"]))                         # só os dois pilares: V1 e V3 deixariam de ser horizontais
    pan.sessao.entrada("")
    pan.sessao.entrada((0.0, 0.0))
    pan.responder(pan.sessao.digitar("@0,1"))
    assert "nem a y" in pan.rotulo_status.text() and xy(pan) == antes
    pv.validar(pan.ed)
    pan.canvas_planta.janela_em((5.5, 5), (4.5, -1))                  # janela de cruzamento também pega as vigas: mover tudo junto é válido
    digitar(pan, "M", "0,0", "@0,1")
    assert xy(pan)["P2"] == (5.0, 1.0) and xy(pan)["P1"] == (0.0, 1.0)


def test_esticar_com_janela_de_cruzamento(pan):
    pan.canvas_planta.janela_em((5.6, 4.6), (4.6, -0.6))              # direita → esquerda: cruza os pilares P2 e P4 (coluna x = 5)
    assert {n for n in pan.selecao_multipla if n.startswith("P")} == {"P2", "P4"}
    digitar(pan, "S", "0,0", "@2,0")
    assert xy(pan)["P4"] == (7.0, 4.0) and xy(pan)["P2"] == (7.0, 0.0) and xy(pan)["P1"] == (0.0, 0.0)
    assert pan.ed.lajes[0].x1 == 7.0                                  # a laje acompanha os cantos
    pv.validar(pan.ed)
    digitar(pan, "S", "0,0", "@0,1")                                  # esticar sem seleção prévia: pede a seleção; cancelar
    pan.canvas_planta.ctrl.ao_cancelar()


def test_copiar_baia_com_matriz_e_desfazer_tudo(pan):
    pan.canvas_planta.janela_em((-1, -1), (6, 5))
    digitar(pan, "AR", "2", "3", "4", "5")                            # 2 linhas × 3 colunas
    assert len(pan.ed.lajes) == 6 and len(pan.ed.pilares) == 12
    digitar(pan, "U")
    assert len(pan.ed.lajes) == 1 and len(pan.ed.pilares) == 4
    digitar(pan, "REDO")
    assert len(pan.ed.lajes) == 6
    pan.comando("DESFAZER")                                           # desfaz a matriz: volta à baia gerada
    assert len(pan.ed.pilares) == 4
    pan.comando("DESFAZER")                                           # desfaz a geração da baia: volta à grade 3×3 inicial
    assert len(pan.ed.pilares) == 9


def test_historico_inclui_cliques_das_ferramentas_e_tabelas(pan):
    pan.definir_ferramenta("Pilar")
    pan.canvas_planta.clicar_em(10.0, 0.0)                            # clique de ferramenta (caminho legado) entra no histórico
    assert len(pan.ed.pilares) == 5
    pan.tab_pilares.item(0, 3).setText("30")
    assert pan.ed.pilares[0].bx == pytest.approx(0.30)
    digitar(pan, "U")
    assert pan.ed.pilares[0].bx == pytest.approx(0.25) and len(pan.ed.pilares) == 5
    digitar(pan, "U")
    assert len(pan.ed.pilares) == 4
    assert "Nada para desfazer" in pan.sessao.digitar("U").mensagem or len(pan.ed.pilares) == 9


def test_espelhar_rotacionar_e_apagar_pela_linha_de_comando(pan):
    pan.canvas_planta.janela_em((-1, -1), (6, 5))
    digitar(pan, "MI", "5,0", "5,4", "N")                              # espelho em x = 5: nova baia de 5 a 10
    assert len(pan.ed.lajes) == 2
    pan.canvas_planta.janela_em((-1, -1), (11, 5))
    digitar(pan, "RO", "0,0", "90")
    assert xy(pan)["P2"][0] == pytest.approx(0.0)
    pan.canvas_planta.janela_em((-20, -20), (20, 20))
    pan.canvas_planta.ctrl.ao_tecla("delete")                         # Delete apaga a seleção atual
    assert not pan.ed.pilares and not pan.ed.vigas and not pan.ed.lajes
    digitar(pan, "U")
    assert len(pan.ed.pilares) > 0


def test_comando_inexistente_e_cancelar_com_escape(pan):
    digitar(pan, "XYZ")
    assert "não disponível" in pan.rotulo_status.text() or "não disponível" in pan.log_cmd.toPlainText()
    digitar(pan, "M")
    assert pan.sessao.ativo
    pan.canvas_planta.ctrl.ao_cancelar()
    assert not pan.sessao.ativo and not pan.selecao_multipla


def test_captura_de_pontos_do_pavimento_e_grade(pan):
    c = pan.canvas_planta
    p, tipo = c.ponto_efetivo((0.03, 0.02))
    assert p == (0.0, 0.0) and tipo == "centro"                      # centro do pilar P1
    p, tipo = c.ponto_efetivo((2.5, 0.03))
    assert tipo == "medio" and p == (2.5, 0.0)                       # ponto médio da viga
    pan.chk_snap.setChecked(False)
    p, tipo = c.ponto_efetivo((2.37, 1.01))
    assert tipo is None and p == (2.37, 1.01)
    pan.chk_snap.setChecked(True)
    p, tipo = c.ponto_efetivo((2.37, 1.01))
    assert tipo == "grade" and p == pytest.approx((2.35, 1.0))


def test_ortho_na_planta_e_zoom(pan):
    c = pan.canvas_planta
    pan.chk_ortho.setChecked(True)
    pan.canvas_planta.janela_em((-1, -1), (6, 5))
    pan.comando("MOVER")                                              # seleção prévia da janela: já pede o ponto base
    pan.canvas_planta.clicar_em(0.0, 0.0)
    p, _ = c.ponto_efetivo((3.0, 0.4))
    assert p == (3.0, 0.0)                                            # ortogonal: trava no eixo mais próximo da base
    p, _ = c.ponto_efetivo((0.3, 3.0))
    assert p == (0.0, 3.0)
    pan.chk_ortho.setChecked(False)
    pan.chk_snap.setChecked(False)
    p, _ = c.ponto_efetivo((3.0, 0.4))
    assert p == (3.0, 0.4)
    pan.canvas_planta.ctrl.ao_cancelar()
    c.zoom_extensao()
    e = c.escala
    c.zoom_em(2.5, 2.0, 1.5)
    assert c.escala == pytest.approx(e * 1.5)


def test_previa_de_mover_sem_alterar(pan):
    pan.canvas_planta.janela_em((-1, -1), (6, 5))
    pan.comando("MOVER")
    pan.sessao.entrada((0.0, 0.0))
    p, tipo, _ = pan.canvas_planta.mover_para(3.0, 3.0)
    assert xy(pan)["P1"] == (0.0, 0.0)                                # só a pré-visualização
    assert "x = " in pan.rotulo_coord.text()

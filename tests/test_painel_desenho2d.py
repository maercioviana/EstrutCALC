import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from estrutcalc.cad.dxf_io import exportar_dxf
from estrutcalc.cad.modelo import Desenho
from estrutcalc.ui.painel_desenho2d import PainelDesenho2D


@pytest.fixture
def pan(qtbot):
    p = PainelDesenho2D()
    qtbot.addWidget(p)
    p.resize(1100, 750)
    p.show()
    return p


def clicar(pan, *pts):
    for x, y in pts:
        pan.canvas.clicar_em(x, y)


def test_desenhar_linha_com_cliques_e_captura(pan):
    pan.chk_snap.setChecked(False)
    pan.campo_passo.setText("0")
    pan.comando("LINHA")
    clicar(pan, (0, 0), (5, 0), (5, 4))
    pan.canvas.clicar_em(0, 0, botao=3)                              # botão direito = Enter
    assert len(pan.desenho.entidades) == 2 and not pan.sessao.ativo
    pan.comando("LINHA")
    pan.chk_snap.setChecked(True)
    clicar(pan, (0.1, 0.05))                                          # captura na extremidade (0,0)
    clicar(pan, (-3, 2))
    pan.canvas.clicar_em(0, 0, botao=3)
    nova = max(pan.desenho.entidades)
    assert pan.desenho.entidades[nova].p1 == (0.0, 0.0)


def test_modo_ortogonal_e_grade(pan):
    pan.chk_snap.setChecked(False)
    pan.campo_passo.setText("0")
    pan.chk_ortho.setChecked(True)
    pan.comando("L")
    clicar(pan, (0, 0), (4, 0.7))                                     # ortho: força y = 0
    pan.canvas.clicar_em(0, 0, botao=3)
    e = pan.desenho.entidades[1]
    assert e.p2 == (4, 0.0)
    pan.chk_ortho.setChecked(False)
    pan.chk_snap.setChecked(True)
    pan.campo_passo.setText("0.5")
    pan.modos["fim"].setChecked(False)
    for m in ("medio", "centro", "quad", "inter", "perp", "prox"):
        pan.modos[m].setChecked(False)
    pan.comando("L")
    clicar(pan, (10.12, 10.3), (12.4, 10.6))
    pan.canvas.clicar_em(0, 0, botao=3)
    e = pan.desenho.entidades[2]
    assert e.p1 == (10.0, 10.5) and e.p2 == (12.5, 10.5)


def test_linha_de_comando_digitando(pan):
    pan.campo_passo.setText("0")
    pan.linha_cmd.setText("REC")
    pan.linha_cmd.returnPressed.emit()
    pan.linha_cmd.setText("0,0")
    pan.linha_cmd.returnPressed.emit()
    pan.linha_cmd.setText("@6,4")
    pan.linha_cmd.returnPressed.emit()
    assert len(pan.desenho.entidades) == 1 and pan.desenho.entidades[1].fechada
    assert "> REC" in pan.log.toPlainText() and "RETANGULO" in pan.sessao.log[0].upper()
    pan.linha_cmd.setText("C")
    pan.linha_cmd.returnPressed.emit()
    pan.linha_cmd.setText("3,2")
    pan.linha_cmd.returnPressed.emit()
    pan.linha_cmd.setText("1,5")
    pan.linha_cmd.returnPressed.emit()
    assert pan.desenho.entidades[2].r == 1.5 and pan.desenho.entidades[2].c == (3.0, 2.0)


def test_selecao_por_clique_e_janela_depois_mover(pan):
    pan.chk_snap.setChecked(False)
    d = pan.desenho
    a = d.linha((0, 0), (4, 0))
    b = d.linha((0, 3), (4, 3))
    pan.canvas.redesenhar()
    pan.canvas.clicar_em(2, 0.02)                                     # clique seleciona
    assert pan.sessao.sel == {a}
    pan.canvas.clicar_em(2, 0.02)                                     # clique de novo desmarca
    assert not pan.sessao.sel
    pan.canvas.janela_em((-1, -1), (5, 4))                            # janela esquerda→direita: dentro
    assert pan.sessao.sel == {a, b}
    pan.comando("MOVER")
    assert "base" in pan.rotulo_prompt.text().lower()
    pan.canvas.clicar_em(0, 0)
    pan.linha_cmd.setText("@0,10")
    pan.linha_cmd.returnPressed.emit()
    assert d.entidades[a].p1 == (0, 10) and not pan.sessao.sel


def test_janela_de_cruzamento_e_delete(pan):
    d = pan.desenho
    a = d.linha((0, 0), (10, 0))
    pan.canvas.janela_em((6, 1), (4, -1))                             # direita→esquerda: cruza a linha
    assert pan.sessao.sel == {a}
    pan.canvas.ctrl.ao_tecla("delete")
    assert not d.entidades


def test_escape_cancela_e_repetir_comando_com_enter(pan):
    pan.campo_passo.setText("0")
    pan.comando("LINHA")
    pan.canvas.clicar_em(1, 1)
    pan.canvas.ctrl.ao_cancelar()
    assert not pan.sessao.ativo and not pan.desenho.entidades
    pan.comando("CIRCULO")
    pan.ctrl.ao_cancelar()
    pan.canvas.clicar_em(0, 0, botao=3)                               # Enter sem comando repete o último (CIRCULO)
    assert pan.sessao.ativo and "Centro" in pan.sessao.prompt.texto


def test_zoom_pan_e_extensao(pan):
    pan.desenho.linha((0, 0), (100, 50))
    pan.canvas.zoom_extensao()
    e1 = pan.canvas.escala
    xl = pan.canvas.ax.get_xlim()
    assert xl[0] < 0 < 100 < xl[1]
    pan.canvas.zoom_em(50, 25, 2.0)
    assert pan.canvas.escala == pytest.approx(e1 * 2) and pan.canvas.centro == pytest.approx((50.0, 25.0))
    pan.canvas.zoom_em(0, 0, 2.0)                                     # o ponto (0, 0) fica fixo na tela
    assert pan.canvas.centro == pytest.approx((25.0, 12.5))
    c0 = pan.canvas.centro
    pan.canvas.pan_por(100, 0)
    assert pan.canvas.centro[0] == pytest.approx(c0[0] - 100 / pan.canvas.escala)


def test_camadas_pela_interface(pan):
    pan.nova_nome.setText("EIXOS")
    pan.nova_cor.setCurrentIndex(0)
    pan.nova_camada()
    assert "EIXOS" in pan.desenho.camadas and pan.desenho.camada_ativa == "EIXOS" and pan.desenho.camadas["EIXOS"].cor == 1
    pan.chk_snap.setChecked(False)
    pan.campo_passo.setText("0")
    pan.comando("L")
    clicar(pan, (0, 0), (3, 0))
    pan.canvas.clicar_em(0, 0, botao=3)
    assert pan.desenho.entidades[1].camada == "EIXOS"
    linha = [pan.tab_camadas.item(i, 3).text() for i in range(pan.tab_camadas.rowCount())].index("EIXOS")
    pan.tab_camadas.item(linha, 2).setCheckState(__import__("PySide6.QtCore", fromlist=["Qt"]).Qt.Checked)   # trava
    assert pan.desenho.camadas["EIXOS"].travada
    pan.sessao.sel = {1}
    pan.comando("APAGAR")
    assert 1 in pan.desenho.entidades and "editável" in pan.log.toPlainText()
    pan.nova_nome.setText("EIXOS")
    pan.nova_camada()
    assert "já existe" in pan.log.toPlainText()


def test_dxf_abrir_e_salvar(pan, tmp_path):
    d = Desenho()
    d.retangulo((0, 0), (4, 3))
    d.circulo((2, 1.5), 1)
    d.texto((0, 4), "Sala", 0.3)
    f = str(tmp_path / "a.dxf")
    exportar_dxf(d, f)
    pan.abrir_dxf(f)
    assert len(pan.desenho.entidades) == 3 and "DXF importado" in pan.log.toPlainText()
    pan.salvar_dxf(str(tmp_path / "b.dxf"))
    assert (tmp_path / "b.dxf").stat().st_size > 500
    pan.exportar_imagem(str(tmp_path / "i.png"))
    assert (tmp_path / "i.png").stat().st_size > 1000


def test_projeto_ida_e_volta_e_desfazer_pela_interface(pan):
    pan.desenho.linha((0, 0), (1, 1))
    dados = pan.para_dict()
    pan2 = PainelDesenho2D()
    pan2.de_dict(dados)
    assert len(pan2.desenho.entidades) == 1
    pan2.comando("DESFAZER")                                          # nada a desfazer no desenho recém-carregado
    assert "Nada para desfazer" in pan2.log.toPlainText()
    pan.de_dict(None)
    assert not pan.desenho.entidades


def test_previa_do_comando_aparece_sem_alterar_o_desenho(pan):
    pan.chk_snap.setChecked(False)
    pan.campo_passo.setText("0")
    pan.comando("LINHA")
    pan.canvas.clicar_em(0, 0)
    p, tipo, _ = pan.canvas.mover_para(3.0, 4.0)
    assert p == (3.0, 4.0) and tipo is None and not pan.desenho.entidades
    assert "x = 3.000" in pan.rotulo_coord.text()
    pan.canvas.mover_para(1, 1, janela_de=(0, 0))                    # desenhar a janela elástica não quebra

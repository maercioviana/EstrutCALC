import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt
from estrutcalc.core.calculo import AVISO
from estrutcalc.ui.janela import JanelaPrincipal

MENUS = ["Arquivo", "Editar", "Lançamento", "Cálculos avulsos", "Modelo", "Cargas", "Calcular", "Resultados", "Relatório", "Fundações", "Escada e reservatório", "Edifício", "Desenho 2D", "Ver", "Ajuda"]


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal(interativo=False)
    qtbot.addWidget(j)
    j.mostrar(j.vista_planta)
    j.show()
    return j


def test_menus(janela):
    titulos = [a.text().replace("&", "") for a in janela.menuBar().actions()]
    assert titulos == MENUS


def test_aviso_fixo_visivel(janela):
    assert janela.rotulo_aviso.text() == AVISO
    assert janela.rotulo_aviso.isVisible()


def test_calcular_projeto_padrao(janela):
    janela.calcular()
    texto = janela.painel_resultados.toPlainText()
    assert "NBR 6118:2023" in texto
    assert "Cisalhamento" in texto
    assert janela.ultimo_resultado is not None


def test_vao_zero_mostra_erro_e_janela_continua(janela):
    janela.campo_vaos.setText("0")
    janela.calcular()
    assert janela.isVisible()
    assert "maior que zero" in janela.painel_resultados.toPlainText()
    assert janela.ultimo_resultado is None


def test_vao_nao_numerico(janela):
    janela.campo_vaos.setText("abc")
    janela.calcular()
    assert "vão" in janela.painel_resultados.toPlainText().lower()


def test_abrir_arquivo_corrompido_preserva_projeto(janela, tmp_path):
    f = tmp_path / "ruim.ecalc"
    f.write_text("lixo", encoding="utf-8")
    nome = janela.projeto.nome
    janela.abrir_projeto(str(f))
    assert janela.projeto.nome == nome
    assert "não é um projeto" in janela.painel_resultados.toPlainText()


def test_salvar_e_abrir(janela, tmp_path):
    f = tmp_path / "a.ecalc"
    janela.campo_vaos.setText("4; 5")
    janela.salvar_projeto(str(f))
    janela.campo_vaos.setText("3")
    janela.abrir_projeto(str(f))
    assert janela.campo_vaos.text() == "4; 5"


def test_desfazer_edicao(janela):
    janela.campo_fck.setValue(30)
    janela.campo_fck.editingFinished.emit()
    assert janela.projeto.fck_MPa == 30
    janela.pilha_desfazer.undo()
    assert janela.projeto.fck_MPa == 25
    assert janela.campo_fck.value() == 25


def test_tema_escuro_alterna(janela):
    janela.definir_tema("escuro")
    janela.definir_tema("claro")


# ---------- fase 1b: desenho com o mouse ----------
from PySide6.QtTest import QTest


def _clicar(janela, x):
    ed = janela.vista_planta
    QTest.mouseClick(ed.viewport(), Qt.MouseButton.LeftButton, pos=ed.pos_de(x))


def test_ferramentas_exclusivas(janela):
    nomes = [a.data() for a in janela.grupo_ferramentas.actions()]
    assert nomes == ["selecionar", "viga", "articulado", "engaste", "pontual", "distribuida", "apagar"]
    janela.acao_ferramenta["engaste"].trigger()
    assert janela.vista_planta.ferramenta == "engaste"
    assert janela.acao_ferramenta["engaste"].isChecked()
    assert not janela.acao_ferramenta["selecionar"].isChecked()


def test_desenhar_apoio_atualiza_projeto_formulario_e_desfaz(janela):
    janela.mostrar(janela.vista_planta)
    janela.acao_ferramenta["articulado"].trigger()
    _clicar(janela, 2.5)
    assert len(janela.projeto.viga.apoios) == 3
    assert janela.campo_vaos.text() == "2.5; 2.5"
    janela.pilha_desfazer.undo()
    assert len(janela.projeto.viga.apoios) == 2
    assert janela.campo_vaos.text() == "5"


def test_carga_desenhada_usa_valor_e_tipo_da_barra(janela):
    janela.acao_ferramenta["pontual"].trigger()
    janela.campo_valor_desenho.setValue(30)
    janela.combo_tipo_carga.setCurrentIndex(1)  # q
    _clicar(janela, 2.5)
    c = janela.projeto.viga.pontuais[0]
    assert (c.x, c.P, c.tipo) == (2.5, 30e3, "q")
    janela.calcular()
    assert janela.ultimo_resultado is not None


def test_apagar_todos_os_apoios_mostra_erro_sem_fechar(janela):
    janela.acao_ferramenta["apagar"].trigger()
    _clicar(janela, 0.0)
    _clicar(janela, 5.0)
    assert janela.projeto.viga.apoios == []
    janela.calcular()
    assert janela.isVisible()
    assert "instável" in janela.painel_resultados.toPlainText()


def test_mudar_vaos_preserva_cargas_que_cabem(janela):
    janela.acao_ferramenta["pontual"].trigger()
    _clicar(janela, 1.0)
    _clicar(janela, 4.5)
    janela.campo_vaos.setText("4")
    janela.campo_vaos.editingFinished.emit()
    xs = [c.x for c in janela.projeto.viga.pontuais]
    assert xs == [1.0]
    assert janela.projeto.viga.comprimento == 4.0

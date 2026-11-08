import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from estrutcalc.core.calculo import AVISO
from estrutcalc.ui.janela import JanelaPrincipal

MENUS = ["Arquivo", "Editar", "Modelo", "Cargas", "Calcular", "Resultados", "Relatório", "Ver", "Ajuda"]


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal(interativo=False)
    qtbot.addWidget(j)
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

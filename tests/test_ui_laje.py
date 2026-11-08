import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import json

import pytest
from dataclasses import replace
from estrutcalc.core.calculo import projeto_padrao
from estrutcalc.io.projeto import abrir, salvar
from estrutcalc.ui.janela import JanelaPrincipal


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal(interativo=False)
    qtbot.addWidget(j)
    j.show()
    return j


def test_aba_laje_existe(janela):
    titulos = [janela.abas.tabText(i) for i in range(janela.abas.count())]
    assert "Laje" in titulos


def test_calcular_laje_preenche_resultados(janela):
    janela.calcular_laje()
    texto = janela.painel_resultados.toPlainText()
    assert "Flexão – direção x" in texto and "NBR 6118:2023" in texto
    assert janela.ultimo_resultado_laje is not None


def test_f5_contextual_calcula_a_laje_quando_a_aba_esta_ativa(janela):
    janela.abas.setCurrentWidget(janela.painel_laje)
    janela.calcular()
    assert janela.ultimo_resultado_laje is not None
    assert janela.ultimo_resultado is None


def test_borda_engastada_gera_armadura_negativa(janela):
    janela.painel_laje.combos_borda["x0"].setCurrentText("engastada")
    janela.calcular_laje()
    assert "negativa" in janela.painel_resultados.toPlainText()


def test_salvar_e_abrir_restaura_a_laje(janela, tmp_path):
    f = tmp_path / "p.ecalc"
    janela.painel_laje.campo_ly.setValue(6.5)
    janela.salvar_projeto(str(f))
    janela.painel_laje.campo_ly.setValue(3.0)
    janela.abrir_projeto(str(f))
    assert janela.painel_laje.campo_ly.value() == 6.5
    assert not janela.pilha_desfazer.canUndo()  # abrir não deixa edição fantasma na pilha


def test_arquivo_da_fase_1_sem_laje_abre(janela, tmp_path):
    f = tmp_path / "antigo.ecalc"
    salvar(projeto_padrao(), str(f))
    dados = json.loads(f.read_text(encoding="utf-8"))
    dados.pop("laje", None)
    f.write_text(json.dumps(dados), encoding="utf-8")
    janela.painel_laje.campo_ly.setValue(7.0)
    janela.abrir_projeto(str(f))
    assert janela.painel_laje.campo_ly.value() == 7.0  # sem laje no arquivo: painel não muda


def test_projeto_guarda_laje_opcional(tmp_path):
    p = replace(projeto_padrao(), laje={"lx": 3.0, "ly": 4.0})
    f = tmp_path / "x.ecalc"
    salvar(p, str(f))
    assert abrir(str(f)).laje == {"lx": 3.0, "ly": 4.0}
    assert abrir(str(f)).viga == p.viga


def test_gerar_relatorio_da_laje(janela, tmp_path):
    f = tmp_path / "laje.pdf"
    janela.gerar_relatorio_laje(str(f))
    assert f.exists() and f.stat().st_size > 2048

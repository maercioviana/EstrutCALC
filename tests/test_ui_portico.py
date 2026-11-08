import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import json
from dataclasses import replace

import pytest
from estrutcalc.core.calculo import projeto_padrao
from estrutcalc.io.projeto import abrir, salvar
from estrutcalc.ui.janela import JanelaPrincipal


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal(interativo=False)
    qtbot.addWidget(j)
    j.show()
    return j


def test_aba_portico_existe(janela):
    assert "Pórtico" in [janela.abas.tabText(i) for i in range(janela.abas.count())]


def test_calcular_portico_preenche_resultados(janela):
    janela.calcular_portico()
    texto = janela.painel_resultados.toPlainText()
    assert "Viga V1-1" in texto and "Pilar P1-1" in texto and "NBR 6118:2023" in texto
    assert janela.ultimo_resultado_portico is not None


def test_f5_contextual_no_portico(janela):
    janela.abas.setCurrentWidget(janela.painel_portico)
    janela.calcular()
    assert janela.ultimo_resultado_portico is not None
    assert janela.ultimo_resultado is None and janela.ultimo_resultado_pilar is None


def test_vao_invalido_mostra_erro_sem_fechar(janela):
    janela.painel_portico.campo_vaos.setText("4; abc")
    janela.calcular_portico()
    assert janela.isVisible()
    assert "vão" in janela.painel_resultados.toPlainText().lower()
    assert janela.ultimo_resultado_portico is None


def test_vao_zero(janela):
    janela.painel_portico.campo_vaos.setText("0")
    janela.calcular_portico()
    assert "maior" in janela.painel_resultados.toPlainText()


def test_seletor_de_visualizacao_lista_combinacoes(janela):
    janela.calcular_portico()
    itens = [janela.painel_portico.combo_vista.itemText(i) for i in range(janela.painel_portico.combo_vista.count())]
    assert "Envoltória de momentos (ELU)" in itens and any("1,4g+1,4q" in t for t in itens)
    janela.painel_portico.combo_vista.setCurrentIndex(1)  # redesenha sem erro


def test_salvar_e_abrir_restaura_o_portico(janela, tmp_path):
    f = tmp_path / "p.ecalc"
    janela.painel_portico.campo_vaos.setText("6; 4; 3")
    janela.salvar_projeto(str(f))
    janela.painel_portico.campo_vaos.setText("2")
    janela.abrir_projeto(str(f))
    assert janela.painel_portico.campo_vaos.text() == "6; 4; 3"


def test_arquivo_sem_portico_abre(janela, tmp_path):
    f = tmp_path / "antigo.ecalc"
    salvar(projeto_padrao(), str(f))
    dados = json.loads(f.read_text(encoding="utf-8"))
    for k in ("laje", "pilar", "portico"):
        dados.pop(k, None)
    f.write_text(json.dumps(dados), encoding="utf-8")
    janela.painel_portico.campo_vaos.setText("7")
    janela.abrir_projeto(str(f))
    assert janela.painel_portico.campo_vaos.text() == "7"


def test_projeto_guarda_portico_opcional(tmp_path):
    p = replace(projeto_padrao(), portico={"vaos": [3.0]})
    f = tmp_path / "x.ecalc"
    salvar(p, str(f))
    assert abrir(str(f)).portico == {"vaos": [3.0]}


def test_gerar_relatorio_do_portico(janela, tmp_path):
    f = tmp_path / "portico.pdf"
    janela.gerar_relatorio_portico(str(f))
    assert f.exists() and f.stat().st_size > 4096

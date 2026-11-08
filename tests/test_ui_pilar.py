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


def test_aba_pilar_existe(janela):
    assert "Pilar" in [janela.abas.tabText(i) for i in range(janela.abas.count())]


def test_calcular_pilar_preenche_resultados(janela):
    janela.calcular_pilar()
    texto = janela.painel_resultados.toPlainText()
    assert "Armadura adotada" in texto and "NBR 6118:2023" in texto
    assert janela.ultimo_resultado_pilar is not None and janela.ultimo_resultado_pilar.barras


def test_f5_contextual_no_pilar(janela):
    janela.abas.setCurrentWidget(janela.painel_pilar)
    janela.calcular()
    assert janela.ultimo_resultado_pilar is not None
    assert janela.ultimo_resultado is None and janela.ultimo_resultado_laje is None


def test_forca_normal_zero_mostra_erro_sem_fechar(janela):
    janela.painel_pilar.campo_nk.setValue(0)
    janela.calcular_pilar()
    assert janela.isVisible()
    assert "compressão" in janela.painel_resultados.toPlainText()
    assert janela.ultimo_resultado_pilar is None


def test_lambda_acima_de_90_aparece_no_painel(janela):
    janela.painel_pilar.campo_le_h.setValue(15.0)
    janela.calcular_pilar()
    assert "λ > 90" in janela.painel_resultados.toPlainText()


def test_salvar_e_abrir_restaura_o_pilar(janela, tmp_path):
    f = tmp_path / "p.ecalc"
    janela.painel_pilar.campo_h.setValue(55.0)
    janela.salvar_projeto(str(f))
    janela.painel_pilar.campo_h.setValue(30.0)
    janela.abrir_projeto(str(f))
    assert janela.painel_pilar.campo_h.value() == 55.0
    assert not janela.pilha_desfazer.canUndo()


def test_arquivo_sem_pilar_abre_sem_mexer_no_painel(janela, tmp_path):
    f = tmp_path / "antigo.ecalc"
    salvar(projeto_padrao(), str(f))
    dados = json.loads(f.read_text(encoding="utf-8"))
    dados.pop("pilar", None)
    dados.pop("laje", None)
    f.write_text(json.dumps(dados), encoding="utf-8")
    janela.painel_pilar.campo_h.setValue(70.0)
    janela.abrir_projeto(str(f))
    assert janela.painel_pilar.campo_h.value() == 70.0


def test_projeto_guarda_pilar_opcional(tmp_path):
    p = replace(projeto_padrao(), pilar={"b": 0.3})
    f = tmp_path / "x.ecalc"
    salvar(p, str(f))
    assert abrir(str(f)).pilar == {"b": 0.3}


def test_gerar_relatorio_do_pilar(janela, tmp_path):
    f = tmp_path / "pilar.pdf"
    janela.gerar_relatorio_pilar(str(f))
    assert f.exists() and f.stat().st_size > 2048

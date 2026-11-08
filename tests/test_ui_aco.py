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


def test_aba_aco_existe(janela):
    assert "Aço" in [janela.abas.tabText(i) for i in range(janela.abas.count())]


def test_calcular_aco_preenche_resultados(janela):
    janela.calcular_aco()
    texto = janela.painel_resultados.toPlainText()
    assert "Momento resistente Mx,Rd" in texto and "NBR 8800" in texto
    assert janela.ultimo_resultado_aco is not None


def test_f5_contextual_no_aco(janela):
    janela.abas.setCurrentWidget(janela.painel_aco)
    janela.calcular()
    assert janela.ultimo_resultado_aco is not None
    assert janela.ultimo_resultado is None and janela.ultimo_resultado_portico is None


def test_assistente_de_viga_biapoiada_preenche_esforcos(janela):
    pa = janela.painel_aco
    pa.campo_vao.setValue(6.0)
    pa.campo_g_viga.setValue(10.0)
    pa.campo_q_viga.setValue(5.0)
    pa.preencher_viga_biapoiada()
    qd = 1.4 * 15.0
    assert pa.campo_mx.value() == pytest.approx(qd * 36 / 8)
    assert pa.campo_vsd.value() == pytest.approx(qd * 6 / 2)
    assert pa.campo_lb.value() == pytest.approx(6.0)
    assert pa.campo_nsd.value() == 0


def test_aco_predefinido_atualiza_fy_fu(janela):
    pa = janela.painel_aco
    pa.combo_aco.setCurrentText("ASTM A572 Gr.50")
    assert (pa.campo_fy.value(), pa.campo_fu.value()) == (345.0, 450.0)


def test_dimensao_invalida_mostra_erro_sem_fechar(janela):
    janela.painel_aco.campo_bf.setValue(50.0)
    janela.painel_aco.campo_tw.setValue(80.0)    # alma mais larga que a mesa
    janela.calcular_aco()
    assert janela.isVisible()
    assert "alma" in janela.painel_resultados.toPlainText()
    assert janela.ultimo_resultado_aco is None


def test_salvar_e_abrir_restaura_o_aco(janela, tmp_path):
    f = tmp_path / "p.ecalc"
    janela.painel_aco.campo_d.setValue(550.0)
    janela.salvar_projeto(str(f))
    janela.painel_aco.campo_d.setValue(300.0)
    janela.abrir_projeto(str(f))
    assert janela.painel_aco.campo_d.value() == 550.0


def test_arquivo_sem_aco_abre(janela, tmp_path):
    f = tmp_path / "antigo.ecalc"
    salvar(projeto_padrao(), str(f))
    dados = json.loads(f.read_text(encoding="utf-8"))
    for k in ("laje", "pilar", "portico", "barra_aco"):
        dados.pop(k, None)
    f.write_text(json.dumps(dados), encoding="utf-8")
    janela.painel_aco.campo_d.setValue(777.0)
    janela.abrir_projeto(str(f))
    assert janela.painel_aco.campo_d.value() == 777.0


def test_projeto_guarda_aco_opcional(tmp_path):
    p = replace(projeto_padrao(), barra_aco={"d": 0.3})
    f = tmp_path / "x.ecalc"
    salvar(p, str(f))
    assert abrir(str(f)).barra_aco == {"d": 0.3}


def test_gerar_relatorio_do_aco(janela, tmp_path):
    f = tmp_path / "aco.pdf"
    janela.gerar_relatorio_aco(str(f))
    assert f.exists() and f.stat().st_size > 2048

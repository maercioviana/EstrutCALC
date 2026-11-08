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


def test_aba_madeira_existe(janela):
    assert "Madeira" in [janela.abas.tabText(i) for i in range(janela.abas.count())]


def test_calcular_madeira_mostra_edicao_de_origem(janela):
    janela.calcular_madeira()
    texto = janela.painel_resultados.toPlainText()
    assert "7190-1:2022" in texto and "7190:1997" in texto
    assert janela.ultimo_resultado_madeira is not None


def test_f5_contextual_na_madeira(janela):
    janela.abas.setCurrentWidget(janela.painel_madeira)
    janela.calcular()
    assert janela.ultimo_resultado_madeira is not None and janela.ultimo_resultado_aco is None


def test_kmod_atualiza_com_o_carregamento(janela):
    pm = janela.painel_madeira
    pm.combo_carga.setCurrentText("permanente")
    assert pm.rotulo_kmod.text() == "0.60"
    pm.combo_carga.setCurrentText("longa duração")
    assert pm.rotulo_kmod.text() == "0.70"


def test_classe_predefinida_preenche_propriedades(janela):
    pm = janela.painel_madeira
    pm.combo_classe.setCurrentText("C40 (dicotiledônea)")
    assert (pm.campo_fc0k.value(), pm.campo_fv0k.value(), pm.campo_ec0m.value()) == (40.0, 6.0, 19500.0)


def test_assistente_usa_gama_q_1_5_da_2022(janela):
    pm = janela.painel_madeira
    pm.campo_vao.setValue(4.0)
    pm.campo_g.setValue(2.0)
    pm.campo_q.setValue(1.0)
    pm.preencher_viga_biapoiada()
    qd = 1.4 * 2.0 + 1.5 * 1.0
    assert pm.campo_mx.value() == pytest.approx(qd * 16 / 8)
    assert pm.campo_vd.value() == pytest.approx(qd * 4 / 2)
    assert pm.ler().q_servico == pytest.approx((2.0 + 0.3) * 1e3)


def test_dimensao_invalida_mostra_erro(janela):
    janela.painel_madeira.campo_fc0k.setValue(1.0)
    janela.painel_madeira.campo_l0x.setValue(0.05)
    janela.painel_madeira.campo_nd.setValue(10.0)
    janela.calcular_madeira()                 # entradas extremas: não derruba
    assert janela.isVisible()


def test_salvar_e_abrir_restaura_a_madeira(janela, tmp_path):
    f = tmp_path / "p.ecalc"
    janela.painel_madeira.campo_h.setValue(25.0)
    janela.salvar_projeto(str(f))
    janela.painel_madeira.campo_h.setValue(15.0)
    janela.abrir_projeto(str(f))
    assert janela.painel_madeira.campo_h.value() == 25.0


def test_arquivo_sem_madeira_abre(janela, tmp_path):
    f = tmp_path / "antigo.ecalc"
    salvar(projeto_padrao(), str(f))
    dados = json.loads(f.read_text(encoding="utf-8"))
    for k in ("laje", "pilar", "portico", "barra_aco", "barra_madeira"):
        dados.pop(k, None)
    f.write_text(json.dumps(dados), encoding="utf-8")
    janela.painel_madeira.campo_h.setValue(33.0)
    janela.abrir_projeto(str(f))
    assert janela.painel_madeira.campo_h.value() == 33.0


def test_projeto_guarda_madeira_opcional(tmp_path):
    p = replace(projeto_padrao(), barra_madeira={"b": 0.1})
    f = tmp_path / "x.ecalc"
    salvar(p, str(f))
    assert abrir(str(f)).barra_madeira == {"b": 0.1}


def test_gerar_relatorio_da_madeira(janela, tmp_path):
    f = tmp_path / "madeira.pdf"
    janela.gerar_relatorio_madeira(str(f))
    assert f.exists() and f.stat().st_size > 2048

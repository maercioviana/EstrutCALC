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


def test_aba_alvenaria_existe(janela):
    assert "Alvenaria" in [janela.abas.tabText(i) for i in range(janela.abas.count())]


def test_calcular_alvenaria_mostra_etiquetas(janela):
    janela.calcular_alvenaria()
    texto = janela.painel_resultados.toPlainText()
    assert "NBR 16868-1:2020" in texto and "confirmado" in texto and "conferir" in texto
    assert janela.ultimo_resultado_alvenaria is not None


def test_f5_contextual_na_alvenaria(janela):
    janela.abas.setCurrentWidget(janela.painel_alvenaria)
    janela.calcular()
    assert janela.ultimo_resultado_alvenaria is not None and janela.ultimo_resultado_madeira is None


def test_parede_armada_mostra_armadura(janela):
    pa = janela.painel_alvenaria
    pa.campo_armada.setChecked(True)
    pa.campo_L.setValue(4.0)
    pa.campo_d.setValue(3.6)
    pa.campo_md.setValue(400.0)
    pa.campo_nd.setValue(200.0)
    janela.calcular_alvenaria()
    assert "Armadura calculada" in janela.painel_resultados.toPlainText()


def test_fbk_fora_da_tabela_mostra_erro_sem_fechar(janela):
    janela.painel_alvenaria.campo_fbk.setValue(30.0)
    janela.calcular_alvenaria()
    assert janela.isVisible() and "fbk" in janela.painel_resultados.toPlainText()
    assert janela.ultimo_resultado_alvenaria is None


def test_salvar_e_abrir_restaura_a_alvenaria(janela, tmp_path):
    f = tmp_path / "p.ecalc"
    janela.painel_alvenaria.campo_L.setValue(5.5)
    janela.salvar_projeto(str(f))
    janela.painel_alvenaria.campo_L.setValue(1.0)
    janela.abrir_projeto(str(f))
    assert janela.painel_alvenaria.campo_L.value() == 5.5


def test_arquivo_sem_alvenaria_abre(janela, tmp_path):
    f = tmp_path / "antigo.ecalc"
    salvar(projeto_padrao(), str(f))
    dados = json.loads(f.read_text(encoding="utf-8"))
    for k in ("laje", "pilar", "portico", "barra_aco", "barra_madeira", "parede_alvenaria"):
        dados.pop(k, None)
    f.write_text(json.dumps(dados), encoding="utf-8")
    janela.painel_alvenaria.campo_L.setValue(9.0)
    janela.abrir_projeto(str(f))
    assert janela.painel_alvenaria.campo_L.value() == 9.0


def test_projeto_guarda_alvenaria_opcional(tmp_path):
    p = replace(projeto_padrao(), parede_alvenaria={"L": 3.0})
    f = tmp_path / "x.ecalc"
    salvar(p, str(f))
    assert abrir(str(f)).parede_alvenaria == {"L": 3.0}


def test_gerar_relatorio_da_alvenaria(janela, tmp_path):
    f = tmp_path / "alv.pdf"
    janela.gerar_relatorio_alvenaria(str(f))
    assert f.exists() and f.stat().st_size > 2048

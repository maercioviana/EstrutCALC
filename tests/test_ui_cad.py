import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import json

import pytest
from estrutcalc.ui.janela import JanelaPrincipal


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal(interativo=False)
    qtbot.addWidget(j)
    j.show()
    j.painel_edificio.gerar()                     # o programa abre em branco; estes testes partem de uma grade
    return j


def _menu(j, nome):
    return next(m for m in j.menuBar().actions() if m.text().replace("&", "") == nome).menu()


def test_aba_e_menus(janela):
    abas = list(janela.titulos_abas.values())
    assert "Desenho 2D" in abas and len(_menu(janela, "Desenho 2D").actions()) == 3
    nomes = [a.text() for a in _menu(janela, "Edifício").actions()]
    assert "Enviar planta do pavimento ao Desenho 2D" in nomes and "Converter Desenho 2D em pavimento" in nomes


def test_enviar_planta_ao_desenho_e_voltar(janela, tmp_path):
    assert janela.enviar_planta_ao_desenho()
    d = janela.painel_desenho.desenho
    assert sum(e.camada == "PILARES" for e in d.entidades.values()) == 9 and janela.abas.currentWidget() is janela.painel_desenho
    # edita no CAD livre: apaga um pilar e uma viga e converte de volta
    janela.painel_desenho.sessao.sel = {e.id for e in d.entidades.values() if e.camada == "VIGAS"}
    janela.painel_desenho.comando("APAGAR")
    assert not any(e.camada == "VIGAS" for e in d.entidades.values())
    janela.painel_desenho.sessao.sel = set()
    assert janela.converter_desenho_em_pavimento()
    assert len(janela.painel_edificio.ler().pilares) == 9 and len(janela.painel_edificio.ler().vigas) == 0
    assert janela.abas.currentWidget() is janela.painel_edificio


def test_converter_sem_pilares_avisa(janela):
    msgs = []
    janela.mostrar_erro = msgs.append
    janela.painel_desenho.de_dict(None)
    assert janela.converter_desenho_em_pavimento() is False and "não tem pilares" in msgs[0]


def test_exportar_planta_dxf(janela, tmp_path):
    assert janela.exportar_planta_dxf(str(tmp_path / "p.dxf"))
    assert (tmp_path / "p.dxf").stat().st_size > 2000


def test_desenho_salva_e_abre_no_ecalc(janela, tmp_path):
    pan = janela.painel_desenho
    pan.chk_snap.setChecked(False)
    pan.campo_passo.setText("0")
    pan.comando("L")
    pan.canvas.clicar_em(0, 0)
    pan.canvas.clicar_em(7, 0)
    pan.canvas.clicar_em(0, 0, botao=3)
    f = str(tmp_path / "p.ecalc")
    janela.salvar_projeto(f)
    pan.de_dict(None)
    assert not pan.desenho.entidades
    janela.abrir_projeto(f)
    assert len(janela.painel_desenho.desenho.entidades) == 1


def test_projeto_antigo_sem_desenho2d_abre(janela, tmp_path):
    f = tmp_path / "p.ecalc"
    janela.salvar_projeto(str(f))
    dados = json.loads(f.read_text(encoding="utf-8"))
    dados.pop("desenho2d")
    f.write_text(json.dumps(dados), encoding="utf-8")
    janela.painel_desenho.desenho.linha((0, 0), (1, 1))
    janela.abrir_projeto(str(f))
    assert not janela.painel_desenho.desenho.entidades


def test_f5_no_desenho_nao_quebra(janela):
    janela.mostrar(janela.painel_desenho)
    janela.calcular()

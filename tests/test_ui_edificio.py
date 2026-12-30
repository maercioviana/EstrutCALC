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
    j.painel_edificio.campo_npav.setValue(2)                      # testes mais rápidos
    j.painel_edificio.gerar()                       # o programa abre em branco; estes testes partem de uma grade
    return j


def _menu(j, nome):
    return next(m for m in j.menuBar().actions() if m.text().replace("&", "") == nome).menu()


def test_aba_e_menu(janela):
    abas = list(janela.titulos_abas.values())
    assert "Edifício" in abas and len(_menu(janela, "Edifício").actions()) == 8      # com o separador e "Editar barras…"


def test_calcula_e_mostra_resultados(janela):
    r = janela.calcular_edificio_ui()
    assert r is not None and janela.painel_edificio.tab_res.rowCount() == len(r.elementos) > 0
    assert janela.painel_edificio.tab_fund.rowCount() == len(r.fundacoes)
    assert "Fundações sugeridas" in janela.painel_resultados.toHtml() or "Equilíbrio" in janela.painel_resultados.toHtml()


def test_f5_na_aba_edificio(janela):
    janela.mostrar(janela.painel_edificio)
    janela.calcular()
    assert janela.resultado_edificio is not None


def test_detalhe_do_elemento_e_da_fundacao(janela):
    janela.calcular_edificio_ui()
    janela.painel_edificio.elemento_selecionado.emit("P5@1")
    assert "Esbeltez" in janela.painel_resultados.toHtml() or "Armadura" in janela.painel_resultados.toHtml()
    janela.painel_edificio.elemento_selecionado.emit("fund:0")
    assert janela.painel_resultados.toHtml()


def test_memoria_e_isometrica(janela, tmp_path):
    assert janela.gerar_relatorio_edificio(str(tmp_path / "e.pdf"))
    assert (tmp_path / "e.pdf").read_bytes()[:4] == b"%PDF" and (tmp_path / "e.pdf").stat().st_size > 5000
    for ext in ("png", "pdf", "svg"):
        assert janela.exportar_isometrica(str(tmp_path / f"i.{ext}"))
        assert (tmp_path / f"i.{ext}").stat().st_size > 1000


def test_exportar_isometrica_sem_pilares_avisa(janela, tmp_path):
    janela.painel_edificio.ed.pilares.clear()
    msgs = []
    janela.mostrar_erro = msgs.append
    assert janela.exportar_isometrica(str(tmp_path / "x.png")) is False and "não tem pilares" in msgs[0]


def test_materiais_incluem_o_edificio(janela, tmp_path):
    janela.calcular_edificio_ui()
    nomes = [e.nome for e in janela.elementos_calculados()]
    assert "Pav 1 — vigas" in nomes and "Pav 2 — pilares" in nomes
    assert janela.exportar_materiais(str(tmp_path / "m.xlsx"), "xlsx") and janela.exportar_materiais(str(tmp_path / "m.pdf"), "pdf")


def test_erro_de_modelo_vai_para_a_tela(janela):
    janela.painel_edificio.ed.pilares.clear()
    msgs = []
    janela.mostrar_erro = msgs.append
    assert janela.calcular_edificio_ui() is None and "não tem pilares" in msgs[0]


def test_salvar_e_abrir_o_edificio(janela, tmp_path):
    janela.painel_edificio.campo_npav.setValue(7)
    janela.painel_edificio.ed.pilares[0].divisa = "x0"
    f = str(tmp_path / "p.ecalc")
    janela.salvar_projeto(f)
    janela.painel_edificio.campo_npav.setValue(3)
    janela.painel_edificio.ed.pilares[0].divisa = ""
    janela.abrir_projeto(f)
    ed = janela.painel_edificio.ler()
    assert ed.n_pavimentos == 7 and ed.pilares[0].divisa == "x0" and len(ed.vigas) == 12


def test_projeto_antigo_sem_edificio_abre_em_branco(janela, tmp_path):
    f = tmp_path / "p.ecalc"
    janela.salvar_projeto(str(f))
    dados = json.loads(f.read_text(encoding="utf-8"))
    dados.pop("edificio")
    f.write_text(json.dumps(dados), encoding="utf-8")
    janela.abrir_projeto(str(f))                                     # não sobra o edifício que estava aberto
    assert not janela.painel_edificio.ler().pilares

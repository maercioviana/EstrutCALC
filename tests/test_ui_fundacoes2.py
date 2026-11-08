import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import ezdxf
import pytest
from estrutcalc.ui.janela import JanelaPrincipal
from estrutcalc.ui.janela_fundacoes import TIPOS


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal(interativo=False)
    qtbot.addWidget(j)
    j.show()
    return j


def test_abas_e_menu(janela):
    abas = [janela.abas.tabText(i) for i in range(janela.abas.count())]
    for t in TIPOS.values():
        assert t.rotulo in abas
    menu = next(m for m in janela.menuBar().actions() if m.text().replace("&", "") == "Fundações").menu()
    assert len(menu.actions()) == 3 * sum(1 for t in TIPOS.values() if t.grupo == "fundacoes")


@pytest.mark.parametrize("tipo", list(TIPOS))
def test_calcula_exporta_e_memoria(janela, tmp_path, tipo):
    r = janela.calcular_fundacao(tipo)
    assert r is not None and r.ok
    assert janela.exportar_prancha_fundacao(tipo, str(tmp_path / "p.dxf"), "dxf")
    assert janela.exportar_prancha_fundacao(tipo, str(tmp_path / "p.pdf"), "pdf")
    assert janela.gerar_relatorio_fundacao(tipo, str(tmp_path / "m.pdf"))
    assert len(ezdxf.readfile(str(tmp_path / "p.dxf")).modelspace()) > 30
    assert (tmp_path / "p.pdf").read_bytes()[:4] == b"%PDF" and (tmp_path / "m.pdf").read_bytes()[:4] == b"%PDF"


def test_f5_em_aba_de_fundacao(janela):
    janela.abas.setCurrentWidget(janela.paineis_fund["radier"])
    janela.calcular()
    assert janela.resultados_fund["radier"] is not None


def test_materiais_incluem_fundacoes(janela, tmp_path):
    for t in TIPOS:
        janela.calcular_fundacao(t)
    tipos = {e.tipo for e in janela.elementos_calculados()}
    assert {"sapata corrida", "bloco sobre estacas", "sapata associada", "sapata de divisa", "radier", "escada", "reservatório"} <= tipos
    assert janela.exportar_materiais(str(tmp_path / "m.xlsx"), "xlsx")
    assert janela.exportar_materiais(str(tmp_path / "m.pdf"), "pdf")


def test_erro_do_calculo_vai_para_a_tela(janela):
    chamadas = []
    janela.mostrar_erro = chamadas.append
    janela.paineis_fund["bloco"].widgets["nk"].setValue(1e7 * 1e-3)
    assert janela.calcular_fundacao("bloco") is None and chamadas and "mais de 6" in chamadas[0]


def test_salvar_e_abrir_com_fundacoes(janela, tmp_path):
    janela.paineis_fund["radier"].widgets["nx"].setValue(4)
    f = str(tmp_path / "p.ecalc")
    janela.salvar_projeto(f)
    janela.paineis_fund["radier"].widgets["nx"].setValue(2)
    janela.abrir_projeto(f)
    assert janela.paineis_fund["radier"].ler().nx == 4


def test_projeto_antigo_sem_fundacoes_abre_com_padroes(janela, tmp_path):
    import json
    f = tmp_path / "p.ecalc"
    janela.salvar_projeto(str(f))
    dados = json.loads(f.read_text(encoding="utf-8"))
    dados.pop("fundacoes")
    f.write_text(json.dumps(dados), encoding="utf-8")
    janela.paineis_fund["radier"].widgets["nx"].setValue(7)
    janela.abrir_projeto(str(f))
    assert janela.paineis_fund["radier"].ler().nx == 3

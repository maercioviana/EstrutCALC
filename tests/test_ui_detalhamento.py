import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from openpyxl import load_workbook
from estrutcalc.ui.janela import JanelaPrincipal


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal(interativo=False)
    qtbot.addWidget(j)
    j.show()
    return j


def _acoes(j):
    return [a.text() for m in j.menuBar().actions() if m.text().replace("&", "") == "Relatório" for a in m.menu().actions()]


def test_menu_tem_pranchas_e_listas(janela):
    nomes = _acoes(janela)
    for esperado in ("Prancha da viga (DXF)…", "Prancha da viga (PDF)…", "Prancha do pilar (DXF)…", "Prancha da laje (PDF)…",
                     "Lista de materiais (PDF)…", "Lista de materiais (Excel)…", "Prancha da sapata (DXF)…"):
        assert esperado in nomes, esperado


def test_materiais_dos_calculados(janela):
    assert janela.elementos_calculados() == []
    janela.calcular_viga_atual()
    janela.calcular_pilar()
    els = janela.elementos_calculados()
    assert [e.tipo for e in els] == ["viga", "pilar"] and all(e.ferros for e in els)


def test_exporta_pranchas_e_listas(janela, tmp_path):
    for tipo in ("viga", "pilar", "laje"):
        for fmt in ("dxf", "pdf"):
            assert janela.exportar_prancha(tipo, str(tmp_path / f"{tipo}.{fmt}"), fmt)
            assert (tmp_path / f"{tipo}.{fmt}").stat().st_size > 1000
    janela.calcular_sapata_ui()
    janela.calcular_portico()
    assert len(janela.elementos_calculados()) > 5
    assert janela.exportar_materiais(str(tmp_path / "m.xlsx"), "xlsx", 0.05)
    assert janela.exportar_materiais(str(tmp_path / "m.pdf"), "pdf", 0.05)
    wb = load_workbook(str(tmp_path / "m.xlsx"))
    assert "Resumo" in wb.sheetnames and (tmp_path / "m.pdf").read_bytes()[:4] == b"%PDF"
    linha = next(c.row for c in wb["Resumo"]["A"] if c.value == "Perda (editável)")
    assert wb["Resumo"]["B" + str(linha)].value == pytest.approx(0.05)


def test_lista_sem_elementos_avisa(janela, tmp_path):
    chamadas = []
    janela.mostrar_erro = chamadas.append
    assert janela.exportar_materiais(str(tmp_path / "x.pdf"), "pdf") is False
    assert chamadas and "Calcule" in chamadas[0]

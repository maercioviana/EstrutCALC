import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import ezdxf
import pytest
from estrutcalc.core.sapata import Sapata
from estrutcalc.ui.janela import JanelaPrincipal
from estrutcalc.ui.painel_fundacoes import PainelFundacoes


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal(interativo=False)
    qtbot.addWidget(j)
    j.show()
    return j


def test_ler_escrever_ida_e_volta(qtbot):
    p = PainelFundacoes()
    qtbot.addWidget(p)
    s = Sapata(nome="S9", A=2.0, B=1.8, h=0.6, ap=0.4, bp=0.25, nk=1000e3, mkx=20e3, mky=30e3, hkx=5e3, hky=6e3,
               sigma_adm_MPa=0.3, prof=1.2, fck_MPa=30.0)
    p.escrever(s)
    lido = p.ler()
    for campo in ("nome", "A", "B", "h", "ap", "bp", "nk", "mkx", "mky", "hkx", "hky", "sigma_adm_MPa", "prof", "fck_MPa"):
        assert getattr(lido, campo) == pytest.approx(getattr(s, campo))
    p2 = PainelFundacoes()
    qtbot.addWidget(p2)
    p2.de_dict(p.para_dict())
    assert p2.ler() == lido


def test_tipo_unico_na_aba(qtbot):
    p = PainelFundacoes()
    qtbot.addWidget(p)
    assert p.combo_tipo.count() == 1 and p.combo_tipo.itemText(0) == "Sapata isolada"


def test_calcular_desenha_e_exporta(janela, tmp_path):
    janela.calcular_sapata_ui()
    assert janela.ultimo_resultado_sapata is not None and janela.ultimo_resultado_sapata.ok
    janela.exportar_prancha_sapata_dxf(str(tmp_path / "s.dxf"))
    janela.exportar_prancha_sapata_pdf(str(tmp_path / "s.pdf"))
    janela.gerar_relatorio_sapata(str(tmp_path / "m.pdf"))
    assert len(ezdxf.readfile(str(tmp_path / "s.dxf")).modelspace()) > 50
    assert (tmp_path / "s.pdf").read_bytes()[:4] == b"%PDF" and (tmp_path / "m.pdf").read_bytes()[:4] == b"%PDF"


def test_f5_na_aba_fundacoes_calcula(janela):
    janela.abas.setCurrentWidget(janela.painel_fundacoes)
    janela.calcular()
    assert janela.ultimo_resultado_sapata is not None


def test_salvar_e_abrir_projeto_com_sapata(janela, tmp_path):
    janela.painel_fundacoes.escrever(Sapata(nome="S7", nk=900e3))
    f = str(tmp_path / "p.ecalc")
    janela.salvar_projeto(f)
    janela.painel_fundacoes.escrever(Sapata())
    janela.abrir_projeto(f)
    assert janela.painel_fundacoes.ler().nome == "S7"
    assert janela.painel_fundacoes.ler().nk == pytest.approx(900e3)

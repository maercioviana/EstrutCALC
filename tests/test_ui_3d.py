import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from estrutcalc.ui.janela import JanelaPrincipal


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal(interativo=False)
    qtbot.addWidget(j)
    j.show()
    return j


def test_aba_3d_existe_e_comeca_vazia(janela):
    assert "3D" in [janela.abas.tabText(i) for i in range(janela.abas.count())]
    assert janela.cena == []


def test_montar_cena_so_com_o_portico(janela):
    janela.montar_cena_3d()
    assert len(janela.cena) == 15                      # 9 pilares + 6 vigas do pórtico padrão
    assert "15 elementos" in janela.painel_3d.rotulo_info.text()


def test_varios_modulos_nao_se_sobrepoem(janela):
    p3 = janela.painel_3d
    for nome in ("Pilar", "Laje", "Parede de alvenaria", "Barra de aço"):
        p3.caixas[nome].setChecked(True)
    janela.montar_cena_3d()
    por_cat = {}
    for e in janela.cena:
        por_cat.setdefault(e.categoria, []).append(e)
    assert {"pilar", "viga", "laje", "parede", "barra"} <= set(por_cat)
    laje = por_cat["laje"][0]
    parede = por_cat["parede"][0]
    # a laje (largura lx = 4 m em torno de p0) e a parede ficam em faixas de x distintas
    faixa_laje = (laje.p0[0] - laje.perfil[1] / 2, laje.p0[0] + laje.perfil[1] / 2)
    faixa_parede = (parede.p0[0] - parede.perfil[1] / 2, parede.p0[0] + parede.perfil[1] / 2)
    assert faixa_laje[1] <= faixa_parede[0] or faixa_parede[1] <= faixa_laje[0]


def test_ida_e_volta_ifc_pela_janela(janela, tmp_path):
    janela.montar_cena_3d()
    f = str(tmp_path / "a.ifc")
    janela.exportar_ifc(f)
    janela.limpar_cena_3d()
    assert janela.cena == []
    janela.importar_ifc(f)
    assert len(janela.cena) == 15


def test_exportar_e_importar_dxf_pela_janela(janela, tmp_path):
    janela.montar_cena_3d()
    for vista in ("elevacao", "planta", "3d"):
        janela.exportar_dxf(str(tmp_path / f"{vista}.dxf"), vista)
    janela.limpar_cena_3d()
    janela.importar_dxf(str(tmp_path / "elevacao.dxf"))
    assert len(janela.cena) == 15


def test_importacao_invalida_mostra_erro_e_preserva_a_cena(janela, tmp_path):
    janela.montar_cena_3d()
    ruim = tmp_path / "ruim.ifc"
    ruim.write_text("lixo", encoding="utf-8")
    janela.importar_ifc(str(ruim))
    assert len(janela.cena) == 15
    assert "IFC" in janela.painel_resultados.toPlainText()


def test_exportar_cena_vazia_avisa(janela, tmp_path):
    janela.exportar_ifc(str(tmp_path / "x.ifc"))
    assert not (tmp_path / "x.ifc").exists()
    assert "vazia" in janela.painel_resultados.toPlainText()

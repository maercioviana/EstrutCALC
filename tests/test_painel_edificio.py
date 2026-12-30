import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from estrutcalc.core import pavimento as pv
from estrutcalc.core.edificio_calculo import calcular_edificio
from estrutcalc.ui.painel_edificio import PainelEdificio


@pytest.fixture
def pan(qtbot):
    p = PainelEdificio()
    qtbot.addWidget(p)
    p.gerar()                                       # o programa abre em branco; estes testes partem de uma grade
    return p


def test_estado_inicial_tem_grade_e_tabelas(pan):
    assert len(pan.ed.pilares) == 9 and pan.tab_pilares.rowCount() == 9 and pan.tab_vigas.rowCount() == 12 and pan.tab_lajes.rowCount() == 4
    assert pan.tab_pilares.item(4, 0).text() == "P5" and pan.tab_vigas.item(0, 5).text() == "não"


def test_gerar_grade_substitui_o_pavimento(pan):
    pan.campo_vaos_x.setText("6; 6; 6")
    pan.campo_vaos_y.setText("5")
    pan.campo_alv.setChecked(True)
    pan.gerar()
    assert (len(pan.ed.pilares), len(pan.ed.vigas), len(pan.ed.lajes)) == (8, 10, 3) and "Grade gerada" in pan.rotulo_status.text()
    assert sum(v.alvenaria for v in pan.ed.vigas) == 8
    pan.campo_vaos_x.setText("5; x")
    pan.gerar()
    assert "não é um número" in pan.rotulo_status.text() and len(pan.ed.pilares) == 8          # mantém o anterior


def test_desenho_com_mouse_cria_o_mesmo_pavimento(pan):
    pan.ed.pilares, pan.ed.vigas, pan.ed.lajes = [], [], []
    pan._atualizar_tudo()
    pan.definir_ferramenta("Pilar")
    for x, y in ((0.02, 0.01), (5.02, -0.02), (4.98, 4.02), (0.01, 3.99)):
        pan.clicar(x, y)
    assert [(p.x, p.y) for p in pan.ed.pilares] == [(0.0, 0.0), (5.0, 0.0), (5.0, 4.0), (0.0, 4.0)]            # encaixe de 5 cm / alinhamento
    pan.definir_ferramenta("Viga")
    for a, b in (((0, 0), (5, 0)), ((5, 0), (5, 4)), ((5, 4), (0, 4)), ((0, 4), (0, 0))):
        pan.clicar(*a)
        pan.clicar(*b)
    assert len(pan.ed.vigas) == 4
    pan.definir_ferramenta("Laje")
    pan.clicar(0.1, 0.1)
    pan.clicar(4.9, 3.9)
    assert len(pan.ed.lajes) == 1 and (pan.ed.lajes[0].x0, pan.ed.lajes[0].x1, pan.ed.lajes[0].y0, pan.ed.lajes[0].y1) == (0.0, 5.0, 0.0, 4.0)
    ed = pan.ler()
    pv.validar(ed)
    ref = pv.gerar_grade([5.0], [4.0])
    assert len(ed.vigas) == len(ref.vigas) and len(ed.pilares) == len(ref.pilares)
    assert pan.tab_pilares.rowCount() == 4 and pan.tab_vigas.rowCount() == 4


def test_ferramentas_selecionar_e_apagar(pan):
    pan.definir_ferramenta("Selecionar")
    pan.clicar(5.0, 4.0)
    assert pan.selecao == "P5"
    pan.definir_ferramenta("Apagar")
    pan.clicar(5.0, 4.0)
    assert len(pan.ed.pilares) == 8 and len(pan.ed.vigas) == 8                      # os 4 vigas ligadas ao P5 saíram
    pan.clicar(40.0, 40.0)
    assert "Nada para apagar" in pan.rotulo_status.text()


def test_erros_de_desenho_viram_mensagem(pan):
    pan.definir_ferramenta("Viga")
    pan.clicar(2.5, 2.0)
    assert "Clique sobre um pilar" in pan.rotulo_status.text()
    pan.clicar(0.0, 0.0)
    pan.clicar(5.0, 4.0)                                                           # P1 e P5: diagonal
    assert "nem a y" in pan.rotulo_status.text() and len(pan.ed.vigas) == 12
    pan.definir_ferramenta("Pilar")
    pan.clicar(0.0, 0.0)
    assert "Já existe" in pan.rotulo_status.text()


def test_edicao_pela_tabela(pan):
    it = pan.tab_pilares.item(0, 3)
    it.setText("30")
    assert pan.ed.pilares[0].bx == pytest.approx(0.30)
    pan.tab_pilares.item(0, 5).setText("x0")
    assert pan.ed.pilares[0].divisa == "x0"
    pan.tab_pilares.item(0, 5).setText("zz")
    assert "Divisa deve ser" in pan.rotulo_status.text() and pan.ed.pilares[0].divisa == "x0"
    pan.tab_pilares.item(2, 0).setText("PX")
    assert any(v.p2 == "PX" or v.p1 == "PX" for v in pan.ed.vigas)               # renomear atualiza as vigas
    pan.tab_vigas.item(0, 5).setText("sim")
    assert pan.ed.vigas[0].alvenaria
    pan.tab_lajes.item(0, 5).setText("14")
    assert pan.ed.lajes[0].h == pytest.approx(0.14)
    pan.tab_vigas.item(0, 1).setText("NAO_EXISTE")
    assert "não existe" in pan.rotulo_status.text()


def test_parametros_e_ida_e_volta(pan):
    pan.campo_npav.setValue(7)
    pan.campo_sigma.setValue(0.3)
    pan.campo_estacas.setChecked(True)
    d = pan.para_dict()
    assert d["n_pavimentos"] == 7 and d["sigma_adm_MPa"] == pytest.approx(0.3) and d["usar_estacas"] and len(d["pilares"]) == 9
    pan2 = PainelEdificio()
    pan2.de_dict(d)
    assert pan2.campo_npav.value() == 7 and pan2.campo_estacas.isChecked() and len(pan2.ed.vigas) == 12
    assert pv.para_dict(pan2.ler()) == d


def test_resultado_preenche_tabelas_e_isometrica(pan):
    pan.campo_npav.setValue(2)
    res = calcular_edificio(pan.ler())
    pan.definir_resultado(res)
    assert pan.tab_res.rowCount() == len(res.elementos) and pan.tab_fund.rowCount() == len(res.fundacoes)
    assert pan.tab_res.item(0, 3).text() in ("OK", "NÃO ATENDE")
    pan.campo_colorir.setChecked(True)
    emitidos = []
    pan.elemento_selecionado.connect(emitidos.append)
    pan.tab_res.cellClicked.emit(0, 0)
    assert emitidos and "@" in emitidos[0]
    pan.resultado = None
    pan._atualizar_tudo()
    assert pan.tab_res.rowCount() == 0


def test_isometrica_projecao_ortogonal(pan):
    ax = pan.ax_iso
    assert ax._focal_length == float("inf") and ax.elev == pytest.approx(35.264) and ax.azim == pytest.approx(45.0)

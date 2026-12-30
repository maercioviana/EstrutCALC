import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import json
import time

import ezdxf
import pytest
from PySide6.QtCore import QPoint, Qt

from estrutcalc.cad.modelo import Desenho
from estrutcalc.io.projeto import ErroProjeto, abrir, salvar
from estrutcalc.ui.janela import JanelaPrincipal


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal(interativo=False)
    qtbot.addWidget(j)
    j.resize(1280, 800)
    j.show()
    return j


def lancar_sala(pan):
    """Lança do zero uma sala de 4 × 3 m só com cliques."""
    pan.comecar_do_zero()
    cantos = [(0, 0), (4, 0), (4, 3), (0, 3)]
    for x, y in cantos:
        pan.clicar(x, y)
    pan.definir_ferramenta("Viga")
    for x, y in cantos + cantos[:1]:
        pan.clicar(x, y)
    pan.tecla("esc")
    pan.definir_ferramenta("Laje")
    pan.clicar(0, 0)
    pan.clicar(4, 3)
    return pan.modelo.pavimentos[pan.atual]


def test_abre_em_branco(janela):
    pan = janela.painel_lancamento
    assert janela.abas.count() == 1 and janela.abas.currentWidget() is pan
    assert pan.modelo.vazio and pan.base is None and pan.inicio.isVisible()
    assert not janela.painel_edificio.ed.pilares and not janela.painel_desenho.desenho.entidades
    assert not any(w.isVisible() for w in (janela.dock_propriedades, janela.dock_arvore, janela.dock_resultados, *janela.barras_viga))
    assert pan.para_dict() is None


def test_calculadoras_abrem_sob_demanda_e_fecham(janela):
    janela.mostrar(janela.vista_planta)
    assert janela.abas.count() == 2 and janela.dock_propriedades.isVisible()
    janela.fechar_aba(1)
    janela.fechar_aba(0)                                         # o lançamento não fecha
    assert janela.abas.count() == 1 and not janela.dock_propriedades.isVisible()


def test_lancar_do_zero_calcular_desfazer(janela):
    pan = janela.painel_lancamento
    pav = lancar_sala(pan)
    assert (len(pav.pilares), len(pav.vigas), len(pav.lajes)) == (4, 4, 1)
    janela.calcular()
    r = janela.resultado_lancamento
    assert r is not None and len(r.do_tipo("pilar")) == 4 and pan.cores
    assert janela.dock_resultados.isVisible() and "Pilar" in janela.painel_resultados.toPlainText()
    janela.desfazer()
    assert not pan.modelo.pavimentos[0].lajes and janela.resultado_lancamento is None
    janela.refazer()
    assert len(pan.modelo.pavimentos[0].lajes) == 1


def test_dois_pavimentos_memoria_e_materiais(janela, tmp_path):
    pan = janela.painel_lancamento
    lancar_sala(pan)
    pan.copiar_pavimento()
    pan.campo_q.setValue(0.5)
    pan.definir_ferramenta("Apagar")
    pan.clicar(2.0, 1.5)                                         # tira a laje da cobertura: pavimentos diferentes
    assert not pan.modelo.pavimentos[1].lajes and pan.modelo.pavimentos[0].lajes
    pan.desfazer()
    pdf = tmp_path / "e.pdf"
    assert janela.gerar_relatorio_lancamento(str(pdf)) and pdf.stat().st_size > 1000
    assert any(e.nome.startswith("Lançamento Pav 2") for e in janela.elementos_calculados())
    xlsx = tmp_path / "m.xlsx"
    assert janela.exportar_materiais(str(xlsx), "xlsx") and xlsx.exists()


def test_erro_de_modelo_lista_e_nao_calcula(janela):
    pan = janela.painel_lancamento
    lancar_sala(pan)
    pan.novo_pavimento()
    janela.calcular()
    assert janela.resultado_lancamento is None and pan.lista_avisos.count() >= 1
    assert "pilares" in janela.painel_resultados.toPlainText()


def test_selecionar_aplicar_secao_e_mover(janela):
    pan = janela.painel_lancamento
    pav = lancar_sala(pan)
    pan.definir_ferramenta("Selecionar")
    pan.clicar(0, 0)
    pan.clicar(4, 0, True)
    pan.campo_bx.setValue(25)
    pan.aplicar_secoes()
    assert [p.bx for p in pan.modelo.pavimentos[0].pilares] == [0.25, 0.25, 0.2, 0.2]
    pan.selecao = ["P1"]
    pan._mostrar_selecao()
    pan.campo_px.setValue(1.0)
    pan.mover_selecionado()                                      # entortaria a viga P4–P1
    assert pan.modelo.pavimentos[0].pilares[0].x == 0.0 and "paralela" in pan.rotulo_status.text()


def test_clique_real_na_tela(janela, qtbot):
    pan = janela.painel_lancamento
    qtbot.mouseClick(pan.botao_zero, Qt.LeftButton)
    assert not pan.inicio.isVisible()
    vp = pan.tela.viewport()
    pos = QPoint(vp.width() // 2, vp.height() // 2)
    qtbot.mouseClick(vp, Qt.LeftButton, pos=pos)
    p = pan.modelo.pavimentos[0].pilares[0]
    alvo = pan.tela.mapToScene(pos)
    assert (p.x, p.y) == (pytest.approx(alvo.x(), abs=0.06), pytest.approx(alvo.y(), abs=0.06))


def test_importar_base_em_cm_capturar_salvar_e_reabrir(janela, tmp_path):
    doc = ezdxf.new(units=5)
    doc.layers.add("PAREDES")
    doc.modelspace().add_lwpolyline([(1000, 1000), (1400, 1000), (1400, 1300), (1000, 1300)], close=True, dxfattribs={"layer": "PAREDES"})
    arq = tmp_path / "arq.dxf"
    doc.saveas(arq)
    pan = janela.painel_lancamento
    assert pan.importar_base(str(arq))
    assert pan.base.limites() == pytest.approx((0, 0, 4, 3)) and not pan.inicio.isVisible()
    pan.definir_ferramenta("Pilar")
    pan.clicar(4.02, 3.01)                                       # captura o canto da parede
    p = pan.modelo.pavimentos[0].pilares[0]
    assert (p.x, p.y) == (4.0, 3.0)
    projeto = str(tmp_path / "p.ecalc")
    janela.salvar_projeto(projeto)
    janela.novo_projeto()
    assert pan.modelo.vazio and pan.base is None and pan.inicio.isVisible()
    janela.abrir_projeto(projeto)
    assert janela.abas.currentWidget() is pan
    assert len(pan.modelo.pavimentos[0].pilares) == 1 and "PAREDES" in pan.base.camadas
    pan.lista_camadas.findItems("PAREDES", Qt.MatchExactly)[0].setCheckState(Qt.Unchecked)
    assert pan.tela.item_base is None
    pan.lista_camadas.findItems("PAREDES", Qt.MatchExactly)[0].setCheckState(Qt.Checked)
    pan.calibrar_base((0, 0), (4, 0), 8.0)
    assert pan.base.limites() == pytest.approx((0, 0, 8, 6)) and "NÃO mudaram" in pan.rotulo_status.text()


def test_base_grande_redesenha_rapido(janela):
    d = Desenho()
    from estrutcalc.cad.modelo import Linha
    for i in range(20000):
        x, y = i % 200 * 0.1, i // 200 * 0.1
        d.adicionar(Linha(p1=(x, y), p2=(x + 0.08, y + 0.08)), empilhar=False)
    pan = janela.painel_lancamento
    pan.definir_base(d)
    pan.tela.grab()
    t = time.perf_counter()
    for _ in range(10):
        pan.tela.zoom(1.1)
        pan.tela.grab()
    assert (time.perf_counter() - t) / 10 < 0.1
    t = time.perf_counter()
    for i in range(100):
        pan.mover_cursor(5 + i * 0.01, 5)
    assert (time.perf_counter() - t) / 100 < 0.05


def test_projeto_antigo_abre_nas_calculadoras(janela, tmp_path):
    arq = str(tmp_path / "antigo.ecalc")
    janela.salvar_projeto(arq)
    dados = json.load(open(arq, encoding="utf-8"))
    del dados["modelo"]
    json.dump(dados, open(arq, "w", encoding="utf-8"))
    janela.abrir_projeto(arq)
    assert janela.abas.currentWidget() is janela.vista_planta and janela.painel_lancamento.modelo.vazio


def test_lancamento_danificado_nao_derruba(janela, tmp_path):
    lancar_sala(janela.painel_lancamento)
    arq = str(tmp_path / "x.ecalc")
    janela.salvar_projeto(arq)
    dados = json.load(open(arq, encoding="utf-8"))
    dados["modelo"] = {"estrutura": {"pavimentos": [{"campo": 1}]}}
    json.dump(dados, open(arq, "w", encoding="utf-8"))
    janela.abrir_projeto(arq)
    assert "danificado" in janela.painel_resultados.toPlainText()
    assert len(janela.painel_lancamento.modelo.pavimentos[0].pilares) == 4      # o que estava aberto continua


def test_dialogo_de_unidade(qtbot):
    from estrutcalc.ui.painel_lancamento import DialogoUnidade
    d = DialogoUnidade(900, 700, 0.01, True)
    qtbot.addWidget(d)
    assert d.fator() == 0.01 and d.rotulo.text() == "9.00 × 7.00 m" and d.chk_origem.isChecked()
    d.combo.setCurrentText("mm")
    assert d.rotulo.text() == "0.90 × 0.70 m"
    assert DialogoUnidade(1, 1, 1000.0, False).fator() == 1000.0          # unidade incomum declarada


def test_viga_pendente_sobrevive_a_troca_de_pavimento(janela):
    pan = janela.painel_lancamento
    lancar_sala(pan)
    pan.definir_ferramenta("Viga")
    pan.clicar(0, 0)
    pan.novo_pavimento()
    pan.mover_cursor(1, 1)
    assert pan._pendente is None


def test_falha_ao_salvar_preserva_o_arquivo(janela, tmp_path, monkeypatch):
    arq = tmp_path / "p.ecalc"
    janela.salvar_projeto(str(arq))
    antes = arq.read_bytes()

    def quebra(*a, **k):
        raise OSError("disco cheio")
    monkeypatch.setattr(json, "dump", quebra)
    with pytest.raises(ErroProjeto):
        salvar(abrir(str(arq)), str(arq))
    assert arq.read_bytes() == antes and list(tmp_path.iterdir()) == [arq]


def test_grade_com_sequencia_escolhida_e_lembrada(janela):
    pan = janela.painel_lancamento
    pan.comecar_do_zero()
    pan.combo_sequencia.setCurrentIndex(pan.combo_sequencia.findData("x"))
    pan.campo_vaos_x.setText("4; 3")
    pan.campo_vaos_y.setText("5")
    pan.criar_eixos()
    assert [e.nome for e in pan.modelo.eixos] == ["A", "B", "C", "1", "2"]
    dados = pan.para_dict()
    pan.de_dict(None)
    assert pan.combo_sequencia.currentData() == "y"
    pan.de_dict(dados)
    assert pan.combo_sequencia.currentData() == "x"

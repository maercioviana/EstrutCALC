import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from estrutcalc.core.edicao import com_apoio, nova_viga
from estrutcalc.ui.planta import VistaPlanta


@pytest.fixture
def editor(qtbot):
    e = VistaPlanta()
    qtbot.addWidget(e)
    e.resize(900, 420)
    e.show()
    e.desenhar(nova_viga(6.0), 0, 0)
    e.emitidos = []
    e.viga_alterada.connect(e.emitidos.append)
    return e


def clicar(e, x):
    QTest.mouseClick(e.viewport(), Qt.MouseButton.LeftButton, pos=e.pos_de(x))


def arrastar(e, x0, x1):
    QTest.mousePress(e.viewport(), Qt.MouseButton.LeftButton, pos=e.pos_de(x0))
    QTest.mouseMove(e.viewport(), e.pos_de((x0 + x1) / 2))
    QTest.mouseRelease(e.viewport(), Qt.MouseButton.LeftButton, pos=e.pos_de(x1))


def test_apoio_articulado(editor):
    editor.ferramenta = "articulado"
    clicar(editor, 3.0)
    assert [(a.x, a.tipo) for a in editor.emitidos[-1].apoios] == [(0.0, "articulado"), (3.0, "articulado"), (6.0, "articulado")]


def test_engaste_substitui_apoio_existente(editor):
    editor.ferramenta = "engaste"
    clicar(editor, 0.0)
    assert editor.emitidos[-1].apoios[0].tipo == "engaste"
    assert len(editor.emitidos[-1].apoios) == 2


def test_carga_pontual_usa_valor_e_tipo(editor):
    editor.ferramenta, editor.valor, editor.tipo_carga = "pontual", 20.0, "q"
    clicar(editor, 3.0)
    c = editor.emitidos[-1].pontuais[0]
    assert (c.x, c.P, c.tipo) == (3.0, 20e3, "q")


def test_carga_distribuida_por_arraste(editor):
    editor.ferramenta, editor.valor, editor.tipo_carga = "distribuida", 12.0, "g"
    arrastar(editor, 1.0, 4.0)
    c = editor.emitidos[-1].distribuidas[0]
    assert (c.x0, c.x1, c.q, c.tipo) == (1.0, 4.0, 12e3, "g")


def test_distribuida_sem_extensao_ignorada(editor):
    editor.ferramenta = "distribuida"
    arrastar(editor, 2.0, 2.0)
    assert editor.emitidos == []


def test_clique_fora_da_viga_ignorado(editor):
    editor.ferramenta = "articulado"
    clicar(editor, 8.0)
    assert editor.emitidos == []


def test_apagar_apoio(editor):
    editor.desenhar(com_apoio(nova_viga(6.0), 3.0, "articulado"), 0, 0)
    editor.ferramenta = "apagar"
    clicar(editor, 3.0)
    assert [a.x for a in editor.emitidos[-1].apoios] == [0.0, 6.0]


def test_selecionar_nao_altera(editor):
    editor.ferramenta = "selecionar"
    clicar(editor, 3.0)
    assert editor.emitidos == []


def test_desenhar_viga_arrastando(editor):
    editor.ferramenta = "viga"
    arrastar(editor, 0.0, 5.0)
    assert editor.emitidos[-1].comprimento == 5.0
    assert len(editor.emitidos[-1].apoios) == 2


def test_snap_do_clique(editor):
    editor.ferramenta = "pontual"
    editor.valor = 5.0
    QTest.mouseClick(editor.viewport(), Qt.MouseButton.LeftButton, pos=editor.pos_de(2.07))
    assert editor.emitidos[-1].pontuais[0].x == 2.0


def test_zoom(editor):
    antes = editor.transform().m11()
    editor.aplicar_zoom(1.25)
    assert editor.transform().m11() == pytest.approx(antes * 1.25)

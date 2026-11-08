"""Gera uma captura da janela real (fonte do sistema) com uma viga desenhada via eventos de mouse."""
import sys
sys.path.insert(0, r"C:\temp\EstrutCALC")
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from estrutcalc.ui.janela import JanelaPrincipal

app = QApplication([])
j = JanelaPrincipal(interativo=False)
j.resize(1300, 820)
j.show()
ed = j.vista_planta
vp = ed.viewport()


def clicar(x):
    QTest.mouseClick(vp, Qt.MouseButton.LeftButton, pos=ed.pos_de(x))


def arrastar(x0, x1):
    QTest.mousePress(vp, Qt.MouseButton.LeftButton, pos=ed.pos_de(x0))
    QTest.mouseMove(vp, ed.pos_de((x0 + x1) / 2))
    QTest.mouseRelease(vp, Qt.MouseButton.LeftButton, pos=ed.pos_de(x1))


j.acao_ferramenta["viga"].trigger()
arrastar(0.0, 8.0)
j.acao_ferramenta["articulado"].trigger()
clicar(4.0)
j.acao_ferramenta["distribuida"].trigger()
j.campo_valor_desenho.setValue(15)
arrastar(0.0, 8.0)
j.acao_ferramenta["pontual"].trigger()
j.campo_valor_desenho.setValue(40)
j.combo_tipo_carga.setCurrentIndex(1)
clicar(2.0)
j.calcular()
app.processEvents()
j.abas.setCurrentWidget(j.vista_planta)
app.processEvents()
j.grab().save(r"C:\temp\EstrutCALC\docs\captura-1b.png")
print(len(j.projeto.viga.apoios), len(j.projeto.viga.distribuidas), len(j.projeto.viga.pontuais),
      j.ultimo_resultado is not None)

import sys
sys.path.insert(0, r"C:\temp\EstrutCALC")
from PySide6.QtWidgets import QApplication
from estrutcalc.ui.janela import JanelaPrincipal

app = QApplication([])
j = JanelaPrincipal(interativo=False)
j.resize(1400, 880)
j.show()
j.abas.setCurrentWidget(j.painel_portico)
j.calcular()
j.painel_portico.combo_vista.setCurrentIndex(1)
app.processEvents()
j.grab().save(r"C:\temp\EstrutCALC\docs\captura-portico.png")

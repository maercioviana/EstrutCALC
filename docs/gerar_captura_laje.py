import sys
sys.path.insert(0, r"C:\temp\EstrutCALC")
from PySide6.QtWidgets import QApplication
from estrutcalc.ui.janela import JanelaPrincipal

app = QApplication([])
j = JanelaPrincipal(interativo=False)
j.resize(1400, 860)
j.show()
j.painel_laje.combos_borda["x0"].setCurrentText("engastada")
j.painel_laje.combos_borda["y1"].setCurrentText("engastada")
j.abas.setCurrentWidget(j.painel_laje)
j.calcular()
app.processEvents()
j.grab().save(r"C:\temp\EstrutCALC\docs\captura-laje.png")
print(j.ultimo_resultado_laje.md_x_pos, j.ultimo_resultado_laje.md_neg)

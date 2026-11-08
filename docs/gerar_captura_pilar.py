import sys
sys.path.insert(0, r"C:\temp\EstrutCALC")
from PySide6.QtWidgets import QApplication
from estrutcalc.ui.janela import JanelaPrincipal

app = QApplication([])
j = JanelaPrincipal(interativo=False)
j.resize(1400, 860)
j.show()
pp = j.painel_pilar
pp.campo_le_h.setValue(4.5)
pp.campo_ma_b.setValue(20)
pp.campo_mb_b.setValue(-10)
j.abas.setCurrentWidget(pp)
j.calcular()
app.processEvents()
j.grab().save(r"C:\temp\EstrutCALC\docs\captura-pilar.png")
r = j.ultimo_resultado_pilar
print(r.config, r.as_adotada * 1e4, r.interacao, r.lambdas)

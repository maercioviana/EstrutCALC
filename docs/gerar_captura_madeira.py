import sys
sys.path.insert(0, r"C:\temp\EstrutCALC")
from PySide6.QtWidgets import QApplication
from estrutcalc.ui.janela import JanelaPrincipal

app = QApplication([])
j = JanelaPrincipal(interativo=False)
j.resize(1400, 900)
j.show()
j.abas.setCurrentWidget(j.painel_madeira)
pm = j.painel_madeira
pm.campo_b.setValue(7.5)
pm.campo_h.setValue(20.0)
pm.campo_vao.setValue(3.0)
pm.preencher_viga_biapoiada()
j.calcular()
app.processEvents()
j.grab().save(r"C:\temp\EstrutCALC\docs\captura-madeira.png")
print({k: round(v, 3) for k, v in j.ultimo_resultado_madeira.utilizacao.items()})

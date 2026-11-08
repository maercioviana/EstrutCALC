import sys
sys.path.insert(0, r"C:\temp\EstrutCALC")
from PySide6.QtWidgets import QApplication
from estrutcalc.ui.janela import JanelaPrincipal

app = QApplication([])
j = JanelaPrincipal(interativo=False)
j.resize(1400, 900)
j.show()
j.abas.setCurrentWidget(j.painel_aco)
pa = j.painel_aco
pa.campo_vao.setValue(6.0)
pa.preencher_viga_biapoiada()
j.calcular()
app.processEvents()
j.grab().save(r"C:\temp\EstrutCALC\docs\captura-aco.png")
print({k: round(v, 3) for k, v in j.ultimo_resultado_aco.utilizacao.items()})

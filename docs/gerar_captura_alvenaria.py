import sys
sys.path.insert(0, r"C:\temp\EstrutCALC")
from PySide6.QtWidgets import QApplication
from estrutcalc.ui.janela import JanelaPrincipal

app = QApplication([])
j = JanelaPrincipal(interativo=False)
j.resize(1400, 900)
j.show()
j.abas.setCurrentWidget(j.painel_alvenaria)
pa = j.painel_alvenaria
pa.campo_armada.setChecked(True)
pa.campo_L.setValue(4.0)
pa.campo_d.setValue(3.6)
pa.campo_nd.setValue(200.0)
pa.campo_md.setValue(400.0)
pa.campo_vd.setValue(40.0)
pa.campo_nperm.setValue(150.0)
j.calcular()
app.processEvents()
j.grab().save(r"C:\temp\EstrutCALC\docs\captura-alvenaria.png")
print({k: round(v, 3) for k, v in j.ultimo_resultado_alvenaria.utilizacao.items()}, j.ultimo_resultado_alvenaria.ok)

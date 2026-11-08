import sys
sys.path.insert(0, r"C:\temp\EstrutCALC")
from PySide6.QtWidgets import QApplication
from estrutcalc.ui.janela import JanelaPrincipal

app = QApplication([])
j = JanelaPrincipal(interativo=False)
j.resize(1400, 900)
j.show()
p3 = j.painel_3d
for nome in ("Laje", "Barra de aço", "Parede de alvenaria"):
    p3.caixas[nome].setChecked(True)
j.montar_cena_3d()
j.abas.setCurrentWidget(p3)
app.processEvents()
j.grab().save(r"C:\temp\EstrutCALC\docs\captura-3d.png")
print(len(j.cena))

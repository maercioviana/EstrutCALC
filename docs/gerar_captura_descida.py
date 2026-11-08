import json
import sys
sys.path.insert(0, r"C:\temp\EstrutCALC")
from PySide6.QtWidgets import QApplication
from estrutcalc.bridge.ingetrazo import grupos_de_resultado
from estrutcalc.core import caixas as cx
from estrutcalc.ui.janela import JanelaPrincipal
def caixa_json(nome, layer, mn, mx):
    return [nome, layer, [list(mn), list(mx)]]


GRUPOS = [caixa_json(f"Pilar {i}", "Pilares", (x - .125, y - .125, 0), (x + .125, y + .125, 2.6))
          for i, (x, y) in enumerate(((0, 0), (4, 0), (4, 5), (0, 5)), 1)] + [
    caixa_json("Viga S", "Vigas", (0, -.1, 2.6), (4, .1, 3.0)), caixa_json("Viga N", "Vigas", (0, 4.9, 2.6), (4, 5.1, 3.0)),
    caixa_json("Viga O", "Vigas", (-.1, 0, 2.6), (.1, 5, 3.0)), caixa_json("Viga L", "Vigas", (3.9, 0, 2.6), (4.1, 5, 3.0)),
    caixa_json("Laje 1", "Lajes", (0, 0, 2.88), (4, 5, 3.0)), caixa_json("Engenheiro", "", (0, 0, 0), (.7, .2, 1.7))]

app = QApplication([])
j = JanelaPrincipal(interativo=False)
j.resize(1500, 950)
j.show()
grupos = grupos_de_resultado({"stdout": "ECALC_JSON=" + json.dumps(GRUPOS) + "\n"})
caixas, avisos = cx.caixas_de_grupos(grupos)
j._definir_cena([cx.elemento_de_caixa(c) for c in caixas], avisos)
j.calcular_descida_cargas()
j.abas.setCurrentWidget(j.painel_3d)
app.processEvents()
j.grab().save(r"C:\temp\EstrutCALC\docs\captura-descida.png")

"""Gera as capturas do lançamento, dos eixos por parede e do guia usadas no manual (com uma planta de exemplo criada aqui, em cm)."""
import os
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import ezdxf
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from estrutcalc.core import correcoes as cr
from estrutcalc.ui.dialogos_lancamento import DialogoCorrecoes
from estrutcalc.ui.janela import JanelaPrincipal
from estrutcalc.ui.janela_barras import JanelaBarras
from estrutcalc.ui.painel_lancamento import EIXO

DOCS = os.path.dirname(os.path.abspath(__file__))
EXTRAS = [("Elevação frontal", "frontal")]                # só para conferência, vão para a pasta temporária


def planta_exemplo(caminho):
    doc = ezdxf.new(setup=True, units=5)
    msp = doc.modelspace()
    doc.layers.add("PAREDES", color=7)
    doc.layers.add("TEXTOS", color=3)
    for x0, y0, x1, y1 in ((0, 0, 900, 15), (0, 685, 900, 700), (0, 0, 15, 700), (885, 0, 900, 700), (440, 0, 455, 700), (0, 390, 900, 405)):
        msp.add_lwpolyline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], close=True, dxfattribs={"layer": "PAREDES"})
    msp.add_lwpolyline([(455, 390), (885, 110), (885, 92), (455, 372)], close=True, dxfattribs={"layer": "PAREDES"})      # parede inclinada
    for txt, p in (("SALA", (180, 200)), ("COZINHA", (500, 100)), ("QUARTO 1", (160, 540)), ("QUARTO 2", (610, 540))):
        msp.add_text(txt, height=25, dxfattribs={"layer": "TEXTOS"}).set_placement(p)
    doc.saveas(caminho)


def main():
    app = QApplication.instance() or QApplication(sys.argv)
    j = JanelaPrincipal(interativo=False)
    j.resize(1366, 820)
    j.show()
    app.processEvents()
    j.grab().save(os.path.join(DOCS, "captura-inicio.png"))
    pan = j.painel_lancamento
    with tempfile.TemporaryDirectory() as d:
        planta_exemplo(os.path.join(d, "planta.dxf"))
        pan.importar_base(os.path.join(d, "planta.dxf"))
    app.processEvents()
    pan.tela.zoom_extensao()
    j.grab().save(os.path.join(DOCS, "captura-base.png"))
    j.dock_guia.show()
    j.guia.marcar("escala")
    j.salvar_projeto(os.path.join(tempfile.gettempdir(), "exemplo.ecalc"))
    j.statusBar().clearMessage()                     # sem o caminho da pasta do usuário nas capturas
    j.guia.atualizar()
    j.guia.ir_para(j.guia.pendente())
    app.processEvents()
    j.dock_guia.grab().save(os.path.join(DOCS, "captura-guia.png"))
    j.dock_guia.hide()
    pan.definir_ferramenta(EIXO)                     # dois cliques por eixo, sem mirar o centro
    pan.chk_ortho.setChecked(True)
    for a, b in (((0.05, 2), (0.05, 5)), ((4.5, 2), (4.5, 5)), ((8.9, 5), (8.9, 6)), ((2, 0.1), (4, 0.1)), ((2, 3.95), (4, 3.95)), ((2, 6.9), (4, 6.9))):
        pan.clicar(*a)
        pan.clicar(*b)
    pan.chk_ortho.setChecked(False)
    pan.clicar(5.5, 3.2)
    pan.clicar(7.5, 1.9)
    app.processEvents()
    print([(e.nome, e.direcao, e.pos, e.p1, e.p2) for e in pan.modelo.eixos])
    j.grab().save(os.path.join(DOCS, "captura-eixos.png"))
    pontos = [(x, y) for y in (0.075, 3.975, 6.925) for x in (0.075, 4.475, 8.925)]
    pan.definir_ferramenta("Pilar")
    for p in pontos:
        pan.clicar(*p)
    for linha in ([0, 1, 2], [3, 4, 5], [6, 7, 8], [0, 3, 6], [1, 4, 7], [2, 5, 8]):
        pan.definir_ferramenta("Viga")               # Esc encerra o comando a cada alinhamento
        for i in linha:
            pan.clicar(*pontos[i])
        pan.tecla("esc")
    pan.definir_ferramenta("Laje")
    for i, k in ((0, 4), (1, 5), (3, 7), (4, 8)):
        pan.clicar(*pontos[i])
        pan.clicar(*pontos[k])
    pan.copiar_pavimento()
    pan.definir_ferramenta("Selecionar")
    j.calcular_lancamento()
    app.processEvents()
    pan.tela.zoom_extensao()
    j.grab().save(os.path.join(DOCS, "captura-lancamento.png"))
    v = j.painel_vistas
    pan.modelo.pavimentos[0].pilares[4].ang = pan.modelo.pavimentos[1].pilares[4].ang = 30
    j.mostrar_vistas()
    for nome, arq in (("3D", "vistas"), *EXTRAS):
        v.combo.setCurrentText(nome)
        app.processEvents()
        j.grab().save(os.path.join(DOCS if arq == "vistas" else tempfile.gettempdir(), f"captura-{arq}.png"))
    v.definir_corte((-1, 2), (10, 2))
    app.processEvents()
    j.grab().save(os.path.join(tempfile.gettempdir(), "captura-corte.png"))
    itens = j.itens_barras()
    d = JanelaBarras(itens, {})
    d.combo.setCurrentIndex(next(i for i, it in enumerate(itens) if "viga" in it.titulo))
    d.tabela.cellWidget(0, 2).setValue(max(1, d.item.calculados[0].n - 1))
    d.show()
    app.processEvents()
    d.grab().save(os.path.join(DOCS, "captura-barras.png"))
    pan.modelo.pavimentos[0].vigas.pop()
    pan.modelo.pavimentos[1].pilares[4].ang = 0
    c = DialogoCorrecoes(cr.propor(pan.modelo), [])
    c.lista.item(0).setCheckState(Qt.Checked)
    c.show()
    app.processEvents()
    c.grab().save(os.path.join(DOCS, "captura-correcoes.png"))
    print(pan.rotulo_status.text())
    print(len(pan.modelo.pavimentos[0].pilares), len(pan.modelo.pavimentos[0].vigas), len(pan.modelo.pavimentos[0].lajes), [a.texto for a in pan.verificar()])


if __name__ == "__main__":
    main()

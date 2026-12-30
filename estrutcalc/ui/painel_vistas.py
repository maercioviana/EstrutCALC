"""Aba "Vistas": 3D, quatro elevações e corte do lançamento, sempre a partir do modelo atual."""
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT
from matplotlib.figure import Figure
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from estrutcalc.core import vistas as vs


class _Barra(NavigationToolbar2QT):
    toolitems = [("Início", "Volta à vista inicial", "home", "home"), ("Mover", "Arraste para mover", "move", "pan"),
                 ("Ampliar", "Arraste um retângulo para ampliar", "zoom_to_rect", "zoom"),
                 ("Salvar", "Salva a vista em PNG, PDF ou SVG", "filesave", "save_figure")]


class PainelVistas(QWidget):
    definir_corte_pedido = Signal()

    def __init__(self, obter_modelo):
        super().__init__()
        self.obter_modelo = obter_modelo
        self.corte = None                                 # (a, b) em planta
        self._desatualizada = True
        self.combo = QComboBox()
        self.combo.addItems(vs.VISTAS)
        self.combo.currentTextChanged.connect(lambda _: self.desenhar())
        b_corte = QPushButton("Definir corte na planta")
        b_corte.clicked.connect(lambda _=False: self.definir_corte_pedido.emit())
        self.botao_inverter = QPushButton("Olhar para o outro lado do corte")
        self.botao_inverter.clicked.connect(lambda _=False: self.inverter_corte())
        self.fig = Figure(layout="constrained")
        self.canvas = FigureCanvasQTAgg(self.fig)
        linha = QHBoxLayout()
        for w in (QLabel("Vista"), self.combo, b_corte, self.botao_inverter):
            linha.addWidget(w)
        linha.addStretch(1)
        self.barra = _Barra(self.canvas, self)
        linha.addWidget(self.barra)
        v = QVBoxLayout(self)
        v.addLayout(linha)
        v.addWidget(self.canvas, 1)
        self.botao_inverter.setEnabled(False)

    def definir_corte(self, a, b) -> None:
        self.corte = (a, b)
        self.botao_inverter.setEnabled(True)
        if self.combo.currentText() == vs.CORTE:
            self.desenhar()
        else:
            self.combo.setCurrentText(vs.CORTE)

    def inverter_corte(self) -> None:
        self.definir_corte(self.corte[1], self.corte[0])

    def limpar(self) -> None:
        self.corte = None
        self.botao_inverter.setEnabled(False)
        self.modelo_mudou()

    def modelo_mudou(self) -> None:
        """Redesenha já se estiver à vista; senão, só quando a aba for mostrada."""
        self._desatualizada = True
        if self.isVisible():
            self.desenhar()

    def desenhar(self) -> None:
        self._desatualizada = False
        vs.desenhar(self.fig, self.obter_modelo(), self.combo.currentText(), self.corte)
        self.barra.update()                               # esquece o zoom da vista anterior
        self.canvas.draw_idle()

    def showEvent(self, ev):
        super().showEvent(ev)
        if self._desatualizada:
            self.desenhar()

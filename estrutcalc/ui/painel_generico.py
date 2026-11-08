"""Painel de entrada/resultado montado a partir de uma lista de campos (dataclass do modelo -> formulário)."""
from dataclasses import asdict, dataclass, fields

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QComboBox, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QScrollArea, QSplitter, QVBoxLayout, QWidget)


@dataclass
class Campo:
    attr: str
    rotulo: str
    unidade: str = ""
    minimo: float = 0.0
    maximo: float = 1e9
    casas: int = 2
    passo: float = 1.0
    escala: float = 1.0          # valor na tela = valor do modelo × escala (ex.: m -> cm = 100; N -> kN = 1e-3)
    opcoes: tuple | None = None  # lista de textos: vira caixa de seleção
    texto: bool = False


class PainelGenerico(QWidget):
    calcular_pedido = Signal()

    def __init__(self, classe, campos: list[Campo], botao: str, desenhador):
        super().__init__()
        self.classe, self.campos, self.desenhador = classe, campos, desenhador
        padrao = classe()
        self.widgets = {}
        form_w = QWidget()
        f = QFormLayout(form_w)
        for c in campos:
            valor = getattr(padrao, c.attr)
            if c.texto:
                w = QLineEdit(str(valor))
            elif c.opcoes:
                w = QComboBox()
                w.addItems(list(c.opcoes))
                w.setCurrentText(str(valor))
            else:
                w = QDoubleSpinBox()
                w.setRange(c.minimo, c.maximo)
                w.setDecimals(c.casas)
                w.setSingleStep(c.passo)
                w.setValue(valor * c.escala)
            self.widgets[c.attr] = w
            h = QHBoxLayout()
            h.setContentsMargins(0, 0, 0, 0)
            h.addWidget(w)
            h.addWidget(QLabel(c.unidade))
            cont = QWidget()
            cont.setLayout(h)
            f.addRow(c.rotulo, cont)
        b = QPushButton(botao)
        b.clicked.connect(self.calcular_pedido.emit)
        f.addRow(b)
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setWidget(form_w)
        self.canvas = FigureCanvasQTAgg(Figure(figsize=(8, 4), layout="constrained"))
        divisor = QSplitter()
        divisor.addWidget(rolagem)
        divisor.addWidget(self.canvas)
        divisor.setStretchFactor(1, 1)
        raiz = QVBoxLayout(self)
        raiz.addWidget(divisor)

    def ler(self):
        dados = {}
        for c in self.campos:
            w = self.widgets[c.attr]
            if c.texto:
                dados[c.attr] = w.text() or getattr(self.classe(), c.attr)
            elif c.opcoes:
                dados[c.attr] = w.currentText()
            else:
                v = w.value() / c.escala
                if isinstance(getattr(self.classe(), c.attr), int):
                    v = int(round(v))
                dados[c.attr] = v
        return self.classe(**dados)

    def escrever(self, obj) -> None:
        for c in self.campos:
            w, v = self.widgets[c.attr], getattr(obj, c.attr)
            if c.texto:
                w.setText(str(v))
            elif c.opcoes:
                w.setCurrentText(str(v))
            else:
                w.setValue(v * c.escala)

    def para_dict(self) -> dict:
        return asdict(self.ler())

    def de_dict(self, dados: dict) -> None:
        validos = {f.name for f in fields(self.classe)}
        self.escrever(self.classe(**{k: v for k, v in dados.items() if k in validos}))

    def desenhar(self, r) -> None:
        fig = self.canvas.figure
        fig.clear()
        if r is not None:
            self.desenhador(fig, r)
        self.canvas.draw_idle()

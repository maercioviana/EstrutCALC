"""Aba "Pilar": formulário do pilar retangular, seção com armadura e diagramas de interação N-M."""
from dataclasses import asdict

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from matplotlib.patches import Circle, Rectangle
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QComboBox, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QSplitter, QVBoxLayout, QWidget)

from estrutcalc.core.calculo_pilar import COBRIMENTO_PILAR_CM, ResultadoPilarCalc
from estrutcalc.core.pilar import Pilar


def _spin(minimo, maximo, valor, casas=2, passo=1.0):
    s = QDoubleSpinBox()
    s.setRange(minimo, maximo)
    s.setDecimals(casas)
    s.setSingleStep(passo)
    s.setValue(valor)
    return s


class PainelPilar(QWidget):
    calcular_pedido = Signal()

    def __init__(self):
        super().__init__()
        p = Pilar()
        self.campo_nome = QLineEdit(p.nome)
        self.campo_b = _spin(10, 300, p.b * 100, 1)
        self.campo_h = _spin(10, 300, p.h * 100, 1)
        self.campo_le_h = _spin(0.1, 30, p.le_h, 2, 0.5)
        self.campo_le_b = _spin(0.1, 30, p.le_b, 2, 0.5)
        self.campo_nk = _spin(0, 100000, p.nk / 1e3, 1, 50)
        self.campo_ma_h = _spin(-5000, 5000, p.ma_h / 1e3, 1, 5)
        self.campo_mb_h = _spin(-5000, 5000, p.mb_h / 1e3, 1, 5)
        self.campo_ma_b = _spin(-5000, 5000, p.ma_b / 1e3, 1, 5)
        self.campo_mb_b = _spin(-5000, 5000, p.mb_b / 1e3, 1, 5)
        self.campo_fck = _spin(20, 50, p.fck_MPa, 0, 5)
        self.combo_classe = QComboBox()
        self.combo_classe.addItems(list(COBRIMENTO_PILAR_CM))
        self.combo_classe.setCurrentText(p.classe)

        form_w = QWidget()
        f = QFormLayout(form_w)

        def linha(rotulo, campo, unidade=""):
            h = QHBoxLayout()
            h.setContentsMargins(0, 0, 0, 0)
            h.addWidget(campo)
            h.addWidget(QLabel(unidade))
            cont = QWidget()
            cont.setLayout(h)
            f.addRow(rotulo, cont)

        linha("Nome", self.campo_nome)
        linha("Largura b", self.campo_b, "cm")
        linha("Altura h", self.campo_h, "cm")
        linha("Comprimento de flambagem le (plano de h)", self.campo_le_h, "m")
        linha("Comprimento de flambagem le (plano de b)", self.campo_le_b, "m")
        linha("Força normal Nk (compressão)", self.campo_nk, "kN")
        linha("Momento MA, plano de h (extremidade A)", self.campo_ma_h, "kN·m")
        linha("Momento MB, plano de h (extremidade B)", self.campo_mb_h, "kN·m")
        linha("Momento MA, plano de b (extremidade A)", self.campo_ma_b, "kN·m")
        linha("Momento MB, plano de b (extremidade B)", self.campo_mb_b, "kN·m")
        linha("fck (C20 a C50)", self.campo_fck, "MPa")
        linha("Agressividade", self.combo_classe, "classe")
        botao = QPushButton("Dimensionar pilar")
        botao.clicked.connect(self.calcular_pedido.emit)
        f.addRow(botao)
        self.canvas = FigureCanvasQTAgg(Figure(figsize=(9, 3.4), layout="constrained"))
        divisor = QSplitter()
        divisor.addWidget(form_w)
        divisor.addWidget(self.canvas)
        divisor.setStretchFactor(1, 1)
        raiz = QVBoxLayout(self)
        raiz.addWidget(divisor)

    def ler(self) -> Pilar:
        return Pilar(self.campo_nome.text() or "Pilar", self.campo_b.value() / 100, self.campo_h.value() / 100,
                     self.campo_le_h.value(), self.campo_le_b.value(), self.campo_nk.value() * 1e3,
                     self.campo_ma_h.value() * 1e3, self.campo_mb_h.value() * 1e3,
                     self.campo_ma_b.value() * 1e3, self.campo_mb_b.value() * 1e3,
                     self.campo_fck.value(), self.combo_classe.currentText())

    def escrever(self, p: Pilar) -> None:
        self.campo_nome.setText(p.nome)
        self.campo_b.setValue(p.b * 100)
        self.campo_h.setValue(p.h * 100)
        self.campo_le_h.setValue(p.le_h)
        self.campo_le_b.setValue(p.le_b)
        self.campo_nk.setValue(p.nk / 1e3)
        self.campo_ma_h.setValue(p.ma_h / 1e3)
        self.campo_mb_h.setValue(p.mb_h / 1e3)
        self.campo_ma_b.setValue(p.ma_b / 1e3)
        self.campo_mb_b.setValue(p.mb_b / 1e3)
        self.campo_fck.setValue(p.fck_MPa)
        self.combo_classe.setCurrentText(p.classe)

    def para_dict(self) -> dict:
        return asdict(self.ler())

    def de_dict(self, dados: dict) -> None:
        self.escrever(Pilar(**dados))

    def desenhar(self, r: ResultadoPilarCalc | None) -> None:
        fig = self.canvas.figure
        fig.clear()
        if r is None or not r.barras:
            self.canvas.draw_idle()
            return
        p = r.pilar
        ax = fig.add_subplot(1, 3, 1)
        ax.add_patch(Rectangle((-p.b * 50, -p.h * 50), p.b * 100, p.h * 100, fill=False, lw=1.5))
        phi = r.config[0]
        for bb in r.barras:
            ax.add_patch(Circle((bb.x * 100, bb.y * 100), phi / 20, color="#c0392b"))
        ax.set_xlim(-p.b * 60, p.b * 60)
        ax.set_ylim(-p.h * 60, p.h * 60)
        ax.set_aspect("equal")
        ax.set_title(f"{len(r.barras)}φ{phi:g} (cm)", fontsize=8)
        for k, d in enumerate(("h", "b"), 2):
            axk = fig.add_subplot(1, 3, k)
            N, M = r.curvas[d]
            axk.plot(M / 1e3, N / 1e3, color="#2f6fc4")
            axk.plot(r.md_tot[d] / 1e3, r.nd / 1e3, "o", color="#c0392b")
            axk.set_xlabel("M (kN·m)")
            if k == 2:
                axk.set_ylabel("N (kN)")
            axk.set_title(f"Interação, plano de {d}", fontsize=8)
            axk.set_ylim(bottom=0)
            axk.grid(alpha=0.3)
        self.canvas.draw_idle()

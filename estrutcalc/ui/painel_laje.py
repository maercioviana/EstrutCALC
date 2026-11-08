"""Aba "Laje": formulário da laje maciça e mapas de momentos e flecha."""
from dataclasses import asdict

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QSplitter, QVBoxLayout, QWidget)

from estrutcalc.core.calculo_laje import COBRIMENTO_LAJE_CM, ResultadoLajeCalc
from estrutcalc.core.laje import Laje

_ROTULOS = {"x0": "Borda x0 (esquerda)", "x1": "Borda x1 (direita)",
            "y0": "Borda y0 (inferior)", "y1": "Borda y1 (superior)"}


def _spin(minimo, maximo, valor, casas=2, passo=0.5):
    s = QDoubleSpinBox()
    s.setRange(minimo, maximo)
    s.setDecimals(casas)
    s.setSingleStep(passo)
    s.setValue(valor)
    return s


class PainelLaje(QWidget):
    calcular_pedido = Signal()

    def __init__(self):
        super().__init__()
        padrao = Laje()
        self.campo_nome = QLineEdit(padrao.nome)
        self.campo_lx = _spin(0.5, 30, padrao.lx)
        self.campo_ly = _spin(0.5, 30, padrao.ly)
        self.campo_h = _spin(5, 60, padrao.h * 100, 1, 1)
        self.combos_borda = {}
        for b in _ROTULOS:
            c = QComboBox()
            c.addItems(["apoiada", "engastada"])
            self.combos_borda[b] = c
        self.campo_peso_proprio = QCheckBox("Incluir peso próprio (25 kN/m³ · h)")
        self.campo_peso_proprio.setChecked(padrao.peso_proprio)
        self.campo_g = _spin(0, 100, padrao.g_adicional / 1e3, 2)
        self.campo_q = _spin(0, 100, padrao.q / 1e3, 2)
        self.campo_fck = _spin(20, 90, padrao.fck_MPa, 0, 5)
        self.combo_classe = QComboBox()
        self.combo_classe.addItems(list(COBRIMENTO_LAJE_CM))
        self.combo_classe.setCurrentText(padrao.classe)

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
        linha("Vão lx (direção x)", self.campo_lx, "m")
        linha("Vão ly (direção y)", self.campo_ly, "m")
        linha("Espessura h", self.campo_h, "cm")
        for b, rot in _ROTULOS.items():
            linha(rot, self.combos_borda[b])
        f.addRow(self.campo_peso_proprio)
        linha("Carga permanente adicional", self.campo_g, "kN/m²")
        linha("Carga variável q", self.campo_q, "kN/m²")
        linha("fck", self.campo_fck, "MPa")
        linha("Agressividade", self.combo_classe, "classe")
        botao = QPushButton("Calcular laje")
        botao.clicked.connect(self.calcular_pedido.emit)
        f.addRow(botao)
        self.canvas = FigureCanvasQTAgg(Figure(figsize=(9, 3.2), layout="constrained"))

        divisor = QSplitter()
        divisor.addWidget(form_w)
        divisor.addWidget(self.canvas)
        divisor.setStretchFactor(1, 1)
        raiz = QVBoxLayout(self)
        raiz.addWidget(divisor)

    # ---------- modelo <-> formulário ----------
    def ler(self) -> Laje:
        return Laje(self.campo_nome.text() or "Laje", self.campo_lx.value(), self.campo_ly.value(),
                    self.campo_h.value() / 100, {b: c.currentText() for b, c in self.combos_borda.items()},
                    self.campo_g.value() * 1e3, self.campo_q.value() * 1e3, self.campo_peso_proprio.isChecked(),
                    self.campo_fck.value(), self.combo_classe.currentText())

    def escrever(self, l: Laje) -> None:
        self.campo_nome.setText(l.nome)
        self.campo_lx.setValue(l.lx)
        self.campo_ly.setValue(l.ly)
        self.campo_h.setValue(l.h * 100)
        for b, c in self.combos_borda.items():
            c.setCurrentText(l.bordas.get(b, "apoiada"))
        self.campo_peso_proprio.setChecked(l.peso_proprio)
        self.campo_g.setValue(l.g_adicional / 1e3)
        self.campo_q.setValue(l.q / 1e3)
        self.campo_fck.setValue(l.fck_MPa)
        self.combo_classe.setCurrentText(l.classe)

    def para_dict(self) -> dict:
        return asdict(self.ler())

    def de_dict(self, dados: dict) -> None:
        self.escrever(Laje(**dados))

    # ---------- mapas ----------
    def desenhar(self, r: ResultadoLajeCalc | None) -> None:
        fig = self.canvas.figure
        fig.clear()
        if r is None:
            self.canvas.draw_idle()
            return
        u = r.unitario
        dados = [(r.mx / 1e3, "Mx (kN·m/m)", "RdBu_r"), (r.my / 1e3, "My (kN·m/m)", "RdBu_r"),
                 (r.w * 1000, "Flecha elástica (mm)", "viridis")]
        for k, (z, titulo, mapa) in enumerate(dados, 1):
            ax = fig.add_subplot(1, 3, k)
            lim = max(abs(z.min()), abs(z.max())) or 1.0
            kw = dict(vmin=-lim, vmax=lim) if mapa == "RdBu_r" else {}
            cs = ax.contourf(u.x, u.y, z, 14, cmap=mapa, **kw)
            fig.colorbar(cs, ax=ax, shrink=0.8)
            ax.set_title(titulo, fontsize=8)
            ax.set_aspect("equal")
            ax.set_xlabel("x (m)")
            if k == 1:
                ax.set_ylabel("y (m)")
        self.canvas.draw_idle()

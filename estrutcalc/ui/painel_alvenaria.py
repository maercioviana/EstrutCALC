"""Aba "Alvenaria": parede de alvenaria estrutural (NBR 16868) e gráfico de aproveitamento."""
from dataclasses import asdict

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QSplitter, QVBoxLayout, QWidget)

from estrutcalc.core.calculo_alvenaria import ResultadoAlvenaria
from estrutcalc.core.desenho_utilizacao import desenhar_utilizacao
from estrutcalc.core.parede_alvenaria import ParedeAlvenaria


def _spin(minimo, maximo, valor, casas=2, passo=1.0):
    s = QDoubleSpinBox()
    s.setRange(minimo, maximo)
    s.setDecimals(casas)
    s.setSingleStep(passo)
    s.setValue(valor)
    return s


class PainelAlvenaria(QWidget):
    calcular_pedido = Signal()

    def __init__(self):
        super().__init__()
        p = ParedeAlvenaria()
        self.campo_nome = QLineEdit(p.nome)
        self.campo_L = _spin(0.3, 100, p.L)
        self.campo_t = _spin(5, 60, p.t * 100, 1)
        self.campo_h = _spin(0.5, 20, p.h)
        self.combo_topo = QComboBox()
        self.combo_topo.addItems(["travado", "livre"])
        self.campo_armada = QCheckBox("Parede armada (calcula a armadura de flexo-compressão)")
        self.campo_armada.setChecked(p.armada)
        self.campo_d = _spin(0.1, 100, p.d)
        self.campo_fbk = _spin(1, 40, p.fbk_MPa, 1)
        self.campo_fpk = _spin(0, 60, p.fpk_MPa, 1)
        self.combo_material = QComboBox()
        self.combo_material.addItems(["bloco", "tijolo"])
        self.combo_argamassa = QComboBox()
        self.combo_argamassa.addItems(["total", "parcial"])
        self.campo_fyk = _spin(250, 600, p.fyk_MPa, 0, 50)
        self.campo_nd = _spin(0, 100000, p.nd / 1e3, 1, 10)
        self.campo_md = _spin(-100000, 100000, p.md / 1e3, 1, 10)
        self.campo_vd = _spin(-100000, 100000, p.vd / 1e3, 1, 5)
        self.campo_nperm = _spin(0, 100000, p.n_perm / 1e3, 1, 10)
        self.campo_fvk0 = _spin(0, 5, p.fvk0_MPa, 2, 0.05)
        self.campo_fvk_lim = _spin(0, 10, p.fvk_limite_MPa, 2, 0.1)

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
        linha("Comprimento L", self.campo_L, "m")
        linha("Espessura t", self.campo_t, "cm")
        linha("Altura h", self.campo_h, "m")
        linha("Topo da parede", self.combo_topo)
        f.addRow(self.campo_armada)
        linha("d (borda comprimida → armadura)", self.campo_d, "m")
        linha("fbk do bloco", self.campo_fbk, "MPa")
        linha("fpk do prisma (0 = estimar de fbk)", self.campo_fpk, "MPa")
        linha("Unidade", self.combo_material)
        linha("Argamassamento", self.combo_argamassa)
        linha("fyk do aço", self.campo_fyk, "MPa")
        linha("Normal Nd (compressão)", self.campo_nd, "kN")
        linha("Momento Md no plano", self.campo_md, "kN·m")
        linha("Cortante Vd", self.campo_vd, "kN")
        linha("Parcela permanente de Nd", self.campo_nperm, "kN")
        linha("fvk0 (confira na norma)", self.campo_fvk0, "MPa")
        linha("Limite de fvk (confira na norma)", self.campo_fvk_lim, "MPa")
        botao = QPushButton("Verificar parede")
        botao.clicked.connect(self.calcular_pedido.emit)
        f.addRow(botao)
        self.canvas = FigureCanvasQTAgg(Figure(figsize=(8, 4), layout="constrained"))
        divisor = QSplitter()
        divisor.addWidget(form_w)
        divisor.addWidget(self.canvas)
        divisor.setStretchFactor(1, 1)
        raiz = QVBoxLayout(self)
        raiz.addWidget(divisor)

    def ler(self) -> ParedeAlvenaria:
        return ParedeAlvenaria(
            self.campo_nome.text() or "Parede", self.campo_L.value(), self.campo_t.value() / 100, self.campo_h.value(),
            self.combo_topo.currentText(), self.campo_armada.isChecked(), self.campo_d.value(), self.campo_fbk.value(),
            self.campo_fpk.value(), self.combo_material.currentText(), self.combo_argamassa.currentText(),
            self.campo_fyk.value(), self.campo_nd.value() * 1e3, self.campo_md.value() * 1e3, self.campo_vd.value() * 1e3,
            self.campo_nperm.value() * 1e3, self.campo_fvk0.value(), self.campo_fvk_lim.value())

    def escrever(self, p: ParedeAlvenaria) -> None:
        self.campo_nome.setText(p.nome)
        for campo, valor in ((self.campo_L, p.L), (self.campo_t, p.t * 100), (self.campo_h, p.h), (self.campo_d, p.d),
                             (self.campo_fbk, p.fbk_MPa), (self.campo_fpk, p.fpk_MPa), (self.campo_fyk, p.fyk_MPa),
                             (self.campo_nd, p.nd / 1e3), (self.campo_md, p.md / 1e3), (self.campo_vd, p.vd / 1e3),
                             (self.campo_nperm, p.n_perm / 1e3), (self.campo_fvk0, p.fvk0_MPa),
                             (self.campo_fvk_lim, p.fvk_limite_MPa)):
            campo.setValue(valor)
        self.combo_topo.setCurrentText(p.topo)
        self.combo_material.setCurrentText(p.material)
        self.combo_argamassa.setCurrentText(p.argamassamento)
        self.campo_armada.setChecked(p.armada)

    def para_dict(self) -> dict:
        return asdict(self.ler())

    def de_dict(self, dados: dict) -> None:
        self.escrever(ParedeAlvenaria(**dados))

    def desenhar(self, r: ResultadoAlvenaria | None) -> None:
        fig = self.canvas.figure
        fig.clear()
        if r is None:
            self.canvas.draw_idle()
            return
        p = r.parede
        ax = fig.add_subplot(1, 2, 1)
        ax.add_patch(Rectangle((0, 0), p.L, p.h, facecolor="#e2b9a0", edgecolor="#8a4b2b"))
        for i in range(1, int(p.h / 0.2)):
            ax.plot([0, p.L], [i * 0.2, i * 0.2], color="#8a4b2b", lw=0.4)
        ax.set_xlim(-0.2, p.L + 0.2)
        ax.set_ylim(-0.2, p.h + 0.2)
        ax.set_aspect("equal")
        ax.set_title(f"Parede {p.L:g} × {p.h:g} m, t = {p.t * 100:g} cm (fd = {r.fd / 1e6:.2f} MPa)", fontsize=8)
        ax.set_xlabel("m")
        desenhar_utilizacao(fig.add_subplot(1, 2, 2), r.utilizacao or {"(sem esforços)": 0.0})
        self.canvas.draw_idle()

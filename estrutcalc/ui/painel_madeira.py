"""Aba "Madeira": peça retangular (NBR 7190), assistente de viga biapoiada e gráfico de aproveitamento."""
from dataclasses import asdict

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QComboBox, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QSplitter, QVBoxLayout, QWidget)

from estrutcalc.core.barra_madeira import BarraMadeira
from estrutcalc.core.calculo_madeira import ResultadoMadeira
from estrutcalc.core.desenho_utilizacao import desenhar_utilizacao
from estrutcalc.materials.madeira import CLASSES, KMOD1, KMOD2, kmod

PERSONALIZADA = "Personalizada"


def _spin(minimo, maximo, valor, casas=1, passo=1.0):
    s = QDoubleSpinBox()
    s.setRange(minimo, maximo)
    s.setDecimals(casas)
    s.setSingleStep(passo)
    s.setValue(valor)
    return s


class PainelMadeira(QWidget):
    calcular_pedido = Signal()

    def __init__(self):
        super().__init__()
        b = BarraMadeira()
        self.campo_nome = QLineEdit(b.nome)
        self.campo_b = _spin(2, 100, b.b * 100)
        self.campo_h = _spin(2, 200, b.h * 100)
        self.combo_classe = QComboBox()
        self.combo_classe.addItems(list(CLASSES) + [PERSONALIZADA])
        self.combo_classe.setCurrentText(b.classe_nome)
        self.campo_fc0k = _spin(1, 200, b.fc0k_MPa, 1)
        self.campo_ft0k = _spin(1, 200, b.ft0k_MPa, 1)
        self.campo_fv0k = _spin(0.1, 50, b.fv0k_MPa, 1)
        self.campo_ec0m = _spin(500, 40000, b.ec0m_MPa, 0, 500)
        self.combo_carga = QComboBox()
        self.combo_carga.addItems(list(KMOD1))
        self.combo_carga.setCurrentText(b.carregamento)
        self.combo_umidade = QComboBox()
        self.combo_umidade.addItems(list(KMOD2))
        self.rotulo_kmod = QLabel()
        self.campo_nd = _spin(-100000, 100000, b.nd / 1e3, 1, 10)
        self.campo_mx = _spin(-100000, 100000, b.mx / 1e3, 2, 1)
        self.campo_my = _spin(-100000, 100000, b.my / 1e3, 2, 1)
        self.campo_vd = _spin(-100000, 100000, b.vd / 1e3, 1, 5)
        self.campo_l0x = _spin(0.05, 100, b.l0x, 2, 0.5)
        self.campo_l0y = _spin(0.05, 100, b.l0y, 2, 0.5)
        self.campo_vao = _spin(0, 100, 4.0, 2, 0.5)
        self.campo_g = _spin(0, 1000, 1.0, 2)
        self.campo_q = _spin(0, 1000, 1.0, 2)
        self._vao_flecha = 0.0
        self._q_servico = 0.0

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
        linha("Altura h (plano de Mx)", self.campo_h, "cm")
        linha("Classe de resistência", self.combo_classe)
        linha("fc0,k", self.campo_fc0k, "MPa")
        linha("ft0,k", self.campo_ft0k, "MPa")
        linha("fv0,k", self.campo_fv0k, "MPa")
        linha("Ec0,m", self.campo_ec0m, "MPa")
        linha("Duração do carregamento", self.combo_carga)
        linha("Classe de umidade", self.combo_umidade)
        linha("kmod", self.rotulo_kmod)
        linha("Normal Nd (+ compressão, − tração)", self.campo_nd, "kN")
        linha("Momento Mx,d (plano de h)", self.campo_mx, "kN·m")
        linha("Momento My,d (plano de b)", self.campo_my, "kN·m")
        linha("Cortante Vd", self.campo_vd, "kN")
        linha("L0 de flambagem em x (plano de h)", self.campo_l0x, "m")
        linha("L0 de flambagem em y (plano de b)", self.campo_l0y, "m")
        linha("Assistente: vão da viga", self.campo_vao, "m")
        linha("g característico", self.campo_g, "kN/m")
        linha("q característico (sobrecarga)", self.campo_q, "kN/m")
        assist = QPushButton("Preencher esforços de viga biapoiada")
        assist.clicked.connect(self.preencher_viga_biapoiada)
        f.addRow(assist)
        botao = QPushButton("Verificar peça")
        botao.clicked.connect(self.calcular_pedido.emit)
        f.addRow(botao)
        self.combo_classe.currentTextChanged.connect(self._ao_mudar_classe)
        self.combo_carga.currentTextChanged.connect(lambda _=None: self._atualizar_kmod())
        self.combo_umidade.currentTextChanged.connect(lambda _=None: self._atualizar_kmod())
        self.canvas = FigureCanvasQTAgg(Figure(figsize=(8, 4), layout="constrained"))
        divisor = QSplitter()
        divisor.addWidget(form_w)
        divisor.addWidget(self.canvas)
        divisor.setStretchFactor(1, 1)
        raiz = QVBoxLayout(self)
        raiz.addWidget(divisor)
        self._ao_mudar_classe(self.combo_classe.currentText())
        self._atualizar_kmod()

    def _atualizar_kmod(self) -> None:
        self.rotulo_kmod.setText(f"{kmod(self.combo_carga.currentText(), self.combo_umidade.currentText()):.2f}")

    def _ao_mudar_classe(self, nome: str) -> None:
        c = CLASSES.get(nome)
        if c is not None:
            self.campo_fc0k.setValue(c.fc0k / 1e6)
            self.campo_ft0k.setValue(c.ft0k / 1e6)
            self.campo_fv0k.setValue(c.fv0k / 1e6)
            self.campo_ec0m.setValue(c.ec0m / 1e6)

    def preencher_viga_biapoiada(self) -> None:
        L, g, q = self.campo_vao.value(), self.campo_g.value(), self.campo_q.value()
        qd = 1.4 * g + 1.5 * q            # γg = 1,4 e γq = 1,5 (sobrecarga), NBR 7190-1:2022
        self.campo_nd.setValue(0.0)
        self.campo_mx.setValue(qd * L**2 / 8)
        self.campo_my.setValue(0.0)
        self.campo_vd.setValue(qd * L / 2)
        self._vao_flecha, self._q_servico = L, (g + 0.3 * q) * 1e3   # quase permanente, ψ2 = 0,3

    def ler(self) -> BarraMadeira:
        return BarraMadeira(self.campo_nome.text() or "Peça", self.campo_b.value() / 100, self.campo_h.value() / 100,
                            self.combo_classe.currentText(), self.campo_fc0k.value(), self.campo_ft0k.value(),
                            self.campo_fv0k.value(), self.campo_ec0m.value(), self.combo_carga.currentText(),
                            self.combo_umidade.currentText(), self.campo_nd.value() * 1e3, self.campo_mx.value() * 1e3,
                            self.campo_my.value() * 1e3, self.campo_vd.value() * 1e3, self.campo_l0x.value(),
                            self.campo_l0y.value(), self._vao_flecha, self._q_servico)

    def escrever(self, b: BarraMadeira) -> None:
        self.campo_nome.setText(b.nome)
        self.combo_classe.blockSignals(True)
        self.combo_classe.setCurrentText(b.classe_nome if self.combo_classe.findText(b.classe_nome) >= 0
                                         else PERSONALIZADA)
        self.combo_classe.blockSignals(False)
        for campo, valor in ((self.campo_b, b.b * 100), (self.campo_h, b.h * 100), (self.campo_fc0k, b.fc0k_MPa),
                             (self.campo_ft0k, b.ft0k_MPa), (self.campo_fv0k, b.fv0k_MPa), (self.campo_ec0m, b.ec0m_MPa),
                             (self.campo_nd, b.nd / 1e3), (self.campo_mx, b.mx / 1e3), (self.campo_my, b.my / 1e3),
                             (self.campo_vd, b.vd / 1e3), (self.campo_l0x, b.l0x), (self.campo_l0y, b.l0y)):
            campo.setValue(valor)
        self.combo_carga.setCurrentText(b.carregamento)
        self.combo_umidade.setCurrentText(b.umidade)
        self._vao_flecha, self._q_servico = b.vao, b.q_servico
        self._atualizar_kmod()

    def para_dict(self) -> dict:
        return asdict(self.ler())

    def de_dict(self, dados: dict) -> None:
        self.escrever(BarraMadeira(**dados))

    def desenhar(self, r: ResultadoMadeira | None) -> None:
        fig = self.canvas.figure
        fig.clear()
        if r is None:
            self.canvas.draw_idle()
            return
        ax = fig.add_subplot(1, 2, 1)
        b, h = r.secao.b * 100, r.secao.h * 100
        ret = Rectangle((-b / 2, -h / 2), b, h, facecolor="#d9b382", edgecolor="#8a5a2b")
        ax.add_patch(ret)
        ax.set_xlim(-max(b, h) * 0.7, max(b, h) * 0.7)
        ax.set_ylim(-max(b, h) * 0.7, max(b, h) * 0.7)
        ax.set_aspect("equal")
        ax.set_title(f"Seção {b:g}×{h:g} cm (kmod = {r.kmod:.2f})", fontsize=8)
        ax.set_xlabel("cm")
        desenhar_utilizacao(fig.add_subplot(1, 2, 2), r.utilizacao)
        self.canvas.draw_idle()

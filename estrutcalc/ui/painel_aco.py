"""Aba "Aço": barra de perfil I (NBR 8800), assistente de viga biapoiada e gráfico de aproveitamento."""
from dataclasses import asdict

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QSplitter, QVBoxLayout, QWidget)

from estrutcalc.core.barra_aco import BarraAco
from estrutcalc.core.selecao_perfil import sugerir_perfil
from estrutcalc.materials.perfis_w import AVISO_CATALOGO, PERFIS, POR_NOME
from estrutcalc.core.calculo_aco import ResultadoAco
from estrutcalc.core.desenho_utilizacao import desenhar_utilizacao
from estrutcalc.materials.aco_estrutural import PREDEFINIDOS

PERSONALIZADO = "Personalizado"


def _spin(minimo, maximo, valor, casas=1, passo=1.0):
    s = QDoubleSpinBox()
    s.setRange(minimo, maximo)
    s.setDecimals(casas)
    s.setSingleStep(passo)
    s.setValue(valor)
    return s


class PainelAco(QWidget):
    calcular_pedido = Signal()

    def __init__(self):
        super().__init__()
        b = BarraAco()
        self.campo_nome = QLineEdit(b.nome)
        self.campo_d = _spin(50, 2000, b.d * 1e3)
        self.campo_bf = _spin(30, 1000, b.bf * 1e3)
        self.campo_tf = _spin(3, 100, b.tf * 1e3)
        self.campo_tw = _spin(3, 100, b.tw * 1e3)
        self.campo_laminado = QCheckBox("Perfil laminado (marcado) / soldado (desmarcado)")
        self.campo_laminado.setChecked(b.laminado)
        self.combo_aco = QComboBox()
        self.combo_aco.addItems(list(PREDEFINIDOS) + [PERSONALIZADO])
        self.campo_fy = _spin(100, 1000, b.fy_MPa, 0, 5)
        self.campo_fu = _spin(100, 1200, b.fu_MPa, 0, 5)
        self.campo_nsd = _spin(-100000, 100000, b.nsd / 1e3, 1, 10)
        self.campo_mx = _spin(-100000, 100000, b.mx_sd / 1e3, 1, 10)
        self.campo_my = _spin(-100000, 100000, b.my_sd / 1e3, 1, 10)
        self.campo_vsd = _spin(-100000, 100000, b.vsd / 1e3, 1, 10)
        self.campo_klx = _spin(0.1, 100, b.klx, 2, 0.5)
        self.campo_kly = _spin(0.1, 100, b.kly, 2, 0.5)
        self.campo_klz = _spin(0.1, 100, b.klz, 2, 0.5)
        self.campo_lb = _spin(0.1, 100, b.lb, 2, 0.5)
        self.campo_cb = _spin(1.0, 3.0, b.cb, 3, 0.1)
        self.campo_furos = _spin(0, 10000, b.area_furos * 1e4, 1, 1)
        self.campo_vao = _spin(0, 100, 6.0, 2, 0.5)
        self.campo_g_viga = _spin(0, 1000, 10.0, 2)
        self.campo_q_viga = _spin(0, 1000, 5.0, 2)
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
        linha("Altura total d", self.campo_d, "mm")
        linha("Largura das mesas bf", self.campo_bf, "mm")
        linha("Espessura das mesas tf", self.campo_tf, "mm")
        linha("Espessura da alma tw", self.campo_tw, "mm")
        f.addRow(self.campo_laminado)
        linha("Aço", self.combo_aco)
        linha("fy", self.campo_fy, "MPa")
        linha("fu", self.campo_fu, "MPa")
        linha("Normal Nsd (+ compressão, − tração)", self.campo_nsd, "kN")
        linha("Momento Mx,Sd (eixo forte)", self.campo_mx, "kN·m")
        linha("Momento My,Sd (eixo fraco)", self.campo_my, "kN·m")
        linha("Cortante Vsd", self.campo_vsd, "kN")
        linha("KL em torno de x", self.campo_klx, "m")
        linha("KL em torno de y", self.campo_kly, "m")
        linha("KL de torção", self.campo_klz, "m")
        linha("Destravado Lb (FLT)", self.campo_lb, "m")
        linha("Cb", self.campo_cb)
        linha("Área de furos (tração)", self.campo_furos, "cm²")
        linha("Assistente: vão da viga", self.campo_vao, "m")
        linha("g característico", self.campo_g_viga, "kN/m")
        linha("q característico", self.campo_q_viga, "kN/m")
        self.combo_catalogo = QComboBox()
        self.combo_catalogo.addItem("(escolha um perfil W)")
        self.combo_catalogo.addItems([p_.nome for p_ in PERFIS])
        self.combo_catalogo.setToolTip(AVISO_CATALOGO)
        self.combo_catalogo.currentTextChanged.connect(self._ao_escolher_catalogo)
        linha("Catálogo de perfis W (de memória: confira)", self.combo_catalogo)
        sugere = QPushButton("Sugerir o perfil W mais leve que atende")
        sugere.clicked.connect(self.sugerir_perfil_leve)
        f.addRow(sugere)
        self.rotulo_catalogo = QLabel("")
        self.rotulo_catalogo.setWordWrap(True)
        f.addRow(self.rotulo_catalogo)
        assist = QPushButton("Preencher esforços de viga biapoiada")
        assist.clicked.connect(self.preencher_viga_biapoiada)
        f.addRow(assist)
        botao = QPushButton("Verificar barra")
        botao.clicked.connect(self.calcular_pedido.emit)
        f.addRow(botao)
        self.combo_aco.currentTextChanged.connect(self._ao_mudar_aco)
        self.canvas = FigureCanvasQTAgg(Figure(figsize=(8, 4), layout="constrained"))
        divisor = QSplitter()
        divisor.addWidget(form_w)
        divisor.addWidget(self.canvas)
        divisor.setStretchFactor(1, 1)
        raiz = QVBoxLayout(self)
        raiz.addWidget(divisor)
        self._ao_mudar_aco(self.combo_aco.currentText())

    def _ao_mudar_aco(self, nome: str) -> None:
        a = PREDEFINIDOS.get(nome)
        if a is not None:
            self.campo_fy.setValue(a.fy / 1e6)
            self.campo_fu.setValue(a.fu / 1e6)

    def _aplicar_perfil(self, p) -> None:
        for campo, valor in ((self.campo_d, p.d), (self.campo_bf, p.bf), (self.campo_tf, p.tf), (self.campo_tw, p.tw)):
            campo.setValue(valor)
        self.campo_laminado.setChecked(True)

    def _ao_escolher_catalogo(self, nome: str) -> None:
        if nome in POR_NOME:
            self._aplicar_perfil(POR_NOME[nome])
            self.rotulo_catalogo.setText(f"{nome} aplicado. {AVISO_CATALOGO}")

    def sugerir_perfil_leve(self) -> None:
        try:
            perfil, _ = sugerir_perfil(self.ler())
        except ValueError as e:
            self.rotulo_catalogo.setText(str(e))
            return
        self.combo_catalogo.blockSignals(True)
        self.combo_catalogo.setCurrentText(perfil.nome)
        self.combo_catalogo.blockSignals(False)
        self._aplicar_perfil(perfil)
        self.rotulo_catalogo.setText(f"Perfil mais leve que atende: {perfil.nome} ({perfil.massa:g} kg/m). {AVISO_CATALOGO}")
        self.calcular_pedido.emit()

    def preencher_viga_biapoiada(self) -> None:
        L, g, q = self.campo_vao.value(), self.campo_g_viga.value(), self.campo_q_viga.value()
        qd = 1.4 * (g + q)
        self.campo_nsd.setValue(0.0)
        self.campo_mx.setValue(qd * L**2 / 8)
        self.campo_vsd.setValue(qd * L / 2)
        self.campo_lb.setValue(max(L, 0.1))
        self.campo_cb.setValue(12.5 / 11)  # carga uniforme em viga biapoiada
        self._vao_flecha, self._q_servico = L, (g + q) * 1e3

    def ler(self) -> BarraAco:
        return BarraAco(self.campo_nome.text() or "Barra", self.campo_d.value() / 1e3, self.campo_bf.value() / 1e3,
                        self.campo_tf.value() / 1e3, self.campo_tw.value() / 1e3, self.campo_laminado.isChecked(),
                        self.combo_aco.currentText(), self.campo_fy.value(), self.campo_fu.value(),
                        self.campo_nsd.value() * 1e3, self.campo_mx.value() * 1e3, self.campo_my.value() * 1e3,
                        self.campo_vsd.value() * 1e3, self.campo_klx.value(), self.campo_kly.value(),
                        self.campo_klz.value(), self.campo_lb.value(), self.campo_cb.value(),
                        self.campo_furos.value() / 1e4, self._vao_flecha, self._q_servico)

    def escrever(self, b: BarraAco) -> None:
        self.campo_nome.setText(b.nome)
        for campo, valor in ((self.campo_d, b.d * 1e3), (self.campo_bf, b.bf * 1e3), (self.campo_tf, b.tf * 1e3),
                             (self.campo_tw, b.tw * 1e3), (self.campo_fy, b.fy_MPa), (self.campo_fu, b.fu_MPa),
                             (self.campo_nsd, b.nsd / 1e3), (self.campo_mx, b.mx_sd / 1e3),
                             (self.campo_my, b.my_sd / 1e3), (self.campo_vsd, b.vsd / 1e3), (self.campo_klx, b.klx),
                             (self.campo_kly, b.kly), (self.campo_klz, b.klz), (self.campo_lb, b.lb),
                             (self.campo_cb, b.cb), (self.campo_furos, b.area_furos * 1e4)):
            campo.setValue(valor)
        self.campo_laminado.setChecked(b.laminado)
        self.combo_aco.blockSignals(True)
        self.combo_aco.setCurrentText(b.aco_nome if self.combo_aco.findText(b.aco_nome) >= 0 else PERSONALIZADO)
        self.combo_aco.blockSignals(False)
        self._vao_flecha, self._q_servico = b.vao, b.q_servico

    def para_dict(self) -> dict:
        return asdict(self.ler())

    def de_dict(self, dados: dict) -> None:
        self.escrever(BarraAco(**dados))

    def desenhar(self, r: ResultadoAco | None) -> None:
        fig = self.canvas.figure
        fig.clear()
        if r is None:
            self.canvas.draw_idle()
            return
        p = r.perfil
        ax = fig.add_subplot(1, 2, 1)
        d, bf, tf, tw = (x * 1e3 for x in (p.d, p.bf, p.tf, p.tw))
        for ret in (Rectangle((-bf / 2, d / 2 - tf), bf, tf), Rectangle((-bf / 2, -d / 2), bf, tf),
                    Rectangle((-tw / 2, -d / 2 + tf), tw, d - 2 * tf)):
            ret.set_facecolor("#9bbbe6")
            ret.set_edgecolor("#2f6fc4")
            ax.add_patch(ret)
        ax.set_xlim(-bf * 0.7, bf * 0.7)
        ax.set_ylim(-d * 0.6, d * 0.6)
        ax.set_aspect("equal")
        ax.set_title(f"Perfil I {d:g}×{bf:g}×{tf:g}×{tw:g} mm", fontsize=8)
        ax.set_xlabel("mm")
        desenhar_utilizacao(fig.add_subplot(1, 2, 2), r.utilizacao)
        self.canvas.draw_idle()

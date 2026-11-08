"""Aba "Fundações": sapata isolada (NBR 6122/6118), planta com armadura e gráfico de aproveitamento."""
from dataclasses import asdict

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QComboBox, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QScrollArea, QSplitter, QVBoxLayout, QWidget)

from estrutcalc.core.calculo_sapata import ResultadoSapata
from estrutcalc.core.desenho_sapata import desenhar_planta
from estrutcalc.core.desenho_utilizacao import desenhar_utilizacao
from estrutcalc.core.sapata import Sapata


def _spin(minimo, maximo, valor, casas=2, passo=1.0):
    s = QDoubleSpinBox()
    s.setRange(minimo, maximo)
    s.setDecimals(casas)
    s.setSingleStep(passo)
    s.setValue(valor)
    return s


class PainelFundacoes(QWidget):
    calcular_pedido = Signal()

    def __init__(self):
        super().__init__()
        p = Sapata()
        self.combo_tipo = QComboBox()
        self.combo_tipo.addItems(["Sapata isolada"])
        self.combo_tipo.setToolTip("Os demais tipos (corrida, bloco sobre estacas, associada, divisa, radier) têm abas próprias.")
        self.campo_nome = QLineEdit(p.nome)
        self.campo_A = _spin(0, 20, p.A * 100, 0, 5)            # cm; 0 = automático
        self.campo_B = _spin(0, 20, p.B * 100, 0, 5)
        self.campo_h = _spin(0, 300, p.h * 100, 0, 5)
        self.campo_A.setRange(0, 2000)
        self.campo_B.setRange(0, 2000)
        self.campo_ap = _spin(10, 300, p.ap * 100, 1)
        self.campo_bp = _spin(10, 300, p.bp * 100, 1)
        self.campo_nk = _spin(0, 1e6, p.nk / 1e3, 1, 50)
        self.campo_mkx = _spin(-1e6, 1e6, p.mkx / 1e3, 1, 10)
        self.campo_mky = _spin(-1e6, 1e6, p.mky / 1e3, 1, 10)
        self.campo_hkx = _spin(-1e6, 1e6, p.hkx / 1e3, 1, 5)
        self.campo_hky = _spin(-1e6, 1e6, p.hky / 1e3, 1, 5)
        self.campo_sigma = _spin(0.01, 5, p.sigma_adm_MPa, 3, 0.05)
        self.campo_prof = _spin(0.3, 20, p.prof, 2, 0.1)
        self.campo_gsolo = _spin(10, 25, p.gamma_solo / 1e3, 1)
        self.campo_fck = _spin(20, 90, p.fck_MPa, 0, 5)
        self.campo_fyk = _spin(250, 600, p.fyk_MPa, 0, 50)
        self.campo_cob = _spin(2, 10, p.cobrimento * 100, 1)
        self.campo_gf = _spin(1, 2, p.gamma_f, 2, 0.05)
        self.campo_pp = _spin(0, 30, p.pp_pct * 100, 1)
        self.campo_phi = _spin(0, 50, p.atrito_graus, 1)
        self.campo_coes = _spin(0, 500, p.coesao_kPa, 1)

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

        linha("Tipo", self.combo_tipo)
        linha("Nome", self.campo_nome)
        linha("A (0 = automático)", self.campo_A, "cm")
        linha("B (0 = automático)", self.campo_B, "cm")
        linha("h (0 = automático)", self.campo_h, "cm")
        linha("Pilar ap (direção A)", self.campo_ap, "cm")
        linha("Pilar bp (direção B)", self.campo_bp, "cm")
        linha("Normal Nk (característica)", self.campo_nk, "kN")
        linha("Momento Mkx (excentr. em B)", self.campo_mkx, "kN·m")
        linha("Momento Mky (excentr. em A)", self.campo_mky, "kN·m")
        linha("Horizontal Hkx", self.campo_hkx, "kN")
        linha("Horizontal Hky", self.campo_hky, "kN")
        linha("Tensão admissível do solo", self.campo_sigma, "MPa")
        linha("Profundidade de assentamento", self.campo_prof, "m")
        linha("Peso específico do solo", self.campo_gsolo, "kN/m³")
        linha("Ângulo de atrito (confira no laudo)", self.campo_phi, "°")
        linha("Coesão (confira no laudo)", self.campo_coes, "kPa")
        linha("fck", self.campo_fck, "MPa")
        linha("fyk", self.campo_fyk, "MPa")
        linha("Cobrimento", self.campo_cob, "cm")
        linha("γf", self.campo_gf)
        linha("Peso próprio estimado (pré-dimens.)", self.campo_pp, "% de Nk")
        botao = QPushButton("Dimensionar / verificar sapata")
        botao.clicked.connect(self.calcular_pedido.emit)
        f.addRow(botao)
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

    def ler(self) -> Sapata:
        return Sapata(
            self.campo_nome.text() or "S1", self.campo_A.value() / 100, self.campo_B.value() / 100,
            self.campo_h.value() / 100, self.campo_ap.value() / 100, self.campo_bp.value() / 100,
            self.campo_nk.value() * 1e3, self.campo_mkx.value() * 1e3, self.campo_mky.value() * 1e3,
            self.campo_hkx.value() * 1e3, self.campo_hky.value() * 1e3, self.campo_sigma.value(), self.campo_prof.value(),
            self.campo_gsolo.value() * 1e3, self.campo_fck.value(), self.campo_fyk.value(), self.campo_cob.value() / 100,
            self.campo_gf.value(), self.campo_pp.value() / 100, self.campo_phi.value(), self.campo_coes.value())

    def escrever(self, p: Sapata) -> None:
        self.campo_nome.setText(p.nome)
        for campo, valor in ((self.campo_A, p.A * 100), (self.campo_B, p.B * 100), (self.campo_h, p.h * 100),
                             (self.campo_ap, p.ap * 100), (self.campo_bp, p.bp * 100), (self.campo_nk, p.nk / 1e3),
                             (self.campo_mkx, p.mkx / 1e3), (self.campo_mky, p.mky / 1e3), (self.campo_hkx, p.hkx / 1e3),
                             (self.campo_hky, p.hky / 1e3), (self.campo_sigma, p.sigma_adm_MPa), (self.campo_prof, p.prof),
                             (self.campo_gsolo, p.gamma_solo / 1e3), (self.campo_fck, p.fck_MPa), (self.campo_fyk, p.fyk_MPa),
                             (self.campo_cob, p.cobrimento * 100), (self.campo_gf, p.gamma_f), (self.campo_pp, p.pp_pct * 100),
                             (self.campo_phi, p.atrito_graus), (self.campo_coes, p.coesao_kPa)):
            campo.setValue(valor)

    def para_dict(self) -> dict:
        return asdict(self.ler())

    def de_dict(self, dados: dict) -> None:
        self.escrever(Sapata(**dados))

    def desenhar(self, r: ResultadoSapata | None) -> None:
        fig = self.canvas.figure
        fig.clear()
        if r is not None:
            desenhar_planta(fig.add_subplot(1, 2, 1), r)
            desenhar_utilizacao(fig.add_subplot(1, 2, 2), r.utilizacao or {"(sem verificações)": 0.0})
        self.canvas.draw_idle()

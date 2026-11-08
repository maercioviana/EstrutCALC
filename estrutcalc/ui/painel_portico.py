"""Aba "Pórtico": gerador de pórtico plano regular e visualização (geometria, momentos, deformada)."""
import re
from dataclasses import asdict

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QSpinBox, QSplitter, QVBoxLayout, QWidget)

from estrutcalc.core.calculo_portico import ResultadoPortico
from estrutcalc.core.desenho_portico import desenhar_deformada, desenhar_geometria, desenhar_momentos
from estrutcalc.core.portico import Portico

VISTAS_FIXAS = ["Geometria", "Envoltória de momentos (ELU)", "Deformada pelo vento (característico)"]


def _spin(minimo, maximo, valor, casas=2, passo=1.0):
    s = QDoubleSpinBox()
    s.setRange(minimo, maximo)
    s.setDecimals(casas)
    s.setSingleStep(passo)
    s.setValue(valor)
    return s


class PainelPortico(QWidget):
    calcular_pedido = Signal()

    def __init__(self):
        super().__init__()
        p = Portico()
        self._resultado: ResultadoPortico | None = None
        self.campo_nome = QLineEdit(p.nome)
        self.campo_vaos = QLineEdit("; ".join(f"{v:g}" for v in p.vaos))
        self.campo_npav = QSpinBox()
        self.campo_npav.setRange(1, 30)
        self.campo_npav.setValue(p.n_pavimentos)
        self.campo_pe = _spin(2, 8, p.pe_direito, 2, 0.1)
        self.campo_bv = _spin(10, 100, p.b_viga * 100, 1)
        self.campo_hv = _spin(20, 200, p.h_viga * 100, 1)
        self.campo_bp = _spin(14, 200, p.b_pilar * 100, 1)
        self.campo_hp = _spin(14, 200, p.h_pilar * 100, 1)
        self.campo_g = _spin(0, 500, p.g_viga / 1e3, 2)
        self.campo_q = _spin(0, 500, p.q_viga / 1e3, 2)
        self.campo_vento = _spin(0, 5000, p.vento / 1e3, 1, 1)
        self.combo_base = QComboBox()
        self.combo_base.addItems(["engastada", "articulada"])
        self.campo_fck = _spin(20, 50, p.fck_MPa, 0, 5)
        self.combo_classe = QComboBox()
        self.combo_classe.addItems(["I", "II", "III", "IV"])
        self.combo_classe.setCurrentText(p.classe)
        self.campo_peso_proprio = QCheckBox("Incluir peso próprio (25 kN/m³)")
        self.campo_peso_proprio.setChecked(p.peso_proprio)
        dica = "Opcional: um valor por pavimento, do 1º ao último, separados por ';'. Em branco = valor uniforme acima."
        self.campos_pav = {nome: QLineEdit() for nome in ("pes_direitos", "h_vigas", "h_pilares", "g_vigas", "q_vigas", "ventos")}
        for c_ in self.campos_pav.values():
            c_.setToolTip(dica)
            c_.setPlaceholderText("uniforme")
        self.combo_vista = QComboBox()
        self.combo_vista.addItems(VISTAS_FIXAS)
        self.combo_vista.currentIndexChanged.connect(lambda _=0: self._redesenhar())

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
        linha("Vãos (separe por ;)", self.campo_vaos, "m")
        linha("Pavimentos", self.campo_npav)
        linha("Pé-direito", self.campo_pe, "m")
        linha("Viga b", self.campo_bv, "cm")
        linha("Viga h", self.campo_hv, "cm")
        linha("Pilar b (fora do plano)", self.campo_bp, "cm")
        linha("Pilar h (no plano)", self.campo_hp, "cm")
        linha("Permanente g em cada viga", self.campo_g, "kN/m")
        linha("Variável q em cada viga", self.campo_q, "kN/m")
        linha("Vento por pavimento (→)", self.campo_vento, "kN")
        linha("Base dos pilares", self.combo_base)
        linha("fck", self.campo_fck, "MPa")
        linha("Agressividade", self.combo_classe, "classe")
        f.addRow(self.campo_peso_proprio)
        for nome, rot, un in (("pes_direitos", "Pés-direitos por pavimento", "m"), ("h_vigas", "Altura das vigas por pavimento", "cm"),
                              ("h_pilares", "Altura dos pilares por pavimento", "cm"), ("g_vigas", "g das vigas por pavimento", "kN/m"),
                              ("q_vigas", "q das vigas por pavimento", "kN/m"), ("ventos", "Vento por pavimento", "kN")):
            linha(rot, self.campos_pav[nome], un)
        linha("Visualizar", self.combo_vista)
        botao = QPushButton("Calcular pórtico")
        botao.clicked.connect(self.calcular_pedido.emit)
        f.addRow(botao)
        self.canvas = FigureCanvasQTAgg(Figure(figsize=(8, 6), layout="constrained"))
        divisor = QSplitter()
        divisor.addWidget(form_w)
        divisor.addWidget(self.canvas)
        divisor.setStretchFactor(1, 1)
        raiz = QVBoxLayout(self)
        raiz.addWidget(divisor)
        self._redesenhar()

    # ---------- modelo <-> formulário ----------
    def ler(self) -> Portico:
        vaos = []
        for t in [t for t in re.split(r"[;\s]+", self.campo_vaos.text().strip().replace(",", ".")) if t]:
            try:
                vaos.append(float(t))
            except ValueError:
                raise ValueError(f'O vão "{t}" não é um número válido.') from None
        escala = dict(pes_direitos=1.0, h_vigas=0.01, h_pilares=0.01, g_vigas=1e3, q_vigas=1e3, ventos=1e3)
        listas = {}
        for nome, campo in self.campos_pav.items():
            vals = []
            for tx in [x for x in re.split(r"[;\s]+", campo.text().strip().replace(",", ".")) if x]:
                try:
                    vals.append(float(tx) * escala[nome])
                except ValueError:
                    raise ValueError(f'O valor "{tx}" ({nome}) não é um número válido.') from None
            listas[nome] = vals
        return Portico(self.campo_nome.text() or "Pórtico", vaos, self.campo_npav.value(), self.campo_pe.value(),
                       self.campo_bv.value() / 100, self.campo_hv.value() / 100, self.campo_bp.value() / 100,
                       self.campo_hp.value() / 100, self.campo_g.value() * 1e3, self.campo_q.value() * 1e3,
                       self.campo_vento.value() * 1e3, self.combo_base.currentText(), self.campo_fck.value(),
                       self.combo_classe.currentText(), self.campo_peso_proprio.isChecked(), **listas)

    def escrever(self, p: Portico) -> None:
        escala = dict(pes_direitos=1.0, h_vigas=0.01, h_pilares=0.01, g_vigas=1e3, q_vigas=1e3, ventos=1e3)
        for nome, campo in self.campos_pav.items():
            campo.setText("; ".join(f"{v / escala[nome]:g}" for v in getattr(p, nome)))
        self.campo_nome.setText(p.nome)
        self.campo_vaos.setText("; ".join(f"{v:g}" for v in p.vaos))
        self.campo_npav.setValue(p.n_pavimentos)
        self.campo_pe.setValue(p.pe_direito)
        self.campo_bv.setValue(p.b_viga * 100)
        self.campo_hv.setValue(p.h_viga * 100)
        self.campo_bp.setValue(p.b_pilar * 100)
        self.campo_hp.setValue(p.h_pilar * 100)
        self.campo_g.setValue(p.g_viga / 1e3)
        self.campo_q.setValue(p.q_viga / 1e3)
        self.campo_vento.setValue(p.vento / 1e3)
        self.combo_base.setCurrentText(p.base)
        self.campo_fck.setValue(p.fck_MPa)
        self.combo_classe.setCurrentText(p.classe)
        self.campo_peso_proprio.setChecked(p.peso_proprio)

    def para_dict(self) -> dict:
        return asdict(self.ler())

    def de_dict(self, dados: dict) -> None:
        self.escrever(Portico(**dados))

    # ---------- desenho ----------
    def definir_resultado(self, r: ResultadoPortico | None) -> None:
        self._resultado = r
        self.combo_vista.blockSignals(True)
        self.combo_vista.clear()
        self.combo_vista.addItems(VISTAS_FIXAS + ([f"ELU {n}" for n in r.combos] if r else []))
        self.combo_vista.blockSignals(False)
        self._redesenhar()

    def _redesenhar(self) -> None:
        fig = self.canvas.figure
        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        r = self._resultado
        try:
            p = r.portico if r else self.ler()
            from estrutcalc.core.portico import montar_modelo
            modelo = r.modelo if r else montar_modelo(p)
        except ValueError:
            self.canvas.draw_idle()
            return
        desenhar_geometria(ax, modelo)
        vista = self.combo_vista.currentText()
        if r is not None and vista != "Geometria":
            if vista.startswith("Deformada"):
                desenhar_deformada(ax, r)
            elif vista.startswith("Envoltória"):
                desenhar_momentos(ax, r, None)
            else:
                desenhar_momentos(ax, r, vista[4:])
        ax.set_title(vista if r else "Geometria do pórtico", fontsize=9)
        self.canvas.draw_idle()

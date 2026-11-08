"""Aba "3D": cena com os elementos dos módulos, importação/exportação IFC e DXF (matplotlib mplot3d)."""
import numpy as np
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QGroupBox, QLabel, QPushButton,
                               QScrollArea, QSplitter, QVBoxLayout, QWidget)

from estrutcalc.core.cena3d import malha

CORES = {"pilar": "#7f8c8d", "viga": "#2f6fc4", "laje": "#2e9e5b", "parede": "#c0764a", "barra": "#8e44ad"}
MODULOS = ("Pórtico", "Viga", "Pilar", "Laje", "Barra de aço", "Peça de madeira", "Parede de alvenaria")


class Painel3D(QWidget):
    montar_pedido = Signal()
    limpar_pedido = Signal()
    importar_ifc_pedido = Signal()
    importar_dxf_pedido = Signal()
    exportar_ifc_pedido = Signal()
    exportar_dxf_pedido = Signal(str)
    enviar_ingetrazo_pedido = Signal()
    ler_ingetrazo_pedido = Signal()
    capturar_ingetrazo_pedido = Signal()
    desfazer_ingetrazo_pedido = Signal()
    testar_ingetrazo_pedido = Signal()
    calcular_cargas_pedido = Signal()
    enviar_viga_pedido = Signal(str)
    enviar_pilar_pedido = Signal(str)

    def __init__(self):
        super().__init__()
        self.caixas = {}
        caixa_modulos = QGroupBox("Módulos na cena")
        lay = QVBoxLayout(caixa_modulos)
        for nome in MODULOS:
            c = QCheckBox(nome)
            c.setChecked(nome in ("Pórtico",))
            self.caixas[nome] = c
            lay.addWidget(c)
        b_montar = QPushButton("Montar cena do projeto")
        b_montar.clicked.connect(self.montar_pedido.emit)
        b_limpar = QPushButton("Limpar cena")
        b_limpar.clicked.connect(self.limpar_pedido.emit)
        lay.addWidget(b_montar)
        lay.addWidget(b_limpar)

        caixa_io = QGroupBox("Troca de arquivos")
        form = QFormLayout(caixa_io)
        self.combo_unidade = QComboBox()
        self.combo_unidade.addItems(["m", "cm", "mm"])
        self.combo_plano = QComboBox()
        self.combo_plano.addItems(["xz", "xy"])
        form.addRow("Unidade do DXF importado", self.combo_unidade)
        form.addRow("Plano do DXF importado", self.combo_plano)
        for rotulo, sinal in (("Importar IFC…", self.importar_ifc_pedido), ("Importar DXF (eixos)…", self.importar_dxf_pedido),
                              ("Exportar IFC…", self.exportar_ifc_pedido)):
            b = QPushButton(rotulo)
            b.clicked.connect(lambda _=False, s=sinal: s.emit())
            form.addRow(b)
        for vista, rotulo in (("elevacao", "Exportar DXF (elevação)…"), ("planta", "Exportar DXF (planta)…"),
                              ("3d", "Exportar DXF (malha 3D)…")):
            b = QPushButton(rotulo)
            b.clicked.connect(lambda _=False, v=vista: self.exportar_dxf_pedido.emit(v))
            form.addRow(b)
        caixa_ing = QGroupBox("IngeTrazo (ponte de IA, 127.0.0.1:4763)")
        form_ing = QFormLayout(caixa_ing)
        for rotulo, sinal in (("Testar conexão", self.testar_ingetrazo_pedido),
                              ("Enviar cena ao IngeTrazo", self.enviar_ingetrazo_pedido),
                              ("Ler modelo do IngeTrazo (caixas envolventes)", self.ler_ingetrazo_pedido),
                              ("Capturar tela do IngeTrazo", self.capturar_ingetrazo_pedido),
                              ("Desfazer o último passo no IngeTrazo", self.desfazer_ingetrazo_pedido)):
            b = QPushButton(rotulo)
            b.clicked.connect(lambda _=False, s=sinal: s.emit())
            form_ing.addRow(b)
        caixa_cargas = QGroupBox("Descida de cargas (pela cena: pilar, viga, laje, parede)")
        form_c = QFormLayout(caixa_cargas)

        def _spin(minimo, maximo, valor, casas=2):
            s = QDoubleSpinBox()
            s.setRange(minimo, maximo)
            s.setDecimals(casas)
            s.setValue(valor)
            return s

        self.campo_gamma_c = _spin(1, 40, 25.0, 1)
        self.campo_gamma_alv = _spin(1, 30, 14.0, 1)
        self.campo_g_adic = _spin(0, 20, 1.5)
        self.campo_q_laje = _spin(0, 20, 2.0)
        self.campo_tol = _spin(0.01, 1.0, 0.10)
        form_c.addRow("γ concreto (kN/m³)", self.campo_gamma_c)
        form_c.addRow("γ alvenaria (kN/m³)", self.campo_gamma_alv)
        form_c.addRow("g adicional das lajes (kN/m²)", self.campo_g_adic)
        form_c.addRow("q das lajes (kN/m²)", self.campo_q_laje)
        form_c.addRow("Tolerância de contato (m)", self.campo_tol)
        b_cargas = QPushButton("Calcular descida de cargas")
        b_cargas.clicked.connect(self.calcular_cargas_pedido.emit)
        form_c.addRow(b_cargas)
        self.combo_viga_cargas = QComboBox()
        self.combo_pilar_cargas = QComboBox()
        b_viga = QPushButton("Enviar esta viga ao módulo Viga")
        b_viga.clicked.connect(lambda: self.enviar_viga_pedido.emit(self.combo_viga_cargas.currentText()))
        b_pilar = QPushButton("Enviar este pilar ao módulo Pilar")
        b_pilar.clicked.connect(lambda: self.enviar_pilar_pedido.emit(self.combo_pilar_cargas.currentText()))
        form_c.addRow(self.combo_viga_cargas)
        form_c.addRow(b_viga)
        form_c.addRow(self.combo_pilar_cargas)
        form_c.addRow(b_pilar)
        self.rotulo_imagem = QLabel()
        self.rotulo_imagem.setAlignment(Qt.AlignmentFlag.AlignCenter)
        form_ing.addRow(self.rotulo_imagem)
        self.rotulo_info = QLabel("Cena vazia.")
        self.rotulo_info.setWordWrap(True)

        coluna = QWidget()
        col = QVBoxLayout(coluna)
        col.addWidget(caixa_modulos)
        col.addWidget(caixa_io)
        col.addWidget(caixa_ing)
        col.addWidget(caixa_cargas)
        col.addWidget(self.rotulo_info)
        col.addStretch(1)
        self.canvas = FigureCanvasQTAgg(Figure(figsize=(7, 6)))
        divisor = QSplitter()
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setMinimumWidth(380)
        rolagem.setWidget(coluna)
        divisor.addWidget(rolagem)
        divisor.addWidget(self.canvas)
        divisor.setStretchFactor(1, 1)
        raiz = QVBoxLayout(self)
        raiz.addWidget(divisor)
        self.desenhar([])

    def mostrar_imagem(self, caminho: str) -> bool:
        pix = QPixmap(caminho)
        if pix.isNull():
            return False
        self.rotulo_imagem.setPixmap(pix.scaledToWidth(300, Qt.TransformationMode.SmoothTransformation))
        return True

    def modulos_marcados(self) -> list[str]:
        return [n for n, c in self.caixas.items() if c.isChecked()]

    def desenhar(self, cena: list) -> None:
        fig = self.canvas.figure
        fig.clear()
        ax = fig.add_subplot(1, 1, 1, projection="3d")
        if not cena:
            ax.set_title("Cena vazia: monte a cena do projeto ou importe IFC/DXF", fontsize=9)
            self.rotulo_info.setText("Cena vazia.")
            self.canvas.draw_idle()
            return
        todos = []
        for e in cena:
            v, faces = malha(e)
            todos.append(v)
            poligonos = [v[f] for f in faces]
            col = Poly3DCollection(poligonos, facecolor=CORES.get(e.categoria, "#999"), edgecolor="#222",
                                   linewidths=0.3, alpha=0.9)
            ax.add_collection3d(col)
        pts = np.vstack(todos)
        mn, mx = pts.min(axis=0), pts.max(axis=0)
        centro, meio = (mn + mx) / 2, float((mx - mn).max()) / 2 or 1.0
        ax.set_xlim(centro[0] - meio, centro[0] + meio)
        ax.set_ylim(centro[1] - meio, centro[1] + meio)
        ax.set_zlim(centro[2] - meio, centro[2] + meio)
        ax.set_box_aspect((1, 1, 1))
        ax.set_xlabel("x (m)")
        ax.set_ylabel("y (m)")
        ax.set_zlabel("z (m)")
        ax.view_init(elev=22, azim=-60)
        cats = {}
        for e in cena:
            cats[e.categoria] = cats.get(e.categoria, 0) + 1
        resumo = ", ".join(f"{n} {c}" for c, n in sorted(cats.items()))
        ax.set_title(f"{len(cena)} elementos ({resumo})", fontsize=9)
        self.rotulo_info.setText(f"{len(cena)} elementos: {resumo}.")
        self.canvas.draw_idle()

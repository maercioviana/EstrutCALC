"""Editor gráfico da viga (aba Planta): desenhar viga, apoios, cargas, apagar; snap e zoom."""
from PySide6.QtCore import QPoint, QPointF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QGraphicsScene, QGraphicsView

from estrutcalc.core import edicao
from estrutcalc.core.viga import Viga

X0, Y0, ESC = 40.0, 130.0, 70.0  # origem (px) e escala (px por metro) da cena
FERRAMENTAS = ("selecionar", "viga", "articulado", "engaste", "pontual", "distribuida", "apagar")
COR = {"g": QColor("#2f6fc4"), "q": QColor("#d9822b")}


class VistaPlanta(QGraphicsView):
    viga_alterada = Signal(object)
    posicao_alterada = Signal(float)

    def __init__(self):
        self._cena = QGraphicsScene()
        super().__init__(self._cena)
        self.setMinimumHeight(220)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setMouseTracking(True)
        self.ferramenta = "selecionar"
        self.valor = 10.0  # kN (pontual) ou kN/m (distribuída)
        self.tipo_carga = "g"
        self.passo = 0.25
        self._viga: Viga | None = None
        self._x_press: float | None = None
        self._previa = None

    # ---------- coordenadas ----------
    def pos_de(self, x: float) -> QPoint:
        return self.mapFromScene(QPointF(X0 + x * ESC, Y0))

    def _x_do_evento(self, ev) -> float:
        cena = self.mapToScene(ev.position().toPoint())
        return edicao.snap((cena.x() - X0) / ESC, self.passo)

    def aplicar_zoom(self, fator: float) -> None:
        self.scale(fator, fator)

    def wheelEvent(self, ev):
        self.aplicar_zoom(1.15 if ev.angleDelta().y() > 0 else 1 / 1.15)

    # ---------- mouse ----------
    def mousePressEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton:
            self._x_press = self._x_do_evento(ev)
            if self.ferramenta in ("articulado", "engaste", "pontual", "apagar"):
                self._aplicar_clique(self._x_press)
                self._x_press = None
        else:
            super().mousePressEvent(ev)

    def mouseMoveEvent(self, ev):
        x = self._x_do_evento(ev)
        self.posicao_alterada.emit(x)
        if self._x_press is not None and self.ferramenta in ("distribuida", "viga"):
            if self._previa is not None:
                self._cena.removeItem(self._previa)
            self._previa = self._cena.addLine(X0 + self._x_press * ESC, Y0 - 40, X0 + x * ESC, Y0 - 40,
                                              QPen(COR[self.tipo_carga], 2, Qt.PenStyle.DashLine))
        super().mouseMoveEvent(ev)

    def mouseReleaseEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton and self._x_press is not None:
            x0, x1 = self._x_press, self._x_do_evento(ev)
            self._x_press = None
            self._limpar_previa()
            try:
                if self.ferramenta == "distribuida" and self._viga is not None:
                    self.viga_alterada.emit(edicao.com_carga_distribuida(
                        self._viga, x0, x1, self.valor * 1000, self.tipo_carga))
                elif self.ferramenta == "viga" and x1 - x0 >= 0.5:
                    self.viga_alterada.emit(edicao.nova_viga(x1 - x0))
            except ValueError:
                pass  # arraste inválido (extensão zero, fora da viga): ignorado
        else:
            super().mouseReleaseEvent(ev)

    def _limpar_previa(self):
        if self._previa is not None:
            self._cena.removeItem(self._previa)
            self._previa = None

    def _aplicar_clique(self, x: float) -> None:
        v = self._viga
        if v is None:
            return
        try:
            if self.ferramenta in ("articulado", "engaste"):
                nova = edicao.com_apoio(v, x, self.ferramenta)
            elif self.ferramenta == "pontual":
                nova = edicao.com_carga_pontual(v, x, self.valor * 1000, self.tipo_carga)
            else:  # apagar
                alvo = edicao.item_em(v, x, tol=max(self.passo, 0.15))
                if alvo is None:
                    return
                nova = edicao.sem_item(v, *alvo)
        except ValueError:
            return  # clique fora da viga
        self.viga_alterada.emit(nova)

    # ---------- desenho ----------
    def desenhar(self, viga: Viga, g_kN: float = 0.0, q_kN: float = 0.0) -> None:
        self._viga = viga
        cena = self._cena
        cena.clear()
        self._previa = None
        L = viga.comprimento
        cinza = QColor("#7a8794")
        cena.addRect(X0, Y0 - 6, L * ESC, 12, QPen(COR["g"], 1.5), QBrush(QColor("#9bbbe6")))
        for a in viga.apoios:
            x = X0 + a.x * ESC
            if a.tipo == "engaste":
                lado = -8 if a.x < L / 2 else 0
                cena.addRect(x + lado, Y0 - 22, 8, 44, QPen(cinza), QBrush(cinza, Qt.BrushStyle.BDiagPattern))
            else:
                cena.addPolygon(QPolygonF([QPointF(x, Y0 + 6), QPointF(x - 10, Y0 + 24), QPointF(x + 10, Y0 + 24)]),
                                QPen(cinza, 1.5), QBrush(QColor("#c9d1da")))
        nivel = 0
        for tipo, valor in (("g", g_kN), ("q", q_kN)):
            if valor > 0:
                self._desenhar_distribuida(0.0, L, valor, tipo, nivel, uniforme=True)
                nivel += 1
        for c in viga.distribuidas:
            self._desenhar_distribuida(c.x0, c.x1, c.q / 1000, c.tipo, nivel)
            nivel += 1
        for c in viga.pontuais:
            x = X0 + c.x * ESC
            pen = QPen(COR[c.tipo], 2)
            cena.addLine(x, Y0 - 62, x, Y0 - 8, pen)
            cena.addPolygon(QPolygonF([QPointF(x, Y0 - 7), QPointF(x - 5, Y0 - 17), QPointF(x + 5, Y0 - 17)]),
                            pen, QBrush(COR[c.tipo]))
            t = cena.addText(f"{c.P / 1000:g} kN ({c.tipo})")
            t.setDefaultTextColor(COR[c.tipo])
            t.setPos(x - 28, Y0 - 86)
        xs = sorted({0.0, L, *[a.x for a in viga.apoios]})
        for a, b in zip(xs, xs[1:]):
            t = cena.addText(f"{b - a:g} m")
            t.setPos(X0 + (a + b) / 2 * ESC - 14, Y0 + 28)
        cena.setSceneRect(0, -40, X0 * 2 + L * ESC, 270)

    def _desenhar_distribuida(self, x0, x1, kn_m, tipo, nivel, uniforme=False):
        cena, pen = self._cena, QPen(COR[tipo], 1.5)
        topo = Y0 - 34 - 22 * nivel
        cena.addLine(X0 + x0 * ESC, topo, X0 + x1 * ESC, topo, pen)
        n = max(2, int((x1 - x0) * 2))
        for i in range(n + 1):
            x = X0 + (x0 + (x1 - x0) * i / n) * ESC
            cena.addLine(x, topo, x, Y0 - 8, pen)
        t = cena.addText(f"{'g' if tipo == 'g' else 'q'} = {kn_m:g} kN/m" if uniforme else f"{kn_m:g} kN/m ({tipo})")
        t.setDefaultTextColor(COR[tipo])
        t.setPos(X0 + x0 * ESC, topo - 24)


EditorViga = VistaPlanta

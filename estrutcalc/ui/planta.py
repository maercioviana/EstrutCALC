"""Esquema da viga (somente leitura na fase 1a): barra, apoios e carga distribuída."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor, QPen, QPolygonF
from PySide6.QtCore import QPointF
from PySide6.QtWidgets import QGraphicsScene, QGraphicsView

from estrutcalc.core.viga import Viga


class VistaPlanta(QGraphicsView):
    def __init__(self):
        self._cena = QGraphicsScene()
        super().__init__(self._cena)
        self.setMinimumHeight(180)

    def desenhar(self, viga: Viga, g_kN: float, q_kN: float) -> None:
        cena = self._cena
        cena.clear()
        W, y0 = 700.0, 110.0
        esc = W / viga.comprimento if viga.comprimento > 0 else 1.0
        azul, cinza = QColor("#2f6fc4"), QColor("#7a8794")
        cena.addRect(0, y0 - 6, viga.comprimento * esc, 12, QPen(azul, 1.5), QBrush(QColor("#9bbbe6")))
        for a in viga.apoios:
            x = a.x * esc
            if a.tipo == "engaste":
                cena.addRect(x - 8, y0 - 22, 8, 44, QPen(cinza), QBrush(cinza, Qt.BrushStyle.BDiagPattern))
            else:
                cena.addPolygon(QPolygonF([QPointF(x, y0 + 6), QPointF(x - 10, y0 + 24), QPointF(x + 10, y0 + 24)]),
                                QPen(cinza, 1.5), QBrush(QColor("#c9d1da")))
        if g_kN + q_kN > 0:
            topo = y0 - 40
            cena.addLine(0, topo, viga.comprimento * esc, topo, QPen(QColor("#c0392b"), 1.5))
            n = max(4, int(viga.comprimento))
            for i in range(n + 1):
                x = viga.comprimento * esc * i / n
                cena.addLine(x, topo, x, y0 - 8, QPen(QColor("#c0392b")))
            t = cena.addText(f"g = {g_kN:g} kN/m   q = {q_kN:g} kN/m")
            t.setPos(0, topo - 28)
        xs = sorted({0.0, viga.comprimento, *[a.x for a in viga.apoios]})
        for a, b in zip(xs, xs[1:]):
            t = cena.addText(f"{b - a:g} m")
            t.setPos((a + b) / 2 * esc - 14, y0 + 28)
        cena.setSceneRect(-20, 0, W + 40, 190)

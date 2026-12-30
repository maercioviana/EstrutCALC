"""Tela de lançamento (QGraphicsView): base de arquitetura por baixo, eixos e elementos por cima. Coordenadas em metros, y para cima."""
from PySide6.QtCore import QLineF, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen, QPolygonF, QTransform
from PySide6.QtWidgets import QGraphicsItem, QGraphicsScene, QGraphicsView

from estrutcalc.cad import geom as g
from estrutcalc.cad.base import IndiceCaptura, segmentos_de
from estrutcalc.cad.modelo import Desenho, Texto, cor_hex
from estrutcalc.core import modelo_estrutural as me
from estrutcalc.core import pavimento as pv

TOL_PX = 10
PASSO_GRADE = 0.05
ESCALA_MIN, ESCALA_MAX = 0.02, 5000.0          # pixels por metro
TEXTO_MINIMO_PX = 4.0
FONTE_BASE = 100                               # a fonte é desenhada grande e reduzida para a altura em metros


def _caneta(cor, largura: float = 0, estilo=Qt.SolidLine) -> QPen:
    c = QPen(QColor(cor), largura, estilo)
    c.setCosmetic(True)
    return c


class ItemBase(QGraphicsItem):
    """A base inteira num só item: uma lista de linhas por camada, desenhada de uma vez (aguenta dezenas de milhares)."""

    def __init__(self, d: Desenho):
        super().__init__()
        self.linhas: dict = {}
        self.textos: list = []
        self.segmentos: list = []
        for e in d.visiveis():
            if isinstance(e, Texto):
                self.textos.append((e, cor_hex(d.camadas[e.camada].cor)))
                continue
            segs = segmentos_de(e)
            self.segmentos += segs
            self.linhas.setdefault(cor_hex(d.camadas[e.camada].cor), []).extend(QLineF(a[0], a[1], b[0], b[1]) for a, b in segs)
        b = d.limites()
        self._area = QRectF(b[0], b[1], b[2] - b[0], b[3] - b[1]).adjusted(-1, -1, 1, 1) if b else QRectF()
        self.setZValue(-10)

    def boundingRect(self):
        return self._area

    def paint(self, p: QPainter, opcao, widget=None):
        p.setRenderHint(QPainter.Antialiasing, False)
        for cor, linhas in self.linhas.items():
            p.setPen(_caneta(cor))
            p.drawLines(linhas)
        escala = abs(p.worldTransform().m11())
        fonte = QFont("Arial")
        fonte.setPixelSize(FONTE_BASE)
        for e, cor in self.textos:
            if e.altura * escala < TEXTO_MINIMO_PX:
                continue
            p.save()
            p.translate(e.p[0], e.p[1])
            p.rotate(e.ang)
            p.scale(e.altura / FONTE_BASE, -e.altura / FONTE_BASE)
            p.setFont(fonte)
            p.setPen(_caneta(cor))
            p.drawText(QPointF(0, 0), e.texto)
            p.restore()


class TelaPlanta(QGraphicsView):
    clicado = Signal(float, float, bool)       # ponto bruto (x, y) e se Shift estava apertado
    duplo_clique = Signal(float, float)
    movido = Signal(float, float)
    tecla = Signal(str)                        # "esc", "delete", "f3", "f8"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setScene(QGraphicsScene(self))
        self.setTransform(QTransform.fromScale(40, -40))
        self.setTransformationAnchor(QGraphicsView.NoAnchor)
        self.setRenderHint(QPainter.Antialiasing)
        self.setMouseTracking(True)
        self.setCursor(Qt.CrossCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setBackgroundBrush(QBrush(QColor("#ffffff")))
        self.snap_ativo, self.ortho = True, False
        self.item_base: ItemBase | None = None
        self.indice = IndiceCaptura([])
        self.pontos_modelo: list = []              # (ponto, tipo) de captura do modelo (pilares, eixos, vigas)
        self.eixos_livres: list = []               # retas dos eixos inclinados: capturam em toda a extensão
        self._itens_modelo: list = []
        self._previa: list = []
        self._pan = None
        self._ajustar_cena()

    # ------------------------------------------------------------ vista
    def escala(self) -> float:
        return abs(self.transform().m11())

    def tol(self) -> float:
        return TOL_PX / self.escala()

    def _ajustar_cena(self) -> None:
        area = self.scene().itemsBoundingRect()
        folga = max(200.0, area.width(), area.height())
        self.setSceneRect(area.adjusted(-folga, -folga, folga, folga))

    def zoom(self, fator: float, ancora=None) -> None:
        fator = max(ESCALA_MIN, min(self.escala() * fator, ESCALA_MAX)) / self.escala()
        ancora = ancora if ancora is not None else self.viewport().rect().center()
        antes = self.mapToScene(ancora)
        self.scale(fator, fator)
        d = self.mapToScene(ancora) - antes
        centro = self.mapToScene(self.viewport().rect().center())
        self.centerOn(centro - d)

    def limites_conteudo(self) -> QRectF:
        area = QRectF()
        for item in ([self.item_base] if self.item_base else []) + self._itens_modelo:
            if not item.flags() & QGraphicsItem.ItemIgnoresTransformations:
                area = area.united(item.sceneBoundingRect())
        return area

    def zoom_extensao(self) -> None:
        area = self.limites_conteudo()
        if area.isEmpty():
            area = QRectF(-1, -1, 14, 10)
        m = 0.08 * max(area.width(), area.height(), 1.0)
        area = area.adjusted(-m, -m, m, m)
        v = self.viewport().rect()
        k = max(ESCALA_MIN, min(v.width() / area.width(), v.height() / area.height(), ESCALA_MAX))
        self.setTransform(QTransform.fromScale(k, -k))
        self.centerOn(area.center())

    # ------------------------------------------------------------ conteúdo
    def definir_base(self, d: Desenho | None, opacidade: float = 0.5) -> None:
        if self.item_base:
            self.scene().removeItem(self.item_base)
        self.item_base, self.indice = None, IndiceCaptura([])
        if d is not None and d.limites() is not None:            # None: todas as camadas desligadas
            self.item_base = ItemBase(d)
            self.item_base.setOpacity(opacidade)
            self.scene().addItem(self.item_base)
            self.indice = IndiceCaptura(self.item_base.segmentos)
        self._ajustar_cena()

    def esmaecer(self, opacidade: float) -> None:
        if self.item_base:
            self.item_base.setOpacity(opacidade)

    def _texto(self, x: float, y: float, texto: str, cor: str = "#1d232b"):
        t = self.scene().addSimpleText(texto)
        t.setBrush(QColor(cor))
        t.setFlag(QGraphicsItem.ItemIgnoresTransformations)
        t.setPos(x, y)
        t.setZValue(20)
        return t

    def _poligono(self, pts, borda: str, fundo: str | None, z: float, alfa: int = 255, largura: float = 0):
        cor = QColor(fundo) if fundo else QColor(0, 0, 0, 0)
        if fundo:
            cor.setAlpha(alfa)
        item = self.scene().addPolygon(QPolygonF([QPointF(*p) for p in pts]), _caneta(borda, largura), QBrush(cor))
        item.setZValue(z)
        return item

    def desenhar_modelo(self, m: me.Modelo, i: int, selecao=(), cores: dict | None = None) -> None:
        """Redesenha eixos e elementos do pavimento i. `cores`: nome -> cor (resultado do cálculo)."""
        for item in self._itens_modelo:
            self.scene().removeItem(item)
        itens, pontos, cores = [], [], cores or {}
        planta, pav = m.planta(i), m.pavimentos[i]
        livres = [e for e in m.eixos if e.direcao == "livre"]
        self.eixos_livres = [me.reta(e) for e in livres]
        xs = [e.pos for e in m.eixos if e.direcao == "x"] + [p.x for p in pav.pilares] + [p[0] for r in self.eixos_livres for p in r]
        ys = [e.pos for e in m.eixos if e.direcao == "y"] + [p.y for p in pav.pilares] + [p[1] for r in self.eixos_livres for p in r]
        if m.eixos:
            if self.item_base:                                      # os eixos atravessam a planta importada
                area = self.item_base.boundingRect().adjusted(1, 1, -1, -1)      # sem a folga do item
                xs, ys = xs + [area.left(), area.right()], ys + [area.top(), area.bottom()]
            x0, x1 = min(xs, default=0) - 1.0, max(xs, default=10) + 1.0
            y0, y1 = min(ys, default=0) - 1.0, max(ys, default=8) + 1.0
            for e in m.eixos:
                a, b = me.trecho(e, x0, y0, x1, y1)
                linha = self.scene().addLine(QLineF(*a, *b), _caneta("#9aa5b1", 0, Qt.DashDotLine))
                linha.setZValue(-5)
                itens += [linha, self._texto(*(a if e.direcao == "y" else max(a, b, key=lambda p: p[1])), e.nome, "#52606d")]
            pontos += [(p, "eixo") for p in me.intersecoes(m)]
        if i:                                                       # pilares do pavimento de baixo, só como referência
            for p in m.pavimentos[i - 1].pilares:
                itens.append(self._poligono(pv.cantos_pilar(p), "#9aa5b1", None, -4))
                pontos.append(((p.x, p.y), "centro"))
        for lj in pav.lajes:
            sel = lj.nome in selecao
            itens.append(self._poligono(_retangulo(lj.x0, lj.y0, lj.x1, lj.y1), "#e8590c" if sel else "#7b93a8", cores.get(lj.nome, "#bcd0e0"), 0,
                                        110 if sel or lj.nome in cores else 60, 2 if sel else 0))
            itens.append(self._texto((lj.x0 + lj.x1) / 2, (lj.y0 + lj.y1) / 2, lj.nome, "#4a6274"))
            pontos += [((x, y), "fim") for x in (lj.x0, lj.x1) for y in (lj.y0, lj.y1)]
        for v in pav.vigas:
            a, b = pv.extremos_viga(planta, v)
            u = g.sub((b.x, b.y), (a.x, a.y))
            n = g.mul((-u[1], u[0]), v.b / 2 / max(g.dist((0, 0), u), 1e-9))
            pts = [g.soma((a.x, a.y), n), g.soma((b.x, b.y), n), g.sub((b.x, b.y), n), g.sub((a.x, a.y), n)]
            sel = v.nome in selecao
            itens.append(self._poligono(pts, "#e8590c" if sel else "#9a5b14", cores.get(v.nome, "#e0a45c"), 1, 190, 2 if sel else 0))
            meio = g.ponto_medio((a.x, a.y), (b.x, b.y))
            itens.append(self._texto(*meio, v.nome, "#7a4a10"))
            pontos.append((meio, "medio"))
        for p in pav.pilares:
            sel = p.nome in selecao
            itens.append(self._poligono(pv.cantos_pilar(p),
                                        "#e8590c" if sel else "#111111", cores.get(p.nome, "#44546a"), 5, 255, 2 if sel else 0))
            itens.append(self._texto(*pv.limites_pilar(p)[2:], p.nome))
            pontos.append(((p.x, p.y), "centro"))
        self._itens_modelo, self.pontos_modelo = itens, pontos
        self._ajustar_cena()

    # ------------------------------------------------------------ captura
    def ponto_efetivo(self, bruto, base_ponto=None):
        """(ponto, tipo): captura no modelo, depois na base, depois a grade; com ortogonal, trava em x ou y a partir de `base_ponto`."""
        p = bruto
        if self.snap_ativo:
            tol = self.tol()
            perto = [(g.dist(bruto, q), q, t) for q, t in self.pontos_modelo if g.dist(bruto, q) <= tol]
            if perto:
                _, p, tipo = min(perto, key=lambda c: c[0])
            else:
                achado = self.indice.capturar(bruto, tol)
                if achado is None or achado[1] == "prox":           # nada notável na base: vale o eixo inclinado sob o cursor
                    pes = [g.pe_da_perpendicular(bruto, *r) for r in self.eixos_livres]
                    pe = min(pes, key=lambda q: g.dist(bruto, q), default=None)
                    achado = (pe, "eixo") if pe and g.dist(bruto, pe) <= tol else achado
                p, tipo = achado if achado else ((round(bruto[0] / PASSO_GRADE) * PASSO_GRADE, round(bruto[1] / PASSO_GRADE) * PASSO_GRADE), "grade")
        else:
            tipo = None
        if self.ortho and base_ponto is not None:
            p = (p[0], base_ponto[1]) if abs(p[0] - base_ponto[0]) >= abs(p[1] - base_ponto[1]) else (base_ponto[0], p[1])
        return p, tipo

    def previa(self, p, tipo=None, de=None, retangulo: bool = False, contorno=None) -> None:
        """Marcador de captura, elástico a partir de `de` e contorno do elemento que o clique criaria."""
        for item in self._previa:
            self.scene().removeItem(item)
        itens = []
        if de is not None:
            if retangulo:
                itens.append(self._poligono(_retangulo(min(de[0], p[0]), min(de[1], p[1]), max(de[0], p[0]), max(de[1], p[1])), "#e8590c", None, 30))
            else:
                itens.append(self.scene().addLine(QLineF(*de, *p), _caneta("#e8590c", 0, Qt.DashLine)))
        if contorno:
            itens.append(self._poligono(contorno, "#e8590c", None, 30))
        if tipo and tipo != "grade":
            r = 5 / self.escala()
            itens.append(self._poligono(_retangulo(p[0] - r, p[1] - r, p[0] + r, p[1] + r), "#00a86b", None, 30, largura=2))
        self._previa = itens

    # ------------------------------------------------------------ eventos
    def wheelEvent(self, ev):
        self.zoom(1.2 if ev.angleDelta().y() > 0 else 1 / 1.2, ev.position().toPoint())

    def mousePressEvent(self, ev):
        self.setFocus()
        if ev.button() == Qt.MiddleButton:
            self._pan = ev.position().toPoint()
            return
        if ev.button() == Qt.RightButton:
            self.tecla.emit("esc")
            return
        if ev.button() == Qt.LeftButton:
            p = self.mapToScene(ev.position().toPoint())
            self.clicado.emit(p.x(), p.y(), bool(ev.modifiers() & Qt.ShiftModifier))

    def mouseMoveEvent(self, ev):
        pos = ev.position().toPoint()
        if self._pan is not None:
            d = pos - self._pan
            self._pan = pos
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - d.x())
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - d.y())
            return
        p = self.mapToScene(pos)
        self.movido.emit(p.x(), p.y())

    def mouseReleaseEvent(self, ev):
        if ev.button() == Qt.MiddleButton:
            self._pan = None

    def mouseDoubleClickEvent(self, ev):
        if ev.button() == Qt.MiddleButton:
            self.zoom_extensao()
        else:
            self.mousePressEvent(ev)
            if ev.button() == Qt.LeftButton:
                p = self.mapToScene(ev.position().toPoint())
                self.duplo_clique.emit(p.x(), p.y())

    def keyPressEvent(self, ev):
        nome = {Qt.Key_Escape: "esc", Qt.Key_Delete: "delete", Qt.Key_Backspace: "delete", Qt.Key_F3: "f3", Qt.Key_F8: "f8"}.get(ev.key())
        if nome:
            self.tecla.emit(nome)
        else:
            super().keyPressEvent(ev)


def _retangulo(x0, y0, x1, y1) -> list:
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]

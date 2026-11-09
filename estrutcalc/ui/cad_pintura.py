"""Pintura do desenho 2D e das primitivas de pré-visualização em um eixo matplotlib."""
import math

from matplotlib.patches import Arc, Circle, Rectangle

from estrutcalc.cad import geom as g
from estrutcalc.cad.modelo import Arco, Circulo, Cota, Linha, Polilinha, Texto, cor_hex

COR_SELECAO = "#0a74da"
COR_PREVIA = "#e8590c"


def px_por_unidade(ax) -> float:
    x0, x1 = ax.get_xlim()
    return ax.bbox.width / max(abs(x1 - x0), 1e-12)


def _fonte(ax, altura: float) -> float:
    """Tamanho da fonte em pontos para um texto de `altura` unidades do desenho no zoom atual."""
    return max(3.0, min(altura * px_por_unidade(ax) * 72.0 / ax.figure.dpi, 80.0))


def pintar_entidade(ax, e, cor: str, selecionada: bool = False, previa: bool = False, lw: float = 1.0):
    est = "--" if (selecionada or previa) else "-"
    larg = lw * (1.8 if selecionada else 1.0)
    artistas = []
    if isinstance(e, Linha):
        artistas += ax.plot([e.p1[0], e.p2[0]], [e.p1[1], e.p2[1]], color=cor, lw=larg, ls=est)
    elif isinstance(e, Polilinha):
        pts = list(e.pts) + ([e.pts[0]] if e.fechada else [])
        artistas += ax.plot([p[0] for p in pts], [p[1] for p in pts], color=cor, lw=larg, ls=est)
    elif isinstance(e, Circulo):
        c = Circle(e.c, e.r, fill=False, ec=cor, lw=larg, ls=est)
        ax.add_patch(c)
        artistas.append(c)
    elif isinstance(e, Arco):
        a = Arc(e.c, 2 * e.r, 2 * e.r, theta1=e.a0, theta2=e.a1 if e.a1 > e.a0 else e.a1 + 360, ec=cor, lw=larg, ls=est)
        ax.add_patch(a)
        artistas.append(a)
    elif isinstance(e, Texto):
        artistas.append(ax.text(e.p[0], e.p[1], e.texto, rotation=e.ang, rotation_mode="anchor", fontsize=_fonte(ax, e.altura), color=cor,
                                ha="left", va="bottom", clip_on=True))
    elif isinstance(e, Cota):
        a, b, txt = e.geometria()
        for s, t in ((a, b), (e.p1, a), (e.p2, b)):
            artistas += ax.plot([s[0], t[0]], [s[1], t[1]], color=cor, lw=larg * 0.8, ls=est)
        m = g.ponto_medio(a, b)
        ang = g.angulo(e.p1, e.p2)
        ang = ang - 180 if 90 < ang <= 270 else ang
        artistas.append(ax.text(m[0], m[1], txt, rotation=ang, rotation_mode="anchor", fontsize=_fonte(ax, e.altura_texto), color=cor, ha="center", va="bottom"))
    return artistas


def pintar_desenho(ax, d, selecao=(), grade: float | None = None):
    """Desenha todas as entidades visíveis nas cores das camadas; `selecao` = ids destacados."""
    selecao = set(selecao)
    ordem = []
    for e in d.visiveis():
        cor = cor_hex(d.camadas[e.camada].cor)
        ordem += pintar_entidade(ax, e, COR_SELECAO if e.id in selecao else cor, e.id in selecao)
    if grade:
        ax.grid(True, lw=0.3, alpha=0.5)
    return ordem


def pintar_primitivas(ax, prims, cor: str = COR_PREVIA) -> list:
    """Primitivas do elástico: ('linha', a, b), ('polilinha', pts), ('circulo', c, r), ('retangulo', a, b), ('entidade', ent)."""
    artistas = []
    for p in prims:
        t = p[0]
        if t == "linha":
            artistas += ax.plot([p[1][0], p[2][0]], [p[1][1], p[2][1]], color=cor, lw=1.0, ls="--")
        elif t == "polilinha":
            artistas += ax.plot([q[0] for q in p[1]], [q[1] for q in p[1]], color=cor, lw=1.0, ls="--")
        elif t == "circulo":
            if p[2] > 0:
                c = Circle(p[1], p[2], fill=False, ec=cor, lw=1.0, ls="--")
                ax.add_patch(c)
                artistas.append(c)
        elif t == "retangulo":
            x0, x1 = sorted((p[1][0], p[2][0]))
            y0, y1 = sorted((p[1][1], p[2][1]))
            r = Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, ec=cor, lw=1.0, ls="--")
            ax.add_patch(r)
            artistas.append(r)
        elif t == "entidade":
            artistas += pintar_entidade(ax, p[1], cor, previa=True)
    return artistas


MARCADOR_SNAP = {"fim": ("s", "extremidade"), "medio": ("^", "ponto médio"), "centro": ("o", "centro"), "quad": ("D", "quadrante"),
                 "inter": ("x", "interseção"), "perp": ("P", "perpendicular"), "prox": ("*", "mais próximo"), "grade": (".", "grade")}


def pintar_snap(ax, p, tipo: str) -> list:
    marca, rotulo = MARCADOR_SNAP.get(tipo, ("s", tipo))
    a = ax.plot([p[0]], [p[1]], marker=marca, mfc="none", mec="#00a86b", ms=9, mew=1.6, ls="")
    a.append(ax.annotate(rotulo, p, xytext=(10, 10), textcoords="offset points", fontsize=7, color="#00805a"))
    return a


def pintar_janela(ax, p1, p2) -> list:
    cruzando = p2[0] < p1[0]
    x0, x1 = sorted((p1[0], p2[0]))
    y0, y1 = sorted((p1[1], p2[1]))
    r = Rectangle((x0, y0), x1 - x0, y1 - y0, fc="#2ca02c" if cruzando else "#0a74da", alpha=0.12, ec="#2ca02c" if cruzando else "#0a74da",
                  ls="--" if cruzando else "-", lw=1.0)
    ax.add_patch(r)
    return [r]


__all__ = ["pintar_desenho", "pintar_primitivas", "pintar_snap", "pintar_janela", "px_por_unidade", "math"]

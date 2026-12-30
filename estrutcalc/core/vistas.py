"""Vistas do lançamento: 3D, quatro elevações e corte. Todo elemento é um prisma vertical (base em planta, z0, z1); por isso a projeção
de cada um numa vista é sempre um retângulo. m."""
from dataclasses import dataclass

from matplotlib.patches import Rectangle
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

from estrutcalc.cad import geom as g
from estrutcalc.core import modelo_estrutural as me
from estrutcalc.core import pavimento as pv
from estrutcalc.core.desenho_pavimento import COR, faces_prisma

ELEVACOES = {"Elevação frontal": (0, 1), "Elevação posterior": (0, -1), "Elevação esquerda": (1, 0), "Elevação direita": (-1, 0)}   # para onde se olha
VISTA_3D, CORTE = "3D", "Corte"
VISTAS = (VISTA_3D, *ELEVACOES, CORTE)
ORDEM = ("laje", "viga", "pilar")                        # no mesmo plano, o pilar fica por cima


@dataclass
class Solido:
    tipo: str
    nome: str
    base: list                                            # 4 cantos em planta
    z0: float
    z1: float


def solidos(m: me.Modelo) -> list:
    saida = []
    for i, pav in enumerate(m.pavimentos):
        planta, topo = m.planta(i), m.nivel(i)
        saida += [Solido("pilar", p.nome, pv.cantos_pilar(p), topo - pav.pe_direito, topo) for p in pav.pilares]
        for v in pav.vigas:
            a, b = pv.extremos_viga(planta, v)
            comp, larg = g.dist((a.x, a.y), (b.x, b.y)), v.b
            meio = g.ponto_medio((a.x, a.y), (b.x, b.y))
            saida.append(Solido("viga", v.nome, pv.cantos_retangulo(*meio, comp, larg, g.angulo((a.x, a.y), (b.x, b.y))), topo - v.h, topo))
        saida += [Solido("laje", lj.nome, [(lj.x0, lj.y0), (lj.x1, lj.y0), (lj.x1, lj.y1), (lj.x0, lj.y1)], topo - lj.h, topo) for lj in pav.lajes]
    return saida


def _escalar(a, b) -> float:
    return a[0] * b[0] + a[1] * b[1]


def projetar(m: me.Modelo, origem, olhar) -> list:
    """[(Solido, u0, u1, profundidade)] do mais longe para o mais perto. `olhar`: direção unitária da visada; u cresce para a direita de quem olha."""
    direita = (olhar[1], -olhar[0])
    saida = []
    for s in solidos(m):
        us = [_escalar(g.sub(p, origem), direita) for p in s.base]
        saida.append((s, min(us), max(us), min(_escalar(g.sub(p, origem), olhar) for p in s.base)))
    return sorted(saida, key=lambda t: (-round(t[3], 3), ORDEM.index(t[0].tipo)))


def cortados(m: me.Modelo, a, b) -> list:
    """[(Solido, u0, u1)]: trecho de cada sólido atravessado pela reta a–b (u = 0 em a, crescendo para b)."""
    d = g.mul(g.sub(b, a), 1 / g.dist(a, b))
    n = (-d[1], d[0])
    saida = []
    for s in solidos(m):
        lados = [(_escalar(g.sub(p, a), d), _escalar(g.sub(p, a), n)) for p in s.base]
        us = []
        for (u0, t0), (u1, t1) in zip(lados, lados[1:] + lados[:1]):
            if abs(t0) < 1e-9:
                us.append(u0)
            if t0 * t1 < -1e-18:
                us.append(u0 + (u1 - u0) * t0 / (t0 - t1))
        if us and max(us) - min(us) > 1e-6:
            saida.append((s, min(us), max(us)))
    return sorted(saida, key=lambda t: ORDEM.index(t[0].tipo))


def desenhar(fig, m: me.Modelo, vista: str, corte=None) -> None:
    """`corte`: (a, b), só para a vista "Corte"; olha-se para o lado esquerdo de quem vai de a para b."""
    fig.clear()
    tem = any(p.pilares or p.vigas or p.lajes for p in m.pavimentos)
    if not tem or (vista == CORTE and corte is None):
        fig.text(0.5, 0.5, "Lance ao menos um elemento para ver as vistas." if not tem else
                 "Use “Definir corte na planta” e clique em dois pontos da planta.", ha="center", color="#52606d")
        return
    if vista == VISTA_3D:
        _desenhar_3d(fig, m)
        return
    ax = fig.add_subplot()
    if vista == CORTE:
        a, b = corte
        olhar = g.mul((a[1] - b[1], b[0] - a[0]), 1 / g.dist(a, b))
        titulo = "Corte A–B"
    else:
        a, olhar, titulo = (0.0, 0.0), ELEVACOES[vista], vista
    itens = [t for t in projetar(m, a, olhar) if vista != CORTE or t[3] > 0]
    for s, u0, u1, _ in itens:
        ax.add_patch(Rectangle((u0, s.z0), u1 - u0, s.z1 - s.z0, facecolor="#f3f5f7" if vista == CORTE else COR[s.tipo],
                               edgecolor="#8895a1" if vista == CORTE else "#2b2b2b", lw=0.5))
    if vista == CORTE:
        for s, u0, u1 in cortados(m, a, b):
            ax.add_patch(Rectangle((u0, s.z0), u1 - u0, s.z1 - s.z0, facecolor=COR[s.tipo], edgecolor="black", lw=1.2, hatch="////" if s.tipo != "laje" else None))
            if s.tipo != "laje":
                ax.text((u0 + u1) / 2, s.z0 - 0.05 if s.tipo == "viga" else (s.z0 + s.z1) / 2, s.nome, fontsize=6, ha="center", va="top",
                        bbox=dict(facecolor="white", edgecolor="none", pad=0.5, alpha=0.8))
    _niveis_e_eixos(ax, m, a, olhar)
    ax.set_title(titulo, fontsize=10)


def _niveis_e_eixos(ax, m: me.Modelo, origem, olhar) -> None:
    direita = (olhar[1], -olhar[0])
    us = [_escalar(g.sub(p, origem), direita) for s in solidos(m) for p in s.base]
    u0, u1, topo = min(us) - 0.8, max(us) + 0.8, m.nivel(len(m.pavimentos) - 1)
    for nome, z in [("Base", 0.0)] + [(p.nome, m.nivel(i)) for i, p in enumerate(m.pavimentos)]:
        ax.plot([u0, u1], [z, z], color="#9aa5b1", lw=0.6, ls="--", zorder=0)
        ax.text(u1 + 0.1, z, f"{nome}  +{z:.2f}", fontsize=7, va="center")
    for e in m.eixos:
        p, q = me.reta(e)
        if abs(_escalar(g.sub(q, p), direita)) > 1e-6 * g.dist(p, q):
            continue                                              # só os eixos vistos de topo
        u = _escalar(g.sub(p, origem), direita)
        ax.plot([u, u], [-0.6, topo + 0.6], color="#c0392b", lw=0.5, ls="-.", zorder=0)
        ax.text(u, topo + 0.8, e.nome, fontsize=8, ha="center", bbox=dict(boxstyle="circle", facecolor="white", edgecolor="#c0392b", lw=0.6))
    ax.set_xlim(u0, u1 + 0.18 * (u1 - u0) + 1.0)
    ax.set_ylim(-0.9, topo + 1.4)
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_ylabel("nível (m)", fontsize=8)
    ax.tick_params(labelsize=7)
    for lado in ("top", "right", "bottom"):
        ax.spines[lado].set_visible(False)


def _desenhar_3d(fig, m: me.Modelo) -> None:
    ax = fig.add_subplot(projection="3d")
    todos = solidos(m)
    for tipo in ORDEM:
        faces = [f for s in todos if s.tipo == tipo for f in faces_prisma(s.base, s.z0, s.z1)]
        if faces:
            ax.add_collection3d(Poly3DCollection(faces, facecolors=COR[tipo], edgecolors="#2b2b2b", linewidths=0.3, alpha=0.7 if tipo == "laje" else 1.0))
    xs, ys = zip(*(p for s in todos for p in s.base))
    lim = [(min(xs), max(xs)), (min(ys), max(ys)), (0.0, m.nivel(len(m.pavimentos) - 1))]
    for definir, (a, b) in zip((ax.set_xlim, ax.set_ylim, ax.set_zlim), lim):
        definir(a, max(b, a + 0.1))
    ax.set_box_aspect([max(b - a, 0.1) for a, b in lim])
    ax.set_proj_type("ortho")
    ax.view_init(elev=25, azim=-60)
    ax.set_xlabel("x (m)", fontsize=8)
    ax.set_ylabel("y (m)", fontsize=8)
    ax.set_zlabel("z (m)", fontsize=8)
    ax.tick_params(labelsize=7)
    ax.set_title("3D (arraste para girar)", fontsize=10)

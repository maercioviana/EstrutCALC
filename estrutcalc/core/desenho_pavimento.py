"""Desenhos do edifício: planta do pavimento, perspectiva isométrica (projeção ortogonal) e planta das fundações. matplotlib."""
from matplotlib.patches import Polygon, Rectangle
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

from estrutcalc.core.pavimento import (
    Edificio,
    cantos_pilar,
    cantos_retangulo,
    eixo_viga,
    extremos_viga,
    limites_pilar,
)

COR = {"pilar": "#44546a", "viga": "#d98c3a", "laje": "#c9d3dc", "fundacao": "#8fbf8f"}
COR_FUNDACAO = {"sapata isolada": "#8fbf8f", "sapata associada": "#6fa8dc", "sapata de divisa + viga de equilíbrio": "#e6b85c",
                "bloco sobre estacas": "#c27ba0", "radier": "#b4a7d6", "radier (recomendado)": "#d9d2e9"}
ELEVACAO_ISO, AZIMUTE_ISO = 35.264, 45.0                    # vista isométrica verdadeira


def cor_aproveitamento(u: float, ok: bool = True) -> str:
    """Verde (folgado) → amarelo → vermelho (no limite ou reprovado)."""
    if not ok:
        return "#d62728"
    u = max(0.0, min(u, 1.0))
    r = min(1.0, 2 * u)
    g = min(1.0, 2 * (1 - u))
    return "#%02x%02x%02x" % (int(60 + 180 * r), int(60 + 150 * g), 70)


def faces_prisma(pts, z0, z1):
    """Faces do sólido vertical de base `pts` (4 cantos em planta): 6 faces."""
    lados = [[(*a, z0), (*b, z0), (*b, z1), (*a, z1)] for a, b in zip(pts, pts[1:] + pts[:1])]
    return [[(*p, z0) for p in pts], [(*p, z1) for p in pts], *lados]


def _faces(x0, y0, z0, x1, y1, z1):
    return faces_prisma([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z1)


def desenhar_planta(ax, ed: Edificio, selecao: str | None = None, destaques: dict | None = None) -> None:
    """Planta do pavimento tipo: lajes, vigas, pilares e nomes. `destaques`: nome -> cor."""
    destaques = destaques or {}
    for l_ in ed.lajes:
        ax.add_patch(Rectangle((l_.x0, l_.y0), l_.x1 - l_.x0, l_.y1 - l_.y0, facecolor=destaques.get(l_.nome, "#eef2f5"), edgecolor="#b0bcc6", lw=0.6))
        ax.text((l_.x0 + l_.x1) / 2, (l_.y0 + l_.y1) / 2, l_.nome, ha="center", va="center", fontsize=7, color="#6b7a86")
    for v in ed.vigas:
        try:
            a, b = extremos_viga(ed, v)
            eixo_viga(ed, v)
        except ValueError:
            continue
        cor = "#e8590c" if v.nome == selecao else destaques.get(v.nome, "#d98c3a")
        ax.plot([a.x, b.x], [a.y, b.y], color=cor, lw=max(v.b * 14, 2.0), solid_capstyle="butt", alpha=0.85)
        ax.text((a.x + b.x) / 2, (a.y + b.y) / 2, v.nome, fontsize=6, ha="center", va="bottom", color="#7a4a10")
    for p in ed.pilares:
        cor = "#e8590c" if p.nome == selecao else destaques.get(p.nome, COR["pilar"])
        ax.add_patch(Polygon(cantos_pilar(p), facecolor=cor, edgecolor="black", lw=0.6, zorder=5))
        ax.text(p.x, limites_pilar(p)[3] + 0.08, p.nome + (f" [{p.divisa}]" if p.divisa else ""), fontsize=6.5, ha="center", va="bottom", zorder=6)
    xs = [p.x for p in ed.pilares] or [0.0]
    ys = [p.y for p in ed.pilares] or [0.0]
    ax.set_xlim(min(xs) - 1.0, max(xs) + 1.0)
    ax.set_ylim(min(ys) - 1.0, max(ys) + 1.0)
    ax.set_aspect("equal")
    ax.set_xlabel("x (m)", fontsize=7)
    ax.set_ylabel("y (m)", fontsize=7)
    ax.tick_params(labelsize=7)
    ax.grid(True, lw=0.3, alpha=0.5)


def desenhar_isometrica(ax, ed: Edificio, resultado=None, por_aproveitamento: bool = False) -> int:
    """Perspectiva isométrica (ortogonal, 35,264° / 45°) dos n pavimentos. Devolve o número de caixas desenhadas."""
    ax.clear()
    pe = ed.pe_direito
    util = {}
    if resultado is not None and por_aproveitamento:
        util = {e.nome: cor_aproveitamento(e.util, e.ok) for e in resultado.elementos}
    grupos = {"pilar": ([], []), "viga": ([], []), "laje": ([], [])}
    for k in range(1, ed.n_pavimentos + 1):
        z0, z1 = (k - 1) * pe, k * pe
        for p in ed.pilares:
            grupos["pilar"][0].extend(faces_prisma(cantos_pilar(p), z0, z1))
            grupos["pilar"][1].extend([util.get(f"{p.nome}@{k}", COR["pilar"])] * 6)
        for v in ed.vigas:
            try:
                a, b = extremos_viga(ed, v)
                eixo = eixo_viga(ed, v)
            except ValueError:
                continue
            if eixo == "x":
                f = _faces(min(a.x, b.x), a.y - v.b / 2, z1 - v.h, max(a.x, b.x), a.y + v.b / 2, z1)
            else:
                f = _faces(a.x - v.b / 2, min(a.y, b.y), z1 - v.h, a.x + v.b / 2, max(a.y, b.y), z1)
            grupos["viga"][0].extend(f)
            grupos["viga"][1].extend([util.get(f"{v.nome}@{k}", COR["viga"])] * 6)
        for l_ in ed.lajes:
            grupos["laje"][0].extend(_faces(l_.x0, l_.y0, z1 - l_.h, l_.x1, l_.y1, z1))
            grupos["laje"][1].extend([util.get(f"{l_.nome}@{k}", COR["laje"])] * 6)
    n_caixas = 0
    for tipo, (faces, cores) in grupos.items():
        if not faces:
            continue
        n_caixas += len(faces) // 6
        ax.add_collection3d(Poly3DCollection(faces, facecolors=cores, edgecolors="#2b2b2b", linewidths=0.25, alpha=0.95 if tipo != "laje" else 0.75))
    xs = [p.x for p in ed.pilares] + [l_.x0 for l_ in ed.lajes] + [l_.x1 for l_ in ed.lajes]
    ys = [p.y for p in ed.pilares] + [l_.y0 for l_ in ed.lajes] + [l_.y1 for l_ in ed.lajes]
    x0, x1, y0, y1, z1 = min(xs) - 0.3, max(xs) + 0.3, min(ys) - 0.3, max(ys) + 0.3, ed.n_pavimentos * pe
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_zlim(0, z1)
    ax.set_box_aspect((x1 - x0, y1 - y0, z1))
    ax.set_proj_type("ortho")
    ax.view_init(elev=ELEVACAO_ISO, azim=AZIMUTE_ISO)
    ax.set_xlabel("x", fontsize=7)
    ax.set_ylabel("y", fontsize=7)
    ax.set_zlabel("z", fontsize=7)
    ax.tick_params(labelsize=6)
    ax.set_title(f"{ed.nome}: {ed.n_pavimentos} pavimentos × {pe:g} m (isométrica)" + (" — cor = aproveitamento" if util else ""), fontsize=8)
    return n_caixas


def desenhar_fundacoes(ax, ed: Edificio, fundacoes: list) -> None:
    ax.clear()
    for f in fundacoes:
        cor = COR_FUNDACAO.get(f.tipo, COR["fundacao"])
        for (x0, y0, x1, y1) in f.retangulos:
            ax.add_patch(Polygon(cantos_retangulo((x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0, f.ang), facecolor=cor if f.ok else "#f4b6b6",
                                 edgecolor="black", lw=0.7, alpha=0.85))
        if f.retangulos:
            x0, y0, x1, y1 = f.retangulos[0]
            ax.text((x0 + x1) / 2, y0, f.tipo.split(" +")[0][:14], fontsize=5.5, ha="center", va="top")
    for p in ed.pilares:
        ax.add_patch(Polygon(cantos_pilar(p), facecolor=COR["pilar"], edgecolor="black", zorder=5))
        ax.text(p.x, p.y, p.nome, fontsize=6, color="white", ha="center", va="center", zorder=6)
    xs = [p.x for p in ed.pilares] + [r[0] for f in fundacoes for r in f.retangulos] + [r[2] for f in fundacoes for r in f.retangulos]
    ys = [p.y for p in ed.pilares] + [r[1] for f in fundacoes for r in f.retangulos] + [r[3] for f in fundacoes for r in f.retangulos]
    ax.set_xlim(min(xs) - 0.5, max(xs) + 0.5)
    ax.set_ylim(min(ys) - 0.5, max(ys) + 0.5)
    ax.set_aspect("equal")
    ax.tick_params(labelsize=7)
    ax.set_title("Fundações sugeridas (planta)", fontsize=8)
    ax.grid(True, lw=0.3, alpha=0.5)

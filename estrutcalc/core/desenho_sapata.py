"""Desenho em planta da sapata (matplotlib), compartilhado pela aba e pela memória de cálculo."""
from matplotlib.patches import Rectangle

from estrutcalc.core.calculo_sapata import ResultadoSapata


def desenhar_planta(ax, r: ResultadoSapata) -> None:
    sp, c = r.sapata, r.sapata.cobrimento
    ax.add_patch(Rectangle((0, 0), r.A, r.B, facecolor="#e9e4da", edgecolor="black", lw=1.2))
    ax.add_patch(Rectangle(((r.A - sp.ap) / 2, (r.B - sp.bp) / 2), sp.ap, sp.bp, facecolor="#bdb6a7", edgecolor="black",
                           ls="--"))
    nx, ny = r.armadura_x, r.armadura_y
    for i in range(nx["n"]):
        y = c + i * nx["espac"]
        ax.plot([c, r.A - c], [y, y], color="#c00000", lw=0.7)
    for i in range(ny["n"]):
        x = c + i * ny["espac"]
        ax.plot([x, x], [c, r.B - c], color="#c00000", lw=0.7)
    ax.set_xlim(-0.15, r.A + 0.15)
    ax.set_ylim(-0.15, r.B + 0.15)
    ax.set_aspect("equal")
    ax.set_xlabel("m")
    ax.set_title(f"Sapata {r.A * 100:g} × {r.B * 100:g} × {r.h * 100:g} cm "
                 f"({'rígida' if r.rigida else 'flexível'}); N1 {nx['n']}φ{nx['bitola_mm']:g}, "
                 f"N2 {ny['n']}φ{ny['bitola_mm']:g}", fontsize=8)

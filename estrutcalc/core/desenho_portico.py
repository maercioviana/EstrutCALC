"""Desenhos matplotlib do pórtico (sem Qt): geometria, diagrama de momentos e deformada. Usados pela interface e pelo PDF."""
import numpy as np


def desenhar_geometria(ax, modelo) -> None:
    caso = modelo.casos["g"]
    for ib, b in enumerate(caso.barras):
        ni, nj = caso.nos[b.i], caso.nos[b.j]
        ax.plot([ni.x, nj.x], [ni.y, nj.y], color="#333" if modelo.tipos[ib] == "pilar" else "#2f6fc4", lw=2)
    ax.plot([n.x for n in caso.nos], [n.y for n in caso.nos], "ko", ms=3)
    ax.set_aspect("equal")
    ax.set_xlabel("x (m)")
    ax.set_ylabel("y (m)")
    ax.grid(alpha=0.25)


def desenhar_momentos(ax, r, combo: str | None) -> None:
    """Momentos no lado tracionado. combo = None desenha a envoltória (máximo azul, mínimo vermelho)."""
    caso = r.modelo.casos["g"]
    maximo = max(np.abs(b.M).max() for c in r.combos.values() for b in c.barras) or 1.0
    k = 0.9 / maximo
    for ib, b in enumerate(caso.barras):
        ni, nj = caso.nos[b.i], caso.nos[b.j]
        base = r.por_caso["g"].barras[ib]
        c, s = (nj.x - ni.x) / base.comprimento, (nj.y - ni.y) / base.comprimento
        pilha = np.array([c_.barras[ib].M for c_ in r.combos.values()])
        series = ([(pilha.max(axis=0), "#2f6fc4"), (pilha.min(axis=0), "#c0392b")] if combo is None
                  else [(r.combos[combo].barras[ib].M, "#2f6fc4")])
        for M, cor in series:
            px = ni.x + c * base.x + s * M * k   # lado tracionado = -n, com n = (-s, c)
            py = ni.y + s * base.x - c * M * k
            ax.plot(px, py, color=cor, lw=1.0)
            ax.fill(np.r_[ni.x + c * base.x, px[::-1]], np.r_[ni.y + s * base.x, py[::-1]], color=cor, alpha=0.15)


def desenhar_deformada(ax, r) -> None:
    caso = r.modelo.casos["w"]
    u = r.por_caso["w"].u
    k = 0.6 / (float(np.abs(u[:, :2]).max()) or 1.0)
    for b in caso.barras:
        ni, nj = caso.nos[b.i], caso.nos[b.j]
        ax.plot([ni.x + u[b.i][0] * k, nj.x + u[b.j][0] * k], [ni.y + u[b.i][1] * k, nj.y + u[b.j][1] * k],
                "--", color="#c0392b", lw=1.5)

"""Placa fina retangular (Kirchhoff) por diferenças finitas. Não conhece normas.

D·∇⁴w = q com w = 0 nas bordas e, conforme a borda, momento normal nulo (apoiada, w_fantasma = −w)
ou rotação nula (engastada, w_fantasma = +w). w positivo para baixo; momentos positivos tracionam a
face inferior. Resolve com q = 1 e D = 1: w vale q·l⁴/D e os momentos q·l² (escalar depois).
Arrays indexados [j, i] (j: direção y, i: direção x).
"""
from dataclasses import dataclass

import numpy as np

_SINAL = {"apoiada": -1.0, "engastada": 1.0}
_BORDAS = ("x0", "x1", "y0", "y1")


@dataclass
class ResultadoLaje:
    x: np.ndarray
    y: np.ndarray
    w: np.ndarray
    mx: np.ndarray
    my: np.ndarray


def _validar(lx, ly, bordas):
    if not (lx > 0 and ly > 0):
        raise ValueError("As dimensões da laje devem ser maiores que zero.")
    for b in _BORDAS:
        if bordas.get(b) not in _SINAL:
            raise ValueError(f'Condição da borda {b} inválida: use "apoiada" ou "engastada".')


def resolver_laje(lx: float, ly: float, bordas: dict, nu: float = 0.2, n: int = 40) -> ResultadoLaje:
    _validar(lx, ly, bordas)
    h = max(min(lx, ly) / n, (lx * ly / 2500) ** 0.5)  # limita o sistema denso a ~2500 incógnitas
    nx, ny = max(4, round(lx / h)), max(4, round(ly / h))
    hx, hy = lx / nx, ly / ny
    cx, cy, cxy = 1 / hx**4, 1 / hy**4, 1 / (hx**2 * hy**2)
    est = {(-2, 0): cx, (2, 0): cx, (0, -2): cy, (0, 2): cy,
           (-1, 0): -4 * cx - 4 * cxy, (1, 0): -4 * cx - 4 * cxy,
           (0, -1): -4 * cy - 4 * cxy, (0, 1): -4 * cy - 4 * cxy,
           (0, 0): 6 * cx + 6 * cy + 8 * cxy,
           (-1, -1): 2 * cxy, (-1, 1): 2 * cxy, (1, -1): 2 * cxy, (1, 1): 2 * cxy}

    def refletir(i, N, b0, b1):
        sinal = 1.0
        if i < 0:
            sinal, i = _SINAL[bordas[b0]], -i
        elif i > N:
            sinal, i = _SINAL[bordas[b1]], 2 * N - i
        return i, sinal

    m = (nx - 1) * (ny - 1)
    A = np.zeros((m, m))
    for j in range(1, ny):
        for i in range(1, nx):
            linha = (j - 1) * (nx - 1) + (i - 1)
            for (di, dj), c in est.items():
                ii, si = refletir(i + di, nx, "x0", "x1")
                jj, sj = refletir(j + dj, ny, "y0", "y1")
                if 0 < ii < nx and 0 < jj < ny:
                    A[linha, (jj - 1) * (nx - 1) + (ii - 1)] += c * si * sj
    W = np.zeros((ny + 1, nx + 1))
    W[1:ny, 1:nx] = np.linalg.solve(A, np.ones(m)).reshape(ny - 1, nx - 1)

    def segunda(Wm, eixo, h_, b0, b1):
        """Segunda derivada ao longo do eixo (1 = x, 0 = y), com tratamento das bordas."""
        v = Wm if eixo == 1 else Wm.T
        d = np.zeros_like(v)
        d[:, 1:-1] = (v[:, :-2] - 2 * v[:, 1:-1] + v[:, 2:]) / h_**2
        if bordas[b0] == "engastada":
            d[:, 0] = 2 * v[:, 1] / h_**2  # w_fantasma = w1 (rotação nula)
        if bordas[b1] == "engastada":
            d[:, -1] = 2 * v[:, -2] / h_**2
        return d if eixo == 1 else d.T

    wxx = segunda(W, 1, hx, "x0", "x1")
    wyy = segunda(W, 0, hy, "y0", "y1")
    return ResultadoLaje(np.linspace(0, lx, nx + 1), np.linspace(0, ly, ny + 1), W,
                         -(wxx + nu * wyy), -(wyy + nu * wxx))

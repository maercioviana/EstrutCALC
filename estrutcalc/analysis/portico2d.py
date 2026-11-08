"""Solver matricial de pórtico plano (elementos de barra de Euler-Bernoulli, 3 gdl por nó). Não conhece normas.

Convenções: x para a direita, y para cima; momento positivo anti-horário nos nós. Nos diagramas de cada barra
(local x de i para j): N positivo na tração, V = força transversal à esquerda do corte (para cima na direção
local y), M positivo traciona a fibra do lado local -y ("inferior" numa viga de i à esquerda para j à direita).
Cargas: fx para a direita, fy para cima, mz anti-horário; CargaBarra.qv é vertical para BAIXO por comprimento
da barra (global) e qloc é perpendicular à barra, positiva no sentido local +y.
"""
from dataclasses import dataclass, field

import numpy as np


@dataclass
class No:
    x: float
    y: float


@dataclass
class Barra:
    i: int
    j: int
    ea: float
    ei: float
    lib_i: bool = False  # rótula (momento nulo) na extremidade i
    lib_j: bool = False


@dataclass
class ApoioNo:
    no: int
    ux: bool = True
    uy: bool = True
    rz: bool = False


@dataclass
class CargaNo:
    no: int
    fx: float = 0.0
    fy: float = 0.0
    mz: float = 0.0


@dataclass
class CargaBarra:
    barra: int
    qv: float = 0.0
    qloc: float = 0.0


@dataclass
class Portico2D:
    nos: list
    barras: list
    apoios: list
    cargas_nos: list = field(default_factory=list)
    cargas_barras: list = field(default_factory=list)


@dataclass
class EsforcosBarra:
    x: np.ndarray
    N: np.ndarray
    V: np.ndarray
    M: np.ndarray
    comprimento: float
    f_local: np.ndarray


@dataclass
class ResultadoPortico2D:
    u: np.ndarray
    reacoes: dict
    barras: list


def _rot(c, s):
    r = np.array([[c, s, 0.0], [-s, c, 0.0], [0.0, 0.0, 1.0]])
    t = np.zeros((6, 6))
    t[:3, :3] = r
    t[3:, 3:] = r
    return t


def _k_local(ea, ei, L):
    a, b = ea / L, ei / L**3
    return np.array([
        [a, 0, 0, -a, 0, 0],
        [0, 12 * b, 6 * b * L, 0, -12 * b, 6 * b * L],
        [0, 6 * b * L, 4 * b * L**2, 0, -6 * b * L, 2 * b * L**2],
        [-a, 0, 0, a, 0, 0],
        [0, -12 * b, -6 * b * L, 0, 12 * b, -6 * b * L],
        [0, 6 * b * L, 2 * b * L**2, 0, -6 * b * L, 4 * b * L**2]])


def _validar(m: Portico2D) -> None:
    n = len(m.nos)
    if n < 2 or not m.barras:
        raise ValueError("O pórtico precisa de ao menos 2 nós e 1 barra.")
    for b in m.barras:
        if not (0 <= b.i < n and 0 <= b.j < n):
            raise ValueError("Barra ligada a nó inexistente.")
        if np.hypot(m.nos[b.j].x - m.nos[b.i].x, m.nos[b.j].y - m.nos[b.i].y) <= 1e-9:
            raise ValueError("Barra com comprimento zero.")
        if not (b.ea > 0 and b.ei > 0):
            raise ValueError("EA e EI das barras devem ser maiores que zero.")
    for a in m.apoios:
        if not 0 <= a.no < n:
            raise ValueError("Apoio em nó inexistente.")


def resolver_portico(m: Portico2D, n_est: int = 21) -> ResultadoPortico2D:
    _validar(m)
    n = len(m.nos)
    K = np.zeros((3 * n, 3 * n))
    P = np.zeros(3 * n)
    for c in m.cargas_nos:
        P[3 * c.no: 3 * c.no + 3] += (c.fx, c.fy, c.mz)
    infos = []
    for ib, b in enumerate(m.barras):
        ni, nj = m.nos[b.i], m.nos[b.j]
        L = float(np.hypot(nj.x - ni.x, nj.y - ni.y))
        c, s = (nj.x - ni.x) / L, (nj.y - ni.y) / L
        wx = qy = 0.0
        for cb in m.cargas_barras:
            if cb.barra == ib:
                wx += -cb.qv * s
                qy += -cb.qv * c + cb.qloc
        F = -np.array([wx * L / 2, qy * L / 2, qy * L**2 / 12, wx * L / 2, qy * L / 2, -qy * L**2 / 12])
        k = _k_local(b.ea, b.ei, L)
        liberados = [i for i, f in ((2, b.lib_i), (5, b.lib_j)) if f]
        kc, fc = k.copy(), F.copy()
        if liberados:
            R = liberados
            N_ = [i for i in range(6) if i not in R]
            krr_inv = np.linalg.inv(k[np.ix_(R, R)])
            kc = np.zeros((6, 6))
            kc[np.ix_(N_, N_)] = k[np.ix_(N_, N_)] - k[np.ix_(N_, R)] @ krr_inv @ k[np.ix_(R, N_)]
            fc = np.zeros(6)
            fc[N_] = F[N_] - k[np.ix_(N_, R)] @ krr_inv @ F[R]
        T = _rot(c, s)
        idx = np.r_[3 * b.i: 3 * b.i + 3, 3 * b.j: 3 * b.j + 3]
        K[np.ix_(idx, idx)] += T.T @ kc @ T
        P[idx] += T.T @ (-fc)
        infos.append((idx, T, k, F, liberados, L, wx, qy))

    fixos = sorted({3 * a.no + d for a in m.apoios for d, f in enumerate((a.ux, a.uy, a.rz)) if f})
    livres = [d for d in range(3 * n) if d not in fixos]
    u = np.zeros(3 * n)
    if livres:
        kff = K[np.ix_(livres, livres)]
        sv = np.linalg.svd(kff, compute_uv=False)
        if sv.min() / sv.max() < 1e-12:
            raise ValueError("Estrutura instável: faltam apoios ou vínculos.")
        u[livres] = np.linalg.solve(kff, P[livres])
    reac = K @ u - P
    reacoes = {}
    for a in m.apoios:
        r = reac[3 * a.no: 3 * a.no + 3]
        rx, ry, mz = (float(r[0]) if a.ux else 0.0, float(r[1]) if a.uy else 0.0, float(r[2]) if a.rz else 0.0)
        antigo = reacoes.get(a.no, (0.0, 0.0, 0.0))
        reacoes[a.no] = (antigo[0] + rx, antigo[1] + ry, antigo[2] + mz)

    barras = []
    for idx, T, k, F, liberados, L, wx, qy in infos:
        ul = T @ u[idx]
        if liberados:
            R = liberados
            N_ = [i for i in range(6) if i not in R]
            ul[R] = -np.linalg.solve(k[np.ix_(R, R)], F[R] + k[np.ix_(R, N_)] @ ul[N_])
        f = k @ ul + F
        xs = np.linspace(0.0, L, n_est)
        Nn = -f[0] - wx * xs
        V = f[1] + qy * xs
        M = -f[2] + f[1] * xs + qy * xs**2 / 2
        for arr in (Nn, V, M):
            arr[np.abs(arr) < 1e-7] = 0.0
        barras.append(EsforcosBarra(xs, Nn, V, M, L, f))
    return ResultadoPortico2D(u.reshape(n, 3), reacoes, barras)


def combinar(parcelas: list) -> ResultadoPortico2D:
    """Soma linear de resultados: [(fator, ResultadoPortico2D), ...] (mesmo modelo e mesmas estações)."""
    base = parcelas[0][1]
    u = sum(f * r.u for f, r in parcelas)
    chaves = {k for _, r in parcelas for k in r.reacoes}
    reac = {k: tuple(sum(f * r.reacoes.get(k, (0, 0, 0))[d] for f, r in parcelas) for d in range(3)) for k in chaves}
    barras = []
    for ib, b0 in enumerate(base.barras):
        barras.append(EsforcosBarra(
            b0.x, *[sum(f * getattr(r.barras[ib], nome) for f, r in parcelas) for nome in ("N", "V", "M")],
            b0.comprimento, sum(f * r.barras[ib].f_local for f, r in parcelas)))
    return ResultadoPortico2D(u, reac, barras)

"""Solver matricial 1D (elementos de viga de Euler-Bernoulli). Não conhece normas.

Convenções: cargas positivas para baixo; momento positivo traciona a fibra inferior;
reações positivas para cima; flecha positiva para cima (para baixo é negativa).
"""
from dataclasses import dataclass, field

import numpy as np

from estrutcalc.core.viga import Viga

_EPS = 1e-9


@dataclass
class Resultado1D:
    x: np.ndarray
    M: np.ndarray
    V: np.ndarray
    flecha: np.ndarray
    reacoes: dict  # x do apoio -> reação vertical (N, para cima)
    momentos_reacao: dict = field(default_factory=dict)  # x -> momento (N·m, anti-horário)


def _validar(v: Viga) -> None:
    if not v.comprimento > 0:
        raise ValueError("O comprimento da viga deve ser maior que zero.")
    if not v.ei > 0:
        raise ValueError("A rigidez EI deve ser maior que zero.")
    L = v.comprimento
    n_eng = sum(a.tipo == "engaste" for a in v.apoios)
    n_art = sum(a.tipo == "articulado" for a in v.apoios)
    if n_eng == 0 and n_art < 2:
        raise ValueError("Viga instável: use um engaste ou pelo menos dois apoios.")
    for a in v.apoios:
        if not -_EPS <= a.x <= L + _EPS:
            raise ValueError("Apoio fora da viga.")
    for c in v.distribuidas:
        if not (0 <= c.x0 < c.x1 <= L + _EPS):
            raise ValueError("Carga distribuída fora da viga ou com extremos inválidos.")
    for c in v.pontuais:
        if not 0 <= c.x <= L + _EPS:
            raise ValueError("Carga pontual fora da viga.")


def _q_em(v: Viga, xm: float) -> float:
    return sum(c.q for c in v.distribuidas if c.x0 <= xm <= c.x1)


def resolver(viga: Viga, n_pontos: int = 201) -> Resultado1D:
    _validar(viga)
    L = viga.comprimento
    chave = [0.0, L] + [a.x for a in viga.apoios] + [c.x for c in viga.pontuais]
    for c in viga.distribuidas:
        chave += [c.x0, c.x1]
    nos = np.unique(np.round(np.concatenate([np.linspace(0, L, n_pontos), chave]), 12))
    n = len(nos)
    K = np.zeros((2 * n, 2 * n))
    F = np.zeros(2 * n)
    for i in range(n - 1):
        l = nos[i + 1] - nos[i]
        k = viga.ei / l**3 * np.array([
            [12, 6 * l, -12, 6 * l],
            [6 * l, 4 * l**2, -6 * l, 2 * l**2],
            [-12, -6 * l, 12, -6 * l],
            [6 * l, 2 * l**2, -6 * l, 4 * l**2]])
        d = slice(2 * i, 2 * i + 4)
        K[d, d] += k
        w = _q_em(viga, 0.5 * (nos[i] + nos[i + 1]))
        F[d] += np.array([-w * l / 2, -w * l**2 / 12, -w * l / 2, w * l**2 / 12])
    for c in viga.pontuais:
        F[2 * int(np.argmin(abs(nos - c.x)))] -= c.P

    fixos = []
    idx_apoio = {}
    for a in viga.apoios:
        j = int(np.argmin(abs(nos - a.x)))
        idx_apoio[a.x] = j
        fixos.append(2 * j)
        if a.tipo == "engaste":
            fixos.append(2 * j + 1)
    fixos = sorted(set(fixos))
    livres = [d for d in range(2 * n) if d not in fixos]
    u = np.zeros(2 * n)
    if livres:
        u[livres] = np.linalg.solve(K[np.ix_(livres, livres)], F[livres])
    reac = K @ u - F

    reacoes, momentos = {}, {}
    for a in viga.apoios:
        j = idx_apoio[a.x]
        reacoes[a.x] = float(reac[2 * j]) if abs(reac[2 * j]) > 1e-9 else 0.0
        if a.tipo == "engaste":
            momentos[a.x] = float(reac[2 * j + 1])

    # esforços por equilíbrio do trecho à esquerda, incluindo pontos duplicados (limite à esquerda)
    sal = [a.x for a in viga.apoios if 0 < a.x < L] + [c.x for c in viga.pontuais if 0 < c.x < L]
    xs = np.sort(np.concatenate([nos, np.array(sal) - 1e-9]))
    M = np.zeros(len(xs))
    V = np.zeros(len(xs))
    for k, x in enumerate(xs):
        for a in viga.apoios:
            if a.x <= x:
                V[k] += reacoes[a.x]
                M[k] += reacoes[a.x] * (x - a.x) - momentos.get(a.x, 0.0)
        for c in viga.pontuais:
            if c.x <= x:
                V[k] -= c.P
                M[k] -= c.P * (x - c.x)
        for c in viga.distribuidas:
            if x > c.x0:
                b = min(x, c.x1)
                V[k] -= c.q * (b - c.x0)
                M[k] -= c.q * (b - c.x0) * (x - (c.x0 + b) / 2)
    flecha = np.interp(xs, nos, u[0::2])
    M[np.abs(M) < 1e-6] = 0.0
    V[np.abs(V) < 1e-6] = 0.0
    return Resultado1D(xs, M, V, flecha, reacoes, momentos)

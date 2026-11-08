"""Capacidade resistente de seção retangular sob flexo-compressão normal (NBR 6118:2023 itens 17.2.2 e 8.2.10).

Compatibilidade de deformações com integração por fatias: diagrama tensão-deformação parábola-retângulo do
concreto (εc2 = 2‰, εcu = 3,5‰, n = 2, válido para fck ≤ 50 MPa) e aço bilinear. Domínios 2 a 5; a compressão
é positiva e o concreto não resiste à tração. Origem das coordenadas das barras no centro da seção.
"""
import math
from dataclasses import dataclass

import numpy as np

from estrutcalc.materials.aco import Aco
from estrutcalc.materials.concreto import Concreto

EPS_C2, EPS_CU, N_PAR = 0.002, 0.0035, 2.0
EPS_SU = 0.010
FATIAS = 200


@dataclass(frozen=True)
class Barra:
    x: float
    y: float
    area: float  # m²


def layout_barras(b: float, h: float, n_b: int, n_h: int, phi_mm: float, d_linha: float) -> list[Barra]:
    """Barras no perímetro: n_b em cada face de largura b e n_h em cada face de altura h (cantos compartilhados)."""
    if n_b < 2 or n_h < 2:
        raise ValueError("Use ao menos 2 barras em cada face.")
    area = math.pi * (phi_mm * 1e-3) ** 2 / 4
    xs = np.linspace(-(b / 2 - d_linha), b / 2 - d_linha, n_b)
    ys = np.linspace(-(h / 2 - d_linha), h / 2 - d_linha, n_h)
    lista = [Barra(float(x), float(y), area) for y in (ys[0], ys[-1]) for x in xs]
    lista += [Barra(float(x), float(y), area) for y in ys[1:-1] for x in (xs[0], xs[-1])]
    return lista


def _tensao_concreto(eps: np.ndarray, fcd: float) -> np.ndarray:
    parab = 1.0 - (1.0 - np.clip(eps, 0.0, EPS_C2) / EPS_C2) ** N_PAR
    return 0.85 * fcd * np.where(eps <= 0, 0.0, np.where(eps < EPS_C2, parab, 1.0))


def curva_NM(b: float, h: float, barras: list[Barra], concreto: Concreto, aco: Aco, direcao: str):
    """Pares (N, M) do estado limite último variando a posição da linha neutra; N e M em N e N·m.

    direcao "h": a flexão ocorre no plano da altura h (profundidade medida em y, fatias de largura b);
    direcao "b": no plano da largura b (profundidade em x, fatias de largura h)."""
    if concreto.fck_MPa > 50:
        raise ValueError("Pilares com fck > 50 MPa ainda não são calculados (fase 3 cobre C20 a C50).")
    prof, larg = (h, b) if direcao == "h" else (b, h)
    t_bar = np.array([(prof / 2 - (bb.y if direcao == "h" else bb.x)) for bb in barras])
    a_bar = np.array([bb.area for bb in barras])
    d = float(t_bar.max())
    t_c = (np.arange(FATIAS) + 0.5) * prof / FATIAS
    dt = prof / FATIAS
    x23 = EPS_CU / (EPS_CU + EPS_SU) * d
    t_pivo = prof * (1 - EPS_C2 / EPS_CU)
    grade = np.concatenate([np.linspace(1e-4 * prof, x23, 40, endpoint=False), np.linspace(x23, prof, 70, endpoint=False),
                            prof * (1 + np.geomspace(1e-3, 300, 90))])
    # ε(t) = c1(x)·(x − t): c1 é a curvatura do plano de deformações em cada domínio (2, 3-4, 5)
    c1 = np.where(grade <= x23, EPS_SU / (d - grade),
                  np.where(grade <= prof, EPS_CU / grade, EPS_C2 / (grade - t_pivo)))
    eps_c = c1[:, None] * (grade[:, None] - t_c[None, :])
    eps_s = c1[:, None] * (grade[:, None] - t_bar[None, :])
    fc = _tensao_concreto(eps_c, concreto.fcd) * larg * dt
    fs = np.clip(aco.es * eps_s, -aco.fyd, aco.fyd) * a_bar[None, :]
    N = fc.sum(axis=1) + fs.sum(axis=1)
    M = (fc * (prof / 2 - t_c)[None, :]).sum(axis=1) + (fs * (prof / 2 - t_bar)[None, :]).sum(axis=1)
    return np.maximum.accumulate(N), M


def momento_resistente(b: float, h: float, barras: list[Barra], concreto: Concreto, aco: Aco,
                       nd: float, direcao: str) -> float:
    """Momento resistente (N·m) na direção dada para a força normal de cálculo nd (compressão positiva)."""
    N, M = curva_NM(b, h, barras, concreto, aco, direcao)
    if nd >= N.max():
        return 0.0
    return float(max(np.interp(nd, N, M), 0.0))

"""Esbeltez e efeitos locais de 2ª ordem em pilares - NBR 6118:2023 item 15.8 (valores conferidos pelo autor).

Pilar biapoiado sem cargas transversais: αb = 0,6 + 0,4·MB/MA ≥ 0,4 (15.8.2); λ1 = (25 + 12,5·e1/h)/αb, com
35 ≤ λ1 ≤ 90; momento mínimo M1d,min = Nd·(0,015 + 0,03·h) (15.8.3.3.3); método do pilar-padrão com
curvatura aproximada (15.8.3.3.2), válido para λ ≤ 90.
"""
import math

from estrutcalc.materials.concreto import Concreto


def esbeltez(le: float, h: float) -> float:
    """λ = le/i, com i = h/√12 (seção retangular)."""
    return le * math.sqrt(12) / h


def alfa_b(ma: float, mb: float) -> float:
    """MA é o momento de maior valor absoluto; MB/MA é positivo se tracionam a mesma face."""
    if abs(mb) > abs(ma):
        ma, mb = mb, ma
    if ma == 0:
        return 1.0
    return min(1.0, max(0.4, 0.6 + 0.4 * mb / ma))


def lambda1(nd: float, m1da: float, h: float, alfab: float) -> float:
    e1 = abs(m1da) / nd
    return min(90.0, max(35.0, (25 + 12.5 * e1 / h) / alfab))


def m1d_min(nd: float, h: float) -> float:
    return nd * (0.015 + 0.03 * h)


def curvatura_aproximada(nd: float, ac: float, h: float, concreto: Concreto) -> float:
    """1/r = 0,005/(h·(ν + 0,5)) ≤ 0,005/h, com ν = Nd/(Ac·fcd)."""
    nu = nd / (ac * concreto.fcd)
    return min(0.005 / (h * (nu + 0.5)), 0.005 / h)


def momento_total_padrao(nd: float, m1da: float, alfab: float, ac: float, h: float, le: float,
                         concreto: Concreto) -> float:
    """Msd,tot = αb·M1d,A + Nd·le²/10·(1/r) ≥ M1d,A."""
    total = alfab * m1da + nd * le**2 / 10 * curvatura_aproximada(nd, ac, h, concreto)
    return max(total, m1da)

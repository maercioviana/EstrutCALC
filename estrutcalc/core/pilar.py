"""Modelo de dados do pilar retangular (SI: m, N, N·m). Forças e momentos CARACTERÍSTICOS (g + q).

Direção "h": flexão no plano da altura h (excentricidade medida ao longo de h); direção "b": no plano da largura b.
MA e MB são os momentos nas extremidades; MB/MA > 0 quando tracionam a mesma face.
"""
from dataclasses import dataclass


@dataclass
class Pilar:
    nome: str = "Pilar 1"
    b: float = 0.25
    h: float = 0.40
    le_h: float = 3.0       # comprimento equivalente (flambagem) no plano de h
    le_b: float = 3.0       # idem no plano de b
    nk: float = 800e3       # N, compressão característica
    ma_h: float = 30e3      # N·m
    mb_h: float = 15e3
    ma_b: float = 0.0
    mb_b: float = 0.0
    fck_MPa: float = 25.0
    classe: str = "II"

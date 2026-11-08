"""Conversões entre unidades de projeto (kN, cm, MPa) e SI interno (N, m, Pa)."""


def kN(x: float) -> float:
    return x * 1000.0


def to_kN(n: float) -> float:
    return n / 1000.0


def cm(x: float) -> float:
    return x / 100.0


def to_cm(m: float) -> float:
    return m * 100.0


def MPa(x: float) -> float:
    return x * 1e6


def to_MPa(pa: float) -> float:
    return pa / 1e6

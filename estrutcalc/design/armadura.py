"""Escolha de barras por faixa de 1 m (lajes). Espaçamento máximo: min(2h; 20 cm) - NBR 6118:2023 item 20.1."""
import math

BITOLAS_MM = (6.3, 8.0, 10.0, 12.5)
ESPACAMENTO_MIN_CM = 8.0


def sugerir_barras(as_m2_por_m: float, h: float) -> tuple[float, float]:
    """Devolve (bitola em mm, espaçamento em cm): a menor bitola com espaçamento ≥ 8 cm."""
    s_max_cm = min(2 * h, 0.20) * 100
    escolhida = None
    for phi in BITOLAS_MM:
        area = math.pi * (phi * 1e-3) ** 2 / 4
        s_cm = area / as_m2_por_m * 100 if as_m2_por_m > 0 else s_max_cm
        escolhida = (phi, s_cm)
        if s_cm >= ESPACAMENTO_MIN_CM:
            break
    phi, s_cm = escolhida
    return phi, math.floor(min(s_cm, s_max_cm) * 2 + 1e-9) / 2

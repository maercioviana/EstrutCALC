"""Detalhamento da armadura inferior de sapata: escolha de bitola/espaçamento e ancoragem (NBR 6118, de memória)."""
import math

from estrutcalc.design.sapata import ED_MEM

BITOLAS_MM = (8.0, 10.0, 12.5, 16.0, 20.0)
ESPAC_MIN, ESPAC_MAX = 0.10, 0.20


def comprimento_basico(bitola_mm: float, fck_MPa: float, fyd: float) -> float:
    """lb = (φ/4)(fyd/fbd); fbd = η1·η2·η3·fctd, η1 = 2,25 (nervurada), η2 = 1 (boa aderência), η3 = 1;
    fctd = 0,21·fck^(2/3)/1,4 MPa. Retorna metros."""
    fctd = 0.21 * fck_MPa ** (2 / 3) / 1.4
    fbd = 2.25 * fctd * 1e6
    return (bitola_mm / 1000) / 4 * fyd / fbd


def detalhar(as_total: float, largura: float, comprimento: float, cobrimento: float, h: float, ap: float,
             fck_MPa: float, fyd: float) -> dict:
    """Armadura paralela a `comprimento`, distribuída ao longo de `largura`; as_total em m². Barras com ganchos
    verticais nas pontas (h − 2c). Devolve a combinação de menor massa com espaçamento de 10 a 20 cm."""
    util = largura - 2 * cobrimento
    if util <= 0 or as_total < 0:
        raise ValueError("Sapata estreita demais para a armadura.")
    n_min = max(2, math.ceil(util / ESPAC_MAX - 1e-9) + 1)
    melhor = None
    for fi in BITOLAS_MM:
        a1 = math.pi * (fi / 1000) ** 2 / 4
        n = max(n_min, math.ceil(as_total / a1 - 1e-9))
        espac = util / (n - 1)
        if espac < ESPAC_MIN - 1e-9:
            continue
        if melhor is None or n * a1 < melhor[0] - 1e-12:
            melhor = (n * a1, fi, n, espac, a1)
    if melhor is None:
        raise ValueError("Não há combinação de barras com espaçamento entre 10 e 20 cm: aumente a sapata.")
    _, fi, n, espac, a1 = melhor
    gancho = max(h - 2 * cobrimento, 0.0)
    lb = comprimento_basico(fi, fck_MPa, fyd)
    lb_nec = max(0.7 * lb, 10 * fi / 1000, 0.10)          # com gancho (α1 = 0,7)
    disponivel = (comprimento - ap) / 2 - cobrimento
    return dict(bitola_mm=fi, n=n, espac=espac, comp_barra=comprimento - 2 * cobrimento + 2 * gancho, gancho=gancho,
                lb=lb, lb_nec=lb_nec, disponivel=disponivel, ancora_ok=lb_nec <= disponivel + 1e-9,
                as_efetivo=n * a1, item=ED_MEM)

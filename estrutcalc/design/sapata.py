"""Verificações de sapata isolada (NBR 6122 e NBR 6118). SI: m, N, N·m, Pa.

Etiquetas: ED_MEM = escrito de memória, a conferir contra o texto da norma (os textos da ABNT são pagos).
"""
import math

ED_MEM = "NBR 6122 / NBR 6118 (de memória; conferir)"
INF = float("inf")


def arredondar_5cm(x: float) -> float:
    """Arredonda PARA CIMA ao múltiplo de 5 cm."""
    return math.ceil(round(x / 0.05, 9)) * 0.05


def area_necessaria(nk: float, pp_pct: float, sigma_adm: float) -> float:
    if nk <= 0:
        raise ValueError("A normal Nk deve ser de compressão (maior que zero).")
    if sigma_adm <= 0:
        raise ValueError("A tensão admissível do solo deve ser maior que zero.")
    return nk * (1 + pp_pct) / sigma_adm


def tensoes_solo(N: float, Mx: float, My: float, A: float, B: float) -> dict:
    """Tensões na base. ex = My/N (direção A), ey = Mx/N (direção B). Linear dentro do núcleo central;
    contato parcial triangular só para excentricidade em uma direção; biaxial fora do núcleo -> ValueError."""
    if N <= 0:
        raise ValueError("A normal na base deve ser de compressão (maior que zero).")
    ex, ey = abs(My) / N, abs(Mx) / N
    if ex >= A / 2 or ey >= B / 2:
        raise ValueError("Excentricidade maior que metade do lado da sapata: aumente as dimensões.")
    media = N / (A * B)
    if ex / A + ey / B <= 1 / 6 + 1e-12:
        smax = media * (1 + 6 * ex / A + 6 * ey / B)
        smin = media * (1 - 6 * ex / A - 6 * ey / B)
        return dict(sigma_max=smax, sigma_min=smin, ex=ex, ey=ey, parcial=False, area_comprimida=A * B)
    if ex > 0 and ey > 0:
        raise ValueError("Excentricidade nas duas direções fora do núcleo central: aumente a sapata.")
    lado, e, outro = (A, ex, B) if ex > 0 else (B, ey, A)
    c = 3 * (lado / 2 - e)                      # comprimento comprimido
    smax = 2 * N / (c * outro)
    return dict(sigma_max=smax, sigma_min=0.0, ex=ex, ey=ey, parcial=True, area_comprimida=c * outro)


def tombamento(N: float, M: float, lado: float) -> float:
    """Coeficiente Mestabilizante/Mtombador em torno da aresta (N·lado/2)/|M|."""
    return INF if M == 0 else (N * lado / 2) / abs(M)


def deslizamento(N: float, H: float, phi_graus: float, c: float, A: float, B: float) -> float:
    """Coeficiente (N·tanφ + c·A·B)/|H|; c em Pa."""
    return INF if H == 0 else (N * math.tan(math.radians(phi_graus)) + c * A * B) / abs(H)


# ---------------------------------------------------------------- concreto armado (NBR 6118)
def altura_minima_rigida(a: float, ap: float) -> float:
    return (a - ap) / 3


def e_rigida(h: float, a: float, ap: float) -> bool:
    return h >= altura_minima_rigida(a, ap) - 1e-9


def armadura_bielas(nd: float, a: float, ap: float, d: float, fyd: float) -> dict:
    """Método das bielas: Rs = Nd(a − ap)/(8d); As = Rs/fyd (armadura paralela ao lado a)."""
    rs = nd * (a - ap) / (8 * d)
    return dict(rs=rs, as_nec=rs / fyd)


def biela_compressao(nd: float, ap: float, bp: float, d: float, fck_MPa: float, fcd: float) -> dict:
    """Tensão de compressão no contorno do pilar: τSd = Nd/(u0·d) ≤ 0,27·αv2·fcd, αv2 = 1 − fck/250."""
    tensao = nd / (2 * (ap + bp) * d)
    limite = 0.27 * (1 - fck_MPa / 250) * fcd
    return dict(tensao=tensao, limite=limite, util=tensao / limite)


def armadura_flexao(sigma_d: float, a: float, ap: float, b: float, d: float, h: float, fcd: float, fyd: float) -> dict:
    """Sapata flexível: balanço até a seção a 0,15·ap da face do pilar; bloco retangular 0,8x·0,85fcd."""
    balanco = (a - ap) / 2 + 0.15 * ap
    md = sigma_d * b * balanco**2 / 2
    k = 0.68 * b * fcd
    disc = (k * d) ** 2 - 4 * (0.4 * k) * md
    as_min = 0.0015 * b * h
    if disc < 0:
        return dict(md=md, x=float("nan"), as_nec=float("nan"), as_min=as_min, ok=False)
    x = (k * d - math.sqrt(disc)) / (2 * 0.4 * k)
    as_nec = md / ((d - 0.4 * x) * fyd)
    return dict(md=md, x=x, as_nec=as_nec, as_min=as_min, ok=x <= 0.45 * d)


def puncao(nd: float, sigma_d: float, ap: float, bp: float, d: float, fck_MPa: float, rho: float) -> dict:
    """Contorno C' a 2d do pilar, sem momento: τSd = (Nd − σd·Ac')/(u·d) contra τRd1 (sem armadura de punção).
    τRd1 = 0,13(1 + √(20/d[cm]))(100ρ·fck)^(1/3) MPa (não se considera o aumento 2d/a' das sapatas: conservador)."""
    u = 2 * (ap + bp) + 4 * math.pi * d
    area = ap * bp + 4 * d * (ap + bp) + math.pi * (2 * d) ** 2
    f_sd = max(nd - sigma_d * area, 0.0)
    tau_sd = f_sd / (u * d)
    tau_rd1 = 0.13 * (1 + math.sqrt(20 / (d * 100))) * (100 * rho * fck_MPa) ** (1 / 3) * 1e6
    return dict(tau_sd=tau_sd, tau_rd1=tau_rd1, util=tau_sd / tau_rd1, u=u)

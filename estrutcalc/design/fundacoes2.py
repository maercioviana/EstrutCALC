"""Funções puras das fundações da fase 2 (corrida, bloco sobre estacas, associada, divisa, radier). SI: m, N, N·m, Pa.
Todos os itens de norma são de memória (os textos da ABNT não foram acessados): conferir em docs/CONFERENCIA-NORMAS.md."""
import math

from estrutcalc.design.sapata import ED_MEM

BITOLAS_FUND = (8.0, 10.0, 12.5, 16.0, 20.0, 25.0)
ESPACAMENTO_ESTACA = {"pré-moldada": 2.5, "hélice contínua": 3.0, "escavada": 3.0, "raiz": 3.0}   # × diâmetro
TIPOS_ESTACA = tuple(ESPACAMENTO_ESTACA)
BORDA_ESTACA = 0.15          # m, do bordo da estaca ao bordo do bloco


def barras_por_metro(as_m: float, bitolas=BITOLAS_FUND, s_min: float = 0.10, s_max: float = 0.20) -> tuple[float, float]:
    """(φ mm, espaçamento m, múltiplo de 0,5 cm) da menor bitola cujo espaçamento fica entre s_min e s_max."""
    if as_m < 0:
        raise ValueError("Armadura negativa.")
    for fi in bitolas:
        a1 = math.pi * (fi / 1000) ** 2 / 4
        s = a1 / as_m if as_m > 0 else s_max
        s = math.floor(min(s, s_max) * 200 + 1e-9) / 200
        if s >= s_min - 1e-9:
            return fi, s
    raise ValueError("Armadura excessiva para o espaçamento mínimo de 10 cm: aumente a altura ou a largura.")


def cisalhamento_unidirecional(vd: float, d: float, b: float, rho: float, fck_MPa: float) -> dict:
    """Laje/sapata sem armadura transversal: VRd1 = τRd·k·(1,2 + 40ρ)·b·d; τRd = 0,25·fctd; k = máx(1; 1,6 − d)."""
    fctd = 0.21 * fck_MPa ** (2 / 3) / 1.4 * 1e6
    tau = 0.25 * fctd
    k = max(1.0, 1.6 - d)
    vrd1 = tau * k * (1.2 + 40 * min(rho, 0.02)) * b * d
    return dict(vrd1=vrd1, util=abs(vd) / vrd1 if vrd1 > 0 else math.inf)


# ------------------------------------------------------------------ estacas
def espacamento_estaca(tipo: str, diam: float) -> float:
    if tipo not in ESPACAMENTO_ESTACA:
        raise ValueError(f"Tipo de estaca desconhecido: {tipo}.")
    return math.ceil(round(ESPACAMENTO_ESTACA[tipo] * diam / 0.05, 9)) * 0.05


def arranjo_estacas(n: int, e: float) -> list[tuple[float, float]]:
    """Coordenadas (x, y) dos eixos das estacas, centradas na origem; e = distância entre eixos."""
    if n == 1:
        return [(0.0, 0.0)]
    if n == 2:
        return [(-e / 2, 0.0), (e / 2, 0.0)]
    if n == 3:
        return [(-e / 2, -e / (2 * math.sqrt(3))), (e / 2, -e / (2 * math.sqrt(3))), (0.0, e / math.sqrt(3))]
    if n == 4:
        return [(sx * e / 2, sy * e / 2) for sy in (-1, 1) for sx in (-1, 1)]
    if n == 5:
        r = e / math.sqrt(2)
        return [(sx * r, sy * r) for sy in (-1, 1) for sx in (-1, 1)] + [(0.0, 0.0)]
    if n == 6:
        return [(x, sy * e / 2) for sy in (-1, 1) for x in (-e, 0.0, e)]
    raise ValueError("Blocos com mais de 6 estacas estão fora do escopo (ou menos de 1).")


def reacoes_estacas(coords: list, N: float, Mx: float, My: float) -> list[float]:
    """Bloco rígido: Ri = N/n + My·xi/Σx² + Mx·yi/Σy² (compressão positiva)."""
    n = len(coords)
    sx = sum(x * x for x, _ in coords)
    sy = sum(y * y for _, y in coords)
    return [N / n + (My * x / sx if sx > 1e-12 else 0.0) + (Mx * y / sy if sy > 1e-12 else 0.0) for x, y in coords]


def altura_util_minima(coords: list, ap: float, bp: float) -> float:
    """Biela a 45°: d ≥ máx(ri − a_eq/4), ri = distância do eixo da estaca ao centro do pilar (Blévot)."""
    if len(coords) == 1:
        return 0.0
    a_eq = math.sqrt(ap * bp)
    return max(math.hypot(x, y) - a_eq / 4 for x, y in coords)


def angulos_bielas(coords: list, d: float, ap: float, bp: float) -> float:
    """Menor ângulo (graus) das bielas com a horizontal; 90° para uma só estaca."""
    if len(coords) == 1:
        return 90.0
    a_eq = math.sqrt(ap * bp)
    return min(math.degrees(math.atan2(d, max(math.hypot(x, y) - a_eq / 4, 1e-9))) for x, y in coords)


def tirantes(coords: list, rd: list, ap: float, bp: float, d: float) -> dict:
    """Forças de tração de cálculo nos tirantes (N): tx ao longo de x, ty ao longo de y, por tirante.
    Cada estaca empurra horizontalmente Ri·(ri − a/4)/d; n = 3 usa os três lados do triângulo (H/√3)."""
    n = len(coords)
    if n == 1:
        return dict(tx=0.0, ty=0.0, lados=0)
    if n == 3:
        a_eq = math.sqrt(ap * bp)
        h = max(r * (math.hypot(x, y) - a_eq / 4) / d for (x, y), r in zip(coords, rd))
        return dict(tx=h / math.sqrt(3), ty=0.0, lados=3)
    tx = max((r * max(abs(x) - ap / 4, 0.0) / d for (x, _), r in zip(coords, rd)), default=0.0)
    ty = max((r * max(abs(y) - bp / 4, 0.0) / d for (_, y), r in zip(coords, rd)), default=0.0)
    return dict(tx=tx, ty=ty, lados=0)


def tensoes_biela(nd: float, rd_max: float, ap: float, bp: float, area_estaca: float, theta_graus: float,
                  fck_MPa: float, fcd: float) -> dict:
    """σ no pilar = Nd/(Ap·sen²θ) ≤ 1,4·αv2·fcd; σ na estaca = Rd/(Ae·sen²θ) ≤ 0,85·αv2·fcd (de memória)."""
    s2 = math.sin(math.radians(theta_graus)) ** 2
    av2 = 1 - fck_MPa / 250
    sp = nd / (ap * bp * s2)
    se = rd_max / (area_estaca * s2)
    lp, le = 1.4 * av2 * fcd, 0.85 * av2 * fcd
    return dict(sigma_pilar=sp, limite_pilar=lp, util_pilar=sp / lp, sigma_estaca=se, limite_estaca=le, util_estaca=se / le)


# ------------------------------------------------------------------ viga sobre base elástica (faixas do radier)
def viga_sobre_molas(L: float, ei: float, k_linha: float, cargas: list[tuple[float, float]], n: int = 200) -> dict:
    """Viga de Euler-Bernoulli sobre molas de Winkler (k_linha em N/m² = kv·largura), bordas livres, n elementos.
    `cargas` = [(x, P)] pontuais em N (para baixo). Devolve x, M (N·m, positivo traciona a face inferior), V (N) e
    a pressão p(x) = k·w (N/m) com w positivo para baixo (recalque)."""
    import numpy as np
    if L <= 0 or ei <= 0 or k_linha < 0:
        raise ValueError("Parâmetros inválidos da viga sobre molas.")
    h = L / n
    nd = 2 * (n + 1)
    K = np.zeros((nd, nd))
    ke = ei / h**3 * np.array([[12, 6 * h, -12, 6 * h], [6 * h, 4 * h * h, -6 * h, 2 * h * h],
                               [-12, -6 * h, 12, -6 * h], [6 * h, 2 * h * h, -6 * h, 4 * h * h]])
    ks = k_linha * h / 420 * np.array([[156, 22 * h, 54, -13 * h], [22 * h, 4 * h * h, 13 * h, -3 * h * h],
                                       [54, 13 * h, 156, -22 * h], [-13 * h, -3 * h * h, -22 * h, 4 * h * h]])
    for e in range(n):
        s = slice(2 * e, 2 * e + 4)
        K[s, s] += ke + ks
    F = np.zeros(nd)
    for x, P in cargas:
        i = min(max(int(round(x / h)), 0), n)
        F[2 * i] += P
    u = np.linalg.solve(K, F)
    w = u[0::2]
    M = np.zeros(n + 1)
    V = np.zeros(n + 1)
    for i in range(n + 1):
        e = min(i, n - 1)
        s = slice(2 * e, 2 * e + 4)
        loc = u[s]
        xi = (i - e)                                   # 0 ou 1 (nó local)
        # curvatura e terceira derivada do elemento no nó local
        if xi == 0:
            kappa = (-6 * loc[0] - 4 * h * loc[1] + 6 * loc[2] - 2 * h * loc[3]) / h**2
            cort = (12 * loc[0] + 6 * h * loc[1] - 12 * loc[2] + 6 * h * loc[3]) / h**3
        else:
            kappa = (6 * loc[0] + 2 * h * loc[1] - 6 * loc[2] + 4 * h * loc[3]) / h**2
            cort = (12 * loc[0] + 6 * h * loc[1] - 12 * loc[2] + 6 * h * loc[3]) / h**3
        M[i] = -ei * kappa
        V[i] = ei * cort
    x = np.linspace(0, L, n + 1)
    return dict(x=x, w=w, M=M, V=V, p=k_linha * w)


__all__ = ["ED_MEM"]

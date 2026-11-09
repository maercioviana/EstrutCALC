"""Geometria 2D para o motor CAD (pontos são tuplas (x, y) em unidades do desenho)."""
import math

EPS = 1e-9
Pt = tuple


def soma(a: Pt, b: Pt) -> Pt:
    return (a[0] + b[0], a[1] + b[1])


def sub(a: Pt, b: Pt) -> Pt:
    return (a[0] - b[0], a[1] - b[1])


def mul(a: Pt, k: float) -> Pt:
    return (a[0] * k, a[1] * k)


def dot(a: Pt, b: Pt) -> float:
    return a[0] * b[0] + a[1] * b[1]


def cruz(a: Pt, b: Pt) -> float:
    return a[0] * b[1] - a[1] * b[0]


def dist(a: Pt, b: Pt) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def ponto_medio(a: Pt, b: Pt) -> Pt:
    return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)


def angulo(a: Pt, b: Pt) -> float:
    """Ângulo (graus, 0 a 360) da direção a → b."""
    return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 360.0


def polar(origem: Pt, d: float, ang_graus: float) -> Pt:
    r = math.radians(ang_graus)
    return (origem[0] + d * math.cos(r), origem[1] + d * math.sin(r))


def girar(p: Pt, c: Pt, ang_graus: float) -> Pt:
    r = math.radians(ang_graus)
    cs, sn = math.cos(r), math.sin(r)
    x, y = p[0] - c[0], p[1] - c[1]
    return (c[0] + x * cs - y * sn, c[1] + x * sn + y * cs)


def escalar(p: Pt, c: Pt, f: float) -> Pt:
    return (c[0] + (p[0] - c[0]) * f, c[1] + (p[1] - c[1]) * f)


def espelhar(p: Pt, a: Pt, b: Pt) -> Pt:
    """Reflexão do ponto p na reta que passa por a e b."""
    d = sub(b, a)
    n2 = dot(d, d)
    if n2 < EPS:
        raise ValueError("Os dois pontos do eixo de simetria coincidem.")
    t = dot(sub(p, a), d) / n2
    foot = soma(a, mul(d, t))
    return (2 * foot[0] - p[0], 2 * foot[1] - p[1])


def parametro_no_segmento(p: Pt, a: Pt, b: Pt) -> float:
    d = sub(b, a)
    n2 = dot(d, d)
    return 0.0 if n2 < EPS else dot(sub(p, a), d) / n2


def ponto_mais_proximo_no_segmento(p: Pt, a: Pt, b: Pt) -> Pt:
    t = max(0.0, min(1.0, parametro_no_segmento(p, a, b)))
    return soma(a, mul(sub(b, a), t))


def dist_ponto_segmento(p: Pt, a: Pt, b: Pt) -> float:
    return dist(p, ponto_mais_proximo_no_segmento(p, a, b))


def pe_da_perpendicular(p: Pt, a: Pt, b: Pt) -> Pt:
    """Pé da perpendicular de p à reta ab (pode cair fora do segmento)."""
    return soma(a, mul(sub(b, a), parametro_no_segmento(p, a, b)))


def inter_retas(a: Pt, b: Pt, c: Pt, d: Pt):
    """Interseção das RETAS ab e cd: (ponto, t, u) com ponto = a + t(b − a) = c + u(d − c); None se paralelas."""
    r, s = sub(b, a), sub(d, c)
    den = cruz(r, s)
    if abs(den) < EPS:
        return None
    t = cruz(sub(c, a), s) / den
    u = cruz(sub(c, a), r) / den
    return (soma(a, mul(r, t)), t, u)


def inter_segmentos(a: Pt, b: Pt, c: Pt, d: Pt):
    """Interseção dos SEGMENTOS ab e cd, ou None."""
    r = inter_retas(a, b, c, d)
    if r is None:
        return None
    p, t, u = r
    return p if -1e-9 <= t <= 1 + 1e-9 and -1e-9 <= u <= 1 + 1e-9 else None


def inter_reta_circulo(a: Pt, b: Pt, c: Pt, raio: float) -> list:
    """Parâmetros t (ponto = a + t(b − a)) da interseção da reta ab com o círculo (c, raio)."""
    d = sub(b, a)
    f = sub(a, c)
    A, B, C = dot(d, d), 2 * dot(f, d), dot(f, f) - raio * raio
    if A < EPS:
        return []
    disc = B * B - 4 * A * C
    if disc < -1e-12:
        return []
    disc = math.sqrt(max(disc, 0.0))
    ts = [(-B - disc) / (2 * A), (-B + disc) / (2 * A)]
    return ts if disc > 1e-9 else ts[:1]


def no_arco(ang: float, a0: float, a1: float) -> bool:
    """O ângulo (graus) está no arco anti-horário de a0 a a1?"""
    ang, a0, a1 = ang % 360, a0 % 360, a1 % 360
    return a0 <= ang <= a1 if a0 <= a1 else ang >= a0 or ang <= a1


def deslocar_segmento(a: Pt, b: Pt, d: float, lado: int = 1) -> tuple:
    """Segmento paralelo a ab à distância d; lado = +1 à esquerda da direção a → b, −1 à direita."""
    t = sub(b, a)
    n = math.hypot(*t)
    if n < EPS:
        raise ValueError("Segmento de comprimento nulo.")
    nx, ny = -t[1] / n * d * lado, t[0] / n * d * lado
    return (soma(a, (nx, ny)), soma(b, (nx, ny)))


def lado_do_ponto(p: Pt, a: Pt, b: Pt) -> int:
    c = cruz(sub(b, a), sub(p, a))
    return 1 if c >= 0 else -1


def area_poligono(pts: list) -> float:
    return sum(cruz(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))) / 2

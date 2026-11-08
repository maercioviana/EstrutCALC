"""Estados limites de serviço de seção retangular: estádio II, abertura de fissuras (ELS-W) e flecha com seção fissurada.
NBR 6118 itens 17.3.1, 17.3.2 e 17.3.3 — TUDO de memória (o texto da norma não foi acessado): conferir em docs/CONFERENCIA-NORMAS.md."""
import math

ES = 210e9
ETA1 = 2.25                      # barras nervuradas (CA-50)
ALFA_FISS = 1.5                  # seção retangular
DELTA_XI = 1.32                  # ξ(t ≥ 70 meses) − ξ(t0 = 1 mês) = 2,0 − 0,68
WK_LIMITE_MM = {"I": 0.4, "II": 0.3, "III": 0.3, "IV": 0.2}     # concreto armado, combinação frequente
PSI1 = 0.4                       # edifícios residenciais (frequente); ψ2 = 0,3 (quase permanente)
ITEM = "NBR 6118:2023 17.3 (de memória; conferir)"


def estadio2(b: float, d: float, as_: float, ecs: float) -> tuple[float, float]:
    """Linha neutra x e inércia I_II da seção fissurada (só armadura tracionada): b·x²/2 = αe·As·(d − x)."""
    if min(b, d, as_, ecs) <= 0:
        raise ValueError("Parâmetros inválidos para o estádio II.")
    ae = ES / ecs
    a, bb, c = b / 2, ae * as_, -ae * as_ * d
    x = (-bb + math.sqrt(bb * bb - 4 * a * c)) / (2 * a)
    return x, b * x**3 / 3 + ae * as_ * (d - x) ** 2


def tensao_aco(m: float, d: float, x: float, i2: float, ecs: float) -> float:
    return (ES / ecs) * abs(m) * (d - x) / i2


def rho_ri(as_barra: float, largura_barra: float, c: float, phi: float, h: float, x: float) -> float:
    """ρri = Asi/Acri; Acri = faixa de largura mín(largura da barra; 15φ) × altura mín(c + φ/2 + 7,5φ; h − x) (em m)."""
    acri = min(largura_barra, 15 * phi) * min(c + phi / 2 + 7.5 * phi, h - x)
    return as_barra / acri


def abertura_fissura(sigma_s: float, phi: float, rho: float, fctm: float, eta1: float = ETA1) -> dict:
    """wk = mín(w1; w2): w1 = (φ/12,5η1)(σs/Es)(3σs/fctm), w2 = (φ/12,5η1)(σs/Es)(4/ρri + 45). φ em m; resultado em m."""
    f = phi / (12.5 * eta1) * sigma_s / ES
    w1 = f * 3 * sigma_s / fctm
    w2 = f * (4 / rho + 45)
    return dict(wk=min(w1, w2), w1=w1, w2=w2)


def momento_fissuracao(b: float, h: float, fctm: float) -> tuple[float, float]:
    """(Mr, Ic): Mr = α·fct·Ic/yt, α = 1,5, yt = h/2."""
    ic = b * h**3 / 12
    return ALFA_FISS * fctm * ic / (h / 2), ic


def rigidez_equivalente(ma: float, mr: float, ic: float, i2: float) -> float:
    """Branson: Ieq = (Mr/Ma)³·Ic + [1 − (Mr/Ma)³]·I_II ≤ Ic."""
    ma = abs(ma)
    if ma <= mr:
        return ic
    r3 = (mr / ma) ** 3
    return min(r3 * ic + (1 - r3) * i2, ic)


def flecha_fissurada(flecha_elastica_bruta: float, ic: float, ieq: float, rho_comp: float = 0.0) -> dict:
    """δ = δ_Ic·(Ic/Ieq)·(1 + αf), αf = Δξ/(1 + 50ρ'). A razão Ic/Ieq presume Ieq constante no vão (conservador)."""
    af = DELTA_XI / (1 + 50 * rho_comp)
    imediata = flecha_elastica_bruta * ic / ieq
    return dict(imediata=imediata, alfa_f=af, total=imediata * (1 + af))

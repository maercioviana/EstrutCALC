"""Modelo do edifício: pavimento tipo (pilares, vigas, lajes), gerador de grade, validação e conversão para caixas. SI: m, kN/m², kN/m."""
import math
from dataclasses import asdict, dataclass, field

from estrutcalc.core.caixas import Caixa

TOL_ALINHAMENTO = 0.02
PILAR_ALTURA_ABAIXO = 0.05          # topo do pilar a 5 cm abaixo do topo das vigas (contato da descida de cargas)
ESPESSURA_ALVENARIA = 0.14


@dataclass
class PilarP:
    nome: str
    x: float
    y: float
    bx: float = 0.25                # dimensão em x (m)
    by: float = 0.40                # dimensão em y (m)
    divisa: str = ""                # "", "x0", "x1", "y0", "y1": lado do lote em que o pilar está encostado
    ang: float = 0.0                # giro em planta (graus, anti-horário, 0 a 180); múltiplo de 90° vira troca de bx e by


@dataclass
class VigaP:
    nome: str
    p1: str
    p2: str
    b: float = 0.20
    h: float = 0.50
    alvenaria: bool = False         # alvenaria apoiada sobre a viga


@dataclass
class LajeP:
    nome: str
    x0: float
    y0: float
    x1: float
    y1: float
    h: float = 0.12


@dataclass
class Edificio:
    nome: str = "Edifício 1"
    pilares: list = field(default_factory=list)
    vigas: list = field(default_factory=list)
    lajes: list = field(default_factory=list)
    n_pavimentos: int = 4
    pe_direito: float = 3.0
    cobertura: bool = True          # o último pavimento é cobertura
    g_adicional: float = 1.5        # kN/m²
    q: float = 2.0
    g_cobertura: float = 1.5
    q_cobertura: float = 0.5
    g_alvenaria_kNm: float = 0.0    # informativo; a alvenaria usa γ·e·altura (ver ESPESSURA_ALVENARIA)
    gamma_alvenaria: float = 14.0   # kN/m³
    sigma_adm_MPa: float = 0.25
    usar_estacas: bool = False
    carga_adm_estaca: float = 600.0  # kN
    diam_estaca: float = 0.30
    tipo_estaca: str = "hélice contínua"
    fck_MPa: float = 25.0
    classe: str = "II"


# ---------------------------------------------------------------- serialização
def para_dict(ed: Edificio) -> dict:
    return asdict(ed)


def de_dict(d: dict) -> Edificio:
    d = dict(d)
    pil = [PilarP(**p) for p in d.pop("pilares", [])]
    vig = [VigaP(**v) for v in d.pop("vigas", [])]
    laj = [LajeP(**l_) for l_ in d.pop("lajes", [])]
    campos = {k: v for k, v in d.items() if k in Edificio.__dataclass_fields__}
    return Edificio(pilares=pil, vigas=vig, lajes=laj, **campos)


# ---------------------------------------------------------------- consultas
def cantos_retangulo(x: float, y: float, bx: float, by: float, ang: float = 0.0) -> list:
    """Os 4 cantos (anti-horário) de um retângulo de centro (x, y) girado `ang` graus."""
    c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    return [(x + u * c - v * s, y + u * s + v * c) for u, v in ((-bx / 2, -by / 2), (bx / 2, -by / 2), (bx / 2, by / 2), (-bx / 2, by / 2))]


def cantos_pilar(p: PilarP) -> list:
    return cantos_retangulo(p.x, p.y, p.bx, p.by, p.ang)


def limites_pilar(p: PilarP) -> tuple:
    """(x0, y0, x1, y1) do retângulo horizontal que envolve o pilar."""
    xs, ys = zip(*cantos_pilar(p))
    return min(xs), min(ys), max(xs), max(ys)


def distancia_pilar(p: PilarP, x: float, y: float) -> float:
    """Distância do ponto à seção do pilar (maior das duas direções da seção); 0 dentro dele."""
    c, s = math.cos(math.radians(p.ang)), math.sin(math.radians(p.ang))
    dx, dy = x - p.x, y - p.y
    return max(abs(dx * c + dy * s) - p.bx / 2, abs(dy * c - dx * s) - p.by / 2, 0.0)


def definir_giro(p: PilarP, graus: float) -> None:
    """Giro absoluto da seção. 90° é troca de bx e by, como sempre foi no programa."""
    p.ang = round(graus % 180, 4) % 180
    if p.ang == 90:
        p.bx, p.by, p.ang = p.by, p.bx, 0.0


def pilar_por_nome(ed: Edificio, nome: str) -> PilarP:
    for p in ed.pilares:
        if p.nome == nome:
            return p
    raise ValueError(f"Pilar '{nome}' não existe.")


def extremos_viga(ed: Edificio, v: VigaP):
    a, b = pilar_por_nome(ed, v.p1), pilar_por_nome(ed, v.p2)
    return a, b


def eixo_viga(ed: Edificio, v: VigaP) -> str:
    a, b = extremos_viga(ed, v)
    if abs(a.y - b.y) <= TOL_ALINHAMENTO and abs(a.x - b.x) > TOL_ALINHAMENTO:
        return "x"
    if abs(a.x - b.x) <= TOL_ALINHAMENTO and abs(a.y - b.y) > TOL_ALINHAMENTO:
        return "y"
    raise ValueError(f"A viga {v.nome} não é paralela a x nem a y (ou tem comprimento nulo).")


def validar(ed: Edificio) -> None:
    """Levanta ValueError com mensagem clara se o modelo for inconsistente."""
    if ed.n_pavimentos < 1 or ed.pe_direito <= 0:
        raise ValueError("Informe ao menos um pavimento e um pé-direito maior que zero.")
    if not ed.pilares:
        raise ValueError("O pavimento não tem pilares: gere a grade ou desenhe os pilares.")
    nomes = [p.nome for p in ed.pilares] + [v.nome for v in ed.vigas] + [l_.nome for l_ in ed.lajes]
    if len(nomes) != len(set(nomes)):
        raise ValueError("Há nomes repetidos entre pilares, vigas e lajes.")
    for p in ed.pilares:
        if min(p.bx, p.by) <= 0:
            raise ValueError(f"O pilar {p.nome} tem seção inválida.")
    for v in ed.vigas:
        if min(v.b, v.h) <= 0:
            raise ValueError(f"A viga {v.nome} tem seção inválida.")
        eixo_viga(ed, v)
        if v.h >= ed.pe_direito - PILAR_ALTURA_ABAIXO - 0.3:
            raise ValueError(f"A viga {v.nome} é alta demais para o pé-direito.")
    for l_ in ed.lajes:
        if not (l_.x1 > l_.x0 and l_.y1 > l_.y0 and l_.h > 0):
            raise ValueError(f"A laje {l_.nome} tem geometria inválida.")
    if not ed.lajes and not ed.vigas:
        raise ValueError("O pavimento não tem lajes nem vigas para transmitir cargas.")


# ---------------------------------------------------------------- gerador de grade
def gerar_grade(vaos_x: list, vaos_y: list, bx: float = 0.25, by: float = 0.40, b_viga: float = 0.20, h_viga: float = 0.50,
                h_laje: float = 0.12, alvenaria_perimetro: bool = False, **resto) -> Edificio:
    """Pilares nos nós da grade, vigas entre nós vizinhos, uma laje por painel. Nomes P1.., V1.., L1.. em ordem de linha (y) e coluna (x)."""
    if not vaos_x or not vaos_y or any(v <= 0 for v in list(vaos_x) + list(vaos_y)):
        raise ValueError("Informe ao menos um vão em x e um em y, todos maiores que zero.")
    xs, ys = [0.0], [0.0]
    for v in vaos_x:
        xs.append(round(xs[-1] + v, 9))
    for v in vaos_y:
        ys.append(round(ys[-1] + v, 9))
    nx, ny = len(xs), len(ys)
    pilares = [PilarP(f"P{j * nx + i + 1}", xs[i], ys[j], bx, by) for j in range(ny) for i in range(nx)]
    nome = lambda i, j: f"P{j * nx + i + 1}"          # noqa: E731
    vigas, k = [], 0
    for j in range(ny):
        for i in range(nx - 1):
            k += 1
            perim = j in (0, ny - 1)
            vigas.append(VigaP(f"V{k}", nome(i, j), nome(i + 1, j), b_viga, h_viga, alvenaria_perimetro and perim))
    for i in range(nx):
        for j in range(ny - 1):
            k += 1
            perim = i in (0, nx - 1)
            vigas.append(VigaP(f"V{k}", nome(i, j), nome(i, j + 1), b_viga, h_viga, alvenaria_perimetro and perim))
    lajes, k = [], 0
    for j in range(ny - 1):
        for i in range(nx - 1):
            k += 1
            lajes.append(LajeP(f"L{k}", xs[i], ys[j], xs[i + 1], ys[j + 1], h_laje))
    campos = {c: v for c, v in resto.items() if c in Edificio.__dataclass_fields__}
    return Edificio(pilares=pilares, vigas=vigas, lajes=lajes, **campos)


# ---------------------------------------------------------------- edição (usada pelo desenho com o mouse)
def _proximo_nome(prefixo: str, existentes: list) -> str:
    n = 1
    nomes = {e.nome for e in existentes}
    while f"{prefixo}{n}" in nomes:
        n += 1
    return f"{prefixo}{n}"


def adicionar_pilar(ed: Edificio, x: float, y: float, bx: float = 0.25, by: float = 0.40) -> PilarP:
    for p in ed.pilares:
        if abs(p.x - x) < 0.05 and abs(p.y - y) < 0.05:
            raise ValueError(f"Já existe o pilar {p.nome} nesta posição.")
    p = PilarP(_proximo_nome("P", ed.pilares), round(x, 4), round(y, 4), bx, by)
    ed.pilares.append(p)
    return p


def adicionar_viga(ed: Edificio, p1: str, p2: str, b: float = 0.20, h: float = 0.50) -> VigaP:
    if p1 == p2:
        raise ValueError("Escolha dois pilares diferentes.")
    for v in ed.vigas:
        if {v.p1, v.p2} == {p1, p2}:
            raise ValueError(f"Já existe a viga {v.nome} entre estes pilares.")
    v = VigaP(_proximo_nome("V", ed.vigas), p1, p2, b, h)
    eixo_viga(ed, v)                                           # ValueError se não alinhada
    ed.vigas.append(v)
    return v


def adicionar_laje(ed: Edificio, x0: float, y0: float, x1: float, y1: float, h: float = 0.12) -> LajeP:
    x0, x1, y0, y1 = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
    if x1 - x0 < 0.5 or y1 - y0 < 0.5:
        raise ValueError("A laje precisa ter ao menos 0,5 m em cada direção.")
    l_ = LajeP(_proximo_nome("L", ed.lajes), round(x0, 4), round(y0, 4), round(x1, 4), round(y1, 4), h)
    ed.lajes.append(l_)
    return l_


def remover(ed: Edificio, nome: str) -> str:
    """Remove um pilar (e as vigas ligadas a ele), uma viga ou uma laje; devolve o tipo removido."""
    for lista, tipo in ((ed.vigas, "viga"), (ed.lajes, "laje")):
        for e in lista:
            if e.nome == nome:
                lista.remove(e)
                return tipo
    for p in ed.pilares:
        if p.nome == nome:
            ed.pilares.remove(p)
            ed.vigas[:] = [v for v in ed.vigas if nome not in (v.p1, v.p2)]
            return "pilar"
    raise ValueError(f"'{nome}' não existe.")


def elemento_mais_proximo(ed: Edificio, x: float, y: float, tol: float = 0.4):
    """(tipo, nome) do elemento mais próximo do ponto (pilares e vigas primeiro, depois lajes) ou None."""
    melhor, d_melhor = None, tol
    for p in ed.pilares:
        d = distancia_pilar(p, x, y)
        if d < d_melhor:
            melhor, d_melhor = ("pilar", p.nome), d
    if melhor:
        return melhor
    for v in ed.vigas:
        try:
            a, b = extremos_viga(ed, v)
            eixo = eixo_viga(ed, v)
        except ValueError:
            continue
        if eixo == "x":
            fora = max(min(a.x, b.x) - x, x - max(a.x, b.x), 0.0)
            d = (abs(a.y - y) ** 2 + fora**2) ** 0.5
        else:
            fora = max(min(a.y, b.y) - y, y - max(a.y, b.y), 0.0)
            d = (abs(a.x - x) ** 2 + fora**2) ** 0.5
        if d < d_melhor:
            melhor, d_melhor = ("viga", v.nome), d
    if melhor:
        return melhor
    for l_ in ed.lajes:
        if l_.x0 <= x <= l_.x1 and l_.y0 <= y <= l_.y1:
            return ("laje", l_.nome)
    return None


# ---------------------------------------------------------------- caixas de um pavimento (para a descida de cargas)
def caixas_pavimento(ed: Edificio) -> list:
    """Caixas de UM pavimento em coordenadas locais (piso de baixo em z = 0, topo das vigas e lajes em z = pe_direito)."""
    validar(ed)
    pe = ed.pe_direito
    caixas = []
    for p in ed.pilares:
        # caixa sem o giro: conserva a área (peso próprio); as vigas chegam ao centro do pilar, então o apoio não muda
        bx, by = (p.by, p.bx) if 45 < p.ang < 135 else (p.bx, p.by)
        caixas.append(Caixa(p.nome, "pilar", (p.x - bx / 2, p.y - by / 2, 0.0), (p.x + bx / 2, p.y + by / 2, pe - PILAR_ALTURA_ABAIXO)))
    for v in ed.vigas:
        a, b = extremos_viga(ed, v)
        if eixo_viga(ed, v) == "x":
            x0, x1 = min(a.x, b.x), max(a.x, b.x)
            caixas.append(Caixa(v.nome, "viga", (x0, a.y - v.b / 2, pe - v.h), (x1, a.y + v.b / 2, pe)))
            if v.alvenaria:
                caixas.append(Caixa(f"{v.nome}-alv", "parede", (x0, a.y - ESPESSURA_ALVENARIA / 2, pe),
                                    (x1, a.y + ESPESSURA_ALVENARIA / 2, pe + max(pe - v.h, 0.1))))
        else:
            y0, y1 = min(a.y, b.y), max(a.y, b.y)
            caixas.append(Caixa(v.nome, "viga", (a.x - v.b / 2, y0, pe - v.h), (a.x + v.b / 2, y1, pe)))
            if v.alvenaria:
                caixas.append(Caixa(f"{v.nome}-alv", "parede", (a.x - ESPESSURA_ALVENARIA / 2, y0, pe),
                                    (a.x + ESPESSURA_ALVENARIA / 2, y1, pe + max(pe - v.h, 0.1))))
    for l_ in ed.lajes:
        caixas.append(Caixa(l_.nome, "laje", (l_.x0, l_.y0, pe - l_.h), (l_.x1, l_.y1, pe)))
    return caixas

"""Pórtico plano regular (n vãos × n pavimentos) de concreto armado: parâmetros e geração do modelo de análise."""
from dataclasses import dataclass, field

from estrutcalc.analysis.portico2d import ApoioNo, Barra, CargaBarra, CargaNo, No, Portico2D
from estrutcalc.materials.concreto import Concreto

PESO_ESPECIFICO = 25e3  # N/m³


@dataclass
class Portico:
    nome: str = "Pórtico 1"
    vaos: list = field(default_factory=lambda: [5.0, 4.0])   # m
    n_pavimentos: int = 3
    pe_direito: float = 3.0                                  # m
    b_viga: float = 0.20
    h_viga: float = 0.50
    b_pilar: float = 0.25                                    # fora do plano do pórtico
    h_pilar: float = 0.40                                    # no plano do pórtico
    g_viga: float = 12e3                                     # N/m, permanente em cada viga (sem peso próprio)
    q_viga: float = 5e3                                      # N/m, variável em cada viga
    vento: float = 8e3                                       # N por pavimento, no pilar da esquerda, para a direita
    base: str = "engastada"                                  # "engastada" ou "articulada"
    fck_MPa: float = 25.0
    classe: str = "II"
    peso_proprio: bool = True


@dataclass
class ModeloPortico:
    casos: dict   # "g", "q", "w" -> Portico2D (mesmos nós, barras e apoios; cargas diferentes)
    tipos: list   # "pilar" | "viga" por barra
    nomes: list
    secoes: list  # (b, h) por barra, em m


def validar(p: Portico) -> None:
    if not p.vaos or any(v <= 0 for v in p.vaos):
        raise ValueError("Informe ao menos um vão e todos devem ser maiores que zero.")
    if p.n_pavimentos < 1:
        raise ValueError("O pórtico precisa de ao menos um pavimento.")
    if min(p.pe_direito, p.b_viga, p.h_viga, p.b_pilar, p.h_pilar) <= 0:
        raise ValueError("Pé-direito e dimensões das seções devem ser maiores que zero.")
    if p.base not in ("engastada", "articulada"):
        raise ValueError('A base deve ser "engastada" ou "articulada".')


def montar_modelo(p: Portico) -> ModeloPortico:
    validar(p)
    ecs = Concreto(p.fck_MPa).ecs
    nv, npav = len(p.vaos), p.n_pavimentos
    xs = [0.0]
    for v in p.vaos:
        xs.append(xs[-1] + v)
    nos = [No(x, f * p.pe_direito) for f in range(npav + 1) for x in xs]
    idx = lambda f, k: f * (nv + 1) + k  # noqa: E731
    barras, tipos, nomes, secoes, pp = [], [], [], [], []
    for f in range(npav):
        for k in range(nv + 1):
            barras.append(Barra(idx(f, k), idx(f + 1, k), ecs * p.b_pilar * p.h_pilar,
                                ecs * p.b_pilar * p.h_pilar**3 / 12))
            tipos.append("pilar")
            nomes.append(f"P{k + 1}-{f + 1}")
            secoes.append((p.b_pilar, p.h_pilar))
            pp.append(PESO_ESPECIFICO * p.b_pilar * p.h_pilar)
    for f in range(1, npav + 1):
        for k in range(nv):
            barras.append(Barra(idx(f, k), idx(f, k + 1), ecs * p.b_viga * p.h_viga, ecs * p.b_viga * p.h_viga**3 / 12))
            tipos.append("viga")
            nomes.append(f"V{f}-{k + 1}")
            secoes.append((p.b_viga, p.h_viga))
            pp.append(PESO_ESPECIFICO * p.b_viga * p.h_viga)
    apoios = [ApoioNo(idx(0, k), True, True, p.base == "engastada") for k in range(nv + 1)]
    cg, cq = [], []
    for ib, t in enumerate(tipos):
        peso = pp[ib] if p.peso_proprio else 0.0
        extra_g = p.g_viga if t == "viga" else 0.0
        if peso + extra_g:
            cg.append(CargaBarra(ib, qv=peso + extra_g))
        if t == "viga" and p.q_viga:
            cq.append(CargaBarra(ib, qv=p.q_viga))
    cw = [CargaNo(idx(f, 0), fx=p.vento) for f in range(1, npav + 1)] if p.vento else []
    casos = {"g": Portico2D(nos, barras, apoios, [], cg), "q": Portico2D(nos, barras, apoios, [], cq),
             "w": Portico2D(nos, barras, apoios, cw, [])}
    return ModeloPortico(casos, tipos, nomes, secoes)

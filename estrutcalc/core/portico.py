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
    # variação por pavimento (1º ao último); lista vazia = valor uniforme dos campos acima
    pes_direitos: list = field(default_factory=list)          # m
    h_vigas: list = field(default_factory=list)               # m
    h_pilares: list = field(default_factory=list)             # m (no plano)
    g_vigas: list = field(default_factory=list)               # N/m
    q_vigas: list = field(default_factory=list)               # N/m
    ventos: list = field(default_factory=list)                # N por pavimento


def _por_pavimento(p: "Portico", valores: list, padrao: float, nome: str) -> list:
    if not valores:
        return [padrao] * p.n_pavimentos
    if len(valores) != p.n_pavimentos:
        raise ValueError(f"{nome}: informe {p.n_pavimentos} valores (um por pavimento) ou deixe em branco.")
    return [float(v) for v in valores]


def alturas_pavimentos(p: "Portico") -> list:
    return _por_pavimento(p, p.pes_direitos, p.pe_direito, "Pés-direitos")


def cotas_pavimentos(p: "Portico") -> list:
    """Cota (m) do piso de cada pavimento, de 0 (base) ao topo: n_pavimentos + 1 valores."""
    c = [0.0]
    for h in alturas_pavimentos(p):
        c.append(c[-1] + h)
    return c


def ventos_pavimentos(p: "Portico") -> list:
    return _por_pavimento(p, p.ventos, p.vento, "Ventos")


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
    if min(p.pe_direito, p.b_viga, p.h_viga, p.b_pilar, p.h_pilar) <= 0 or any(
            x <= 0 for lst in (p.pes_direitos, p.h_vigas, p.h_pilares) for x in lst):
        raise ValueError("Pé-direito e dimensões das seções devem ser maiores que zero.")
    for lst, nome in ((p.pes_direitos, "Pés-direitos"), (p.h_vigas, "Alturas das vigas"), (p.h_pilares, "Alturas dos pilares"),
                      (p.g_vigas, "Cargas g"), (p.q_vigas, "Cargas q"), (p.ventos, "Ventos")):
        _por_pavimento(p, lst, 0.0, nome)
    if p.base not in ("engastada", "articulada"):
        raise ValueError('A base deve ser "engastada" ou "articulada".')


def montar_modelo(p: Portico) -> ModeloPortico:
    validar(p)
    ecs = Concreto(p.fck_MPa).ecs
    nv, npav = len(p.vaos), p.n_pavimentos
    xs = [0.0]
    for v in p.vaos:
        xs.append(xs[-1] + v)
    cotas = cotas_pavimentos(p)
    hvs = _por_pavimento(p, p.h_vigas, p.h_viga, "Alturas das vigas")
    hps = _por_pavimento(p, p.h_pilares, p.h_pilar, "Alturas dos pilares")
    gvs = _por_pavimento(p, p.g_vigas, p.g_viga, "Cargas g")
    qvs = _por_pavimento(p, p.q_vigas, p.q_viga, "Cargas q")
    vts = ventos_pavimentos(p)
    nos = [No(x, cotas[f]) for f in range(npav + 1) for x in xs]
    idx = lambda f, k: f * (nv + 1) + k  # noqa: E731
    barras, tipos, nomes, secoes, pp, andar = [], [], [], [], [], []
    for f in range(npav):
        for k in range(nv + 1):
            hp = hps[f]
            barras.append(Barra(idx(f, k), idx(f + 1, k), ecs * p.b_pilar * hp, ecs * p.b_pilar * hp**3 / 12))
            tipos.append("pilar")
            andar.append(f + 1)
            nomes.append(f"P{k + 1}-{f + 1}")
            secoes.append((p.b_pilar, hp))
            pp.append(PESO_ESPECIFICO * p.b_pilar * hp)
    for f in range(1, npav + 1):
        for k in range(nv):
            hv = hvs[f - 1]
            barras.append(Barra(idx(f, k), idx(f, k + 1), ecs * p.b_viga * hv, ecs * p.b_viga * hv**3 / 12))
            tipos.append("viga")
            andar.append(f)
            nomes.append(f"V{f}-{k + 1}")
            secoes.append((p.b_viga, hv))
            pp.append(PESO_ESPECIFICO * p.b_viga * hv)
    apoios = [ApoioNo(idx(0, k), True, True, p.base == "engastada") for k in range(nv + 1)]
    cg, cq = [], []
    for ib, t in enumerate(tipos):
        peso = pp[ib] if p.peso_proprio else 0.0
        extra_g = gvs[andar[ib] - 1] if t == "viga" else 0.0
        if peso + extra_g:
            cg.append(CargaBarra(ib, qv=peso + extra_g))
        if t == "viga" and qvs[andar[ib] - 1]:
            cq.append(CargaBarra(ib, qv=qvs[andar[ib] - 1]))
    cw = [CargaNo(idx(f, 0), fx=vts[f - 1]) for f in range(1, npav + 1) if vts[f - 1]] if any(vts) else []
    casos = {"g": Portico2D(nos, barras, apoios, [], cg), "q": Portico2D(nos, barras, apoios, [], cq),
             "w": Portico2D(nos, barras, apoios, cw, [])}
    return ModeloPortico(casos, tipos, nomes, secoes)

"""Descida de cargas de lajes, vigas e pilares a partir de caixas envolventes (aproximada; ver o plano da fase).

Lajes: repartição nas bordas pelas áreas de influência a 45° (triângulos nas bordas menores, trapézios nas maiores);
vigas: análise 1D (solver existente) com apoios nos pilares e, para vigas secundárias, nas vigas principais que
as cruzam; pilares: cadeia vertical. Unidades: m, kN, kN/m, kN/m². g = permanente, q = variável.
"""
from dataclasses import dataclass, field

from estrutcalc.analysis.solver1d import resolver
from estrutcalc.core.caixas import Caixa
from estrutcalc.core.viga import Apoio, CargaDistribuida, CargaPontual, Viga


@dataclass
class ParametrosCargas:
    gamma_concreto: float = 25.0      # kN/m³
    gamma_alvenaria: float = 14.0     # kN/m³ (blocos de concreto vazados; conferir)
    g_adicional: float = 1.5          # kN/m² (revestimento, contrapiso)
    q: float = 2.0                    # kN/m² (sobrecarga)
    tol: float = 0.10                 # m, tolerância de contato
    salto_max: float = 1.0            # m, vão vertical máximo entre pilares empilhados (altura de vigas e lajes)


@dataclass
class CargaLaje:
    nome: str
    area: float
    lx: float
    ly: float
    espessura: float
    g_area: float
    q_area: float


@dataclass
class CargaViga:
    nome: str
    eixo: str
    comprimento: float
    secao: tuple
    apoios: list = field(default_factory=list)    # [(nome do suporte, posição u em m)]
    g_total: float = 0.0
    q_total: float = 0.0
    reacoes: dict = field(default_factory=dict)   # nome do suporte -> (Rg, Rq) em kN

    @property
    def g_linear(self) -> float:
        return self.g_total / self.comprimento

    @property
    def q_linear(self) -> float:
        return self.q_total / self.comprimento


@dataclass
class CargaPilar:
    nome: str
    secao: tuple
    altura: float
    z_base: float
    ng: float = 0.0   # kN, permanente na base do trecho (inclui o que vem de cima)
    nq: float = 0.0


@dataclass
class ResultadoCargas:
    lajes: list
    vigas: list
    pilares: list
    avisos: list
    total_aplicado_g: float
    total_aplicado_q: float
    total_descido_g: float
    total_descido_q: float


def _info(b: Caixa):
    """(u0, u1, coordenada transversal do eixo, (t0, t1)) da viga na direção do seu eixo."""
    if b.eixo == "x":
        return b.min[0], b.max[0], (b.min[1] + b.max[1]) / 2, (b.min[1], b.max[1])
    return b.min[1], b.max[1], (b.min[0] + b.max[0]) / 2, (b.min[0], b.max[0])


def _faixa(c: Caixa, eixo: str):
    """(u0, u1, t0, t1) de uma caixa para um eixo de viga."""
    return (c.min[0], c.max[0], c.min[1], c.max[1]) if eixo == "x" else (c.min[1], c.max[1], c.min[0], c.max[0])


def descer_cargas(caixas: list, p: ParametrosCargas | None = None) -> ResultadoCargas:
    p = p or ParametrosCargas()
    cols = [c for c in caixas if c.categoria == "pilar"]
    vigas = [c for c in caixas if c.categoria == "viga"]
    lajes = [c for c in caixas if c.categoria == "laje"]
    paredes = [c for c in caixas if c.categoria == "parede"]
    avisos: list[str] = []
    tol = p.tol
    seg_g = {v.nome: [] for v in vigas}      # (a, b, kN/m) permanentes por trecho
    seg_q = {v.nome: [] for v in vigas}
    pont = {v.nome: [] for v in vigas}       # (u, Rg, Rq) cargas pontuais vindas de vigas secundárias
    sobrecarga_laje = {s.nome: 0.0 for s in lajes}   # kN por área da laje (paredes sobre ela)
    aplicado_g = aplicado_q = 0.0

    # ---- paredes
    for w in paredes:
        eixo = "x" if w.dx >= w.dy else "y"
        a0, a1, t0, t1 = _faixa(w, eixo)
        espessura = t1 - t0
        w_lin = p.gamma_alvenaria * espessura * w.dz
        aplicado_g += w_lin * (a1 - a0)
        centro_t = (t0 + t1) / 2
        apoiada = False
        for v in vigas:
            if v.eixo != eixo or abs(v.max[2] - w.min[2]) > tol:
                continue
            u0, u1, _, (b0, b1) = _info(v)
            ov0, ov1 = max(a0, u0), min(a1, u1)
            if b0 - tol <= centro_t <= b1 + tol and ov1 - ov0 > 1e-6:
                seg_g[v.nome].append((ov0, ov1, w_lin))
                apoiada = True
        if apoiada:
            continue
        for s in lajes:
            if abs(s.max[2] - w.min[2]) > tol:
                continue
            sa0, sa1, st0, st1 = _faixa(s, eixo)
            ov = min(a1, sa1) - max(a0, sa0)
            if st0 - tol <= centro_t <= st1 + tol and ov > 1e-6:
                sobrecarga_laje[s.nome] += w_lin * ov
                apoiada = True
        if not apoiada:
            avisos.append(f"Parede {w.nome} sem apoio identificado (nem viga nem laje sob ela): não considerada.")

    # ---- lajes
    out_lajes = []
    for s in lajes:
        area = s.dx * s.dy
        base_g = p.gamma_concreto * s.dz + p.g_adicional
        aplicado_g += base_g * area
        aplicado_q += p.q * area
        g_area = base_g + sobrecarga_laje[s.nome] / area
        out_lajes.append(CargaLaje(s.nome, area, s.dx, s.dy, s.dz, g_area, p.q))
        curto = min(s.dx, s.dy)
        a_curta, a_longa = curto**2 / 4, area / 2 - curto**2 / 4
        borda_curta_e_x = s.dx <= s.dy     # lx menor: bordas de comprimento lx (eixo x) são as curtas
        bordas = (("sul", "x", s.min[1], s.dx, a_curta if borda_curta_e_x else a_longa),
                  ("norte", "x", s.max[1], s.dx, a_curta if borda_curta_e_x else a_longa),
                  ("oeste", "y", s.min[0], s.dy, a_longa if borda_curta_e_x else a_curta),
                  ("leste", "y", s.max[0], s.dy, a_longa if borda_curta_e_x else a_curta))
        for nome_borda, eixo, coord, comp, area_borda in bordas:
            a0, a1 = (s.min[0], s.max[0]) if eixo == "x" else (s.min[1], s.max[1])
            wg, wq = g_area * area_borda / comp, p.q * area_borda / comp
            coberto = 0.0
            for v in vigas:
                if v.eixo != eixo or not s.min[2] - tol <= v.max[2] <= s.max[2] + tol:
                    continue
                u0, u1, _, (b0, b1) = _info(v)
                ov0, ov1 = max(a0, u0), min(a1, u1)
                if b0 - tol <= coord <= b1 + tol and ov1 - ov0 > 1e-6:
                    seg_g[v.nome].append((ov0, ov1, wg))
                    seg_q[v.nome].append((ov0, ov1, wq))
                    coberto += ov1 - ov0
            if coberto < comp - tol:
                avisos.append(f"Laje {s.nome}: borda {nome_borda} sem apoio em {100 * (1 - coberto / comp):.0f}% do "
                              "comprimento (carga dessa parte não é transmitida).")

    # ---- apoios das vigas
    suportes_col = {}
    for v in vigas:
        u0, u1, t_eixo, _ = _info(v)
        lista = []
        for c in cols:
            if not v.min[2] - tol <= c.max[2] <= v.max[2] + tol:
                continue
            cu0, cu1, ct0, ct1 = _faixa(c, v.eixo)
            if ct0 - tol <= t_eixo <= ct1 + tol and cu1 >= u0 - tol and cu0 <= u1 + tol:
                lista.append((c.nome, min(max((cu0 + cu1) / 2, u0), u1)))
        suportes_col[v.nome] = lista

    def distintos(lista):
        saida = []
        for nome, u in sorted(lista, key=lambda t: t[1]):
            if not saida or abs(u - saida[-1][1]) > tol:
                saida.append((nome, u))
        return saida

    principais = [v for v in vigas if len(distintos(suportes_col[v.nome])) >= 2]
    nomes_principais = {v.nome for v in principais}
    suportes = {v.nome: distintos(suportes_col[v.nome]) for v in principais}
    secundarias = []
    for v in vigas:
        if v.nome in nomes_principais:
            continue
        u0, u1, t_eixo, _ = _info(v)
        lista = list(suportes_col[v.nome])
        for pv in principais:
            if pv.eixo == v.eixo or abs(pv.max[2] - v.max[2]) > tol:
                continue
            pu0, pu1, p_eixo, (pt0, pt1) = _info(pv)
            # a principal (eixo perpendicular) cruza a secundária na coordenada p_eixo (ao longo do eixo de v)
            if u0 - tol <= p_eixo <= u1 + tol and pu0 - tol <= t_eixo <= pu1 + tol:
                lista.append((pv.nome, min(max(p_eixo, u0), u1)))
        lista = distintos(lista)
        if len(lista) >= 2:
            suportes[v.nome] = lista
            secundarias.append(v)
        else:
            avisos.append(f"Viga {v.nome}: apoios insuficientes ({len(lista)}); as cargas dela não são transmitidas.")
    por_nome = {v.nome: v for v in vigas}
    reac_col = {c.nome: [0.0, 0.0] for c in cols}
    out_vigas = []

    def analisar(v: Caixa):
        u0, u1, t_eixo, _ = _info(v)
        L = u1 - u0
        sup = suportes[v.nome]
        pp = p.gamma_concreto * (v.dy if v.eixo == "x" else v.dx) * v.dz
        resultados = {}
        total_g = pp * L + sum((b - a) * w for a, b, w in seg_g[v.nome]) + sum(rg for _, rg, _ in pont[v.nome])
        total_q = sum((b - a) * w for a, b, w in seg_q[v.nome]) + sum(rq for _, _, rq in pont[v.nome])
        for caso in ("g", "q"):
            dist = [CargaDistribuida(0.0, L, pp * 1e3)] if caso == "g" else []
            segs = seg_g[v.nome] if caso == "g" else seg_q[v.nome]
            dist += [CargaDistribuida(a - u0, b - u0, w * 1e3) for a, b, w in segs if b - a > 1e-9]
            pts = [CargaPontual(min(max(u - u0, 0.0), L), (rg if caso == "g" else rq) * 1e3)
                   for u, rg, rq in pont[v.nome] if (rg if caso == "g" else rq) != 0]
            modelo = Viga(L, 1e7, [Apoio(u - u0, "articulado") for _, u in sup], dist, pts)
            resultados[caso] = resolver(modelo).reacoes
        reac = {}
        for nome, u in sup:
            rg, rq = (resultados[c].get(u - u0, 0.0) / 1e3 for c in ("g", "q"))
            reac[nome] = (rg, rq)
        sec = (v.dy if v.eixo == "x" else v.dx, v.dz)
        out_vigas.append(CargaViga(v.nome, v.eixo, L, sec, [(n, u - u0) for n, u in sup], total_g, total_q, reac))
        return reac

    for v in secundarias + principais:
        reac = analisar(v)
        u0, u1, t_eixo, _ = _info(v)
        for nome, (rg, rq) in reac.items():
            if nome in reac_col:
                reac_col[nome][0] += rg
                reac_col[nome][1] += rq
            elif nome in nomes_principais:
                pont[nome].append((t_eixo, rg, rq))
    for v in vigas:
        pp = p.gamma_concreto * (v.dy if v.eixo == "x" else v.dx) * v.dz
        aplicado_g += pp * (_info(v)[1] - _info(v)[0])

    # ---- pilares (cadeia vertical)
    chao = min((c.min[2] for c in caixas), default=0.0)
    totais = {c.nome: [0.0, 0.0] for c in cols}
    acum = {c.nome: [0.0, 0.0] for c in cols}
    descido_g = descido_q = 0.0
    out_pilares = []
    for c in sorted(cols, key=lambda c: -c.min[2]):
        peso = p.gamma_concreto * c.dx * c.dy * c.dz
        aplicado_g += peso
        g = peso + reac_col[c.nome][0] + acum[c.nome][0]
        q = reac_col[c.nome][1] + acum[c.nome][1]
        totais[c.nome] = [g, q]
        cx, cy = c.centro[0], c.centro[1]
        abaixo = [b for b in cols if b is not c and b.max[2] <= c.min[2] + tol and c.min[2] - b.max[2] <= p.salto_max
                  and abs(b.centro[0] - cx) <= max(tol, min(c.dx, c.dy) / 2)
                  and abs(b.centro[1] - cy) <= max(tol, min(c.dx, c.dy) / 2)]
        if abaixo:
            b = max(abaixo, key=lambda b: b.max[2])
            acum[b.nome][0] += g
            acum[b.nome][1] += q
        elif c.min[2] <= chao + p.salto_max:
            descido_g += g
            descido_q += q
        else:
            avisos.append(f"Pilar {c.nome}: não há pilar abaixo dele nem ele chega ao térreo (viga de transição "
                          "não tratada); a carga dele não desce.")
        out_pilares.append(CargaPilar(c.nome, (c.dx, c.dy), c.dz, c.min[2], g, q))
    out_pilares.reverse()
    return ResultadoCargas(out_lajes, out_vigas, out_pilares, avisos, aplicado_g, aplicado_q, descido_g, descido_q)

"""Escada maciça de lance reto (com patamares opcionais), biapoiada, por metro de largura. SI: m, N, N·m."""
import math
from dataclasses import dataclass, field

import numpy as np

from estrutcalc.core import prancha_base as pb
from estrutcalc.core.ferro import ElementoDetalhado, Ferro, editavel
from estrutcalc.design import sapata as s
from estrutcalc.design.check import Check
from estrutcalc.design.flexao import dimensionar_flexao
from estrutcalc.design.fundacoes2 import barras_por_metro, cisalhamento_unidirecional
from estrutcalc.materials.aco import Aco
from estrutcalc.materials.concreto import Concreto

GAMMA_CONCRETO = 25e3
PSI2 = 0.3
BITOLAS_ESCADA = (6.3, 8.0, 10.0, 12.5, 16.0)


@dataclass
class Escada:
    nome: str = "E1"
    lx: float = 3.0             # projeção horizontal do lance inclinado (m)
    pat_i: float = 0.0          # patamar inicial (m)
    pat_f: float = 0.0          # patamar final (m)
    espelho: float = 0.18       # m
    piso: float = 0.28          # m (aproximado: o nº de degraus é arredondado)
    largura: float = 1.2        # m
    h: float = 0.12             # espessura da laje (m)
    g_rev: float = 1000.0       # N/m², revestimento
    q: float = 3000.0           # N/m², variável (escadas de uso comum: confira a NBR 6120)
    fck_MPa: float = 25.0
    fyk_MPa: float = 500.0
    cobrimento: float = 0.025
    gamma_f: float = 1.4


@dataclass
class ResultadoEscada:
    escada: Escada
    n_degraus: int
    piso: float
    alfa: float                   # rad
    l_inclinado: float
    L: float                      # vão total horizontal (m)
    d: float
    md: float
    vd: float
    principal: dict
    distribuicao: dict
    utilizacao: dict = field(default_factory=dict)
    checks_por_grupo: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return all(c.ok is not False for cs in self.checks_por_grupo.values() for c in cs)


def _cargas(sp: Escada, alfa: float):
    g_lance = GAMMA_CONCRETO * (sp.h / math.cos(alfa) + sp.espelho / 2) + sp.g_rev
    g_pat = GAMMA_CONCRETO * sp.h + sp.g_rev
    return g_lance, g_pat


def _esforcos(sp: Escada, g_lance: float, g_pat: float, fator_g: float, fator_q: float, n: int = 600):
    """Carga por m² de projeção horizontal → por metro de largura; viga biapoiada de vão L = pat_i + lx + pat_f."""
    L = sp.pat_i + sp.lx + sp.pat_f
    x = np.linspace(0, L, n + 1)
    dx = L / n
    w = np.where((x >= sp.pat_i) & (x <= sp.pat_i + sp.lx), g_lance, g_pat) * fator_g + sp.q * fator_q
    carga_nodal = w * dx
    carga_nodal[0] *= 0.5
    carga_nodal[-1] *= 0.5
    R_a = float((carga_nodal * (L - x)).sum() / L)
    V = R_a - np.cumsum(carga_nodal) + carga_nodal * 0.5
    M = np.cumsum(V) * dx - V * dx * 0.5
    M = M - M[0]
    return x, M, V, R_a


def calcular_escada(sp: Escada) -> ResultadoEscada:
    if min(sp.lx, sp.espelho, sp.piso, sp.largura, sp.h, sp.cobrimento) <= 0 or min(sp.pat_i, sp.pat_f) < 0:
        raise ValueError("Dimensões da escada devem ser maiores que zero (patamares podem ser nulos).")
    conc, aco = Concreto(sp.fck_MPa), Aco("CA", sp.fyk_MPa)
    n_deg = max(2, int(round(sp.lx / sp.piso)))
    piso = sp.lx / n_deg
    alfa = math.atan2(sp.espelho, piso)
    l_inc = sp.lx / math.cos(alfa)
    L = sp.pat_i + sp.lx + sp.pat_f
    c = sp.cobrimento
    d = sp.h - c - 0.01
    if d <= 0:
        raise ValueError("Espessura insuficiente para o cobrimento.")
    g_lance, g_pat = _cargas(sp, alfa)
    x, M, V, ra = _esforcos(sp, g_lance, g_pat, sp.gamma_f, sp.gamma_f)
    md, vd = float(M.max()), float(abs(V).max())
    g = {}
    util = {}
    blef = 2 * sp.espelho + piso
    g["Geometria"] = [
        Check("Número de degraus e piso real", "n = round(lx/piso); piso = lx/n", {"espelho [cm]": sp.espelho * 100}, n_deg, "", s.ED_MEM),
        Check("Fórmula de Blondel", "0,60 ≤ 2e + p ≤ 0,64 m (confortável)", {"piso [cm]": piso * 100}, blef, "m", s.ED_MEM,
              0.60 - 1e-9 <= blef <= 0.64 + 1e-9, "" if 0.60 - 1e-9 <= blef <= 0.64 + 1e-9 else "Piso/espelho fora do conforto de Blondel."),
        Check("Inclinação", "α = atan(e/p)", {"lance inclinado [m]": l_inc}, math.degrees(alfa), "°", s.ED_MEM)]
    g["Ações (por m² de projeção horizontal)"] = [
        Check("Permanente no lance", "25·(h/cosα + e/2) + revestimento", {"g rev [N/m²]": sp.g_rev}, g_lance, "N/m²", "NBR 6120"),
        Check("Permanente no patamar", "25·h + revestimento", {}, g_pat, "N/m²", "NBR 6120"),
        Check("Variável q", "informada (escadas de uso comum: confira a NBR 6120)", {}, sp.q, "N/m²", "NBR 6120")]
    g["Esforços por metro de largura"] = [
        Check("Momento máximo de cálculo", "biapoiada, vão horizontal L = patamares + lance", {"L [m]": L}, md, "N·m/m", s.ED_MEM),
        Check("Cortante máximo de cálculo", "reação de apoio", {}, vd, "N/m", s.ED_MEM)]
    fl = dimensionar_flexao(md, 1.0, sp.h, d, conc, aco)
    ad = next((x_ for x_ in fl if "adotada" in x_.nome), None)
    gf = [Check(f"Flexão: {x_.nome}", x_.formula, x_.valores, x_.resultado, x_.unidade, x_.item_norma, x_.ok, x_.mensagem)
          for x_ in fl if "calculada" in x_.nome or "x/d" in x_.nome or "mínima" in x_.nome]
    if ad is None:
        gf.append(Check("Armadura principal", "seção insuficiente", {}, float("nan"), "", s.ED_MEM, False, "Seção insuficiente à flexão: aumente h."))
        g["Flexão"] = gf
        raise ValueError("Seção insuficiente à flexão: aumente a espessura da escada.")
    fi, esp = barras_por_metro(ad.resultado, BITOLAS_ESCADA, 0.06, 0.20)
    a1 = math.pi * (fi / 1000) ** 2 / 4
    gf.append(Check(f"Armadura principal: φ{fi:g} c/{esp * 100:g} cm", "menor bitola com espaçamento de 6 a 20 cm", {"As adotada [cm²/m]": a1 / esp * 1e4},
                    a1 / esp, "m²/m", s.ED_MEM, a1 / esp + 1e-12 >= ad.resultado))
    g["Flexão"] = gf
    as_dist = max(0.2 * ad.resultado, 0.5 * 0.0015 * sp.h)
    fd_, sd_ = barras_por_metro(as_dist, (5.0, 6.3, 8.0, 10.0), 0.06, 0.33)
    g["Armadura de distribuição"] = [Check(f"Distribuição: φ{fd_:g} c/{sd_ * 100:g} cm", "≥ 20 % da principal (e ≥ 50 % de As,min)",
                                           {}, math.pi * (fd_ / 1000) ** 2 / 4 / sd_, "m²/m", s.ED_MEM,
                                           math.pi * (fd_ / 1000) ** 2 / 4 / sd_ + 1e-12 >= as_dist)]
    cz = cisalhamento_unidirecional(vd, d, 1.0, a1 / esp / d, sp.fck_MPa)
    g["Cisalhamento"] = [Check("Cortante sem armadura transversal", "Vd ≤ VRd1 = τRd·k·(1,2 + 40ρ)·b·d", {"VRd1 [kN/m]": cz["vrd1"] / 1e3}, vd,
                               "N/m", s.ED_MEM, cz["util"] <= 1.0, "" if cz["util"] <= 1.0 else "Cortante acima de VRd1: aumente h.")]
    util["Cisalhamento"] = cz["util"]
    util["Flexão"] = md / max(sp.h * 0 + (a1 / esp) * aco.fyd * 0.9 * d, 1.0)
    # flecha elástica informativa (g + ψ2·q), seção bruta
    xs, Ms, _, _ = _esforcos(sp, g_lance, g_pat, 1.0, PSI2)
    q_med = float(np.average(np.where((xs >= sp.pat_i) & (xs <= sp.pat_i + sp.lx), g_lance, g_pat))) + PSI2 * sp.q
    ei = conc.ecs * sp.h**3 / 12
    flecha = 5 * q_med * L**4 / (384 * ei)
    g["Flecha elástica (informativa, sem fissuração)"] = [Check("Flecha máxima", "δ = 5qL⁴/(384EI), q = g + ψ2·q médios; limite L/250 informativo", {"L/250 [mm]": L / 250 * 1000},
                                                                flecha, "m", "NBR 6118:2023 13.3", flecha <= L / 250,
                                                                "" if flecha <= L / 250 else "Flecha elástica acima de L/250.")]
    util["Flecha elástica"] = flecha / (L / 250)
    return ResultadoEscada(sp, n_deg, piso, alfa, l_inc, L, d, md, vd, dict(bitola_mm=fi, espac=esp, as_efetivo=a1 / esp),
                           dict(bitola_mm=fd_, espac=sd_), util, g)


@editavel
def elemento_escada(r: ResultadoEscada) -> ElementoDetalhado:
    sp, c = r.escada, r.escada.cobrimento
    p, dd = r.principal, r.distribuicao
    l_total = r.l_inclinado + sp.pat_i + sp.pat_f
    n1 = int(math.floor((sp.largura - 2 * c) / p["espac"] + 1e-9)) + 1
    n2 = int(math.floor((l_total - 2 * c) / dd["espac"] + 1e-9)) + 1
    ferros = [Ferro("N1", p["bitola_mm"], n1, l_total - 2 * c + 2 * 10 * p["bitola_mm"] / 1000, f"principal c/ {p['espac'] * 100:g} cm"),
              Ferro("N2", dd["bitola_mm"], n2, sp.largura - 2 * c, f"distribuição c/ {dd['espac'] * 100:g} cm")]
    vol = sp.largura * (l_total * sp.h + r.n_degraus * r.piso * sp.espelho / 2)
    forma = sp.largura * l_total + 2 * (l_total * sp.h + r.n_degraus * r.piso * sp.espelho / 2)
    geom = dict(tipo="escada", nome=sp.nome, r=r)
    return ElementoDetalhado(sp.nome, "escada", ferros, vol, forma, [] if r.ok else ["escada não atende a todas as verificações"], geom)


def montar_prancha_escada(r: ResultadoEscada, papel: str = "A3", escala: int | None = None) -> dict:
    sp, c = r.escada, r.escada.cobrimento
    e = elemento_escada(r)
    p, W, H = pb.nova_prancha(papel)
    Ltot = r.L
    alt = r.n_degraus * sp.espelho
    E = escala or pb.escolher_escala(max(Ltot / 3.0, alt + sp.h), 100.0, (10, 20, 25, 30, 50, 75, 100))
    k = 1000.0 / E
    x0, y0 = 40.0, 150.0
    pi_, lx_ = sp.pat_i, sp.lx
    cosa = math.cos(r.alfa)
    hv = sp.h / cosa
    sof = [(x0, y0), (x0 + pi_ * k, y0), (x0 + (pi_ + lx_) * k, y0 + alt * k), (x0 + Ltot * k, y0 + alt * k)]
    top = [(x, y + hv * k) for x, y in sof]
    pb.polilinha(p, "CONTORNO", sof)
    pb.polilinha(p, "CONTORNO", top)
    pb.linha(p, "CONTORNO", sof[0], top[0])
    pb.linha(p, "CONTORNO", sof[-1], top[-1])
    pts = [(x0 + pi_ * k, y0 + hv * k)]
    for i in range(r.n_degraus):
        pts.append((pts[-1][0], pts[-1][1] + sp.espelho * k))
        pts.append((pts[-1][0] + r.piso * k, pts[-1][1]))
    pb.polilinha(p, "CONTORNO", pts)
    cz = c / cosa
    barra = [(x, y + cz * k) for x, y in sof]
    pb.polilinha(p, "ARMADURA", [(barra[0][0] + c * k, barra[0][1])] + barra[1:-1] + [(barra[-1][0] - c * k, barra[-1][1])])
    pb.cota_h(p, x0, x0 + Ltot * k, y0 - 10, pb.cm(Ltot))
    pb.cota_v(p, y0, y0 + alt * k, x0 + Ltot * k + 8, pb.cm(alt))
    pb.texto(p, x0, y0 - 20, f"CORTE LONGITUDINAL  esc. 1:{E}  ({r.n_degraus} degraus, e = {pb.cm(sp.espelho)} cm, p = {r.piso * 100:.1f} cm)", 2.8)
    n1, n2 = e.desenho
    pb.texto(p, x0, y0 + alt * k + hv * k + 14, e.rotulo("N1", f"N1  {n1.n} φ {n1.bitola_mm:g} c/ {r.principal['espac'] * 100:g}  C={n1.comp:.2f} (principal)"), 2.6)
    pb.texto(p, x0, y0 + alt * k + hv * k + 9, e.rotulo("N2", f"N2  {n2.n} φ {n2.bitola_mm:g} c/ {r.distribuicao['espac'] * 100:g}  C={n2.comp:.2f} (distribuição)"), 2.6)
    # planta
    px0, py0 = 250.0, 160.0
    kp = k
    pb.retangulo(p, "CONTORNO", px0, py0, px0 + min(Ltot * kp, 150), py0 + sp.largura * kp)
    for i in range(n1.n):
        y = py0 + (c + i * r.principal["espac"]) * kp
        if y <= py0 + (sp.largura - c) * kp + 1e-6:
            pb.linha(p, "ARMADURA", (px0 + c * kp, y), (px0 + min(Ltot * kp, 150) - c * kp, y))
    pb.texto(p, px0, py0 - 8, f"PLANTA (largura {pb.cm(sp.largura)} cm)  esc. 1:{E}", 2.8)
    pb.quadro_ferros(p, e.ferros, 20.0, 110.0, "QUADRO DE FERROS (CA-50)", elem=e)
    pb.texto(p, 190, 90, f"Concreto fck = {sp.fck_MPa:g} MPa; h = {pb.cm(sp.h)} cm; cobrimento {c * 100:g} cm; cotas em cm.", 2.5)
    pb.texto(p, 190, 85, "Armadura principal ancorada com 10φ além dos apoios; distribuição sobre a principal.", 2.5)
    pb.carimbo(p, W, "EstrutCALC — Escada", [f"{sp.nome}: L = {Ltot:g} m, largura {pb.cm(sp.largura)} cm, h = {pb.cm(sp.h)} cm"], E, papel)
    return pb.empacotar(p, E, papel, W, H, e.ferros)


def desenhar_escada(fig, r: ResultadoEscada) -> None:
    from estrutcalc.core.desenho_utilizacao import desenhar_utilizacao
    sp = r.escada
    ax = fig.add_subplot(1, 2, 1)
    g_l, g_p = _cargas(sp, r.alfa)
    x, M, V, _ = _esforcos(sp, g_l, g_p, sp.gamma_f, sp.gamma_f)
    ax.plot(x, M / 1e3, color="#005a9c")
    ax.fill_between(x, M / 1e3, alpha=0.2)
    ax.set_xlabel("m")
    ax.set_ylabel("Md (kN·m/m)")
    ax.set_title(f"Escada L = {r.L:g} m, h = {sp.h * 100:g} cm, {r.n_degraus} degraus", fontsize=8)
    desenhar_utilizacao(fig.add_subplot(1, 2, 2), r.utilizacao or {"(sem verificações)": 0.0})

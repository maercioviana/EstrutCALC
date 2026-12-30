"""Sapata associada (2 pilares, retangular, reação uniforme com o centro da sapata no centro de cargas). SI: m, N, N·m."""
import math
from dataclasses import dataclass, field

import numpy as np

from estrutcalc.core import prancha_base as pb
from estrutcalc.core.ferro import ElementoDetalhado, Ferro, editavel
from estrutcalc.design import sapata as s
from estrutcalc.design.check import Check
from estrutcalc.design.detalhe_sapata import detalhar
from estrutcalc.design.flexao import dimensionar_flexao
from estrutcalc.design.fundacoes2 import barras_por_metro, cisalhamento_unidirecional
from estrutcalc.materials.aco import Aco
from estrutcalc.materials.concreto import Concreto

GAMMA_CONCRETO = 25e3


@dataclass
class SapataAssociada:
    nome: str = "SA1"
    n1k: float = 900e3
    n2k: float = 700e3
    ap1: float = 0.30      # pilar 1 na direção do eixo da sapata (m)
    bp1: float = 0.30
    ap2: float = 0.30
    bp2: float = 0.30
    dist: float = 3.0      # distância entre eixos dos pilares (m)
    A: float = 0.0         # comprimento (m); 0 = automático
    B: float = 0.0         # largura (m); 0 = automática
    h: float = 0.0         # altura (m); 0 = automática
    sigma_adm_MPa: float = 0.25
    prof: float = 1.5
    gamma_solo: float = 18e3
    fck_MPa: float = 25.0
    fyk_MPa: float = 500.0
    cobrimento: float = 0.04
    gamma_f: float = 1.4


@dataclass
class ResultadoAssociada:
    sapata: SapataAssociada
    A: float
    B: float
    h: float
    d: float
    x_cg: float
    s_pilares: tuple
    n_base: float
    md_pos: float
    md_neg: float
    vd: float
    inferior: dict
    superior: dict
    transversais: list
    utilizacao: dict = field(default_factory=dict)
    checks_por_grupo: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return all(c.ok is not False for cs in self.checks_por_grupo.values() for c in cs)


def _esforcos(sp: SapataAssociada, A: float, s1: float, s2: float):
    """M(s) e V(s) de cálculo ao longo da sapata (s a partir da ponta esquerda); reação uniforme p = ΣNd/A."""
    nd1, nd2 = sp.gamma_f * sp.n1k, sp.gamma_f * sp.n2k
    pr = (nd1 + nd2) / A
    ss = np.linspace(0.0, A, 801)
    V = pr * ss - nd1 * (ss > s1) - nd2 * (ss > s2)
    M = pr * ss**2 / 2 - nd1 * np.clip(ss - s1, 0, None) - nd2 * np.clip(ss - s2, 0, None)
    return ss, M, V, pr, nd1, nd2


def _analisar(sp, A, B, h, conc, aco):
    c = sp.cobrimento
    d = h - c - 0.01
    x_cg = sp.n2k * sp.dist / (sp.n1k + sp.n2k)
    s1 = A / 2 - x_cg
    s2 = s1 + sp.dist
    ss, M, V, pr, nd1, nd2 = _esforcos(sp, A, s1, s2)
    md_pos, md_neg = max(float(M.max()), 0.0), max(float(-M.min()), 0.0)
    cand = [s1 - sp.ap1 / 2 - d, s1 + sp.ap1 / 2 + d, s2 - sp.ap2 / 2 - d, s2 + sp.ap2 / 2 + d]
    vd = max(abs(float(np.interp(x, ss, V))) for x in cand if 0 <= x <= A)
    fl_p = dimensionar_flexao(md_pos, B, h, d, conc, aco)
    fl_n = dimensionar_flexao(md_neg, B, h, d, conc, aco)
    return dict(d=d, x_cg=x_cg, s1=s1, s2=s2, md_pos=md_pos, md_neg=md_neg, vd=vd, fl_p=fl_p, fl_n=fl_n, pr=pr, nd1=nd1,
                nd2=nd2)


def _adotada(checks):
    return next((c for c in checks if "adotada" in c.nome), None)


def _passa(sp, a, B, conc):
    if _adotada(a["fl_p"]) is None or _adotada(a["fl_n"]) is None:
        return False
    rho = max(_adotada(a["fl_p"]).resultado, _adotada(a["fl_n"]).resultado) / (B * a["d"])
    return cisalhamento_unidirecional(a["vd"], a["d"], B, rho, sp.fck_MPa)["util"] <= 1.0


def calcular_associada(sp: SapataAssociada) -> ResultadoAssociada:
    if min(sp.n1k, sp.n2k) <= 0 or sp.dist <= max(sp.ap1, sp.ap2):
        raise ValueError("Cargas devem ser de compressão e a distância entre pilares maior que os pilares.")
    conc, aco = Concreto(sp.fck_MPa), Aco("CA", sp.fyk_MPa)
    sig = sp.sigma_adm_MPa * 1e6
    c = sp.cobrimento
    x_cg = sp.n2k * sp.dist / (sp.n1k + sp.n2k)
    meio = max(x_cg + sp.ap1 / 2 + 0.10, sp.dist - x_cg + sp.ap2 / 2 + 0.10)
    A = sp.A or s.arredondar_5cm(2 * meio)
    if A / 2 < max(x_cg + sp.ap1 / 2, sp.dist - x_cg + sp.ap2 / 2) - 1e-9:
        raise ValueError("Os pilares não cabem na sapata: aumente A.")
    a_nec = s.area_necessaria(sp.n1k + sp.n2k, 0.05, sig)
    B = sp.B or max(s.arredondar_5cm(a_nec / A), max(sp.bp1, sp.bp2) + 0.20)
    h_fix = sp.h
    h = h_fix or 0.40
    for _ in range(80):
        if not sp.B and (sp.n1k + sp.n2k + GAMMA_CONCRETO * A * B * h + sp.gamma_solo * A * B * max(sp.prof - h, 0)) / (A * B) > sig:
            B = round(B + 0.05, 2)
            continue
        an = _analisar(sp, A, B, h, conc, aco)
        if h_fix or _passa(sp, an, B, conc):
            break
        h = round(h + 0.05, 2)
    else:
        raise ValueError("Não foi possível dimensionar a sapata associada: reveja as cargas ou a geometria.")
    d = an["d"]
    peso = GAMMA_CONCRETO * A * B * h + sp.gamma_solo * A * B * max(sp.prof - h, 0.0)
    n_base = sp.n1k + sp.n2k + peso
    media = n_base / (A * B)
    g, util = {}, {}
    g["Dimensões e solo"] = [
        Check("Centro de cargas", "x = N2·dist/(N1 + N2) a partir do pilar 1; sapata centrada nele", {"dist [m]": sp.dist}, an["x_cg"], "m", s.ED_MEM),
        Check("Sapata adotada A × B × h", "múltiplos de 5 cm", {"A [m]": A, "B [m]": B, "h [m]": h}, A * B, "m²", s.ED_MEM),
        Check("Tensão média", "σ = (N1 + N2 + P)/(A·B) ≤ σadm", {"σadm [MPa]": sp.sigma_adm_MPa}, media / 1e6, "MPa", s.ED_MEM,
              media <= sig, "" if media <= sig else "Tensão do solo acima da admissível.")]
    util["Tensão no solo"] = media / sig
    g["Esforços longitudinais"] = [
        Check("Momento positivo (tração embaixo, balanços)", "reação uniforme × cargas pontuais dos pilares", {}, an["md_pos"], "N·m", s.ED_MEM),
        Check("Momento negativo (tração em cima, entre pilares)", "idem", {}, an["md_neg"], "N·m", s.ED_MEM),
        Check("Cortante de cálculo", "a d da face dos pilares", {}, an["vd"], "N", s.ED_MEM)]
    barras = {}
    for nome, fl, md in (("inferior", an["fl_p"], an["md_pos"]), ("superior", an["fl_n"], an["md_neg"])):
        ad = _adotada(fl)
        gr = [Check(f"Flexão {nome}: {x.nome}", x.formula, x.valores, x.resultado, x.unidade, x.item_norma, x.ok, x.mensagem)
              for x in fl if "x/d" in x.nome or "Limite" in x.nome or "calculada" in x.nome]
        if ad is None:
            gr.append(Check(f"Armadura {nome}", "seção insuficiente", {}, float("nan"), "", s.ED_MEM, False,
                            "Seção insuficiente à flexão: aumente h."))
            g[f"Armadura longitudinal {nome}"] = gr
            barras[nome] = None
            continue
        det = detalhar(ad.resultado, B, A, c, h, 0.0, sp.fck_MPa, aco.fyd)
        barras[nome] = det
        gr.append(Check(f"Barras {nome}: {det['n']}φ{det['bitola_mm']:g} c/{det['espac'] * 100:.1f}", "menor massa, espaçamento 10–20 cm",
                        {"As adotada [cm²]": det["as_efetivo"] * 1e4}, det["as_efetivo"], "m²", s.ED_MEM,
                        det["as_efetivo"] + 1e-12 >= ad.resultado))
        g[f"Armadura longitudinal {nome}"] = gr
    if barras["inferior"] is None or barras["superior"] is None:
        raise ValueError("Seção insuficiente à flexão: aumente h (ou use altura automática).")
    rho = max(barras["inferior"]["as_efetivo"], barras["superior"]["as_efetivo"]) / (B * d)
    cz = cisalhamento_unidirecional(an["vd"], d, B, rho, sp.fck_MPa)
    g["Cisalhamento"] = [Check("Cortante a d da face", "Vd ≤ VRd1 = τRd·k·(1,2 + 40ρ)·b·d", {"VRd1 [kN]": cz["vrd1"] / 1e3}, an["vd"], "N",
                               s.ED_MEM, cz["util"] <= 1.0, "" if cz["util"] <= 1.0 else "Cortante acima de VRd1: aumente h.")]
    util["Cisalhamento"] = cz["util"]
    trans = []
    gt = []
    for i, (nd, ap_, bp_) in enumerate(((an["nd1"], sp.ap1, sp.bp1), (an["nd2"], sp.ap2, sp.bp2)), start=1):
        w = min(ap_ + d, A)
        sd = nd / (B * w)
        r = s.armadura_flexao(sd, B, bp_, w, d, h, conc.fcd, aco.fyd)
        as_nec = r["as_nec"] if r["as_nec"] == r["as_nec"] else r["as_min"]
        fi, esp = barras_por_metro(max(as_nec, r["as_min"]) / w)
        n = int(math.floor(w / esp + 1e-9)) + 1
        trans.append(dict(pilar=i, bitola_mm=fi, espac=esp, n=n, largura=w, comp=B - 2 * c + 2 * max(h - 2 * c, 0)))
        gt.append(Check(f"Armadura transversal sob o pilar {i}: {n}φ{fi:g} c/{esp * 100:g}", "balanço (B − bp)/2 + 0,15bp, faixa ap + d",
                        {"Md [kN·m]": r["md"] / 1e3}, as_nec, "m²", s.ED_MEM, r["ok"], "" if r["ok"] else "Flexão transversal insuficiente: aumente h."))
    g["Armadura transversal (faixas sob os pilares)"] = gt
    return ResultadoAssociada(sp, A, B, h, d, an["x_cg"], (an["s1"], an["s2"]), n_base, an["md_pos"], an["md_neg"], an["vd"],
                              barras["inferior"], barras["superior"], trans, util, g)


@editavel
def elemento_associada(r: ResultadoAssociada) -> ElementoDetalhado:
    sp, c = r.sapata, r.sapata.cobrimento
    ferros = [Ferro("N1", r.inferior["bitola_mm"], r.inferior["n"], r.inferior["comp_barra"], "longitudinal inferior"),
              Ferro("N2", r.superior["bitola_mm"], r.superior["n"], r.superior["comp_barra"], "longitudinal superior")]
    for i, t in enumerate(r.transversais, start=3):
        ferros.append(Ferro(f"N{i}", t["bitola_mm"], t["n"], t["comp"], f"transversal pilar {t['pilar']} c/ {t['espac'] * 100:g} cm"))
    geom = dict(tipo="associada", nome=sp.nome, A=r.A, B=r.B, h=r.h, c=c, s_pilares=r.s_pilares, ap=(sp.ap1, sp.ap2), bp=(sp.bp1, sp.bp2),
                inferior=r.inferior, superior=r.superior, trans=r.transversais, fck=sp.fck_MPa)
    return ElementoDetalhado(sp.nome, "sapata associada", ferros, r.A * r.B * r.h, 2 * (r.A + r.B) * r.h,
                             [] if r.ok else ["sapata associada não atende a todas as verificações"], geom)


def montar_prancha_associada(r: ResultadoAssociada, papel: str = "A3", escala: int | None = None) -> dict:
    e = elemento_associada(r)
    g = e.geometria
    p, W, H = pb.nova_prancha(papel)
    A, B, h, c = g["A"], g["B"], g["h"], g["c"]
    E = escala or pb.escolher_escala(max(A / 4, B), 75.0, (10, 20, 25, 30, 50, 75, 100))   # A·k ≤ 300 mm e B·k ≤ 75 mm
    k = 1000.0 / E
    x0, y0 = 40.0, 190.0
    pb.retangulo(p, "CONTORNO", x0, y0, x0 + A * k, y0 + B * k)
    for sx, ap_, bp_ in zip(g["s_pilares"], g["ap"], g["bp"]):
        pb.retangulo(p, "CONTORNO", x0 + (sx - ap_ / 2) * k, y0 + (B - bp_) * k / 2, x0 + (sx + ap_ / 2) * k, y0 + (B + bp_) * k / 2, tracejado=True)
    inf, sup = g["inferior"], g["superior"]
    for i in range(inf["n"]):
        y = y0 + (c + i * inf["espac"]) * k
        pb.linha(p, "ARMADURA", (x0 + c * k, y), (x0 + (A - c) * k, y))
    for i in range(sup["n"]):
        y = y0 + (c + i * sup["espac"]) * k + 0.8
        pb.linha(p, "ARMADURA", (x0 + c * k, y), (x0 + (A - c) * k, y), tracejado=True)
    for sx, t in zip(g["s_pilares"], g["trans"]):
        for j in range(t["n"]):
            x = x0 + (sx - t["largura"] / 2 + j * t["espac"]) * k
            pb.linha(p, "ARMADURA", (x, y0 + c * k), (x, y0 + (B - c) * k))
    pb.cota_h(p, x0, x0 + A * k, y0 - 8, pb.cm(A))
    pb.cota_v(p, y0, y0 + B * k, x0 + A * k + 8, pb.cm(B))
    pb.texto(p, x0, y0 - 18, f"PLANTA  esc. 1:{E}", 3.0)
    for i, f in enumerate(e.desenho):
        pb.texto(p, x0, y0 + B * k + 8 + 5 * i, e.rotulo(f.pos, f"{f.pos}  {f.n} φ {f.bitola_mm:g}  C={f.comp:.2f} ({f.descricao})"), 2.5)
    # corte longitudinal
    base = 140.0
    pb.retangulo(p, "CONTORNO", x0, base, x0 + A * k, base + h * k)
    for sx, ap_ in zip(g["s_pilares"], g["ap"]):
        pb.retangulo(p, "CONTORNO", x0 + (sx - ap_ / 2) * k, base + h * k, x0 + (sx + ap_ / 2) * k, base + h * k + 0.4 * k)
    gl = max(h - 2 * c, 0) * k
    z1 = c + inf["bitola_mm"] / 2000
    pb.polilinha(p, "ARMADURA", [(x0 + c * k, base + z1 * k + gl), (x0 + c * k, base + z1 * k), (x0 + (A - c) * k, base + z1 * k),
                                 (x0 + (A - c) * k, base + z1 * k + gl)])
    z2 = h - c - sup["bitola_mm"] / 2000
    pb.polilinha(p, "ARMADURA", [(x0 + c * k, base + z2 * k - gl), (x0 + c * k, base + z2 * k), (x0 + (A - c) * k, base + z2 * k),
                                 (x0 + (A - c) * k, base + z2 * k - gl)], tracejado=True)
    pb.cota_v(p, base, base + h * k, x0 + A * k + 8, pb.cm(h))
    pb.texto(p, x0, base - 10, f"CORTE LONGITUDINAL  esc. 1:{E}", 3.0)
    pb.quadro_ferros(p, e.ferros, 20.0, 110.0, "QUADRO DE FERROS (CA-50)", elem=e)
    pb.texto(p, 190, 90, f"Concreto fck = {g['fck']:g} MPa; cobrimento {c * 100:g} cm; cotas em cm.", 2.5)
    pb.texto(p, 190, 85, "N1 inferior (cheia) e N2 superior (tracejada), com ganchos verticais.", 2.5)
    pb.carimbo(p, W, "EstrutCALC — Sapata associada", [f"{e.nome}: {pb.cm(A)} x {pb.cm(B)} x {pb.cm(h)} cm"], E, papel)
    return pb.empacotar(p, E, papel, W, H, e.ferros)


def desenhar_associada(fig, r: ResultadoAssociada) -> None:
    from estrutcalc.core.desenho_utilizacao import desenhar_utilizacao
    ax = fig.add_subplot(1, 2, 1)
    sp = r.sapata
    ss, M, V, *_ = _esforcos(sp, r.A, *r.s_pilares)
    ax.plot(ss, M / 1e3, color="#005a9c")
    ax.fill_between(ss, M / 1e3, alpha=0.2)
    ax.axhline(0, color="black", lw=0.6)
    for sx in r.s_pilares:
        ax.axvline(sx, color="#888888", ls="--", lw=0.7)
    ax.set_xlabel("m")
    ax.set_ylabel("M (kN·m), + tração embaixo")
    ax.set_title(f"Associada {r.A * 100:g} × {r.B * 100:g} × {r.h * 100:g} cm", fontsize=8)
    desenhar_utilizacao(fig.add_subplot(1, 2, 2), r.utilizacao or {"(sem verificações)": 0.0})

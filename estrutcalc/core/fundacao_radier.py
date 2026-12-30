"""Radier retangular sobre solo de Winkler, pelo método das faixas (viga sobre molas em cada direção). SI: m, N, N·m.
Pilares em malha regular (nx × ny), mesma carga em todos. Coeficiente de reação do solo kv INFORMADO pelo usuário."""
import math
from dataclasses import dataclass, field

import numpy as np

from estrutcalc.core import prancha_base as pb
from estrutcalc.core.ferro import ElementoDetalhado, Ferro, editavel
from estrutcalc.design import sapata as s
from estrutcalc.design.check import Check
from estrutcalc.design.flexao import dimensionar_flexao
from estrutcalc.design.fundacoes2 import barras_por_metro, cisalhamento_unidirecional, viga_sobre_molas
from estrutcalc.materials.aco import Aco
from estrutcalc.materials.concreto import Concreto

GAMMA_CONCRETO = 25e3


@dataclass
class Radier:
    nome: str = "R1"
    nx: int = 3                    # pilares na direção x
    ny: int = 3
    ex: float = 4.0                # vão entre pilares em x (m)
    ey: float = 4.0
    bx: float = 0.8                # balanço além do último pilar (m)
    by: float = 0.8
    h: float = 0.0                 # espessura (m); 0 = automática
    n_pilar: float = 800e3         # N, carga característica de cada pilar
    ap: float = 0.40
    bp: float = 0.40
    kv: float = 30e6               # N/m³ (30 MN/m³ = 30 000 kN/m³): coeficiente de reação vertical INFORMADO
    sigma_adm_MPa: float = 0.15
    fck_MPa: float = 25.0
    fyk_MPa: float = 500.0
    cobrimento: float = 0.04
    gamma_f: float = 1.4


@dataclass
class ResultadoRadier:
    radier: Radier
    lx: float
    ly: float
    h: float
    d: float
    faixa_x: dict
    faixa_y: dict
    sigma_max: float
    recalque_max: float
    momentos: dict                # 'x_pos','x_neg','y_pos','y_neg' em N·m/m (de cálculo)
    malhas: dict                  # nome -> dict(bitola_mm, espac, as_efetivo)
    utilizacao: dict = field(default_factory=dict)
    checks_por_grupo: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return all(c.ok is not False for cs in self.checks_por_grupo.values() for c in cs)


def _faixa(L: float, n: int, e: float, b_borda: float, largura: float, P: float, ei_fn, kv: float):
    posicoes = [b_borda + j * e for j in range(n)]
    return viga_sobre_molas(L, ei_fn(largura), kv * largura, [(x, P) for x in posicoes]), posicoes


def _puncao_pilares(r, nd, sigma_d, d, rho, sp):
    """Menor folga entre pilar interno, de borda e de canto (perímetro crítico reduzido, sem alívio da pressão)."""
    base = s.puncao(nd, sigma_d, sp.ap, sp.bp, d, sp.fck_MPa, max(rho, 1e-4))
    piores = {"interno": base["util"]}
    for nome, u in (("de borda", sp.ap + 2 * sp.bp + 2 * math.pi * d), ("de canto", sp.ap + sp.bp + math.pi * d)):
        tau = nd / (u * d)
        piores[nome] = tau / base["tau_rd1"]
    return base, piores


def calcular_radier(sp: Radier) -> ResultadoRadier:
    if sp.nx < 1 or sp.ny < 1 or min(sp.n_pilar, sp.kv, sp.ex, sp.ey) <= 0 or min(sp.bx, sp.by) < 0:
        raise ValueError("Número de pilares, carga, kv e vãos devem ser positivos.")
    nx, ny = int(sp.nx), int(sp.ny)
    lx, ly = (nx - 1) * sp.ex + 2 * sp.bx, (ny - 1) * sp.ey + 2 * sp.by
    if sp.ap >= lx or sp.bp >= ly:
        raise ValueError("O pilar não cabe no radier.")
    conc, aco = Concreto(sp.fck_MPa), Aco("CA", sp.fyk_MPa)
    sig = sp.sigma_adm_MPa * 1e6
    c = sp.cobrimento
    h_fix = sp.h
    h = h_fix or 0.30
    for _ in range(100):
        d = h - c - 0.015
        if d <= 0.05:
            h = round(h + 0.05, 2)
            continue
        ei = lambda b_: conc.ecs * b_ * h**3 / 12                                # noqa: E731
        fx, px = _faixa(lx, nx, sp.ex, sp.bx, sp.ey, sp.n_pilar, ei, sp.kv)
        fy, py_ = _faixa(ly, ny, sp.ey, sp.by, sp.ex, sp.n_pilar, ei, sp.kv)
        mom = dict(x_pos=max(float(fx["M"].max()), 0) / sp.ey, x_neg=max(float(-fx["M"].min()), 0) / sp.ey,
                   y_pos=max(float(fy["M"].max()), 0) / sp.ex, y_neg=max(float(-fy["M"].min()), 0) / sp.ex)
        mom = {k: v * sp.gamma_f for k, v in mom.items()}
        flex = {k: dimensionar_flexao(v, 1.0, h, d, conc, aco) for k, v in mom.items()}
        adot = {k: next((x for x in cs if "adotada" in x.nome), None) for k, cs in flex.items()}
        folga = None
        if all(adot.values()):
            rho = (adot["x_pos"].resultado + adot["y_pos"].resultado) / 2 / d
            nd = sp.gamma_f * sp.n_pilar
            sd = nd / (sp.ex * sp.ey)
            base, piores = _puncao_pilares(None, nd, sd, d, rho, sp)
            folga = max(piores.values())
        if h_fix or (folga is not None and folga <= 1.0):
            break
        h = round(h + 0.05, 2)
    else:
        raise ValueError("Não foi possível dimensionar o radier: reveja cargas, vãos ou kv.")
    if not all(adot.values()):
        raise ValueError("Seção insuficiente à flexão: aumente a espessura (ou deixe automática).")
    w_max = float(max(fx["w"].max(), fy["w"].max()))
    pp = GAMMA_CONCRETO * h
    sigma_max = sp.kv * w_max + pp
    sigma_min = sp.kv * float(min(fx["w"].min(), fy["w"].min())) + pp
    g, util = {}, {}
    g["Geometria e solo"] = [
        Check("Radier lx × ly × h", "balanços bx, by além dos pilares extremos", {"lx [m]": lx, "ly [m]": ly, "h [m]": h}, lx * ly, "m²", s.ED_MEM),
        Check("Altura útil d", "d = h − cobrimento − 1,5 cm", {"h [m]": h}, d, "m", s.ED_MEM),
        Check("Recalque máximo (Winkler)", "w = p/kv; kv informado (30 MN/m³ é só exemplo)", {"kv [MN/m³]": sp.kv / 1e6}, w_max, "m", s.ED_MEM),
        Check("Tensão máxima no solo", "σ = kv·wmax + peso próprio ≤ σadm", {"σadm [MPa]": sp.sigma_adm_MPa, "σmin [MPa]": sigma_min / 1e6},
              sigma_max / 1e6, "MPa", s.ED_MEM, sigma_max <= sig, "" if sigma_max <= sig else "Tensão do solo acima da admissível."),
        Check("Contato com o solo", "σmin ≥ 0 (sem descolamento)", {}, sigma_min / 1e6, "MPa", s.ED_MEM, sigma_min >= -1e-6,
              "" if sigma_min >= -1e-6 else "Há descolamento do radier.")]
    util["Tensão no solo"] = sigma_max / sig
    g["Momentos de cálculo por metro (método das faixas)"] = [
        Check(f"M {k.replace('_', ' ')}", "viga sobre molas de Winkler (faixa de largura = vão transversal) × γf", {}, v, "N·m/m", s.ED_MEM)
        for k, v in mom.items()]
    malhas = {}
    rot = {"x_pos": "x inferior", "x_neg": "x superior", "y_pos": "y inferior", "y_neg": "y superior"}
    for k, cs in flex.items():
        a = adot[k]
        fi, esp = barras_por_metro(a.resultado, (8.0, 10.0, 12.5, 16.0, 20.0))
        a1 = math.pi * (fi / 1000) ** 2 / 4
        malhas[k] = dict(bitola_mm=fi, espac=esp, as_efetivo=a1 / esp)
        g[f"Armadura {rot[k]}"] = [
            Check(f"As calculada/mínima {rot[k]}", "dimensionar_flexao por metro (inclui As,min)", {}, a.resultado, "m²/m", a.item_norma),
            Check(f"Malha {rot[k]}: φ{fi:g} c/{esp * 100:g} cm", "menor bitola com espaçamento de 10 a 20 cm", {"As adotada [cm²/m]": a1 / esp * 1e4},
                  a1 / esp, "m²/m", s.ED_MEM, a1 / esp + 1e-12 >= a.resultado)]
    nd = sp.gamma_f * sp.n_pilar
    sd = nd / (sp.ex * sp.ey)
    rho = (malhas["x_pos"]["as_efetivo"] + malhas["y_pos"]["as_efetivo"]) / 2 / d
    base, piores = _puncao_pilares(None, nd, sd, d, rho, sp)
    g["Punção"] = [Check(f"Punção, pilar {nome}", "τSd ≤ τRd1 (contorno a 2d; borda/canto com perímetro reduzido e sem alívio da pressão)",
                         {"τRd1 [MPa]": base["tau_rd1"] / 1e6}, u * base["tau_rd1"] / 1e6, "MPa", s.ED_MEM, u <= 1.0,
                         "" if u <= 1.0 else "Punção: aumente a espessura.") for nome, u in piores.items()]
    util["Punção"] = max(piores.values())
    vx = max(abs(float(np.interp(x + sg * (sp.ap / 2 + d), fx["x"], fx["V"]))) for x in px for sg in (-1, 1)
             if 0 <= x + sg * (sp.ap / 2 + d) <= lx) / sp.ey * sp.gamma_f
    cz = cisalhamento_unidirecional(vx, d, 1.0, rho, sp.fck_MPa)
    g["Cisalhamento"] = [Check("Cortante a d da face dos pilares (faixa x)", "Vd ≤ VRd1 por metro", {"VRd1 [kN/m]": cz["vrd1"] / 1e3}, vx, "N/m",
                               s.ED_MEM, cz["util"] <= 1.0, "" if cz["util"] <= 1.0 else "Cortante acima de VRd1: aumente a espessura.")]
    util["Cisalhamento"] = cz["util"]
    return ResultadoRadier(sp, lx, ly, h, d, dict(fx, pos=px), dict(fy, pos=py_), sigma_max, w_max, mom, malhas, util, g)


@editavel
def elemento_radier(r: ResultadoRadier) -> ElementoDetalhado:
    sp, c = r.radier, r.radier.cobrimento
    gancho = max(r.h - 2 * c, 0.0)
    ferros = []
    plano = (("x_pos", r.ly, r.lx), ("x_neg", r.ly, r.lx), ("y_pos", r.lx, r.ly), ("y_neg", r.lx, r.ly))
    rot = {"x_pos": "x inferior", "x_neg": "x superior", "y_pos": "y inferior", "y_neg": "y superior"}
    for i, (k, lado_dist, comp) in enumerate(plano, start=1):
        m = r.malhas[k]
        ferros.append(Ferro(f"N{i}", m["bitola_mm"], int(math.floor((lado_dist - 2 * c) / m["espac"] + 1e-9)) + 1,
                            comp - 2 * c + 2 * gancho, f"malha {rot[k]} c/ {m['espac'] * 100:g} cm"))
    geom = dict(tipo="radier", nome=sp.nome, lx=r.lx, ly=r.ly, h=r.h, c=c, nx=int(sp.nx), ny=int(sp.ny), ex=sp.ex, ey=sp.ey, bx=sp.bx,
                by=sp.by, ap=sp.ap, bp=sp.bp, malhas=r.malhas, fck=sp.fck_MPa)
    return ElementoDetalhado(sp.nome, "radier", ferros, r.lx * r.ly * r.h, 2 * (r.lx + r.ly) * r.h,
                             [] if r.ok else ["radier não atende a todas as verificações"], geom)


def montar_prancha_radier(r: ResultadoRadier, papel: str = "A3", escala: int | None = None) -> dict:
    e = elemento_radier(r)
    g = e.geometria
    p, W, H = pb.nova_prancha(papel)
    lx, ly, c = g["lx"], g["ly"], g["c"]
    E = escala or pb.escolher_escala(max(lx * 100 / 165, ly), 95.0, (25, 30, 50, 75, 100, 150, 200))
    k = 1000.0 / E
    for ix, (x0, titulo, kx, ky) in enumerate(((30.0, "PLANTA — ARMADURA INFERIOR", "x_pos", "y_pos"),
                                               (225.0, "PLANTA — ARMADURA SUPERIOR", "x_neg", "y_neg"))):
        y0 = 160.0
        pb.retangulo(p, "CONTORNO", x0, y0, x0 + lx * k, y0 + ly * k)
        for i in range(g["nx"]):
            for j in range(g["ny"]):
                cx = x0 + (g["bx"] + i * g["ex"]) * k
                cy = y0 + (g["by"] + j * g["ey"]) * k
                pb.retangulo(p, "CONTORNO", cx - g["ap"] * k / 2, cy - g["bp"] * k / 2, cx + g["ap"] * k / 2, cy + g["bp"] * k / 2, tracejado=True)
        mx, my = g["malhas"][kx], g["malhas"][ky]
        for i in range(int(math.floor((ly - 2 * c) / mx["espac"] + 1e-9)) + 1):
            y = y0 + (c + i * mx["espac"]) * k
            pb.linha(p, "ARMADURA", (x0 + c * k, y), (x0 + (lx - c) * k, y))
        for i in range(int(math.floor((lx - 2 * c) / my["espac"] + 1e-9)) + 1):
            x = x0 + (c + i * my["espac"]) * k
            pb.linha(p, "ARMADURA", (x, y0 + c * k), (x, y0 + (ly - c) * k), tracejado=True)
        pb.cota_h(p, x0, x0 + lx * k, y0 - 8, pb.cm(lx))
        pb.texto(p, x0, y0 - 18, f"{titulo}  esc. 1:{E}", 2.8)
        pb.texto(p, x0, y0 + ly * k + 5, "Barras editadas pelo usuário: veja o quadro de ferros" if e.calculados else f"x (cheia): φ {mx['bitola_mm']:g} c/ {mx['espac'] * 100:g}   y (tracejada): φ {my['bitola_mm']:g} c/ {my['espac'] * 100:g}", 2.5)
    pb.cota_v(p, 160.0, 160.0 + ly * k, 30.0 + lx * k + 8, pb.cm(ly))
    pb.quadro_ferros(p, e.ferros, 20.0, 118.0, "QUADRO DE FERROS (CA-50)", elem=e)
    pb.texto(p, 190, 100, f"Concreto fck = {g['fck']:g} MPa; h = {pb.cm(g['h'])} cm; cobrimento {c * 100:g} cm; cotas em cm.", 2.5)
    pb.texto(p, 190, 95, "Camadas: x inferior sobre o fundo, y inferior sobre x; y superior sob a face superior, x superior sob y.", 2.5)
    pb.texto(p, 190, 90, "Barras com ganchos verticais nas bordas do radier.", 2.5)
    pb.carimbo(p, W, "EstrutCALC — Radier", [f"{e.nome}: {lx:g} x {ly:g} m, h = {pb.cm(g['h'])} cm"], E, papel)
    return pb.empacotar(p, E, papel, W, H, e.ferros)


def desenhar_radier(fig, r: ResultadoRadier) -> None:
    from estrutcalc.core.desenho_utilizacao import desenhar_utilizacao
    ax = fig.add_subplot(1, 2, 1)
    f = r.faixa_x
    ax.plot(f["x"], f["M"] / 1e3, color="#005a9c", label="M (kN·m)")
    ax2 = ax.twinx()
    ax2.plot(f["x"], f["p"] / max(r.radier.ey, 1e-9) / 1e3, color="#c00000", label="σ (kPa)")
    ax.axhline(0, color="black", lw=0.5)
    ax.set_xlabel("m (faixa x)")
    ax.set_ylabel("M da faixa (kN·m)")
    ax2.set_ylabel("pressão do solo (kPa)")
    ax.set_title(f"Radier {r.lx:g}×{r.ly:g}×{r.h * 100:g} cm; recalque máx {r.recalque_max * 1000:.1f} mm", fontsize=8)
    desenhar_utilizacao(fig.add_subplot(1, 2, 2), r.utilizacao or {"(sem verificações)": 0.0})

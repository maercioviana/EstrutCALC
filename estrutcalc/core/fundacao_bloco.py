"""Bloco de coroamento sobre 1 a 6 estacas (carga admissível da estaca informada): bielas e tirantes. SI: m, N, N·m."""
import math
from dataclasses import dataclass, field

from estrutcalc.core import prancha_base as pb
from estrutcalc.core.ferro import ElementoDetalhado, Ferro, editavel
from estrutcalc.design import fundacoes2 as f2
from estrutcalc.design import sapata as s
from estrutcalc.design.check import Check
from estrutcalc.design.detalhe_sapata import comprimento_basico
from estrutcalc.materials.aco import Aco
from estrutcalc.materials.concreto import Concreto

GAMMA_CONCRETO = 25e3
BITOLAS_TIRANTE = (12.5, 16.0, 20.0, 25.0)
EV_MIN = 0.023


@dataclass
class BlocoEstacas:
    nome: str = "B1"
    n: int = 0                       # nº de estacas (1 a 6); 0 = automático pela carga admissível
    carga_adm_estaca: float = 600e3  # N, carga admissível de cada estaca (informada)
    diam: float = 0.30               # m (estaca circular; lado equivalente para estaca quadrada)
    tipo_estaca: str = "hélice contínua"
    e: float = 0.0                   # distância entre eixos (m); 0 = mínimo pelo tipo
    h: float = 0.0                   # altura do bloco (m); 0 = automática
    ap: float = 0.40
    bp: float = 0.40
    nk: float = 1200e3
    mkx: float = 0.0                 # N·m, excentricidade na direção y
    mky: float = 0.0                 # N·m, excentricidade na direção x
    fck_MPa: float = 25.0
    fyk_MPa: float = 500.0
    cobrimento: float = 0.04
    gamma_f: float = 1.4


@dataclass
class ResultadoBloco:
    bloco: BlocoEstacas
    n: int
    e: float
    coords: list
    A: float
    B: float
    h: float
    d: float
    reacoes: list
    theta: float
    tir_x: dict
    tir_y: dict
    malha: dict
    cintas: dict
    utilizacao: dict = field(default_factory=dict)
    checks_por_grupo: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return all(c.ok is not False for cs in self.checks_por_grupo.values() for c in cs)


def _escolher_tirante(as_nec: float, largura: float, c_est_mm: float = 8.0) -> dict:
    melhor = None
    for fi in BITOLAS_TIRANTE:
        a1 = math.pi * (fi / 1000) ** 2 / 4
        ev = max(EV_MIN, fi / 1000)
        nmax = int((largura + ev) / (fi / 1000 + ev) + 1e-9)
        if nmax < 1:
            continue
        n = max(2, math.ceil(as_nec / a1 - 1e-9))
        camadas = math.ceil(n / nmax)
        if camadas > 2:
            continue
        chave = (n * a1, camadas, fi)
        if melhor is None or chave < melhor[0]:
            melhor = (chave, dict(bitola_mm=fi, n=n, camadas=camadas, nmax=nmax, as_efetivo=n * a1))
    if melhor is None:
        raise ValueError("A armadura do tirante não cabe em duas camadas sobre a estaca: aumente o diâmetro da estaca ou o bloco.")
    return melhor[1]


def _layout(sp: BlocoEstacas, n: int):
    e = sp.e or f2.espacamento_estaca(sp.tipo_estaca, sp.diam)
    coords = f2.arranjo_estacas(n, e)
    xs, ys = [x for x, _ in coords], [y for _, y in coords]
    A = s.arredondar_5cm(max(xs) - min(xs) + sp.diam + 2 * f2.BORDA_ESTACA)
    B = s.arredondar_5cm(max(ys) - min(ys) + sp.diam + 2 * f2.BORDA_ESTACA)
    A, B = max(A, s.arredondar_5cm(sp.ap + 0.15)), max(B, s.arredondar_5cm(sp.bp + 0.15))
    return e, coords, A, B


def _tentar(sp: BlocoEstacas, n: int, h_fixa: float | None = None):
    e, coords, A, B = _layout(sp, n)
    d_min = f2.altura_util_minima(coords, sp.ap, sp.bp)
    h = h_fixa or sp.h or max(0.40, s.arredondar_5cm(d_min + sp.cobrimento + 0.05))
    peso = GAMMA_CONCRETO * A * B * h
    rs = f2.reacoes_estacas(coords, sp.nk + peso, abs(sp.mkx), abs(sp.mky))
    return e, coords, A, B, h, peso, rs


def calcular_bloco(sp: BlocoEstacas) -> ResultadoBloco:
    if sp.nk <= 0 or sp.carga_adm_estaca <= 0 or sp.diam <= 0:
        raise ValueError("Nk, carga admissível e diâmetro da estaca devem ser maiores que zero.")
    if sp.tipo_estaca not in f2.TIPOS_ESTACA:
        raise ValueError(f"Tipo de estaca desconhecido: {sp.tipo_estaca}.")
    conc, aco = Concreto(sp.fck_MPa), Aco("CA", sp.fyk_MPa)
    if sp.n:
        if not 1 <= sp.n <= 6:
            raise ValueError("O bloco aceita de 1 a 6 estacas.")
        n = sp.n
        dados = _tentar(sp, n)
    else:
        for n in range(1, 7):
            dados = _tentar(sp, n)
            if max(dados[6]) <= sp.carga_adm_estaca and min(dados[6]) >= 0:
                break
        else:
            raise ValueError("A carga exige mais de 6 estacas (fora do escopo) ou há tração em alguma estaca: "
                             "aumente a carga admissível da estaca ou o diâmetro.")
    e, coords, A, B, h, peso, rs = dados
    c = sp.cobrimento
    if not sp.h and n > 1:                                  # altura automática: sobe até as bielas passarem (θ ≤ 55°)
        area_e = math.pi * sp.diam**2 / 4
        rd0 = [sp.gamma_f * r_ for r_ in f2.reacoes_estacas(coords, sp.nk, abs(sp.mkx), abs(sp.mky))]
        for _ in range(40):
            th = f2.angulos_bielas(coords, h - c - 0.05, sp.ap, sp.bp)
            tb0 = f2.tensoes_biela(sp.gamma_f * sp.nk, max(rd0), sp.ap, sp.bp, area_e, th, sp.fck_MPa, conc.fcd)
            if (tb0["util_pilar"] <= 1.0 and tb0["util_estaca"] <= 1.0) or th >= 55.0:
                break
            h = round(h + 0.05, 2)
        e, coords, A, B, h, peso, rs = _tentar(sp, n, h)
    d = h - c - 0.05
    if d <= 0:
        raise ValueError("Altura do bloco insuficiente.")
    g, util = {}, {}
    rmax, rmin = max(rs), min(rs)
    e_min = f2.espacamento_estaca(sp.tipo_estaca, sp.diam)
    g["Estacas"] = [
        Check("Número de estacas", "adotado (automático: menor n com Rmax ≤ Radm e Rmin ≥ 0)", {"Radm [kN]": sp.carga_adm_estaca / 1e3},
              n, "", s.ED_MEM),
        Check("Espaçamento entre eixos", "e ≥ 2,5·φ (pré-moldada) ou 3·φ (demais)", {"e mín [m]": e_min}, e, "m", s.ED_MEM,
              e >= e_min - 1e-9 or n == 1, "" if e >= e_min - 1e-9 or n == 1 else "Espaçamento menor que o mínimo."),
        Check("Reação máxima na estaca", "Ri = N/n ± My·xi/Σx² ± Mx·yi/Σy² (bloco rígido), N = Nk + peso do bloco",
              {"Radm [kN]": sp.carga_adm_estaca / 1e3, "N [kN]": (sp.nk + peso) / 1e3}, rmax, "N", s.ED_MEM,
              rmax <= sp.carga_adm_estaca + 1e-6, "" if rmax <= sp.carga_adm_estaca + 1e-6 else "Estaca acima da carga admissível."),
        Check("Reação mínima na estaca", "Rmin ≥ 0 (sem tração)", {}, rmin, "N", s.ED_MEM, rmin >= -1e-6,
              "" if rmin >= -1e-6 else "Estaca tracionada: reveja o arranjo ou as cargas.")]
    util["Estaca mais carregada"] = rmax / sp.carga_adm_estaca
    theta = f2.angulos_bielas(coords, d, sp.ap, sp.bp)
    ok_ang = theta >= 45.0 - 0.5
    g["Geometria do bloco"] = [
        Check("Bloco A × B × h", "bordo a 15 cm da estaca; múltiplos de 5 cm", {"A [m]": A, "B [m]": B, "h [m]": h}, A * B, "m²", s.ED_MEM),
        Check("Altura útil d", "d = h − cobrimento − 5 cm", {"d mín (biela 45°) [m]": f2.altura_util_minima(coords, sp.ap, sp.bp)}, d, "m",
              s.ED_MEM, d >= f2.altura_util_minima(coords, sp.ap, sp.bp) - 1e-9 or n == 1,
              "" if d >= f2.altura_util_minima(coords, sp.ap, sp.bp) - 1e-9 or n == 1 else "Bloco baixo: biela abaixo de 45°."),
        Check("Ângulo da biela", "45° ≤ θ ≤ 55° (Blévot)", {}, theta, "°", s.ED_MEM, ok_ang,
              "" if ok_ang else "Biela abaixo de 45°: aumente h.")]
    nd = sp.gamma_f * sp.nk
    rd = [sp.gamma_f * r for r in f2.reacoes_estacas(coords, sp.nk, abs(sp.mkx), abs(sp.mky))]
    area_est = math.pi * sp.diam**2 / 4
    tb = f2.tensoes_biela(nd, max(rd), sp.ap, sp.bp, area_est, theta, sp.fck_MPa, conc.fcd)
    g["Bielas"] = [
        Check("Compressão no pilar", "σ = Nd/(Ap·sen²θ) ≤ 1,4·αv2·fcd", {"limite [MPa]": tb["limite_pilar"] / 1e6},
              tb["sigma_pilar"] / 1e6, "MPa", s.ED_MEM, tb["util_pilar"] <= 1.0,
              "" if tb["util_pilar"] <= 1.0 else "Esmagamento da biela no pilar: aumente a seção do pilar ou h."),
        Check("Compressão na estaca", "σ = Rd/(Ae·sen²θ) ≤ 0,85·αv2·fcd", {"limite [MPa]": tb["limite_estaca"] / 1e6},
              tb["sigma_estaca"] / 1e6, "MPa", s.ED_MEM, tb["util_estaca"] <= 1.0,
              "" if tb["util_estaca"] <= 1.0 else "Esmagamento da biela na estaca: aumente o diâmetro ou h.")]
    util["Biela no pilar"], util["Biela na estaca"] = tb["util_pilar"], tb["util_estaca"]
    tr = f2.tirantes(coords, rd, sp.ap, sp.bp, d)
    larg = sp.diam + 0.10
    as_min = 0.0015 * min(A, B) * h
    linhas_x = len({round(y, 6) for (x, y) in coords if abs(x) > sp.ap / 4}) if tr["lados"] == 0 else 3
    linhas_y = len({round(x, 6) for (x, y) in coords if abs(y) > sp.bp / 4}) if tr["lados"] == 0 else 0
    tir_x = tir_y = None
    gt = []
    if n > 1 and tr["tx"] > 0:
        as_x = tr["tx"] / aco.fyd
        tir_x = _escolher_tirante(max(as_x, as_min * 0.5), larg)
        tir_x["linhas"] = linhas_x
        gt.append(Check(f"Tirante x: {tir_x['n']}φ{tir_x['bitola_mm']:g} por linha ({linhas_x} linha(s))", "T = R(x − ap/4)/d; As = T/fyd",
                        {"T [kN]": tr["tx"] / 1e3}, tir_x["as_efetivo"], "m²", s.ED_MEM, tir_x["as_efetivo"] + 1e-12 >= as_x))
    if n > 1 and tr["ty"] > 0:
        as_y = tr["ty"] / aco.fyd
        tir_y = _escolher_tirante(max(as_y, as_min * 0.5), larg)
        tir_y["linhas"] = linhas_y
        gt.append(Check(f"Tirante y: {tir_y['n']}φ{tir_y['bitola_mm']:g} por linha ({linhas_y} linha(s))", "T = R(y − bp/4)/d; As = T/fyd",
                        {"T [kN]": tr["ty"] / 1e3}, tir_y["as_efetivo"], "m²", s.ED_MEM, tir_y["as_efetivo"] + 1e-12 >= as_y))
    # ancoragem do tirante (a partir do eixo da estaca mais afastada)
    ref = tir_x or tir_y
    if ref:
        fi = ref["bitola_mm"]
        lb_nec = max(0.7 * comprimento_basico(fi, sp.fck_MPa, aco.fyd), 10 * fi / 1000, 0.10)
        ext = (max(abs(x) for x, _ in coords) if tir_x else max(abs(y) for _, y in coords)) + sp.diam / 2 + f2.BORDA_ESTACA - c
        gt.append(Check("Ancoragem do tirante", "0,7·lb ≤ comprimento a partir do eixo da estaca (ganchos)",
                        {"disponível [m]": ext}, lb_nec, "m", s.ED_MEM, lb_nec <= ext + 1e-9,
                        "" if lb_nec <= ext + 1e-9 else "Ancoragem insuficiente: aumente o bloco."))
    malha = dict(x=None, y=None)
    for eixo, tir, lado in (("x", tir_x, A), ("y", tir_y, B)):
        if tir is None:
            fi, esp = f2.barras_por_metro(max(0.2 * ((tir_y or tir_x or {}).get("as_efetivo", 0.0)) / max(min(A, B), 1e-9), 0.5 * 0.0015 * h),
                                          (8.0, 10.0, 12.5), 0.10, 0.20)
            malha[eixo] = dict(bitola_mm=fi, espac=esp)
            gt.append(Check(f"Malha inferior {eixo}: φ{fi:g} c/{esp * 100:g} cm", "armadura mínima na direção sem tirante",
                            {}, math.pi * (fi / 1000) ** 2 / 4 / esp, "m²/m", s.ED_MEM, True))
    g["Armadura inferior (tirantes e malha)"] = gt
    nc = int(math.floor((h - 2 * c) / 0.20 + 1e-9)) + 1
    cintas = dict(bitola_mm=8.0, espac=0.20, n=nc, comp=2 * ((A - 2 * c) + (B - 2 * c)) + 2 * 0.07)
    g["Cintas laterais"] = [Check("Estribos horizontais φ8 c/20 cm", "armadura de pele/cintamento (mínima)", {}, nc, "", s.ED_MEM, True)]
    res = ResultadoBloco(sp, n, e, coords, A, B, h, d, rs, theta, tir_x or {}, tir_y or {}, malha, cintas, util, g)
    return res


@editavel
def elemento_bloco(r: ResultadoBloco) -> ElementoDetalhado:
    sp, c = r.bloco, r.bloco.cobrimento
    gancho = max(r.h - 2 * c, 0.0)
    ferros, pos = [], 0

    def add(fi, n, comp, desc):
        nonlocal pos
        pos += 1
        ferros.append(Ferro(f"N{pos}", fi, int(n), comp, desc))

    if r.tir_x:
        if len(r.coords) == 3:
            add(r.tir_x["bitola_mm"], r.tir_x["n"] * 3, r.e + sp.diam + 2 * gancho, "tirantes (3 lados)")
        else:
            add(r.tir_x["bitola_mm"], r.tir_x["n"] * r.tir_x["linhas"], r.A - 2 * c + 2 * gancho, "tirantes x")
    else:
        m = r.malha["x"]
        add(m["bitola_mm"], math.floor((r.B - 2 * c) / m["espac"] + 1e-9) + 1, r.A - 2 * c + 2 * gancho, f"malha x c/ {m['espac'] * 100:g} cm")
    if r.tir_y:
        add(r.tir_y["bitola_mm"], r.tir_y["n"] * r.tir_y["linhas"], r.B - 2 * c + 2 * gancho, "tirantes y")
    elif len(r.coords) != 3:
        m = r.malha["y"]
        add(m["bitola_mm"], math.floor((r.A - 2 * c) / m["espac"] + 1e-9) + 1, r.B - 2 * c + 2 * gancho, f"malha y c/ {m['espac'] * 100:g} cm")
    add(r.cintas["bitola_mm"], r.cintas["n"], r.cintas["comp"], "estribos horizontais c/ 20 cm")
    geom = dict(tipo="bloco", nome=sp.nome, A=r.A, B=r.B, h=r.h, c=c, e=r.e, ap=sp.ap, bp=sp.bp, diam=sp.diam, coords=list(r.coords),
                tir_x=r.tir_x, tir_y=r.tir_y, fck=sp.fck_MPa, n=len(r.coords))
    avisos = [] if r.ok else ["bloco não atende a todas as verificações"]
    avisos.append(f"{len(r.coords)} estaca(s) φ{sp.diam * 100:g} cm ({sp.tipo_estaca}): fora da lista de materiais")
    return ElementoDetalhado(sp.nome, "bloco sobre estacas", ferros, r.A * r.B * r.h, 2 * (r.A + r.B) * r.h, avisos, geom)


def _circulos_secao(p, x_centros, y, nbar, fi_mm, largura, k, x_ref):
    for xc in x_centros:
        for i in range(nbar):
            dx = (-largura / 2 + largura * i / (nbar - 1)) if nbar > 1 else 0.0
            pb.circulo(p, "ARMADURA", (x_ref + (xc + dx) * k, y), max(fi_mm / 2000 * k, 0.5))


def montar_prancha_bloco(r: ResultadoBloco, papel: str = "A3", escala: int | None = None) -> dict:
    e = elemento_bloco(r)
    g = e.geometria
    p, W, H = pb.nova_prancha(papel)
    A, B, h, c, diam = g["A"], g["B"], g["h"], g["c"], g["diam"]
    E = escala or pb.escolher_escala(max(A, B), 100.0, (10, 20, 25, 30, 50))
    k = 1000.0 / E
    cx, cy = 75.0, 215.0
    x0, y0 = cx - A * k / 2, cy - B * k / 2
    pb.retangulo(p, "CONTORNO", x0, y0, x0 + A * k, y0 + B * k)
    pb.retangulo(p, "CONTORNO", cx - g["ap"] * k / 2, cy - g["bp"] * k / 2, cx + g["ap"] * k / 2, cy + g["bp"] * k / 2, tracejado=True)
    for (x, y) in g["coords"]:
        pb.circulo(p, "CONTORNO", (cx + x * k, cy + y * k), diam / 2 * k)
    n = g["n"]
    if n == 3:
        pts = [(cx + x * k, cy + y * k) for x, y in g["coords"]]
        for i in range(3):
            pb.linha(p, "ARMADURA", pts[i], pts[(i + 1) % 3])
    else:
        if g["tir_x"]:
            for y in sorted({round(y, 6) for (x, y) in g["coords"] if abs(x) > g["ap"] / 4}):
                pb.linha(p, "ARMADURA", (x0 + c * k, cy + y * k), (x0 + (A - c) * k, cy + y * k))
        if g["tir_y"]:
            for x in sorted({round(x, 6) for (x, y) in g["coords"] if abs(y) > g["bp"] / 4}):
                pb.linha(p, "ARMADURA", (cx + x * k, y0 + c * k), (cx + x * k, y0 + (B - c) * k))
    pb.cota_h(p, x0, x0 + A * k, y0 - 12, pb.cm(A))
    pb.cota_v(p, y0, y0 + B * k, x0 + A * k + 10, pb.cm(B))
    pb.texto(p, x0, y0 - 24, f"PLANTA  esc. 1:{E}", 3.0)
    for i, f in enumerate(e.desenho):
        pb.texto(p, x0, y0 + B * k + 8 + 5 * i, e.rotulo(f.pos, f"{f.pos}  {f.n} φ {f.bitola_mm:g}  C={f.comp:.2f} ({f.descricao})"), 2.5)
    # corte A-A
    base = 175.0
    xa = 255.0
    pb.retangulo(p, "CONTORNO", xa - A * k / 2, base, xa + A * k / 2, base + h * k)
    pb.retangulo(p, "CONTORNO", xa - g["ap"] * k / 2, base + h * k, xa + g["ap"] * k / 2, base + h * k + 0.4 * k)
    for xe in sorted({round(x, 6) for x, _ in g["coords"]}):
        pb.retangulo(p, "CONTORNO", xa + (xe - diam / 2) * k, base - 0.25 * k, xa + (xe + diam / 2) * k, base, tracejado=True)
    f1 = e.desenho[0]
    zl = c + f1.bitola_mm / 2000
    gl = max(h - 2 * c, 0) * k
    pb.polilinha(p, "ARMADURA", [(xa - A * k / 2 + c * k, base + zl * k + gl), (xa - A * k / 2 + c * k, base + zl * k),
                                 (xa + A * k / 2 - c * k, base + zl * k), (xa + A * k / 2 - c * k, base + zl * k + gl)])
    pb.cota_h(p, xa - A * k / 2, xa + A * k / 2, base - 0.25 * k - 8, pb.cm(A))
    pb.cota_v(p, base, base + h * k, xa + A * k / 2 + 6, pb.cm(h))
    pb.texto(p, xa - A * k / 2, base - 0.25 * k - 18, f"CORTE A-A  esc. 1:{E}  ({n} estaca(s))", 3.0)
    pb.quadro_ferros(p, e.ferros, 20.0, 118.0, "QUADRO DE FERROS (CA-50)", elem=e)
    pb.texto(p, 190, 100, f"Concreto fck = {g['fck']:g} MPa; cobrimento {c * 100:g} cm; cotas em cm.", 2.5)
    pb.texto(p, 190, 95, f"Estacas φ {pb.cm(diam)} cm, e = {pb.cm(g['e'])} cm; tirantes com ganchos verticais.", 2.5)
    pb.carimbo(p, W, "EstrutCALC — Bloco sobre estacas", [f"{e.nome}: {pb.cm(A)} x {pb.cm(B)} x {pb.cm(h)} cm, {n} estaca(s)"], E, papel)
    return pb.empacotar(p, E, papel, W, H, e.ferros)


def desenhar_bloco(fig, r: ResultadoBloco) -> None:
    from matplotlib.patches import Circle, Rectangle

    from estrutcalc.core.desenho_utilizacao import desenhar_utilizacao
    ax = fig.add_subplot(1, 2, 1)
    sp = r.bloco
    ax.add_patch(Rectangle((-r.A / 2, -r.B / 2), r.A, r.B, facecolor="#e9e4da", edgecolor="black"))
    ax.add_patch(Rectangle((-sp.ap / 2, -sp.bp / 2), sp.ap, sp.bp, facecolor="#bdb6a7", edgecolor="black", ls="--"))
    for (x, y), rr in zip(r.coords, r.reacoes):
        ax.add_patch(Circle((x, y), sp.diam / 2, facecolor="#f4f4f4", edgecolor="#005a9c"))
        ax.text(x, y, f"{rr / 1e3:.0f}", ha="center", va="center", fontsize=7)
    ax.set_xlim(-r.A / 2 - 0.1, r.A / 2 + 0.1)
    ax.set_ylim(-r.B / 2 - 0.1, r.B / 2 + 0.1)
    ax.set_aspect("equal")
    ax.set_title(f"Bloco {r.A * 100:g} × {r.B * 100:g} × {r.h * 100:g} cm, {r.n} estaca(s); reações em kN", fontsize=8)
    desenhar_utilizacao(fig.add_subplot(1, 2, 2), r.utilizacao or {"(sem verificações)": 0.0})

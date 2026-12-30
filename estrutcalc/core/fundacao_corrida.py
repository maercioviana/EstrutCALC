"""Sapata corrida (faixa de 1 m sob parede ou fila de pilares): modelo, cálculo, detalhamento e prancha. SI: m, N, N·m."""
import math
from dataclasses import dataclass, field

from estrutcalc.core import prancha_base as pb
from estrutcalc.core.ferro import ElementoDetalhado, Ferro, editavel
from estrutcalc.design import sapata as s
from estrutcalc.design.check import Check
from estrutcalc.design.detalhe_sapata import comprimento_basico
from estrutcalc.design.fundacoes2 import barras_por_metro, cisalhamento_unidirecional
from estrutcalc.materials.aco import Aco
from estrutcalc.materials.concreto import Concreto

GAMMA_CONCRETO = 25e3
FS_MINIMO = 1.5
CAP_MOMENTO = 1.3


@dataclass
class SapataCorrida:
    nome: str = "C1"
    L: float = 5.0                 # comprimento do trecho (m), para as quantidades
    B: float = 0.0                 # largura (m); 0 = automática
    h: float = 0.0                 # altura (m); 0 = automática
    ap: float = 0.20               # espessura da parede (m)
    nk: float = 200e3              # N/m, carga linear característica de compressão
    mk: float = 0.0                # N·m/m
    hk: float = 0.0                # N/m
    sigma_adm_MPa: float = 0.25
    prof: float = 1.2
    gamma_solo: float = 18e3
    fck_MPa: float = 25.0
    fyk_MPa: float = 500.0
    cobrimento: float = 0.04
    gamma_f: float = 1.4
    pp_pct: float = 0.05
    atrito_graus: float = 25.0
    coesao_kPa: float = 0.0


@dataclass
class ResultadoCorrida:
    sapata: SapataCorrida
    B: float
    h: float
    d: float
    rigida: bool
    n_base: float
    tensoes: dict
    principal: dict               # φ, s, n por metro, as_adotada ...
    distribuicao: dict
    utilizacao: dict = field(default_factory=dict)
    checks_por_grupo: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return all(c.ok is not False for cs in self.checks_por_grupo.values() for c in cs)


def _pesos(sp, B, h):
    return GAMMA_CONCRETO * B * h + sp.gamma_solo * B * max(sp.prof - h, 0.0)


def _altura_auto(sp, B):
    return max(0.25, s.arredondar_5cm(s.altura_minima_rigida(B, sp.ap)))


def _ok(sp, B, h, sig):
    n = sp.nk + _pesos(sp, B, h)
    m = abs(sp.mk) + abs(sp.hk) * h
    try:
        t = s.tensoes_solo(n, 0.0, m, B, 1.0)
    except ValueError:
        return False
    teto = sig * (CAP_MOMENTO if m else 1.0)
    return n / B <= sig and t["sigma_max"] <= teto and t["area_comprimida"] >= 0.5 * B


def calcular_corrida(sp: SapataCorrida) -> ResultadoCorrida:
    if sp.nk <= 0:
        raise ValueError("A carga Nk deve ser de compressão (maior que zero).")
    if min(sp.ap, sp.sigma_adm_MPa, sp.cobrimento, sp.gamma_f, sp.L) <= 0:
        raise ValueError("Parede, tensão do solo, cobrimento, γf e comprimento devem ser maiores que zero.")
    conc, aco = Concreto(sp.fck_MPa), Aco("CA", sp.fyk_MPa)
    sig = sp.sigma_adm_MPa * 1e6
    B = sp.B
    if not B:
        B = max(s.arredondar_5cm(s.area_necessaria(sp.nk, sp.pp_pct, sig)), sp.ap + 0.10)
        for _ in range(400):
            if _ok(sp, B, sp.h or _altura_auto(sp, B), sig):
                break
            B = round(B + 0.05, 2)
        else:
            raise ValueError("Não foi possível dimensionar a sapata corrida para o solo informado.")
    if sp.ap >= B:
        raise ValueError("A parede não cabe na sapata: aumente B.")
    h = sp.h or _altura_auto(sp, B)
    d = h - sp.cobrimento - 0.01
    if d <= 0:
        raise ValueError("Altura insuficiente para o cobrimento.")
    peso = _pesos(sp, B, h)
    n_base = sp.nk + peso
    m = abs(sp.mk) + abs(sp.hk) * h
    t = s.tensoes_solo(n_base, 0.0, m, B, 1.0)
    t_liq = s.tensoes_solo(sp.nk, 0.0, m, B, 1.0)
    sig_d = sp.gamma_f * t_liq["sigma_max"]
    nd = sig_d * B                                    # carga linear equivalente de cálculo
    rigida = s.e_rigida(h, B, sp.ap)
    teto = sig * (CAP_MOMENTO if m else 1.0)
    media = n_base / B
    g, util = {}, {}
    g["Dimensões"] = [
        Check("Largura necessária", "B ≥ Nk(1 + pp)/σadm (faixa de 1 m)", {"pp": sp.pp_pct},
              s.area_necessaria(sp.nk, sp.pp_pct, sig), "m", s.ED_MEM),
        Check("Sapata adotada B × h", "múltiplos de 5 cm", {"B [m]": B, "h [m]": h}, B, "m", s.ED_MEM),
        Check("Altura útil d", "d = h − cobrimento − 1 cm", {"h [m]": h}, d, "m", s.ED_MEM)]
    g["Solo"] = [
        Check("Peso próprio + solo (por metro)", "γc·B·h + γsolo·B·(prof − h)", {"prof [m]": sp.prof}, peso, "N", s.ED_MEM),
        Check("Tensão média", "σm = (Nk + P)/B ≤ σadm", {"σadm [MPa]": sp.sigma_adm_MPa}, media / 1e6, "MPa", s.ED_MEM,
              media <= sig, "" if media <= sig else "Tensão média acima da admissível."),
        Check("Tensão máxima", "σmax ≤ σadm (1,3·σadm com momento)", {"σmin [MPa]": t["sigma_min"] / 1e6},
              t["sigma_max"] / 1e6, "MPa", s.ED_MEM, t["sigma_max"] <= teto,
              "" if t["sigma_max"] <= teto else "Tensão máxima acima do limite."),
        Check("Área comprimida", "A_c ≥ 50 % de B", {"e [m]": t["ex"]}, t["area_comprimida"], "m²/m", s.ED_MEM,
              t["area_comprimida"] >= 0.5 * B, "" if t["area_comprimida"] >= 0.5 * B else "Contato parcial excessivo.")]
    util["Tensão máxima no solo"] = t["sigma_max"] / teto
    fs_t = s.tombamento(n_base, m, B)
    fs_d = s.deslizamento(n_base, sp.hk, sp.atrito_graus, sp.coesao_kPa * 1e3, B, 1.0)
    g["Estabilidade"] = [
        Check("Tombamento", "FS = N·B/2 / M ≥ 1,5", {}, fs_t if math.isfinite(fs_t) else 999.0, "", s.ED_MEM, fs_t >= FS_MINIMO,
              "" if fs_t >= FS_MINIMO else "Tombamento abaixo de 1,5."),
        Check("Deslizamento", "FS = (N·tanφ + c·B)/H ≥ 1,5", {"φ [°]": sp.atrito_graus}, fs_d if math.isfinite(fs_d) else 999.0,
              "", s.ED_MEM, fs_d >= FS_MINIMO, "" if fs_d >= FS_MINIMO else "Deslizamento abaixo de 1,5.")]
    util["Tombamento"] = FS_MINIMO / fs_t if math.isfinite(fs_t) else 0.0
    util["Deslizamento"] = FS_MINIMO / fs_d if math.isfinite(fs_d) else 0.0
    g["Rigidez"] = [Check("Rigidez", "rígida se h ≥ (B − ap)/3", {"h mín [m]": s.altura_minima_rigida(B, sp.ap)}, h, "m", s.ED_MEM)]

    as_min = 0.0015 * 1.0 * h
    if rigida:
        r = s.armadura_bielas(nd, B, sp.ap, d, aco.fyd)
        as_nec, gr = r["as_nec"], [Check("Armadura transversal (bielas)", "Rs = Nd(B − ap)/(8d); As = Rs/fyd por metro",
                                         {"Rs [kN/m]": r["rs"] / 1e3}, r["as_nec"], "m²/m", s.ED_MEM)]
    else:
        r = s.armadura_flexao(sig_d, B, sp.ap, 1.0, d, h, conc.fcd, aco.fyd)
        as_nec = r["as_nec"] if r["as_nec"] == r["as_nec"] else as_min
        gr = [Check("Armadura transversal (flexão)", "Md = σd·l²/2, l = (B − ap)/2 + 0,15ap; x ≤ 0,45d", {"Md [kN·m/m]": r["md"] / 1e3},
                    r["as_nec"], "m²/m", s.ED_MEM, r["ok"], "" if r["ok"] else "Seção insuficiente à flexão: aumente h.")]
    as_adot = max(as_nec, as_min)
    fi, esp = barras_por_metro(as_adot)
    a1 = math.pi * (fi / 1000) ** 2 / 4
    as_ef = a1 / esp
    lb_nec = max(0.7 * comprimento_basico(fi, sp.fck_MPa, aco.fyd), 10 * fi / 1000, 0.10)
    disp = (B - sp.ap) / 2 - sp.cobrimento
    gr += [Check("Armadura mínima", "As,min = 0,15 % de 1,0·h", {}, as_min, "m²/m", s.ED_MEM),
           Check(f"Barras principais: φ{fi:g} c/{esp * 100:g} cm", "menor bitola com espaçamento de 10 a 20 cm",
                 {"As adotada [cm²/m]": as_ef * 1e4}, as_ef, "m²/m", s.ED_MEM, as_ef + 1e-12 >= as_adot),
           Check("Ancoragem", "0,7·lb ≤ comprimento disponível (ganchos)", {"disponível [m]": disp}, lb_nec, "m", s.ED_MEM,
                 lb_nec <= disp + 1e-9, "" if lb_nec <= disp + 1e-9 else "Ancoragem insuficiente: aumente B.")]
    g["Armadura transversal (principal)"] = gr
    as_dist = max(0.2 * as_adot, 0.5 * as_min)
    fd_, sd_ = barras_por_metro(as_dist, (6.3, 8.0, 10.0, 12.5), 0.05, 0.20)
    ad = math.pi * (fd_ / 1000) ** 2 / 4 / sd_
    g["Armadura de distribuição (longitudinal)"] = [
        Check(f"Distribuição: φ{fd_:g} c/{sd_ * 100:g} cm", "As,dist ≥ máx(20 % da principal; 50 % de As,min)",
              {"As adotada [cm²/m]": ad * 1e4}, ad, "m²/m", s.ED_MEM, ad + 1e-12 >= as_dist)]
    if not rigida:
        vd = sig_d * max((B - sp.ap) / 2 - d, 0.0)
        c = cisalhamento_unidirecional(vd, d, 1.0, as_ef / d, sp.fck_MPa)
        g["Cisalhamento"] = [Check("Cortante na seção a d da face", "Vd ≤ VRd1 = τRd·k·(1,2 + 40ρ)·b·d",
                                   {"VRd1 [kN/m]": c["vrd1"] / 1e3}, vd, "N", s.ED_MEM, c["util"] <= 1.0,
                                   "" if c["util"] <= 1.0 else "Cortante acima de VRd1: aumente h.")]
        util["Cisalhamento"] = c["util"]
    princ = dict(bitola_mm=fi, espac=esp, as_efetivo=as_ef, gancho=max(h - 2 * sp.cobrimento, 0.0))
    dist = dict(bitola_mm=fd_, espac=sd_)
    return ResultadoCorrida(sp, B, h, d, rigida, n_base, t, princ, dist, util, g)


@editavel
def elemento_corrida(r: ResultadoCorrida) -> ElementoDetalhado:
    sp, c, L = r.sapata, r.sapata.cobrimento, r.sapata.L
    p, d = r.principal, r.distribuicao
    n1 = int(math.floor((L - 2 * c) / p["espac"] + 1e-9)) + 1
    comp1 = r.B - 2 * c + 2 * p["gancho"]
    n2 = int(math.floor((r.B - 2 * c) / d["espac"] + 1e-9)) + 1
    ferros = [Ferro("N1", p["bitola_mm"], n1, comp1, f"principal c/ {p['espac'] * 100:g} cm"),
              Ferro("N2", d["bitola_mm"], n2, L - 2 * c, f"distribuição c/ {d['espac'] * 100:g} cm")]
    geom = dict(tipo="corrida", nome=sp.nome, B=r.B, h=r.h, c=c, L=L, ap=sp.ap, fck=sp.fck_MPa, principal=p, dist=d,
                n1=n1, n2=n2)
    return ElementoDetalhado(sp.nome, "sapata corrida", ferros, r.B * r.h * L, 2 * r.h * L,
                             [] if r.ok else ["sapata corrida não atende a todas as verificações"], geom)


def montar_prancha_corrida(r: ResultadoCorrida, papel: str = "A3", escala: int | None = None) -> dict:
    e = elemento_corrida(r)
    g = e.geometria
    p, W, H = pb.nova_prancha(papel)
    B, h, c, L = g["B"], g["h"], g["c"], g["L"]
    E = escala or pb.escolher_escala(max(B, 0.5 + h), 110.0, (10, 20, 25, 30, 50))
    k = 1000.0 / E
    # corte transversal
    cx, base = 100.0, 185.0
    x0 = cx - B * k / 2
    pb.retangulo(p, "CONTORNO", x0, base, x0 + B * k, base + h * k)
    pb.retangulo(p, "CONTORNO", cx - g["ap"] * k / 2, base + h * k, cx + g["ap"] * k / 2, base + h * k + 0.5 * k)
    pr = g["principal"]
    z1 = c + pr["bitola_mm"] / 2000
    gl = pr["gancho"] * k
    pb.polilinha(p, "ARMADURA", [(x0 + c * k, base + z1 * k + gl), (x0 + c * k, base + z1 * k),
                                 (x0 + (B - c) * k, base + z1 * k), (x0 + (B - c) * k, base + z1 * k + gl)])
    z2 = c + pr["bitola_mm"] / 1000 + g["dist"]["bitola_mm"] / 2000
    for i in range(g["n2"]):
        x = x0 + (c + i * g["dist"]["espac"]) * k
        if x <= x0 + (B - c) * k + 1e-6:
            pb.circulo(p, "ARMADURA", (x, base + z2 * k), max(g["dist"]["bitola_mm"] / 2000 * k, 0.5))
    pb.cota_h(p, x0, x0 + B * k, base - 6, pb.cm(B))
    pb.cota_v(p, base, base + h * k, x0 + B * k + 6, pb.cm(h))
    pb.texto(p, x0, base - 16, f"CORTE TRANSVERSAL  esc. 1:{E}", 3.0)
    pb.texto(p, x0, base + h * k + 0.5 * k + 6, e.rotulo("N1", f"N1 φ {pr['bitola_mm']:g} c/ {pr['espac'] * 100:g}  C={e.desenho[0].comp:.2f}"), 2.6)
    pb.texto(p, x0, base + h * k + 0.5 * k + 11, e.rotulo("N2", f"N2 φ {g['dist']['bitola_mm']:g} c/ {g['dist']['espac'] * 100:g}  C={e.desenho[1].comp:.2f}"), 2.6)
    # planta de um trecho de até 2 m
    Lp = min(L, 2.0)
    px0, py0 = 200.0, 175.0
    pb.retangulo(p, "CONTORNO", px0, py0, px0 + Lp * k, py0 + B * k)
    pb.retangulo(p, "CONTORNO", px0, py0 + (B - g["ap"]) * k / 2, px0 + Lp * k, py0 + (B + g["ap"]) * k / 2, tracejado=True)
    for i in range(int((Lp - 2 * c) / pr["espac"]) + 1):
        x = px0 + (c + i * pr["espac"]) * k
        pb.linha(p, "ARMADURA", (x, py0 + c * k), (x, py0 + (B - c) * k))
    for i in range(g["n2"]):
        y = py0 + (c + i * g["dist"]["espac"]) * k
        if y <= py0 + (B - c) * k + 1e-6:
            pb.linha(p, "ARMADURA", (px0 + c * k, y), (px0 + (Lp - c) * k, y), tracejado=True)
    pb.texto(p, px0, py0 - 10, f"PLANTA (trecho de {Lp:g} m)  esc. 1:{E}", 3.0)
    pb.quadro_ferros(p, e.ferros, 20.0, 118.0, "QUADRO DE FERROS (trecho de %g m)" % L, elem=e)
    pb.texto(p, 190, 100, f"Concreto fck = {g['fck']:g} MPa; cobrimento {c * 100:g} cm; cotas em cm.", 2.5)
    pb.texto(p, 190, 95, f"Sapata {'rígida' if r.rigida else 'flexível'}; N1 com ganchos verticais nas pontas.", 2.5)
    pb.carimbo(p, W, "EstrutCALC — Sapata corrida", [f"{e.nome}: B {pb.cm(B)} x h {pb.cm(h)} cm, L = {L:g} m"], E, papel)
    return pb.empacotar(p, E, papel, W, H, e.ferros)


def desenhar_corrida(fig, r: ResultadoCorrida) -> None:
    from matplotlib.patches import Rectangle

    from estrutcalc.core.desenho_utilizacao import desenhar_utilizacao
    ax = fig.add_subplot(1, 2, 1)
    sp = r.sapata
    ax.add_patch(Rectangle((0, 0), r.B, r.h, facecolor="#e9e4da", edgecolor="black"))
    ax.add_patch(Rectangle(((r.B - sp.ap) / 2, r.h), sp.ap, 0.4, facecolor="#bdb6a7", edgecolor="black"))
    ax.plot([sp.cobrimento, r.B - sp.cobrimento], [sp.cobrimento + 0.006] * 2, color="#c00000")
    ax.set_xlim(-0.1, r.B + 0.1)
    ax.set_ylim(-0.1, r.h + 0.55)
    ax.set_aspect("equal")
    ax.set_title(f"Corte: B {r.B * 100:g} × h {r.h * 100:g} cm ({'rígida' if r.rigida else 'flexível'}); "
                 f"φ{r.principal['bitola_mm']:g} c/{r.principal['espac'] * 100:g}", fontsize=8)
    desenhar_utilizacao(fig.add_subplot(1, 2, 2), r.utilizacao or {"(sem verificações)": 0.0})

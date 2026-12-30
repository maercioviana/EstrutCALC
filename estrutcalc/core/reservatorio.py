"""Reservatório retangular de concreto armado apoiado no solo, com tampa (água até a altura H). SI: m, N, N·m.
Paredes: balanço vertical engastado no fundo + faixas horizontais (momento de canto e tração) em três zonas de altura.
Fissuração: o ELS-W não está implementado; usa-se um limite prático de tensão no aço em serviço (informado)."""
import math
from dataclasses import dataclass, field

from estrutcalc.core import prancha_base as pb
from estrutcalc.core.calculo_laje import calcular_laje
from estrutcalc.core.detalhe_laje import detalhar_laje
from estrutcalc.core.ferro import ElementoDetalhado, Ferro, editavel
from estrutcalc.core.laje import Laje
from estrutcalc.design import sapata as s
from estrutcalc.design import servico as sv
from estrutcalc.design.check import Check
from estrutcalc.design.flexao import dimensionar_flexao, rho_min
from estrutcalc.design.fundacoes2 import barras_por_metro, cisalhamento_unidirecional
from estrutcalc.materials.aco import Aco
from estrutcalc.materials.concreto import Concreto

GAMMA_CONCRETO = 25e3
FOLGA = 0.20                  # borda livre acima do nível de água (m)


@dataclass
class Reservatorio:
    nome: str = "RES1"
    lx: float = 3.0               # dimensões internas (m)
    ly: float = 2.5
    H: float = 2.0                # altura de água (m)
    h_parede: float = 0.20
    h_fundo: float = 0.20
    h_tampa: float = 0.10
    q_tampa: float = 1500.0       # N/m²
    g_tampa: float = 500.0        # N/m², revestimento da tampa
    gamma_agua: float = 10e3      # N/m³
    sigma_adm_MPa: float = 0.15
    sigma_s_serv_MPa: float = 150.0   # limite prático da tensão no aço em serviço (mantido além do ELS-W)
    wk_lim_mm: float = 0.2            # abertura máxima de fissuras na parede (informada; de memória)
    fck_MPa: float = 30.0
    fyk_MPa: float = 500.0
    cobrimento: float = 0.03
    gamma_f: float = 1.4


@dataclass
class ResultadoReservatorio:
    res: Reservatorio
    d: float
    verticais: dict
    horizontais: list             # 3 zonas, de cima para baixo
    fundo: dict
    tampa_elem: ElementoDetalhado
    elem: ElementoDetalhado
    sigma_solo: float
    utilizacao: dict = field(default_factory=dict)
    checks_por_grupo: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return all(c.ok is not False for cs in self.checks_por_grupo.values() for c in cs)


def _flex(md, h, d, conc, aco):
    fl = dimensionar_flexao(md, 1.0, h, d, conc, aco)
    ad = next((x for x in fl if "adotada" in x.nome), None)
    if ad is None:
        raise ValueError("Seção insuficiente à flexão: aumente a espessura da parede.")
    return ad.resultado


def calcular_reservatorio(sp: Reservatorio) -> ResultadoReservatorio:
    if min(sp.lx, sp.ly, sp.H, sp.h_parede, sp.h_fundo, sp.h_tampa, sp.gamma_agua, sp.sigma_s_serv_MPa) <= 0:
        raise ValueError("Dimensões, peso da água e limite de tensão do aço devem ser maiores que zero.")
    conc, aco = Concreto(sp.fck_MPa), Aco("CA", sp.fyk_MPa)
    c, hp, gf = sp.cobrimento, sp.h_parede, sp.gamma_f
    d = hp - c - 0.01
    if d <= 0:
        raise ValueError("Espessura da parede insuficiente para o cobrimento.")
    sig_lim = sp.sigma_s_serv_MPa * 1e6
    gw, H = sp.gamma_agua, sp.H
    g, util = {}, {}
    ms = gw * H**3 / 6
    as_v_elu = _flex(gf * ms, hp, d, conc, aco)
    as_v_serv = ms / (0.9 * d * sig_lim)
    as_v = max(as_v_elu, as_v_serv)
    fi_v, esp_v = barras_por_metro(as_v, (8.0, 10.0, 12.5, 16.0, 20.0))
    a1v = math.pi * (fi_v / 1000) ** 2 / 4
    as_min = rho_min(sp.fck_MPa) * hp
    fi_m, esp_m = barras_por_metro(as_min, (6.3, 8.0, 10.0, 12.5), 0.08, 0.20)
    x2, i2 = sv.estadio2(1.0, d, a1v / esp_v, conc.ecs)
    ss_v = sv.tensao_aco(ms, d, x2, i2, conc.ecs)
    rho_v = sv.rho_ri(a1v, esp_v, c, fi_v / 1000, hp, x2)
    wk_v = sv.abertura_fissura(ss_v, fi_v / 1000, rho_v, conc.fct_m)["wk"]
    vd = gf * gw * (H - d) ** 2 / 2
    cz = cisalhamento_unidirecional(vd, d, 1.0, a1v / esp_v / d, sp.fck_MPa)
    g["Paredes — flexão vertical (balanço engastado no fundo)"] = [
        Check("Momento na base (serviço)", "M = γw·H³/6", {"H [m]": H}, ms, "N·m/m", s.ED_MEM),
        Check("Armadura vertical (ELU)", "dimensionar_flexao com γf·M", {}, as_v_elu, "m²/m", "NBR 6118:2023 17.2"),
        Check("Armadura vertical (tensão no aço em serviço)", "As = M/(0,9·d·σs,lim)", {"σs,lim [MPa]": sp.sigma_s_serv_MPa}, as_v_serv, "m²/m", s.ED_MEM),
        Check(f"Face interna: φ{fi_v:g} c/{esp_v * 100:g} cm", "máximo dos dois critérios", {"As adotada [cm²/m]": a1v / esp_v * 1e4},
              a1v / esp_v, "m²/m", s.ED_MEM, a1v / esp_v + 1e-12 >= as_v),
        Check(f"Face externa (mínima): φ{fi_m:g} c/{esp_m * 100:g} cm", "As,min = ρmin·h", {}, math.pi * (fi_m / 1000) ** 2 / 4 / esp_m, "m²/m", s.ED_MEM, True)]
    g["Paredes — fissuração (ELS-W) da face interna"] = [
        Check(f"Abertura de fissuras wk (limite {sp.wk_lim_mm:g} mm)", "ELS-W no estádio II com M = γw·H³/6", {"σs [MPa]": ss_v / 1e6, "ρri": rho_v},
              wk_v, "m", sv.ITEM, wk_v * 1000 <= sp.wk_lim_mm,
              "" if wk_v * 1000 <= sp.wk_lim_mm else "wk acima do limite: aumente a armadura (barras mais finas) ou a espessura.")]
    g["Paredes — cisalhamento"] = [Check("Cortante a d da base", "Vd = γf·γw·(H − d)²/2 ≤ VRd1", {"VRd1 [kN/m]": cz["vrd1"] / 1e3}, vd, "N/m", s.ED_MEM,
                                         cz["util"] <= 1.0, "" if cz["util"] <= 1.0 else "Cortante acima de VRd1: aumente a espessura da parede.")]
    util["Cisalhamento da parede"] = cz["util"]
    zonas = []
    gz = []
    for i in (1, 2, 3):                                    # de cima para baixo
        p_i = gw * H * i / 3
        melhor = 0.0
        for nome, Lw, Lp in (("parede lx", sp.lx, sp.ly), ("parede ly", sp.ly, sp.lx)):
            m_s = p_i * Lw**2 / 12
            n_s = p_i * Lp / 2
            as_elu = _flex(gf * m_s, hp, d, conc, aco) + 0.5 * gf * n_s / aco.fyd
            as_srv = (m_s / (0.9 * d) + 0.5 * n_s) / sig_lim
            melhor = max(melhor, as_elu, as_srv)
        fi, esp = barras_por_metro(melhor, (8.0, 10.0, 12.5, 16.0, 20.0))
        a1 = math.pi * (fi / 1000) ** 2 / 4
        zonas.append(dict(zona=i, bitola_mm=fi, espac=esp, as_efetivo=a1 / esp, altura=(H + FOLGA) / 3 if i > 1 else H / 3 + FOLGA))
        gz.append(Check(f"Zona {i} (pressão {p_i / 1e3:.1f} kPa): φ{fi:g} c/{esp * 100:g} cm em cada face",
                        "faixa horizontal: M = p·L²/12 (canto) + tração p·Lp/2 dividida nas duas faces; critérios ELU e serviço",
                        {"As por face [cm²/m]": a1 / esp * 1e4}, a1 / esp, "m²/m", s.ED_MEM, a1 / esp + 1e-12 >= melhor))
    g["Paredes — armadura horizontal por zonas"] = gz
    # fundo (apoiado no solo): armadura mínima nas duas faces
    hf = sp.h_fundo
    as_f = rho_min(sp.fck_MPa) * hf
    fi_f, esp_f = barras_por_metro(as_f, (6.3, 8.0, 10.0, 12.5), 0.08, 0.20)
    fundo = dict(bitola_mm=fi_f, espac=esp_f)
    lxe, lye = sp.lx + 2 * hp, sp.ly + 2 * hp
    pc = 2 * ((sp.lx + hp) + (sp.ly + hp))
    h_par = H + FOLGA
    peso = (gw * H * sp.lx * sp.ly + GAMMA_CONCRETO * (lxe * lye * hf + hp * h_par * pc + lxe * lye * sp.h_tampa))
    sig_solo = peso / (lxe * lye)
    ok_solo = sig_solo <= sp.sigma_adm_MPa * 1e6
    g["Fundo e solo"] = [
        Check(f"Fundo (apoiado no solo): malha dupla φ{fi_f:g} c/{esp_f * 100:g} cm", "armadura mínima ρmin·h em cada face (a laje apoia no solo)", {},
              math.pi * (fi_f / 1000) ** 2 / 4 / esp_f, "m²/m", s.ED_MEM, True),
        Check("Tensão no solo", "σ = (água + peso do concreto)/área externa ≤ σadm", {"σadm [MPa]": sp.sigma_adm_MPa}, sig_solo / 1e6, "MPa", s.ED_MEM,
              ok_solo, "" if ok_solo else "Tensão do solo acima da admissível.")]
    util["Tensão no solo"] = sig_solo / (sp.sigma_adm_MPa * 1e6)
    # tampa: laje apoiada nas paredes
    rl = calcular_laje(Laje(nome=f"{sp.nome} tampa", lx=sp.lx + hp, ly=sp.ly + hp, h=sp.h_tampa, g_adicional=sp.g_tampa, q=sp.q_tampa,
                            fck_MPa=sp.fck_MPa))
    tampa = detalhar_laje(rl)
    for gn, cs in rl.checks_por_grupo.items():
        g[f"Tampa — {gn}"] = cs
    # ferros
    ferros = []
    pos = 0

    def add(fi, n, comp, desc, pref="R"):
        nonlocal pos
        pos += 1
        ferros.append(Ferro(f"{pref}{pos}", fi, int(n), comp, desc))

    n_v = int(math.floor(pc / esp_v + 1e-9)) + 1
    add(fi_v, n_v, h_par + hf - 2 * c + 40 * fi_v / 1000, f"vertical face interna c/ {esp_v * 100:g} cm")
    add(fi_m, int(math.floor(pc / esp_m + 1e-9)) + 1, h_par + hf - 2 * c, f"vertical face externa c/ {esp_m * 100:g} cm")
    for z in zonas:
        n_f = int(math.floor(z["altura"] / z["espac"] + 1e-9)) + 1
        add(z["bitola_mm"], 2 * n_f, pc + 50 * z["bitola_mm"] / 1000, f"horizontal zona {z['zona']} (2 faces) c/ {z['espac'] * 100:g} cm")
    add(fi_f, 2 * (int(math.floor((lye - 2 * c) / esp_f + 1e-9)) + 1), lxe - 2 * c, f"fundo x (2 faces) c/ {esp_f * 100:g} cm")
    add(fi_f, 2 * (int(math.floor((lxe - 2 * c) / esp_f + 1e-9)) + 1), lye - 2 * c, f"fundo y (2 faces) c/ {esp_f * 100:g} cm")
    for f in tampa.ferros:
        ferros.append(Ferro(f"T-{f.pos}", f.bitola_mm, f.n, f.comp, f"tampa {f.descricao}"))
    concreto = pc * h_par * hp + lxe * lye * hf + tampa.concreto_m3
    forma = (2 * (lxe + lye) * h_par + 2 * (sp.lx + sp.ly) * h_par) + 2 * (lxe + lye) * hf + tampa.forma_m2
    geom = dict(tipo="reservatorio", nome=sp.nome, res=sp, d=d, pc=pc, h_par=h_par, lxe=lxe, lye=lye, zonas=zonas, v=(fi_v, esp_v), fundo=fundo)
    elem = ElementoDetalhado(sp.nome, "reservatório", ferros, concreto, forma, [], geom)
    res = ResultadoReservatorio(sp, d, dict(bitola_mm=fi_v, espac=esp_v, face_ext=(fi_m, esp_m)), zonas, fundo, tampa, elem, sig_solo, util, g)
    if not res.ok:
        elem.avisos.append("reservatório não atende a todas as verificações")
    return res


@editavel
def elemento_reservatorio(r: ResultadoReservatorio) -> ElementoDetalhado:
    return r.elem


def montar_prancha_reservatorio(r: ResultadoReservatorio, papel: str = "A3", escala: int | None = None) -> dict:
    e = elemento_reservatorio(r)
    g = e.geometria
    sp = r.res
    p, W, H = pb.nova_prancha(papel)
    lxe, h_par, hp, hf, c = g["lxe"], g["h_par"], sp.h_parede, sp.h_fundo, sp.cobrimento
    E = escala or pb.escolher_escala(max(lxe, (h_par + hf) * 1.6), 110.0, (20, 25, 30, 50, 75, 100))
    k = 1000.0 / E
    x0, y0 = 40.0, 150.0
    ht = h_par + hf
    pb.polilinha(p, "CONTORNO", [(x0, y0 + ht * k), (x0, y0), (x0 + lxe * k, y0), (x0 + lxe * k, y0 + ht * k)])
    pb.polilinha(p, "CONTORNO", [(x0 + hp * k, y0 + ht * k), (x0 + hp * k, y0 + hf * k), (x0 + (lxe - hp) * k, y0 + hf * k), (x0 + (lxe - hp) * k, y0 + ht * k)])
    pb.linha(p, "CONTORNO", (x0, y0 + ht * k), (x0 + hp * k, y0 + ht * k))
    pb.linha(p, "CONTORNO", (x0 + (lxe - hp) * k, y0 + ht * k), (x0 + lxe * k, y0 + ht * k))
    pb.linha(p, "EIXOS", (x0 + hp * k, y0 + (hf + sp.H) * k), (x0 + (lxe - hp) * k, y0 + (hf + sp.H) * k), tracejado=True)
    pb.texto(p, x0 + hp * k + 2, y0 + (hf + sp.H) * k + 1.5, "N.A.", 2.5)
    for xv, lado in ((x0 + (hp - c) * k, "int"), (x0 + (lxe - hp + c) * k, "int"), (x0 + c * k, "ext"), (x0 + (lxe - c) * k, "ext")):
        pb.polilinha(p, "ARMADURA", [(xv, y0 + (ht - c) * k), (xv, y0 + c * k)], tracejado=(lado == "ext"))
    for f in range(1, 3):
        pb.linha(p, "ARMADURA", (x0 + c * k, y0 + (c + 0.008 * f) * k), (x0 + (lxe - c) * k, y0 + (c + 0.008 * f) * k))
    for z in g["zonas"]:
        yz = y0 + (hf + sp.H * (3 - z["zona"] + 0.5) / 3) * k
        for xv in (x0 + (hp - c) * k + 1.2, x0 + (lxe - hp + c) * k - 1.2, x0 + c * k + 1.2, x0 + (lxe - c) * k - 1.2):
            pb.circulo(p, "ARMADURA", (xv, yz), max(z["bitola_mm"] / 2000 * k, 0.6))
    pb.cota_h(p, x0, x0 + lxe * k, y0 - 8, pb.cm(lxe))
    pb.cota_v(p, y0, y0 + ht * k, x0 + lxe * k + 8, pb.cm(ht))
    pb.texto(p, x0, y0 - 18, f"CORTE  esc. 1:{E}  (água H = {pb.cm(sp.H)} cm; paredes {pb.cm(hp)} cm; fundo {pb.cm(hf)} cm)", 2.8)
    # planta esquemática
    px0, py0 = 230.0, 160.0
    kp = k
    lye = g["lye"]
    wmax = min(lxe * kp, 150.0)
    pb.retangulo(p, "CONTORNO", px0, py0, px0 + wmax, py0 + lye * kp)
    pb.retangulo(p, "CONTORNO", px0 + hp * kp, py0 + hp * kp, px0 + wmax - hp * kp, py0 + (lye - hp) * kp)
    pb.retangulo(p, "ARMADURA", px0 + c * kp, py0 + c * kp, px0 + wmax - c * kp, py0 + (lye - c) * kp, tracejado=True)
    pb.retangulo(p, "ARMADURA", px0 + (hp - c) * kp, py0 + (hp - c) * kp, px0 + wmax - (hp - c) * kp, py0 + (lye - hp + c) * kp)
    pb.texto(p, px0, py0 - 8, f"PLANTA (esquema)  esc. 1:{E}", 2.8)
    # lista de ferros em texto + quadro
    nlin = len(e.desenho)
    for i, f in enumerate(e.desenho):
        pb.texto(p, 20, 112 - 3.6 * i, e.rotulo(f.pos, f"{f.pos}  {f.n} φ {f.bitola_mm:g}  C={f.comp:.2f}  ({f.descricao})"), 2.0)
    pb.quadro_ferros(p, e.ferros, 190.0, 125.0 if nlin <= 8 else 140.0, "QUADRO DE FERROS (CA-50)", elem=e)
    pb.carimbo(p, W, "EstrutCALC — Reservatório", [f"{e.nome}: {sp.lx:g} x {sp.ly:g} m, H = {sp.H:g} m"], E, papel)
    return pb.empacotar(p, E, papel, W, H, e.ferros)


def desenhar_reservatorio(fig, r: ResultadoReservatorio) -> None:
    from matplotlib.patches import Rectangle

    from estrutcalc.core.desenho_utilizacao import desenhar_utilizacao
    sp = r.res
    ax = fig.add_subplot(1, 2, 1)
    lxe = sp.lx + 2 * sp.h_parede
    ax.add_patch(Rectangle((0, 0), lxe, sp.h_fundo + sp.H + FOLGA, facecolor="#e9e4da", edgecolor="black"))
    ax.add_patch(Rectangle((sp.h_parede, sp.h_fundo), sp.lx, sp.H, facecolor="#cfe3f5", edgecolor="#005a9c"))
    ax.set_xlim(-0.2, lxe + 0.2)
    ax.set_ylim(-0.2, sp.h_fundo + sp.H + FOLGA + 0.3)
    ax.set_aspect("equal")
    ax.set_title(f"Reservatório {sp.lx:g}×{sp.ly:g}×{sp.H:g} m (corte); volume {sp.lx * sp.ly * sp.H:.1f} m³", fontsize=8)
    desenhar_utilizacao(fig.add_subplot(1, 2, 2), r.utilizacao or {"(sem verificações)": 0.0})

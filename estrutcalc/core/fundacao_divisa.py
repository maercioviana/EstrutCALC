"""Sapata de divisa com viga de equilíbrio (alavanca) e sapata interna. SI: m, N, N·m.
Eixo x perpendicular à divisa (a partir dela), y ao longo da divisa. O pilar de divisa tem a face na divisa."""
from dataclasses import dataclass, field

from estrutcalc.core import prancha_base as pb
from estrutcalc.core.calculo import COBRIMENTO_CM, d_estimado
from estrutcalc.core.calculo_sapata import ResultadoSapata, calcular_sapata
from estrutcalc.core.detalhe_viga import _escolher_longitudinal, _estribos, detalhar_viga
from estrutcalc.core.elemento_sapata import elemento_sapata
from estrutcalc.core.ferro import ElementoDetalhado, Ferro, editavel
from estrutcalc.core.sapata import Sapata
from estrutcalc.design import sapata as s
from estrutcalc.design.check import Check
from estrutcalc.design.cisalhamento import dimensionar_cisalhamento
from estrutcalc.design.flexao import dimensionar_flexao
from estrutcalc.materials.aco import Aco
from estrutcalc.materials.concreto import Concreto


@dataclass
class SapataDivisa:
    nome: str = "SD1"
    n1k: float = 500e3        # pilar de divisa (N)
    n2k: float = 900e3        # pilar interno (N)
    ap1: float = 0.30         # pilar de divisa, dimensão perpendicular à divisa (m)
    bp1: float = 0.30         # ao longo da divisa
    ap2: float = 0.30
    bp2: float = 0.30
    dist: float = 4.0         # distância entre os eixos dos pilares (m), perpendicular à divisa
    alivio: float = 0.5       # fração do alívio ΔN considerada no pilar interno (0 a 1)
    bv: float = 0.25          # largura da viga de equilíbrio (m)
    hv: float = 0.0           # altura da viga (m); 0 = automática
    sigma_adm_MPa: float = 0.25
    prof: float = 1.5
    gamma_solo: float = 18e3
    fck_MPa: float = 25.0
    fyk_MPa: float = 500.0
    cobrimento: float = 0.04
    gamma_f: float = 1.4


@dataclass
class ResultadoDivisa:
    sapata: SapataDivisa
    B1: float                 # dimensão perpendicular à divisa
    A1: float                 # ao longo da divisa
    e: float
    r1: float
    delta_n: float
    s1: ResultadoSapata
    s2: ResultadoSapata
    hv: float
    dv: float
    md: float
    vd: float
    viga: ElementoDetalhado
    utilizacao: dict = field(default_factory=dict)
    checks_por_grupo: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return all(c.ok is not False for cs in self.checks_por_grupo.values() for c in cs)


def _sap(sp, nk, A, B, ap, bp, nome):
    return Sapata(nome=nome, A=A, B=B, ap=ap, bp=bp, nk=nk, sigma_adm_MPa=sp.sigma_adm_MPa, prof=sp.prof,
                  gamma_solo=sp.gamma_solo, fck_MPa=sp.fck_MPa, fyk_MPa=sp.fyk_MPa, cobrimento=sp.cobrimento, gamma_f=sp.gamma_f)


def calcular_divisa(sp: SapataDivisa) -> ResultadoDivisa:
    if min(sp.n1k, sp.n2k, sp.ap1, sp.bp1, sp.bv) <= 0 or not 0 <= sp.alivio <= 1:
        raise ValueError("Cargas, pilares e viga devem ser positivos e o alívio deve estar entre 0 e 1.")
    sig = sp.sigma_adm_MPa * 1e6
    conc, aco = Concreto(sp.fck_MPa), Aco("CA", sp.fyk_MPa)
    escolhido = None
    B1 = max(0.60, s.arredondar_5cm(sp.ap1 + 0.20))
    for _ in range(80):
        e = (B1 - sp.ap1) / 2
        if e >= sp.dist - sp.ap2:
            break
        r1 = sp.n1k * sp.dist / (sp.dist - e)
        A1 = max(B1, s.arredondar_5cm(r1 * 1.05 / (sig * B1)), sp.bp1 + 0.20)
        if A1 <= 2.0 * B1 + 1e-9:
            try:
                res1 = calcular_sapata(_sap(sp, r1, B1, A1, sp.ap1, sp.bp1, f"{sp.nome} (divisa)"))
            except ValueError:
                res1 = None
            if res1 is not None and res1.ok:
                escolhido = (B1, A1, e, r1, res1)
                break
        B1 = round(B1 + 0.05, 2)
    if escolhido is None:
        raise ValueError("Não foi possível dimensionar a sapata de divisa com os dados informados (carga alta ou distância curta).")
    B1, A1, e, r1, res1 = escolhido
    dn = r1 - sp.n1k
    n2_ef = sp.n2k - sp.alivio * dn
    if n2_ef <= 0:
        raise ValueError("O alívio no pilar interno anula a carga dele: a sapata de divisa não é viável com estes dados.")
    res2 = calcular_sapata(_sap(sp, n2_ef, 0.0, 0.0, sp.ap2, sp.bp2, f"{sp.nome} (interna)"))

    # viga de equilíbrio: M = N1·e (tração em cima), V = N1 (de x = 0 a e)
    md, vd = sp.gamma_f * sp.n1k * e, sp.gamma_f * sp.n1k
    c = sp.cobrimento
    hv = sp.hv or 0.50
    for _ in range(60):
        dv = d_estimado(hv, "II")
        fl = dimensionar_flexao(md, sp.bv, hv, dv, conc, aco)
        cz = dimensionar_cisalhamento(vd, sp.bv, dv, conc, aco)
        ad_f = next((x for x in fl if "adotada" in x.nome), None)
        ad_c = next((x for x in cz if "adotada" in x.nome), None)
        if sp.hv:
            break
        if ad_f is not None and ad_c is not None:
            try:
                _estribos(ad_c.resultado, dv, sp.bv, hv, c, sp.dist)
                break
            except ValueError:
                pass
        hv = round(hv + 0.05, 2)
    else:
        raise ValueError("Não foi possível dimensionar a viga de equilíbrio.")
    if ad_f is None or ad_c is None:
        raise ValueError("Viga de equilíbrio insuficiente: aumente a altura (ou deixe automática).")
    base = detalhar_viga(f"{sp.nome} viga", sp.bv, hv, dv, c, sp.dist, [e, sp.dist], 0.0, 0.0, ad_c.resultado, sp.fck_MPa, sp.fyk_MPa)
    as_min_p = next(x.resultado for x in dimensionar_flexao(0.0, sp.bv, hv, dv, conc, aco) if "adotada" in x.nome)
    base = detalhar_viga(f"{sp.nome} viga", sp.bv, hv, dv, c, sp.dist, [e, sp.dist], as_min_p, 0.0, ad_c.resultado, sp.fck_MPa, sp.fyk_MPa)
    top = _escolher_longitudinal(ad_f.resultado, sp.bv, c, base.geometria["estribo"]["bitola_mm"])
    comp_top = sp.dist - 2 * c + 2 * 12 * top["bitola_mm"] / 1000
    ferros = [Ferro("N1", top["bitola_mm"], top["n"], comp_top, "armadura negativa (superior), todo o comprimento")]
    for f in base.ferros:
        ferros.append(Ferro(f"N{len(ferros) + 1}", f.bitola_mm, f.n, f.comp, f.descricao))
    avisos = list(base.avisos)
    if top["camadas"] == 2:
        avisos.append("armadura negativa da viga em duas camadas: confira o d adotado.")
    viga = ElementoDetalhado(f"{sp.nome} viga", "viga de equilíbrio", ferros, sp.bv * hv * sp.dist, (sp.bv + 2 * hv) * sp.dist, avisos,
                             dict(base.geometria, tipo="viga_eq", top=top, e=e, hv=hv, dv=dv))

    g = {"Equilíbrio (alavanca)": [
        Check("Excentricidade do pilar de divisa", "e = (B1 − ap1)/2", {"B1 [m]": B1, "A1 [m]": A1}, e, "m", s.ED_MEM),
        Check("Reação da sapata de divisa", "R1 = N1·dist/(dist − e)", {"dist [m]": sp.dist}, r1, "N", s.ED_MEM),
        Check("Alívio no pilar interno ΔN", "ΔN = R1 − N1 (considerado: alívio × ΔN)", {"alívio": sp.alivio}, dn, "N", s.ED_MEM),
        Check("Carga na sapata interna", "N2 − alívio·ΔN", {}, n2_ef, "N", s.ED_MEM, n2_ef > 0)]}
    for rot, res in (("Sapata de divisa", res1), ("Sapata interna", res2)):
        for gnome, cs in res.checks_por_grupo.items():
            g[f"{rot} — {gnome}"] = cs
    gv = [Check(f"Viga de equilíbrio {sp.bv * 100:g}×{hv * 100:g} cm: momento", "Md = γf·N1·e (tração em cima)", {}, md, "N·m", s.ED_MEM),
          Check("Cortante de cálculo", "Vd = γf·N1", {}, vd, "N", s.ED_MEM)]
    gv += [Check(f"Flexão: {x.nome}", x.formula, x.valores, x.resultado, x.unidade, x.item_norma, x.ok, x.mensagem)
           for x in fl if "calculada" in x.nome or "x/d" in x.nome]
    gv += [Check(f"Cisalhamento: {x.nome}", x.formula, x.valores, x.resultado, x.unidade, x.item_norma, x.ok, x.mensagem)
           for x in cz if "VRd2" in x.nome or "adotada" in x.nome]
    g["Viga de equilíbrio"] = gv
    util = {f"Divisa: {k}": v for k, v in res1.utilizacao.items()}
    util.update({f"Interna: {k}": v for k, v in res2.utilizacao.items()})
    return ResultadoDivisa(sp, B1, A1, e, r1, dn, res1, res2, hv, dv, md, vd, viga, util, g)


@editavel
def elemento_divisa(r: ResultadoDivisa) -> ElementoDetalhado:
    e1, e2 = elemento_sapata(r.s1), elemento_sapata(r.s2)
    ferros = []
    for pref, el in (("D", e1), ("I", e2), ("V", r.viga)):
        for f in el.ferros:
            ferros.append(Ferro(f"{pref}-{f.pos}", f.bitola_mm, f.n, f.comp, f"{el.nome}: {f.descricao}" if f.descricao else el.nome))
    geom = dict(tipo="divisa", nome=r.sapata.nome, r=r)
    return ElementoDetalhado(r.sapata.nome, "sapata de divisa", ferros, e1.concreto_m3 + e2.concreto_m3 + r.viga.concreto_m3,
                             e1.forma_m2 + e2.forma_m2 + r.viga.forma_m2, e1.avisos + e2.avisos + r.viga.avisos, geom)


def montar_prancha_divisa(r: ResultadoDivisa, papel: str = "A3", escala: int | None = None) -> dict:
    sp = r.sapata
    e = elemento_divisa(r)
    p, W, H = pb.nova_prancha(papel)
    ext = r.B1 + sp.dist - sp.ap1 / 2 + max(r.s2.A, r.s2.B) / 2 + 0.2
    E = escala or pb.escolher_escala(ext, 300.0, (20, 25, 30, 50, 75, 100))
    k = 1000.0 / E
    x0, yc = 40.0, 215.0
    pb.linha(p, "EIXOS", (x0, yc - 45), (x0, yc + 45), tracejado=True)
    pb.texto(p, x0 - 3, yc + 47, "DIVISA", 2.5)
    pb.retangulo(p, "CONTORNO", x0, yc - r.A1 * k / 2, x0 + r.B1 * k, yc + r.A1 * k / 2)
    pb.retangulo(p, "CONTORNO", x0, yc - sp.bp1 * k / 2, x0 + sp.ap1 * k, yc + sp.bp1 * k / 2, tracejado=True)
    xp2 = x0 + (sp.ap1 / 2 + sp.dist) * k
    pb.retangulo(p, "CONTORNO", xp2 - r.s2.A * k / 2, yc - r.s2.B * k / 2, xp2 + r.s2.A * k / 2, yc + r.s2.B * k / 2)
    pb.retangulo(p, "CONTORNO", xp2 - sp.ap2 * k / 2, yc - sp.bp2 * k / 2, xp2 + sp.ap2 * k / 2, yc + sp.bp2 * k / 2, tracejado=True)
    pb.retangulo(p, "CONTORNO", x0 + r.B1 * k, yc - sp.bv * k / 2, xp2 - r.s2.A * k / 2, yc + sp.bv * k / 2)
    for sap, xc, A_, B_ in ((r.s1, x0 + r.B1 * k / 2, r.B1, r.A1), (r.s2, xp2, r.s2.A, r.s2.B)):
        c = sap.sapata.cobrimento
        for i in range(sap.armadura_x["n"]):
            y = yc - B_ * k / 2 + (c + i * sap.armadura_x["espac"]) * k
            pb.linha(p, "ARMADURA", (xc - A_ * k / 2 + c * k, y), (xc + A_ * k / 2 - c * k, y))
        for i in range(sap.armadura_y["n"]):
            x = xc - A_ * k / 2 + (c + i * sap.armadura_y["espac"]) * k
            pb.linha(p, "ARMADURA", (x, yc - B_ * k / 2 + c * k), (x, yc + B_ * k / 2 - c * k), tracejado=True)
    pb.cota_h(p, x0, x0 + sp.ap1 * k / 2 + sp.dist * k, yc - r.A1 * k / 2 - 12, pb.cm(sp.dist + sp.ap1 / 2))
    pb.texto(p, x0, yc - r.A1 * k / 2 - 24, f"PLANTA  esc. 1:{E}  (viga de equilíbrio {pb.cm(sp.bv)} x {pb.cm(r.hv)} cm)", 3.0)
    for i, f in enumerate(e.desenho):
        pb.texto(p, 20, 150 - 4.2 * i, e.rotulo(f.pos, f"{f.pos}  {f.n} φ {f.bitola_mm:g}  C={f.comp:.2f}  ({f.descricao})"), 2.2)
    pb.quadro_ferros(p, e.ferros, 190.0, 125.0, "QUADRO DE FERROS (CA-50)", elem=e)
    pb.carimbo(p, W, "EstrutCALC — Sapata de divisa",
               [f"{sp.nome}: D {pb.cm(r.B1)}x{pb.cm(r.A1)} / I {pb.cm(r.s2.A)}x{pb.cm(r.s2.B)} cm, viga {pb.cm(sp.bv)}x{pb.cm(r.hv)} cm"], E, papel)
    return pb.empacotar(p, E, papel, W, H, e.ferros)


def desenhar_divisa(fig, r: ResultadoDivisa) -> None:
    from matplotlib.patches import Rectangle

    from estrutcalc.core.desenho_utilizacao import desenhar_utilizacao
    sp = r.sapata
    ax = fig.add_subplot(1, 2, 1)
    ax.axvline(0, color="red", lw=1.5)
    ax.add_patch(Rectangle((0, -r.A1 / 2), r.B1, r.A1, facecolor="#e9e4da", edgecolor="black"))
    ax.add_patch(Rectangle((0, -sp.bp1 / 2), sp.ap1, sp.bp1, facecolor="#bdb6a7", edgecolor="black"))
    xp2 = sp.ap1 / 2 + sp.dist
    ax.add_patch(Rectangle((xp2 - r.s2.A / 2, -r.s2.B / 2), r.s2.A, r.s2.B, facecolor="#e9e4da", edgecolor="black"))
    ax.add_patch(Rectangle((xp2 - sp.ap2 / 2, -sp.bp2 / 2), sp.ap2, sp.bp2, facecolor="#bdb6a7", edgecolor="black"))
    ax.add_patch(Rectangle((r.B1, -sp.bv / 2), xp2 - r.s2.A / 2 - r.B1, sp.bv, facecolor="#cfd8e3", edgecolor="#005a9c"))
    ax.set_xlim(-0.3, xp2 + r.s2.A / 2 + 0.3)
    ax.set_ylim(-max(r.A1, r.s2.B) / 2 - 0.2, max(r.A1, r.s2.B) / 2 + 0.2)
    ax.set_aspect("equal")
    ax.set_title(f"Divisa {r.B1 * 100:g}×{r.A1 * 100:g} + viga {sp.bv * 100:g}×{r.hv * 100:g} + interna {r.s2.A * 100:g}×{r.s2.B * 100:g} cm",
                 fontsize=8)
    desenhar_utilizacao(fig.add_subplot(1, 2, 2), r.utilizacao or {"(sem verificações)": 0.0})


__all__ = ["COBRIMENTO_CM"]

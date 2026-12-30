"""Detalhamento e planta de armação de laje maciça (NBR 6118, valores de memória). SI: m."""
import math

from estrutcalc.core import prancha_base as pb
from estrutcalc.core.calculo_laje import COBRIMENTO_LAJE_CM, ResultadoLajeCalc
from estrutcalc.core.ferro import ElementoDetalhado, Ferro, editavel

ANCORAGEM_APOIO = 0.10          # m, trecho da negativa dentro do apoio (de memória)
ROT_BORDA = {"x0": "borda x=0", "x1": "borda x=lx", "y0": "borda y=0", "y1": "borda y=ly"}


def _n_barras(lado: float, s_cm: float, c: float) -> int:
    return int(math.floor((lado - 2 * c) / (s_cm / 100) + 1e-9)) + 1


@editavel
def detalhar_laje(r: ResultadoLajeCalc) -> ElementoDetalhado:
    l = r.laje
    if not r.armaduras:
        raise ValueError("A laje não tem armadura adotada para detalhar (verifique os avisos do cálculo).")
    c = COBRIMENTO_LAJE_CM[l.classe] / 100
    ferros, neg = [], []
    pos = 0
    if "x_pos" in r.armaduras:
        phi, s = r.armaduras["x_pos"]
        pos += 1
        ferros.append(Ferro(f"N{pos}", phi, _n_barras(l.ly, s, c), l.lx - 2 * c, f"positiva x, c/ {s:g} cm"))
    if "y_pos" in r.armaduras:
        phi, s = r.armaduras["y_pos"]
        pos += 1
        ferros.append(Ferro(f"N{pos}", phi, _n_barras(l.lx, s, c), l.ly - 2 * c, f"positiva y, c/ {s:g} cm"))
    for chave, (phi, s) in r.armaduras.items():
        if not chave.startswith("neg_"):
            continue
        borda = chave[4:]
        perp, ao_longo = (l.lx, l.ly) if borda in ("x0", "x1") else (l.ly, l.lx)
        comp = 0.25 * perp + ANCORAGEM_APOIO + max(l.h - 2 * c, 0.0)
        pos += 1
        ferros.append(Ferro(f"N{pos}", phi, _n_barras(ao_longo, s, c), comp, f"negativa {borda}, c/ {s:g} cm"))
        neg.append(dict(borda=borda, phi=phi, s=s, comp=comp, pos=f"N{pos}"))
    geom = dict(tipo="laje", nome=l.nome, lx=l.lx, ly=l.ly, h=l.h, c=c, fck=l.fck_MPa, armaduras=dict(r.armaduras), neg=neg)
    return ElementoDetalhado(l.nome, "laje", ferros, l.lx * l.ly * l.h, l.lx * l.ly, [], geom)


def montar_prancha_laje(elem: ElementoDetalhado, papel: str = "A3", escala: int | None = None) -> dict:
    g = elem.geometria
    if g.get("tipo") != "laje":
        raise ValueError("O elemento não é uma laje detalhada.")
    p, W, H = pb.nova_prancha(papel)
    lx, ly, c = g["lx"], g["ly"], g["c"]
    E = escala or pb.escolher_escala(max(lx * 100 / 330, ly), 100.0, (20, 25, 30, 50, 75, 100, 150, 200))
    k = 1000.0 / E
    x0, y0 = 40.0, 150.0   # ly·k ≤ 100 mm: a planta cabe acima do quadro de ferros
    pb.retangulo(p, "CONTORNO", x0, y0, x0 + lx * k, y0 + ly * k)
    pos = {f.pos: f for f in elem.desenho}
    f_x = next((f for f in elem.desenho if f.descricao.startswith("positiva x")), None)
    f_y = next((f for f in elem.desenho if f.descricao.startswith("positiva y")), None)
    if f_x is not None:
        s = g["armaduras"]["x_pos"][1] / 100
        for i in range(f_x.n):
            y = y0 + (c + i * s) * k
            pb.linha(p, "ARMADURA", (x0 + c * k, y), (x0 + (lx - c) * k, y))
        pb.texto(p, x0, y0 + ly * k + 8, elem.rotulo(f_x.pos, f"{f_x.pos}  {f_x.n} φ {f_x.bitola_mm:g} c/ {s * 100:g}  C={f_x.comp:.2f}"), 2.6)
    if f_y is not None:
        s = g["armaduras"]["y_pos"][1] / 100
        for i in range(f_y.n):
            x = x0 + (c + i * s) * k
            pb.linha(p, "ARMADURA", (x, y0 + c * k), (x, y0 + (ly - c) * k), tracejado=True)
        pb.texto(p, x0, y0 + ly * k + 13, elem.rotulo(f_y.pos, f"{f_y.pos}  {f_y.n} φ {f_y.bitola_mm:g} c/ {s * 100:g}  C={f_y.comp:.2f} (tracejado)"), 2.6)
    for i, n in enumerate(g["neg"]):
        f = pos[n["pos"]]
        s = n["s"] / 100
        b = n["borda"]
        ext = 0.25 * (lx if b in ("x0", "x1") else ly) + ANCORAGEM_APOIO
        if b in ("x0", "x1"):
            for j in range(f.n):
                y = y0 + (c + j * s) * k
                xa = x0 - ANCORAGEM_APOIO * k if b == "x0" else x0 + (lx - ext + ANCORAGEM_APOIO) * k
                xb = x0 + (ext - ANCORAGEM_APOIO) * k if b == "x0" else x0 + (lx + ANCORAGEM_APOIO) * k
                pb.linha(p, "ARMADURA", (xa, y + 1.0), (xb, y + 1.0))
        else:
            for j in range(f.n):
                x = x0 + (c + j * s) * k
                ya = y0 - ANCORAGEM_APOIO * k if b == "y0" else y0 + (ly - ext + ANCORAGEM_APOIO) * k
                yb = y0 + (ext - ANCORAGEM_APOIO) * k if b == "y0" else y0 + (ly + ANCORAGEM_APOIO) * k
                pb.linha(p, "ARMADURA", (x + 1.0, ya), (x + 1.0, yb))
        pb.texto(p, x0, y0 + ly * k + 18 + 5 * i,
                 elem.rotulo(f.pos, f"{f.pos}  {f.n} φ {f.bitola_mm:g} c/ {n['s']:g}  C={f.comp:.2f} ({ROT_BORDA[b]})"), 2.6)
    pb.cota_h(p, x0, x0 + lx * k, y0 - 8, pb.cm(lx))
    pb.cota_v(p, y0, y0 + ly * k, x0 + lx * k + 8, pb.cm(ly))
    pb.texto(p, x0, y0 - 18, f"PLANTA DE ARMAÇÃO  esc. 1:{E}", 3.0)
    pb.quadro_ferros(p, elem.ferros, 20.0, 110.0, "QUADRO DE FERROS (CA-50)", elem=elem)
    pb.texto(p, 190, 100, f"Concreto fck = {g['fck']:g} MPa; h = {pb.cm(g['h'])} cm; cobrimento {c * 100:g} cm; cotas em cm.", 2.5)
    pb.texto(p, 190, 95, "Negativas: 0,25·vão + 10 cm de apoio + gancho; positivas retas entre os cobrimentos.", 2.5)
    pb.carimbo(p, W, "EstrutCALC — Laje", [f"{elem.nome}: {lx:g} x {ly:g} m, h = {pb.cm(g['h'])} cm"], E, papel)
    return pb.empacotar(p, E, papel, W, H, elem.ferros)

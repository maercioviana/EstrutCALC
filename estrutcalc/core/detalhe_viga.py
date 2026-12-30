"""Detalhamento e prancha de viga (NBR 6118, valores de memória). SI: m."""
import math

from estrutcalc.core import prancha_base as pb
from estrutcalc.core.ferro import ElementoDetalhado, Ferro, editavel
from estrutcalc.design.sapata import ED_MEM  # noqa: F401  (etiqueta de memória, usada no ledger)

BITOLAS_LONG = (10.0, 12.5, 16.0, 20.0, 25.0)
BITOLAS_ESTRIBO = (5.0, 6.3, 8.0, 10.0)
PORTA_ESTRIBO_MM = 6.3
EV_MIN = 0.02
DMAX_BRITA = 0.019


def _ev(phi_mm: float) -> float:
    return max(EV_MIN, phi_mm / 1000, 1.2 * DMAX_BRITA)


def _escolher_longitudinal(as_nec: float, b: float, c: float, phi_t_mm: float) -> dict:
    """Menor massa que cobre as_nec com até 2 camadas; espaçamento livre ≥ máx(2 cm; φ; 1,2·19 mm)."""
    util = b - 2 * (c + phi_t_mm / 1000)
    melhor = None
    for fi in BITOLAS_LONG:
        a1 = math.pi * (fi / 1000) ** 2 / 4
        ev = _ev(fi)
        nmax = int((util + ev) / (fi / 1000 + ev) + 1e-9)
        if nmax < 2:
            continue
        n = max(2, math.ceil(as_nec / a1 - 1e-9))
        camadas = math.ceil(n / nmax)
        if camadas > 2:
            continue
        chave = (n * a1, camadas, fi)
        if melhor is None or chave < melhor[0]:
            melhor = (chave, dict(bitola_mm=fi, n=n, camadas=camadas, nmax=nmax, a_efetiva=n * a1, ev=ev))
    if melhor is None:
        raise ValueError("A armadura não cabe em duas camadas: aumente a largura ou a altura da viga.")
    return melhor[1]


def _estribos(asw_s: float, d: float, b: float, h: float, c: float, L: float) -> dict:
    s_max = min(0.6 * d, 0.30)
    for fi in BITOLAS_ESTRIBO:
        a_est = 2 * math.pi * (fi / 1000) ** 2 / 4
        s_calc = a_est / asw_s if asw_s > 0 else s_max
        s = math.floor(min(s_calc, s_max) * 200 + 1e-9) / 200
        if s >= 0.07:
            comp = 2 * ((b - 2 * c) + (h - 2 * c)) + 2 * max(8 * fi / 1000, 0.07)
            n = math.ceil((L - 2 * c) / s - 1e-9) + 1
            return dict(bitola_mm=fi, s=s, n=n, comp=comp)
    raise ValueError("Estribos não cabem com espaçamento mínimo de 7 cm: aumente a seção da viga.")


def detalhar_viga(nome: str, b: float, h: float, d: float, cobrimento: float, L: float, apoios_x: list[float],
                  as_pos: float, as_neg: float, asw_s: float, fck_MPa: float, fyk_MPa: float = 500.0,
                  engastes: tuple = ()) -> ElementoDetalhado:
    if min(b, h, d, L) <= 0 or len(apoios_x) < 2:
        raise ValueError("Viga inválida para detalhamento (dimensões e ao menos dois apoios).")
    c = cobrimento
    xs = sorted(apoios_x)
    est = _estribos(asw_s, d, b, h, c, L)
    pos = _escolher_longitudinal(as_pos, b, c, est["bitola_mm"])
    ferros, avisos = [], []
    n_pos = 1
    fi = pos["bitola_mm"]
    ferros.append(Ferro(f"N{n_pos}", fi, pos["n"], L - 2 * c + 2 * 12 * fi / 1000, "armadura positiva (inferior)"))
    if pos["camadas"] == 2:
        avisos.append("armadura positiva em duas camadas: confira o d adotado no cálculo (estimado para uma camada).")

    neg_grupos = []
    if as_neg > 0:
        neg = _escolher_longitudinal(as_neg, b, c, est["bitola_mm"])
        fn = neg["bitola_mm"]
        if neg["camadas"] == 2:
            avisos.append("armadura negativa em duas camadas: confira o d adotado no cálculo.")
        for i, x in enumerate(xs):
            esq = 0.25 * (x - xs[i - 1]) if i > 0 else (x - c if x > 1e-9 else 0.0)
            dir_ = 0.25 * (xs[i + 1] - x) if i < len(xs) - 1 else ((L - x) - c if x < L - 1e-9 else 0.0)
            ponta = i in (0, len(xs) - 1)
            balanco = (i == 0 and x > 1e-9) or (i == len(xs) - 1 and x < L - 1e-9)
            if not ponta or balanco or i in engastes:
                comp = esq + dir_ + (12 * fn / 1000 if (esq == 0 or dir_ == 0) else 0.0)
                neg_grupos.append(dict(x=x, esq=esq, dir=dir_, comp=comp, n=neg["n"], bitola_mm=fn, camadas=neg["camadas"],
                                       nmax=neg["nmax"]))
        grupos: dict[float, int] = {}
        for g in neg_grupos:
            chave = round(g["comp"], 2)
            grupos[chave] = grupos.get(chave, 0) + g["n"]
        for comp, qtd in grupos.items():
            n_pos += 1
            ferros.append(Ferro(f"N{n_pos}", fn, qtd, comp, "armadura negativa (apoios)"))
    n_pos += 1
    ferros.append(Ferro(f"N{n_pos}", PORTA_ESTRIBO_MM, 2, L - 2 * c, "porta-estribos"))
    n_pos += 1
    ferros.append(Ferro(f"N{n_pos}", est["bitola_mm"], est["n"], est["comp"],
                        f"estribos c/ {est['s'] * 100:g} cm"))
    geom = dict(tipo="viga", nome=nome, b=b, h=h, d=d, c=c, L=L, apoios_x=xs, fck=fck_MPa, fyk=fyk_MPa, pos=pos,
                neg_grupos=neg_grupos, estribo=est)
    return ElementoDetalhado(nome, "viga", ferros, b * h * L, (b + 2 * h) * L, avisos, geom)


def _adotada(r, prefixo_grupo: str, trecho: str) -> float:
    for g, cs in r.checks_por_grupo.items():
        if g.startswith(prefixo_grupo):
            for c in cs:
                if trecho in c.nome:
                    return float(c.resultado)
    return 0.0


@editavel
def detalhar_viga_resultado(p, r) -> ElementoDetalhado:
    """Detalha a viga de `Projeto` p a partir do `ResultadoCalculo` r (usa as armaduras adotadas dos Checks)."""
    s = p.secao
    c = s.get("cobrimento", 0.03)
    as_pos = _adotada(r, "Flexão – momento positivo", "adotada")
    as_neg = _adotada(r, "Flexão – momento negativo", "adotada")
    asw = _adotada(r, "Cisalhamento", "adotada")
    apoios = p.viga.apoios
    engastes = tuple(i for i, a in enumerate(sorted(apoios, key=lambda a: a.x)) if a.tipo == "engaste")
    return detalhar_viga(p.nome, s["b"], s["h"], s["d"], c, p.viga.comprimento, [a.x for a in apoios], as_pos, as_neg,
                         asw, p.fck_MPa, 500.0, engastes)


# ------------------------------------------------------------------ prancha
def _desenhar_secao(p, cx, cy, g, k, ferros):
    b, h, c, est, pos = g["b"], g["h"], g["c"], g["estribo"], g["pos"]
    x0, y0 = cx - b * k / 2, cy
    pb.retangulo(p, "CONTORNO", x0, y0, x0 + b * k, y0 + h * k)
    cs = c + est["bitola_mm"] / 2000
    pb.retangulo(p, "ARMADURA", x0 + c * k, y0 + c * k, x0 + (b - c) * k, y0 + (h - c) * k)
    util = b - 2 * (c + est["bitola_mm"] / 1000)

    def camada(n, fi, y_m, nmax):
        n1 = min(n, nmax)
        for i in range(n1):
            x = (c + est["bitola_mm"] / 1000) + (util * i / (n1 - 1) if n1 > 1 else util / 2)
            pb.circulo(p, "ARMADURA", (x0 + x * k, y0 + y_m * k), max(fi / 2000 * k, 0.5))
        return n - n1

    resto = camada(pos["n"], pos["bitola_mm"], c + est["bitola_mm"] / 1000 + pos["bitola_mm"] / 2000, pos["nmax"])
    if resto > 0:
        camada(resto, pos["bitola_mm"], c + est["bitola_mm"] / 1000 + pos["bitola_mm"] * 1.5 / 1000 + pos["ev"], pos["nmax"])
    y_top = h - c - est["bitola_mm"] / 1000 - PORTA_ESTRIBO_MM / 2000
    for x in (c + est["bitola_mm"] / 1000, b - c - est["bitola_mm"] / 1000):
        pb.circulo(p, "ARMADURA", (x0 + x * k, y0 + y_top * k), max(PORTA_ESTRIBO_MM / 2000 * k, 0.5))
    if g["neg_grupos"]:
        ng = g["neg_grupos"][0]
        n1 = min(ng["n"], ng["nmax"])
        y_n = h - c - est["bitola_mm"] / 1000 - ng["bitola_mm"] / 2000
        resto = ng["n"] - n1
        for i in range(n1):
            x = (c + est["bitola_mm"] / 1000) + (util * i / (n1 - 1) if n1 > 1 else util / 2)
            pb.circulo(p, "ARMADURA", (x0 + x * k, y0 + (y_n - 0.012) * k), max(ng["bitola_mm"] / 2000 * k, 0.5))
        for i in range(resto):
            x = (c + est["bitola_mm"] / 1000) + (util * i / max(resto - 1, 1) if resto > 1 else util / 2)
            pb.circulo(p, "ARMADURA", (x0 + x * k, y0 + (y_n - 0.012 - 0.04) * k), max(ng["bitola_mm"] / 2000 * k, 0.5))
    pb.cota_h(p, x0, x0 + b * k, y0 - 6, pb.cm(b))
    pb.cota_v(p, y0, y0 + h * k, x0 + b * k + 6, pb.cm(h))
    return cs


def montar_prancha_viga(elem: ElementoDetalhado, papel: str = "A3", escala: int | None = None) -> dict:
    g = elem.geometria
    if g.get("tipo") != "viga":
        raise ValueError("O elemento não é uma viga detalhada.")
    p, W, H = pb.nova_prancha(papel)
    b, h, c, L, xs, est = g["b"], g["h"], g["c"], g["L"], g["apoios_x"], g["estribo"]
    E = escala or pb.escolher_escala(L, 330.0)
    k = 1000.0 / E
    x0, y0 = 40.0, 205.0
    pb.retangulo(p, "CONTORNO", x0, y0, x0 + L * k, y0 + h * k)
    for x in xs:                                                              # apoios (triângulos)
        xa = x0 + x * k
        pb.polilinha(p, "CONTORNO", [(xa - 3, y0 - 5), (xa + 3, y0 - 5), (xa, y0)], fechada=True)
    fp = elem.desenho[0]
    zl = c + est["bitola_mm"] / 1000 + fp.bitola_mm / 2000
    gl = 12 * fp.bitola_mm / 1000
    pb.polilinha(p, "ARMADURA", [(x0 + c * k, y0 + (zl + gl) * k), (x0 + c * k, y0 + zl * k), (x0 + (L - c) * k, y0 + zl * k),
                                 (x0 + (L - c) * k, y0 + (zl + gl) * k)])
    pb.texto(p, x0, y0 + h * k + 18, elem.rotulo(fp.pos, f"{fp.pos}  {fp.n} φ {fp.bitola_mm:g}  C={fp.comp:.2f}"), 2.6)
    yt = y0 + (h - c - est["bitola_mm"] / 1000 - 0.003) * k
    pb.linha(p, "ARMADURA", (x0 + c * k, yt), (x0 + (L - c) * k, yt), tracejado=True)
    porta = next(f for f in elem.desenho if f.descricao == "porta-estribos")
    pb.texto(p, x0, y0 + h * k + 13, elem.rotulo(porta.pos, f"{porta.pos}  {porta.n} φ {porta.bitola_mm:g}  C={porta.comp:.2f} (porta-estribos)"), 2.6)
    negs = [f for f in elem.desenho if f.descricao.startswith("armadura negativa")]
    for ng in g["neg_grupos"]:
        yn = y0 + (h - c - est["bitola_mm"] / 1000 - ng["bitola_mm"] / 2000 - 0.012) * k
        pb.linha(p, "ARMADURA", (x0 + (ng["x"] - ng["esq"]) * k, yn), (x0 + (ng["x"] + ng["dir"]) * k, yn))
    for i, f in enumerate(negs):
        pb.texto(p, x0, y0 + h * k + 8 - 0 * i, elem.rotulo(f.pos, f"{f.pos}  {f.n} φ {f.bitola_mm:g}  C={f.comp:.2f} (negativa)"), 2.6)
    for i in range(est["n"]):
        x = x0 + (c + i * est["s"]) * k
        if x <= x0 + (L - c) * k + 1e-6:
            pb.linha(p, "ARMADURA", (x, y0 + c * k), (x, y0 + (h - c) * k))
    est_f = elem.desenho[-1]
    pb.texto(p, x0, y0 - 14, elem.rotulo(est_f.pos, f"{est_f.pos}  {est_f.n} φ {est_f.bitola_mm:g} c/ {est['s'] * 100:g}  C={est_f.comp:.2f}"), 2.6)
    pb.cota_h(p, x0, x0 + L * k, y0 - 22, pb.cm(L))
    for a, b_ in zip(xs, xs[1:]):
        pb.cota_h(p, x0 + a * k, x0 + b_ * k, y0 - 30, pb.cm(b_ - a))
    pb.texto(p, x0, y0 - 40, f"ELEVAÇÃO  esc. 1:{E}", 3.0)

    Es = pb.escolher_escala(h, 70.0, (5, 10, 20, 25))
    ks = 1000.0 / Es
    _desenhar_secao(p, 80.0, 105.0, g, ks, elem.ferros)
    pb.texto(p, 55.0, 90.0, f"SEÇÃO  esc. 1:{Es}", 3.0)
    pb.quadro_ferros(p, elem.ferros, 130.0, 160.0, "QUADRO DE FERROS (CA-50)", elem=elem)
    pb.texto(p, 20, 70, f"Concreto fck = {g['fck']:g} MPa; cobrimento {c * 100:g} cm; cotas em cm.", 2.5)
    pb.texto(p, 20, 65, "Estribos com espaçamento único (maior Vd); negativas 0,25·vão de cada lado do apoio.", 2.5)
    for i, a in enumerate(elem.avisos):
        pb.texto(p, 20, 60 - 5 * i, "Aviso: " + a, 2.4)
    pb.carimbo(p, W, "EstrutCALC — Viga", [f"{elem.nome}: {pb.cm(b)} x {pb.cm(h)} cm, L = {L:g} m"], E, papel)
    return pb.empacotar(p, E, papel, W, H, elem.ferros)

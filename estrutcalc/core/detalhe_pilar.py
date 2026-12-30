"""Detalhamento e prancha de pilar (NBR 6118, valores de memória). SI: m."""
import math

from estrutcalc.core import prancha_base as pb
from estrutcalc.core.calculo_pilar import COBRIMENTO_PILAR_CM, ResultadoPilarCalc
from estrutcalc.core.ferro import ElementoDetalhado, Ferro, editavel

ESPERA_PHI = 40          # espera/ancoragem da armadura no andar seguinte: 40·φ (de memória; conferir)


@editavel
def detalhar_pilar(r: ResultadoPilarCalc, altura: float | None = None) -> ElementoDetalhado:
    """N1 = longitudinais (as do cálculo), N2 = estribos (φt e s do cálculo). Altura padrão = máx(le_h; le_b)."""
    p = r.pilar
    if not r.barras or r.config is None:
        raise ValueError("O pilar não foi dimensionado (sem armadura adotada): não há o que detalhar.")
    H = altura or max(p.le_h, p.le_b)
    if H <= 0:
        raise ValueError("A altura do pilar deve ser maior que zero.")
    c = COBRIMENTO_PILAR_CM[p.classe] / 100
    phi = r.config[0]
    chk = next(ch for ch in r.checks_por_grupo["Estribos"] if ch.nome.startswith("Estribos sugeridos"))
    phi_t, s = float(chk.resultado), chk.valores["s [cm]"] / 100
    n_est = math.ceil(H / s - 1e-9) + 1
    comp_est = 2 * ((p.b - 2 * c) + (p.h - 2 * c)) + 2 * max(8 * phi_t / 1000, 0.07)
    ferros = [Ferro("N1", phi, len(r.barras), H + ESPERA_PHI * phi / 1000, "armadura longitudinal"),
              Ferro("N2", phi_t, n_est, comp_est, f"estribos c/ {s * 100:g} cm")]
    geom = dict(tipo="pilar", nome=p.nome, b=p.b, h=p.h, c=c, altura=H, fck=p.fck_MPa, phi=phi, phi_t=phi_t, s=s,
                barras=[(b.x, b.y) for b in r.barras])
    return ElementoDetalhado(p.nome, "pilar", ferros, p.b * p.h * H, 2 * (p.b + p.h) * H, [], geom)


def montar_prancha_pilar(elem: ElementoDetalhado, papel: str = "A3", escala: int | None = None) -> dict:
    g = elem.geometria
    if g.get("tipo") != "pilar":
        raise ValueError("O elemento não é um pilar detalhado.")
    p, W, H = pb.nova_prancha(papel)
    b, h, c, alt = g["b"], g["h"], g["c"], g["altura"]
    Es = pb.escolher_escala(max(b, h), 90.0, (5, 10, 20, 25))
    ks = 1000.0 / Es
    cx, cy = 80.0, 200.0
    x0, y0 = cx - b * ks / 2, cy - h * ks / 2
    pb.retangulo(p, "CONTORNO", x0, y0, x0 + b * ks, y0 + h * ks)
    pb.retangulo(p, "ARMADURA", x0 + c * ks, y0 + c * ks, x0 + (b - c) * ks, y0 + (h - c) * ks)
    for (x, y) in g["barras"]:
        pb.circulo(p, "ARMADURA", (cx + x * ks, cy + y * ks), max(g["phi"] / 2000 * ks, 0.5))
    pb.cota_h(p, x0, x0 + b * ks, y0 - 6, pb.cm(b))
    pb.cota_v(p, y0, y0 + h * ks, x0 + b * ks + 6, pb.cm(h))
    n1, n2 = elem.desenho
    pb.texto(p, x0 - 5, y0 + h * ks + 12, elem.rotulo(n1.pos, f"{n1.pos}  {n1.n} φ {n1.bitola_mm:g}  C={n1.comp:.2f}"), 2.6)
    pb.texto(p, x0 - 5, y0 + h * ks + 7, elem.rotulo(n2.pos, f"{n2.pos}  {n2.n} φ {n2.bitola_mm:g} c/ {g['s'] * 100:g}  C={n2.comp:.2f}"), 2.6)
    pb.texto(p, x0 - 5, y0 - 18, f"SEÇÃO  esc. 1:{Es}", 3.0)

    E = escala or pb.escolher_escala(alt, 190.0, (10, 20, 25, 30, 50, 75, 100))
    k = 1000.0 / E
    ex, ey = 250.0, 60.0
    pb.retangulo(p, "CONTORNO", ex, ey, ex + h * k, ey + alt * k)
    pb.linha(p, "ARMADURA", (ex + c * k, ey), (ex + c * k, ey + alt * k))
    pb.linha(p, "ARMADURA", (ex + (h - c) * k, ey), (ex + (h - c) * k, ey + alt * k))
    for i in range(n2.n):
        y = ey + i * g["s"] * k
        if y <= ey + alt * k + 1e-6:
            pb.linha(p, "ARMADURA", (ex + c * k, y), (ex + (h - c) * k, y))
    pb.cota_v(p, ey, ey + alt * k, ex + h * k + 8, pb.cm(alt))
    pb.texto(p, ex, ey - 8, f"ELEVAÇÃO  esc. 1:{E}", 3.0)
    pb.quadro_ferros(p, elem.ferros, 20.0, 118.0, "QUADRO DE FERROS (CA-50)", elem=elem)
    pb.texto(p, 20, 75, f"Concreto fck = {g['fck']:g} MPa; cobrimento {c * 100:g} cm; cotas em cm.", 2.5)
    pb.texto(p, 20, 70, f"N1 com espera de {ESPERA_PHI}φ no andar seguinte; estribos com ganchos.", 2.5)
    pb.carimbo(p, W, "EstrutCALC — Pilar", [f"{elem.nome}: {pb.cm(b)} x {pb.cm(h)} cm, H = {alt:g} m"], E, papel)
    return pb.empacotar(p, E, papel, W, H, elem.ferros)

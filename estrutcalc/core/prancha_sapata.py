"""Prancha da sapata isolada (planta, cortes, quadro de ferros e carimbo), sobre a base comum das pranchas."""
from estrutcalc.core.calculo_sapata import ResultadoSapata
from estrutcalc.core.ferro import Ferro
from estrutcalc.core.prancha_base import (  # noqa: F401
    AVISO,
    CAMADAS,
    PAPEIS,
    Prim,
    carimbo,
    circulo,
    cm,
    cota_h,
    cota_v,
    empacotar,
    linha,
    nova_prancha,
    polilinha,
    quadro_ferros,
    retangulo,
    texto,
)
from estrutcalc.core.prancha_base import escolher_escala as _escolher

ESCALAS = (10, 20, 25, 30, 50, 75, 100)
LIMITE_DESENHO_MM = 110.0           # lado máximo da sapata no papel


def escolher_escala(r: ResultadoSapata) -> int:
    return _escolher(max(r.A, r.B), LIMITE_DESENHO_MM, ESCALAS)


def ferros_sapata(r: ResultadoSapata) -> list[Ferro]:
    return [Ferro("N1", r.armadura_x["bitola_mm"], r.armadura_x["n"], r.armadura_x["comp_barra"]),
            Ferro("N2", r.armadura_y["bitola_mm"], r.armadura_y["n"], r.armadura_y["comp_barra"])]


def _corte(p, cx, base, L, ap, h, c, k, longa, cruz, z_longa, z_cruz, titulo):
    """Corte: barra `longa` no comprimento (com ganchos) e barras `cruz` em círculos."""
    x0 = cx - L * k / 2
    retangulo(p, "CONTORNO", x0, base, x0 + L * k, base + h * k)
    topo = base + h * k
    retangulo(p, "CONTORNO", cx - ap * k / 2, topo, cx + ap * k / 2, topo + 0.5 * k)
    zl = base + z_longa * k
    g = longa["gancho"] * k
    xl, xr = x0 + c * k, x0 + (L - c) * k
    polilinha(p, "ARMADURA", [(xl, zl + g), (xl, zl), (xr, zl), (xr, zl + g)])
    zc = base + z_cruz * k
    for i in range(cruz["n"]):
        circulo(p, "ARMADURA", (xl + i * cruz["espac"] * k, zc), max(cruz["bitola_mm"] / 2000 * k, 0.5))
    cota_h(p, x0, x0 + L * k, base - 6, cm(L))
    cota_v(p, base, topo, x0 + L * k + 6, cm(h))
    texto(p, cx - 12, base - 14, titulo, 3.0)


def montar_prancha(r: ResultadoSapata, papel: str = "A3", escala: int | None = None) -> dict:
    from estrutcalc.core.elemento_sapata import (
        elemento_sapata,  # aqui para não importar em círculo
    )
    elem = elemento_sapata(r)
    p, W, H = nova_prancha(papel)
    E = escala or escolher_escala(r)
    k = 1000.0 / E
    sp, c = r.sapata, r.sapata.cobrimento
    nx, ny = r.armadura_x, r.armadura_y

    # ---- planta
    cx, cy = 80.0, 215.0
    x0, y0 = cx - r.A * k / 2, cy - r.B * k / 2
    retangulo(p, "CONTORNO", x0, y0, x0 + r.A * k, y0 + r.B * k)
    retangulo(p, "CONTORNO", cx - sp.ap * k / 2, cy - sp.bp * k / 2, cx + sp.ap * k / 2, cy + sp.bp * k / 2,
              tracejado=True)
    for i in range(nx["n"]):                                           # N1: paralelas a A
        y = y0 + c * k + i * nx["espac"] * k
        linha(p, "ARMADURA", (x0 + c * k, y), (x0 + (r.A - c) * k, y))
    for i in range(ny["n"]):                                           # N2: paralelas a B
        x = x0 + c * k + i * ny["espac"] * k
        linha(p, "ARMADURA", (x, y0 + c * k), (x, y0 + (r.B - c) * k))
    linha(p, "EIXOS", (x0 - 8, cy), (x0 + r.A * k + 8, cy), tracejado=True)
    linha(p, "EIXOS", (cx, y0 - 8), (cx, y0 + r.B * k + 8), tracejado=True)
    texto(p, x0 - 7, cy + 1.5, "A", 3.5)
    texto(p, x0 + r.A * k + 3, cy + 1.5, "A", 3.5)
    texto(p, cx + 1.5, y0 - 7, "B", 3.5)
    texto(p, cx + 1.5, y0 + r.B * k + 4, "B", 3.5)
    cota_h(p, x0, x0 + r.A * k, y0 - 14, cm(r.A))
    cota_v(p, y0, y0 + r.B * k, x0 + r.A * k + 12, cm(r.B))
    cota_h(p, cx - sp.ap * k / 2, cx + sp.ap * k / 2, y0 + r.B * k + 12, cm(sp.ap))
    texto(p, x0, y0 + r.B * k + 18, elem.rotulo("N1", f"N1 {nx['n']} φ {nx['bitola_mm']:g} c/ {nx['espac'] * 100:.1f}"), 2.5)
    texto(p, x0, y0 + r.B * k + 22, elem.rotulo("N2", f"N2 {ny['n']} φ {ny['bitola_mm']:g} c/ {ny['espac'] * 100:.1f}"), 2.5)
    texto(p, x0, y0 - 26, f"PLANTA  esc. 1:{E}", 3.0)

    # ---- cortes (N1 em baixo, N2 sobre N1)
    z1 = c + nx["bitola_mm"] / 2000
    z2 = c + nx["bitola_mm"] / 1000 + ny["bitola_mm"] / 2000
    base = 190.0
    _corte(p, 215.0, base, r.A, sp.ap, r.h, c, k, nx, ny, z1, z2, f"CORTE A-A  esc. 1:{E}")
    _corte(p, 335.0, base, r.B, sp.bp, r.h, c, k, ny, nx, z2, z1, f"CORTE B-B  esc. 1:{E}")

    # ---- quadro de ferros e notas
    ferros = elem.ferros
    quadro_ferros(p, ferros, 20.0, 118.0, "QUADRO DE FERROS (CA-%d)" % round(sp.fyk_MPa / 10), elem=elem)
    texto(p, 20, 75, f"Concreto fck = {sp.fck_MPa:g} MPa; cobrimento {c * 100:g} cm; cotas em cm.", 2.5)
    texto(p, 20, 70, "Barras com ganchos verticais nas pontas; N1 apoiada sobre o fundo, N2 sobre N1.", 2.5)
    texto(p, 20, 65, f"Sapata {'rígida' if r.rigida else 'flexível'}; carga característica Nk = {sp.nk / 1e3:g} kN.", 2.5)
    carimbo(p, W, "EstrutCALC — Sapata isolada", [f"{sp.nome}: {cm(r.A)} x {cm(r.B)} x {cm(r.h)} cm"], E, papel)
    return empacotar(p, E, papel, W, H, ferros)

"""Ponte entre o desenho 2D livre e o pavimento do edifício: exporta a planta estrutural como desenho CAD e converte um desenho em pavimento."""
from dataclasses import replace

from estrutcalc.cad import geom as g
from estrutcalc.cad.modelo import Desenho, Linha, Polilinha
from estrutcalc.core import pavimento as pv

CAMADAS = {"PILARES": 5, "VIGAS": 2, "LAJES": 8, "TEXTOS": 7}


def pavimento_para_desenho(ed: pv.Edificio) -> Desenho:
    """Pilares (retângulos), eixos das vigas (linhas), lajes (retângulos) e nomes (textos), cada um na sua camada."""
    d = Desenho()
    for nome, cor in CAMADAS.items():
        d.nova_camada(nome, cor)
    d.definir_camada_ativa("LAJES")
    for l_ in ed.lajes:
        d.retangulo((l_.x0, l_.y0), (l_.x1, l_.y1))
        d.definir_camada_ativa("TEXTOS")
        d.texto(((l_.x0 + l_.x1) / 2 - 0.2, (l_.y0 + l_.y1) / 2), l_.nome, 0.25)
        d.definir_camada_ativa("LAJES")
    d.definir_camada_ativa("VIGAS")
    for v in ed.vigas:
        try:
            a, b = pv.extremos_viga(ed, v)
        except ValueError:
            continue
        d.linha((a.x, a.y), (b.x, b.y))
        d.definir_camada_ativa("TEXTOS")
        d.texto(((a.x + b.x) / 2, (a.y + b.y) / 2 + 0.08), v.nome, 0.2)
        d.definir_camada_ativa("VIGAS")
    d.definir_camada_ativa("PILARES")
    for p in ed.pilares:
        if p.ang:
            d.polilinha(pv.cantos_pilar(p), fechada=True)
        else:
            d.retangulo((p.x - p.bx / 2, p.y - p.by / 2), (p.x + p.bx / 2, p.y + p.by / 2))
        d.definir_camada_ativa("TEXTOS")
        _, _, x1, y1 = pv.limites_pilar(p)
        d.texto((x1 + 0.05, y1 + 0.05), p.nome, 0.2)
        d.definir_camada_ativa("PILARES")
    d.definir_camada_ativa("0")
    d._passado.clear()
    d._futuro.clear()
    return d


def _retangulo(e):
    """(x0, y0, x1, y1) se a polilinha for um retângulo fechado alinhado aos eixos; senão None."""
    if not (isinstance(e, Polilinha) and e.fechada and len(e.pts) == 4):
        return None
    xs, ys = sorted({round(p[0], 6) for p in e.pts}), sorted({round(p[1], 6) for p in e.pts})
    if len(xs) != 2 or len(ys) != 2:
        return None
    return xs[0], ys[0], xs[1], ys[1]


def _pilar_girado(e):
    """(x, y, bx, by, ang) se a polilinha for um retângulo fechado inclinado; senão None."""
    if not (isinstance(e, Polilinha) and e.fechada and len(e.pts) == 4):
        return None
    a, b, c, d = e.pts
    bx, by = g.dist(a, b), g.dist(b, c)
    if min(bx, by) < 0.01 or g.dist(g.soma(a, c), g.soma(b, d)) > 0.002 or abs(g.dist(a, c) - g.dist(b, d)) > 0.002:
        return None                                    # as diagonais de um retângulo se cortam no meio e são iguais
    x, y = g.ponto_medio(a, c)
    return round(x, 4), round(y, 4), round(bx, 4), round(by, 4), round(g.angulo(a, b) % 180, 2)


def _camada_contem(e, chave: str) -> bool:
    return chave in e.camada.lower()


def desenho_para_pavimento(d: Desenho, base: pv.Edificio | None = None) -> tuple[pv.Edificio, list]:
    """Converte retângulos na camada *pilar*, linhas/polilinhas na camada *viga* e retângulos na camada *laje* em pilares, vigas e lajes."""
    ed = replace(base, pilares=[], vigas=[], lajes=[]) if base is not None else pv.Edificio()
    avisos = []
    for e in d.entidades.values():
        r = _retangulo(e)
        if r is None:
            girado = _pilar_girado(e) if _camada_contem(e, "pilar") else None
            if girado:
                ed.pilares.append(pv.PilarP(f"P{len(ed.pilares) + 1}", *girado[:4], ang=girado[4]))
            continue
        x0, y0, x1, y1 = r
        if _camada_contem(e, "pilar"):
            ed.pilares.append(pv.PilarP(f"P{len(ed.pilares) + 1}", round((x0 + x1) / 2, 4), round((y0 + y1) / 2, 4), round(x1 - x0, 4), round(y1 - y0, 4)))
        elif _camada_contem(e, "laje"):
            ed.lajes.append(pv.LajeP(f"L{len(ed.lajes) + 1}", x0, y0, x1, y1, 0.12))
    if not ed.pilares:
        raise ValueError("O desenho não tem pilares: desenhe retângulos fechados na camada PILARES.")

    def pilar_em(pt):
        melhor, dm = None, float("inf")
        for p in ed.pilares:
            dist = pv.distancia_pilar(p, *pt)
            if dist < dm and dist <= 0.15:
                melhor, dm = p, dist
        return melhor

    for e in d.entidades.values():
        if not _camada_contem(e, "viga"):
            continue
        segs = [(e.p1, e.p2)] if isinstance(e, Linha) else (e.segmentos() if isinstance(e, Polilinha) else [])
        for a, b in segs:
            pa, pb = pilar_em(a), pilar_em(b)
            if pa is None or pb is None or pa is pb:
                avisos.append("Viga ignorada: uma ponta não está sobre um pilar.")
                continue
            try:
                v = pv.VigaP(f"V{len(ed.vigas) + 1}", pa.nome, pb.nome)
                if any({x.p1, x.p2} == {pa.nome, pb.nome} for x in ed.vigas):
                    continue
                ed.vigas.append(v)
                pv.eixo_viga(ed, v)
            except ValueError as err:
                ed.vigas.pop()
                avisos.append(f"Viga {pa.nome}–{pb.nome} ignorada: {err}")
    return ed, avisos

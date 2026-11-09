"""Importação e exportação DXF (ezdxf) do desenho 2D."""
import ezdxf

from estrutcalc.cad import geom as g
from estrutcalc.cad.modelo import Arco, Camada, Circulo, Cota, Desenho, Linha, Polilinha, Texto


def exportar_dxf(d: Desenho, caminho: str) -> None:
    doc = ezdxf.new("R2010", setup=True)
    for c in d.camadas.values():
        lay = doc.layers.get(c.nome) if doc.layers.has_entry(c.nome) else doc.layers.add(c.nome)
        lay.color = c.cor
        lay.on = c.visivel
        if c.travada:
            lay.lock()
    msp = doc.modelspace()
    for e in d.entidades.values():
        at = {"layer": e.camada}
        if isinstance(e, Linha):
            msp.add_line(e.p1, e.p2, dxfattribs=at)
        elif isinstance(e, Polilinha):
            msp.add_lwpolyline(e.pts, close=e.fechada, dxfattribs=at)
        elif isinstance(e, Circulo):
            msp.add_circle(e.c, e.r, dxfattribs=at)
        elif isinstance(e, Arco):
            msp.add_arc(e.c, e.r, e.a0, e.a1, dxfattribs=at)
        elif isinstance(e, Texto):
            msp.add_text(e.texto, height=e.altura, rotation=e.ang, dxfattribs=at).set_placement(e.p)
        elif isinstance(e, Cota):                                  # cota vira linhas + texto (sem DIMENSION)
            a, b, txt = e.geometria()
            msp.add_line(a, b, dxfattribs=at)
            msp.add_line(e.p1, a, dxfattribs=at)
            msp.add_line(e.p2, b, dxfattribs=at)
            msp.add_text(txt, height=e.altura_texto, rotation=g.angulo(e.p1, e.p2), dxfattribs=at).set_placement(g.ponto_medio(a, b))
    doc.saveas(caminho)


def importar_dxf(caminho: str) -> tuple[Desenho, list]:
    """Devolve (desenho, avisos). Lê LINE, LWPOLYLINE, POLYLINE 2D, CIRCLE, ARC, TEXT e MTEXT (blocos INSERT são expandidos)."""
    try:
        doc = ezdxf.readfile(caminho)
    except (OSError, ezdxf.DXFError) as e:
        raise ValueError(f"Não foi possível abrir o DXF: {e}") from e
    d = Desenho()
    for lay in doc.layers:
        cor = abs(lay.color) if lay.color else 7
        if lay.dxf.name == "0":
            d.camadas["0"].cor = cor
        else:
            d.camadas[lay.dxf.name] = Camada(lay.dxf.name, cor, lay.is_on(), lay.is_locked())
    ignorados: dict = {}

    def ler(entidades):
        for e in entidades:
            t, camada = e.dxftype(), e.dxf.layer
            if camada not in d.camadas:
                d.camadas[camada] = Camada(camada)
            if t == "LINE":
                d.adicionar(Linha(camada=camada, p1=tuple(e.dxf.start)[:2], p2=tuple(e.dxf.end)[:2]), empilhar=False)
            elif t == "LWPOLYLINE":
                pts = [(p[0], p[1]) for p in e.get_points("xy")]
                if len(pts) >= 2:
                    d.adicionar(Polilinha(camada=camada, pts=pts, fechada=bool(e.closed)), empilhar=False)
            elif t == "POLYLINE" and e.is_2d_polyline:
                pts = [(v.dxf.location.x, v.dxf.location.y) for v in e.vertices]
                if len(pts) >= 2:
                    d.adicionar(Polilinha(camada=camada, pts=pts, fechada=bool(e.is_closed)), empilhar=False)
            elif t == "CIRCLE":
                d.adicionar(Circulo(camada=camada, c=tuple(e.dxf.center)[:2], r=e.dxf.radius), empilhar=False)
            elif t == "ARC":
                d.adicionar(Arco(camada=camada, c=tuple(e.dxf.center)[:2], r=e.dxf.radius, a0=e.dxf.start_angle % 360, a1=e.dxf.end_angle % 360), empilhar=False)
            elif t in ("TEXT", "MTEXT"):
                txt = e.dxf.text if t == "TEXT" else e.plain_text()
                pos = tuple(e.dxf.insert)[:2]
                if txt.strip():
                    altura = e.dxf.get("height" if t == "TEXT" else "char_height", 0.2) or 0.2
                    d.adicionar(Texto(camada=camada, p=pos, texto=txt.strip(), altura=altura, ang=e.dxf.get("rotation", 0.0) or 0.0), empilhar=False)
            elif t == "INSERT":
                ler(e.virtual_entities())
            else:
                ignorados[t] = ignorados.get(t, 0) + 1

    ler(doc.modelspace())
    avisos = [f"{n} objeto(s) {t} ignorado(s) (tipo não suportado)." for t, n in sorted(ignorados.items())]
    return d, avisos

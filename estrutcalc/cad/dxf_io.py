"""Importação e exportação DXF (ezdxf) do desenho 2D."""
import ezdxf
from ezdxf import recover, units
from ezdxf.path import make_path
from ezdxf.upright import upright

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


# unidade declarada no cabeçalho ($INSUNITS) -> metros
UNIDADES = {"m": 1.0, "cm": 0.01, "mm": 0.001, "dm": 0.1, "pol": 0.0254, "pé": 0.3048}
FLECHA_CURVA_M = 0.005                  # desvio máximo ao transformar curvas em segmentos
PROFUNDIDADE_BLOCOS = 20


def _ler_documento(caminho: str):
    try:
        try:
            return ezdxf.readfile(caminho)
        except ezdxf.DXFStructureError:
            return recover.readfile(caminho)[0]       # arquivos levemente fora do padrão (conversores)
    except (OSError, ezdxf.DXFError, ValueError, UnicodeError) as e:
        raise ValueError(f"Não foi possível abrir o DXF: {e}") from e


def importar_dxf(caminho: str, escala: float | None = None) -> tuple[Desenho, list]:
    """Devolve (desenho, avisos) com coordenadas em metros: usa a unidade declarada no arquivo, ou `escala` (metros por unidade do arquivo).
    `desenho.fator_declarado` guarda o fator do cabeçalho (None se o arquivo não declara unidade).
    Lê linhas, polilinhas (com arcos), círculos, arcos, elipses, splines, textos, cotas, sólidos e blocos; o resto vira aviso."""
    doc = _ler_documento(caminho)
    declarado = units.conversion_factor(doc.units, units.M) if doc.units else None
    k = escala if escala is not None else (declarado or 1.0)
    if k <= 0:
        raise ValueError("A escala da importação deve ser maior que zero.")
    flecha = FLECHA_CURVA_M / (declarado or k)              # em unidades do arquivo
    d = Desenho()
    for lay in doc.layers:
        cor = abs(lay.color) if lay.color else 7
        if lay.dxf.name == "0":
            d.camadas["0"].cor = cor
        else:
            d.camadas[lay.dxf.name] = Camada(lay.dxf.name, cor, lay.is_on() and not lay.is_frozen(), lay.is_locked())
    ignorados: dict = {}

    def xy(v):
        return (float(v[0]), float(v[1]))

    def polilinha(camada, pts, fechada):
        pts = [xy(p) for p in pts]
        if len(pts) >= 2:
            d.adicionar(Polilinha(camada=camada, pts=pts, fechada=fechada), empilhar=False)

    def texto(camada, pos, txt, altura, ang):
        if txt.strip():
            d.adicionar(Texto(camada=camada, p=xy(pos), texto=txt.strip(), altura=altura or 0.2 / k, ang=ang or 0.0), empilhar=False)

    def ler(e, camada_do_bloco, nivel):
        t = e.dxftype()
        camada = e.dxf.layer
        if camada == "0" and camada_do_bloco:       # entidade da camada 0 dentro de bloco herda a camada da inserção
            camada = camada_do_bloco
        if camada not in d.camadas:
            d.camadas[camada] = Camada(camada)
        if t in ("CIRCLE", "ARC", "LWPOLYLINE"):
            upright(e)                              # blocos espelhados gravam estes objetos num sistema invertido
        if t == "LINE":
            d.adicionar(Linha(camada=camada, p1=xy(e.dxf.start), p2=xy(e.dxf.end)), empilhar=False)
        elif t == "LWPOLYLINE" and not e.has_arc:
            polilinha(camada, e.get_points("xy"), bool(e.closed))
        elif t == "POLYLINE" and (e.is_2d_polyline or e.is_3d_polyline):
            polilinha(camada, make_path(e).flattening(flecha) if e.is_2d_polyline else e.points(), bool(e.is_closed))
        elif t in ("LWPOLYLINE", "ELLIPSE", "SPLINE"):
            polilinha(camada, make_path(e).flattening(flecha), False)
        elif t == "CIRCLE":
            d.adicionar(Circulo(camada=camada, c=xy(e.dxf.center), r=e.dxf.radius), empilhar=False)
        elif t == "ARC":
            d.adicionar(Arco(camada=camada, c=xy(e.dxf.center), r=e.dxf.radius, a0=e.dxf.start_angle % 360, a1=e.dxf.end_angle % 360), empilhar=False)
        elif t in ("SOLID", "TRACE"):
            polilinha(camada, e.wcs_vertices(), True)
        elif t in ("TEXT", "ATTRIB"):
            texto(camada, e.dxf.insert, e.plain_text(), e.dxf.get("height", 0.0), e.dxf.get("rotation", 0.0))
        elif t == "MTEXT":
            texto(camada, e.dxf.insert, e.plain_text(), e.dxf.get("char_height", 0.0), e.get_rotation())
        elif t in ("INSERT", "DIMENSION", "LEADER", "MLINE") and nivel < PROFUNDIDADE_BLOCOS:
            for sub in e.virtual_entities():
                tentar(sub, camada, nivel + 1)
            for atrib in getattr(e, "attribs", []):
                if not atrib.is_invisible:
                    tentar(atrib, camada, nivel + 1)
        elif t not in ("ATTDEF", "POINT"):          # pontos e definições de atributo não desenham nada
            ignorados[t] = ignorados.get(t, 0) + 1

    def tentar(e, camada_do_bloco=None, nivel=0):
        try:
            ler(e, camada_do_bloco, nivel)
        except Exception:                           # noqa: BLE001 - um objeto defeituoso não pode derrubar a importação
            ignorados[e.dxftype()] = ignorados.get(e.dxftype(), 0) + 1

    for e in doc.modelspace():
        tentar(e)
    if k != 1.0:
        for ent in d.entidades.values():
            ent.transformar(lambda p: (p[0] * k, p[1] * k))
    d.fator_declarado = declarado
    avisos = [f"{n} objeto(s) {t} ignorado(s) (tipo não suportado)." for t, n in sorted(ignorados.items())]
    if declarado is None and escala is None:
        avisos.insert(0, "O arquivo não declara a unidade: foi assumido metro. Confira as medidas.")
    return d, avisos

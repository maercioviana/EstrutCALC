"""Exportação e importação DXF (ezdxf). Exporta elevação (X-Z), planta (X-Y) ou malha 3D da cena; importa eixos
de barras (LINE e LWPOLYLINE) como elementos lineares."""
import math

import ezdxf
import numpy as np

from estrutcalc.core.cena3d import Elemento3D, malha

CAMADAS = {"PILARES": 1, "VIGAS": 5, "LAJES": 3, "PAREDES": 30, "BARRAS": 6, "EIXOS": 8, "TEXTOS": 7}
CAMADA_DE = {"pilar": "PILARES", "viga": "VIGAS", "laje": "LAJES", "parede": "PAREDES", "barra": "BARRAS"}
ESCALA = {"m": 1.0, "cm": 0.01, "mm": 0.001}


def _casco_convexo(pts):
    pts = sorted(set(map(tuple, np.round(pts, 9))))
    if len(pts) <= 2:
        return pts

    def cruz(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    inf, sup = [], []
    for p in pts:
        while len(inf) >= 2 and cruz(inf[-2], inf[-1], p) <= 0:
            inf.pop()
        inf.append(p)
    for p in reversed(pts):
        while len(sup) >= 2 and cruz(sup[-2], sup[-1], p) <= 0:
            sup.pop()
        sup.append(p)
    return inf[:-1] + sup[:-1]


def exportar_dxf(cena: list, caminho: str, vista: str = "elevacao", incluir_eixos: bool = True) -> None:
    if vista not in ("elevacao", "planta", "3d"):
        raise ValueError('A vista deve ser "elevacao", "planta" ou "3d".')
    doc = ezdxf.new("R2018")
    doc.header["$INSUNITS"] = 6   # metros
    for nome, cor in CAMADAS.items():
        doc.layers.add(nome, color=cor)
    msp = doc.modelspace()
    idx = {"elevacao": (0, 2), "planta": (0, 1)}.get(vista)
    for e in cena:
        v, faces = malha(e)
        layer = CAMADA_DE.get(e.categoria, "BARRAS")
        if vista == "3d":
            mesh = msp.add_mesh(dxfattribs={"layer": layer})
            with mesh.edit_data() as dados:
                dados.vertices = [tuple(map(float, p)) for p in v]
                dados.faces = [list(f) for f in faces]
            if incluir_eixos:
                msp.add_line(e.p0, e.p1, dxfattribs={"layer": "EIXOS"})
            continue
        casco = _casco_convexo(v[:, idx])
        msp.add_lwpolyline(casco, close=True, dxfattribs={"layer": layer})
        a0, a1 = (e.p0[idx[0]], e.p0[idx[1]]), (e.p1[idx[0]], e.p1[idx[1]])
        if incluir_eixos and math.dist(a0, a1) > 1e-9:
            msp.add_line(a0, a1, dxfattribs={"layer": "EIXOS"})
        meio = ((a0[0] + a1[0]) / 2, (a0[1] + a1[1]) / 2)
        msp.add_text(e.nome, height=0.12, dxfattribs={"layer": "TEXTOS", "insert": meio})
    try:
        doc.saveas(caminho)
    except OSError as err:
        raise ValueError(f"Não foi possível gravar o DXF: {err}") from err


def importar_dxf(caminho: str, unidade: str = "m", plano: str = "xz", perfil_viga: tuple = ("ret", 0.20, 0.50),
                 perfil_pilar: tuple = ("ret", 0.25, 0.40), layer: str | None = None):
    """Lê eixos de barras. Usa a camada EIXOS se existir (ou a indicada); senão, todas as LINE e polilinhas abertas."""
    if unidade not in ESCALA or plano not in ("xz", "xy"):
        raise ValueError('Unidade deve ser "m", "cm" ou "mm" e plano "xz" ou "xy".')
    try:
        doc = ezdxf.readfile(caminho)
    except (OSError, ezdxf.DXFStructureError) as err:
        raise ValueError(f"Não foi possível ler o DXF: {err}") from err
    esc = ESCALA[unidade]
    camada = layer or ("EIXOS" if "EIXOS" in doc.layers else None)
    segmentos = []
    for ent in doc.modelspace():
        if camada and ent.dxf.layer != camada:
            continue
        t = ent.dxftype()
        if t == "LINE":
            segmentos.append(((ent.dxf.start.x, ent.dxf.start.y), (ent.dxf.end.x, ent.dxf.end.y)))
        elif t == "LWPOLYLINE":
            pts = [(p[0], p[1]) for p in ent.get_points()]
            pares = list(zip(pts, pts[1:]))
            if ent.closed and camada:
                pares.append((pts[-1], pts[0]))
            segmentos += pares
    elementos, avisos = [], []
    n_p = n_v = 0
    for (x0, y0), (x1, y1) in segmentos:
        x0, y0, x1, y1 = (c * esc for c in (x0, y0, x1, y1))
        if math.hypot(x1 - x0, y1 - y0) < 1e-9:
            continue
        if plano == "xz":
            vertical = abs(x1 - x0) < 1e-6
            p0, p1 = (x0, 0.0, y0), (x1, 0.0, y1)
        else:
            vertical = False
            p0, p1 = (x0, y0, 0.0), (x1, y1, 0.0)
        if vertical:
            n_p += 1
            elementos.append(Elemento3D(f"P{n_p}", "pilar", p0, p1, perfil_pilar, "importado do DXF"))
        else:
            n_v += 1
            elementos.append(Elemento3D(f"V{n_v}", "viga", p0, p1, perfil_viga, "importado do DXF"))
    if not elementos:
        avisos.append("Nenhuma linha ou polilinha encontrada no DXF" + (f" (camada {camada})." if camada else "."))
    return elementos, avisos

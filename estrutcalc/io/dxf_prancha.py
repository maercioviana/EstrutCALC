"""Exporta qualquer prancha (dict de `empacotar`) em DXF (ezdxf). Unidades: mm de papel."""
import ezdxf
from ezdxf import units

from estrutcalc.core.prancha_base import CAMADAS


def exportar_dxf_prancha(pr: dict, caminho: str) -> None:
    doc = ezdxf.new("R2010", setup=True)
    doc.units = units.MM
    for nome, cor in CAMADAS.items():
        doc.layers.add(nome, color=cor)
    msp = doc.modelspace()
    for q in pr["prims"]:
        at = {"layer": q.camada}
        if q.tracejado:
            at["linetype"] = "DASHED"
        if q.tipo == "linha":
            msp.add_line(q.pts[0], q.pts[1], dxfattribs=at)
        elif q.tipo == "polilinha":
            msp.add_lwpolyline(q.pts, close=q.fechada, dxfattribs=at)
        elif q.tipo == "circulo":
            msp.add_circle(q.pts[0], q.raio, dxfattribs=at)
        elif q.tipo == "texto":
            msp.add_text(q.texto, height=q.altura, dxfattribs=at).set_placement(q.pts[0])
    doc.saveas(caminho)

"""Exporta a prancha da sapata em DXF (invólucro de `dxf_prancha`)."""
from estrutcalc.core.calculo_sapata import ResultadoSapata
from estrutcalc.core.prancha_sapata import montar_prancha
from estrutcalc.io.dxf_prancha import exportar_dxf_prancha


def exportar_dxf_sapata(r: ResultadoSapata, caminho: str, papel: str = "A3", escala: int | None = None) -> None:
    exportar_dxf_prancha(montar_prancha(r, papel, escala), caminho)

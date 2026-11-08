"""Pranchas em PDF (matplotlib), a partir da mesma lista de primitivas do DXF."""
from matplotlib.figure import Figure
from matplotlib.patches import Circle

from estrutcalc.core.calculo_sapata import ResultadoSapata
from estrutcalc.core.prancha_sapata import montar_prancha

COR = {"CONTORNO": "black", "ARMADURA": "#c00000", "COTAS": "#005a9c", "TEXTOS": "black", "CARIMBO": "black",
       "EIXOS": "#777777"}


def gerar_pdf_prancha(pr: dict, caminho: str, formato: str = "pdf") -> None:
    W, H = pr["largura"], pr["altura"]
    fig = Figure(figsize=(W / 25.4, H / 25.4))
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.axis("off")
    for q in pr["prims"]:
        cor = COR.get(q.camada, "black")
        estilo = (0, (4, 2)) if q.tracejado else "-"
        lw = 0.9 if q.camada in ("CONTORNO", "ARMADURA") else 0.5
        if q.tipo in ("linha", "polilinha"):
            pts = list(q.pts) + ([q.pts[0]] if q.fechada else [])
            ax.plot([a for a, _ in pts], [b for _, b in pts], color=cor, lw=lw, ls=estilo, solid_capstyle="butt")
        elif q.tipo == "circulo":
            cheio = q.camada == "ARMADURA"
            ax.add_patch(Circle(q.pts[0], q.raio, facecolor=cor if cheio else "none", edgecolor=cor, lw=0.3 if cheio else 0.8))
        elif q.tipo == "texto":
            ax.text(q.pts[0][0], q.pts[0][1], q.texto, fontsize=q.altura * 2.835, color=cor, va="baseline", ha="left")
    fig.savefig(caminho, format=formato, dpi=90 if formato == "png" else None)


def gerar_prancha_pdf(r: ResultadoSapata, caminho: str, papel: str = "A3", escala: int | None = None) -> None:
    gerar_pdf_prancha(montar_prancha(r, papel, escala), caminho)

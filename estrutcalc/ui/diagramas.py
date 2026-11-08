"""Diagramas de esforços (matplotlib embutido no Qt)."""
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure

from estrutcalc.core.calculo import ResultadoCalculo


class VistaDiagramas(FigureCanvasQTAgg):
    def __init__(self):
        super().__init__(Figure(figsize=(7, 6), tight_layout=True))

    def desenhar(self, r: ResultadoCalculo | None) -> None:
        fig = self.figure
        fig.clear()
        if r is None:
            self.draw_idle()
            return
        eixos = fig.subplots(3, 1, sharex=True)
        x = r.resultado.x
        dados = [(r.resultado.M / 1e3, "M (kN·m)", "#2f6fc4", True),
                 (r.resultado.V / 1e3, "V (kN)", "#2e9e5b", False),
                 (r.resultado_els.flecha * 1000, "Flecha (mm)", "#c0392b", False)]
        for ax, (y, rot, cor, inverte) in zip(eixos, dados):
            xx = x if len(y) == len(x) else r.resultado_els.x
            ax.plot(xx, y, color=cor)
            ax.fill_between(xx, y, 0, color=cor, alpha=0.18)
            ax.axhline(0, color="#555", lw=0.8)
            ax.set_ylabel(rot)
            ax.grid(alpha=0.3)
            if inverte:
                ax.invert_yaxis()  # momento positivo desenhado do lado tracionado (embaixo)
        eixos[-1].set_xlabel("x (m)")
        self.draw_idle()

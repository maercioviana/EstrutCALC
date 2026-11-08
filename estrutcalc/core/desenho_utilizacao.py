"""Gráfico de barras do aproveitamento (solicitação/resistência) por verificação, sem Qt."""


def desenhar_utilizacao(ax, utilizacao: dict, titulo: str = "Aproveitamento (Sd/Rd)") -> None:
    nomes = list(utilizacao)
    valores = [min(v, 9.99) for v in utilizacao.values()]
    ax.barh(nomes, valores, color=["#c0392b" if v > 1 else "#2e9e5b" for v in valores])
    ax.axvline(1.0, color="#333", lw=1.2, ls="--")
    ax.set_xlim(0, max(1.2, max(valores, default=0) * 1.1))
    ax.set_title(titulo, fontsize=8)
    ax.invert_yaxis()

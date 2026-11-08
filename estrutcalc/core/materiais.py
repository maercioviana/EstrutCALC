"""Lista de materiais do projeto: aço por bitola, concreto e fôrma, somados dos elementos detalhados."""
from dataclasses import dataclass, field

from estrutcalc.core.ferro import ElementoDetalhado

PERDA_PADRAO = 0.10


@dataclass
class ListaMateriais:
    elementos: list = field(default_factory=list)       # list[ElementoDetalhado]
    perda: float = PERDA_PADRAO

    def aco_por_bitola(self) -> dict[float, float]:
        """kg por bitola (mm), sem perda, ordenado."""
        soma: dict[float, float] = {}
        for e in self.elementos:
            for f in e.ferros:
                soma[f.bitola_mm] = soma.get(f.bitola_mm, 0.0) + f.peso
        return dict(sorted(soma.items()))

    def aco_total(self) -> float:
        return sum(self.aco_por_bitola().values())

    def aco_total_com_perda(self) -> float:
        return self.aco_total() * (1 + self.perda)

    def concreto_total(self) -> float:
        return sum(e.concreto_m3 for e in self.elementos)

    def forma_total(self) -> float:
        return sum(e.forma_m2 for e in self.elementos)

    def avisos(self) -> list[str]:
        return [f"{e.nome}: {a}" for e in self.elementos for a in e.avisos]


def lista_de(elementos: list[ElementoDetalhado], perda: float = PERDA_PADRAO) -> ListaMateriais:
    if perda < 0:
        raise ValueError("A perda não pode ser negativa.")
    return ListaMateriais(list(elementos), perda)

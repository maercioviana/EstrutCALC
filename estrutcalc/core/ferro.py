"""Ferros (barras de armadura) e elemento detalhado: a base do quadro de ferros e da lista de materiais."""
from dataclasses import dataclass, field

PESO_LINEAR_K = 0.00617          # kg/m = K·φ² (φ em mm)


def peso_linear(bitola_mm: float) -> float:
    return PESO_LINEAR_K * bitola_mm**2


@dataclass
class Ferro:
    pos: str                      # "N1", "N2"...
    bitola_mm: float
    n: int
    comp: float                   # comprimento unitário (m), com ganchos e esperas
    descricao: str = ""

    @property
    def total(self) -> float:
        return self.n * self.comp

    @property
    def peso(self) -> float:
        return self.total * peso_linear(self.bitola_mm)


@dataclass
class ElementoDetalhado:
    nome: str
    tipo: str                     # "viga", "pilar", "laje", "sapata"
    ferros: list = field(default_factory=list)
    concreto_m3: float = 0.0
    forma_m2: float = 0.0
    avisos: list = field(default_factory=list)
    geometria: dict = field(default_factory=dict)   # dados para a prancha do elemento

    @property
    def peso_aco(self) -> float:
        return sum(f.peso for f in self.ferros)

    def quadro(self) -> list[dict]:
        return [dict(pos=f.pos, bitola_mm=f.bitola_mm, n=f.n, comp=f.comp, total=f.total, peso=f.peso)
                for f in self.ferros]

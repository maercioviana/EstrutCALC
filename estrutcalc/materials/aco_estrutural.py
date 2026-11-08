"""Aços estruturais para perfis (fy e fu em Pa)."""
from dataclasses import dataclass

from estrutcalc.core.units import MPa


@dataclass(frozen=True)
class AcoEstrutural:
    nome: str
    fy: float
    fu: float

    def __post_init__(self):
        if not (self.fy > 0 and self.fu >= self.fy):
            raise ValueError("Use fy > 0 e fu ≥ fy.")


A36 = AcoEstrutural("ASTM A36 / MR250", MPa(250), MPa(400))
A572_50 = AcoEstrutural("ASTM A572 Gr.50", MPa(345), MPa(450))
PREDEFINIDOS = {a.nome: a for a in (A36, A572_50)}

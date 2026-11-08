"""Aço para armadura passiva - NBR 6118:2023 item 8.3 (Es = 210 GPa)."""
from dataclasses import dataclass

from estrutcalc.core.units import MPa


@dataclass(frozen=True)
class Aco:
    nome: str = "CA-50"
    fyk_MPa: float = 500.0
    gamma_s: float = 1.15

    @property
    def fyd(self) -> float:
        return MPa(self.fyk_MPa) / self.gamma_s

    @property
    def es(self) -> float:
        return 210e9

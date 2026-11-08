"""Perfil I duplamente simétrico (soldado ou laminado com raios de concordância ignorados). SI: metros."""
import math
from dataclasses import dataclass


@dataclass(frozen=True)
class PerfilI:
    d: float    # altura total
    bf: float   # largura das mesas
    tf: float   # espessura das mesas
    tw: float   # espessura da alma

    def __post_init__(self):
        if min(self.d, self.bf, self.tf, self.tw) <= 0:
            raise ValueError("As dimensões do perfil devem ser maiores que zero.")
        if self.tw >= self.bf:
            raise ValueError("A espessura da alma deve ser menor que a largura das mesas.")
        if 2 * self.tf >= self.d:
            raise ValueError("As mesas não cabem na altura do perfil (2·tf ≥ d).")

    @property
    def h(self) -> float:
        """Altura livre da alma."""
        return self.d - 2 * self.tf

    @property
    def area(self) -> float:
        return 2 * self.bf * self.tf + self.h * self.tw

    @property
    def Ix(self) -> float:
        return (self.bf * self.d**3 - (self.bf - self.tw) * self.h**3) / 12

    @property
    def Iy(self) -> float:
        return (2 * self.tf * self.bf**3 + self.h * self.tw**3) / 12

    @property
    def Wx(self) -> float:
        return self.Ix / (self.d / 2)

    @property
    def Wy(self) -> float:
        return self.Iy / (self.bf / 2)

    @property
    def Zx(self) -> float:
        return self.bf * self.tf * (self.d - self.tf) + self.tw * self.h**2 / 4

    @property
    def Zy(self) -> float:
        return self.tf * self.bf**2 / 2 + self.h * self.tw**2 / 4

    @property
    def rx(self) -> float:
        return math.sqrt(self.Ix / self.area)

    @property
    def ry(self) -> float:
        return math.sqrt(self.Iy / self.area)

    @property
    def J(self) -> float:
        return (2 * self.bf * self.tf**3 + self.h * self.tw**3) / 3

    @property
    def Cw(self) -> float:
        return self.tf * self.bf**3 * (self.d - self.tf) ** 2 / 24

    @property
    def r0_quadrado(self) -> float:
        return self.rx**2 + self.ry**2

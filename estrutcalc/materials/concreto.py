"""Concreto - NBR 6118:2023 (itens 8.2 e 17.2). Pressupõe agregado granito/gnaisse (αE = 1,0).

Fórmulas de fct e módulos seguem o item 8.2 (iguais às da edição 2014); o autor confere no texto
oficial da norma. Parâmetros λ, η, ηcc conforme seção 12 do documento de projeto.
"""
import math
from dataclasses import dataclass

from estrutcalc.core.units import MPa


@dataclass(frozen=True)
class Concreto:
    fck_MPa: float
    gamma_c: float = 1.4

    def __post_init__(self):
        if not 20 <= self.fck_MPa <= 90:
            raise ValueError("fck deve estar entre 20 e 90 MPa (classes C20 a C90).")

    @property
    def fcd(self) -> float:
        return MPa(self.fck_MPa) / self.gamma_c

    @property
    def lam(self) -> float:
        f = self.fck_MPa
        return 0.8 if f <= 50 else 0.8 - (f - 50) / 400

    @property
    def eta(self) -> float:
        f = self.fck_MPa
        return 1.0 if f <= 50 else 1.0 - (f - 50) / 200

    @property
    def eta_cc(self) -> float:
        return min(1.0, (40 / self.fck_MPa) ** (1 / 3))

    @property
    def alpha_c(self) -> float:
        return 0.85 * self.eta

    @property
    def sigma_cd(self) -> float:
        return self.alpha_c * self.eta_cc * self.fcd

    @property
    def fct_m(self) -> float:
        f = self.fck_MPa
        v = 0.3 * f ** (2 / 3) if f <= 50 else 2.12 * math.log(1 + 0.11 * f)
        return MPa(v)

    @property
    def fct_inf(self) -> float:
        return 0.7 * self.fct_m

    @property
    def fctd(self) -> float:
        return self.fct_inf / self.gamma_c

    @property
    def eci(self) -> float:
        f = self.fck_MPa
        if f <= 50:
            return MPa(5600 * f ** 0.5)
        return MPa(21.5e3 * (f / 10 + 1.25) ** (1 / 3))

    @property
    def ecs(self) -> float:
        alpha_i = min(1.0, 0.8 + 0.2 * self.fck_MPa / 80)
        return alpha_i * self.eci

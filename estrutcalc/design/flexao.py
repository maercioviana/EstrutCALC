"""Dimensionamento à flexão simples, seção retangular, armadura simples - NBR 6118:2023.

Diagrama retangular simplificado (item 17.2.2): Md = b·λx·σcd·(d − λx/2).
Limite de ductilidade x/d (item 14.6.4.3): 0,45 (fck ≤ 50 MPa) ou 0,35 (fck > 50 MPa).
Armadura mínima: tabela 17.3 (retangular, CA-50) - valores conferidos pelo autor.
"""
import math

from estrutcalc.core.units import to_MPa
from estrutcalc.design.check import Check
from estrutcalc.materials.aco import Aco
from estrutcalc.materials.concreto import Concreto

# Tabela 17.3: ρmin (%) para fck = 20, 25, ..., 90 MPa
_RHO_MIN = [0.150, 0.150, 0.150, 0.164, 0.179, 0.194, 0.208, 0.211,
            0.219, 0.226, 0.233, 0.239, 0.245, 0.251, 0.256]


def rho_min(fck_MPa: float) -> float:
    """ρmin (fração) por interpolação linear na tabela 17.3."""
    pos = (fck_MPa - 20) / 5
    i = min(int(pos), len(_RHO_MIN) - 2)
    t = pos - i
    return (_RHO_MIN[i] * (1 - t) + _RHO_MIN[i + 1] * t) / 100


def dimensionar_flexao(md: float, b: float, h: float, d: float,
                       concreto: Concreto, aco: Aco, fator_as_min: float = 1.0) -> list[Check]:
    if b <= 0 or h <= 0 or d <= 0:
        raise ValueError("As dimensões b, h e d devem ser maiores que zero.")
    if d >= h:
        raise ValueError("A altura útil d deve ser menor que a altura h da seção.")
    md = abs(md)
    c, a = concreto, aco
    item = "NBR 6118:2023 17.2.2"
    checks = [Check("λ (profundidade do diagrama)", "λ = 0,8 − (fck−50)/400 se fck > 50", {"fck": c.fck_MPa},
                    c.lam, "", item),
              Check("σcd (tensão no concreto)", "σcd = αc·ηcc·fcd", {"αc": c.alpha_c, "ηcc": c.eta_cc,
                                                                    "fcd [MPa]": to_MPa(c.fcd)},
                    to_MPa(c.sigma_cd), "MPa", item)]
    a_min = fator_as_min * rho_min(c.fck_MPa) * b * h
    disc = d * d - 2 * md / (b * c.sigma_cd)
    lim = 0.45 if c.fck_MPa <= 50 else 0.35
    insuficiente = Check("Limite x/d", "x/d ≤ %.2f" % lim, {"Md [kN·m]": md / 1e3}, float("nan"), "",
                         "NBR 6118:2023 14.6.4.3", False,
                         "Seção insuficiente: aumente a seção ou use armadura dupla (fora do escopo da fase 1a).")
    if disc < 0:
        return checks + [insuficiente]
    y = d - math.sqrt(disc)
    xd = y / c.lam / d
    ok = xd <= lim
    checks.append(Check("Posição da linha neutra x/d", "x = λx/λ; λx = d − √(d² − 2Md/(b·σcd))",
                        {"λx [cm]": y * 100, "Md [kN·m]": md / 1e3}, xd, "", "NBR 6118:2023 14.6.4.3", ok,
                        "" if ok else insuficiente.mensagem))
    if not ok:
        return checks
    as_calc = md / (a.fyd * (d - y / 2))
    checks.append(Check("Armadura calculada As", "As = Md / (fyd·(d − λx/2))",
                        {"fyd [MPa]": to_MPa(a.fyd), "z [cm]": (d - y / 2) * 100}, as_calc, "m²", item))
    checks.append(Check("Armadura mínima As,min", "As,min = ρmin·b·h", {"ρmin [%]": rho_min(c.fck_MPa) * 100},
                        a_min, "m²", "NBR 6118:2023 17.3.5.2.1 (tabela 17.3)"))
    checks.append(Check("Armadura adotada As", "As = máx(As, As,min)", {}, max(as_calc, a_min), "m²", item, True))
    return checks

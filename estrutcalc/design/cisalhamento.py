"""Cisalhamento, Modelo I (θ = 45°) - NBR 6118:2023 item 17.4.2.2.

VRd2 = 0,27·αv2·fcd·b·d, αv2 = 1 − fck/250 (fck em MPa); Vc = Vc0 = 0,6·fctd·b·d;
Asw/s = (Vd − Vc)/(0,9·d·fywd), com fywd ≤ 435 MPa; ρsw,min = 0,2·fct,m/fywk.
Fórmulas conferidas pelo autor contra o texto oficial.
"""
from estrutcalc.core.units import MPa, to_MPa
from estrutcalc.design.check import Check
from estrutcalc.materials.aco import Aco
from estrutcalc.materials.concreto import Concreto

_ITEM = "NBR 6118:2023 17.4.2.2"


def dimensionar_cisalhamento(vd: float, b: float, d: float, concreto: Concreto,
                             aco_transversal: Aco) -> list[Check]:
    if b <= 0 or d <= 0:
        raise ValueError("As dimensões b e d devem ser maiores que zero.")
    vd = abs(vd)
    c = concreto
    fywd = min(aco_transversal.fyd, MPa(435))
    av2 = 1 - c.fck_MPa / 250
    vrd2 = 0.27 * av2 * c.fcd * b * d
    biela_ok = vd <= vrd2
    checks = [Check("Compressão da biela VRd2", "VRd2 = 0,27·αv2·fcd·b·d",
                    {"αv2": av2, "Vd [kN]": vd / 1e3}, vrd2, "N", _ITEM, biela_ok,
                    "" if biela_ok else "Esmagamento da biela: aumente a seção.")]
    if not biela_ok:
        return checks
    vc = 0.6 * c.fctd * b * d
    asw_min = 0.2 * c.fct_m / MPa(aco_transversal.fyk_MPa) * b
    checks.append(Check("Parcela Vc", "Vc = 0,6·fctd·b·d", {"fctd [MPa]": to_MPa(c.fctd)}, vc, "N", _ITEM))
    asw_calc = max(0.0, (vd - vc) / (0.9 * d * fywd))
    checks.append(Check("Armadura transversal calculada Asw/s", "Asw/s = (Vd − Vc)/(0,9·d·fywd)",
                        {"fywd [MPa]": to_MPa(fywd)}, asw_calc, "m²/m", _ITEM))
    checks.append(Check("Armadura transversal mínima Asw/s,min", "Asw/s,min = 0,2·fct,m/fywk·b",
                        {"fct,m [MPa]": to_MPa(c.fct_m)}, asw_min, "m²/m", "NBR 6118:2023 17.4.1.1.1"))
    checks.append(Check("Armadura transversal adotada Asw/s", "Asw/s = máx(calculada, mínima)", {},
                        max(asw_calc, asw_min), "m²/m", _ITEM, True))
    return checks

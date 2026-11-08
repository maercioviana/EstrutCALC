"""Análise e dimensionamento de laje maciça retangular (a UI só exibe o resultado)."""
import math
from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np

from estrutcalc.analysis.laje_fd import ResultadoLaje, resolver_laje
from estrutcalc.core.calculo import PSI2
from estrutcalc.core.laje import Laje
from estrutcalc.design.armadura import sugerir_barras
from estrutcalc.design.check import Check
from estrutcalc.design import servico as sv
from estrutcalc.design.combinacoes import combinar_ELS_quase_permanente, combinar_ultima
from estrutcalc.design.flexao import dimensionar_flexao
from estrutcalc.materials.aco import Aco
from estrutcalc.materials.concreto import Concreto

NU = 0.2  # coeficiente de Poisson do concreto (NBR 6118:2023 item 8.2.9)
PESO_ESPECIFICO = 25e3  # N/m³, concreto armado (NBR 6118 / NBR 6120)
COBRIMENTO_LAJE_CM = {"I": 2.0, "II": 2.5, "III": 3.5, "IV": 4.5}  # NBR 6118 tab. 7.2
H_MIN = 0.08  # piso não em balanço (item 13.2.4.1)
ROTULO_BORDA = {"x0": "x0 (esquerda)", "x1": "x1 (direita)", "y0": "y0 (inferior)", "y1": "y1 (superior)"}


@dataclass
class ResultadoLajeCalc:
    laje: Laje
    g_total: float
    qd: float
    q_els: float
    unitario: ResultadoLaje
    mx: np.ndarray          # N·m/m, combinação última
    my: np.ndarray
    w: np.ndarray           # m, combinação quase permanente
    md_x_pos: float
    md_y_pos: float
    md_neg: dict            # borda engastada -> |M| negativo máximo (N·m/m)
    flecha_max: float
    checks_por_grupo: dict = field(default_factory=dict)
    armaduras: dict = field(default_factory=dict)   # 'x_pos', 'y_pos', 'neg_<borda>' -> (φ mm, espaçamento cm)


@lru_cache(maxsize=16)
def _unitario(lx: float, ly: float, bordas: tuple) -> ResultadoLaje:
    return resolver_laje(lx, ly, dict(bordas), nu=NU)


def calcular_laje(l: Laje) -> ResultadoLajeCalc:
    if not (l.lx > 0 and l.ly > 0 and l.h > 0):
        raise ValueError("lx, ly e h da laje devem ser maiores que zero.")
    concreto, aco = Concreto(l.fck_MPa), Aco()
    g_total = l.g_adicional + (PESO_ESPECIFICO * l.h if l.peso_proprio else 0.0)
    qd = combinar_ultima(g_total, l.q)
    q_els = combinar_ELS_quase_permanente(g_total, l.q, PSI2)
    u = _unitario(l.lx, l.ly, tuple(sorted(l.bordas.items())))
    mx, my = u.mx * qd, u.my * qd
    D = concreto.ecs * l.h**3 / (12 * (1 - NU**2))
    w = u.w * q_els / D
    md_x, md_y = float(max(mx.max(), 0.0)), float(max(my.max(), 0.0))
    perfis = {"x0": mx[:, 0], "x1": mx[:, -1], "y0": my[0, :], "y1": my[-1, :]}
    md_neg = {b: float(-perfis[b].min()) for b in perfis if l.bordas[b] == "engastada" and perfis[b].min() < -1.0}

    d = l.h - COBRIMENTO_LAJE_CM[l.classe] / 100 - 0.015
    grupos: dict[str, list[Check]] = {}
    grupos["Espessura da laje"] = [Check(
        "Espessura mínima", "h ≥ 8 cm (piso não em balanço)", {"h [cm]": l.h * 100}, l.h * 100, "cm",
        "NBR 6118:2023 13.2.4.1", l.h >= H_MIN - 1e-9,
        "" if l.h >= H_MIN - 1e-9 else "Espessura menor que 8 cm: aumente h.")]
    grupos["Ações e combinações"] = [
        Check("Carga permanente total g", "g = g_adicional" + (" + 25 kN/m³·h" if l.peso_proprio else ""),
              {"g adicional [kN/m²]": l.g_adicional / 1e3}, g_total / 1e3, "kN/m²", "NBR 6120"),
        Check("Carga de cálculo (ELU)", "qd = 1,4·g + 1,4·q", {"q [kN/m²]": l.q / 1e3}, qd / 1e3, "kN/m²",
              "NBR 8681 / NBR 6118:2023 11.8")]
    momentos = [Check("Mx positivo máximo", "análise elástica de placa (diferenças finitas), ν = 0,2",
                      {"lx [m]": l.lx, "ly [m]": l.ly}, md_x, "N·m/m", "NBR 6118:2023 14.7"),
                Check("My positivo máximo", "idem", {}, md_y, "N·m/m", "NBR 6118:2023 14.7")]
    momentos += [Check(f"M negativo na borda {ROTULO_BORDA[b]}", "momento de engastamento", {}, v, "N·m/m",
                       "NBR 6118:2023 14.7") for b, v in md_neg.items()]
    grupos["Momentos de cálculo (por metro de largura)"] = momentos

    detalhes: list[Check] = []
    armaduras: dict = {}

    def dimensionar(titulo, md, fator, rotulo, chave):
        cs = dimensionar_flexao(md, 1.0, l.h, d, concreto, aco, fator_as_min=fator)
        grupos[titulo] = cs
        adotada = next((c for c in cs if "adotada" in c.nome), None)
        if adotada is not None:
            phi, s = sugerir_barras(adotada.resultado, l.h)
            armaduras[chave] = (phi, s)
            area = np.pi * (phi * 1e-3) ** 2 / 4 / (s / 100)
            detalhes.append(Check(f"{rotulo}: φ{phi:g} c/{s:g} cm", "φ e espaçamento ≥ 8 cm, ≤ min(2h; 20 cm)",
                                  {"As adotada [cm²/m]": adotada.resultado * 1e4}, area, "m²/m",
                                  "NBR 6118:2023 20.1", s <= min(2 * l.h, 0.20) * 100 + 1e-9))

    dimensionar("Flexão – direção x, armadura positiva (inferior)", md_x, 0.67, "Armadura x positiva", "x_pos")
    dimensionar("Flexão – direção y, armadura positiva (inferior)", md_y, 0.67, "Armadura y positiva", "y_pos")
    for b, v in md_neg.items():
        dimensionar(f"Flexão – armadura negativa na borda {ROTULO_BORDA[b]} (superior)", v, 1.0,
                    f"Armadura negativa {b}", f"neg_{b}")
    if detalhes:
        grupos["Detalhamento sugerido (por metro)"] = detalhes
    wmax = float(w.max())
    grupos["Flecha elástica (informativa, sem fissuração)"] = [Check(
        "Flecha máxima elástica", "w do modelo de placa com D = Ecs·h³/(12(1−ν²)) e g + ψ2·q",
        {"ψ2": PSI2, "lmin/w": min(l.lx, l.ly) / wmax if wmax > 0 else float("inf")}, wmax, "m",
        "NBR 6118:2023 13.3 (verificação completa de ELS em fase posterior)")]
    if armaduras:
        q_freq = combinar_ELS_quase_permanente(g_total, l.q, sv.PSI1)
        grupos["Fissuração e flecha com seção fissurada (ELS)"] = _servico_laje(l, concreto, d, armaduras, u, q_freq, q_els, wmax)
    return ResultadoLajeCalc(l, g_total, qd, q_els, u, mx, my, w, md_x, md_y, md_neg, wmax, grupos, armaduras)


def _servico_laje(l, concreto, d, armaduras, u, q_freq, q_els, wmax) -> list[Check]:
    """ELS-W (frequente) das armaduras positivas e flecha com seção fissurada (quase permanente), por metro de largura."""
    cob = COBRIMENTO_LAJE_CM[l.classe] / 100
    mr, ic = sv.momento_fissuracao(1.0, l.h, concreto.fct_m)
    lim = sv.WK_LIMITE_MM.get(l.classe, 0.3)
    checks, ieqs = [], []
    for chave, campo in (("x_pos", u.mx), ("y_pos", u.my)):
        if chave not in armaduras:
            continue
        phi_mm, s_cm = armaduras[chave]
        phi, s = phi_mm / 1000, s_cm / 100
        a1 = math.pi * phi**2 / 4
        as_m = a1 / s
        x, i2 = sv.estadio2(1.0, d, as_m, concreto.ecs)
        m_freq = float(max(campo.max(), 0.0)) * q_freq
        ma = float(max(campo.max(), 0.0)) * q_els
        ss = sv.tensao_aco(m_freq, d, x, i2, concreto.ecs)
        rho = sv.rho_ri(a1, s, cob, phi, l.h, x)
        wk = sv.abertura_fissura(ss, phi, rho, concreto.fct_m)["wk"]
        ieqs.append(sv.rigidez_equivalente(ma, mr, ic, i2))
        checks.append(Check(f"Abertura de fissuras wk, direção {chave[0]} (limite {lim:g} mm)",
                            "ELS-W com g + 0,4q; σs no estádio II", {"σs [MPa]": ss / 1e6, "φ [mm]": phi_mm, "ρri": rho}, wk, "m", sv.ITEM,
                            wk * 1000 <= lim, "" if wk * 1000 <= lim else f"wk acima de {lim:g} mm: use barras mais finas e juntas."))
    if ieqs:
        ieq = min(ieqs)
        fl = sv.flecha_fissurada(wmax, ic, ieq)
        lmin = min(l.lx, l.ly)
        checks.append(Check("Flecha total com seção fissurada", "δ = δ(Ic)·(Ic/Ieq)·(1 + Δξ), Ieq de Branson (a direção mais fissurada); limite lmin/250",
                            {"Ieq/Ic": ieq / ic, "αf": fl["alfa_f"], "lmin/250 [mm]": lmin / 250 * 1000}, fl["total"], "m", sv.ITEM,
                            fl["total"] <= lmin / 250, "" if fl["total"] <= lmin / 250 else "Flecha total acima de lmin/250: aumente a espessura."))
    return checks

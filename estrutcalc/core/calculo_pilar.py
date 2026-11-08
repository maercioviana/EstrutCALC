"""Verificação e dimensionamento automático de pilar retangular de concreto armado (NBR 6118:2023)."""
import math
from dataclasses import dataclass, field

from estrutcalc.core.pilar import Pilar
from estrutcalc.design.check import Check
from estrutcalc.design.pilar import (alfa_b, esbeltez, lambda1, m1d_min, momento_total_padrao)
from estrutcalc.design.secao_pilar import Barra, curva_NM, layout_barras, momento_resistente
from estrutcalc.materials.aco import Aco
from estrutcalc.materials.concreto import Concreto

GAMMA_F = 1.4
COBRIMENTO_PILAR_CM = {"I": 2.5, "II": 3.0, "III": 4.0, "IV": 5.0}  # NBR 6118 tab. 7.2
BITOLAS = (10.0, 12.5, 16.0, 20.0, 25.0)
ESTRIBOS = (5.0, 6.3, 8.0, 10.0)
ESPACAMENTO_LIVRE_MIN = 0.023  # m: máx(2 cm; φ; 1,2·dmax agregado ≈ 2,3 cm)
DIM_MIN, DIM_ABS = 0.19, 0.14
LIMITE_LAMBDA = 90.0
ITEM = "NBR 6118:2023"


@dataclass
class ResultadoPilarCalc:
    pilar: Pilar
    nd: float
    lambdas: dict
    lambdas1: dict
    alfas: dict
    m1d: dict
    md_tot: dict
    barras: list = field(default_factory=list)
    config: tuple | None = None          # (phi mm, n_b, n_h)
    as_adotada: float = float("nan")
    mrd: dict = field(default_factory=dict)
    interacao: float = float("nan")
    curvas: dict = field(default_factory=dict)  # direção -> (N, M) da seção adotada
    checks_por_grupo: dict = field(default_factory=dict)


def _candidatos(b, h, cob, ac, nd, aco, limite_as_min):
    cands = []
    for phi in BITOLAS:
        d_linha = cob + 0.005 + phi * 1e-3 / 2
        a_bar = math.pi * (phi * 1e-3) ** 2 / 4
        for n_b in range(2, 9):
            for n_h in range(2, 9):
                n = 2 * n_b + 2 * n_h - 4
                area = n * a_bar
                if area < limite_as_min or area > 0.08 * ac:
                    continue
                livre_b = (b - 2 * d_linha) / (n_b - 1) - phi * 1e-3
                livre_h = (h - 2 * d_linha) / (n_h - 1) - phi * 1e-3
                if min(livre_b, livre_h) < max(ESPACAMENTO_LIVRE_MIN, phi * 1e-3):
                    continue
                cands.append((area, phi, n_b, n_h, d_linha))
    return sorted(cands)


def calcular_pilar(p: Pilar) -> ResultadoPilarCalc:
    if min(p.b, p.h) < DIM_ABS:
        raise ValueError("A menor dimensão do pilar não pode ser inferior a 14 cm (NBR 6118:2023 13.2.3).")
    if not (p.le_h > 0 and p.le_b > 0 and p.h > 0 and p.b > 0):
        raise ValueError("Dimensões e comprimentos de flambagem devem ser maiores que zero.")
    if not p.nk > 0:
        raise ValueError("A força normal deve ser de compressão (Nk > 0).")
    if p.fck_MPa > 50:
        raise ValueError("Pilares com fck > 50 MPa ainda não são calculados (a fase 3 cobre C20 a C50).")
    concreto, aco = Concreto(p.fck_MPa), Aco()
    ac = p.b * p.h
    nd = GAMMA_F * p.nk
    cob = COBRIMENTO_PILAR_CM[p.classe] / 100
    dados = {"h": (p.h, p.le_h, p.ma_h, p.mb_h), "b": (p.b, p.le_b, p.ma_b, p.mb_b)}
    lam, lam1, alfa, m1d, mdtot = {}, {}, {}, {}, {}
    g_dim, g_esf = [], []
    g_dim.append(Check("Dimensão mínima", "menor lado ≥ 19 cm (14 cm ≤ lado < 19 cm exige γn, fora do escopo)",
                       {"b [cm]": p.b * 100, "h [cm]": p.h * 100}, min(p.b, p.h) * 100, "cm",
                       f"{ITEM} 13.2.3", min(p.b, p.h) >= DIM_MIN - 1e-9,
                       "" if min(p.b, p.h) >= DIM_MIN - 1e-9 else
                       "Menor lado abaixo de 19 cm: a norma exige majorar os esforços (γn); calculado sem γn."))
    g_esf.append(Check("Força normal de cálculo Nd", "Nd = γf·Nk, γf = 1,4", {"Nk [kN]": p.nk / 1e3}, nd, "N",
                       f"{ITEM} 11.8"))
    projeto_possivel = True
    for d, (h_dir, le, ma, mb) in dados.items():
        ma, mb = GAMMA_F * ma, GAMMA_F * mb
        lam[d] = esbeltez(le, h_dir)
        m_min = m1d_min(nd, h_dir)
        m1a = max(abs(ma), abs(mb))
        ab = alfa_b(ma, mb)
        if m1a < m_min:
            m1a, ab = m_min, 1.0
        m1d[d], alfa[d] = m1a, ab
        lam1[d] = lambda1(nd, m1a, h_dir, ab)
        ok = lam[d] <= LIMITE_LAMBDA
        classe = "curto (sem 2ª ordem local)" if lam[d] <= lam1[d] else "medianamente esbelto (pilar-padrão)"
        g_dim.append(Check(f"Esbeltez direção {d}", "λ = le·√12/h; dispensa 2ª ordem se λ ≤ λ1",
                           {"le [m]": le, "h [cm]": h_dir * 100, "λ1": lam1[d], "αb": ab},
                           lam[d], "", f"{ITEM} 15.8.2", ok,
                           f"{classe}" if ok else "λ > 90: o método do pilar-padrão com curvatura aproximada "
                                                   "não se aplica; use método mais rigoroso (fora do escopo)."))
        g_esf.append(Check(f"Momento mínimo direção {d}", "M1d,min = Nd·(0,015 + 0,03·h)", {"h [cm]": h_dir * 100},
                           m_min, "N·m", f"{ITEM} 15.8.3.3.3"))
        if not ok:
            projeto_possivel = False
            mdtot[d] = float("nan")
            continue
        mdtot[d] = m1a if lam[d] <= lam1[d] else momento_total_padrao(nd, m1a, ab, ac, h_dir, le, concreto)
        g_esf.append(Check(f"Momento total de cálculo direção {d}",
                           "Md,tot = αb·M1d,A + Nd·le²/10·(1/r) ≥ M1d,A" if lam[d] > lam1[d] else "Md = M1d,A (≥ M1d,min)",
                           {"M1d,A [kN·m]": m1a / 1e3, "αb": ab}, mdtot[d], "N·m", f"{ITEM} 15.8.3.3.2"))
    grupos = {"Dimensões e esbeltez": g_dim, "Esforços de cálculo": g_esf}
    res = ResultadoPilarCalc(p, nd, lam, lam1, alfa, m1d, mdtot, checks_por_grupo=grupos)
    if not projeto_possivel:
        return res

    as_min = max(0.15 * nd / aco.fyd, 0.004 * ac)
    cands = _candidatos(p.b, p.h, cob, ac, nd, aco, as_min)

    def avaliar(c):
        area, phi, n_b, n_h, d_linha = c
        bs = layout_barras(p.b, p.h, n_b, n_h, phi, d_linha)
        mrd = {d: momento_resistente(p.b, p.h, bs, concreto, aco, nd, d) for d in ("h", "b")}
        soma = sum((mdtot[d] / mrd[d]) if mrd[d] > 0 else math.inf for d in ("h", "b") if mdtot[d] > 1e-9)
        return soma, bs, mrd

    escolhido = None
    if cands and avaliar(cands[-1])[0] <= 1.0:
        lo, hi = 0, len(cands) - 1  # candidatos ordenados por área: busca binária da menor que passa
        while lo < hi:
            meio = (lo + hi) // 2
            if avaliar(cands[meio])[0] <= 1.0:
                hi = meio
            else:
                lo = meio + 1
        soma, bs, mrd = avaliar(cands[lo])
        escolhido = (cands[lo], soma, bs, mrd)
    grupo_as = [Check("Armadura mínima As,min", "As,min = máx(0,15·Nd/fyd; 0,4 %·Ac)", {"Nd [kN]": nd / 1e3},
                      as_min, "m²", f"{ITEM} 17.3.5.3.1"),
                Check("Armadura máxima As,max", "As,max = 8 %·Ac", {"Ac [cm²]": ac * 1e4}, 0.08 * ac, "m²",
                      f"{ITEM} 17.3.5.3.1")]
    if escolhido is None:
        grupo_as.append(Check("Seção", "nenhuma disposição até 8 % de armadura atende a Nd e Md", {}, float("nan"), "",
                              f"{ITEM} 17.2.5", False,
                              "Seção insuficiente: aumente as dimensões ou o fck."))
        grupos["Armadura longitudinal"] = grupo_as
        return res
    (area, phi, n_b, n_h, d_linha), soma, bs, mrd = escolhido
    n = len(bs)
    grupo_as.append(Check(f"Armadura adotada: {n}φ{phi:g} (n_b = {n_b}, n_h = {n_h})",
                          "menor armadura do perímetro que atende a interação", {"taxa [%]": area / ac * 100},
                          area, "m²", f"{ITEM} 17.2.5", True))
    grupos["Armadura longitudinal"] = grupo_as
    grupos["Flexão composta oblíqua (interação)"] = [
        *[Check(f"Momento resistente MRd direção {d}", "compatibilidade de deformações, Nrd = Nd",
                {"Nd [kN]": nd / 1e3}, mrd[d], "N·m", f"{ITEM} 17.2.2") for d in ("h", "b")],
        Check("Interação", "Md,h/MRd,h + Md,b/MRd,b ≤ 1 (α = 1, simplificação conservadora)",
              {"Md,h [kN·m]": mdtot["h"] / 1e3, "Md,b [kN·m]": mdtot["b"] / 1e3}, soma, "", f"{ITEM} 17.2.5.2",
              soma <= 1.0)]
    phi_t = next(e for e in ESTRIBOS if e >= max(5.0, phi / 4) - 1e-9)
    s = math.floor(min(0.20, min(p.b, p.h), 12 * phi * 1e-3) * 200) / 2  # cm, múltiplo de 0,5
    grupos["Estribos"] = [Check(f"Estribos sugeridos: φ{phi_t:g} c/{s:g} cm",
                                "φt ≥ máx(5 mm; φl/4); s ≤ mín(20 cm; menor lado; 12φl)",
                                {"φl [mm]": phi, "s [cm]": s}, phi_t, "mm", f"{ITEM} 18.4.3", True)]
    res.barras, res.config, res.as_adotada, res.mrd, res.interacao = bs, (phi, n_b, n_h), area, mrd, soma
    res.curvas = {d: curva_NM(p.b, p.h, bs, concreto, aco, d) for d in ("h", "b")}
    return res

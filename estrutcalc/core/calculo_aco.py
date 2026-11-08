"""Verificação de barra de aço de perfil I (a UI só exibe o resultado)."""
from dataclasses import dataclass, field

from estrutcalc.core.barra_aco import BarraAco
from estrutcalc.design import aco_nbr8800 as n
from estrutcalc.design.check import Check
from estrutcalc.design.perfil_i import PerfilI
from estrutcalc.materials.aco_estrutural import AcoEstrutural
from estrutcalc.core.units import MPa

ITEM = n.EDICAO
LIM_FLECHA = 350  # L/350 (NBR 8800 anexo C, vigas de piso)


@dataclass
class ResultadoAco:
    barra: BarraAco
    perfil: PerfilI
    utilizacao: dict = field(default_factory=dict)   # verificação -> solicitação/resistência
    checks_por_grupo: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return all(c.ok is not False for cs in self.checks_por_grupo.values() for c in cs)


def _prop(perfil: PerfilI) -> list[Check]:
    return [Check("Área da seção Ag", "Ag = 2·bf·tf + h·tw", {"h [mm]": perfil.h * 1e3}, perfil.area, "m²", "geometria"),
            Check("Inércia Ix", "Ix = (bf·d³ − (bf − tw)·h³)/12", {}, perfil.Ix, "m⁴", "geometria"),
            Check("Módulo plástico Zx", "Zx = bf·tf·(d − tf) + tw·h²/4", {}, perfil.Zx, "m³", "geometria"),
            Check("Raios de giração rx / ry", "r = √(I/A)", {"ry [mm]": perfil.ry * 1e3}, perfil.rx, "m", "geometria")]


def calcular_barra_aco(b: BarraAco) -> ResultadoAco:
    perfil = PerfilI(b.d, b.bf, b.tf, b.tw)           # ValueError se dimensões inválidas
    if not b.fy_MPa > 0:
        raise ValueError("fy deve ser maior que zero.")
    aco = AcoEstrutural(b.aco_nome, MPa(b.fy_MPa), MPa(max(b.fu_MPa, b.fy_MPa)))
    if min(b.klx, b.kly, b.klz, b.lb) <= 0:
        raise ValueError("Comprimentos de flambagem e destravado devem ser maiores que zero.")
    res = ResultadoAco(b, perfil)
    g, util = res.checks_por_grupo, res.utilizacao
    g["Perfil"] = _prop(perfil)

    def cheque(nome, formula, sd, rd, unidade, item_extra, valores=None, ok_msg=""):
        u = abs(sd) / rd if rd > 0 else float("inf")
        return Check(nome, formula, {"Sd": abs(sd) / (1e3 if unidade in ("N", "N·m") else 1), **(valores or {})}, rd,
                     unidade, f"{ITEM} {item_extra}", u <= 1.0, ok_msg if u <= 1.0 else
                     f"Solicitação acima da resistência (Sd/Rd = {u:.2f}).")

    # ---- tração e compressão
    if b.nsd < 0:
        t = n.resistencia_tracao(perfil, aco, b.area_furos)
        esb = max(b.klx / perfil.rx, b.kly / perfil.ry)
        g["Tração"] = [
            cheque("Resistência à tração Nt,Rd", "Nt,Rd = mín(Ag·fy/γa1; Ae·fu/γa2)", b.nsd, t["N_rd"], "N", "5.2"),
            Check("Estado limite governante", "escoamento da seção bruta ou ruptura da seção líquida",
                  {"Nt,Rd escoamento [kN]": t["escoamento"] / 1e3, "Nt,Rd ruptura [kN]": t["ruptura"] / 1e3},
                  0.0, "", f"{ITEM} 5.2.2", None, t["governa"]),
            Check("Esbeltez da barra tracionada", "L/r ≤ 300", {"L/r": esb}, esb, "", f"{ITEM} 5.2.8",
                  esb <= n.PARAMETROS["lambda_max_tracao"],
                  "" if esb <= 300 else "Esbeltez acima de 300.")]
        util["Tração"] = abs(b.nsd) / t["N_rd"]
        nc = None
    elif b.nsd > 0:
        c = n.resistencia_compressao(perfil, aco, b.laminado, b.klx, b.kly, b.klz)
        g["Compressão"] = [
            cheque("Resistência à compressão Nc,Rd", "Nc,Rd = χ·Q·Ag·fy/γa1",
                   b.nsd, c["N_rd"], "N", "5.3", {"χ": c["chi"], "Q": c["Q"]["Q"], "λ0": c["lambda0"]}),
            Check("Esbeltez da barra comprimida", "KL/r ≤ 200", {"KL/rx": c["lam_x"], "KL/ry": c["lam_y"]},
                  c["lam_max"], "", f"{ITEM} 5.3.4.1", c["lam_max"] <= n.PARAMETROS["lambda_max_compressao"],
                  "" if c["lam_max"] <= 200 else "Esbeltez acima de 200."),
            Check("Modo governante", "menor entre Nex, Ney, Nez", {"Ne [kN]": c["Ne"] / 1e3}, 0.0, "", f"{ITEM} E.1",
                  None, c["governa"])]
        util["Compressão"] = abs(b.nsd) / c["N_rd"]
        nc = c["N_rd"]
    else:
        nc = None

    # ---- flexão
    mx_rd = my_rd = None
    precisa_flexao = b.mx_sd != 0 or b.my_sd != 0
    try:
        mx = n.momento_x(perfil, aco, b.laminado, b.lb, b.cb)
        mx_rd = mx["M_rd"]
    except ValueError as e:
        g["Flexão"] = [Check("Flexão em torno de x", "FLA/FLM/FLT", {}, float("nan"), "", f"{ITEM} G.2", False, str(e))]
        mx = None
    if mx is not None:
        my = n.momento_y(perfil, aco, b.laminado)
        my_rd = my["M_rd"]
        if precisa_flexao or b.nsd != 0:
            g["Flexão"] = [
                cheque("Momento resistente Mx,Rd", "Mx,Rd = mín(Mn,FLA; Mn,FLM; Mn,FLT)/γa1", b.mx_sd, mx_rd, "N·m",
                       "5.4 e G.2", {"Cb": b.cb, "Lb [m]": b.lb, "Lp [m]": mx["Lp"], "Lr [m]": mx["Lr"]}),
                Check("Estado limite governante em x", f"mesa {mx['classe_mesa']}, alma {mx['classe_alma']}", {},
                      0.0, "", f"{ITEM} G.2", None, mx["governa"]),
                cheque("Momento resistente My,Rd", "My,Rd = Mn,FLM/γa1 (≤ 1,5·Wy·fy)", b.my_sd, my_rd, "N·m",
                       "5.4 e G.2", {})]
            util["Flexão Mx"] = abs(b.mx_sd) / mx_rd
            if b.my_sd:
                util["Flexão My"] = abs(b.my_sd) / my_rd
    # ---- cortante
    v = n.cortante(perfil, aco)
    if b.vsd != 0:
        g["Cortante"] = [cheque("Cortante resistente Vd,Rd", "Vn = Vpl, λp/λ·Vpl ou 1,24·(λp/λ)²·Vpl; Vd,Rd = Vn/γa1",
                                b.vsd, v["V_rd"], "N", "5.4.3", {"h/tw": v["lam"], "λp": v["lam_p"], "λr": v["lam_r"]})]
        util["Cortante"] = abs(b.vsd) / v["V_rd"]
    # ---- interação
    if b.nsd != 0 and precisa_flexao and mx_rd:
        nrd = nc if b.nsd > 0 else n.resistencia_tracao(perfil, aco, b.area_furos)["N_rd"]
        valor = n.interacao(b.nsd, nrd, b.mx_sd, mx_rd, b.my_sd, my_rd)
        g["Flexão composta"] = [Check("Interação N + M", "Nsd/Nrd + 8/9·(Mx/Mxrd + My/Myrd) ≤ 1 (ou Nsd/2Nrd + ...)",
                                      {"Nsd/Nrd": abs(b.nsd) / nrd}, valor, "", f"{ITEM} 5.5.1.2", valor <= 1.0,
                                      "" if valor <= 1.0 else f"Interação acima de 1 ({valor:.2f}).")]
        util["Interação N+M"] = valor
    # ---- flecha
    if b.vao > 0 and b.q_servico > 0:
        delta = 5 * b.q_servico * b.vao**4 / (384 * n.E_ACO * perfil.Ix)
        lim = b.vao / LIM_FLECHA
        g["Flecha (serviço)"] = [Check("Flecha máxima da viga biapoiada", f"δ = 5·q·L⁴/(384·E·Ix) ≤ L/{LIM_FLECHA}",
                                       {"L [m]": b.vao, "q [kN/m]": b.q_servico / 1e3, "limite [mm]": lim * 1e3},
                                       delta, "m", f"{ITEM} anexo C", delta <= lim,
                                       "" if delta <= lim else "Flecha acima do limite.")]
        util["Flecha"] = delta / lim
    if not util:
        util["(sem esforços)"] = 0.0
    return res

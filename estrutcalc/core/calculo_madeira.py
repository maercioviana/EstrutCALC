"""Verificação de peça de madeira de seção retangular (a UI só exibe o resultado)."""
from dataclasses import dataclass, field

from estrutcalc.core.barra_madeira import BarraMadeira
from estrutcalc.core.units import MPa
from estrutcalc.design import madeira_nbr7190 as m
from estrutcalc.design.check import Check
from estrutcalc.materials.madeira import KMOD1, KMOD2, ClasseMadeira, kmod


@dataclass
class ResultadoMadeira:
    barra: BarraMadeira
    secao: m.SecaoRet
    kmod: float
    resistencias: dict
    utilizacao: dict = field(default_factory=dict)
    checks_por_grupo: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return all(c.ok is not False for cs in self.checks_por_grupo.values() for c in cs)


def calcular_barra_madeira(b: BarraMadeira) -> ResultadoMadeira:
    s = m.SecaoRet(b.b, b.h)
    if min(b.fc0k_MPa, b.ft0k_MPa, b.fv0k_MPa, b.ec0m_MPa) <= 0:
        raise ValueError("As resistências e o módulo de elasticidade devem ser maiores que zero.")
    if min(b.l0x, b.l0y) <= 0:
        raise ValueError("Os comprimentos de flambagem devem ser maiores que zero.")
    km = kmod(b.carregamento, b.umidade)
    classe = ClasseMadeira(b.classe_nome, MPa(b.fc0k_MPa), MPa(b.ft0k_MPa), MPa(b.fv0k_MPa), MPa(b.ec0m_MPa))
    f = m.resistencias_de_calculo(classe, km)
    res = ResultadoMadeira(b, s, km, f)
    g, util = res.checks_por_grupo, res.utilizacao
    g["Material"] = [
        Check("Coeficiente kmod", "kmod = kmod,1·kmod,2 (sem kmod,3)", {"kmod,1": KMOD1[b.carregamento], "kmod,2": KMOD2[b.umidade]}, km, "",
              f"{m.ED_2022} (kmod,1 e kmod,2 exceto longa duração: {m.ED_1997})"),
        Check("Resistências de cálculo", "fd = kmod·fk/γw",
              {"fc0d [MPa]": f["fc0d"] / 1e6, "ft0d [MPa]": f["ft0d"] / 1e6, "fv0d [MPa]": f["fv0d"] / 1e6,
               "fmd [MPa]": f["fmd"] / 1e6, "Ec0,ef [MPa]": f["ec0ef"] / 1e6}, f["fc0d"] / 1e6, "MPa",
              f"γw: {m.ED_1997}; fmd = fc0d: {m.ED_2022}")]

    def ver(nome, formula, u, item, valores=None, msg_ok=""):
        return Check(nome, formula, valores or {}, u, "", item, u <= 1.0, msg_ok if u <= 1.0 else
                     f"Solicitação acima da resistência (razão = {u:.2f}).")

    flex = b.mx != 0 or b.my != 0
    if b.nd < 0:
        if flex:
            r = m.flexo_tracao(b.nd, b.mx, b.my, s, f["ft0d"], f["fmd"])
            g["Flexo-tração"] = [ver("Razão de flexo-tração", "σNt/ft0d + σMx/fmd + kM·σMy/fmd ≤ 1", r["util"], r["item"])]
            util["Flexo-tração"] = r["util"]
        else:
            r = m.tracao(b.nd, s, f["ft0d"])
            g["Tração"] = [ver("Razão de tração", "σt = Nd/A ≤ ft0d", r["util"], r["item"], {"σt [MPa]": r["sigma"] / 1e6})]
            util["Tração"] = r["util"]
    elif b.nd > 0:
        r = m.compressao(b.nd, b.mx, b.my, b.l0x, b.l0y, s, f["fc0d"], f["ec0ef"])
        msg = ""
        if r["fora_escopo"]:
            msg = (f"λ = {r['lambda_max']:.0f} > 80: peça esbelta. As equações de estabilidade da NBR 7190-1:2022 "
                   "não foram obtidas; verifique pelo texto da norma.")
        elif r.get("mensagem"):
            msg = r["mensagem"]
        chk = ver("Razão de compressão" + ("" if not flex else " com flexão"),
                  "σNd/fc0d + σMx/fc0d + kM·σMy/fc0d ≤ 1 (peça " + r["classe"] + ")", r["util"], r["item"],
                  {"λx": r["lambda_x"], "λy": r["lambda_y"]})
        if msg:
            chk.ok, chk.mensagem = False, msg
        chk.resultado = r["util"] if r["util"] != float("inf") else float("nan")
        lim = Check("Esbeltez máxima", "λ ≤ 140", {"λ": r["lambda_max"]}, r["lambda_max"], "", m.ED_1997,
                    r["lambda_max"] <= m.P["lambda_max"], "" if r["lambda_max"] <= 140 else "λ acima de 140.")
        g["Compressão"] = [chk, lim]
        util["Compressão"] = r["util"]
    elif flex:
        r = m.flexao(b.mx, b.my, s, f["fmd"])
        g["Flexão"] = [ver("Razão de flexão", "σx/fmd + kM·σy/fmd ≤ 1 e kM·σx/fmd + σy/fmd ≤ 1", r["util"], r["item"],
                           {"σx [MPa]": r["sigma_x"] / 1e6, "σy [MPa]": r["sigma_y"] / 1e6})]
        util["Flexão"] = r["util"]
    if b.nd != 0 and flex and b.nd > 0:
        pass
    if b.vd != 0:
        r = m.cisalhamento(b.vd, s, f["fv0d"])
        g["Cisalhamento"] = [ver("Razão de cisalhamento", "τd = 1,5·Vd/(b·h) ≤ fv0d", r["util"], r["item"],
                                 {"τd [MPa]": r["tau"] / 1e6})]
        util["Cisalhamento"] = r["util"]
    if b.vao > 0 and b.q_servico > 0:
        r = m.flecha(b.q_servico, b.vao, f["ec0ef"], s.Ix)
        g["Flecha (serviço)"] = [Check("Flecha máxima da viga biapoiada", f"δ = 5·q·L⁴/(384·Ec0,ef·Ix) ≤ L/{m.P['limite_flecha']:g}",
                                       {"L [m]": b.vao, "limite [mm]": r["limite"] * 1e3}, r["delta"], "m", r["item"],
                                       r["util"] <= 1.0, "" if r["util"] <= 1.0 else "Flecha acima do limite.")]
        util["Flecha"] = r["util"]
    if not util:
        util["(sem esforços)"] = 0.0
    return res

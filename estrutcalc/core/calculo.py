"""Orquestra a análise e o dimensionamento de um projeto de viga (a UI só exibe o resultado)."""
import math
from dataclasses import dataclass, field

from estrutcalc.analysis.solver1d import Resultado1D, resolver
from estrutcalc.core.viga import Apoio, CargaDistribuida, CargaPontual, Viga
from estrutcalc.design.check import Check
from estrutcalc.design.cisalhamento import dimensionar_cisalhamento
from estrutcalc.design.combinacoes import combinar_ELS_quase_permanente, combinar_ultima
from estrutcalc.design import servico as sv
from estrutcalc.design.flexao import dimensionar_flexao
from estrutcalc.io.projeto import Projeto
from estrutcalc.materials.aco import Aco
from estrutcalc.materials.concreto import Concreto

PSI2 = 0.3  # edifícios residenciais (NBR 6118 tab. 11.2) - o autor confere
COBRIMENTO_CM = {"I": 2.5, "II": 3.0, "III": 4.0, "IV": 5.0}  # vigas, NBR 6118 tab. 7.2
AVISO = "Ferramenta de apoio; o engenheiro responsável confere e assina (ART/RRT)."


@dataclass
class ResultadoCalculo:
    resultado: Resultado1D          # combinação última (esforços de cálculo)
    resultado_els: Resultado1D      # combinação quase permanente (flecha elástica)
    md_pos: float
    md_neg: float
    vd: float
    checks_por_grupo: dict = field(default_factory=dict)


def viga_de_vaos(vaos: list[float], balanco: float, apoio_inicial: str, ei: float = 1e7) -> Viga:
    if not vaos or any(v <= 0 for v in vaos):
        raise ValueError("Cada vão deve ser maior que zero.")
    if balanco < 0:
        raise ValueError("O balanço não pode ser negativo.")
    x, apoios = 0.0, [Apoio(0.0, apoio_inicial)]
    for v in vaos:
        x += v
        apoios.append(Apoio(round(x, 9), "articulado"))
    return Viga(round(x + balanco, 9), ei, apoios)


def projeto_padrao() -> Projeto:
    viga = viga_de_vaos([5.0], 0.0, "articulado")
    secao = {"b": 0.20, "h": 0.50, "d": d_estimado(0.50, "II"), "classe": "II", "cobrimento": 0.03}
    return Projeto("Projeto 1", viga, secao, 25.0, "CA-50", 10e3, 5e3)


def d_estimado(h: float, classe: str) -> float:
    """d ≈ h − cobrimento − 1,5 cm (estribo 5 mm + metade de barra de 20 mm)."""
    return h - COBRIMENTO_CM[classe] / 100 - 0.015


def calcular_projeto(p: Projeto) -> ResultadoCalculo:
    s = p.secao
    b, h, d = s["b"], s["h"], s["d"]
    if b <= 0 or h <= 0 or d <= 0 or d >= h:
        raise ValueError("Seção inválida: use b > 0, h > 0 e 0 < d < h.")
    concreto, aco = Concreto(p.fck_MPa), Aco()
    ei = concreto.ecs * b * h**3 / 12
    L = p.viga.comprimento
    base = Viga(L, ei, p.viga.apoios)
    qd = combinar_ultima(p.cargas_g, p.cargas_q)
    qels = combinar_ELS_quase_permanente(p.cargas_g, p.cargas_q, PSI2)
    if L <= 0:
        raise ValueError("O comprimento da viga deve ser maior que zero.")
    def fator_elu(tipo):
        return 1.4

    def fator_els(tipo):
        return 1.0 if tipo == "g" else PSI2

    def montar(q_unif, fator, extras_dist, extras_pont):
        dist = [CargaDistribuida(0, L, q_unif)] if q_unif else []
        dist += [CargaDistribuida(c.x0, c.x1, c.q * fator(c.tipo), c.tipo) for c in extras_dist]
        pont = [CargaPontual(c.x, c.P * fator(c.tipo), c.tipo) for c in extras_pont]
        return Viga(L, ei, base.apoios, dist, pont)

    r = resolver(montar(qd, fator_elu, p.viga.distribuidas, p.viga.pontuais))
    rels = resolver(montar(qels, fator_els, p.viga.distribuidas, p.viga.pontuais))
    tol = 1.0  # N·m / N: abaixo disso é ruído numérico
    md_pos, md_neg, vd = float(max(r.M.max(), 0.0)), float(max(-r.M.min(), 0.0)), float(abs(r.V).max())
    md_pos, md_neg, vd = (x if x > tol else 0.0 for x in (md_pos, md_neg, vd))
    grupos: dict[str, list[Check]] = {}
    if md_pos > 0 or md_neg == 0:
        grupos["Flexão – momento positivo (armadura inferior)"] = dimensionar_flexao(md_pos, b, h, d, concreto, aco)
    if md_neg > 0:
        grupos["Flexão – momento negativo (armadura superior)"] = dimensionar_flexao(md_neg, b, h, d, concreto, aco)
    grupos["Cisalhamento (Modelo I)"] = dimensionar_cisalhamento(vd, b, d, concreto, aco)
    f = float(abs(rels.flecha).max())
    grupos["Flecha elástica (informativa, sem fissuração)"] = [
        Check("Flecha máxima elástica", "δ do modelo de barras com EI = Ecs·b·h³/12 e g + ψ2·q",
              {"ψ2": PSI2, "Ecs [GPa]": concreto.ecs / 1e9}, f, "m", "NBR 6118:2023 17.3.2 (verificação completa de ELS na fase 1b)")]
    adot_pos = next((c for g_, cs in grupos.items() if g_.startswith("Flexão – momento positivo") for c in cs if "adotada" in c.nome), None)
    if adot_pos is not None and md_pos > 0:
        rfreq = resolver(montar(p.cargas_g + sv.PSI1 * p.cargas_q, lambda tipo: 1.0 if tipo == "g" else sv.PSI1,
                                p.viga.distribuidas, p.viga.pontuais))
        grupos["Fissuração e flecha com seção fissurada (ELS)"] = _servico_viga(
            p, concreto, b, h, d, adot_pos.resultado, float(max(rfreq.M.max(), 0.0)), rels)
    return ResultadoCalculo(r, rels, md_pos, md_neg, vd, grupos)


def _servico_viga(p, concreto, b, h, d, as_pos, m_freq, rels) -> list[Check]:
    """ELS-W (combinação frequente, ψ1 = 0,4) e flecha com seção fissurada (quase permanente, Branson) da armadura positiva."""
    from estrutcalc.core.detalhe_viga import _escolher_longitudinal
    cob = p.secao.get("cobrimento", 0.03)
    try:
        pos = _escolher_longitudinal(as_pos, b, cob, 5.0)
    except ValueError:
        return [Check("Fissuração", "a armadura positiva não cabe em duas camadas: sem verificação de serviço", {}, float("nan"), "",
                      sv.ITEM, False, "Aumente a seção: a armadura não cabe em duas camadas.")]
    phi = pos["bitola_mm"] / 1000
    a1 = math.pi * phi**2 / 4
    as_ef = pos["a_efetiva"]
    x, i2 = sv.estadio2(b, d, as_ef, concreto.ecs)
    ss = sv.tensao_aco(m_freq, d, x, i2, concreto.ecs)
    n_cam = min(pos["n"], pos["nmax"])
    rho = sv.rho_ri(a1, b / n_cam, cob, phi, h, x)
    wk = sv.abertura_fissura(ss, phi, rho, concreto.fct_m)["wk"]
    lim = sv.WK_LIMITE_MM.get(p.secao.get("classe", "II"), 0.3)
    mr, ic = sv.momento_fissuracao(b, h, concreto.fct_m)
    xs = sorted(a.x for a in p.viga.apoios)
    vao = max((q - o for o, q in zip(xs, xs[1:])), default=p.viga.comprimento)
    ma = float(max(rels.M.max(), 0.0))
    ieq = sv.rigidez_equivalente(ma, mr, ic, i2)
    fl = sv.flecha_fissurada(float(abs(rels.flecha).max()), ic, ieq)
    return [
        Check("Estádio II", "b·x²/2 = αe·As·(d − x); As = armadura positiva adotada", {"x [cm]": x * 100, "As [cm²]": as_ef * 1e4}, i2, "m⁴", sv.ITEM),
        Check("Tensão no aço (frequente)", "σs = αe·M·(d − x)/I_II, M com g + 0,4q", {"M [kN·m]": m_freq / 1e3}, ss / 1e6, "MPa", sv.ITEM),
        Check(f"Abertura de fissuras wk (limite {lim:g} mm)", "wk = mín[(φ/12,5η1)(σs/Es)(3σs/fctm); (φ/12,5η1)(σs/Es)(4/ρri + 45)]",
              {"φ [mm]": phi * 1000, "ρri": rho}, wk, "m", sv.ITEM, wk * 1000 <= lim,
              "" if wk * 1000 <= lim else f"wk acima de {lim:g} mm: aumente a armadura (mais barras de menor bitola) ou a seção."),
        Check("Momento de fissuração Mr", "Mr = 1,5·fctm·Ic/(h/2)", {"Ma qp [kN·m]": ma / 1e3}, mr, "N·m", sv.ITEM),
        Check("Flecha total com seção fissurada", "δ = δ(Ic)·(Ic/Ieq)·(1 + Δξ/(1 + 50ρ')), Ieq de Branson; limite L/250 do maior vão",
              {"Ieq/Ic": ieq / ic, "αf": fl["alfa_f"], "L/250 [mm]": vao / 250 * 1000}, fl["total"], "m", sv.ITEM, fl["total"] <= vao / 250,
              "" if fl["total"] <= vao / 250 else "Flecha total acima de L/250: aumente a altura da viga.")]

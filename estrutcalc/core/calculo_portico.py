"""Análise com combinações, envoltórias e dimensionamento de vigas e pilares de um pórtico plano regular."""
from dataclasses import dataclass, field

import numpy as np

from estrutcalc.analysis.portico2d import combinar, resolver_portico
from estrutcalc.core.calculo import d_estimado
from estrutcalc.core.calculo_pilar import calcular_pilar
from estrutcalc.core.pilar import Pilar
from estrutcalc.core.portico import ModeloPortico, Portico, montar_modelo
from estrutcalc.design.check import Check
from estrutcalc.design.cisalhamento import dimensionar_cisalhamento
from estrutcalc.design.flexao import dimensionar_flexao
from estrutcalc.materials.aco import Aco
from estrutcalc.materials.concreto import Concreto

GAMMA = 1.4
PSI0_Q, PSI0_W = 0.5, 0.6  # valores típicos de edifício residencial (NBR 6118 tab. 11.2); o autor confere
# (nome, {caso: fator}) - ELU normal, NBR 8681
COMBINACOES_ELU = [
    ("1,4g+1,4q", {"g": GAMMA, "q": GAMMA}),
    ("1,4g+1,4q+0,6·1,4w (+w)", {"g": GAMMA, "q": GAMMA, "w": GAMMA * PSI0_W}),
    ("1,4g+1,4q−0,6·1,4w (−w)", {"g": GAMMA, "q": GAMMA, "w": -GAMMA * PSI0_W}),
    ("1,4g+1,4w+0,5·1,4q (+w)", {"g": GAMMA, "w": GAMMA, "q": GAMMA * PSI0_Q}),
    ("1,4g−1,4w+0,5·1,4q (−w)", {"g": GAMMA, "w": -GAMMA, "q": GAMMA * PSI0_Q}),
    ("1,0g+1,4w (+w)", {"g": 1.0, "w": GAMMA}),
    ("1,0g−1,4w (−w)", {"g": 1.0, "w": -GAMMA}),
]
LIMITE_DESLOCAMENTO = 1700  # H/1700, NBR 6118:2023 13.3 (movimentos laterais, informativo)


@dataclass
class ResultadoPortico:
    portico: Portico
    modelo: ModeloPortico
    por_caso: dict
    combos: dict                  # nome -> ResultadoPortico2D (ELU)
    envoltoria_M_max_vigas: float
    envoltoria_M_max_pilares: float
    deslocamento_lateral: float   # m, topo, pelo vento característico
    resumo_vigas: list = field(default_factory=list)
    resumo_pilares: list = field(default_factory=list)
    checks_por_grupo: dict = field(default_factory=dict)
    avisos: list = field(default_factory=list)


def _por_tipo(modelo, tipo):
    return [i for i, t in enumerate(modelo.tipos) if t == tipo]


def _escolher_combos_pilar(combos: dict, ib: int) -> tuple:
    """Combinações candidatas a governar o pilar: maior N, maior momento de extremidade e maior excentricidade."""
    dados, houve_tracao = [], False
    for nome, r in combos.items():
        b = r.barras[ib]
        n_comp = -float(b.N.min())          # compressão positiva (maior valor ao longo da barra)
        if n_comp <= 0:
            houve_tracao = True
            continue
        mmax = max(abs(b.M[0]), abs(b.M[-1]))
        dados.append((nome, n_comp, mmax, mmax / n_comp))
    if not dados:
        return [], houve_tracao
    escolhidas = {max(dados, key=lambda d: d[k])[0] for k in (1, 2, 3)}
    return [d for d in dados if d[0] in escolhidas], houve_tracao


def calcular_portico(p: Portico) -> ResultadoPortico:
    modelo = montar_modelo(p)
    concreto, aco = Concreto(p.fck_MPa), Aco()
    por_caso = {c: resolver_portico(m) for c, m in modelo.casos.items()}
    combos = {nome: combinar([(f, por_caso[c]) for c, f in fatores.items() if c in por_caso])
              for nome, fatores in COMBINACOES_ELU if p.vento or all(c != "w" for c in fatores)}
    ibs_v, ibs_p = _por_tipo(modelo, "viga"), _por_tipo(modelo, "pilar")
    avisos = ["Análise linear com rigidez bruta (Ecs·I), estrutura tratada como indeslocável: "
              "efeitos globais de 2ª ordem (γz) e redução de rigidez não são verificados."]

    def env(ib, campo, fun):
        return fun(np.array([getattr(r.barras[ib], campo) for r in combos.values()]), axis=0)

    grupos, resumo_v, resumo_p = {}, [], []
    for ib in ibs_v:
        b, h = modelo.secoes[ib]
        d = d_estimado(h, p.classe)
        m_max, m_min = env(ib, "M", np.max), env(ib, "M", np.min)
        md_pos, md_neg = max(float(m_max.max()), 0.0), max(float(-m_min.min()), 0.0)
        vd = float(max(env(ib, "V", np.max).max(), -env(ib, "V", np.min).min()))
        checks, as_pos, as_neg, ok = [], 0.0, 0.0, True
        for rot, md in (("positiva", md_pos), ("negativa", md_neg)):
            cs = dimensionar_flexao(md, b, h, d, concreto, aco)
            adot = next((c for c in cs if "adotada" in c.nome), None)
            lim = next(c for c in cs if "x/d" in c.nome or "Limite" in c.nome) if adot is None else None
            if adot is not None:
                checks.append(Check(f"Armadura {rot} As ({'inferior' if rot == 'positiva' else 'superior'})",
                                    f"Md = {md / 1e3:.1f} kN·m (envoltória ELU)", {}, adot.resultado, "m²",
                                    adot.item_norma, True))
                if rot == "positiva":
                    as_pos = adot.resultado
                else:
                    as_neg = adot.resultado
            else:
                ok = False
                checks.append(Check(f"Armadura {rot}", f"Md = {md / 1e3:.1f} kN·m", {}, float("nan"), "",
                                    lim.item_norma, False, lim.mensagem))
        cs = dimensionar_cisalhamento(vd, b, d, concreto, aco)
        adot = next((c for c in cs if "adotada" in c.nome), None)
        if adot is not None:
            checks.append(Check("Estribos Asw/s", f"Vd = {vd / 1e3:.1f} kN (envoltória ELU)", {}, adot.resultado,
                                "m²/m", adot.item_norma, True))
            asw = adot.resultado
        else:
            ok, asw = False, float("nan")
            checks.append(cs[0])
        grupos[f"Viga {modelo.nomes[ib]} ({b * 100:g}×{h * 100:g} cm)"] = checks
        resumo_v.append(dict(nome=modelo.nomes[ib], md_pos=md_pos, md_neg=md_neg, vd=vd, as_pos=as_pos,
                             as_neg=as_neg, asw_s=asw, ok=ok, b=b, h=h, d=d,
                             L=por_caso["g"].barras[ib].comprimento, classe=p.classe, fck=p.fck_MPa))
    m_pil = 0.0
    for ib in ibs_p:
        b, h = modelo.secoes[ib]
        L = por_caso["g"].barras[ib].comprimento
        m_pil = max(m_pil, float(max(np.abs(r.barras[ib].M).max() for r in combos.values())))
        cand, houve_tracao = _escolher_combos_pilar(combos, ib)
        melhor = None  # (combinação, ResultadoPilarCalc): a de maior armadura, ou a primeira que não dimensiona
        if not cand:
            avisos.append(f"Pilar {modelo.nomes[ib]}: tração em todas as combinações (não dimensionado).")
        elif houve_tracao:
            avisos.append(f"Pilar {modelo.nomes[ib]}: combinações com tração foram ignoradas no dimensionamento.")
        for nome, _, _, _ in cand:
            bar = combos[nome].barras[ib]
            # valores de cálculo ÷ γf: calcular_pilar reaplica 1,4
            pilar = Pilar(modelo.nomes[ib], b, h, L, L, -float(bar.N.min()) / GAMMA, float(bar.M[0]) / GAMMA,
                          float(bar.M[-1]) / GAMMA, 0.0, 0.0, p.fck_MPa, p.classe)
            try:
                r = calcular_pilar(pilar)
            except ValueError as e:
                avisos.append(f"Pilar {modelo.nomes[ib]}: {e}")
                continue
            if not r.barras:
                melhor = (nome, r)
                break
            if melhor is None or r.as_adotada > melhor[1].as_adotada:
                melhor = (nome, r)
        if cand and melhor is not None:
            nome, r = melhor
            ok = bool(r.barras)
            checks = []
            for _g, cs in r.checks_por_grupo.items():
                for c in cs:
                    if c.ok is False or "adotada" in c.nome or "Estribos" in c.nome:
                        checks.append(c)
            grupos[f"Pilar {modelo.nomes[ib]} ({b * 100:g}×{h * 100:g} cm) — combinação {nome}"] = checks
            resumo_p.append(dict(nome=modelo.nomes[ib], combo=nome, nd=r.nd,
                                 config=r.config, as_adotada=r.as_adotada, ok=ok, resultado=r))
        else:
            resumo_p.append(dict(nome=modelo.nomes[ib], combo="—", nd=0.0, config=None, as_adotada=float("nan"),
                                 ok=False, resultado=None))
    H = p.n_pavimentos * p.pe_direito
    top = [i for i, n in enumerate(modelo.casos["g"].nos) if n.y == H]
    desloc = float(max(abs(por_caso["w"].u[i][0]) for i in top)) if p.vento else 0.0
    grupos["Deslocamento lateral (informativo)"] = [Check(
        "Deslocamento do topo pelo vento característico", f"limite H/{LIMITE_DESLOCAMENTO}",
        {"H [m]": H, "limite [mm]": H / LIMITE_DESLOCAMENTO * 1000}, desloc, "m", "NBR 6118:2023 13.3",
        desloc <= H / LIMITE_DESLOCAMENTO + 1e-12)]
    m_vig = float(max((np.abs(r.barras[ib].M).max() for ib in ibs_v for r in combos.values()), default=0.0))
    return ResultadoPortico(p, modelo, por_caso, combos, m_vig, m_pil, desloc, resumo_v, resumo_p, grupos, avisos)

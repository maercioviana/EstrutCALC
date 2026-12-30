"""Cálculo do edifício: descida de cargas pavimento a pavimento, dimensionamento de vigas, pilares e lajes de cada pavimento e fundações sugeridas."""
import re
from dataclasses import dataclass, field, replace

from estrutcalc.core.calculo import COBRIMENTO_CM, calcular_projeto, d_estimado, viga_de_vaos
from estrutcalc.core.calculo_laje import calcular_laje
from estrutcalc.core.calculo_pilar import calcular_pilar
from estrutcalc.core.descida_cargas import ParametrosCargas, descer_cargas
from estrutcalc.core.detalhe_laje import detalhar_laje
from estrutcalc.core.detalhe_pilar import detalhar_pilar
from estrutcalc.core.detalhe_viga import detalhar_viga_resultado
from estrutcalc.core.ferro import ElementoDetalhado, Ferro, aplicar_edicao
from estrutcalc.core.fundacoes_edificio import sugerir_fundacoes
from estrutcalc.core.laje import Laje
from estrutcalc.core.pavimento import Edificio, caixas_pavimento, validar
from estrutcalc.core.pilar import Pilar
from estrutcalc.design.check import Check
from estrutcalc.io.projeto import Projeto


@dataclass
class ElementoCalc:
    tipo: str                    # "viga", "pilar", "laje"
    pavimento: int
    nome: str
    ok: bool
    util: float                  # proxy de aproveitamento para colorir (interação do pilar; flecha e fissura de viga e laje)
    resumo: str
    resultado: object = None
    projeto: object = None
    erro: str = ""


@dataclass
class ResultadoEdificio:
    edificio: Edificio
    cargas: list                 # ResultadoCargas por pavimento (do 1º ao último)
    base: dict                   # pilar -> (Ng, Nq) em kN na base do 1º pavimento
    elementos: list
    fundacoes: list
    avisos: list
    total_g: float
    total_q: float
    checks_por_grupo: dict = field(default_factory=dict)
    plantas: list = field(default_factory=list)      # pavimento (pv.Edificio) de cada nível, do 1º ao último

    @property
    def ok(self) -> bool:
        return all(e.ok for e in self.elementos) and all(f.ok for f in self.fundacoes) and all(
            c.ok is not False for cs in self.checks_por_grupo.values() for c in cs)

    def do_tipo(self, tipo: str, pavimento: int | None = None) -> list:
        return [e for e in self.elementos if e.tipo == tipo and (pavimento is None or e.pavimento == pavimento)]


def _parametros(ed: Edificio, k: int) -> ParametrosCargas:
    cob = ed.cobertura and k == ed.n_pavimentos
    return ParametrosCargas(25.0, ed.gamma_alvenaria, ed.g_cobertura if cob else ed.g_adicional, ed.q_cobertura if cob else ed.q)


def _util_els(grupos: dict) -> float:
    """Maior razão valor/limite entre a flecha total fissurada e wk; 0,5 se não há grupo de serviço."""
    razoes = []
    for g, cs in grupos.items():
        if not g.startswith("Fissuração e flecha"):
            continue
        for c in cs:
            if "Flecha total" in c.nome:
                lim = next((v for k_, v in c.valores.items() if k_.endswith("/250 [mm]")), None)
                if lim:
                    razoes.append(c.resultado * 1000 / lim)
            if "Abertura de fissuras" in c.nome:
                m = re.search(r"limite ([\d.]+) mm", c.nome)
                if m:
                    razoes.append(c.resultado * 1000 / float(m.group(1)))
    return max(razoes) if razoes else 0.5


def _ok_checks(grupos: dict) -> bool:
    return all(c.ok is not False for cs in grupos.values() for c in cs)


def _calc_viga(ed: Edificio, k: int, v) -> ElementoCalc:
    nome = f"{v.nome}@{k}"
    posicoes = sorted(u for _, u in v.apoios)
    if len(posicoes) < 2:
        return ElementoCalc("viga", k, nome, False, 1.0, "sem apoios suficientes", erro="viga com menos de dois apoios: as cargas dela não são transmitidas")
    vaos = [b - a for a, b in zip(posicoes, posicoes[1:])]
    b, h = v.secao
    try:
        s = {"b": b, "h": h, "d": d_estimado(h, ed.classe), "classe": ed.classe, "cobrimento": COBRIMENTO_CM[ed.classe] / 100}
        proj = Projeto(nome, viga_de_vaos(vaos, 0.0, "articulado"), s, ed.fck_MPa, "CA-50", v.g_linear * 1e3, v.q_linear * 1e3)
        r = calcular_projeto(proj)
    except ValueError as e:
        return ElementoCalc("viga", k, nome, False, 1.0, "erro de cálculo", erro=str(e))
    return ElementoCalc("viga", k, nome, _ok_checks(r.checks_por_grupo), _util_els(r.checks_por_grupo),
                        f"{b * 100:g}×{h * 100:g} cm, g = {v.g_linear:.1f} q = {v.q_linear:.1f} kN/m, Md+ = {r.md_pos / 1e3:.0f} kN·m", r, proj)


def _calc_pilar(ed: Edificio, k: int, nome: str, p, ng: float, nq: float) -> ElementoCalc:
    nome_k = f"{nome}@{k}"
    b, h = sorted((p.bx, p.by))
    try:
        r = calcular_pilar(Pilar(nome_k, b, h, ed.pe_direito, ed.pe_direito, (ng + nq) * 1e3, 0.0, 0.0, 0.0, 0.0, ed.fck_MPa, ed.classe))
    except ValueError as e:
        return ElementoCalc("pilar", k, nome_k, False, 1.0, "erro de cálculo", erro=str(e))
    ok = bool(r.barras) and _ok_checks(r.checks_por_grupo)
    util = float(r.interacao) if r.barras else 1.0
    cfg = f", {len(r.barras)}φ{r.config[0]:g}" if r.barras else ", seção insuficiente"
    return ElementoCalc("pilar", k, nome_k, ok, min(util, 1.5), f"{b * 100:g}×{h * 100:g} cm, Nk = {ng + nq:.0f} kN{cfg}", r)


def _calc_laje(ed: Edificio, k: int, l_) -> ElementoCalc:
    nome = f"{l_.nome}@{k}"
    cob = ed.cobertura and k == ed.n_pavimentos
    g, q = (ed.g_cobertura, ed.q_cobertura) if cob else (ed.g_adicional, ed.q)
    try:
        r = calcular_laje(Laje(nome, l_.x1 - l_.x0, l_.y1 - l_.y0, l_.h, g_adicional=g * 1e3, q=q * 1e3, fck_MPa=ed.fck_MPa, classe=ed.classe))
    except ValueError as e:
        return ElementoCalc("laje", k, nome, False, 1.0, "erro de cálculo", erro=str(e))
    return ElementoCalc("laje", k, nome, _ok_checks(r.checks_por_grupo), _util_els(r.checks_por_grupo),
                        f"{l_.x1 - l_.x0:g}×{l_.y1 - l_.y0:g} m, h = {l_.h * 100:g} cm", r)


def calcular_edificio(ed: Edificio, plantas: list | None = None) -> ResultadoEdificio:
    """`plantas`: um pv.Edificio por pavimento (do 1º ao último); sem ele, o pavimento tipo `ed` se repete `n_pavimentos` vezes.
    Pilares de mesmo nome em pavimentos diferentes são o mesmo pilar; as fundações usam as posições do 1º pavimento."""
    if plantas:
        plantas = [replace(p, n_pavimentos=len(plantas), cobertura=False) for p in plantas]
        ed = plantas[0]
    else:
        validar(ed)
        plantas = [ed] * ed.n_pavimentos
    n = len(plantas)
    cargas, cache = [], {}
    for k, planta in enumerate(plantas, 1):
        validar(planta)
        par = _parametros(planta, k)
        chave = (id(planta), par.g_adicional, par.q)
        if chave not in cache:
            cache[chave] = descer_cargas(caixas_pavimento(planta), par)
        cargas.append(cache[chave])
    avisos = list(dict.fromkeys(a for r in cargas for a in r.avisos))
    acum = [dict() for _ in range(n + 2)]            # o pilar do pavimento j carrega os pavimentos j..n
    for k in range(n, 0, -1):
        for cp in cargas[k - 1].pilares:
            ng0, nq0 = acum[k + 1].get(cp.nome, (0.0, 0.0))
            acum[k][cp.nome] = (ng0 + cp.ng, nq0 + cp.nq)
    elementos = []
    for k, planta in enumerate(plantas, 1):
        pil = {p.nome: p for p in planta.pilares}
        elementos += [_calc_viga(planta, k, v) for v in cargas[k - 1].vigas]
        elementos += [_calc_pilar(planta, k, nome, pil[nome], *acum[k][nome]) for nome in sorted(acum[k]) if nome in pil]
        elementos += [_calc_laje(planta, k, l_) for l_ in planta.lajes]
    pil = {p.nome: p for p in ed.pilares}
    base = {nome: v for nome, v in acum[1].items() if nome in pil}
    base_n = {nome: (ng + nq) * 1e3 for nome, (ng, nq) in base.items()}
    fundacoes = sugerir_fundacoes(ed, base_n) if base_n else []
    total_g = sum(r.total_aplicado_g for r in cargas)
    total_q = sum(r.total_aplicado_q for r in cargas)
    desc_g = sum(ng for ng, _ in base.values())
    desc_q = sum(nq for _, nq in base.values())
    ok_eq = abs(desc_g - total_g) <= 0.02 * max(total_g, 1.0) and abs(desc_q - total_q) <= 0.02 * max(total_q, 1.0)
    g = {"Equilíbrio das cargas": [
        Check("Cargas permanentes: aplicadas × na base dos pilares", "Σ aplicado (todos os pavimentos) = Σ reações de base (g)", {"na base [kN]": desc_g},
              total_g, "kN", "equilíbrio", ok_eq, "" if ok_eq else "A soma na base difere da aplicada: há vigas ou lajes sem apoio."),
        Check("Cargas variáveis: aplicadas × na base dos pilares", "idem para q", {"na base [kN]": desc_q}, total_q, "kN", "equilíbrio", ok_eq)],
        "Carga característica na base dos pilares": [
            Check(nome, "Σ (g + q) dos pavimentos acima, com peso próprio", {"Ng [kN]": ng, "Nq [kN]": nq}, ng + nq, "kN", "descida de cargas")
            for nome, (ng, nq) in sorted(base.items())]}
    for tipo, rot in (("viga", "Vigas"), ("pilar", "Pilares"), ("laje", "Lajes")):
        els = [e for e in elementos if e.tipo == tipo]
        g[f"{rot} dimensionadas ({len(els)})"] = [Check(f"{e.tipo.capitalize()} {e.nome}", e.resumo, {}, e.util, "", "módulo " + e.tipo, e.ok,
                                                        "" if e.ok else (e.erro or "não atende a todas as verificações")) for e in els]
    g["Fundações sugeridas"] = [Check(f"{f.tipo}: {', '.join(f.pilares)}", f.descricao, {"carga [kN]": f.carga_total / 1e3}, f.carga_total / 1e3, "kN",
                                      "módulo de fundação", f.ok, f.obs) for f in fundacoes]
    return ResultadoEdificio(ed, cargas, base, elementos, fundacoes, avisos, total_g, total_q, g, plantas)


def detalhar_elemento(res: ResultadoEdificio, e: ElementoCalc) -> ElementoDetalhado:
    """Viga, pilar ou laje de um pavimento, já com as barras editadas pelo usuário (`res.edicoes`). ValueError ou AttributeError se não foi dimensionado."""
    d = {"viga": lambda: detalhar_viga_resultado(e.projeto, e.resultado), "pilar": lambda: detalhar_pilar(e.resultado),
         "laje": lambda: detalhar_laje(e.resultado)}[e.tipo]()
    return aplicar_edicao(d, getattr(res, "edicoes", {}).get(e.nome))


def detalhar_fundacoes(res: ResultadoEdificio) -> list[ElementoDetalhado]:
    edicoes = getattr(res, "edicoes", {})
    return [aplicar_edicao(f.elemento, edicoes.get(f"fundação {f.elemento.nome}")) for f in res.fundacoes if f.elemento is not None]


def elementos_detalhados(res: ResultadoEdificio) -> list[ElementoDetalhado]:
    """Um elemento por pavimento e tipo (vigas, pilares, lajes) e um por fundação, para a lista de materiais."""
    saida = []
    for k in range(1, res.edificio.n_pavimentos + 1):
        for rot, tipo in (("vigas", "viga"), ("pilares", "pilar"), ("lajes", "laje")):
            ferros, conc, forma, avisos = [], 0.0, 0.0, []
            for e in res.do_tipo(tipo, k):
                try:
                    d = detalhar_elemento(res, e)
                except (ValueError, AttributeError) as ex:
                    avisos.append(f"{e.nome}: {ex}")
                    continue
                ferros += [Ferro(f"{e.nome.split('@')[0]}-{f.pos}", f.bitola_mm, f.n, f.comp, f.descricao) for f in d.ferros]
                conc, forma = conc + d.concreto_m3, forma + d.forma_m2
                avisos += [f"{e.nome}: {a}" for a in d.avisos]
            saida.append(ElementoDetalhado(f"Pav {k} — {rot}", rot, ferros, conc, forma, avisos))
    return saida + detalhar_fundacoes(res)

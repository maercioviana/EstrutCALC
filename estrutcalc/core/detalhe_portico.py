"""Detalhamento do pórtico: cada viga e cada pilar do resumo vira um elemento detalhado (reaproveita viga e pilar)."""
import math

from estrutcalc.core.calculo import COBRIMENTO_CM
from estrutcalc.core.calculo_portico import ResultadoPortico
from estrutcalc.core.detalhe_pilar import detalhar_pilar
from estrutcalc.core.detalhe_viga import detalhar_viga
from estrutcalc.core.ferro import ElementoDetalhado, aplicar_edicao


def detalhar_portico(r: ResultadoPortico) -> list[ElementoDetalhado]:
    elementos = []
    for v in r.resumo_vigas:
        nome = f"Viga {v['nome']}"
        if not v["ok"] or math.isnan(v["asw_s"]):
            elementos.append(ElementoDetalhado(nome, "viga", [], 0.0, 0.0, ["não dimensionada: sem detalhamento"]))
            continue
        c = COBRIMENTO_CM[v["classe"]] / 100
        try:
            elementos.append(detalhar_viga(nome, v["b"], v["h"], v["d"], c, v["L"], [0.0, v["L"]], v["as_pos"], v["as_neg"],
                                           v["asw_s"], v["fck"], 500.0, engastes=(0, 1)))
        except ValueError as e:
            elementos.append(ElementoDetalhado(nome, "viga", [], 0.0, 0.0, [str(e)]))
    for pl in r.resumo_pilares:
        nome = f"Pilar {pl['nome']}"
        res = pl.get("resultado")
        if res is None or not res.barras:
            elementos.append(ElementoDetalhado(nome, "pilar", [], 0.0, 0.0, ["não dimensionado: sem detalhamento"]))
            continue
        e = detalhar_pilar(res)
        e.nome = nome
        e.geometria["nome"] = nome
        elementos.append(e)
    edicoes = getattr(r, "edicoes", {})
    return [aplicar_edicao(e, edicoes.get(e.nome)) if e.ferros else e for e in elementos]

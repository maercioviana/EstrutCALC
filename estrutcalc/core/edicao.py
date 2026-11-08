"""Edição da viga (funções puras: devolvem uma nova Viga, nunca alteram a original)."""
from dataclasses import replace

from estrutcalc.core.viga import Apoio, CargaDistribuida, CargaPontual, Viga

_EPS = 1e-6
EI_PADRAO = 1e7


def snap(x: float, passo: float = 0.25) -> float:
    return round(round(x / passo) * passo, 9)


def nova_viga(comprimento: float, ei: float = EI_PADRAO) -> Viga:
    if not comprimento > 0:
        raise ValueError("O comprimento da viga deve ser maior que zero.")
    return Viga(comprimento, ei, [Apoio(0.0, "articulado"), Apoio(round(comprimento, 9), "articulado")])


def _dentro(viga: Viga, x: float) -> None:
    if not -_EPS <= x <= viga.comprimento + _EPS:
        raise ValueError("A posição está fora da viga.")


def com_apoio(viga: Viga, x: float, tipo: str) -> Viga:
    _dentro(viga, x)
    apoios = [Apoio(a.x, a.tipo) for a in viga.apoios]
    for a in apoios:
        if abs(a.x - x) <= _EPS:
            a.tipo = tipo
            break
    else:
        apoios.append(Apoio(x, tipo))
    apoios.sort(key=lambda a: a.x)
    return replace(viga, apoios=apoios)


def com_carga_pontual(viga: Viga, x: float, P: float, tipo: str = "g") -> Viga:
    _dentro(viga, x)
    return replace(viga, pontuais=[*viga.pontuais, CargaPontual(x, P, tipo)])


def com_carga_distribuida(viga: Viga, x0: float, x1: float, q: float, tipo: str = "g") -> Viga:
    x0, x1 = sorted((x0, x1))
    _dentro(viga, x0)
    _dentro(viga, x1)
    if x1 - x0 <= _EPS:
        raise ValueError("A carga distribuída precisa ter extensão maior que zero.")
    return replace(viga, distribuidas=[*viga.distribuidas, CargaDistribuida(x0, x1, q, tipo)])


def item_em(viga: Viga, x: float, tol: float):
    """Item sob a posição x: cargas pontuais, depois apoios, depois cargas distribuídas."""
    for i, c in enumerate(viga.pontuais):
        if abs(c.x - x) <= tol:
            return ("pontual", i)
    for i, a in enumerate(viga.apoios):
        if abs(a.x - x) <= tol:
            return ("apoio", i)
    for i, c in enumerate(viga.distribuidas):
        if c.x0 - tol <= x <= c.x1 + tol:
            return ("distribuida", i)
    return None


def sem_item(viga: Viga, categoria: str, indice: int) -> Viga:
    campo = {"pontual": "pontuais", "apoio": "apoios", "distribuida": "distribuidas"}[categoria]
    lista = [x for i, x in enumerate(getattr(viga, campo)) if i != indice]
    return replace(viga, **{campo: lista})

"""Classes de resistência e coeficientes kmod da madeira (valores em Pa).

kmod = kmod,1 · kmod,2 (NBR 7190-1:2022 não considera kmod,3). Confirmado na 2022: longa duração com umidade
classe 1 -> 0,70. Demais valores e as classes: NBR 7190:1997 (cancelada) - conferir contra a 7190-1:2022.
"""
from dataclasses import dataclass

from estrutcalc.core.units import MPa


@dataclass(frozen=True)
class ClasseMadeira:
    nome: str
    fc0k: float
    ft0k: float
    fv0k: float
    ec0m: float


def _classe(nome, fc0k, fv0k, ec0m):
    # ft0k = fc0k: escolha conservadora do construtor (a tração paralela costuma ser ≥ compressão paralela)
    return ClasseMadeira(nome, MPa(fc0k), MPa(fc0k), MPa(fv0k), MPa(ec0m))


CLASSES = {c.nome: c for c in (
    _classe("C20 (dicotiledônea)", 20, 4, 9500), _classe("C30 (dicotiledônea)", 30, 5, 14500),
    _classe("C40 (dicotiledônea)", 40, 6, 19500), _classe("C60 (dicotiledônea)", 60, 8, 24500))}

KMOD1 = {"permanente": 0.6, "longa duração": 0.7, "média duração": 0.8, "curta duração": 0.9, "instantânea": 1.1}
KMOD2 = {"1": 1.0, "2": 1.0, "3": 0.8, "4": 0.8}


def kmod(carregamento: str, umidade: str) -> float:
    if carregamento not in KMOD1 or umidade not in KMOD2:
        raise ValueError("Classe de carregamento ou de umidade desconhecida.")
    return KMOD1[carregamento] * KMOD2[umidade]

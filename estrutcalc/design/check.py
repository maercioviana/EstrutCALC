"""Registro de uma verificação: o que foi calculado, com quê, e em que item da norma."""
from dataclasses import dataclass, field


@dataclass
class Check:
    nome: str
    formula: str
    valores: dict = field(default_factory=dict)
    resultado: float = 0.0
    unidade: str = ""
    item_norma: str = ""
    ok: bool | None = None
    mensagem: str = ""

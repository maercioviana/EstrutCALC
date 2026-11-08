"""Registro de uma verificação: o que foi calculado, com quê, e em que item da norma."""
import math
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


def valor_formatado(c: Check) -> str:
    """Texto do resultado em unidade de projeto (cm², kN, kN·m/m, mm...)."""
    r = c.resultado
    if isinstance(r, float) and math.isnan(r):
        return "—"
    if c.unidade == "m²":
        return f"{r * 1e4:.2f} cm²"
    if c.unidade == "m²/m":
        return f"{r * 1e4:.2f} cm²/m"
    if c.unidade == "N":
        return f"{r / 1e3:.1f} kN"
    if c.unidade == "N·m":
        return f"{r / 1e3:.2f} kN·m"
    if c.unidade == "N·m/m":
        return f"{r / 1e3:.2f} kN·m/m"
    if c.unidade == "m":
        return f"{r * 1000:.2f} mm"
    return f"{r:.3f} {c.unidade}".strip()

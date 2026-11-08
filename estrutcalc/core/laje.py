"""Modelo de dados da laje maciça retangular (SI: m, N/m²). Bordas: x0, x1 (lados em x) e y0, y1."""
from dataclasses import dataclass, field


def _bordas_apoiadas() -> dict:
    return {"x0": "apoiada", "x1": "apoiada", "y0": "apoiada", "y1": "apoiada"}


@dataclass
class Laje:
    nome: str = "Laje 1"
    lx: float = 4.0
    ly: float = 5.0
    h: float = 0.12
    bordas: dict = field(default_factory=_bordas_apoiadas)
    g_adicional: float = 1500.0   # N/m²: revestimento, contrapiso, etc. (sem o peso próprio)
    q: float = 2000.0             # N/m²: carga variável
    peso_proprio: bool = True     # soma 25 kN/m³ · h à carga permanente
    fck_MPa: float = 25.0
    classe: str = "II"

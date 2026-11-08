"""Parede de alvenaria estrutural de blocos (SI: m, N, N·m). Esforços de CÁLCULO no plano da parede."""
from dataclasses import dataclass


@dataclass
class ParedeAlvenaria:
    nome: str = "Parede 1"
    L: float = 2.0
    t: float = 0.14
    h: float = 2.6
    topo: str = "travado"          # "travado" (hef = h) ou "livre" (hef = 2h)
    armada: bool = False
    d: float = 1.8                 # distância da borda comprimida ao centro da armadura tracionada
    fbk_MPa: float = 8.0
    fpk_MPa: float = 0.0           # 0: estimar a partir de fbk (tabela de blocos de concreto)
    material: str = "bloco"
    argamassamento: str = "total"
    fyk_MPa: float = 500.0
    nd: float = 300e3
    md: float = 0.0
    vd: float = 0.0
    n_perm: float = 0.0            # parcela permanente de Nd (pré-compressão para o cisalhamento)
    fvk0_MPa: float = 0.15         # exemplo: confira na tabela da norma
    fvk_limite_MPa: float = 1.4    # exemplo: confira na tabela da norma

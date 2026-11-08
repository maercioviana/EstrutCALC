"""Peça de madeira de seção retangular (SI: m, N, N·m). Esforços de CÁLCULO. nd > 0 compressão; nd < 0 tração.

mx: momento que flexiona no plano da altura h (σ = M/Wx); my: no plano da largura b.
"""
from dataclasses import dataclass


@dataclass
class BarraMadeira:
    nome: str = "Peça 1"
    b: float = 0.10
    h: float = 0.20
    classe_nome: str = "C30 (dicotiledônea)"
    fc0k_MPa: float = 30.0
    ft0k_MPa: float = 30.0
    fv0k_MPa: float = 5.0
    ec0m_MPa: float = 14500.0
    carregamento: str = "longa duração"
    umidade: str = "1"
    nd: float = 0.0
    mx: float = 5e3
    my: float = 0.0
    vd: float = 10e3
    l0x: float = 1.0
    l0y: float = 1.0
    vao: float = 0.0
    q_servico: float = 0.0   # N/m, g + ψ2·q

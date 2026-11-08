"""Sapata isolada de concreto armado (SI: m, N, N·m, Pa). Cargas CARACTERÍSTICAS no topo da sapata."""
from dataclasses import dataclass


@dataclass
class Sapata:
    nome: str = "S1"
    A: float = 0.0                 # lado maior/direção x (m); 0 = automático
    B: float = 0.0                 # lado y (m); 0 = automático
    h: float = 0.0                 # altura (m); 0 = automática
    ap: float = 0.30               # pilar na direção x (m)
    bp: float = 0.30               # pilar na direção y (m)
    nk: float = 800e3              # normal de compressão (N)
    mkx: float = 0.0               # momento em torno do eixo x (N·m): excentricidade na direção y
    mky: float = 0.0               # momento em torno do eixo y (N·m): excentricidade na direção x
    hkx: float = 0.0               # horizontal na direção x (N)
    hky: float = 0.0               # horizontal na direção y (N)
    sigma_adm_MPa: float = 0.25
    prof: float = 1.5              # profundidade de assentamento (m)
    gamma_solo: float = 18e3       # N/m³
    fck_MPa: float = 25.0
    fyk_MPa: float = 500.0
    cobrimento: float = 0.04
    gamma_f: float = 1.4
    pp_pct: float = 0.05           # peso próprio estimado, fração de Nk
    atrito_graus: float = 25.0     # exemplo: confira com o laudo do solo
    coesao_kPa: float = 0.0

"""Barra de aço de perfil I (SI: m, N, N·m). Esforços de CÁLCULO. nsd > 0 compressão; nsd < 0 tração."""
from dataclasses import dataclass

from estrutcalc.materials.aco_estrutural import A36


@dataclass
class BarraAco:
    nome: str = "Barra 1"
    d: float = 0.400
    bf: float = 0.200
    tf: float = 0.0125
    tw: float = 0.008
    laminado: bool = False
    aco_nome: str = A36.nome
    fy_MPa: float = 250.0
    fu_MPa: float = 400.0
    nsd: float = 0.0
    mx_sd: float = 120e3
    my_sd: float = 0.0
    vsd: float = 90e3
    klx: float = 3.0     # comprimento de flambagem em torno de x (K·L)
    kly: float = 3.0
    klz: float = 3.0     # torção
    lb: float = 3.0      # comprimento destravado para FLT
    cb: float = 1.0
    area_furos: float = 0.0
    vao: float = 0.0     # vão da viga biapoiada para verificar a flecha (0 = não verifica)
    q_servico: float = 0.0   # N/m, carga de serviço uniforme

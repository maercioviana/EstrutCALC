"""Combinações de ações (NBR 8681 / NBR 6118:2023 item 11.8). Coeficientes padrão para edifícios.

γg = γq = 1,4 (combinação última normal); ψ2 informado pelo usuário (tabela 11.2 da NBR 6118).
O autor confere os coeficientes no texto oficial.
"""


def combinar_ultima(g: float, q: float, gamma_g: float = 1.4, gamma_q: float = 1.4) -> float:
    return gamma_g * g + gamma_q * q


def combinar_ELS_quase_permanente(g: float, q: float, psi2: float) -> float:
    return g + psi2 * q

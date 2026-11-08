"""Catálogo de perfis I laminados série W (padrão Gerdau/ASTM A6, em mm e kg/m).

ATENÇÃO: as dimensões foram escritas DE MEMÓRIA, sem acesso ao catálogo do fabricante. Confira cada perfil no catálogo
oficial antes de usar em projeto (os raios de concordância são desprezados: área e inércia saem um pouco menores que as
da tabela do fabricante). Nome: W <altura nominal> x <massa kg/m>."""
from dataclasses import dataclass

AVISO_CATALOGO = "Catálogo de perfis W escrito de memória: confira as dimensões no catálogo do fabricante."


@dataclass(frozen=True)
class PerfilW:
    nome: str
    d: float      # mm
    bf: float
    tw: float
    tf: float
    massa: float  # kg/m


_DADOS = [
    ("W 150 x 13,0", 148, 100, 4.3, 4.9, 13.0), ("W 150 x 18,0", 153, 102, 5.8, 7.1, 18.0), ("W 150 x 24,0", 160, 102, 6.6, 10.3, 24.0),
    ("W 200 x 15,0", 200, 100, 4.3, 5.2, 15.0), ("W 200 x 19,3", 203, 102, 5.8, 6.5, 19.3), ("W 200 x 26,6", 207, 133, 5.8, 8.4, 26.6),
    ("W 200 x 35,9", 201, 165, 6.2, 10.2, 35.9), ("W 200 x 46,1", 203, 203, 7.2, 11.0, 46.1),
    ("W 250 x 25,3", 257, 101, 6.1, 8.4, 25.3), ("W 250 x 32,7", 258, 146, 6.1, 9.1, 32.7), ("W 250 x 38,5", 262, 147, 6.6, 11.2, 38.5),
    ("W 250 x 44,8", 266, 148, 7.6, 13.0, 44.8), ("W 250 x 73,0", 253, 254, 8.6, 14.2, 73.0),
    ("W 310 x 21,0", 303, 101, 5.1, 5.7, 21.0), ("W 310 x 28,3", 309, 102, 6.0, 8.9, 28.3), ("W 310 x 38,7", 310, 165, 5.8, 9.7, 38.7),
    ("W 310 x 44,5", 313, 166, 6.6, 11.2, 44.5), ("W 310 x 52,0", 317, 167, 7.6, 13.2, 52.0),
    ("W 360 x 32,9", 349, 127, 5.8, 8.5, 32.9), ("W 360 x 39,0", 353, 128, 6.5, 10.7, 39.0), ("W 360 x 44,0", 352, 171, 6.9, 9.8, 44.0),
    ("W 360 x 51,0", 355, 171, 7.2, 11.6, 51.0), ("W 360 x 64,0", 347, 203, 7.7, 13.5, 64.0),
    ("W 410 x 38,8", 399, 140, 6.4, 8.8, 38.8), ("W 410 x 46,1", 403, 140, 7.0, 11.2, 46.1), ("W 410 x 53,0", 403, 177, 7.5, 10.9, 53.0),
    ("W 410 x 67,0", 410, 179, 8.8, 14.4, 67.0),
    ("W 460 x 52,0", 450, 152, 7.6, 10.8, 52.0), ("W 460 x 68,0", 459, 154, 9.1, 15.4, 68.0),
    ("W 530 x 66,0", 525, 165, 8.9, 11.4, 66.0), ("W 530 x 85,0", 535, 166, 10.3, 16.5, 85.0),
    ("W 610 x 101,0", 603, 228, 10.5, 14.9, 101.0),
]
PERFIS = [PerfilW(*d) for d in _DADOS]
POR_NOME = {p.nome: p for p in PERFIS}


def buscar(nome: str) -> PerfilW:
    if nome not in POR_NOME:
        raise ValueError(f"Perfil '{nome}' não consta no catálogo.")
    return POR_NOME[nome]


def por_massa() -> list[PerfilW]:
    return sorted(PERFIS, key=lambda p: p.massa)

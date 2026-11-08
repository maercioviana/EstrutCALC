"""Cena 3D comum aos módulos: elementos de eixo p0→p1 e perfil extrudado (retangular ou I). Z para cima, metros.

Perfil local: x = largura (ex), y = altura (ey). Eixo vertical: ex = X global, ey = Y global. Eixo horizontal ou
inclinado: ey aponta para cima e ex = ey × ez.
"""
from dataclasses import dataclass

import numpy as np

CATEGORIAS = ("pilar", "viga", "laje", "parede", "barra")


@dataclass
class Elemento3D:
    nome: str
    categoria: str
    p0: tuple
    p1: tuple
    perfil: tuple      # ("ret", largura, altura) ou ("I", d, bf, tf, tw)
    material: str = ""


def base_local(p0, p1):
    ez = np.array(p1, float) - np.array(p0, float)
    comp = float(np.linalg.norm(ez))
    if comp <= 1e-9:
        raise ValueError("O elemento tem comprimento zero.")
    ez /= comp
    if abs(ez[2]) > 0.999:
        ex = np.array([1.0, 0.0, 0.0])
        ey = np.cross(ez, ex)
    else:
        up = np.array([0.0, 0.0, 1.0])
        ey = up - np.dot(up, ez) * ez
        ey /= np.linalg.norm(ey)
        ex = np.cross(ey, ez)
    return ex, ey, ez


def _poligono(perfil: tuple) -> np.ndarray:
    tipo = perfil[0]
    if tipo == "ret":
        _, b, h = perfil
        if b <= 0 or h <= 0:
            raise ValueError("As dimensões do perfil devem ser maiores que zero.")
        return np.array([(-b / 2, -h / 2), (b / 2, -h / 2), (b / 2, h / 2), (-b / 2, h / 2)])
    if tipo == "I":
        _, d, bf, tf, tw = perfil
        if min(d, bf, tf, tw) <= 0 or tw >= bf or 2 * tf >= d:
            raise ValueError("Dimensões inválidas do perfil I.")
        return np.array([(-bf / 2, -d / 2), (bf / 2, -d / 2), (bf / 2, -d / 2 + tf), (tw / 2, -d / 2 + tf),
                         (tw / 2, d / 2 - tf), (bf / 2, d / 2 - tf), (bf / 2, d / 2), (-bf / 2, d / 2),
                         (-bf / 2, d / 2 - tf), (-tw / 2, d / 2 - tf), (-tw / 2, -d / 2 + tf), (-bf / 2, -d / 2 + tf)])
    raise ValueError(f'Tipo de perfil desconhecido: "{tipo}".')


def malha(e: Elemento3D):
    """Vértices (n×3) e faces (listas de índices) do sólido extrudado."""
    poly = _poligono(e.perfil)
    ex, ey, ez = base_local(e.p0, e.p1)
    n = len(poly)
    p0 = np.array(e.p0, float)
    p1 = np.array(e.p1, float)
    local = poly[:, 0:1] * ex + poly[:, 1:2] * ey
    v = np.vstack([p0 + local, p1 + local])
    faces = [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
    faces += [list(range(n)), list(range(2 * n - 1, n - 1, -1))]
    return v, faces


# ---------------------------------------------------------------- construtores de cena
def cena_do_portico(p) -> list:
    from estrutcalc.core.portico import montar_modelo
    m = montar_modelo(p)
    caso = m.casos["g"]
    elementos = []
    for ib, b in enumerate(caso.barras):
        ni, nj = caso.nos[b.i], caso.nos[b.j]
        bb, hh = m.secoes[ib]
        # pilar: h no plano do pórtico (X), b fora do plano (Y); viga: b na direção Y, h na altura
        perfil = ("ret", hh, bb) if m.tipos[ib] == "pilar" else ("ret", bb, hh)
        elementos.append(Elemento3D(m.nomes[ib], m.tipos[ib], (ni.x, 0.0, ni.y), (nj.x, 0.0, nj.y), perfil,
                                    f"concreto fck {p.fck_MPa:g}"))
    return elementos


def cena_da_viga(projeto) -> list:
    s = projeto.secao
    return [Elemento3D(projeto.nome, "viga", (0.0, 0.0, 0.0), (projeto.viga.comprimento, 0.0, 0.0),
                       ("ret", s["b"], s["h"]), f"concreto fck {projeto.fck_MPa:g}")]


def cena_do_pilar(p) -> list:
    return [Elemento3D(p.nome, "pilar", (0.0, 0.0, 0.0), (0.0, 0.0, p.le_h), ("ret", p.b, p.h),
                       f"concreto fck {p.fck_MPa:g}")]


def cena_da_laje(l) -> list:
    return [Elemento3D(l.nome, "laje", (l.lx / 2, l.ly / 2, 0.0), (l.lx / 2, l.ly / 2, l.h), ("ret", l.lx, l.ly),
                       f"concreto fck {l.fck_MPa:g}")]


def cena_da_parede(p) -> list:
    return [Elemento3D(p.nome, "parede", (p.L / 2, p.t / 2, 0.0), (p.L / 2, p.t / 2, p.h), ("ret", p.L, p.t),
                       f"alvenaria {p.material}")]


def cena_da_barra_aco(b, comprimento: float = 3.0) -> list:
    return [Elemento3D(b.nome, "barra", (0.0, 0.0, 0.0), (comprimento, 0.0, 0.0), ("I", b.d, b.bf, b.tf, b.tw),
                       f"aço {b.aco_nome}")]


def cena_da_madeira(b, comprimento: float = 3.0) -> list:
    return [Elemento3D(b.nome, "barra", (0.0, 0.0, 0.0), (comprimento, 0.0, 0.0), ("ret", b.b, b.h),
                       f"madeira {b.classe_nome}")]

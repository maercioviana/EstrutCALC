"""Caixas envolventes alinhadas aos eixos: classificação por nome/camada e conversão de/para elementos da cena."""
import unicodedata
from dataclasses import dataclass

from estrutcalc.core.cena3d import Elemento3D, malha

PALAVRAS = (("pilar", ("pilar", "coluna")), ("viga", ("viga",)), ("laje", ("laje", "piso")),
            ("parede", ("parede", "alvenaria", "muro")))


def _normalizar(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto or "") if not unicodedata.combining(c)).lower()


def classificar(nome: str, layer: str = "") -> str | None:
    """Categoria pela camada (precedência) e, se ela não indicar, pelo nome do grupo."""
    for texto in (layer, nome):
        t = _normalizar(texto)
        for categoria, chaves in PALAVRAS:
            if any(ch in t for ch in chaves):
                return categoria
    return None


@dataclass
class Caixa:
    nome: str
    categoria: str
    min: tuple
    max: tuple

    @property
    def dx(self): return self.max[0] - self.min[0]
    @property
    def dy(self): return self.max[1] - self.min[1]
    @property
    def dz(self): return self.max[2] - self.min[2]
    @property
    def centro(self): return tuple((a + b) / 2 for a, b in zip(self.min, self.max))
    @property
    def eixo(self) -> str:
        """Eixo longitudinal da viga em planta: 'x' ou 'y'."""
        return "x" if self.dx >= self.dy else "y"


def _geometria_coerente(c: Caixa) -> str | None:
    """Devolve o motivo da incoerência, ou None."""
    horizontal = max(c.dx, c.dy)
    if c.categoria == "pilar" and c.dz < horizontal:
        return "pilar mais largo que alto"
    if c.categoria == "viga" and c.dz > horizontal:
        return "viga com eixo vertical"
    if c.categoria == "laje" and c.dz >= 0.5 * min(c.dx, c.dy):
        return "laje que não é uma placa fina"
    if c.categoria == "parede" and (min(c.dx, c.dy) > 0.5 * horizontal or c.dz < min(c.dx, c.dy)):
        return "parede que não é uma placa vertical"
    return None


def caixas_de_grupos(grupos: list):
    """Grupos do IngeTrazo -> caixas classificadas. Devolve (caixas, avisos)."""
    caixas, avisos = [], []
    for g in grupos:
        categoria = classificar(g.nome, getattr(g, "layer", ""))
        if categoria is None:
            avisos.append(f'Grupo "{g.nome}" ignorado: nem a camada nem o nome contêm pilar, viga, laje ou parede.')
            continue
        c = Caixa(g.nome, categoria, tuple(map(float, g.min)), tuple(map(float, g.max)))
        motivo = _geometria_coerente(c)
        if motivo:
            avisos.append(f'Grupo "{g.nome}" ignorado: classificado como {categoria}, mas a geometria é incoerente ({motivo}).')
            continue
        caixas.append(c)
    return caixas, avisos


def elemento_de_caixa(c: Caixa) -> Elemento3D:
    cx, cy, cz = c.centro
    if c.categoria == "viga":
        if c.eixo == "x":
            return Elemento3D(c.nome, "viga", (c.min[0], cy, cz), (c.max[0], cy, cz), ("ret", c.dy, c.dz), "IngeTrazo")
        return Elemento3D(c.nome, "viga", (cx, c.min[1], cz), (cx, c.max[1], cz), ("ret", c.dx, c.dz), "IngeTrazo")
    return Elemento3D(c.nome, c.categoria, (cx, cy, c.min[2]), (cx, cy, c.max[2]), ("ret", c.dx, c.dy), "IngeTrazo")


def caixa_de_elemento(e: Elemento3D) -> Caixa:
    v, _ = malha(e)
    mn, mx = v.min(axis=0), v.max(axis=0)
    return Caixa(e.nome, e.categoria, tuple(map(float, mn)), tuple(map(float, mx)))

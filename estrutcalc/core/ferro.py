"""Ferros (barras de armadura) e elemento detalhado: a base do quadro de ferros e da lista de materiais."""
import functools
import math
import re
from dataclasses import asdict, dataclass, field, replace

PESO_LINEAR_K = 0.00617          # kg/m = K·φ² (φ em mm)


def peso_linear(bitola_mm: float) -> float:
    return PESO_LINEAR_K * bitola_mm**2


@dataclass
class Ferro:
    pos: str                      # "N1", "N2"...
    bitola_mm: float
    n: int
    comp: float                   # comprimento unitário (m), com ganchos e esperas
    descricao: str = ""

    @property
    def total(self) -> float:
        return self.n * self.comp

    @property
    def peso(self) -> float:
        return self.total * peso_linear(self.bitola_mm)


@dataclass
class ElementoDetalhado:
    nome: str
    tipo: str                     # "viga", "pilar", "laje", "sapata"
    ferros: list = field(default_factory=list)
    concreto_m3: float = 0.0
    forma_m2: float = 0.0
    avisos: list = field(default_factory=list)
    geometria: dict = field(default_factory=dict)   # dados para a prancha do elemento
    calculados: list = field(default_factory=list)  # só quando o usuário editou as barras: os ferros que o cálculo deu

    @property
    def desenho(self) -> list:
        """Ferros que a geometria da prancha representa (sempre os do cálculo)."""
        return self.calculados or self.ferros

    def rotulo(self, pos: str, padrao: str) -> str:
        """Texto da posição na prancha: `padrao`, ou o que ficou dela se o usuário a editou."""
        antes = next((f for f in self.calculados if f.pos == pos), None)
        agora = _na_posicao(self.ferros, pos)
        if antes is None or agora == [antes]:
            return padrao
        return "; ".join(f"{f.pos}  {f.n} φ {f.bitola_mm:g}  C={f.comp:.2f} (editada)" for f in agora) or f"{pos}  retirada na edição"

    @property
    def peso_aco(self) -> float:
        return sum(f.peso for f in self.ferros)

    def quadro(self) -> list[dict]:
        return [dict(pos=f.pos, bitola_mm=f.bitola_mm, n=f.n, comp=f.comp, total=f.total, peso=f.peso)
                for f in self.ferros]


# ---------------------------------------------------------------- barras editadas pelo usuário
# Uma edição é {"ferros": [...], "calculado": [...]}: as barras que valem e a foto do cálculo no momento da edição, para saber se ele mudou depois.
def pos_base(pos: str) -> str:
    """"N1a" (duplicada de N1) conta como N1."""
    return re.sub(r"[a-z]$", "", pos)


def _na_posicao(ferros: list, pos: str) -> list:
    return [f for f in ferros if pos in (f.pos, pos_base(f.pos))]


def _foto(ferros: list) -> list:
    """Dados graváveis em JSON; comprimento arredondado para a comparação sobreviver a salvar e reabrir."""
    return [asdict(f) | {"bitola_mm": float(f.bitola_mm), "n": int(f.n), "comp": round(float(f.comp), 4)} for f in ferros]


def nova_edicao(calculados: list, ferros: list) -> dict:
    return {"ferros": _foto(ferros), "calculado": _foto(calculados)}


def ler_edicoes(d: dict | None) -> dict:
    """Confere as edições gravadas no projeto. Levanta ValueError se estiverem danificadas."""
    try:
        for e in (d or {}).values():
            validar_ferros([Ferro(**f) for f in e["ferros"]])
            [Ferro(**f) for f in e["calculado"]]
    except (KeyError, TypeError, AttributeError) as erro:
        raise ValueError("As barras editadas gravadas no projeto estão danificadas.") from erro
    return dict(d or {})


def validar_ferros(ferros: list) -> None:
    if len({f.pos for f in ferros}) != len(ferros) or any(not f.pos.strip() for f in ferros):
        raise ValueError("Cada posição precisa de um nome, sem repetir.")
    if any(f.n < 1 or f.bitola_mm <= 0 or f.comp <= 0 for f in ferros):
        raise ValueError("Bitola, quantidade e comprimento precisam ser maiores que zero.")


def desatualizada(calculados: list, edicao: dict) -> bool:
    return _foto(calculados) != edicao["calculado"]


def area_cm2(ferros: list) -> float:
    return sum(f.n * math.pi * f.bitola_mm**2 / 400 for f in ferros)


def faltas(calculados: list, ferros: list) -> list:
    """Avisos das posições que ficaram com menos aço, ou barra mais curta, que o calculado."""
    saida = []
    for c in calculados:
        agora = _na_posicao(ferros, c.pos)
        if area_cm2(agora) < area_cm2([c]) * 0.999:
            saida.append(f"ABAIXO DO CALCULADO em {c.pos}: {area_cm2(agora):.2f} cm² (calculado {area_cm2([c]):.2f} cm²).")
        elif any(f.comp < c.comp - 0.01 for f in agora):
            saida.append(f"BARRA MAIS CURTA que a calculada em {c.pos}: {min(f.comp for f in agora):.2f} m (calculado {c.comp:.2f} m).")
    return saida


def aplicar_edicao(e: ElementoDetalhado, edicao: dict | None) -> ElementoDetalhado:
    if not edicao:
        return e
    ferros = [Ferro(**f) for f in edicao["ferros"]]
    avisos = ["Barras editadas pelo usuário: as verificações do cálculo são as da armadura calculada, não as destas barras.", *faltas(e.ferros, ferros)]
    if desatualizada(e.ferros, edicao):
        avisos.append("REVISAR: o cálculo mudou depois da edição destas barras.")
    return replace(e, ferros=ferros, calculados=e.ferros, avisos=[*e.avisos, *avisos])


def editavel(f):
    """Para as funções resultado -> ElementoDetalhado: usa as barras de `resultado.edicao`, se houver."""
    @functools.wraps(f)
    def g(*args, **kw):
        return aplicar_edicao(f(*args, **kw), next((a.edicao for a in args if getattr(a, "edicao", None)), None))
    return g

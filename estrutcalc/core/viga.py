"""Modelo de dados da viga (SI: N, m). Cargas positivas para baixo."""
from dataclasses import dataclass, field
from typing import Literal


@dataclass
class Apoio:
    x: float
    tipo: Literal["engaste", "articulado"] = "articulado"


@dataclass
class CargaDistribuida:
    x0: float
    x1: float
    q: float  # N/m
    tipo: Literal["g", "q"] = "g"  # permanente ou variável


@dataclass
class CargaPontual:
    x: float
    P: float  # N
    tipo: Literal["g", "q"] = "g"  # permanente ou variável


@dataclass
class Viga:
    comprimento: float
    ei: float  # N·m²
    apoios: list[Apoio] = field(default_factory=list)
    distribuidas: list[CargaDistribuida] = field(default_factory=list)
    pontuais: list[CargaPontual] = field(default_factory=list)

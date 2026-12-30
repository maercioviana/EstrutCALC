"""Base das pranchas: primitivas 2D em mm de papel e helpers (cotas, quadro de ferros, carimbo). DXF e PDF leem a
mesma lista de primitivas, então o desenho e o quadro de ferros sempre conferem com o cálculo."""
from dataclasses import dataclass
from datetime import date

from estrutcalc.core.ferro import Ferro

PAPEIS = {"A3": (420.0, 297.0)}
ESCALAS = (5, 10, 20, 25, 30, 50, 75, 100, 150, 200)
CAMADAS = {"CONTORNO": 7, "ARMADURA": 1, "COTAS": 3, "TEXTOS": 7, "CARIMBO": 7, "EIXOS": 8}
AVISO = "Ferramenta de apoio: o engenheiro responsável confere e assina (ART/RRT)."


@dataclass
class Prim:
    tipo: str                        # "linha", "polilinha", "circulo", "texto"
    camada: str
    pts: list                        # [(x, y)] em mm de papel; círculo: [centro]
    texto: str = ""
    altura: float = 2.5              # altura do texto (mm)
    tracejado: bool = False
    fechada: bool = False
    raio: float = 0.0


def escolher_escala(tamanho_m: float, limite_mm: float, escalas=ESCALAS) -> int:
    """Menor escala (maior desenho) em que `tamanho_m` cabe em `limite_mm` de papel."""
    for e in escalas:
        if tamanho_m * 1000 / e <= limite_mm:
            return e
    return escalas[-1]


def nova_prancha(papel: str = "A3") -> tuple[list, float, float]:
    if papel not in PAPEIS:
        raise ValueError(f"Papel '{papel}' não suportado (use A3).")
    W, H = PAPEIS[papel]
    p: list[Prim] = []
    retangulo(p, "CARIMBO", 5, 5, W - 5, H - 5)
    return p, W, H


def linha(p, camada, a, b, **kw):
    p.append(Prim("linha", camada, [a, b], **kw))


def polilinha(p, camada, pts, **kw):
    p.append(Prim("polilinha", camada, list(pts), **kw))


def circulo(p, camada, c, raio):
    p.append(Prim("circulo", camada, [c], raio=raio))


def retangulo(p, camada, x0, y0, x1, y1, **kw):
    p.append(Prim("polilinha", camada, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], fechada=True, **kw))


def texto(p, x, y, txt, altura=2.5, camada="TEXTOS"):
    p.append(Prim("texto", camada, [(x, y)], txt, altura))


def cota_h(p, x0, x1, y, txt):
    linha(p, "COTAS", (x0, y), (x1, y))
    for x in (x0, x1):
        linha(p, "COTAS", (x, y - 1.5), (x, y + 1.5))
    texto(p, (x0 + x1) / 2 - 3 * len(txt) / 2 * 0.5, y + 1.2, txt, 2.2, "COTAS")


def cota_v(p, y0, y1, x, txt):
    linha(p, "COTAS", (x, y0), (x, y1))
    for y in (y0, y1):
        linha(p, "COTAS", (x - 1.5, y), (x + 1.5, y))
    texto(p, x + 1.5, (y0 + y1) / 2, txt, 2.2, "COTAS")


def cm(x: float) -> str:
    return f"{x * 100:g}"


def quadro_ferros(p, ferros: list[Ferro], x: float, y_topo: float, titulo: str = "QUADRO DE FERROS", elem=None) -> float:
    """Desenha a tabela (Pos., φ, Qtd., C. unit., C. total, Peso) com linha de total; devolve o peso total (kg).
    `elem`: elemento detalhado; se o usuário editou as barras, a tabela diz isso e não passa da altura prevista na folha."""
    quadro = [dict(pos=f.pos, bitola_mm=f.bitola_mm, n=f.n, comp=f.comp, total=f.total, peso=f.peso) for f in ferros]
    peso_total = sum(q["peso"] for q in quadro)
    colunas = [20, 20, 20, 35, 35, 25]
    xs = [x]
    for w in colunas:
        xs.append(xs[-1] + w)
    editado = elem is not None and bool(elem.calculados)
    alt = 7.0 * min(1.0, (len(elem.calculados) + 2) / (len(ferros) + 2)) if editado else 7.0
    cab = ["Pos.", "φ (mm)", "Qtd.", "C. unit. (m)", "C. total (m)", "Peso (kg)"]
    linhas = [cab] + [[q["pos"], f"{q['bitola_mm']:g}", str(q["n"]), f"{q['comp']:.2f}", f"{q['total']:.2f}",
                       f"{q['peso']:.1f}"] for q in quadro] + [["Total", "", "", "", "", f"{peso_total:.1f}"]]
    for i, lin in enumerate(linhas):
        yb = y_topo - (i + 1) * alt
        retangulo(p, "TEXTOS", xs[0], yb, xs[-1], yb + alt)
        for j, txt in enumerate(lin):
            texto(p, xs[j] + 1.5, yb + 0.3 * alt, txt, min(2.3, 0.6 * alt))
    for xv in xs[1:-1]:
        linha(p, "TEXTOS", (xv, y_topo - len(linhas) * alt), (xv, y_topo))
    if editado:
        texto(p, x, y_topo + 3, titulo + " — BARRAS EDITADAS: vale este quadro; o desenho é o do cálculo", 2.2)
    else:
        texto(p, x, y_topo + 3, titulo, 3.0)
    return peso_total


def carimbo(p, W: float, titulo: str, linhas: list[str], escala: int, papel: str) -> None:
    retangulo(p, "CARIMBO", W - 190, 5, W - 5, 45)
    texto(p, W - 187, 38, titulo, 4.0, "CARIMBO")
    y = 32.0
    for lin in linhas + [f"Escala 1:{escala}   Folha {papel}   Data {date.today():%d/%m/%Y}"]:
        texto(p, W - 187, y, lin, 3.0, "CARIMBO")
        y -= 6
    texto(p, W - 187, 9, AVISO, 2.4, "CARIMBO")


def empacotar(p, escala: int, papel: str, W: float, H: float, ferros: list[Ferro]) -> dict:
    quadro = [dict(pos=f.pos, bitola_mm=f.bitola_mm, n=f.n, comp=f.comp, total=f.total, peso=f.peso) for f in ferros]
    return dict(prims=p, escala=escala, papel=papel, largura=W, altura=H, quadro_ferros=quadro,
                peso_total=sum(q["peso"] for q in quadro))

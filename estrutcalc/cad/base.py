"""Base de arquitetura importada (DWG/DXF): leitura, ajustes de escala/posição e captura rápida de pontos."""
import math
import tempfile
from dataclasses import dataclass
from itertools import combinations

from estrutcalc.cad import geom as g
from estrutcalc.cad.dxf_io import importar_dxf
from estrutcalc.cad.modelo import Arco, Circulo, Desenho, Texto
from estrutcalc.io.dwg import dwg_para_dxf

CELULA = 1.0                    # m, tamanho da célula do índice de captura
CELULAS_POR_SEGMENTO = 400      # segmentos maiores que isso ficam numa lista à parte
LADOS_CIRCULO = 48
ESPESSURA_MIN, ESPESSURA_MAX = 0.05, 0.40       # m, distância entre as faces de uma parede
FOLGA_CLIQUE = 0.10             # m, quanto o clique pode cair fora da parede
FACES_ANALISADAS = 60           # shortcut: só as linhas mais próximas do clique; aumentar se houver hachura explodida em linhas


def abrir_base(caminho: str, escala: float | None = None) -> tuple[Desenho, list]:
    """Abre DXF ou DWG. Ver `importar_dxf` quanto às unidades."""
    if not caminho.lower().endswith(".dwg"):
        return importar_dxf(caminho, escala)
    with tempfile.TemporaryDirectory() as pasta:
        return importar_dxf(dwg_para_dxf(caminho, pasta), escala)


def transformar(d: Desenho, f) -> None:
    for e in d.entidades.values():
        e.transformar(f)


def mover_para_origem(d: Desenho) -> None:
    b = d.limites()
    if b is not None:
        transformar(d, lambda p: (p[0] - b[0], p[1] - b[1]))


def calibrar(d: Desenho, p1, p2, distancia_real: float) -> float:
    """Escala a base em torno de p1 para que p1–p2 passe a medir `distancia_real` (m). Devolve o fator."""
    atual = g.dist(p1, p2)
    if atual < 1e-9 or not distancia_real > 0 or not math.isfinite(distancia_real):
        raise ValueError("Marque dois pontos diferentes e informe uma distância maior que zero.")
    k = distancia_real / atual
    transformar(d, lambda p: g.escalar(p, p1, k))
    return k


def alinhar(d: Desenho, p1, p2) -> float:
    """Gira a base em torno de p1 até p1–p2 ficar paralelo ao eixo mais próximo. Devolve o ângulo aplicado (graus)."""
    if g.dist(p1, p2) < 1e-9:
        raise ValueError("Marque dois pontos diferentes.")
    ang = g.angulo(p1, p2) % 90.0
    giro = -ang if ang <= 45.0 else 90.0 - ang
    transformar(d, lambda p: g.girar(p, p1, giro))
    return giro


def segmentos_de(e) -> list:
    """Segmentos retos que representam a entidade na tela e na captura."""
    if isinstance(e, Texto):
        return []
    if isinstance(e, (Circulo, Arco)):
        a0, varredura = (e.a0, (e.a1 - e.a0) % 360 or 360.0) if isinstance(e, Arco) else (0.0, 360.0)
        n = max(4, int(LADOS_CIRCULO * varredura / 360))
        pts = [g.polar(e.c, e.r, a0 + varredura * i / n) for i in range(n + 1)]
        return list(zip(pts, pts[1:]))
    return e.segmentos()


class IndiceCaptura:
    """Grade espacial dos segmentos: a captura olha só os vizinhos do cursor, qualquer que seja o tamanho da base."""

    def __init__(self, segmentos: list):
        self.celulas: dict = {}
        self.grandes: list = []
        for s in segmentos:
            (x0, y0), (x1, y1) = s
            i0, i1 = sorted((int(x0 // CELULA), int(x1 // CELULA)))
            j0, j1 = sorted((int(y0 // CELULA), int(y1 // CELULA)))
            if (i1 - i0 + 1) * (j1 - j0 + 1) > CELULAS_POR_SEGMENTO:
                self.grandes.append(s)
                continue
            for i in range(i0, i1 + 1):
                for j in range(j0, j1 + 1):
                    self.celulas.setdefault((i, j), []).append(s)

    def _perto(self, p, tol: float) -> list:
        i0, i1 = int((p[0] - tol) // CELULA), int((p[0] + tol) // CELULA)
        j0, j1 = int((p[1] - tol) // CELULA), int((p[1] + tol) // CELULA)
        if (i1 - i0 + 1) * (j1 - j0 + 1) > 2500:          # zoom muito afastado: capturar não faz sentido
            return []
        vistos = {id(s): s for i in range(i0, i1 + 1) for j in range(j0, j1 + 1) for s in self.celulas.get((i, j), ())}
        vistos.update((id(s), s) for s in self.grandes)
        return [(d, s) for s in vistos.values() if (d := g.dist_ponto_segmento(p, *s)) <= tol]

    def capturar(self, p, tol: float):
        """(ponto, "fim" | "inter" | "medio" | "prox") ou None, nesta ordem de preferência."""
        perto = [s for _, s in sorted(self._perto(p, tol), key=lambda t: t[0])]
        if not perto:
            return None

        def melhor(pontos):
            pontos = [q for q in pontos if g.dist(p, q) <= tol]
            return min(pontos, key=lambda q: g.dist(p, q)) if pontos else None

        q = melhor(q for s in perto for q in s)
        if q:
            return q, "fim"
        q = melhor(r for n, a in enumerate(perto[:30]) for b in perto[n + 1:30] for r in _cruzamento(a, b))
        if q:
            return q, "inter"
        q = melhor(g.ponto_medio(*s) for s in perto)
        if q:
            return q, "medio"
        return g.ponto_mais_proximo_no_segmento(p, *perto[0]), "prox"


@dataclass
class Parede:
    centro: tuple                   # ponto na linha de centro
    espessura: float
    direcoes: list                  # vetores unitários: um, ou dois quando o clique cai no encontro de duas paredes


def parede_em(indice: IndiceCaptura, p, tol: float) -> Parede | None:
    """Parede sob o clique: o par de linhas paralelas mais justo em volta de p. Num encontro, o centro é o cruzamento dos dois eixos."""
    folga = min(tol, FOLGA_CLIQUE)
    perto = sorted(indice._perto(p, ESPESSURA_MAX + folga), key=lambda t: t[0])
    faces = [(s, g.mul(g.sub(s[1], s[0]), 1 / c)) for _, s in perto[:FACES_ANALISADAS] if (c := g.dist(*s)) > 1e-6]
    pares = []                                                  # (quanto p está fora da parede, espessura, centro, direção)
    for (a, u), (b, w) in combinations(faces, 2):
        if abs(g.cruz(u, w)) > 0.02:                            # mais de ~1° entre as faces
            continue
        n = (-u[1], u[0])
        da, db = (g.dot(g.sub(p, g.pe_da_perpendicular(p, *s)), n) for s in (a, b))
        esp, fora = abs(da - db), min(abs(da), abs(db)) if da * db > 0 else 0.0
        if not ESPESSURA_MIN - 1e-6 <= esp <= ESPESSURA_MAX + 1e-6 or fora > folga:
            continue
        # num canto a face interna termina antes: aceita passar do fim dela até uma espessura
        if all(-esp <= t * c <= c + esp for s in (a, b) for c in [g.dist(*s)] for t in [g.parametro_no_segmento(p, *s)]):
            pares.append((round(fora, 6), round(esp, 6), g.sub(p, g.mul(n, (da + db) / 2)), u))
    if not pares:
        return None
    fora, esp, centro, u = min(pares, key=lambda c: c[:2])
    cruzadas = [c for c in pares if c[0] == fora == 0 and abs(g.cruz(u, c[3])) > 0.17]          # mais de ~10°: outra parede
    if not cruzadas:
        return Parede(centro, esp, [u])
    _, _, c2, u2 = min(cruzadas, key=lambda c: c[:2])
    return Parede(g.inter_retas(centro, g.soma(centro, u), c2, g.soma(c2, u2))[0], esp, [u, u2])


def _cruzamento(a, b) -> list:
    (x1, y1), (x2, y2) = a
    (x3, y3), (x4, y4) = b
    den = (x2 - x1) * (y4 - y3) - (y2 - y1) * (x4 - x3)
    if abs(den) < 1e-12:
        return []
    t = ((x3 - x1) * (y4 - y3) - (y3 - y1) * (x4 - x3)) / den
    u = ((x3 - x1) * (y2 - y1) - (y3 - y1) * (x2 - x1)) / den
    if -1e-9 <= t <= 1 + 1e-9 and -1e-9 <= u <= 1 + 1e-9:
        return [(x1 + t * (x2 - x1), y1 + t * (y2 - y1))]
    return []

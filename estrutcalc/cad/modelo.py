"""Modelo de desenho 2D estilo CAD: entidades (linha, polilinha, círculo, arco, texto, cota), camadas, edição e captura de pontos."""
import copy
import math
from dataclasses import dataclass, field

from estrutcalc.cad import geom as g

TOL_PONTO = 1e-6


@dataclass
class Camada:
    nome: str
    cor: int = 7                 # índice de cor ACI (1 vermelho, 2 amarelo, 3 verde, 4 ciano, 5 azul, 6 magenta, 7 branco/preto, 8 cinza)
    visivel: bool = True
    travada: bool = False


COR_ACI = {1: "#d62728", 2: "#c9a800", 3: "#2ca02c", 4: "#17a2b8", 5: "#1f4fd8", 6: "#b0359a", 7: "#222222", 8: "#808080", 9: "#b0b0b0"}


def cor_hex(aci: int) -> str:
    return COR_ACI.get(aci, "#222222")


@dataclass
class Entidade:
    id: int = 0
    camada: str = "0"

    tipo = "entidade"

    def pontos_captura(self) -> list:           # [(ponto, "fim"|"medio"|"centro"|"quad")]
        return []

    def segmentos(self) -> list:                # segmentos retos para interseção/aparar
        return []

    def circulos(self) -> list:                 # [(centro, raio)] para interseção
        return []

    def bbox(self):
        pts = [p for p, _ in self.pontos_captura()]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        return (min(xs), min(ys), max(xs), max(ys))

    def distancia(self, p) -> float:
        return min((g.dist_ponto_segmento(p, a, b) for a, b in self.segmentos()), default=float("inf"))

    def transformar(self, f) -> None:
        raise NotImplementedError


def _fator(f) -> float:
    return g.dist(f((1.0, 0.0)), f((0.0, 0.0)))


@dataclass
class Linha(Entidade):
    p1: tuple = (0.0, 0.0)
    p2: tuple = (1.0, 0.0)
    tipo = "linha"

    def pontos_captura(self):
        return [(self.p1, "fim"), (self.p2, "fim"), (g.ponto_medio(self.p1, self.p2), "medio")]

    def segmentos(self):
        return [(self.p1, self.p2)]

    def transformar(self, f):
        self.p1, self.p2 = f(self.p1), f(self.p2)


@dataclass
class Polilinha(Entidade):
    pts: list = field(default_factory=list)
    fechada: bool = False
    tipo = "polilinha"

    def segmentos(self):
        n = len(self.pts)
        s = [(self.pts[i], self.pts[i + 1]) for i in range(n - 1)]
        if self.fechada and n > 2:
            s.append((self.pts[-1], self.pts[0]))
        return s

    def pontos_captura(self):
        c = [(p, "fim") for p in self.pts]
        c += [(g.ponto_medio(a, b), "medio") for a, b in self.segmentos()]
        return c

    def transformar(self, f):
        self.pts = [f(p) for p in self.pts]


@dataclass
class Circulo(Entidade):
    c: tuple = (0.0, 0.0)
    r: float = 1.0
    tipo = "circulo"

    def pontos_captura(self):
        x, y = self.c
        return [(self.c, "centro"), ((x + self.r, y), "quad"), ((x, y + self.r), "quad"), ((x - self.r, y), "quad"), ((x, y - self.r), "quad")]

    def circulos(self):
        return [(self.c, self.r)]

    def distancia(self, p):
        return abs(g.dist(p, self.c) - self.r)

    def transformar(self, f):
        k = _fator(f)
        self.c, self.r = f(self.c), self.r * k


@dataclass
class Arco(Entidade):
    c: tuple = (0.0, 0.0)
    r: float = 1.0
    a0: float = 0.0              # graus, anti-horário de a0 a a1
    a1: float = 90.0
    tipo = "arco"

    def _ponto(self, ang):
        return g.polar(self.c, self.r, ang)

    def pontos_captura(self):
        meio = self.a0 + ((self.a1 - self.a0) % 360) / 2
        return [(self.c, "centro"), (self._ponto(self.a0), "fim"), (self._ponto(self.a1), "fim"), (self._ponto(meio), "medio")]

    def circulos(self):
        return [(self.c, self.r)]

    def distancia(self, p):
        if g.no_arco(g.angulo(self.c, p), self.a0, self.a1):
            return abs(g.dist(p, self.c) - self.r)
        return min(g.dist(p, self._ponto(self.a0)), g.dist(p, self._ponto(self.a1)))

    def transformar(self, f):
        meio = self.a0 + ((self.a1 - self.a0) % 360) / 2
        c2, s2, e2, m2 = f(self.c), f(self._ponto(self.a0)), f(self._ponto(self.a1)), f(self._ponto(meio))
        self.r = g.dist(c2, s2)
        a0, a1 = g.angulo(c2, s2), g.angulo(c2, e2)
        if not g.no_arco(g.angulo(c2, m2), a0, a1):          # espelhamento inverte o sentido: troca início e fim
            a0, a1 = a1, a0
        self.c, self.a0, self.a1 = c2, a0, a1

    def bbox(self):
        pts = [p for p, _ in self.pontos_captura() if _ != "centro"]
        for q in (0, 90, 180, 270):
            if g.no_arco(q, self.a0, self.a1):
                pts.append(self._ponto(q))
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        return (min(xs), min(ys), max(xs), max(ys))


@dataclass
class Texto(Entidade):
    p: tuple = (0.0, 0.0)
    texto: str = ""
    altura: float = 0.2
    ang: float = 0.0
    tipo = "texto"

    def pontos_captura(self):
        return [(self.p, "fim")]

    def bbox(self):
        w = len(self.texto) * self.altura * 0.6
        fim = g.polar(self.p, w, self.ang)
        topo = g.polar(self.p, self.altura, self.ang + 90)
        xs, ys = [self.p[0], fim[0], topo[0]], [self.p[1], fim[1], topo[1]]
        return (min(xs), min(ys), max(xs), max(ys))

    def distancia(self, p):
        x0, y0, x1, y1 = self.bbox()
        dx, dy = max(x0 - p[0], 0.0, p[0] - x1), max(y0 - p[1], 0.0, p[1] - y1)
        return math.hypot(dx, dy)

    def transformar(self, f):
        u = g.polar((0.0, 0.0), 1.0, self.ang)
        p2, q2 = f(self.p), f((self.p[0] + u[0], self.p[1] + u[1]))
        self.altura *= g.dist(p2, q2)
        self.ang = g.angulo(p2, q2)
        self.p = p2


@dataclass
class Cota(Entidade):
    p1: tuple = (0.0, 0.0)
    p2: tuple = (1.0, 0.0)
    desloc: float = 0.5          # afastamento da linha de cota (positivo à esquerda de p1 → p2)
    altura_texto: float = 0.15
    tipo = "cota"

    def geometria(self):
        a, b = g.deslocar_segmento(self.p1, self.p2, self.desloc, 1)
        return a, b, f"{g.dist(self.p1, self.p2):.2f}"

    def segmentos(self):
        a, b, _ = self.geometria()
        return [(a, b), (self.p1, a), (self.p2, b)]

    def pontos_captura(self):
        a, b, _ = self.geometria()
        return [(self.p1, "fim"), (self.p2, "fim"), (g.ponto_medio(a, b), "medio")]

    def transformar(self, f):
        n1, n2 = f(self.p1), f(self.p2)
        k = g.dist(n1, n2) / max(g.dist(self.p1, self.p2), 1e-12)
        ref = g.deslocar_segmento(self.p1, self.p2, 1.0, 1)[0]
        lado = g.lado_do_ponto(f(ref), n1, n2)               # −1 se o espelhamento trocou o lado da linha de cota
        self.desloc = self.desloc * k * lado
        self.altura_texto *= k
        self.p1, self.p2 = n1, n2


TIPOS = {c.tipo: c for c in (Linha, Polilinha, Circulo, Arco, Texto, Cota)}


def para_dict_entidade(e: Entidade) -> dict:
    d = {k: (list(v) if isinstance(v, tuple) else v) for k, v in e.__dict__.items()}
    d["tipo"] = e.tipo
    if "pts" in d:
        d["pts"] = [list(p) for p in d["pts"]]
    return d


def de_dict_entidade(d: dict) -> Entidade:
    d = dict(d)
    cls = TIPOS[d.pop("tipo")]
    for k, v in list(d.items()):
        if k == "pts":
            d[k] = [tuple(p) for p in v]
        elif isinstance(v, list):
            d[k] = tuple(v)
    return cls(**d)


class Desenho:
    """Conjunto de entidades e camadas com histórico de desfazer/refazer. Cada operação de edição é um passo do histórico."""

    def __init__(self):
        self.entidades: dict = {}
        self.camadas: dict = {"0": Camada("0", 7)}
        self.camada_ativa = "0"
        self._proximo = 1
        self._passado: list = []
        self._futuro: list = []

    # ------------------------------------------------------------ histórico
    def _estado(self):
        return copy.deepcopy((self.entidades, self.camadas, self.camada_ativa, self._proximo))

    def _empilhar(self):
        self._passado.append(self._estado())
        self._futuro.clear()
        if len(self._passado) > 200:
            self._passado.pop(0)

    def desfazer(self) -> bool:
        if not self._passado:
            return False
        self._futuro.append(self._estado())
        self.entidades, self.camadas, self.camada_ativa, self._proximo = self._passado.pop()
        return True

    def refazer(self) -> bool:
        if not self._futuro:
            return False
        self._passado.append(self._estado())
        self.entidades, self.camadas, self.camada_ativa, self._proximo = self._futuro.pop()
        return True

    # ------------------------------------------------------------ camadas
    def nova_camada(self, nome: str, cor: int = 7) -> Camada:
        if not nome.strip():
            raise ValueError("O nome da camada não pode ser vazio.")
        if nome in self.camadas:
            raise ValueError(f"A camada '{nome}' já existe.")
        self._empilhar()
        self.camadas[nome] = Camada(nome, cor)
        return self.camadas[nome]

    def definir_camada_ativa(self, nome: str) -> None:
        if nome not in self.camadas:
            raise ValueError(f"A camada '{nome}' não existe.")
        if self.camadas[nome].travada:
            raise ValueError(f"A camada '{nome}' está travada.")
        self.camada_ativa = nome

    def alterar_camada(self, nome: str, **campos) -> None:
        c = self.camadas[nome]
        self._empilhar()
        for k, v in campos.items():
            setattr(c, k, v)

    def excluir_camada(self, nome: str) -> None:
        if nome == "0":
            raise ValueError("A camada 0 não pode ser excluída.")
        if any(e.camada == nome for e in self.entidades.values()):
            raise ValueError(f"A camada '{nome}' tem objetos: mova-os antes de excluí-la.")
        self._empilhar()
        self.camadas.pop(nome)
        if self.camada_ativa == nome:
            self.camada_ativa = "0"

    def move_para_camada(self, ids: list, nome: str) -> None:
        if nome not in self.camadas:
            raise ValueError(f"A camada '{nome}' não existe.")
        self._empilhar()
        for i in ids:
            self.entidades[i].camada = nome

    def editavel(self, ent: Entidade) -> bool:
        c = self.camadas.get(ent.camada)
        return c is not None and c.visivel and not c.travada

    # ------------------------------------------------------------ criação
    def adicionar(self, ent: Entidade, empilhar: bool = True) -> int:
        if empilhar:
            self._empilhar()
        ent.id = self._proximo
        self._proximo += 1
        if not ent.camada or ent.camada not in self.camadas:
            ent.camada = self.camada_ativa
        self.entidades[ent.id] = ent
        return ent.id

    def linha(self, p1, p2) -> int:
        if g.dist(p1, p2) < TOL_PONTO:
            raise ValueError("A linha precisa de dois pontos diferentes.")
        return self.adicionar(Linha(camada=self.camada_ativa, p1=tuple(p1), p2=tuple(p2)))

    def polilinha(self, pts, fechada=False) -> int:
        pts = [tuple(p) for p in pts]
        if len(pts) < 2:
            raise ValueError("A polilinha precisa de ao menos dois pontos.")
        return self.adicionar(Polilinha(camada=self.camada_ativa, pts=pts, fechada=fechada))

    def retangulo(self, p1, p2) -> int:
        if abs(p1[0] - p2[0]) < TOL_PONTO or abs(p1[1] - p2[1]) < TOL_PONTO:
            raise ValueError("O retângulo precisa de dois cantos opostos com largura e altura.")
        return self.polilinha([p1, (p2[0], p1[1]), p2, (p1[0], p2[1])], True)

    def circulo(self, c, r) -> int:
        if r <= TOL_PONTO:
            raise ValueError("O raio do círculo deve ser maior que zero.")
        return self.adicionar(Circulo(camada=self.camada_ativa, c=tuple(c), r=float(r)))

    def arco(self, c, r, a0, a1) -> int:
        if r <= TOL_PONTO:
            raise ValueError("O raio do arco deve ser maior que zero.")
        return self.adicionar(Arco(camada=self.camada_ativa, c=tuple(c), r=float(r), a0=a0 % 360, a1=a1 % 360))

    def arco_3_pontos(self, p1, p2, p3) -> int:
        """Arco que passa por três pontos (do primeiro ao último, pelo segundo)."""
        r = g.inter_retas(g.ponto_medio(p1, p2), g.soma(g.ponto_medio(p1, p2), (-(p2[1] - p1[1]), p2[0] - p1[0])),
                          g.ponto_medio(p2, p3), g.soma(g.ponto_medio(p2, p3), (-(p3[1] - p2[1]), p3[0] - p2[0])))
        if r is None:
            raise ValueError("Os três pontos são colineares: não definem um arco.")
        c = r[0]
        raio = g.dist(c, p1)
        a1, am, a3 = g.angulo(c, p1), g.angulo(c, p2), g.angulo(c, p3)
        if g.no_arco(am, a1, a3):
            return self.arco(c, raio, a1, a3)
        return self.arco(c, raio, a3, a1)

    def texto(self, p, texto, altura=0.2, ang=0.0) -> int:
        if not texto:
            raise ValueError("O texto não pode ser vazio.")
        return self.adicionar(Texto(camada=self.camada_ativa, p=tuple(p), texto=texto, altura=altura, ang=ang))

    def cota(self, p1, p2, desloc=0.5) -> int:
        if g.dist(p1, p2) < TOL_PONTO:
            raise ValueError("A cota precisa de dois pontos diferentes.")
        return self.adicionar(Cota(camada=self.camada_ativa, p1=tuple(p1), p2=tuple(p2), desloc=desloc))

    # ------------------------------------------------------------ edição
    def _alvos(self, ids) -> list:
        saida = []
        for i in ids:
            e = self.entidades.get(i)
            if e is None:
                raise ValueError(f"O objeto {i} não existe.")
            if not self.editavel(e):
                continue                               # camada travada ou oculta: ignora, como o AutoCAD
            saida.append(e)
        if not saida:
            raise ValueError("Nenhum objeto editável selecionado (camada travada ou oculta?).")
        return saida

    def apagar(self, ids) -> int:
        alvos = self._alvos(ids)
        self._empilhar()
        for e in alvos:
            self.entidades.pop(e.id)
        return len(alvos)

    def _transformar(self, ids, f, copiar: bool) -> list:
        alvos = self._alvos(ids)
        self._empilhar()
        novos = []
        for e in alvos:
            alvo = copy.deepcopy(e) if copiar else e
            alvo.transformar(f)
            if copiar:
                novos.append(self.adicionar(alvo, empilhar=False))
            else:
                novos.append(e.id)
        return novos

    def mover(self, ids, dx, dy) -> list:
        return self._transformar(ids, lambda p: (p[0] + dx, p[1] + dy), False)

    def copiar(self, ids, dx, dy) -> list:
        return self._transformar(ids, lambda p: (p[0] + dx, p[1] + dy), True)

    def rotacionar(self, ids, centro, ang, copiar=False) -> list:
        return self._transformar(ids, lambda p: g.girar(p, centro, ang), copiar)

    def escalar(self, ids, centro, fator, copiar=False) -> list:
        if fator <= 0:
            raise ValueError("O fator de escala deve ser maior que zero.")
        return self._transformar(ids, lambda p: g.escalar(p, centro, fator), copiar)

    def espelhar(self, ids, a, b, manter=True) -> list:
        """Espelha em torno do eixo a–b; `manter` conserva os originais (cria cópias espelhadas)."""
        g.espelhar((0.0, 0.0), a, b)                     # valida o eixo
        return self._transformar(ids, lambda p: g.espelhar(p, a, b), manter)

    def matriz_retangular(self, ids, n_lin, n_col, d_lin, d_col) -> list:
        if n_lin < 1 or n_col < 1 or n_lin * n_col < 2:
            raise ValueError("A matriz precisa de ao menos duas posições.")
        alvos = self._alvos(ids)
        self._empilhar()
        novos = []
        for i in range(n_lin):
            for j in range(n_col):
                if i == 0 and j == 0:
                    continue
                for e in alvos:
                    c = copy.deepcopy(e)
                    c.transformar(lambda p, dx=j * d_col, dy=i * d_lin: (p[0] + dx, p[1] + dy))
                    novos.append(self.adicionar(c, empilhar=False))
        return novos

    def matriz_polar(self, ids, centro, n, ang_total=360.0) -> list:
        if n < 2:
            raise ValueError("A matriz polar precisa de ao menos dois itens.")
        alvos = self._alvos(ids)
        self._empilhar()
        passo = ang_total / n if abs(ang_total - 360.0) < 1e-9 else ang_total / (n - 1)
        novos = []
        for k in range(1, n):
            for e in alvos:
                c = copy.deepcopy(e)
                c.transformar(lambda p, a=k * passo: g.girar(p, centro, a))
                novos.append(self.adicionar(c, empilhar=False))
        return novos

    def explodir(self, i) -> list:
        e = self.entidades.get(i)
        if not isinstance(e, Polilinha):
            raise ValueError("Só polilinhas podem ser explodidas.")
        self._alvos([i])
        self._empilhar()
        segs = e.segmentos()
        self.entidades.pop(i)
        return [self.adicionar(Linha(camada=e.camada, p1=a, p2=b), empilhar=False) for a, b in segs]

    def juntar(self, ids) -> int:
        """Une linhas e polilinhas conectadas ponta a ponta em uma só polilinha (ordem pela conexão)."""
        alvos = self._alvos(ids)
        if len(alvos) < 2 or not all(isinstance(e, (Linha, Polilinha)) and not getattr(e, "fechada", False) for e in alvos):
            raise ValueError("Selecione ao menos duas linhas ou polilinhas abertas conectadas.")
        trechos = [list(e.pts) if isinstance(e, Polilinha) else [e.p1, e.p2] for e in alvos]
        cadeia = trechos.pop(0)
        while trechos:
            for k, t in enumerate(trechos):
                if g.dist(cadeia[-1], t[0]) < 1e-6:
                    cadeia += t[1:]
                elif g.dist(cadeia[-1], t[-1]) < 1e-6:
                    cadeia += list(reversed(t))[1:]
                elif g.dist(cadeia[0], t[-1]) < 1e-6:
                    cadeia = t[:-1] + cadeia
                elif g.dist(cadeia[0], t[0]) < 1e-6:
                    cadeia = list(reversed(t))[:-1] + cadeia
                else:
                    continue
                trechos.pop(k)
                break
            else:
                raise ValueError("Os objetos selecionados não formam uma cadeia contínua.")
        fechada = len(cadeia) > 2 and g.dist(cadeia[0], cadeia[-1]) < 1e-6
        if fechada:
            cadeia = cadeia[:-1]
        self._empilhar()
        camada = alvos[0].camada
        for e in alvos:
            self.entidades.pop(e.id)
        return self.adicionar(Polilinha(camada=camada, pts=cadeia, fechada=fechada), empilhar=False)

    # ------------------------------------------------------------ deslocar (offset)
    def deslocar(self, i, d, ponto_lado) -> int:
        e = self.entidades.get(i)
        if e is None:
            raise ValueError(f"O objeto {i} não existe.")
        self._alvos([i])
        if d <= TOL_PONTO:
            raise ValueError("A distância de deslocamento deve ser maior que zero.")
        if isinstance(e, Linha):
            lado = g.lado_do_ponto(ponto_lado, e.p1, e.p2)
            a, b = g.deslocar_segmento(e.p1, e.p2, d, lado)
            novo = Linha(camada=e.camada, p1=a, p2=b)
        elif isinstance(e, Polilinha):
            novo = Polilinha(camada=e.camada, pts=self._deslocar_pontos(e, d, ponto_lado), fechada=e.fechada)
        elif isinstance(e, (Circulo, Arco)):
            dentro = g.dist(ponto_lado, e.c) < e.r
            r2 = e.r - d if dentro else e.r + d
            if r2 <= TOL_PONTO:
                raise ValueError("O deslocamento para dentro anula o raio.")
            novo = copy.deepcopy(e)
            novo.r = r2
        else:
            raise ValueError("Este tipo de objeto não pode ser deslocado.")
        return self.adicionar(novo)

    @staticmethod
    def _deslocar_pontos(e: Polilinha, d: float, ponto_lado) -> list:
        segs = e.segmentos()
        mais_perto = min(range(len(segs)), key=lambda k: g.dist_ponto_segmento(ponto_lado, *segs[k]))
        lado = g.lado_do_ponto(ponto_lado, *segs[mais_perto])
        off = [g.deslocar_segmento(a, b, d, lado) for a, b in segs]
        n = len(e.pts)
        pts = []
        for k in range(n):
            if e.fechada:
                ant, atu = off[(k - 1) % len(off)], off[k % len(off)]
            elif k == 0:
                pts.append(off[0][0])
                continue
            elif k == n - 1:
                pts.append(off[-1][1])
                continue
            else:
                ant, atu = off[k - 1], off[k]
            r = g.inter_retas(ant[0], ant[1], atu[0], atu[1])
            pts.append(r[0] if r is not None else atu[0])
        return pts

    # ------------------------------------------------------------ aparar e estender (linhas)
    def _interseccoes_na_linha(self, lin: Linha, limites: list) -> list:
        """Parâmetros t (0..1 e além) onde a RETA da linha cruza as arestas dos limites (segmentos finitos e círculos)."""
        ts = []
        for lim in limites:
            if lim.id == lin.id:
                continue
            for a, b in lim.segmentos():
                r = g.inter_retas(lin.p1, lin.p2, a, b)
                if r is not None and -1e-9 <= r[2] <= 1 + 1e-9:
                    ts.append(r[1])
            for c, raio in lim.circulos():
                for t in g.inter_reta_circulo(lin.p1, lin.p2, c, raio):
                    p = g.soma(lin.p1, g.mul(g.sub(lin.p2, lin.p1), t))
                    if not isinstance(lim, Arco) or g.no_arco(g.angulo(lim.c, p), lim.a0, lim.a1):
                        ts.append(t)
        return ts

    def aparar(self, i, ponto_clique, limites_ids) -> bool:
        lin = self.entidades.get(i)
        if not isinstance(lin, Linha):
            raise ValueError("Aparar só funciona em linhas nesta versão.")
        self._alvos([i])
        limites = [self.entidades[k] for k in limites_ids if k in self.entidades]
        ts = sorted({round(t, 9) for t in self._interseccoes_na_linha(lin, limites) if 1e-9 < t < 1 - 1e-9})
        if not ts:
            raise ValueError("A linha não cruza nenhuma aresta de corte.")
        tc = max(0.0, min(1.0, g.parametro_no_segmento(ponto_clique, lin.p1, lin.p2)))
        pontos = [0.0] + ts + [1.0]
        k = max(j for j in range(len(pontos) - 1) if pontos[j] <= tc + 1e-12)
        t0, t1 = pontos[k], pontos[k + 1]
        d = g.sub(lin.p2, lin.p1)
        pt = lambda t: g.soma(lin.p1, g.mul(d, t))        # noqa: E731
        self._empilhar()
        p_ini, p_fim, camada = lin.p1, lin.p2, lin.camada
        if t0 <= 1e-9:
            lin.p1 = pt(t1)
        elif t1 >= 1 - 1e-9:
            lin.p2 = pt(t0)
        else:
            lin.p1, lin.p2 = p_ini, pt(t0)
            self.adicionar(Linha(camada=camada, p1=pt(t1), p2=p_fim), empilhar=False)
        return True

    def estender(self, i, ponto_clique, limites_ids) -> bool:
        lin = self.entidades.get(i)
        if not isinstance(lin, Linha):
            raise ValueError("Estender só funciona em linhas nesta versão.")
        self._alvos([i])
        limites = [self.entidades[k] for k in limites_ids if k in self.entidades]
        perto_inicio = g.dist(ponto_clique, lin.p1) < g.dist(ponto_clique, lin.p2)
        a, b = (lin.p1, lin.p2) if perto_inicio else (lin.p2, lin.p1)        # a = extremidade a estender
        fake = Linha(id=-1, p1=b, p2=a)                                      # parâmetro t > 1 é além de a
        ts = [t for t in self._interseccoes_na_linha(fake, limites) if t > 1 + 1e-7]
        if not ts:
            raise ValueError("Não há aresta de limite no prolongamento da linha.")
        t = min(ts)
        novo = g.soma(b, g.mul(g.sub(a, b), t))
        self._empilhar()
        if perto_inicio:
            lin.p1 = novo
        else:
            lin.p2 = novo
        return True

    def canto(self, i1, i2) -> bool:
        """Raio 0: ajusta duas linhas até o encontro dos prolongamentos (aparar/estender automático)."""
        l1, l2 = self.entidades.get(i1), self.entidades.get(i2)
        if not (isinstance(l1, Linha) and isinstance(l2, Linha)):
            raise ValueError("O canto funciona com duas linhas.")
        self._alvos([i1, i2])
        r = g.inter_retas(l1.p1, l1.p2, l2.p1, l2.p2)
        if r is None:
            raise ValueError("As linhas são paralelas: não há canto.")
        ponto = r[0]
        self._empilhar()
        for lin in (l1, l2):
            if g.dist(ponto, lin.p1) < g.dist(ponto, lin.p2):
                lin.p1 = ponto
            else:
                lin.p2 = ponto
        return True

    # ------------------------------------------------------------ consultas
    def visiveis(self):
        return [e for e in self.entidades.values() if self.camadas.get(e.camada, Camada(e.camada)).visivel]

    def mais_proxima(self, p, tol: float):
        melhor, dm = None, tol
        for e in self.visiveis():
            d = e.distancia(p)
            if d < dm:
                melhor, dm = e, d
        return melhor

    def na_janela(self, p1, p2, cruzamento: bool | None = None) -> list:
        """Ids dentro da janela. cruzamento=None: da esquerda p/ a direita = só dentro; da direita p/ a esquerda = também os que cruzam."""
        x0, x1 = sorted((p1[0], p2[0]))
        y0, y1 = sorted((p1[1], p2[1]))
        cruza = (p2[0] < p1[0]) if cruzamento is None else cruzamento
        saida = []
        for e in self.visiveis():
            bx0, by0, bx1, by1 = e.bbox()
            dentro = bx0 >= x0 and bx1 <= x1 and by0 >= y0 and by1 <= y1
            if dentro or (cruza and not (bx1 < x0 or bx0 > x1 or by1 < y0 or by0 > y1)):
                saida.append(e.id)
        return saida

    def limites(self):
        es = self.visiveis()
        if not es:
            return None
        b = [e.bbox() for e in es]
        return (min(x[0] for x in b), min(x[1] for x in b), max(x[2] for x in b), max(x[3] for x in b))

    # ------------------------------------------------------------ captura de pontos (snap)
    def snap(self, p, tol: float, modos=("fim", "medio", "centro", "quad", "inter", "perp", "prox"), base=None):
        """Ponto de captura mais próximo de p dentro de `tol`: (ponto, tipo) ou None. Prioridade: pontos notáveis > interseção > perp > prox."""
        proximas = [e for e in self.visiveis() if (lambda b: not (b[2] < p[0] - tol or b[0] > p[0] + tol or b[3] < p[1] - tol or b[1] > p[1] + tol))(e.bbox())]
        melhor, dm = None, tol
        for e in proximas:
            for q, t in e.pontos_captura():
                if t in modos and g.dist(p, q) < dm:
                    melhor, dm = (q, t), g.dist(p, q)
        if melhor:
            return melhor
        if "inter" in modos:
            for k, e1 in enumerate(proximas):
                for e2 in proximas[k + 1:]:
                    for q in self._interseccoes_entre(e1, e2):
                        if g.dist(p, q) < dm:
                            melhor, dm = (q, "inter"), g.dist(p, q)
        if melhor:
            return melhor
        if "perp" in modos and base is not None:
            for e in proximas:
                for a, b in e.segmentos():
                    q = g.pe_da_perpendicular(base, a, b)
                    if g.dist_ponto_segmento(q, a, b) < 1e-9 and g.dist(p, q) < dm:
                        melhor, dm = (q, "perp"), g.dist(p, q)
        if melhor:
            return melhor
        if "prox" in modos:
            for e in proximas:
                for a, b in e.segmentos():
                    q = g.ponto_mais_proximo_no_segmento(p, a, b)
                    if g.dist(p, q) < dm:
                        melhor, dm = (q, "prox"), g.dist(p, q)
                for c, r in e.circulos():
                    d = g.dist(p, c)
                    if d > 1e-9 and abs(d - r) < dm and (not isinstance(e, Arco) or g.no_arco(g.angulo(c, p), e.a0, e.a1)):
                        melhor, dm = (g.polar(c, r, g.angulo(c, p)), "prox"), abs(d - r)
        return melhor

    @staticmethod
    def _interseccoes_entre(e1: Entidade, e2: Entidade) -> list:
        pts = []
        for a, b in e1.segmentos():
            for c, d in e2.segmentos():
                q = g.inter_segmentos(a, b, c, d)
                if q is not None:
                    pts.append(q)
            for c, r in e2.circulos():
                for t in g.inter_reta_circulo(a, b, c, r):
                    if -1e-9 <= t <= 1 + 1e-9:
                        q = g.soma(a, g.mul(g.sub(b, a), t))
                        if not isinstance(e2, Arco) or g.no_arco(g.angulo(e2.c, q), e2.a0, e2.a1):
                            pts.append(q)
        return pts

    # ------------------------------------------------------------ serialização
    def para_dict(self) -> dict:
        return {"camadas": [{"nome": c.nome, "cor": c.cor, "visivel": c.visivel, "travada": c.travada} for c in self.camadas.values()],
                "camada_ativa": self.camada_ativa, "proximo": self._proximo,
                "entidades": [para_dict_entidade(e) for e in self.entidades.values()]}

    @classmethod
    def de_dict(cls, d: dict) -> "Desenho":
        s = cls()
        s.camadas = {c["nome"]: Camada(**c) for c in d.get("camadas", [])} or {"0": Camada("0")}
        s.camadas.setdefault("0", Camada("0"))
        s.camada_ativa = d.get("camada_ativa", "0") if d.get("camada_ativa") in s.camadas else "0"
        for ed in d.get("entidades", []):
            e = de_dict_entidade(ed)
            s.entidades[e.id] = e
        s._proximo = max([d.get("proximo", 1)] + [i + 1 for i in s.entidades]) if s.entidades else d.get("proximo", 1)
        return s

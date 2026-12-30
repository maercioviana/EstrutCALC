"""Lançamento estrutural: eixos e pavimentos distintos. Cada pavimento vira um pv.Edificio, que o motor de cálculo já conhece.
Unidades: m e kN/m². Pilares de mesmo nome em pavimentos diferentes são o mesmo pilar (mesma posição em planta)."""
from dataclasses import asdict, dataclass, field
from itertools import combinations, count

from estrutcalc.cad import geom as g
from estrutcalc.core import pavimento as pv
from estrutcalc.core.edificio_calculo import ResultadoEdificio, calcular_edificio

TOL_POSICAO = 0.05                  # pilares a menos disso são o mesmo pilar
DIST_MINIMA_CLIQUES = 0.10          # m, entre os dois pontos de um eixo por parede
SENO_ORTOGONAL = 0.035              # parede a menos de 2° da vertical ou horizontal conta como ortogonal
SEM_PAREDE = "Não encontrei uma parede (duas faces paralelas, de 5 a 40 cm) neste ponto. Aproxime o zoom e clique dentro da parede."
COBERTURA_MINIMA_BORDA = 0.95       # fração da borda da laje que precisa ter viga embaixo


@dataclass
class Eixo:
    nome: str
    direcao: str                    # "x": reta vertical em x = pos; "y": reta horizontal em y = pos; "livre": reta por p1 e p2
    pos: float = 0.0
    p1: list | None = None
    p2: list | None = None


@dataclass
class Pavimento:
    nome: str
    pe_direito: float = 3.0
    g: float = 1.5                  # carga permanente adicional (kN/m²)
    q: float = 2.0                  # sobrecarga (kN/m²)
    pilares: list = field(default_factory=list)
    vigas: list = field(default_factory=list)
    lajes: list = field(default_factory=list)


@dataclass
class Aviso:
    grave: bool                     # True impede o cálculo
    pavimento: int                  # índice em Modelo.pavimentos
    elemento: str
    texto: str


# parâmetros gerais (os mesmos campos de pv.Edificio, com os mesmos padrões)
PARAMETROS = ("nome", "gamma_alvenaria", "sigma_adm_MPa", "usar_estacas", "carga_adm_estaca", "diam_estaca", "tipo_estaca", "fck_MPa", "classe")


def _parametros_padrao() -> dict:
    p = pv.Edificio()
    return {c: getattr(p, c) for c in PARAMETROS} | {"nome": "Estrutura 1"}


@dataclass
class Modelo:
    pavimentos: list = field(default_factory=lambda: [Pavimento("Pavimento 1")])
    eixos: list = field(default_factory=list)
    parametros: dict = field(default_factory=_parametros_padrao)

    @property
    def vazio(self) -> bool:
        return not self.eixos and len(self.pavimentos) == 1 and not (self.pavimentos[0].pilares or self.pavimentos[0].vigas or self.pavimentos[0].lajes)

    def nivel(self, i: int) -> float:
        """Cota do topo do pavimento i (m)."""
        return sum(p.pe_direito for p in self.pavimentos[:i + 1])

    def planta(self, i: int) -> pv.Edificio:
        """Visão do pavimento i como pv.Edificio. As listas são as mesmas do pavimento: editar a planta edita o modelo."""
        p = self.pavimentos[i]
        return pv.Edificio(pilares=p.pilares, vigas=p.vigas, lajes=p.lajes, n_pavimentos=len(self.pavimentos), pe_direito=p.pe_direito,
                           cobertura=False, g_adicional=p.g, q=p.q, **self.parametros)


def para_dict(m: Modelo) -> dict:
    return asdict(m)


def de_dict(d: dict) -> Modelo:
    pavs = []
    for p in d.get("pavimentos", []):
        p = dict(p)
        pil = [pv.PilarP(**x) for x in p.pop("pilares", [])]
        vig = [pv.VigaP(**x) for x in p.pop("vigas", [])]
        laj = [pv.LajeP(**x) for x in p.pop("lajes", [])]
        nomes = {x.nome for x in pil}
        if any(v.p1 not in nomes or v.p2 not in nomes for v in vig):
            raise ValueError("Há viga ligada a um pilar que não existe no pavimento.")
        pavs.append(Pavimento(pilares=pil, vigas=vig, lajes=laj, **p))
    m = Modelo(eixos=[Eixo(**e) for e in d.get("eixos", [])])
    if any(e.direcao not in ("x", "y") and not (e.direcao == "livre" and e.p1 and e.p2) for e in m.eixos):
        raise ValueError("Há um eixo sem direção válida.")
    if pavs:
        m.pavimentos = pavs
    m.parametros.update({k: v for k, v in d.get("parametros", {}).items() if k in PARAMETROS})
    return m


# ---------------------------------------------------------------- eixos
def definir_eixos(m: Modelo, vaos_x: list, vaos_y: list, origem=(0.0, 0.0), letras_em: str = "y") -> None:
    """Substitui os eixos a partir da origem e dos vãos. `letras_em`: direção nomeada A, B, C…; a outra recebe 1, 2, 3…"""
    if any(v <= 0 for v in list(vaos_x) + list(vaos_y)):
        raise ValueError("Os vãos entre eixos devem ser maiores que zero.")
    eixos = []
    for direcao, vaos, inicio in (("x", vaos_x, origem[0]), ("y", vaos_y, origem[1])):
        if not vaos:
            continue
        pos = inicio
        for i, v in enumerate([0.0, *vaos]):
            pos = round(pos + v, 6)
            nome = _letras(i) if direcao == letras_em else str(i + 1)
            eixos.append(Eixo(nome, direcao, pos))
    m.eixos = eixos


def _letras(i: int) -> str:
    return (_letras(i // 26 - 1) if i >= 26 else "") + chr(ord("A") + i % 26)


def reta(e: Eixo) -> tuple:
    """Dois pontos da reta do eixo."""
    if e.direcao == "livre":
        return tuple(e.p1), tuple(e.p2)
    return ((e.pos, 0.0), (e.pos, 1.0)) if e.direcao == "x" else ((0.0, e.pos), (1.0, e.pos))


def trecho(e: Eixo, x0: float, y0: float, x1: float, y1: float) -> tuple:
    """Pedaço do eixo dentro do retângulo (que precisa ser cruzado por ele)."""
    a, b = reta(e)
    d = g.sub(b, a)
    t0, t1 = float("-inf"), float("inf")
    for i, (menor, maior) in enumerate(((x0, x1), (y0, y1))):
        if abs(d[i]) > g.EPS:
            u, v = sorted(((menor - a[i]) / d[i], (maior - a[i]) / d[i]))
            t0, t1 = max(t0, u), min(t1, v)
    return g.soma(a, g.mul(d, t0)), g.soma(a, g.mul(d, t1))


def intersecoes(m: Modelo) -> list:
    return [r[0] for a, b in combinations(m.eixos, 2) if (r := g.inter_retas(*reta(a), *reta(b)))]


def eixo_das_paredes(primeira, ponto2, segunda, ortogonal: bool) -> Eixo:
    """Eixo (ainda sem nome) pelo centro das paredes clicadas (cad.base.Parede). `segunda` é None se não há parede em `ponto2`.
    Ortogonal: o segundo clique dá a direção e o eixo passa pelo centro da parede que tem essa direção."""
    a, b = primeira.centro, segunda.centro if segunda else ponto2
    if g.dist(a, b) < DIST_MINIMA_CLIQUES:
        raise ValueError("Os dois pontos estão muito próximos: clique mais longe.")
    if ortogonal:
        i = 0 if abs(b[1] - a[1]) > abs(b[0] - a[0]) else 1               # coordenada que fica constante no eixo
        p = next((p for p in (primeira, segunda) if p and any(abs(u[i]) <= SENO_ORTOGONAL for u in p.direcoes)), None)
        if p is None:
            raise ValueError(f"Nenhuma das paredes clicadas é {('vertical', 'horizontal')[i]}. Desligue o Ortogonal (F8) para um eixo em ângulo.")
        return Eixo("", "xy"[i], round(p.centro[i], 4))
    if segunda is None:
        raise ValueError(SEM_PAREDE)
    for i in (0, 1):
        if abs(a[i] - b[i]) <= 0.001:
            return Eixo("", "xy"[i], round((a[i] + b[i]) / 2, 4))
    return Eixo("", "livre", 0.0, [round(c, 4) for c in a], [round(c, 4) for c in b])


def adicionar_eixo(m: Modelo, e: Eixo, letras_em: str = "y") -> Eixo:
    """Inclui o eixo com o próximo nome livre da sua sequência; o inclinado segue a direção de que está mais perto."""
    a, b = reta(e)
    for outro in m.eixos:
        if all(g.dist(p, g.pe_da_perpendicular(p, *reta(outro))) < 0.01 for p in (a, b)):
            raise ValueError(f"O eixo {outro.nome} já passa por aí.")
    quase = "x" if abs(b[1] - a[1]) > abs(b[0] - a[0]) else "y"
    usados = {x.nome for x in m.eixos}
    e.nome = next(n for i in count() if (n := _letras(i) if quase == letras_em else str(i + 1)) not in usados)
    m.eixos.append(e)
    return e


def renomear_eixo(m: Modelo, i: int, nome: str) -> None:
    nome = nome.strip()
    if not nome or any(e.nome == nome for k, e in enumerate(m.eixos) if k != i):
        raise ValueError("O nome do eixo não pode ficar vazio nem repetir o de outro.")
    m.eixos[i].nome = nome


# ---------------------------------------------------------------- elementos
def adicionar_pilar(m: Modelo, i: int, x: float, y: float, bx: float, by: float, ang: float = 0.0) -> pv.PilarP:
    """Cria o pilar no pavimento i; se outro pavimento já tem pilar nesta posição, reaproveita nome e coordenadas."""
    planta = m.planta(i)
    for p in planta.pilares:
        if abs(p.x - x) < TOL_POSICAO and abs(p.y - y) < TOL_POSICAO:
            raise ValueError(f"Já existe o pilar {p.nome} nesta posição.")
    todos = [p for pav in m.pavimentos for p in pav.pilares]
    gemeo = next((p for p in todos if abs(p.x - x) < TOL_POSICAO and abs(p.y - y) < TOL_POSICAO), None)
    if gemeo:
        p = pv.PilarP(gemeo.nome, gemeo.x, gemeo.y, bx, by)
    else:
        p = pv.PilarP(pv._proximo_nome("P", todos), round(x, 4), round(y, 4), bx, by)
    pv.definir_giro(p, ang)
    planta.pilares.append(p)
    return p


def mover_pilar(m: Modelo, i: int, nome: str, x: float, y: float) -> None:
    """Move o pilar em todos os pavimentos (é o mesmo pilar); recusa se alguma viga deixar de ficar paralela a x ou y."""
    antigos = []
    for k, pav in enumerate(m.pavimentos):
        for p in pav.pilares:
            if p.nome != nome and abs(p.x - x) < TOL_POSICAO and abs(p.y - y) < TOL_POSICAO:
                raise ValueError(f"Já existe o pilar {p.nome} nesta posição.")
            if p.nome == nome:
                antigos.append((k, p, p.x, p.y))
    for _, p, _, _ in antigos:
        p.x, p.y = round(x, 4), round(y, 4)
    try:
        for k, _, _, _ in antigos:
            planta = m.planta(k)
            for v in planta.vigas:
                if nome in (v.p1, v.p2):
                    pv.eixo_viga(planta, v)
    except ValueError:
        for _, p, x0, y0 in antigos:
            p.x, p.y = x0, y0
        raise


def copiar_pavimento(m: Modelo, i: int) -> int:
    """Insere logo acima uma cópia do pavimento i; devolve o índice da cópia."""
    novo = de_dict({"pavimentos": [asdict(m.pavimentos[i])]}).pavimentos[0]
    nomes = {p.nome for p in m.pavimentos}
    n = len(m.pavimentos) + 1
    while f"Pavimento {n}" in nomes:
        n += 1
    novo.nome = f"Pavimento {n}"
    m.pavimentos.insert(i + 1, novo)
    return i + 1


def remover_pavimento(m: Modelo, i: int) -> None:
    if len(m.pavimentos) == 1:
        raise ValueError("A estrutura precisa de ao menos um pavimento.")
    m.pavimentos.pop(i)


# ---------------------------------------------------------------- verificação do modelo
def _fracao_coberta(a0: float, a1: float, trechos: list) -> float:
    coberto, fim = 0.0, a0
    for u0, u1 in sorted(trechos):
        u0, u1 = max(u0, fim), min(u1, a1)
        if u1 > u0:
            coberto, fim = coberto + u1 - u0, u1
    return coberto / (a1 - a0)


def bordas_sem_viga(m: Modelo, i: int) -> list:
    """[(laje, nome da borda, eixo "x"|"y", coordenada, início, fim)] das bordas de laje sem viga suficiente embaixo."""
    planta, pav = m.planta(i), m.pavimentos[i]
    lados, saida = [], []                                        # lados: (eixo, coordenada transversal, u0, u1, meia largura)
    for v in pav.vigas:
        a, b = pv.extremos_viga(planta, v)
        if pv.eixo_viga(planta, v) == "x":
            lados.append(("x", a.y, min(a.x, b.x), max(a.x, b.x), v.b / 2))
        else:
            lados.append(("y", a.x, min(a.y, b.y), max(a.y, b.y), v.b / 2))
    for laje in pav.lajes:
        for borda, eixo, coord, a0, a1 in (("inferior", "x", laje.y0, laje.x0, laje.x1), ("superior", "x", laje.y1, laje.x0, laje.x1),
                                           ("esquerda", "y", laje.x0, laje.y0, laje.y1), ("direita", "y", laje.x1, laje.y0, laje.y1)):
            trechos = [(u0, u1) for e, t, u0, u1, meia in lados if e == eixo and abs(t - coord) <= meia + 0.05]
            if _fracao_coberta(a0, a1, trechos) < COBERTURA_MINIMA_BORDA:
                saida.append((laje.nome, borda, eixo, coord, a0, a1))
    return saida


def mesmo_giro(p, q) -> bool:
    d = abs(p.ang - q.ang) % 180
    return min(d, 180 - d) <= 0.01


def verificar(m: Modelo) -> list:
    avisos = []
    for i, pav in enumerate(m.pavimentos):
        def aviso(grave, elemento, texto):
            avisos.append(Aviso(grave, i, elemento, f"{pav.nome}: {texto}"))

        planta = m.planta(i)
        try:
            pv.validar(planta)
        except ValueError as e:
            aviso(True, "", str(e))
            continue
        if i:
            abaixo = {p.nome: p for p in m.pavimentos[i - 1].pilares}
            for p in pav.pilares:
                if p.nome not in abaixo:
                    aviso(True, p.nome, f"o pilar {p.nome} não desce: não há pilar nesta posição no pavimento de baixo.")
                elif not mesmo_giro(p, abaixo[p.nome]):
                    aviso(False, p.nome, f"o pilar {p.nome} tem giro diferente do pavimento de baixo ({p.ang:g}° e {abaixo[p.nome].ang:g}°).")
        ligados = {n for v in pav.vigas for n in (v.p1, v.p2)}
        for p in pav.pilares:
            if p.nome not in ligados:
                aviso(False, p.nome, f"o pilar {p.nome} não recebe nenhuma viga.")
        for laje, borda, *_ in bordas_sem_viga(m, i):
            aviso(True, laje, f"a laje {laje} está sem viga na borda {borda} (a carga dessa parte não desceria).")
        for n, laje in enumerate(pav.lajes):
            for outra in pav.lajes[n + 1:]:
                if min(laje.x1, outra.x1) - max(laje.x0, outra.x0) > 0.05 and min(laje.y1, outra.y1) - max(laje.y0, outra.y0) > 0.05:
                    aviso(True, laje.nome, f"as lajes {laje.nome} e {outra.nome} se sobrepõem.")
    return avisos


def calcular(m: Modelo) -> ResultadoEdificio:
    graves = [a.texto for a in verificar(m) if a.grave]
    if graves:
        mais = f" (e mais {len(graves) - 1})" if len(graves) > 1 else ""
        raise ValueError(graves[0] + mais)
    plantas = [m.planta(i) for i in range(len(m.pavimentos))]
    return calcular_edificio(plantas[0], plantas)

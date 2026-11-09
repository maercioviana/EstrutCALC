"""Interpretador de comandos estilo AutoCAD sobre o motor de desenho. Independe da interface: a tela envia cliques e o texto digitado.

Uso: s = Sessao(desenho); r = s.iniciar("LINHA") ou s.digitar("L"); depois s.entrada((x, y)) para cliques e s.digitar("3,4") /
s.digitar("@5<30") / s.digitar("") (Enter) para a linha de comando. Cada resposta traz o próximo prompt e uma mensagem."""
import copy
import re
from dataclasses import dataclass

from estrutcalc.cad import geom as g
from estrutcalc.cad.modelo import Desenho, Polilinha


@dataclass
class Selecao:
    """Resultado de um clique em objeto ou de uma janela de seleção (enviado pela tela)."""
    ids: list
    remover: bool = False
    ponto: tuple | None = None        # onde foi o clique (usado por Aparar e Estender)


@dataclass
class Prompt:
    texto: str
    tipo: str                         # "ponto", "numero", "selecao", "objeto", "opcao", "texto"
    base: tuple | None = None         # ponto de referência (elástico, @relativo, distância direta)
    opcoes: tuple = ()                # letras aceitas além do tipo principal
    pv: object = None                 # callable(cursor) -> primitivas de pré-visualização


@dataclass
class Resposta:
    prompt: Prompt | None
    mensagem: str = ""

    @property
    def ativo(self) -> bool:
        return self.prompt is not None


ALIAS = {"L": "LINHA", "LINE": "LINHA", "PL": "POLILINHA", "PLINE": "POLILINHA", "REC": "RETANGULO", "RECT": "RETANGULO", "RECTANG": "RETANGULO",
         "C": "CIRCULO", "CIRCLE": "CIRCULO", "A": "ARCO", "ARC": "ARCO", "T": "TEXTO", "TEXT": "TEXTO", "DIM": "COTA", "COTAR": "COTA",
         "M": "MOVER", "MOVE": "MOVER", "CO": "COPIAR", "CP": "COPIAR", "COPY": "COPIAR", "RO": "ROTACIONAR", "ROTATE": "ROTACIONAR",
         "ESC": "ESCALA", "SC": "ESCALA", "SCALE": "ESCALA", "MI": "ESPELHAR", "MIRROR": "ESPELHAR", "O": "DESLOCAR", "OFFSET": "DESLOCAR",
         "TR": "APARAR", "TRIM": "APARAR", "EX": "ESTENDER", "EXTEND": "ESTENDER", "E": "APAGAR", "ERASE": "APAGAR", "DEL": "APAGAR",
         "AR": "MATRIZ", "ARRAY": "MATRIZ", "X": "EXPLODIR", "EXPLODE": "EXPLODIR", "J": "JUNTAR", "JOIN": "JUNTAR", "F": "CANTO", "FILLET": "CANTO",
         "U": "DESFAZER", "UNDO": "DESFAZER", "REDO": "REFAZER", "R": "REFAZER"}


def _num(txt: str) -> float:
    return float(txt.strip().replace(",", "."))


class Sessao:
    def __init__(self, desenho: Desenho):
        self.d = desenho
        self.sel: set = set()
        self.ultimo_ponto: tuple | None = None
        self.prompt: Prompt | None = None
        self.log: list = []
        self._gen = None
        self._msg = ""
        self.nome_comando = ""

    # ------------------------------------------------------------ controle
    @property
    def ativo(self) -> bool:
        return self._gen is not None

    def iniciar(self, nome: str) -> Resposta:
        nome = ALIAS.get(nome.strip().upper(), nome.strip().upper())
        if self.ativo:
            self.cancelar(silencioso=True)
        if nome == "DESFAZER":
            return self._fim("Desfeito." if self._desfazer() else "Nada para desfazer.")
        if nome == "REFAZER":
            return self._fim("Refeito." if self._refazer() else "Nada para refazer.")
        fn = getattr(self, f"_cmd_{nome.lower()}", None)
        if fn is None:
            return Resposta(None, f"Comando desconhecido: {nome}.")
        self.nome_comando = nome
        self._gen = fn()
        self._msg = ""
        self.log.append(f"Comando: {nome}")
        return self._avancar(None, primeira=True)

    def cancelar(self, silencioso=False) -> Resposta:
        if self._gen is not None:
            self._gen.close()
        self._gen, self.prompt = None, None
        if not silencioso:
            self.log.append("*Cancelado*")
        return Resposta(None, "" if silencioso else "*Cancelado*")

    def _fim(self, msg="") -> Resposta:
        self._gen, self.prompt = None, None
        self.sel.clear()
        if msg:
            self.log.append(msg)
        return Resposta(None, msg)

    def _avancar(self, valor, primeira=False) -> Resposta:
        try:
            self._msg = ""
            p = next(self._gen) if primeira else self._gen.send(valor)
        except StopIteration as fim:
            return self._fim(self._msg or (fim.value if isinstance(fim.value, str) else ""))
        self.prompt = p
        msg = self._msg
        if msg:
            self.log.append(msg)
        return Resposta(p, msg)

    def entrada(self, valor) -> Resposta:
        """Envia um valor ao comando ativo: ponto (x, y), número, texto de opção, '' (Enter) ou Selecao."""
        if not self.ativo:
            if isinstance(valor, Selecao):                       # seleção prévia (substantivo-verbo)
                self.sel = (self.sel - set(valor.ids)) if valor.remover else (self.sel | set(valor.ids))
                return Resposta(None, f"{len(self.sel)} objeto(s) selecionado(s).")
            return Resposta(None, "")
        if isinstance(valor, tuple):
            self.ultimo_ponto = valor
        elif isinstance(valor, Selecao) and valor.ponto is not None:
            self.ultimo_ponto = valor.ponto
        return self._avancar(valor)

    def digitar(self, texto: str, direcao: float | None = None) -> Resposta:
        """Interpreta o que foi digitado na linha de comando conforme o prompt atual."""
        t = texto.strip()
        if not self.ativo:
            return self.iniciar(t) if t else Resposta(None, "")
        p = self.prompt
        if t == "":
            return self.entrada("")
        if p.tipo in ("ponto", "pontonum"):
            if t.upper() in p.opcoes:
                return self.entrada(t.upper())
            if p.tipo == "pontonum" and not t.startswith("@") and "<" not in t:
                try:
                    return self.entrada(_num(t))                  # só um número: vale como valor (raio, ângulo), com vírgula decimal
                except ValueError:
                    pass
            try:
                return self.entrada(self._ponto_digitado(t, p, direcao))
            except ValueError as e:
                return Resposta(p, str(e))
        if p.tipo == "numero":
            if t.upper() in p.opcoes:
                return self.entrada(t.upper())
            try:
                return self.entrada(_num(t))
            except ValueError:
                return Resposta(p, f'"{t}" não é um número válido.')
        if p.tipo in ("selecao", "objeto"):
            if t.upper() in ("T", "TODOS", "ALL"):
                return self.entrada(Selecao(self._todos_ids()))
            if t.upper() in p.opcoes:
                return self.entrada(t.upper())
            return Resposta(p, "Clique nos objetos, use T (todos) ou Enter para concluir.")
        if p.tipo == "opcao":
            if t.upper() in p.opcoes:
                return self.entrada(t.upper())
            return Resposta(p, f"Opção inválida. Use: {', '.join(p.opcoes)}.")
        return self.entrada(t)                                   # "texto"

    def _ponto_digitado(self, t: str, p: Prompt, direcao) -> tuple:
        rel = t.startswith("@")
        corpo = t[1:] if rel else t
        origem = p.base if p.base is not None else (self.ultimo_ponto or (0.0, 0.0))
        m = re.fullmatch(r"\s*([-+]?[\d.,]+)\s*<\s*([-+]?[\d.,]+)\s*", corpo)
        if m:
            d, a = _num(m.group(1)), _num(m.group(2))
            return g.polar(origem, d, a) if (rel or p.base is not None or self.ultimo_ponto) else g.polar((0.0, 0.0), d, a)
        partes = [x for x in re.split(r"[;\s]+|,(?=\s*[-+]?\d)", corpo) if x]
        if len(partes) == 2:
            try:
                x, y = _num(partes[0]), _num(partes[1])
            except ValueError:
                raise ValueError(f'"{t}" não é um ponto válido (use x,y ou @dx,dy ou @d<ângulo).') from None
            return (origem[0] + x, origem[1] + y) if rel else (x, y)
        if len(partes) == 1:
            try:
                d = _num(partes[0])
            except ValueError:
                raise ValueError(f'"{t}" não é um ponto válido (use x,y ou @dx,dy ou @d<ângulo).') from None
            if p.base is None or direcao is None:
                raise ValueError("Para digitar só a distância é preciso ter um ponto anterior e a direção do cursor.")
            return g.polar(p.base, d, direcao)
        raise ValueError(f'"{t}" não é um ponto válido (use x,y ou @dx,dy ou @d<ângulo).')

    def preview(self, cursor) -> list:
        """Primitivas para o elástico do comando ativo: ('linha', a, b), ('polilinha', pts), ('circulo', c, r), ('retangulo', a, b), ('entidade', ent)."""
        if self.prompt is None or self.prompt.pv is None:
            return []
        try:
            return self.prompt.pv(cursor)
        except Exception:                                        # noqa: BLE001 - pré-visualização nunca derruba a edição
            return []

    # ------------------------------------------------------------ ganchos (sobrescritos pela sessão do edifício)
    def _todos_ids(self) -> list:
        return [e.id for e in self.d.visiveis() if self.d.editavel(e)]

    def _existe(self, i) -> bool:
        return i in self.d.entidades

    def _desfazer(self) -> bool:
        return self.d.desfazer()

    def _refazer(self) -> bool:
        return self.d.refazer()

    # ------------------------------------------------------------ auxiliares dos comandos
    def _tenta(self, f, *args):
        try:
            return f(*args)
        except ValueError as e:
            self._msg = str(e)
            return None

    def _selecionar(self, texto="Selecione os objetos"):
        if self.sel:                                              # objetos já selecionados antes do comando
            return sorted(self.sel)
        ids: set = set()
        while True:
            v = yield Prompt(f"{texto} ({len(ids)} selecionado(s); T = todos; Enter conclui):" if ids else f"{texto} (clique, janela, T = todos):", "selecao")
            if v == "" or v is None:
                break
            if isinstance(v, Selecao):
                ids = (ids - set(v.ids)) if v.remover else (ids | set(v.ids))
        return sorted(i for i in ids if self._existe(i))

    def _ponto(self, texto, base=None, pv=None, opcoes=()):
        return (yield Prompt(texto, "ponto", base, opcoes, pv))

    def _mover_preview(self, ids, base):
        def pv(c):
            dx, dy = c[0] - base[0], c[1] - base[1]
            out = []
            for i in ids:
                e = copy.deepcopy(self.d.entidades[i])
                e.transformar(lambda p: (p[0] + dx, p[1] + dy))
                out.append(("entidade", e))
            out.append(("linha", base, c))
            return out
        return pv

    # ------------------------------------------------------------ desenho
    def _cmd_linha(self):
        ponto = yield from self._ponto("LINHA Primeiro ponto:")
        if not isinstance(ponto, tuple):
            return
        primeiro, atual, n = ponto, ponto, 0
        while True:
            p = yield Prompt("LINHA Próximo ponto [F = fechar, D = desfazer] ou Enter:" if n else "LINHA Próximo ponto:", "ponto", atual,
                             ("F", "D") if n else (), lambda c, a=atual: [("linha", a, c)])
            if p == "" or p is None:
                return f"{n} linha(s) criada(s)." if n else ""
            if p == "F" and n >= 2:
                self._tenta(self.d.linha, atual, primeiro)
                return f"{n + 1} linha(s) criada(s) (fechada)."
            if p == "D" and n:
                self.d.desfazer()
                n -= 1
                atual = self.d.entidades[max(self.d.entidades)].p2 if n else primeiro
                continue
            if isinstance(p, tuple):
                if self._tenta(self.d.linha, atual, p) is not None:
                    atual, n = p, n + 1

    def _cmd_polilinha(self):
        ponto = yield from self._ponto("POLILINHA Ponto inicial:")
        if not isinstance(ponto, tuple):
            return
        pts = [ponto]
        while True:
            p = yield Prompt("POLILINHA Próximo ponto [F = fechar, D = desfazer ponto] ou Enter:", "ponto", pts[-1], ("F", "D"),
                             lambda c, pp=tuple(pts): [("polilinha", list(pp) + [c])])
            if p == "" or p is None:
                break
            if p == "F":
                if len(pts) >= 3:
                    self._tenta(self.d.polilinha, pts, True)
                    return "Polilinha fechada criada."
                self._msg = "Feche com ao menos três pontos."
                continue
            if p == "D" and len(pts) > 1:
                pts.pop()
                continue
            if isinstance(p, tuple):
                pts.append(p)
        if len(pts) >= 2:
            self._tenta(self.d.polilinha, pts, False)
            return "Polilinha criada."

    def _cmd_retangulo(self):
        p1 = yield from self._ponto("RETÂNGULO Primeiro canto:")
        if not isinstance(p1, tuple):
            return
        p2 = yield from self._ponto("RETÂNGULO Canto oposto:", p1, lambda c, a=p1: [("retangulo", a, c)])
        if isinstance(p2, tuple):
            self._tenta(self.d.retangulo, p1, p2)

    def _cmd_circulo(self):
        c = yield from self._ponto("CÍRCULO Centro:")
        if not isinstance(c, tuple):
            return
        r = yield Prompt("CÍRCULO Raio (clique ou digite):", "pontonum", c, (), lambda p, cc=c: [("circulo", cc, g.dist(cc, p))])
        if isinstance(r, tuple):
            self._tenta(self.d.circulo, c, g.dist(c, r))
        elif isinstance(r, (int, float)):
            self._tenta(self.d.circulo, c, float(r))

    def _cmd_arco(self):
        p1 = yield from self._ponto("ARCO Ponto inicial:")
        if not isinstance(p1, tuple):
            return
        p2 = yield from self._ponto("ARCO Segundo ponto (sobre o arco):", p1, lambda c, a=p1: [("linha", a, c)])
        if not isinstance(p2, tuple):
            return
        p3 = yield from self._ponto("ARCO Ponto final:", p2, lambda c, a=p1, b=p2: self._pv_arco(a, b, c))
        if isinstance(p3, tuple):
            self._tenta(self.d.arco_3_pontos, p1, p2, p3)

    def _pv_arco(self, a, b, c):
        tmp = Desenho()
        tmp.arco_3_pontos(a, b, c)
        return [("entidade", next(iter(tmp.entidades.values())))]

    def _cmd_texto(self):
        p = yield from self._ponto("TEXTO Ponto de inserção:")
        if not isinstance(p, tuple):
            return
        h = yield Prompt("TEXTO Altura (Enter = 0,2):", "numero")
        altura = 0.2 if h in ("", None) else h
        txt = yield Prompt("TEXTO Digite o texto:", "texto")
        if txt:
            self._tenta(self.d.texto, p, str(txt), altura)

    def _cmd_cota(self):
        p1 = yield from self._ponto("COTA Primeiro ponto:")
        if not isinstance(p1, tuple):
            return
        p2 = yield from self._ponto("COTA Segundo ponto:", p1, lambda c, a=p1: [("linha", a, c)])
        if not isinstance(p2, tuple):
            return
        pos = yield from self._ponto("COTA Posição da linha de cota:", p2, lambda c, a=p1, b=p2: [("linha", a, c), ("linha", b, c)])
        if isinstance(pos, tuple):
            desloc = g.lado_do_ponto(pos, p1, p2) * g.dist(pos, g.pe_da_perpendicular(pos, p1, p2))
            self._tenta(self.d.cota, p1, p2, desloc if abs(desloc) > 1e-6 else 0.5)

    # ------------------------------------------------------------ modificação
    def _cmd_apagar(self):
        ids = yield from self._selecionar()
        if ids:
            n = self._tenta(self.d.apagar, ids)
            return f"{n} objeto(s) apagado(s)." if n else ""

    def _cmd_mover(self):
        ids = yield from self._selecionar()
        if not ids:
            return
        base = yield from self._ponto("MOVER Ponto base:")
        if not isinstance(base, tuple):
            return
        dest = yield from self._ponto("MOVER Segundo ponto (ou deslocamento @dx,dy):", base, self._mover_preview(ids, base))
        if isinstance(dest, tuple):
            self._tenta(self.d.mover, ids, dest[0] - base[0], dest[1] - base[1])

    def _cmd_copiar(self):
        ids = yield from self._selecionar()
        if not ids:
            return
        base = yield from self._ponto("COPIAR Ponto base:")
        if not isinstance(base, tuple):
            return
        n = 0
        while True:
            dest = yield from self._ponto("COPIAR Segundo ponto (Enter conclui):", base, self._mover_preview(ids, base))
            if not isinstance(dest, tuple):
                break
            if self._tenta(self.d.copiar, ids, dest[0] - base[0], dest[1] - base[1]) is not None:
                n += 1
        return f"{n} cópia(s) criada(s)." if n else ""

    def _cmd_rotacionar(self):
        ids = yield from self._selecionar()
        if not ids:
            return
        c = yield from self._ponto("ROTACIONAR Ponto base:")
        if not isinstance(c, tuple):
            return
        a = yield Prompt("ROTACIONAR Ângulo em graus (digite ou clique) [C = copiar]:", "pontonum", c, ("C",), self._pv_rotacao(ids, c))
        copiar = False
        if a == "C":
            copiar = True
            a = yield Prompt("ROTACIONAR (cópia) Ângulo em graus:", "pontonum", c, (), self._pv_rotacao(ids, c))
        if isinstance(a, tuple):
            self._tenta(self.d.rotacionar, ids, c, g.angulo(c, a), copiar)
        elif isinstance(a, (int, float)):
            self._tenta(self.d.rotacionar, ids, c, float(a), copiar)

    def _pv_rotacao(self, ids, c):
        def pv(p):
            ang = g.angulo(c, p)
            out = []
            for i in ids:
                e = copy.deepcopy(self.d.entidades[i])
                e.transformar(lambda q: g.girar(q, c, ang))
                out.append(("entidade", e))
            return out + [("linha", c, p)]
        return pv

    def _cmd_escala(self):
        ids = yield from self._selecionar()
        if not ids:
            return
        c = yield from self._ponto("ESCALA Ponto base:")
        if not isinstance(c, tuple):
            return
        f = yield Prompt("ESCALA Fator de escala (número maior que zero):", "numero")
        if isinstance(f, (int, float)):
            self._tenta(self.d.escalar, ids, c, float(f))

    def _cmd_espelhar(self):
        ids = yield from self._selecionar()
        if not ids:
            return
        a = yield from self._ponto("ESPELHAR Primeiro ponto do eixo de simetria:")
        if not isinstance(a, tuple):
            return
        b = yield from self._ponto("ESPELHAR Segundo ponto do eixo:", a, lambda c, p=a: [("linha", p, c)])
        if not isinstance(b, tuple):
            return
        r = yield Prompt("ESPELHAR Apagar os objetos originais? [S/N] (Enter = N):", "opcao", None, ("S", "N"))
        self._tenta(self.d.espelhar, ids, a, b, r != "S")

    def _cmd_deslocar(self):
        dist = yield Prompt("DESLOCAR Distância:", "numero")
        if not isinstance(dist, (int, float)):
            return
        n = 0
        while True:
            v = yield Prompt("DESLOCAR Clique no objeto (Enter conclui):", "objeto")
            if v == "" or v is None:
                break
            if not (isinstance(v, Selecao) and v.ids):
                continue
            alvo = v.ids[0]
            lado = yield Prompt("DESLOCAR Clique no lado do deslocamento:", "ponto")
            if isinstance(lado, tuple) and self._tenta(self.d.deslocar, alvo, float(dist), lado) is not None:
                n += 1
        return f"{n} objeto(s) deslocado(s)." if n else ""

    def _cmd_aparar(self):
        lim = yield from self._selecionar("APARAR Selecione as arestas de corte (Enter = todos os objetos)")
        limites = lim or [e.id for e in self.d.visiveis()]
        n = 0
        while True:
            v = yield Prompt("APARAR Clique no trecho a aparar (Enter conclui):", "objeto")
            if v == "" or v is None:
                break
            if isinstance(v, Selecao) and v.ids:
                alvo = v.ids[0]
                ponto = self.ultimo_ponto or (0.0, 0.0)
                if self._tenta(self.d.aparar, alvo, ponto, limites) is not None:
                    n += 1
        return f"{n} trecho(s) aparado(s)." if n else ""

    def _cmd_estender(self):
        lim = yield from self._selecionar("ESTENDER Selecione as arestas de limite (Enter = todos os objetos)")
        limites = lim or [e.id for e in self.d.visiveis()]
        n = 0
        while True:
            v = yield Prompt("ESTENDER Clique na linha, perto da ponta a estender (Enter conclui):", "objeto")
            if v == "" or v is None:
                break
            if isinstance(v, Selecao) and v.ids:
                ponto = self.ultimo_ponto or (0.0, 0.0)
                if self._tenta(self.d.estender, v.ids[0], ponto, limites) is not None:
                    n += 1
        return f"{n} linha(s) estendida(s)." if n else ""

    def _cmd_matriz(self):
        ids = yield from self._selecionar()
        if not ids:
            return
        tipo = yield Prompt("MATRIZ Tipo [R = retangular, P = polar]:", "opcao", None, ("R", "P"))
        if tipo == "R":
            nl = yield Prompt("MATRIZ Número de linhas:", "numero")
            nc = yield Prompt("MATRIZ Número de colunas:", "numero")
            dl = yield Prompt("MATRIZ Distância entre linhas:", "numero")
            dc = yield Prompt("MATRIZ Distância entre colunas:", "numero")
            if all(isinstance(x, (int, float)) for x in (nl, nc, dl, dc)):
                n = self._tenta(self.d.matriz_retangular, ids, int(nl), int(nc), float(dl), float(dc))
                return f"{len(n)} cópia(s) criada(s)." if n else ""
        elif tipo == "P":
            c = yield from self._ponto("MATRIZ Centro da matriz:")
            n = yield Prompt("MATRIZ Número de itens (com o original):", "numero")
            a = yield Prompt("MATRIZ Ângulo total (Enter = 360):", "numero")
            if isinstance(c, tuple) and isinstance(n, (int, float)):
                novos = self._tenta(self.d.matriz_polar, ids, c, int(n), 360.0 if a in ("", None) else float(a))
                return f"{len(novos)} cópia(s) criada(s)." if novos else ""

    def _cmd_explodir(self):
        ids = yield from self._selecionar()
        n = 0
        for i in ids:
            if isinstance(self.d.entidades.get(i), Polilinha) and self._tenta(self.d.explodir, i) is not None:
                n += 1
        return f"{n} polilinha(s) explodida(s)." if n else "Nenhuma polilinha selecionada."

    def _cmd_juntar(self):
        ids = yield from self._selecionar()
        if len(ids) >= 2 and self._tenta(self.d.juntar, ids) is not None:
            return "Objetos unidos em uma polilinha."

    def _cmd_canto(self):
        a = yield Prompt("CANTO Primeira linha:", "objeto")
        if not (isinstance(a, Selecao) and a.ids):
            return
        b = yield Prompt("CANTO Segunda linha:", "objeto")
        if isinstance(b, Selecao) and b.ids and self._tenta(self.d.canto, a.ids[0], b.ids[0]) is not None:
            return "Canto criado (raio 0)."

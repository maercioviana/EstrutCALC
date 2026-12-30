"""Comandos CAD (MOVER, COPIAR, ROTACIONAR, ESPELHAR, MATRIZ, ESTICAR, APAGAR, PILAR, VIGA, LAJE...) sobre o pavimento do edifício."""
import copy

from estrutcalc.cad import geom as g
from estrutcalc.cad.comandos import Prompt, Resposta, Selecao, Sessao
from estrutcalc.cad.modelo import Desenho
from estrutcalc.core import pavimento as pv
from estrutcalc.core import pavimento_cad as pc

PERMITIDOS = {"MOVER", "COPIAR", "ROTACIONAR", "ESPELHAR", "MATRIZ", "ESTICAR", "APAGAR", "PILAR", "VIGA", "LAJE"}


class SessaoEdificio(Sessao):
    """Mesma linha de comando e mesmos prompts do desenho 2D, aplicados a pilares, vigas e lajes (ids = nomes dos elementos)."""

    def __init__(self, ed: pv.Edificio):
        super().__init__(Desenho())
        self.ed = ed
        self._passado: list = []
        self._futuro: list = []
        self.ao_modificar = None                                   # callback chamado após cada alteração do pavimento
        self.padrao = dict(bx=0.25, by=0.40, b=0.20, h=0.50, hl=0.12)

    ALIAS_EXTRA = {"S": "ESTICAR", "STRETCH": "ESTICAR", "P": "PILAR", "V": "VIGA"}

    def iniciar(self, nome: str) -> Resposta:
        n = nome.strip().upper()
        n = self.ALIAS_EXTRA.get(n, n)
        from estrutcalc.cad.comandos import ALIAS
        n = ALIAS.get(n, n)
        if n not in PERMITIDOS | {"DESFAZER", "REFAZER"}:
            return Resposta(None, f"Comando não disponível no pavimento: {n}. Use MOVER, COPIAR, ROTACIONAR, ESPELHAR, MATRIZ, ESTICAR, APAGAR, PILAR, VIGA ou LAJE.")
        return super().iniciar(n)

    # ------------------------------------------------------------ histórico e ganchos
    def _snap(self):
        return copy.deepcopy((self.ed.pilares, self.ed.vigas, self.ed.lajes))

    def _restaurar(self, snap):
        self.ed.pilares[:], self.ed.vigas[:], self.ed.lajes[:] = copy.deepcopy(snap)

    def _desfazer(self) -> bool:
        if not self._passado:
            return False
        self._futuro.append(self._snap())
        self._restaurar(self._passado.pop())
        self._avisar()
        return True

    def _refazer(self) -> bool:
        if not self._futuro:
            return False
        self._passado.append(self._snap())
        self._restaurar(self._futuro.pop())
        self._avisar()
        return True

    def _avisar(self):
        if self.ao_modificar:
            self.ao_modificar()

    def registrar_edicao_externa(self, snap_antes) -> None:
        """Para ferramentas fora da linha de comando (cliques da barra de ferramentas) entrarem no desfazer."""
        self._passado.append(snap_antes)
        self._futuro.clear()

    def _op(self, f, *args):
        antes = self._snap()
        try:
            r = f(self.ed, *args)
        except ValueError as e:
            self._msg = str(e)
            return None
        self._passado.append(antes)
        self._futuro.clear()
        self._avisar()
        return r if r is not None else True

    def _todos_ids(self) -> list:
        return [e.nome for e in self.ed.pilares + self.ed.vigas + self.ed.lajes]

    def _existe(self, i) -> bool:
        return i in set(self._todos_ids())

    # ------------------------------------------------------------ pré-visualização
    def _prims(self, nomes, f):
        sel_p, sel_v, sel_l = pc.classificar(self.ed, nomes)
        ps = pc._pilares_com_vigas(self.ed, sel_p, sel_v)
        out = []
        for p in self.ed.pilares:
            if p.nome in ps:
                cantos = pv.cantos_retangulo(*f((p.x, p.y)), p.bx, p.by, p.ang)
                out += [("linha", a, b) for a, b in zip(cantos, cantos[1:] + cantos[:1])]
        for v in self.ed.vigas:
            if v.nome in sel_v:
                a, b = pv.extremos_viga(self.ed, v)
                out.append(("linha", f((a.x, a.y)), f((b.x, b.y))))
        for l_ in self.ed.lajes:
            if l_.nome in sel_l:
                a, b = f((l_.x0, l_.y0)), f((l_.x1, l_.y1))
                out.append(("retangulo", a, b))
        return out

    def _mover_preview(self, ids, base):
        def pv_(c):
            dx, dy = c[0] - base[0], c[1] - base[1]
            return self._prims(ids, lambda p: (p[0] + dx, p[1] + dy)) + [("linha", base, c)]
        return pv_

    # ------------------------------------------------------------ comandos de edição
    def _cmd_apagar(self):
        ids = yield from self._selecionar()
        if ids:
            n = self._op(pc.apagar, ids)
            return f"{n} elemento(s) apagado(s)." if n else ""

    def _cmd_mover(self):
        ids = yield from self._selecionar()
        if not ids:
            return
        base = yield from self._ponto("MOVER Ponto base:")
        if not isinstance(base, tuple):
            return
        dest = yield from self._ponto("MOVER Segundo ponto (ou @dx,dy):", base, self._mover_preview(ids, base))
        if isinstance(dest, tuple):
            r = self._op(pc.mover, ids, dest[0] - base[0], dest[1] - base[1])
            return "Elementos movidos." if r else ""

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
            r = self._op(pc.copiar, ids, dest[0] - base[0], dest[1] - base[1])
            if r is not None:
                n += 1
        return f"{n} cópia(s) feita(s)." if n else ""

    def _cmd_esticar(self):
        ids = yield from self._selecionar("ESTICAR Selecione os pilares com janela da direita para a esquerda")
        if not ids:
            return
        base = yield from self._ponto("ESTICAR Ponto base:")
        if not isinstance(base, tuple):
            return
        dest = yield from self._ponto("ESTICAR Segundo ponto (ou @dx,dy):", base, self._mover_preview([i for i in ids if i in {p.nome for p in self.ed.pilares}], base))
        if isinstance(dest, tuple):
            r = self._op(lambda ed, *_a: pc.esticar(ed, [i for i in ids if i in {p.nome for p in ed.pilares}], dest[0] - base[0], dest[1] - base[1]))
            return "Pilares esticados (vigas e lajes acompanham)." if r else ""

    def _cmd_rotacionar(self):
        ids = yield from self._selecionar()
        if not ids:
            return
        c = yield from self._ponto("ROTACIONAR Ponto base:")
        if not isinstance(c, tuple):
            return
        a = yield Prompt("ROTACIONAR Ângulo (múltiplo de 90°; digite ou clique) [C = copiar]:", "pontonum", c, ("C",),
                         lambda p, cc=c: self._prims(ids, lambda q: pc._girar90(q, cc, int(pc.angulo_multiplo_de_90(g.angulo(cc, p)) // 90))))
        copiar = False
        if a == "C":
            copiar = True
            a = yield Prompt("ROTACIONAR (cópia) Ângulo (múltiplo de 90°):", "pontonum", c, ())
        ang = pc.angulo_multiplo_de_90(g.angulo(c, a)) if isinstance(a, tuple) else (float(a) if isinstance(a, (int, float)) else None)
        if ang is not None:
            r = self._op(lambda ed: pc.rotacionar(ed, ids, c, ang, copiar))
            return "Elementos girados." if r else ""

    def _cmd_espelhar(self):
        ids = yield from self._selecionar()
        if not ids:
            return
        a = yield from self._ponto("ESPELHAR Primeiro ponto do eixo (vertical ou horizontal):")
        if not isinstance(a, tuple):
            return
        b = yield from self._ponto("ESPELHAR Segundo ponto do eixo:", a, lambda c, p=a: [("linha", p, c)])
        if not isinstance(b, tuple):
            return
        r = yield Prompt("ESPELHAR Apagar os originais? [S/N] (Enter = N):", "opcao", None, ("S", "N"))
        if abs(a[0] - b[0]) <= pc.TOL:
            eixo, valor = "x", a[0]
        elif abs(a[1] - b[1]) <= pc.TOL:
            eixo, valor = "y", a[1]
        else:
            self._msg = "No pavimento o eixo de simetria deve ser vertical ou horizontal."
            return
        res = self._op(lambda ed: pc.espelhar(ed, ids, eixo, valor, r != "S"))
        return "Elementos espelhados." if res else ""

    def _cmd_matriz(self):
        ids = yield from self._selecionar()
        if not ids:
            return
        nl = yield Prompt("MATRIZ Número de linhas (direção y):", "numero")
        nc = yield Prompt("MATRIZ Número de colunas (direção x):", "numero")
        dl = yield Prompt("MATRIZ Distância entre linhas:", "numero")
        dc = yield Prompt("MATRIZ Distância entre colunas:", "numero")
        if all(isinstance(x, (int, float)) for x in (nl, nc, dl, dc)):
            r = self._op(lambda ed: pc.matriz(ed, ids, int(nl), int(nc), float(dl), float(dc)))
            return f"{len(r)} elemento(s) criado(s)." if isinstance(r, list) else ""

    # ------------------------------------------------------------ desenho de elementos
    def _cmd_pilar(self):
        n = 0
        while True:
            p = yield from self._ponto("PILAR Posição do centro (Enter conclui):")
            if not isinstance(p, tuple):
                break
            r = self._op(lambda ed: pv.adicionar_pilar(ed, p[0], p[1], self.padrao["bx"], self.padrao["by"]))
            n += 1 if r else 0
        return f"{n} pilar(es) criado(s)." if n else ""

    def _cmd_viga(self):
        n = 0
        while True:
            a = yield Prompt("VIGA Primeiro pilar (clique; Enter conclui):", "objeto")
            if a == "" or a is None:
                break
            b = yield Prompt("VIGA Segundo pilar:", "objeto")
            if isinstance(a, Selecao) and isinstance(b, Selecao) and a.ids and b.ids:
                r = self._op(lambda ed: pv.adicionar_viga(ed, a.ids[0], b.ids[0], self.padrao["b"], self.padrao["h"]))
                n += 1 if r else 0
        return f"{n} viga(s) criada(s)." if n else ""

    def _cmd_laje(self):
        n = 0
        while True:
            p1 = yield from self._ponto("LAJE Primeiro canto (Enter conclui):")
            if not isinstance(p1, tuple):
                break
            p2 = yield from self._ponto("LAJE Canto oposto:", p1, lambda c, a=p1: [("retangulo", a, c)])
            if isinstance(p2, tuple):
                r = self._op(lambda ed: pv.adicionar_laje(ed, p1[0], p1[1], p2[0], p2[1], self.padrao["hl"]))
                n += 1 if r else 0
        return f"{n} laje(s) criada(s)." if n else ""

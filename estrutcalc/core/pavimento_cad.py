"""Operações de edição estilo CAD sobre o pavimento do edifício (mover, copiar, girar 90°, espelhar, matriz, esticar, apagar, janela).
Todas são atômicas: se o resultado for inválido (por exemplo, viga que deixa de ser paralela a x ou y), o pavimento volta ao estado anterior."""
import copy
import math

from estrutcalc.core import pavimento as pv
from estrutcalc.core.pavimento import Edificio, LajeP, PilarP, VigaP

TOL = 0.02


def _atomica(f, validar_modelo: bool = True):
    def interna(ed: Edificio, *args, **kw):
        antes = copy.deepcopy((ed.pilares, ed.vigas, ed.lajes))
        try:
            r = f(ed, *args, **kw)
            if validar_modelo:
                pv.validar(ed)
            return r
        except ValueError:
            ed.pilares[:], ed.vigas[:], ed.lajes[:] = antes
            raise
    interna.__name__ = f.__name__
    interna.__doc__ = f.__doc__
    return interna


def classificar(ed: Edificio, nomes) -> tuple[set, set, set]:
    """(pilares, vigas, lajes) dos nomes dados; nomes inexistentes levantam ValueError."""
    p = {x.nome for x in ed.pilares}
    v = {x.nome for x in ed.vigas}
    l_ = {x.nome for x in ed.lajes}
    sel_p, sel_v, sel_l = set(), set(), set()
    for n in nomes:
        if n in p:
            sel_p.add(n)
        elif n in v:
            sel_v.add(n)
        elif n in l_:
            sel_l.add(n)
        else:
            raise ValueError(f"'{n}' não existe no pavimento.")
    return sel_p, sel_v, sel_l


def _pilares_com_vigas(ed: Edificio, sel_p: set, sel_v: set) -> set:
    saida = set(sel_p)
    for v in ed.vigas:
        if v.nome in sel_v:
            saida.update((v.p1, v.p2))
    return saida


def _prox(prefixo: str, ed: Edificio, extras: set) -> str:
    n = 1
    usados = {e.nome for e in ed.pilares + ed.vigas + ed.lajes} | extras
    while f"{prefixo}{n}" in usados:
        n += 1
    return f"{prefixo}{n}"


@_atomica
def mover(ed: Edificio, nomes, dx: float, dy: float) -> list:
    """Move pilares e lajes; mover uma viga move seus dois pilares (as vigas ligadas a eles acompanham)."""
    sel_p, sel_v, sel_l = classificar(ed, nomes)
    ps = _pilares_com_vigas(ed, sel_p, sel_v)
    if not ps and not sel_l:
        raise ValueError("Selecione ao menos um pilar, viga ou laje.")
    for p in ed.pilares:
        if p.nome in ps:
            p.x, p.y = round(p.x + dx, 4), round(p.y + dy, 4)
    for l_ in ed.lajes:
        if l_.nome in sel_l:
            l_.x0, l_.x1, l_.y0, l_.y1 = (round(l_.x0 + dx, 4), round(l_.x1 + dx, 4), round(l_.y0 + dy, 4), round(l_.y1 + dy, 4))
    _checar_sobreposicao(ed)
    return sorted(ps | sel_l)


def _checar_sobreposicao(ed: Edificio) -> None:
    for i, a in enumerate(ed.pilares):
        for b in ed.pilares[i + 1:]:
            if abs(a.x - b.x) < 0.05 and abs(a.y - b.y) < 0.05:
                raise ValueError(f"Os pilares {a.nome} e {b.nome} ficariam na mesma posição.")


@_atomica
def esticar(ed: Edificio, nomes_pilares, dx: float, dy: float) -> list:
    """Move só os pilares escolhidos; vigas ligadas esticam e as lajes cujos cantos coincidem com eles acompanham."""
    sel_p, sel_v, sel_l = classificar(ed, nomes_pilares)
    if not sel_p:
        raise ValueError("Esticar precisa de ao menos um pilar na janela de seleção.")
    antigos = {p.nome: (p.x, p.y) for p in ed.pilares if p.nome in sel_p}
    for p in ed.pilares:
        if p.nome in sel_p:
            p.x, p.y = round(p.x + dx, 4), round(p.y + dy, 4)
    for l_ in ed.lajes:
        cantos = [(l_.x0, l_.y0), (l_.x1, l_.y0), (l_.x1, l_.y1), (l_.x0, l_.y1)]
        novos, mudou = [], False
        for cx, cy in cantos:
            hit = next((n for n, (ox, oy) in antigos.items() if abs(ox - cx) < TOL and abs(oy - cy) < TOL), None)
            # o canto da laje coincide com o pilar movido: o canto acompanha (os cantos nos eixos dos pilares)
            if hit is not None:
                novos.append((round(cx + dx, 4), round(cy + dy, 4)))
                mudou = True
            else:
                novos.append((cx, cy))
        if mudou:
            l_.x0, l_.x1 = min(c[0] for c in novos), max(c[0] for c in novos)
            l_.y0, l_.y1 = min(c[1] for c in novos), max(c[1] for c in novos)
    _checar_sobreposicao(ed)
    return sorted(sel_p)


def _existente_em(ed: Edificio, x: float, y: float):
    return next((p for p in ed.pilares if abs(p.x - x) < 0.05 and abs(p.y - y) < 0.05), None)


def _copiar_com(ed: Edificio, nomes, f_ponto, trocar_xy: bool, f_laje, sinal_ang: int = 1) -> list:
    """Cria cópias transformadas. Pilares que caem sobre pilares existentes são reaproveitados; vigas e lajes duplicadas são ignoradas."""
    sel_p, sel_v, sel_l = classificar(ed, nomes)
    ps = _pilares_com_vigas(ed, sel_p, sel_v)
    if not ps and not sel_l:
        raise ValueError("Selecione ao menos um pilar, viga ou laje.")
    mapa, novos = {}, []
    for p in list(ed.pilares):
        if p.nome not in ps:
            continue
        x, y = f_ponto((p.x, p.y))
        ex = _existente_em(ed, x, y)
        if ex is not None:
            mapa[p.nome] = ex.nome
            continue
        nome = _prox("P", ed, set(novos))
        bx, by = (p.by, p.bx) if trocar_xy else (p.bx, p.by)
        ed.pilares.append(PilarP(nome, round(x, 4), round(y, 4), bx, by, p.divisa if not trocar_xy else "", (sinal_ang * p.ang) % 180))
        mapa[p.nome] = nome
        novos.append(nome)
    for v in list(ed.vigas):
        if v.nome in sel_v:
            a, b = mapa[v.p1], mapa[v.p2]
            if a == b or any({x.p1, x.p2} == {a, b} for x in ed.vigas):
                continue
            nome = _prox("V", ed, set(novos))
            ed.vigas.append(VigaP(nome, a, b, v.b, v.h, v.alvenaria))
            novos.append(nome)
    for l_ in list(ed.lajes):
        if l_.nome in sel_l:
            x0, y0, x1, y1 = f_laje(l_)
            if any(abs(o.x0 - x0) < TOL and abs(o.y0 - y0) < TOL and abs(o.x1 - x1) < TOL and abs(o.y1 - y1) < TOL for o in ed.lajes):
                continue
            nome = _prox("L", ed, set(novos))
            ed.lajes.append(LajeP(nome, round(x0, 4), round(y0, 4), round(x1, 4), round(y1, 4), l_.h))
            novos.append(nome)
    return novos


@_atomica
def copiar(ed: Edificio, nomes, dx: float, dy: float) -> list:
    return _copiar_com(ed, nomes, lambda p: (p[0] + dx, p[1] + dy), False,
                       lambda l_: (l_.x0 + dx, l_.y0 + dy, l_.x1 + dx, l_.y1 + dy))


@_atomica
def matriz(ed: Edificio, nomes, n_lin: int, n_col: int, d_lin: float, d_col: float) -> list:
    if n_lin < 1 or n_col < 1 or n_lin * n_col < 2:
        raise ValueError("A matriz precisa de ao menos duas posições.")
    todos = []
    base = list(nomes)
    for i in range(n_lin):
        for j in range(n_col):
            if i == 0 and j == 0:
                continue
            dx, dy = j * d_col, i * d_lin
            todos += _copiar_com(ed, base, lambda p, dx=dx, dy=dy: (p[0] + dx, p[1] + dy), False,
                                 lambda l_, dx=dx, dy=dy: (l_.x0 + dx, l_.y0 + dy, l_.x1 + dx, l_.y1 + dy))
    return todos


def _girar90(p, c, k):
    x, y = p[0] - c[0], p[1] - c[1]
    for _ in range(k % 4):
        x, y = -y, x
    return (c[0] + x, c[1] + y)


@_atomica
def rotacionar(ed: Edificio, nomes, centro, ang_graus: float, copiar_: bool = False) -> list:
    """Gira em múltiplos de 90° (o pavimento só admite elementos ortogonais). Com copiar_, cria cópias girados."""
    k = ang_graus / 90.0
    if abs(k - round(k)) > 1e-6:
        raise ValueError("O pavimento só admite rotações de múltiplos de 90°.")
    k = int(round(k)) % 4
    if k == 0:
        raise ValueError("Rotação nula.")
    if copiar_:
        def laje(l_):
            a, b = _girar90((l_.x0, l_.y0), centro, k), _girar90((l_.x1, l_.y1), centro, k)
            return (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]))
        return _copiar_com(ed, nomes, lambda p: _girar90(p, centro, k), k % 2 == 1, laje)
    sel_p, sel_v, sel_l = classificar(ed, nomes)
    ps = _pilares_com_vigas(ed, sel_p, sel_v)
    for p in ed.pilares:
        if p.nome in ps:
            p.x, p.y = (round(v, 4) for v in _girar90((p.x, p.y), centro, k))
            if k % 2 == 1:
                p.bx, p.by = p.by, p.bx
            p.divisa = ""
    for l_ in ed.lajes:
        if l_.nome in sel_l:
            a, b = _girar90((l_.x0, l_.y0), centro, k), _girar90((l_.x1, l_.y1), centro, k)
            l_.x0, l_.x1, l_.y0, l_.y1 = (round(v, 4) for v in (min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1])))
    _checar_sobreposicao(ed)
    return sorted(ps | sel_l)


@_atomica
def espelhar(ed: Edificio, nomes, eixo: str, valor: float, manter: bool = True) -> list:
    """Espelha em torno da reta vertical x = valor (eixo 'x') ou horizontal y = valor (eixo 'y'). Com manter=False move os originais."""
    if eixo not in ("x", "y"):
        raise ValueError("O eixo de simetria deve ser vertical (x = valor) ou horizontal (y = valor).")

    def pt(p):
        return (2 * valor - p[0], p[1]) if eixo == "x" else (p[0], 2 * valor - p[1])

    def laje(l_):
        a, b = pt((l_.x0, l_.y0)), pt((l_.x1, l_.y1))
        return (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]))
    if manter:
        return _copiar_com(ed, nomes, pt, False, laje, sinal_ang=-1)
    sel_p, sel_v, sel_l = classificar(ed, nomes)
    ps = _pilares_com_vigas(ed, sel_p, sel_v)
    for p in ed.pilares:
        if p.nome in ps:
            p.x, p.y = (round(v, 4) for v in pt((p.x, p.y)))
            p.ang = -p.ang % 180
            if p.divisa:
                p.divisa = {"x0": "x1", "x1": "x0"}.get(p.divisa, p.divisa) if eixo == "x" else {"y0": "y1", "y1": "y0"}.get(p.divisa, p.divisa)
    for l_ in ed.lajes:
        if l_.nome in sel_l:
            l_.x0, l_.y0, l_.x1, l_.y1 = (round(v, 4) for v in laje(l_))
    _checar_sobreposicao(ed)
    return sorted(ps | sel_l)


def apagar(ed: Edificio, nomes) -> int:
    nomes = list(nomes)
    classificar(ed, nomes)
    n = 0
    for nome in nomes:
        try:
            pv.remover(ed, nome)
            n += 1
        except ValueError:
            pass                                    # já saiu junto com um pilar apagado
    if n == 0:
        raise ValueError("Nada foi apagado.")
    return n


apagar = _atomica(apagar, validar_modelo=False)                  # apagar tudo é permitido (o pavimento fica vazio)


def na_janela(ed: Edificio, p1, p2, cruzamento: bool | None = None) -> list:
    """Nomes na janela de seleção. Da esquerda p/ a direita: só o que está dentro; da direita p/ a esquerda: também o que cruza."""
    x0, x1 = sorted((p1[0], p2[0]))
    y0, y1 = sorted((p1[1], p2[1]))
    cruza = (p2[0] < p1[0]) if cruzamento is None else cruzamento
    saida = []

    def testa(bx0, by0, bx1, by1):
        dentro = bx0 >= x0 and bx1 <= x1 and by0 >= y0 and by1 <= y1
        return dentro or (cruza and not (bx1 < x0 or bx0 > x1 or by1 < y0 or by0 > y1))
    for p in ed.pilares:
        if testa(*pv.limites_pilar(p)):
            saida.append(p.nome)
    for v in ed.vigas:
        a, b = pv.extremos_viga(ed, v)
        if testa(min(a.x, b.x), min(a.y, b.y), max(a.x, b.x), max(a.y, b.y)):
            saida.append(v.nome)
    for l_ in ed.lajes:
        if testa(l_.x0, l_.y0, l_.x1, l_.y1):
            saida.append(l_.nome)
    return saida


def angulo_multiplo_de_90(ang: float) -> float:
    return (round(ang / 90.0) * 90.0) % 360.0


__all__ = ["mover", "copiar", "esticar", "rotacionar", "espelhar", "matriz", "apagar", "na_janela", "classificar", "math"]

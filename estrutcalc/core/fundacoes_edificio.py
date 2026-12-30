"""Sugestão automática do tipo e das dimensões das fundações de um edifício, a partir da carga característica na base de cada pilar.
Regras (de projeto, conferir): estacas marcadas -> bloco por pilar; senão sapata isolada; pilar de divisa com vizinho alinhado -> sapata de divisa com viga
de equilíbrio; sapatas que se encostam -> associada (par alinhado); cobertura > 50 % da área do pavimento ou conjuntos não resolvidos -> radier."""
from dataclasses import dataclass, field

from estrutcalc.core.calculo_sapata import calcular_sapata
from estrutcalc.core.elemento_sapata import elemento_sapata
from estrutcalc.core.ferro import ElementoDetalhado
from estrutcalc.core.fundacao_associada import SapataAssociada, calcular_associada, elemento_associada
from estrutcalc.core.fundacao_bloco import BlocoEstacas, calcular_bloco, elemento_bloco
from estrutcalc.core.fundacao_divisa import SapataDivisa, calcular_divisa, elemento_divisa
from estrutcalc.core.fundacao_radier import Radier, calcular_radier, elemento_radier
from estrutcalc.core.pavimento import TOL_ALINHAMENTO, Edificio, cantos_retangulo
from estrutcalc.core.sapata import Sapata

LIMITE_COBERTURA = 0.5
FOLGA_ENTRE_SAPATAS = 0.05


@dataclass
class FundacaoSugerida:
    tipo: str
    pilares: list
    descricao: str
    resultado: object | None
    elemento: ElementoDetalhado | None
    ok: bool
    obs: str = ""
    retangulos: list = field(default_factory=list)       # [(x0, y0, x1, y1)] em planta (m)
    carga_total: float = 0.0                              # N
    ang: float = 0.0                                      # giro dos retângulos em torno do próprio centro (graus)


def _sap_isolada(ed: Edificio, p, nk: float, nome: str):
    return calcular_sapata(Sapata(nome=nome, nk=nk, ap=p.bx, bp=p.by, sigma_adm_MPa=ed.sigma_adm_MPa, fck_MPa=ed.fck_MPa))


def _ret_isolada(p, r):
    """Envolvente da sapata, que acompanha o giro do pilar (usada para ver se as sapatas se encostam)."""
    xs, ys = zip(*cantos_retangulo(p.x, p.y, r.A, r.B, p.ang))
    return min(xs), min(ys), max(xs), max(ys)


def _secao_alinhada(p) -> tuple:
    """(bx, by) para as fundações paralelas a x e y. Pilar girado entra com o quadrado do menor lado: balanços maiores e punção a favor da segurança."""
    return (min(p.bx, p.by),) * 2 if p.ang else (p.bx, p.by)


def _intersectam(a, b, folga: float) -> bool:
    return not (a[2] + folga <= b[0] or b[2] + folga <= a[0] or a[3] + folga <= b[1] or b[3] + folga <= a[1])


def _vizinho_alinhado(ed: Edificio, p, lado: str):
    """Pilar interno mais próximo, alinhado perpendicularmente à divisa, no sentido do interior do lote."""
    eixo_x = lado in ("x0", "x1")
    sentido = 1 if lado in ("x0", "y0") else -1
    melhor, dmin = None, float("inf")
    for q in ed.pilares:
        if q.nome == p.nome or q.divisa:
            continue
        ao_longo = abs(q.y - p.y) if eixo_x else abs(q.x - p.x)
        perp = (q.x - p.x) if eixo_x else (q.y - p.y)
        if ao_longo <= TOL_ALINHAMENTO and perp * sentido > 0.2 and abs(perp) < dmin:
            melhor, dmin = q, abs(perp)
    return melhor, dmin


def _pares_sobrepostos(ed: Edificio, isoladas: dict) -> tuple[list, set]:
    """Pares (a, b) de sapatas isoladas que se encostam e estão alinhados; conjunto de pilares em conflito (3+ ou diagonal)."""
    nomes = sorted(isoladas)
    cand, conflito = [], set()
    pil = {p.nome: p for p in ed.pilares}
    for i, a in enumerate(nomes):
        for b in nomes[i + 1:]:
            if _intersectam(isoladas[a][1], isoladas[b][1], FOLGA_ENTRE_SAPATAS):
                pa, pb_ = pil[a], pil[b]
                alinhado = abs(pa.y - pb_.y) <= TOL_ALINHAMENTO or abs(pa.x - pb_.x) <= TOL_ALINHAMENTO
                cand.append((a, b, alinhado))
    contagem: dict = {}
    for a, b, _ in cand:
        contagem[a] = contagem.get(a, 0) + 1
        contagem[b] = contagem.get(b, 0) + 1
    pares = []
    for a, b, alin in cand:
        if alin and contagem[a] == 1 and contagem[b] == 1:
            pares.append((a, b))
        else:
            conflito.update((a, b))
    return pares, conflito


def _associada(ed: Edificio, pa, pb_, na: float, nb: float):
    """Devolve (resultado, retângulo) da sapata associada de dois pilares alinhados."""
    if abs(pa.y - pb_.y) <= TOL_ALINHAMENTO:
        p1, p2, n1, n2 = (pa, pb_, na, nb) if pa.x <= pb_.x else (pb_, pa, nb, na)
        (ap1, bp1), (ap2, bp2) = _secao_alinhada(p1), _secao_alinhada(p2)
        r = calcular_associada(SapataAssociada(nome=f"SA-{p1.nome}-{p2.nome}", n1k=n1, n2k=n2, ap1=ap1, bp1=bp1, ap2=ap2, bp2=bp2,
                                               dist=p2.x - p1.x, sigma_adm_MPa=ed.sigma_adm_MPa, fck_MPa=ed.fck_MPa))
        xc = p1.x + r.x_cg
        return r, (xc - r.A / 2, p1.y - r.B / 2, xc + r.A / 2, p1.y + r.B / 2)
    p1, p2, n1, n2 = (pa, pb_, na, nb) if pa.y <= pb_.y else (pb_, pa, nb, na)
    (bp1, ap1), (bp2, ap2) = _secao_alinhada(p1), _secao_alinhada(p2)
    r = calcular_associada(SapataAssociada(nome=f"SA-{p1.nome}-{p2.nome}", n1k=n1, n2k=n2, ap1=ap1, bp1=bp1, ap2=ap2, bp2=bp2,
                                           dist=p2.y - p1.y, sigma_adm_MPa=ed.sigma_adm_MPa, fck_MPa=ed.fck_MPa))
    yc = p1.y + r.x_cg
    return r, (p1.x - r.B / 2, yc - r.A / 2, p1.x + r.B / 2, yc + r.A / 2)


def _grade_regular(ed: Edificio):
    xs = sorted({round(p.x, 3) for p in ed.pilares})
    ys = sorted({round(p.y, 3) for p in ed.pilares})
    if len(xs) < 2 or len(ys) < 2 or len(xs) * len(ys) != len(ed.pilares):
        return None
    dx = {round(b - a, 2) for a, b in zip(xs, xs[1:])}
    dy = {round(b - a, 2) for a, b in zip(ys, ys[1:])}
    if len(dx) != 1 or len(dy) != 1:
        return None
    return len(xs), len(ys), dx.pop(), dy.pop(), xs, ys


def _radier(ed: Edificio, base: dict) -> FundacaoSugerida:
    g = _grade_regular(ed)
    todos = [p.nome for p in ed.pilares]
    total = sum(base.values())
    if g is None:
        return FundacaoSugerida("radier (recomendado)", todos, "malha irregular ou incompleta: o radier não foi calculado", None, None, False,
                                "A malha de pilares não é regular (mesmo vão em x e em y, grade completa): calcule o radier na aba Radier.",
                                [], total)
    nx, ny, ex, ey, xs, ys = g
    ap, bp = _secao_alinhada(next((p for p in ed.pilares if p.ang), ed.pilares[0]))
    n_max = max(base.values())
    bal = 0.8
    for _ in range(12):                                            # aumenta o balanço até a tensão do solo caber
        r = calcular_radier(Radier(nome="Radier", nx=nx, ny=ny, ex=ex, ey=ey, bx=bal, by=bal, n_pilar=n_max, ap=ap, bp=bp,
                                   sigma_adm_MPa=ed.sigma_adm_MPa, fck_MPa=ed.fck_MPa))
        if r.sigma_max <= ed.sigma_adm_MPa * 1e6:
            break
        bal = round(bal + 0.25, 2)
    ret = (xs[0] - r.radier.bx, ys[0] - r.radier.by, xs[-1] + r.radier.bx, ys[-1] + r.radier.by)
    obs = f"calculado com a MAIOR carga de pilar ({n_max / 1e3:.0f} kN) em todos: conservador"
    if any(p.ang for p in ed.pilares):
        obs += "; há pilar girado: calculado com o quadrado do menor lado do pilar, confira a geometria"
    if not r.ok:
        obs += "; o radier não atende (solo fraco para esta carga): considere fundação profunda (marque 'usar estacas')"
    return FundacaoSugerida("radier", todos, f"radier {r.lx:g} × {r.ly:g} m, h = {r.h * 100:g} cm", r, elemento_radier(r), r.ok, obs, [ret], total)


def sugerir_fundacoes(ed: Edificio, base: dict) -> list[FundacaoSugerida]:
    """`base`: nome do pilar -> carga característica na base (N). Devolve a lista de fundações sugeridas."""
    pil = {p.nome: p for p in ed.pilares}
    saida: list[FundacaoSugerida] = []
    if ed.usar_estacas:
        for p in ed.pilares:
            r = calcular_bloco(BlocoEstacas(nome=f"B-{p.nome}", carga_adm_estaca=ed.carga_adm_estaca * 1e3, diam=ed.diam_estaca,
                                            tipo_estaca=ed.tipo_estaca, ap=p.bx, bp=p.by, nk=base[p.nome], fck_MPa=ed.fck_MPa))
            saida.append(FundacaoSugerida("bloco sobre estacas", [p.nome], f"{r.n} estaca(s) φ{ed.diam_estaca * 100:g} cm, bloco {r.A * 100:g}×{r.B * 100:g}×{r.h * 100:g} cm",
                                          r, elemento_bloco(r), r.ok, "", [(p.x - r.A / 2, p.y - r.B / 2, p.x + r.A / 2, p.y + r.B / 2)], base[p.nome], p.ang))
        return saida

    usados: set = set()
    for p in ed.pilares:                                           # 1. divisa
        if not p.divisa or p.nome in usados:
            continue
        q, dist = _vizinho_alinhado(ed, p, p.divisa)
        if q is None or q.nome in usados:
            continue
        x_sides = p.divisa in ("x0", "x1")
        ap1, bp1 = _secao_alinhada(p) if x_sides else _secao_alinhada(p)[::-1]
        ap2, bp2 = _secao_alinhada(q) if x_sides else _secao_alinhada(q)[::-1]
        try:
            r = calcular_divisa(SapataDivisa(nome=f"SD-{p.nome}", n1k=base[p.nome], n2k=base[q.nome], ap1=ap1, bp1=bp1, ap2=ap2, bp2=bp2, dist=dist,
                                             sigma_adm_MPa=ed.sigma_adm_MPa, fck_MPa=ed.fck_MPa))
        except ValueError as e:
            saida.append(FundacaoSugerida("sapata de divisa", [p.nome, q.nome], "não foi possível dimensionar", None, None, False, str(e), [],
                                          base[p.nome] + base[q.nome]))
            usados.update((p.nome, q.nome))
            continue
        sentido = 1 if p.divisa in ("x0", "y0") else -1
        if x_sides:
            face = p.x - sentido * ap1 / 2
            r1 = (face, p.y - r.A1 / 2, face + sentido * r.B1, p.y + r.A1 / 2)
            r2 = (q.x - r.s2.A / 2, q.y - r.s2.B / 2, q.x + r.s2.A / 2, q.y + r.s2.B / 2)
        else:
            face = p.y - sentido * ap1 / 2
            r1 = (p.x - r.A1 / 2, face, p.x + r.A1 / 2, face + sentido * r.B1)
            r2 = (q.x - r.s2.B / 2, q.y - r.s2.A / 2, q.x + r.s2.B / 2, q.y + r.s2.A / 2)
        norm = lambda t: (min(t[0], t[2]), min(t[1], t[3]), max(t[0], t[2]), max(t[1], t[3]))      # noqa: E731
        saida.append(FundacaoSugerida("sapata de divisa + viga de equilíbrio", [p.nome, q.nome],
                                      f"divisa {r.B1 * 100:g}×{r.A1 * 100:g} cm, interna {r.s2.A * 100:g}×{r.s2.B * 100:g} cm, viga {r.sapata.bv * 100:g}×{r.hv * 100:g} cm",
                                      r, elemento_divisa(r), r.ok, "", [norm(r1), norm(r2)], base[p.nome] + base[q.nome]))
        usados.update((p.nome, q.nome))
    isoladas: dict = {}                                            # 2. isoladas
    for p in ed.pilares:
        if p.nome in usados:
            continue
        r = _sap_isolada(ed, p, base[p.nome], f"S-{p.nome}")
        isoladas[p.nome] = (r, _ret_isolada(p, r))
    pares, conflito = _pares_sobrepostos(ed, isoladas)             # 3. associadas
    associadas = []
    for a, b in pares:
        try:
            r, ret = _associada(ed, pil[a], pil[b], base[a], base[b])
        except ValueError:
            conflito.update((a, b))
            continue
        associadas.append((a, b, r, ret))
    ret_final = [ret for _, _, _, ret in associadas] + [v[1] for k, v in isoladas.items() if k not in {n for a, b, _, _ in associadas for n in (a, b)}]
    ret_final += [rr for f in saida for rr in f.retangulos]
    area_plan = (max(p.x for p in ed.pilares) - min(p.x for p in ed.pilares) + 1.0) * (max(p.y for p in ed.pilares) - min(p.y for p in ed.pilares) + 1.0)
    cobertura = sum((rt[2] - rt[0]) * (rt[3] - rt[1]) for rt in ret_final) / area_plan if area_plan > 0 else 0.0
    if conflito or (cobertura > LIMITE_COBERTURA and len(ed.pilares) >= 4):
        radier = _radier(ed, base)
        radier.obs = (f"sapatas cobririam {cobertura * 100:.0f} % da área" if not conflito else "sapatas encostadas em mais de um vizinho ou fora de alinhamento") + \
                     "; " + radier.obs if radier.obs else ""
        return [radier]
    for a, b, r, ret in associadas:
        saida.append(FundacaoSugerida("sapata associada", [a, b], f"{r.A * 100:g}×{r.B * 100:g}×{r.h * 100:g} cm", r, elemento_associada(r), r.ok, "", [ret],
                                      base[a] + base[b]))
    em_assoc = {n for a, b, _, _ in associadas for n in (a, b)}
    for nome, (r, ret) in isoladas.items():
        if nome in em_assoc:
            continue
        p = pil[nome]
        obs = ""
        ok = r.ok
        if p.divisa:
            obs, ok = "pilar na divisa sem vizinho alinhado: calculada como isolada centrada (sem a excentricidade): revise", False
        saida.append(FundacaoSugerida("sapata isolada", [nome], f"{r.A * 100:g}×{r.B * 100:g}×{r.h * 100:g} cm", r, elemento_sapata(r), ok, obs,
                                      [(p.x - r.A / 2, p.y - r.B / 2, p.x + r.A / 2, p.y + r.B / 2)], base[nome], p.ang))
    for f in saida:
        if not f.ang and any(pil[n].ang for n in f.pilares):
            f.obs = "; ".join(t for t in (f.obs, "pilar girado: calculada com o quadrado do menor lado do pilar, confira a geometria") if t)
    return saida

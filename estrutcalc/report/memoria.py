"""Memórias de cálculo em PDF (ReportLab). Cada verificação mostra fórmula, valores, resultado e item da norma."""
import io
import os
from datetime import date
from types import SimpleNamespace
from xml.sax.saxutils import escape

import matplotlib
from matplotlib.figure import Figure
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from estrutcalc.core.calculo import AVISO, ResultadoCalculo
from estrutcalc.core.calculo_laje import ROTULO_BORDA, ResultadoLajeCalc
from estrutcalc.core.calculo_aco import ResultadoAco
from estrutcalc.core.calculo_alvenaria import ResultadoAlvenaria
from estrutcalc.core.calculo_madeira import ResultadoMadeira
from estrutcalc.core.calculo_sapata import ResultadoSapata
from estrutcalc.core.desenho_sapata import desenhar_planta
from estrutcalc.core.detalhe_laje import detalhar_laje
from estrutcalc.core.detalhe_pilar import detalhar_pilar
from estrutcalc.core.detalhe_portico import detalhar_portico
from estrutcalc.core.detalhe_viga import detalhar_viga_resultado
from estrutcalc.core.elemento_sapata import elemento_sapata
from estrutcalc.core.desenho_utilizacao import desenhar_utilizacao
from estrutcalc.core.calculo_pilar import ResultadoPilarCalc
from estrutcalc.core.calculo_portico import COMBINACOES_ELU, ResultadoPortico
from estrutcalc.core.desenho_portico import desenhar_geometria, desenhar_momentos
from estrutcalc.design.check import valor_formatado
from estrutcalc.io.projeto import Projeto

_FONTE = "DejaVuSans"


def _registrar_fontes():
    if _FONTE in pdfmetrics.getRegisteredFontNames():
        return
    pasta = os.path.join(os.path.dirname(matplotlib.__file__), "mpl-data", "fonts", "ttf")
    pdfmetrics.registerFont(TTFont(_FONTE, os.path.join(pasta, "DejaVuSans.ttf")))
    pdfmetrics.registerFont(TTFont(_FONTE + "-Bold", os.path.join(pasta, "DejaVuSans-Bold.ttf")))
    pdfmetrics.registerFontFamily(_FONTE, normal=_FONTE, bold=_FONTE + "-Bold")


def _estilos() -> SimpleNamespace:
    _registrar_fontes()
    base = getSampleStyleSheet()
    n = ParagraphStyle("n", parent=base["Normal"], fontName=_FONTE, fontSize=9, leading=12)
    h2 = ParagraphStyle("h2", parent=n, fontName=_FONTE + "-Bold", fontSize=11, leading=14, spaceBefore=10, spaceAfter=4)
    return SimpleNamespace(
        n=n, h2=h2, h3=ParagraphStyle("h3", parent=h2, fontSize=10),
        pequeno=ParagraphStyle("p", parent=n, fontSize=7.5, leading=10, textColor=colors.HexColor("#444444")),
        h1=ParagraphStyle("h1", parent=n, fontName=_FONTE + "-Bold", fontSize=16, leading=20, spaceAfter=6),
        aviso=ParagraphStyle("a", parent=n, fontName=_FONTE + "-Bold", fontSize=8, textColor=colors.HexColor("#8a1f11")))


def _p(texto, estilo):
    return Paragraph(escape(texto), estilo)


def _blocos_checks(grupos: dict, est: SimpleNamespace) -> list:
    blocos = []
    for titulo, checks in grupos.items():
        blocos.append(_p(titulo, est.h3))
        for c in checks:
            marca = "" if c.ok is None else ("OK · " if c.ok else "NÃO ATENDE · ")
            vals = ", ".join(f"{k} = {x:.4g}" for k, x in c.valores.items())
            blocos.append(_p(f"{marca}{c.nome}: {valor_formatado(c)}", est.n))
            blocos.append(_p(f"{c.formula}" + (f" · {vals}" if vals else "") + f" · {c.item_norma}", est.pequeno))
            if c.mensagem:
                blocos.append(_p(c.mensagem, est.aviso))
            blocos.append(Spacer(1, 3))
    return blocos


def _tabela(linhas, est) -> Table:
    t = Table([[_p(a, est.n), _p(b, est.n)] for a, b in linhas], colWidths=[8 * cm, 8 * cm])
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.3, colors.grey)]))
    return t


def _salvar(historia: list, caminho_pdf: str, titulo: str) -> None:
    def rodape(canvas, doc):
        canvas.setFont(_FONTE, 7)
        canvas.drawString(2 * cm, 1.2 * cm, "EstrutCALC · " + AVISO)
        canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"Página {doc.page}")

    SimpleDocTemplate(caminho_pdf, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=2 * cm,
                      bottomMargin=2 * cm, title=titulo).build(historia, onFirstPage=rodape, onLaterPages=rodape)


def _png(fig: Figure) -> io.BytesIO:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150)
    buf.seek(0)
    return buf


def _figura_diagramas(r: ResultadoCalculo) -> io.BytesIO:
    fig = Figure(figsize=(7.2, 6.2), tight_layout=True)
    eixos = fig.subplots(3, 1, sharex=True)
    dados = [(r.resultado.x, r.resultado.M / 1e3, "M (kN·m)", "#2f6fc4", True),
             (r.resultado.x, r.resultado.V / 1e3, "V (kN)", "#2e9e5b", False),
             (r.resultado_els.x, r.resultado_els.flecha * 1000, "Flecha (mm)", "#c0392b", False)]
    for ax, (x, y, rot, cor, inv) in zip(eixos, dados):
        ax.plot(x, y, color=cor)
        ax.fill_between(x, y, 0, color=cor, alpha=0.18)
        ax.axhline(0, color="#555", lw=0.8)
        ax.set_ylabel(rot)
        ax.grid(alpha=0.3)
        if inv:
            ax.invert_yaxis()
    eixos[-1].set_xlabel("x (m)")
    return _png(fig)


def _figura_laje(r: ResultadoLajeCalc) -> io.BytesIO:
    fig = Figure(figsize=(7.2, 2.6), tight_layout=True)
    u = r.unitario
    dados = [(r.mx / 1e3, "Mx (kN·m/m)", "RdBu_r"), (r.my / 1e3, "My (kN·m/m)", "RdBu_r"),
             (r.w * 1000, "Flecha (mm)", "viridis")]
    for k, (z, titulo, mapa) in enumerate(dados, 1):
        ax = fig.add_subplot(1, 3, k)
        lim = max(abs(z.min()), abs(z.max())) or 1.0
        kw = dict(vmin=-lim, vmax=lim) if mapa == "RdBu_r" else {}
        cs = ax.contourf(u.x, u.y, z, 14, cmap=mapa, **kw)
        fig.colorbar(cs, ax=ax, shrink=0.8)
        ax.set_title(titulo, fontsize=8)
        ax.set_aspect("equal")
    return _png(fig)


def _blocos_detalhamento(obter, est) -> list:
    """Seção 'Detalhamento e quadro de ferros'; `obter()` devolve um ElementoDetalhado ou uma lista deles."""
    blocos = [_p("Detalhamento e quadro de ferros", est.h2)]
    try:
        r = obter()
    except ValueError as e:
        return blocos + [_p(f"Sem detalhamento: {e}", est.aviso)]
    for e in (r if isinstance(r, list) else [r]):
        blocos.append(_p(f"{e.nome} ({e.tipo})", est.h3))
        if not e.ferros:
            blocos += [_p(a, est.aviso) for a in e.avisos] or [_p("Sem ferros.", est.n)]
            continue
        linhas = [["Pos.", "φ (mm)", "Qtd.", "C. unit. (m)", "C. total (m)", "Peso (kg)"]]
        linhas += [[q["pos"], f"{q['bitola_mm']:g}", str(q["n"]), f"{q['comp']:.2f}", f"{q['total']:.2f}",
                    f"{q['peso']:.1f}"] for q in e.quadro()]
        linhas.append(["Total", "", "", "", "", f"{e.peso_aco:.1f}"])
        t = Table([[_p(c, est.n) for c in lin] for lin in linhas], colWidths=[2 * cm, 2.4 * cm, 2 * cm, 3.2 * cm, 3.2 * cm, 2.6 * cm])
        t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.3, colors.grey)]))
        blocos += [t, _p(f"Concreto {e.concreto_m3:.3f} m³ · fôrma {e.forma_m2:.2f} m² (valores de memória: confira as "
                         "regras de ancoragem e espaçamento no docs/CONFERENCIA-NORMAS.md).", est.pequeno)]
        blocos += [_p(a, est.aviso) for a in e.avisos]
    return blocos


def gerar_memoria(projeto: Projeto, calculo: ResultadoCalculo, caminho_pdf: str) -> None:
    est = _estilos()
    v, s = projeto.viga, projeto.secao
    xs = sorted(a.x for a in v.apoios)
    vaos = "; ".join(f"{b - a:g}" for a, b in zip(xs, xs[1:]))
    dados = [["Vãos (m)", vaos], ["Balanço à direita (m)", f"{v.comprimento - (xs[-1] if xs else 0):g}"],
             ["Apoio inicial", min(v.apoios, key=lambda a: a.x).tipo if v.apoios else "—"],
             ["Seção b × h (cm)", f"{s['b'] * 100:g} × {s['h'] * 100:g}"],
             ["Altura útil d estimada (cm)", f"{s['d'] * 100:.1f}"],
             ["Classe de agressividade / cobrimento (cm)", f"{s.get('classe', '')} / {s.get('cobrimento', 0) * 100:g}"],
             ["Concreto fck (MPa)", f"{projeto.fck_MPa:g}"], ["Aço", projeto.aco],
             ["Carga permanente g (kN/m)", f"{projeto.cargas_g / 1e3:g}"],
             ["Carga variável q (kN/m)", f"{projeto.cargas_q / 1e3:g}"]]
    dados += [[f"Carga pontual {i + 1} em x = {c.x:g} m ({c.tipo})", f"{c.P / 1e3:g} kN"]
              for i, c in enumerate(v.pontuais)]
    dados += [[f"Carga distribuída {i + 1} de {c.x0:g} a {c.x1:g} m ({c.tipo})", f"{c.q / 1e3:g} kN/m"]
              for i, c in enumerate(v.distribuidas)]
    historia = [_p("EstrutCALC — Memória de cálculo", est.h1),
                _p(f"Projeto: {projeto.nome} · Data: {date.today():%d/%m/%Y}", est.n), Spacer(1, 4),
                _p(AVISO, est.aviso), _p("1. Dados de entrada", est.h2), _tabela(dados, est),
                _p("2. Hipóteses e normas", est.h2),
                _p("Concreto armado conforme ABNT NBR 6118:2023; combinações de ações conforme ABNT NBR 8681 "
                   "(γg = γq = 1,4 no ELU; ψ2 = 0,3 na combinação quase permanente). Análise elástica linear "
                   "por elementos de barra (Euler-Bernoulli), com EI = Ecs·b·h³/12 (seção bruta). "
                   "Flexão pelo diagrama retangular simplificado; cisalhamento pelo Modelo I (θ = 45°).", est.n),
                _p("3. Esforços e diagramas", est.h2),
                _p(f"Momento positivo máximo Md = {calculo.md_pos / 1e3:.2f} kN·m · "
                   f"momento negativo máximo Md = {calculo.md_neg / 1e3:.2f} kN·m · "
                   f"cortante máximo Vd = {calculo.vd / 1e3:.2f} kN", est.n),
                Image(_figura_diagramas(calculo), width=16 * cm, height=13.8 * cm),
                _p("4. Verificações e dimensionamento", est.h2),
                *_blocos_checks(calculo.checks_por_grupo, est), *_blocos_detalhamento(lambda: detalhar_viga_resultado(projeto, calculo), est), Spacer(1, 10), _p(AVISO, est.aviso)]
    _salvar(historia, caminho_pdf, "Memória de cálculo — EstrutCALC")


def gerar_memoria_laje(calculo: ResultadoLajeCalc, caminho_pdf: str) -> None:
    est = _estilos()
    l = calculo.laje
    dados = [["Dimensões lx × ly (m)", f"{l.lx:g} × {l.ly:g}"], ["Espessura h (cm)", f"{l.h * 100:g}"],
             *[[f"Borda {ROTULO_BORDA[b]}", l.bordas[b]] for b in ("x0", "x1", "y0", "y1")],
             ["Peso próprio incluído", "sim (25 kN/m³·h)" if l.peso_proprio else "não"],
             ["Carga permanente adicional (kN/m²)", f"{l.g_adicional / 1e3:g}"],
             ["Carga variável q (kN/m²)", f"{l.q / 1e3:g}"], ["Concreto fck (MPa)", f"{l.fck_MPa:g}"],
             ["Classe de agressividade", l.classe]]
    historia = [_p("EstrutCALC — Memória de cálculo de laje maciça", est.h1),
                _p(f"Laje: {l.nome} · Data: {date.today():%d/%m/%Y}", est.n), Spacer(1, 4), _p(AVISO, est.aviso),
                _p("1. Dados de entrada", est.h2), _tabela(dados, est),
                _p("2. Hipóteses e normas", est.h2),
                _p("Laje maciça retangular de concreto armado conforme ABNT NBR 6118:2023, carga uniforme, bordas "
                   "apoiadas ou engastadas. Esforços por análise elástica de placa fina (Kirchhoff) por diferenças "
                   "finitas, com ν = 0,2 e D = Ecs·h³/(12(1−ν²)); dimensionamento por faixa de 1 m pelo diagrama "
                   "retangular simplificado. Combinações: ELU 1,4·g + 1,4·q; ELS quase permanente g + ψ2·q "
                   "(ψ2 = 0,3); ELS-W com g + 0,4·q e flecha com seção fissurada (Branson) pelo estádio II. O cisalhamento da laje não é verificado aqui.", est.n),
                _p("3. Momentos e flecha", est.h2),
                _p(f"Mx+ = {calculo.md_x_pos / 1e3:.2f} kN·m/m · My+ = {calculo.md_y_pos / 1e3:.2f} kN·m/m · "
                   f"flecha elástica máxima = {calculo.flecha_max * 1000:.2f} mm", est.n),
                Image(_figura_laje(calculo), width=16 * cm, height=5.8 * cm),
                _p("4. Verificações e dimensionamento", est.h2),
                *_blocos_checks(calculo.checks_por_grupo, est), *_blocos_detalhamento(lambda: detalhar_laje(calculo), est), Spacer(1, 10), _p(AVISO, est.aviso)]
    _salvar(historia, caminho_pdf, "Memória de cálculo de laje — EstrutCALC")


def _figura_pilar(r: ResultadoPilarCalc) -> io.BytesIO:
    from matplotlib.patches import Circle, Rectangle
    fig = Figure(figsize=(7.2, 2.8), layout="constrained")
    p = r.pilar
    ax = fig.add_subplot(1, 3, 1)
    ax.add_patch(Rectangle((-p.b * 50, -p.h * 50), p.b * 100, p.h * 100, fill=False, lw=1.5))
    for bb in r.barras:
        ax.add_patch(Circle((bb.x * 100, bb.y * 100), r.config[0] / 20, color="#c0392b"))
    ax.set_xlim(-p.b * 60, p.b * 60)
    ax.set_ylim(-p.h * 60, p.h * 60)
    ax.set_aspect("equal")
    ax.set_title(f"{len(r.barras)}φ{r.config[0]:g} (cm)", fontsize=8)
    for k, d in enumerate(("h", "b"), 2):
        axk = fig.add_subplot(1, 3, k)
        N, M = r.curvas[d]
        axk.plot(M / 1e3, N / 1e3, color="#2f6fc4")
        axk.plot(r.md_tot[d] / 1e3, r.nd / 1e3, "o", color="#c0392b")
        axk.set_xlabel("M (kN·m)", fontsize=8)
        axk.set_title(f"Interação, plano de {d}", fontsize=8)
        axk.set_ylim(bottom=0)
        axk.grid(alpha=0.3)
    return _png(fig)


def gerar_memoria_pilar(calculo: ResultadoPilarCalc, caminho_pdf: str) -> None:
    est = _estilos()
    p = calculo.pilar
    dados = [["Seção b × h (cm)", f"{p.b * 100:g} × {p.h * 100:g}"],
             ["Comprimentos de flambagem le,h / le,b (m)", f"{p.le_h:g} / {p.le_b:g}"],
             ["Força normal característica Nk (kN)", f"{p.nk / 1e3:g}"],
             ["Momentos plano de h: MA / MB (kN·m)", f"{p.ma_h / 1e3:g} / {p.mb_h / 1e3:g}"],
             ["Momentos plano de b: MA / MB (kN·m)", f"{p.ma_b / 1e3:g} / {p.mb_b / 1e3:g}"],
             ["Concreto fck (MPa) / aço", f"{p.fck_MPa:g} / CA-50"], ["Classe de agressividade", p.classe]]
    historia = [_p("EstrutCALC — Memória de cálculo de pilar", est.h1),
                _p(f"Pilar: {p.nome} · Data: {date.today():%d/%m/%Y}", est.n), Spacer(1, 4), _p(AVISO, est.aviso),
                _p("1. Dados de entrada", est.h2), _tabela(dados, est),
                _p("2. Hipóteses e normas", est.h2),
                _p("Pilar retangular de concreto armado conforme ABNT NBR 6118:2023 (C20 a C50), biapoiado, seção "
                   "constante, armadura simétrica no perímetro. γf = 1,4. Esbeltez e momento mínimo conforme o item "
                   "15.8; efeitos locais de 2ª ordem pelo pilar-padrão com curvatura aproximada (λ ≤ 90). Capacidade "
                   "da seção por compatibilidade de deformações (diagrama parábola-retângulo, aço bilinear, "
                   "domínios 2 a 5). Flexão oblíqua pela interação linear Md,h/MRd,h + Md,b/MRd,b ≤ 1 "
                   "(simplificação conservadora). Efeitos globais, fluência e cisalhamento não são verificados.",
                   est.n)]
    if calculo.barras:
        historia += [_p("3. Seção e diagramas de interação", est.h2),
                     Image(_figura_pilar(calculo), width=16 * cm, height=6.2 * cm)]
    historia += [_p("4. Verificações e dimensionamento", est.h2),
                 *_blocos_checks(calculo.checks_por_grupo, est), *_blocos_detalhamento(lambda: detalhar_pilar(calculo), est), Spacer(1, 10), _p(AVISO, est.aviso)]
    _salvar(historia, caminho_pdf, "Memória de cálculo de pilar — EstrutCALC")


def _figura_portico(r: ResultadoPortico) -> io.BytesIO:
    fig = Figure(figsize=(7.2, 5.0), layout="constrained")
    ax = fig.add_subplot(1, 1, 1)
    desenhar_geometria(ax, r.modelo)
    desenhar_momentos(ax, r, None)
    ax.set_title("Envoltória de momentos (azul: máximo; vermelho: mínimo)", fontsize=9)
    return _png(fig)


def gerar_memoria_portico(calculo: ResultadoPortico, caminho_pdf: str) -> None:
    est = _estilos()
    p = calculo.portico
    dados = [["Vãos (m)", "; ".join(f"{v:g}" for v in p.vaos)], ["Pavimentos × pé-direito (m)", f"{p.n_pavimentos} × {p.pe_direito:g}"],
             ["Vigas b × h (cm)", f"{p.b_viga * 100:g} × {p.h_viga * 100:g}"],
             ["Pilares b × h (cm), h no plano", f"{p.b_pilar * 100:g} × {p.h_pilar * 100:g}"],
             ["Permanente g / variável q em cada viga (kN/m)", f"{p.g_viga / 1e3:g} / {p.q_viga / 1e3:g}"],
             ["Vento por pavimento (kN)", f"{p.vento / 1e3:g}"], ["Base dos pilares", p.base],
             ["Peso próprio (25 kN/m³)", "incluído" if p.peso_proprio else "não incluído"],
             ["Concreto fck (MPa) / classe", f"{p.fck_MPa:g} / {p.classe}"]]
    for nome, rot, esc in (("pes_direitos", "Pés-direitos por pavimento (m)", 1.0), ("h_vigas", "Altura das vigas por pavimento (cm)", 0.01),
                           ("h_pilares", "Altura dos pilares por pavimento (cm)", 0.01), ("g_vigas", "g por pavimento (kN/m)", 1e3),
                           ("q_vigas", "q por pavimento (kN/m)", 1e3), ("ventos", "Vento por pavimento (kN)", 1e3)):
        if getattr(p, nome):
            dados.append([rot, "; ".join(f"{v / esc:g}" for v in getattr(p, nome))])
    combos = "; ".join(n for n, _ in COMBINACOES_ELU if any(p.ventos) or p.vento or "w" not in n)
    historia = [_p("EstrutCALC — Memória de cálculo de pórtico plano", est.h1),
                _p(f"Pórtico: {p.nome} · Data: {date.today():%d/%m/%Y}", est.n), Spacer(1, 4), _p(AVISO, est.aviso),
                _p("1. Dados de entrada", est.h2), _tabela(dados, est),
                _p("2. Hipóteses e normas", est.h2),
                _p("Análise matricial linear de pórtico plano (barras de Euler-Bernoulli), seção bruta com Ecs, "
                   "nós rígidos. Combinações últimas normais (NBR 8681): " + combos + ". Vigas dimensionadas pela "
                   "envoltória (flexão e cisalhamento, Modelo I) e pilares pelo pilar-padrão com interação N-M, "
                   "conforme ABNT NBR 6118:2023. " + " ".join(calculo.avisos[:1]), est.n),
                _p("3. Envoltória de momentos", est.h2), Image(_figura_portico(calculo), width=16 * cm, height=11 * cm),
                _p("4. Resumo", est.h2)]
    linhas_v = [[_p(h, est.pequeno) for h in ("Viga", "Md+ (kN·m)", "Md− (kN·m)", "Vd (kN)", "As+ (cm²)", "As− (cm²)", "Asw/s (cm²/m)")]]
    for v in calculo.resumo_vigas:
        linhas_v.append([_p(str(x), est.pequeno) for x in (v["nome"], f"{v['md_pos'] / 1e3:.1f}", f"{v['md_neg'] / 1e3:.1f}",
                                                           f"{v['vd'] / 1e3:.1f}", f"{v['as_pos'] * 1e4:.2f}",
                                                           f"{v['as_neg'] * 1e4:.2f}", f"{v['asw_s'] * 1e4:.2f}")])
    t = Table(linhas_v)
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.3, colors.grey)]))
    historia += [t, Spacer(1, 6)]
    linhas_p = [[_p(h, est.pequeno) for h in ("Pilar", "Combinação governante", "Nd (kN)", "Armadura", "As (cm²)")]]
    for v in calculo.resumo_pilares:
        cfg = f"{2 * v['config'][1] + 2 * v['config'][2] - 4}φ{v['config'][0]:g}" if v["config"] else "—"
        linhas_p.append([_p(str(x), est.pequeno) for x in (v["nome"], v["combo"], f"{v['nd'] / 1e3:.0f}", cfg,
                                                           f"{v['as_adotada'] * 1e4:.2f}" if v["config"] else "—")])
    t2 = Table(linhas_p)
    t2.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.3, colors.grey)]))
    historia += [t2, _p("5. Verificações detalhadas", est.h2), *_blocos_checks(calculo.checks_por_grupo, est),
                 *_blocos_detalhamento(lambda: detalhar_portico(calculo), est), Spacer(1, 10), _p(AVISO, est.aviso)]
    if len(calculo.avisos) > 1:
        historia += [_p("Avisos: " + " ".join(calculo.avisos[1:]), est.pequeno)]
    _salvar(historia, caminho_pdf, "Memória de cálculo de pórtico — EstrutCALC")


def _figura_aco(r: ResultadoAco) -> io.BytesIO:
    from matplotlib.patches import Rectangle
    fig = Figure(figsize=(7.2, 3.0), layout="constrained")
    p = r.perfil
    ax = fig.add_subplot(1, 2, 1)
    d, bf, tf, tw = (x * 1e3 for x in (p.d, p.bf, p.tf, p.tw))
    for ret in (Rectangle((-bf / 2, d / 2 - tf), bf, tf), Rectangle((-bf / 2, -d / 2), bf, tf),
                Rectangle((-tw / 2, -d / 2 + tf), tw, d - 2 * tf)):
        ret.set_facecolor("#9bbbe6")
        ret.set_edgecolor("#2f6fc4")
        ax.add_patch(ret)
    ax.set_xlim(-bf * 0.7, bf * 0.7)
    ax.set_ylim(-d * 0.6, d * 0.6)
    ax.set_aspect("equal")
    ax.set_title(f"Perfil I {d:g}×{bf:g}×{tf:g}×{tw:g} mm", fontsize=8)
    desenhar_utilizacao(fig.add_subplot(1, 2, 2), r.utilizacao)
    return _png(fig)


def gerar_memoria_aco(calculo: ResultadoAco, caminho_pdf: str) -> None:
    est = _estilos()
    b = calculo.barra
    dados = [["Perfil I d × bf × tf × tw (mm)", f"{b.d * 1e3:g} × {b.bf * 1e3:g} × {b.tf * 1e3:g} × {b.tw * 1e3:g}"],
             ["Tipo", "laminado (raios ignorados)" if b.laminado else "soldado"],
             ["Aço", f"{b.aco_nome}: fy = {b.fy_MPa:g} MPa, fu = {b.fu_MPa:g} MPa"],
             ["Esforços de cálculo Nsd / Mx / My / Vsd (kN, kN·m, kN)",
              f"{b.nsd / 1e3:g} / {b.mx_sd / 1e3:g} / {b.my_sd / 1e3:g} / {b.vsd / 1e3:g}"],
             ["KL x / y / torção; Lb; Cb (m)", f"{b.klx:g} / {b.kly:g} / {b.klz:g}; {b.lb:g}; {b.cb:g}"]]
    veredito = "ATENDE a todas as verificações." if calculo.ok else "NÃO ATENDE: ver verificações marcadas."
    historia = [_p("EstrutCALC — Memória de cálculo de barra de aço", est.h1),
                _p(f"Barra: {b.nome} · Data: {date.today():%d/%m/%Y}", est.n), Spacer(1, 4), _p(AVISO, est.aviso),
                _p("1. Dados de entrada", est.h2), _tabela(dados, est),
                _p("2. Hipóteses e normas", est.h2),
                _p("Método dos estados limites, perfil I duplamente simétrico, γa1 = 1,10 e γa2 = 1,35. Formulação da "
                   "ABNT NBR 8800 conforme a edição de 2008; os limites e coeficientes devem ser conferidos contra a "
                   "edição 2024, cujo texto não foi acessado na elaboração deste módulo. Perfis laminados têm os "
                   "raios de concordância ignorados. Alma esbelta na flexão (anexo H) não é coberta.", est.n),
                _p("3. Aproveitamento", est.h2), Image(_figura_aco(calculo), width=16 * cm, height=6.7 * cm),
                _p(veredito, est.n), _p("4. Verificações", est.h2), *_blocos_checks(calculo.checks_por_grupo, est),
                Spacer(1, 10), _p(AVISO, est.aviso)]
    _salvar(historia, caminho_pdf, "Memória de cálculo de barra de aço — EstrutCALC")


def _figura_madeira(r: ResultadoMadeira) -> io.BytesIO:
    from matplotlib.patches import Rectangle
    fig = Figure(figsize=(7.2, 3.0), layout="constrained")
    ax = fig.add_subplot(1, 2, 1)
    b, h = r.secao.b * 100, r.secao.h * 100
    ax.add_patch(Rectangle((-b / 2, -h / 2), b, h, facecolor="#d9b382", edgecolor="#8a5a2b"))
    ax.set_xlim(-max(b, h) * 0.7, max(b, h) * 0.7)
    ax.set_ylim(-max(b, h) * 0.7, max(b, h) * 0.7)
    ax.set_aspect("equal")
    ax.set_title(f"Seção {b:g}×{h:g} cm (kmod = {r.kmod:.2f})", fontsize=8)
    desenhar_utilizacao(fig.add_subplot(1, 2, 2), r.utilizacao)
    return _png(fig)


def gerar_memoria_madeira(calculo: ResultadoMadeira, caminho_pdf: str) -> None:
    est = _estilos()
    b = calculo.barra
    dados = [["Seção b × h (cm)", f"{b.b * 100:g} × {b.h * 100:g}"],
             ["Classe e propriedades", f"{b.classe_nome}: fc0,k = {b.fc0k_MPa:g}, ft0,k = {b.ft0k_MPa:g}, "
                                       f"fv0,k = {b.fv0k_MPa:g}, Ec0,m = {b.ec0m_MPa:g} MPa"],
             ["Carregamento / umidade / kmod", f"{b.carregamento} / classe {b.umidade} / {calculo.kmod:.2f}"],
             ["Esforços Nd / Mx / My / Vd (kN, kN·m, kN)",
              f"{b.nd / 1e3:g} / {b.mx / 1e3:g} / {b.my / 1e3:g} / {b.vd / 1e3:g}"],
             ["Comprimentos de flambagem L0x / L0y (m)", f"{b.l0x:g} / {b.l0y:g}"]]
    veredito = "ATENDE a todas as verificações." if calculo.ok else "NÃO ATENDE: ver verificações marcadas."
    historia = [_p("EstrutCALC — Memória de cálculo de peça de madeira", est.h1),
                _p(f"Peça: {b.nome} · Data: {date.today():%d/%m/%Y}", est.n), Spacer(1, 4), _p(AVISO, est.aviso),
                _p("1. Dados de entrada", est.h2), _tabela(dados, est),
                _p("2. Hipóteses e normas — ATENÇÃO", est.h2),
                _p("Cada verificação indica a edição de origem. Da ABNT NBR 7190-1:2022 foram confirmados: "
                   "kmod = kmod,1·kmod,2 (sem kmod,3; 0,70 para longa duração e umidade classe 1), kM = 0,7, "
                   "γg = 1,4, γq = 1,5 para sobrecarga, ψ2 = 0,3 e fmd = fc0d. Os demais valores (γw, kmod,1 e kmod,2 "
                   "restantes, classes de resistência, estabilidade de peças medianamente esbeltas, cisalhamento e "
                   "limite de flecha) seguem a ABNT NBR 7190:1997, que está cancelada, e devem ser conferidos contra "
                   "a 7190-1:2022, que mudou as equações de estabilidade. Peças com λ > 80 não são verificadas.",
                   est.n),
                _p("3. Aproveitamento", est.h2), Image(_figura_madeira(calculo), width=16 * cm, height=6.7 * cm),
                _p(veredito, est.n), _p("4. Verificações", est.h2), *_blocos_checks(calculo.checks_por_grupo, est),
                Spacer(1, 10), _p(AVISO, est.aviso)]
    _salvar(historia, caminho_pdf, "Memória de cálculo de peça de madeira — EstrutCALC")


def _figura_alvenaria(r: ResultadoAlvenaria) -> io.BytesIO:
    from matplotlib.patches import Rectangle
    fig = Figure(figsize=(7.2, 3.0), layout="constrained")
    p = r.parede
    ax = fig.add_subplot(1, 2, 1)
    ax.add_patch(Rectangle((0, 0), p.L, p.h, facecolor="#e2b9a0", edgecolor="#8a4b2b"))
    ax.set_xlim(-0.2, p.L + 0.2)
    ax.set_ylim(-0.2, p.h + 0.2)
    ax.set_aspect("equal")
    ax.set_title(f"Parede {p.L:g} × {p.h:g} m, t = {p.t * 100:g} cm", fontsize=8)
    desenhar_utilizacao(fig.add_subplot(1, 2, 2), r.utilizacao or {"(sem esforços)": 0.0})
    return _png(fig)


def gerar_memoria_alvenaria(calculo: ResultadoAlvenaria, caminho_pdf: str) -> None:
    est = _estilos()
    p = calculo.parede
    dados = [["Parede L × t × h (m, cm, m)", f"{p.L:g} × {p.t * 100:g} × {p.h:g}; topo {p.topo}"],
             ["Tipo", "armada (d = %g m, fyk = %g MPa)" % (p.d, p.fyk_MPa) if p.armada else "não armada"],
             ["Unidade / argamassamento", f"{p.material} / {p.argamassamento}"],
             ["fbk / fpk informado (MPa)", f"{p.fbk_MPa:g} / {p.fpk_MPa:g}"],
             ["Esforços Nd / Md / Vd (kN, kN·m, kN)", f"{p.nd / 1e3:g} / {p.md / 1e3:g} / {p.vd / 1e3:g}"]]
    veredito = "ATENDE a todas as verificações." if calculo.ok else "NÃO ATENDE: ver verificações marcadas."
    historia = [_p("EstrutCALC — Memória de cálculo de parede de alvenaria estrutural", est.h1),
                _p(f"Parede: {p.nome} · Data: {date.today():%d/%m/%Y}", est.n), Spacer(1, 4), _p(AVISO, est.aviso),
                _p("1. Dados de entrada", est.h2), _tabela(dados, est),
                _p("2. Hipóteses e normas — ATENÇÃO", est.h2),
                _p("Parede retangular de blocos, ABNT NBR 16868-1:2020. O texto da norma não foi acessado: as "
                   "verificações trazem a etiqueta '(confirmado)' para o que foi conferido em fonte aberta que aplica a "
                   "norma (fk = 0,70·fpk, γm = 2,0, flexo-compressão no estádio III, tabela fbk → fpk) e "
                   "'(de memória; conferir)' para o restante (redutor de esbeltez, limite λ ≤ 24, cisalhamento, "
                   "tensões da parede não armada). Nível de grauteamento e abas não são considerados.", est.n),
                _p("3. Aproveitamento", est.h2), Image(_figura_alvenaria(calculo), width=16 * cm, height=6.7 * cm),
                _p(veredito, est.n), _p("4. Verificações", est.h2), *_blocos_checks(calculo.checks_por_grupo, est),
                Spacer(1, 10), _p(AVISO, est.aviso)]
    _salvar(historia, caminho_pdf, "Memória de cálculo de parede de alvenaria — EstrutCALC")


def _figura_sapata(r: ResultadoSapata) -> io.BytesIO:
    fig = Figure(figsize=(7.2, 3.2), layout="constrained")
    desenhar_planta(fig.add_subplot(1, 2, 1), r)
    desenhar_utilizacao(fig.add_subplot(1, 2, 2), r.utilizacao or {"(sem verificações)": 0.0})
    return _png(fig)


def gerar_memoria_sapata(calculo: ResultadoSapata, caminho_pdf: str) -> None:
    est = _estilos()
    sp = calculo.sapata
    dados = [["Pilar ap × bp (cm)", f"{sp.ap * 100:g} × {sp.bp * 100:g}"],
             ["Cargas Nk / Mkx / Mky (kN, kN·m)", f"{sp.nk / 1e3:g} / {sp.mkx / 1e3:g} / {sp.mky / 1e3:g}"],
             ["Horizontais Hkx / Hky (kN)", f"{sp.hkx / 1e3:g} / {sp.hky / 1e3:g}"],
             ["Solo: σadm (MPa), prof. (m), γ (kN/m³)", f"{sp.sigma_adm_MPa:g}, {sp.prof:g}, {sp.gamma_solo / 1e3:g}"],
             ["Materiais", f"fck = {sp.fck_MPa:g} MPa; fyk = {sp.fyk_MPa:g} MPa; cobrimento {sp.cobrimento * 100:g} cm; "
                           f"γf = {sp.gamma_f:g}"],
             ["Sapata adotada A × B × h (cm)", f"{calculo.A * 100:g} × {calculo.B * 100:g} × {calculo.h * 100:g}"],
             ["Armadura calculada", f"N1: {calculo.armadura_x['n']} φ {calculo.armadura_x['bitola_mm']:g} c/ "
                          f"{calculo.armadura_x['espac'] * 100:.1f} cm; N2: {calculo.armadura_y['n']} φ "
                          f"{calculo.armadura_y['bitola_mm']:g} c/ {calculo.armadura_y['espac'] * 100:.1f} cm"]]
    veredito = "ATENDE a todas as verificações." if calculo.ok else "NÃO ATENDE: ver verificações marcadas."
    historia = [_p("EstrutCALC — Memória de cálculo de sapata isolada", est.h1),
                _p(f"Sapata: {sp.nome} · Data: {date.today():%d/%m/%Y}", est.n), Spacer(1, 4), _p(AVISO, est.aviso),
                _p("1. Dados de entrada", est.h2), _tabela(dados, est),
                _p("2. Hipóteses e normas — ATENÇÃO", est.h2),
                _p("Sapata isolada de concreto armado, ABNT NBR 6122 e NBR 6118. Os textos das normas não foram "
                   "acessados: todas as verificações trazem a etiqueta '(de memória; conferir)'. Sapata rígida pelo "
                   "método das bielas; flexível por flexão na seção a 0,15·ap da face do pilar e punção. Tensões "
                   "lineares, com contato parcial triangular só para excentricidade em uma direção. Peso próprio e do "
                   "solo sobre a sapata somados a Nk. Armadura com momento: Nd equivalente = γf·σmax·A·B (conservador).",
                   est.n),
                _p("3. Planta e aproveitamento", est.h2), Image(_figura_sapata(calculo), width=16 * cm, height=7.1 * cm),
                _p(veredito, est.n), _p("4. Verificações", est.h2), *_blocos_checks(calculo.checks_por_grupo, est),
                *_blocos_detalhamento(lambda: elemento_sapata(calculo), est), Spacer(1, 10), _p(AVISO, est.aviso)]
    _salvar(historia, caminho_pdf, "Memória de cálculo de sapata isolada — EstrutCALC")


def gerar_memoria_fundacao(titulo: str, dados: dict, calculo, caminho_pdf: str, desenhar, obter_elemento) -> None:
    """Memória de uma fundação da fase 2: dados (SI), figura, verificações e quadro de ferros."""
    est = _estilos()
    nome = dados.get("nome", titulo)
    linhas = [[k, f"{v:g}" if isinstance(v, float) else str(v)] for k, v in dados.items() if k != "nome"]
    fig = Figure(figsize=(7.2, 3.2), layout="constrained")
    desenhar(fig, calculo)
    veredito = "ATENDE a todas as verificações." if calculo.ok else "NÃO ATENDE: ver verificações marcadas."
    historia = [_p(f"EstrutCALC — Memória de cálculo de {titulo}", est.h1),
                _p(f"Elemento: {nome} · Data: {date.today():%d/%m/%Y}", est.n), Spacer(1, 4), _p(AVISO, est.aviso),
                _p("1. Dados de entrada (SI: m, N, N·m, Pa; fck e fyk em MPa)", est.h2), _tabela(linhas, est),
                _p("2. Hipóteses e normas — ATENÇÃO", est.h2),
                _p("ABNT NBR 6122 e NBR 6118. Os textos das normas não foram acessados: todas as verificações trazem a etiqueta "
                   "'(de memória; conferir)'. Reações de estacas, coeficiente de reação do solo, ângulo de atrito, coesão e cargas "
                   "admissíveis são dados informados pelo usuário e não são calculados aqui.", est.n),
                _p("3. Desenho e aproveitamento", est.h2), Image(_png(fig), width=16 * cm, height=7.1 * cm),
                _p(veredito, est.n), _p("4. Verificações", est.h2), *_blocos_checks(calculo.checks_por_grupo, est),
                *_blocos_detalhamento(lambda: obter_elemento(calculo), est), Spacer(1, 10), _p(AVISO, est.aviso)]
    _salvar(historia, caminho_pdf, f"Memória de cálculo de {titulo} — EstrutCALC")

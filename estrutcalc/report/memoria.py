"""Memória de cálculo em PDF (ReportLab). Cada verificação mostra fórmula, valores, resultado e item da norma."""
import io
import math
import os
from datetime import date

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
from estrutcalc.io.projeto import Projeto
from xml.sax.saxutils import escape

_FONTE = "DejaVuSans"


def _registrar_fontes():
    if _FONTE in pdfmetrics.getRegisteredFontNames():
        return
    pasta = os.path.join(os.path.dirname(matplotlib.__file__), "mpl-data", "fonts", "ttf")
    pdfmetrics.registerFont(TTFont(_FONTE, os.path.join(pasta, "DejaVuSans.ttf")))
    pdfmetrics.registerFont(TTFont(_FONTE + "-Bold", os.path.join(pasta, "DejaVuSans-Bold.ttf")))
    pdfmetrics.registerFontFamily(_FONTE, normal=_FONTE, bold=_FONTE + "-Bold")


def _valor(c) -> str:
    r = c.resultado
    if isinstance(r, float) and math.isnan(r):
        return "—"
    if c.unidade == "m²":
        return f"{r * 1e4:.2f} cm²"
    if c.unidade == "m²/m":
        return f"{r * 1e4:.2f} cm²/m"
    if c.unidade == "N":
        return f"{r / 1e3:.1f} kN"
    if c.unidade == "m":
        return f"{r * 1000:.2f} mm"
    return f"{r:.3f} {c.unidade}".strip()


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
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150)
    buf.seek(0)
    return buf


def gerar_memoria(projeto: Projeto, calculo: ResultadoCalculo, caminho_pdf: str) -> None:
    _registrar_fontes()
    base = getSampleStyleSheet()
    n = ParagraphStyle("n", parent=base["Normal"], fontName=_FONTE, fontSize=9, leading=12)
    pequeno = ParagraphStyle("p", parent=n, fontSize=7.5, leading=10, textColor=colors.HexColor("#444444"))
    h1 = ParagraphStyle("h1", parent=n, fontName=_FONTE + "-Bold", fontSize=16, leading=20, spaceAfter=6)
    h2 = ParagraphStyle("h2", parent=n, fontName=_FONTE + "-Bold", fontSize=11, leading=14, spaceBefore=10, spaceAfter=4)
    aviso = ParagraphStyle("a", parent=n, fontName=_FONTE + "-Bold", fontSize=8, textColor=colors.HexColor("#8a1f11"))

    def P(t, e=n):
        return Paragraph(escape(t), e)

    v, s = projeto.viga, projeto.secao
    xs = sorted(a.x for a in v.apoios)
    vaos = "; ".join(f"{b - a:g}" for a, b in zip(xs, xs[1:]))
    historia = [P("EstrutCALC — Memória de cálculo", h1),
                P(f"Projeto: {projeto.nome} · Data: {date.today():%d/%m/%Y}"), Spacer(1, 4), P(AVISO, aviso),
                P("1. Dados de entrada", h2)]
    dados = [["Vãos (m)", vaos], ["Balanço à direita (m)", f"{v.comprimento - xs[-1]:g}"],
             ["Apoio inicial", min(v.apoios, key=lambda a: a.x).tipo],
             ["Seção b × h (cm)", f"{s['b'] * 100:g} × {s['h'] * 100:g}"],
             ["Altura útil d estimada (cm)", f"{s['d'] * 100:.1f}"],
             ["Classe de agressividade / cobrimento (cm)", f"{s.get('classe', '')} / {s.get('cobrimento', 0) * 100:g}"],
             ["Concreto fck (MPa)", f"{projeto.fck_MPa:g}"], ["Aço", projeto.aco],
             ["Carga permanente g (kN/m)", f"{projeto.cargas_g / 1e3:g}"],
             ["Carga variável q (kN/m)", f"{projeto.cargas_q / 1e3:g}"]]
    t = Table([[P(a), P(b)] for a, b in dados], colWidths=[8 * cm, 8 * cm])
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.3, colors.grey)]))
    historia += [t, P("2. Hipóteses e normas", h2),
                 P("Concreto armado conforme ABNT NBR 6118:2023; combinações de ações conforme ABNT NBR 8681 "
                   "(γg = γq = 1,4 no ELU; ψ2 = 0,3 na combinação quase permanente). Análise elástica linear "
                   "por elementos de barra (Euler-Bernoulli), com EI = Ecs·b·h³/12 (seção bruta). "
                   "Flexão pelo diagrama retangular simplificado; cisalhamento pelo Modelo I (θ = 45°)."),
                 P("3. Esforços e diagramas", h2),
                 P(f"Momento positivo máximo Md = {calculo.md_pos / 1e3:.2f} kN·m · "
                   f"momento negativo máximo Md = {calculo.md_neg / 1e3:.2f} kN·m · "
                   f"cortante máximo Vd = {calculo.vd / 1e3:.2f} kN"),
                 Image(_figura_diagramas(calculo), width=16 * cm, height=13.8 * cm)]
    historia.append(P("4. Verificações e dimensionamento", h2))
    for titulo, checks in calculo.checks_por_grupo.items():
        historia.append(P(titulo, ParagraphStyle("g", parent=h2, fontSize=10)))
        for c in checks:
            marca = "" if c.ok is None else ("OK · " if c.ok else "NÃO ATENDE · ")
            vals = ", ".join(f"{k} = {x:.4g}" for k, x in c.valores.items())
            historia.append(P(f"{marca}{c.nome}: {_valor(c)}"))
            historia.append(P(f"{c.formula}" + (f" · {vals}" if vals else "") + f" · {c.item_norma}", pequeno))
            if c.mensagem:
                historia.append(P(c.mensagem, aviso))
            historia.append(Spacer(1, 3))
    historia += [Spacer(1, 10), P(AVISO, aviso)]

    def rodape(canvas, doc):
        canvas.setFont(_FONTE, 7)
        canvas.drawString(2 * cm, 1.2 * cm, "EstrutCALC · " + AVISO)
        canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"Página {doc.page}")

    SimpleDocTemplate(caminho_pdf, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=2 * cm,
                      bottomMargin=2 * cm, title="Memória de cálculo — EstrutCALC").build(
        historia, onFirstPage=rodape, onLaterPages=rodape)

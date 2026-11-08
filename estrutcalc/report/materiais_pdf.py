"""Lista de materiais em PDF (ReportLab): aço por bitola, concreto e fôrma, com o quadro de ferros de cada elemento."""
from datetime import date

from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.platypus import Spacer, Table, TableStyle

from estrutcalc.core.calculo import AVISO
from estrutcalc.core.materiais import ListaMateriais
from estrutcalc.report.memoria import _estilos, _p, _salvar


def _tabela(linhas: list[list[str]], larguras, est) -> Table:
    t = Table([[_p(c, est.n) for c in lin] for lin in linhas], colWidths=larguras, repeatRows=1)
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.3, colors.grey), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eeeeee"))]))
    return t


def gerar_materiais_pdf(lista: ListaMateriais, caminho_pdf: str) -> None:
    est = _estilos()
    h = [_p("EstrutCALC — Lista de materiais", est.h1), _p(f"Data: {date.today():%d/%m/%Y}", est.n), Spacer(1, 4),
         _p(AVISO, est.aviso), _p("1. Resumo do aço por bitola", est.h2)]
    por = lista.aco_por_bitola()
    linhas = [["φ (mm)", "Aço (kg)"]] + [[f"{b:g}", f"{kg:.1f}"] for b, kg in por.items()]
    linhas += [["Total sem perda", f"{lista.aco_total():.1f}"],
               [f"Total com perda de {lista.perda * 100:g} %", f"{lista.aco_total_com_perda():.1f}"]]
    h.append(_tabela(linhas, [8 * cm, 4 * cm], est))
    h.append(_p("2. Concreto e fôrma", est.h2))
    linhas = [["Elemento", "Tipo", "Concreto (m³)", "Fôrma (m²)", "Aço (kg)"]]
    for e in lista.elementos:
        linhas.append([e.nome, e.tipo, f"{e.concreto_m3:.3f}", f"{e.forma_m2:.2f}", f"{e.peso_aco:.1f}"])
    linhas.append(["Total", "", f"{lista.concreto_total():.3f}", f"{lista.forma_total():.2f}", f"{lista.aco_total():.1f}"])
    h.append(_tabela(linhas, [4.6 * cm, 2.4 * cm, 3 * cm, 3 * cm, 3 * cm], est))
    h.append(_p("3. Quadro de ferros por elemento", est.h2))
    for e in lista.elementos:
        h.append(_p(f"{e.nome} ({e.tipo})", est.h3))
        q = [["Pos.", "φ (mm)", "Qtd.", "C. unit. (m)", "C. total (m)", "Peso (kg)"]]
        q += [[x["pos"], f"{x['bitola_mm']:g}", str(x["n"]), f"{x['comp']:.2f}", f"{x['total']:.2f}", f"{x['peso']:.1f}"]
              for x in e.quadro()]
        h.append(_tabela(q, [2 * cm, 2.4 * cm, 2 * cm, 3.2 * cm, 3.2 * cm, 2.6 * cm], est))
    avisos = lista.avisos()
    if avisos:
        h.append(_p("4. Avisos", est.h2))
        h += [_p(a, est.aviso) for a in avisos]
    h += [Spacer(1, 10), _p("Pesos: 0,00617·φ² kg/m. Fôrma: área de contato sem desconto de interseções. " + AVISO, est.pequeno)]
    _salvar(h, caminho_pdf, "Lista de materiais — EstrutCALC")

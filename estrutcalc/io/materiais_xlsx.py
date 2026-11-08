"""Lista de materiais em Excel (openpyxl), com fórmulas somando as linhas (editar um valor recalcula os totais)."""
import re

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font

from estrutcalc.core.ferro import PESO_LINEAR_K
from estrutcalc.core.materiais import ListaMateriais

_NEGRITO = Font(bold=True)


def _nome_aba(nome: str, usados: set) -> str:
    base = re.sub(r"[\[\]:*?/\\]", "-", nome).strip()[:28] or "Elemento"
    nome_final, i = base, 2
    while nome_final.lower() in usados:
        nome_final = f"{base[:25]}-{i}"
        i += 1
    usados.add(nome_final.lower())
    return nome_final


def exportar_materiais_xlsx(lista: ListaMateriais, caminho: str) -> None:
    wb = Workbook()
    resumo = wb.active
    resumo.title = "Resumo"
    usados = {"resumo", "concreto e fôrma"}
    abas = []
    for e in lista.elementos:
        ws = wb.create_sheet(_nome_aba(e.nome, usados))
        ws.append([f"{e.nome} ({e.tipo}) — quadro de ferros"])
        ws["A1"].font = _NEGRITO
        ws.append(["Pos.", "φ (mm)", "Qtd.", "C. unit. (m)", "C. total (m)", "Peso (kg)"])
        for c in ws[2]:
            c.font = _NEGRITO
        for i, f in enumerate(e.ferros, start=3):
            ws.append([f.pos, f.bitola_mm, f.n, round(f.comp, 4), f"=C{i}*D{i}", f"=E{i}*{PESO_LINEAR_K}*B{i}^2"])
        fim = 2 + len(e.ferros)
        ws.append(["Total", None, None, None, None, f"=SUM(F3:F{max(fim, 3)})" if e.ferros else 0])
        ws.cell(row=fim + 1, column=1).font = _NEGRITO
        ws.column_dimensions["A"].width = 10
        for col in "BCDEF":
            ws.column_dimensions[col].width = 14
        abas.append((ws.title, fim))

    resumo.append(["Lista de materiais — EstrutCALC"])
    resumo["A1"].font = Font(bold=True, size=13)
    resumo.append([])
    resumo.append(["φ (mm)", "Aço (kg), sem perda"])
    for c in resumo[3]:
        c.font = _NEGRITO
    bitolas = list(lista.aco_por_bitola())
    for i, b in enumerate(bitolas, start=4):
        partes = [f"SUMIF('{t}'!$B$3:$B${max(fim, 3)},A{i},'{t}'!$F$3:$F${max(fim, 3)})" for t, fim in abas]
        resumo.append([b, "=" + "+".join(partes) if partes else 0])
    ult = 3 + len(bitolas)
    resumo.append([])
    r0 = ult + 2
    resumo.cell(row=r0, column=1, value="Aço total sem perda (kg)")
    resumo.cell(row=r0, column=2, value=f"=SUM(B4:B{ult})" if bitolas else 0)
    resumo.cell(row=r0 + 1, column=1, value="Perda (editável)")
    resumo.cell(row=r0 + 1, column=2, value=lista.perda).number_format = "0%"
    resumo.cell(row=r0 + 2, column=1, value="Aço total com perda (kg)")
    resumo.cell(row=r0 + 2, column=2, value=f"=B{r0}*(1+B{r0 + 1})")
    for r in (r0, r0 + 2):
        resumo.cell(row=r, column=1).font = _NEGRITO
        resumo.cell(row=r, column=2).font = _NEGRITO
    resumo.column_dimensions["A"].width = 30
    resumo.column_dimensions["B"].width = 22
    for linha in lista.avisos():
        resumo.append([f"Aviso: {linha}"])

    cf = wb.create_sheet("Concreto e fôrma")
    cf.append(["Elemento", "Tipo", "Concreto (m³)", "Fôrma (m²)", "Aço (kg), sem perda"])
    for c in cf[1]:
        c.font = _NEGRITO
        c.alignment = Alignment(wrap_text=True)
    for i, (e, (titulo, fim)) in enumerate(zip(lista.elementos, abas), start=2):
        cf.append([e.nome, e.tipo, round(e.concreto_m3, 4), round(e.forma_m2, 4),
                   f"='{titulo}'!F{fim + 1}"])
    n = 1 + len(lista.elementos)
    cf.append(["Total", None, f"=SUM(C2:C{max(n, 2)})" if n > 1 else 0, f"=SUM(D2:D{max(n, 2)})" if n > 1 else 0,
               f"=SUM(E2:E{max(n, 2)})" if n > 1 else 0])
    for c in cf[n + 1]:
        c.font = _NEGRITO
    cf.column_dimensions["A"].width = 24
    for col in "BCDE":
        cf.column_dimensions[col].width = 18
    wb.save(caminho)

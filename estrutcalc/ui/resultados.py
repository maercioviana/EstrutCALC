"""Formata os Checks em HTML para o painel de resultados."""
import html

from estrutcalc.design.check import Check, valor_formatado


def html_resultados(grupos: dict[str, list[Check]]) -> str:
    partes = []
    for titulo, checks in grupos.items():
        partes.append(f"<h3>{html.escape(titulo)}</h3>")
        for c in checks:
            marca = "" if c.ok is None else ("✔ " if c.ok else "✘ ")
            cor = "#c0392b" if c.ok is False else "inherit"
            vals = ", ".join(f"{html.escape(k)} = {v:.4g}" for k, v in c.valores.items())
            partes.append(
                f"<p style='color:{cor}'><b>{marca}{html.escape(c.nome)}:</b> {valor_formatado(c)}<br>"
                f"<small>{html.escape(c.formula)}"
                f"{' · ' + vals if vals else ''}<br><i>{html.escape(c.item_norma)}</i></small>"
                + (f"<br><b>{html.escape(c.mensagem)}</b>" if c.mensagem else "") + "</p>")
    return "".join(partes)


def html_erro(msg: str) -> str:
    return f"<p style='color:#c0392b'><b>Erro:</b> {html.escape(msg)}</p>"


def html_cargas(r) -> str:
    """Tabelas da descida de cargas (kN, kN/m, kN/m²)."""
    def tabela(titulo, cabecalho, linhas):
        cab = "".join(f"<th>{html.escape(c)}</th>" for c in cabecalho)
        corpo = "".join("<tr>" + "".join(f"<td>{html.escape(str(c))}</td>" for c in lin) + "</tr>" for lin in linhas)
        return f"<h3>{html.escape(titulo)}</h3><table border='1' cellspacing='0' cellpadding='3'><tr>{cab}</tr>{corpo}</table>"

    partes = [tabela("Lajes", ("Laje", "Área (m²)", "lx × ly (m)", "h (cm)", "g (kN/m²)", "q (kN/m²)"),
                     [(x.nome, f"{x.area:.2f}", f"{x.lx:.2f} × {x.ly:.2f}", f"{x.espessura * 100:.1f}",
                       f"{x.g_area:.2f}", f"{x.q_area:.2f}") for x in r.lajes]),
              tabela("Vigas", ("Viga", "L (m)", "b × h (cm)", "Apoios", "g (kN)", "q (kN)", "g (kN/m)", "q (kN/m)"),
                     [(v.nome, f"{v.comprimento:.2f}", f"{v.secao[0] * 100:.0f} × {v.secao[1] * 100:.0f}",
                       ", ".join(f"{n} @ {u:.2f}" for n, u in v.apoios), f"{v.g_total:.1f}", f"{v.q_total:.1f}",
                       f"{v.g_linear:.2f}", f"{v.q_linear:.2f}") for v in r.vigas]),
              tabela("Pilares (carga na base de cada trecho)", ("Pilar", "b × h (cm)", "Altura (m)", "Ng (kN)", "Nq (kN)",
                                                                  "Nk = g + q (kN)"),
                     [(x.nome, f"{x.secao[0] * 100:.0f} × {x.secao[1] * 100:.0f}", f"{x.altura:.2f}", f"{x.ng:.1f}",
                       f"{x.nq:.1f}", f"{x.ng + x.nq:.1f}") for x in r.pilares])]
    dif_g, dif_q = r.total_aplicado_g - r.total_descido_g, r.total_aplicado_q - r.total_descido_q
    partes.append(f"<h3>Equilíbrio</h3><p>Aplicado: g = {r.total_aplicado_g:.1f} kN, q = {r.total_aplicado_q:.1f} kN · "
                  f"na base dos pilares: g = {r.total_descido_g:.1f} kN, q = {r.total_descido_q:.1f} kN · "
                  f"diferença (cargas não transmitidas): g = {dif_g:.1f} kN, q = {dif_q:.1f} kN.</p>")
    if r.avisos:
        partes.append("<h3>Avisos</h3>" + "".join(f"<p style='color:#c0392b'>{html.escape(a)}</p>" for a in r.avisos))
    partes.append("<p><small>Método aproximado: lajes repartidas a 45° (áreas de influência), vigas por análise 1D com "
                  "apoios nos pilares (e em vigas principais), geometria pela caixa envolvente. Valores característicos.</small></p>")
    return "".join(partes)

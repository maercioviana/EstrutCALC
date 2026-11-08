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

"""Formata os Checks em HTML para o painel de resultados."""
import html
import math

from estrutcalc.design.check import Check


def _valor(c: Check) -> str:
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


def html_resultados(grupos: dict[str, list[Check]]) -> str:
    partes = []
    for titulo, checks in grupos.items():
        partes.append(f"<h3>{html.escape(titulo)}</h3>")
        for c in checks:
            marca = "" if c.ok is None else ("✔ " if c.ok else "✘ ")
            cor = "#c0392b" if c.ok is False else "inherit"
            vals = ", ".join(f"{html.escape(k)} = {v:.4g}" for k, v in c.valores.items())
            partes.append(
                f"<p style='color:{cor}'><b>{marca}{html.escape(c.nome)}:</b> {_valor(c)}<br>"
                f"<small>{html.escape(c.formula)}"
                f"{' · ' + vals if vals else ''}<br><i>{html.escape(c.item_norma)}</i></small>"
                + (f"<br><b>{html.escape(c.mensagem)}</b>" if c.mensagem else "") + "</p>")
    return "".join(partes)


def html_erro(msg: str) -> str:
    return f"<p style='color:#c0392b'><b>Erro:</b> {html.escape(msg)}</p>"

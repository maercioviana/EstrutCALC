"""Gera docs/Manual_EstrutCALC.pdf a partir de docs/manual.md (só com o Qt, sem dependência nova)."""
import os
import re
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6.QtCore import QMarginsF, QUrl
from PySide6.QtGui import QFont, QGuiApplication, QImage, QPageLayout, QPageSize, QPdfWriter, QTextDocument

DOCS = os.path.dirname(os.path.abspath(__file__))
LARGURA = 640                       # pontos lógicos (96 dpi) úteis numa página A4 com margens de 20 mm


def main():
    app = QGuiApplication.instance() or QGuiApplication(sys.argv)              # noqa: F841 - as fontes precisam dele
    saida = os.path.join(DOCS, "Manual_EstrutCALC.pdf")
    pdf = QPdfWriter(saida)
    pdf.setTitle("EstrutCALC: manual do usuário")
    pdf.setResolution(96)
    pdf.setPageLayout(QPageLayout(QPageSize(QPageSize.A4), QPageLayout.Portrait, QMarginsF(20, 18, 20, 18), QPageLayout.Millimeter))
    with open(os.path.join(DOCS, "manual.md"), encoding="utf-8") as f:
        texto = f.read()
    leitor = QTextDocument()
    leitor.setMarkdown(texto)

    def imagem(m):
        nome = m.group(1)
        img = QImage(os.path.join(DOCS, nome))
        if img.isNull():
            raise SystemExit(f"Imagem do manual não encontrada: {nome}")
        return f'<img src="{nome}" width="{min(LARGURA, img.width())}" />'
    doc = QTextDocument()
    doc.setBaseUrl(QUrl.fromLocalFile(DOCS + "/"))
    doc.setDefaultFont(QFont("Segoe UI", 10))
    html = re.sub(r"font-family:'[^']*'; font-size:[\d.]+pt;", "", leitor.toHtml(), count=1)
    html = html.replace("font-family:'monospace'", "font-family:'Consolas'")
    doc.setHtml(re.sub(r'<img src="([^"]+)"[^>]*/>', imagem, html))
    doc.setPageSize(pdf.pageLayout().paintRectPixels(96).size().toSizeF())
    doc.print_(pdf)
    print(saida, doc.pageCount(), "páginas")


if __name__ == "__main__":
    main()

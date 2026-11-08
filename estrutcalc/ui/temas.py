"""Temas claro e escuro (estilo Fusion + paleta)."""
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

COR_ICONE = {"claro": "#2b3a4a", "escuro": "#dfe6ee"}


def aplicar_tema(nome: str) -> None:
    app = QApplication.instance()
    app.setStyle("Fusion")
    p = QPalette()
    if nome == "escuro":
        fundo, base, texto, destaque = "#2b2f36", "#1f2329", "#e6e9ee", "#3b7dd8"
    else:
        fundo, base, texto, destaque = "#eef1f5", "#ffffff", "#1d232b", "#2f6fc4"
    p.setColor(QPalette.ColorRole.Window, QColor(fundo))
    p.setColor(QPalette.ColorRole.Base, QColor(base))
    p.setColor(QPalette.ColorRole.AlternateBase, QColor(fundo))
    p.setColor(QPalette.ColorRole.WindowText, QColor(texto))
    p.setColor(QPalette.ColorRole.Text, QColor(texto))
    p.setColor(QPalette.ColorRole.ButtonText, QColor(texto))
    p.setColor(QPalette.ColorRole.Button, QColor(fundo))
    p.setColor(QPalette.ColorRole.Highlight, QColor(destaque))
    p.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
    app.setPalette(p)

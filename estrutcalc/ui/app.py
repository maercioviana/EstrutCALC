import sys

from PySide6.QtWidgets import QApplication

from estrutcalc.ui.janela import JanelaPrincipal


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("EstrutCALC")
    janela = JanelaPrincipal()
    janela.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())

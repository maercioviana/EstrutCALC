import os
import sys
import tempfile


def autoteste(saida: str) -> int:
    """Verifica no executável empacotado: cálculo, IFC e DXF (ida e volta). Grava o resultado em `saida`."""
    try:
        from estrutcalc.core.calculo import calcular_projeto, projeto_padrao
        from estrutcalc.core.cena3d import cena_do_portico
        from estrutcalc.core.portico import Portico
        from estrutcalc.io.dxf import exportar_dxf, importar_dxf
        from estrutcalc.io.ifc import exportar_ifc, importar_ifc
        r = calcular_projeto(projeto_padrao())
        cena = cena_do_portico(Portico())
        with tempfile.TemporaryDirectory() as d:
            exportar_ifc(cena, os.path.join(d, "a.ifc"))
            n_ifc = len(importar_ifc(os.path.join(d, "a.ifc"))[0])
            exportar_dxf(cena, os.path.join(d, "a.dxf"))
            n_dxf = len(importar_dxf(os.path.join(d, "a.dxf"))[0])
        ok = n_ifc == len(cena) == n_dxf and r.md_pos > 0
        texto = f"{'OK' if ok else 'FALHA'} md_pos={r.md_pos:.1f} ifc={n_ifc} dxf={n_dxf} cena={len(cena)}"
    except Exception as e:  # noqa: BLE001 - o autoteste reporta qualquer falha do pacote
        ok, texto = False, f"FALHA {type(e).__name__}: {e}"
    with open(saida, "w", encoding="utf-8") as f:
        f.write(texto + "\n")
    return 0 if ok else 1


def main() -> int:
    if "--autoteste" in sys.argv:
        return autoteste(sys.argv[sys.argv.index("--autoteste") + 1])
    from PySide6.QtWidgets import QApplication

    from estrutcalc.ui.janela import JanelaPrincipal
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("EstrutCALC")
    janela = JanelaPrincipal()
    janela.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())

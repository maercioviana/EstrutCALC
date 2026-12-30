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
        from estrutcalc.core.calculo_sapata import calcular_sapata
        from estrutcalc.core.sapata import Sapata
        from estrutcalc.io.dxf_sapata import exportar_dxf_sapata
        from estrutcalc.report.prancha_pdf import gerar_prancha_pdf
        rs = calcular_sapata(Sapata())
        with tempfile.TemporaryDirectory() as d:
            exportar_dxf_sapata(rs, os.path.join(d, "s.dxf"))
            gerar_prancha_pdf(rs, os.path.join(d, "s.pdf"))
            prancha = os.path.getsize(os.path.join(d, "s.dxf")) > 0 and os.path.getsize(os.path.join(d, "s.pdf")) > 0
        from estrutcalc.core.calculo_laje import calcular_laje
        from estrutcalc.core.calculo_pilar import calcular_pilar
        from estrutcalc.core.detalhe_laje import detalhar_laje
        from estrutcalc.core.detalhe_pilar import detalhar_pilar
        from estrutcalc.core.detalhe_viga import detalhar_viga_resultado
        from estrutcalc.core.elemento_sapata import elemento_sapata
        from estrutcalc.core.laje import Laje
        from estrutcalc.core.materiais import lista_de
        from estrutcalc.core.pilar import Pilar
        from estrutcalc.io.materiais_xlsx import exportar_materiais_xlsx
        from estrutcalc.report.materiais_pdf import gerar_materiais_pdf
        proj = projeto_padrao()
        from estrutcalc.ui.janela_fundacoes import TIPOS
        from estrutcalc.cad.dxf_io import exportar_dxf, importar_dxf
        from estrutcalc.cad.modelo import Desenho
        cad = Desenho()
        cad.retangulo((0, 0), (4, 3))
        cad.circulo((2, 1.5), 1.0)
        cad.copiar([1], 5, 0)
        with tempfile.TemporaryDirectory() as d:
            exportar_dxf(cad, os.path.join(d, "c.dxf"))
            n_cad = len(importar_dxf(os.path.join(d, "c.dxf"))[0].entidades)
        from estrutcalc.core.edificio_calculo import calcular_edificio
        from estrutcalc.core.pavimento import gerar_grade
        ed_res = calcular_edificio(gerar_grade([4.0], [4.0], n_pavimentos=2))
        extras = [t.elemento(t.calcular(t.classe())) for t in TIPOS.values()]
        from estrutcalc.cad.base import abrir_base
        from estrutcalc.core import modelo_estrutural as me
        from estrutcalc.core.pavimento import adicionar_laje, adicionar_viga
        m = me.Modelo()
        nomes = [me.adicionar_pilar(m, 0, x, y, 0.2, 0.3).nome for x, y in ((0, 0), (4, 0), (4, 3), (0, 3))]
        for a, b in zip(nomes, nomes[1:] + nomes[:1]):
            adicionar_viga(m.planta(0), a, b)
        adicionar_laje(m.planta(0), 0, 0, 4, 3)
        lancado = len(me.calcular(m).elementos)
        with tempfile.TemporaryDirectory() as d:
            exportar_dxf(cad, os.path.join(d, "b.dxf"))
            n_base = len(abrir_base(os.path.join(d, "b.dxf"))[0].entidades)
        lista = lista_de([detalhar_viga_resultado(proj, r), detalhar_pilar(calcular_pilar(Pilar())),
                          detalhar_laje(calcular_laje(Laje())), elemento_sapata(rs), *extras])
        with tempfile.TemporaryDirectory() as d:
            exportar_materiais_xlsx(lista, os.path.join(d, "m.xlsx"))
            gerar_materiais_pdf(lista, os.path.join(d, "m.pdf"))
            materiais = os.path.getsize(os.path.join(d, "m.xlsx")) > 0 and os.path.getsize(os.path.join(d, "m.pdf")) > 0
        ok = n_ifc == len(cena) == n_dxf and r.md_pos > 0 and rs.ok and prancha and materiais and ed_res.ok and n_cad == 3 and n_base == 3 and lancado == 9
        texto = (f"{'OK' if ok else 'FALHA'} md_pos={r.md_pos:.1f} ifc={n_ifc} dxf={n_dxf} cena={len(cena)} "
                 f"sapata={rs.A:g}x{rs.B:g} aco={lista.aco_total():.1f}kg edificio={len(ed_res.elementos)} cad={n_cad} lancamento={lancado} base={n_base}")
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
    janela.restaurar_guia()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())

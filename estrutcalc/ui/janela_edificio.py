"""Mixin da janela: aba Edifício (pavimento tipo, soma de pavimentos, isométrica e fundações sugeridas)."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QFileDialog

from estrutcalc.core.desenho_pavimento import desenhar_isometrica, desenhar_planta
from estrutcalc.core.edificio_calculo import calcular_edificio, elementos_detalhados
from estrutcalc.ui.painel_edificio import PainelEdificio


def _desenho_memoria(fig, res) -> None:
    if _pavimentos_iguais(res):
        desenhar_planta(fig.add_subplot(1, 2, 1), res.edificio)
        desenhar_isometrica(fig.add_subplot(1, 2, 2, projection="3d"), res.edificio, res, True)
        return
    n = len(res.plantas)                        # pavimentos diferentes: uma planta de cada (a isométrica só vale para o pavimento tipo)
    colunas = min(n, 3)
    for i, planta in enumerate(res.plantas):
        ax = fig.add_subplot((n + colunas - 1) // colunas, colunas, i + 1)
        desenhar_planta(ax, planta)
        ax.set_title(f"Pavimento {i + 1}", fontsize=8)


def _pavimentos_iguais(res) -> bool:
    return all((p.pilares, p.vigas, p.lajes) == (res.edificio.pilares, res.edificio.vigas, res.edificio.lajes) for p in res.plantas)


class EdificioMixin:
    def _criar_aba_edificio(self):
        self.painel_edificio = PainelEdificio()
        self.painel_edificio.calcular_pedido.connect(self.calcular_edificio_ui)
        self.painel_edificio.elemento_selecionado.connect(self.detalhar_elemento_edificio)
        self.abas.addTab(self.painel_edificio, "Edifício")
        self.resultado_edificio = None

    def calcular_edificio_ui(self):
        self.resultado_edificio = None
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            r = calcular_edificio(self.painel_edificio.ler())
        except ValueError as e:
            QApplication.restoreOverrideCursor()
            self.mostrar_erro(str(e))
            return None
        QApplication.restoreOverrideCursor()
        self.resultado_edificio = r
        self.ligar_barras()
        self.painel_edificio.definir_resultado(r)
        from estrutcalc.ui.resultados import html_resultados
        self.painel_resultados.setHtml(html_resultados(r.checks_por_grupo))
        n_ok = sum(e.ok for e in r.elementos)
        self.statusBar().showMessage(f"Edifício calculado: {n_ok}/{len(r.elementos)} elementos atendem; {len(r.fundacoes)} fundação(ões) sugerida(s).", 8000)
        return r

    def detalhar_elemento_edificio(self, nome: str):
        """Mostra as verificações do elemento (ou da fundação) escolhido na tabela de resultados."""
        r = self.resultado_edificio
        if r is None:
            return
        from estrutcalc.ui.resultados import html_resultados
        if nome.startswith("fund:"):
            f = r.fundacoes[int(nome[5:])]
            grupos = f.resultado.checks_por_grupo if f.resultado is not None else {}
            self.painel_resultados.setHtml(html_resultados(grupos) if grupos else f"<p>{f.tipo}: {f.descricao}. {f.obs}</p>")
            return
        e = next((e for e in r.elementos if e.nome == nome), None)
        if e is not None and e.resultado is not None:
            self.painel_resultados.setHtml(html_resultados(e.resultado.checks_por_grupo))

    def _resultado_edificio_ou_calcula(self):
        if self.resultado_edificio is None:
            self.calcular_edificio_ui()
        return self.resultado_edificio

    def gerar_relatorio_edificio(self, caminho: str, resultado=None) -> bool:
        r = resultado or self._resultado_edificio_ou_calcula()
        if r is None:
            return False
        from estrutcalc.report.memoria import gerar_memoria_fundacao
        ed = r.edificio
        dados = {"nome": ed.nome, "Pavimentos": ed.n_pavimentos, "Pé-direito (m)": ed.pe_direito, "Pilares / vigas / lajes por pavimento":
                 f"{len(ed.pilares)} / {len(ed.vigas)} / {len(ed.lajes)}", "g adicional / q (kN/m²)": f"{ed.g_adicional:g} / {ed.q:g}",
                 "Cobertura: g / q (kN/m²)": f"{ed.g_cobertura:g} / {ed.q_cobertura:g}" if ed.cobertura else "sem cobertura diferenciada",
                 "Tensão admissível do solo (MPa)": ed.sigma_adm_MPa, "Estacas": f"sim, {ed.carga_adm_estaca:g} kN" if ed.usar_estacas else "não",
                 "fck (MPa) / classe": f"{ed.fck_MPa:g} / {ed.classe}", "Carga total aplicada g / q (kN)": f"{r.total_g:.0f} / {r.total_q:.0f}"}
        if resultado is not None:                       # lançamento: cada pavimento tem os próprios dados
            for chave in ("Pé-direito (m)", "Pilares / vigas / lajes por pavimento", "g adicional / q (kN/m²)", "Cobertura: g / q (kN/m²)"):
                del dados[chave]
            for i, p in enumerate(r.plantas, 1):
                dados[f"Pavimento {i}"] = (f"pé-direito {p.pe_direito:g} m; {len(p.pilares)} pilares, {len(p.vigas)} vigas, {len(p.lajes)} lajes; "
                                          f"g = {p.g_adicional:g}, q = {p.q:g} kN/m²")
        gerar_memoria_fundacao("edifício (pavimentos, cargas e fundações)", dados, r, caminho, _desenho_memoria, elementos_detalhados)
        self.statusBar().showMessage(f"Memória do edifício gerada em {caminho}", 6000)
        return True

    def exportar_isometrica(self, caminho: str) -> bool:
        """Salva a perspectiva isométrica (PNG, PDF ou SVG pela extensão), com a cor por aproveitamento se o edifício foi calculado."""
        from matplotlib.figure import Figure
        ed = self.painel_edificio.ler()
        if not ed.pilares:
            self.mostrar_erro("O edifício não tem pilares: gere a grade ou desenhe o pavimento antes de exportar.")
            return False
        fig = Figure(figsize=(8, 7), layout="constrained")
        desenhar_isometrica(fig.add_subplot(projection="3d"), ed, self.resultado_edificio, self.resultado_edificio is not None)
        fig.savefig(caminho, dpi=150)
        self.statusBar().showMessage(f"Isométrica salva em {caminho}", 6000)
        return True

    def _dialogo_memoria_edificio(self):
        c, _ = QFileDialog.getSaveFileName(self, "Memória do edifício", "edificio.pdf", "PDF (*.pdf)")
        if c:
            self.gerar_relatorio_edificio(c)

    def _dialogo_isometrica(self):
        c, _ = QFileDialog.getSaveFileName(self, "Exportar isométrica", "isometrica.png", "PNG (*.png);;PDF (*.pdf);;SVG (*.svg)")
        if c:
            self.exportar_isometrica(c)

    def acoes_edificio(self, A) -> list:
        return [A("Calcular edifício", None, None, self.calcular_edificio_ui),
                A("Memória do edifício (PDF)…", "pdf", None, self._dialogo_memoria_edificio),
                A("Exportar perspectiva isométrica (PNG/PDF/SVG)…", None, None, self._dialogo_isometrica), *self.acoes_ponte(A)]

    def edificio_para_dict(self) -> dict:
        return self.painel_edificio.para_dict()

    def edificio_de_dict(self, dados) -> None:
        from estrutcalc.core.pavimento import Edificio
        if dados:
            self.painel_edificio.de_dict(dados)
        else:
            self.painel_edificio.escrever(Edificio())

    def edificio_limpar(self) -> None:
        self.resultado_edificio = None
        self.edificio_de_dict(None)

    def elementos_edificio(self) -> list:
        return elementos_detalhados(self.resultado_edificio) if self.resultado_edificio is not None else []

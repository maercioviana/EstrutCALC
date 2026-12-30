"""Mixin da janela principal: pranchas de detalhamento e lista de materiais (viga, pilar, laje, sapata, pórtico)."""
from PySide6.QtWidgets import QFileDialog, QInputDialog

from estrutcalc.core.calculo import calcular_projeto
from estrutcalc.core.ferro import ElementoDetalhado
from estrutcalc.core.materiais import PERDA_PADRAO, lista_de


class DetalhamentoMixin:
    def calcular_viga_atual(self):
        if not self._confirmar_edicao():
            return
        try:
            self.ultimo_resultado = calcular_projeto(self.projeto)
            self.ligar_barras()
        except ValueError as e:
            self.mostrar_erro(str(e))

    def _elemento_detalhado(self, tipo: str) -> ElementoDetalhado | None:
        """Elemento detalhado de viga, pilar ou laje (calcula se ainda não foi calculado); None se houver erro."""
        from estrutcalc.core.detalhe_laje import detalhar_laje
        from estrutcalc.core.detalhe_pilar import detalhar_pilar
        from estrutcalc.core.detalhe_viga import detalhar_viga_resultado
        try:
            if tipo == "viga":
                if self.ultimo_resultado is None:
                    self.calcular_viga_atual()
                return None if self.ultimo_resultado is None else detalhar_viga_resultado(self.projeto, self.ultimo_resultado)
            if tipo == "pilar":
                if self.ultimo_resultado_pilar is None:
                    self.calcular_pilar()
                return None if self.ultimo_resultado_pilar is None else detalhar_pilar(self.ultimo_resultado_pilar)
            if self.ultimo_resultado_laje is None:
                self.calcular_laje()
            return None if self.ultimo_resultado_laje is None else detalhar_laje(self.ultimo_resultado_laje)
        except ValueError as e:
            self.mostrar_erro(str(e))
            return None

    def exportar_prancha(self, tipo: str, caminho: str, formato: str) -> bool:
        from estrutcalc.core.detalhe_laje import montar_prancha_laje
        from estrutcalc.core.detalhe_pilar import montar_prancha_pilar
        from estrutcalc.core.detalhe_viga import montar_prancha_viga
        e = self._elemento_detalhado(tipo)
        if e is None:
            return False
        try:
            pr = {"viga": montar_prancha_viga, "pilar": montar_prancha_pilar, "laje": montar_prancha_laje}[tipo](e)
        except ValueError as ex:
            self.mostrar_erro(str(ex))
            return False
        if formato == "dxf":
            from estrutcalc.io.dxf_prancha import exportar_dxf_prancha
            exportar_dxf_prancha(pr, caminho)
        else:
            from estrutcalc.report.prancha_pdf import gerar_pdf_prancha
            gerar_pdf_prancha(pr, caminho)
        self.statusBar().showMessage(f"Prancha gerada em {caminho}", 6000)
        return True

    def _dialogo_prancha(self, tipo: str, formato: str):
        c, _ = QFileDialog.getSaveFileName(self, f"Prancha ({tipo})", f"{tipo}-prancha.{formato}",
                                           f"{formato.upper()} (*.{formato})")
        if c:
            self.exportar_prancha(tipo, c, formato)

    def elementos_calculados(self) -> list[ElementoDetalhado]:
        """Elementos já calculados nas abas, detalhados; os que falham no detalhamento viram um elemento com aviso."""
        from estrutcalc.core.detalhe_laje import detalhar_laje
        from estrutcalc.core.detalhe_pilar import detalhar_pilar
        from estrutcalc.core.detalhe_portico import detalhar_portico
        from estrutcalc.core.detalhe_viga import detalhar_viga_resultado
        from estrutcalc.core.elemento_sapata import elemento_sapata
        itens = [("viga", self.ultimo_resultado, lambda r: detalhar_viga_resultado(self.projeto, r)),
                 ("pilar", self.ultimo_resultado_pilar, detalhar_pilar), ("laje", self.ultimo_resultado_laje, detalhar_laje),
                 ("sapata", self.ultimo_resultado_sapata, elemento_sapata)]
        saida: list[ElementoDetalhado] = []
        for tipo, r, f in itens:
            if r is None:
                continue
            try:
                saida.append(f(r))
            except ValueError as e:
                saida.append(ElementoDetalhado(tipo.capitalize(), tipo, [], 0.0, 0.0, [str(e)]))
        if self.ultimo_resultado_portico is not None:
            saida += detalhar_portico(self.ultimo_resultado_portico)
        saida += self.elementos_fundacoes()
        saida += self.elementos_edificio()
        saida += self.elementos_lancamento()
        return saida

    def exportar_materiais(self, caminho: str, formato: str, perda: float = PERDA_PADRAO) -> bool:
        elementos = self.elementos_calculados()
        if not elementos:
            self.mostrar_erro("Calcule ao menos um elemento (viga, pilar, laje, sapata ou pórtico) antes de gerar a lista.")
            return False
        lista = lista_de(elementos, perda)
        if formato == "xlsx":
            from estrutcalc.io.materiais_xlsx import exportar_materiais_xlsx
            exportar_materiais_xlsx(lista, caminho)
        else:
            from estrutcalc.report.materiais_pdf import gerar_materiais_pdf
            gerar_materiais_pdf(lista, caminho)
        self.statusBar().showMessage(f"Lista de materiais gerada em {caminho}", 6000)
        if self.resultado_lancamento is not None:
            self.guia.marcar("materiais")
        return True

    def _dialogo_materiais(self, formato: str):
        perda, ok = QInputDialog.getDouble(self, "Lista de materiais", "Perda de aço (%):", PERDA_PADRAO * 100, 0, 50, 1)
        if not ok:
            return
        rotulo = "Excel (*.xlsx)" if formato == "xlsx" else "PDF (*.pdf)"
        c, _ = QFileDialog.getSaveFileName(self, "Lista de materiais", f"lista-de-materiais.{formato}", rotulo)
        if c:
            self.exportar_materiais(c, formato, perda / 100)

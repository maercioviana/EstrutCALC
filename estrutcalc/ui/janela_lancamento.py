"""Mixin da janela: área de lançamento (primeira aba), abas das calculadoras sob demanda e proteção do trabalho não salvo."""
from dataclasses import replace

from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import QApplication, QDockWidget, QFileDialog, QMessageBox, QTabBar

from estrutcalc.core import modelo_estrutural as me
from estrutcalc.core.edificio_calculo import elementos_detalhados
from estrutcalc.ui.guia import PainelGuia
from estrutcalc.ui.painel_lancamento import CORTE, PainelLancamento
from estrutcalc.ui.painel_vistas import PainelVistas
from estrutcalc.ui.resultados import html_resultados

TITULO = "Lançamento"


class LancamentoMixin:
    def _criar_aba_lancamento(self):
        self.painel_lancamento = PainelLancamento()
        self.painel_lancamento.interativo = self.interativo
        self.painel_lancamento.calcular_pedido.connect(self.calcular_lancamento)
        self.painel_lancamento.modelo_alterado.connect(lambda: setattr(self, "resultado_lancamento", None))
        self.painel_lancamento.erro.connect(self.mostrar_erro)
        self.abas.addTab(self.painel_lancamento, TITULO)
        self.painel_vistas = PainelVistas(lambda: self.painel_lancamento.modelo)
        self.painel_vistas.definir_corte_pedido.connect(self.definir_corte)
        self.painel_lancamento.atualizado.connect(self.painel_vistas.modelo_mudou)
        self.painel_lancamento.vistas_pedido.connect(self.mostrar_vistas)
        self.painel_lancamento.corte_definido.connect(self._ao_definir_corte)
        self.abas.addTab(self.painel_vistas, "Vistas")
        self.resultado_lancamento = None

    def mostrar_vistas(self):
        self.mostrar(self.painel_vistas)

    def definir_corte(self):
        self.mostrar(self.painel_lancamento)
        self.painel_lancamento.definir_ferramenta(CORTE)

    def _ao_definir_corte(self, a, b):
        self.painel_vistas.definir_corte(a, b)
        self.mostrar_vistas()

    # ------------------------------------------------------------ guia passo a passo
    def _criar_guia(self):
        self.guia = PainelGuia(self)
        self.dock_guia = QDockWidget("Guia passo a passo", self)
        self.dock_guia.setWidget(self.guia)
        self.addDockWidget(Qt.RightDockWidgetArea, self.dock_guia)
        self.dock_guia.setFloating(True)
        self.dock_guia.resize(360, 620)
        self.dock_guia.hide()
        p = self.painel_lancamento
        p.atualizado.connect(self.guia.agendar)
        p.modelo_alterado.connect(self.guia.modelo_mudou)
        p.base_calibrada.connect(lambda: self.guia.marcar("escala"))

    def acao_guia(self):
        a = self.dock_guia.toggleViewAction()
        a.setText("Guia passo a passo")
        a.setShortcut("F1")
        return a

    def restaurar_guia(self):
        """Ao abrir o programa: mostra o guia, a menos que o usuário o tenha fechado da última vez."""
        if QSettings("EstrutCALC", "EstrutCALC").value("guia", "1") != "0":
            visivel = self.geometry() & self.screen().availableGeometry()             # a janela pode passar da borda da tela
            topo = max(self.screen().availableGeometry().top() + 30, min(visivel.top() + 110, visivel.bottom() - self.dock_guia.height() - 10))
            self.dock_guia.move(visivel.right() - self.dock_guia.width() - 24, topo)
            self.dock_guia.show()

    # ------------------------------------------------------------ abas sob demanda
    def _recolher_abas(self):
        """Guarda as calculadoras e deixa só o lançamento aberto; cada uma volta pelo menu "Cálculos avulsos"."""
        self.titulos_abas = {self.abas.widget(i): self.abas.tabText(i) for i in range(self.abas.count())}
        self.abas.setTabsClosable(True)
        self.abas.tabCloseRequested.connect(self.fechar_aba)
        self.fechar_avulsas()

    def fechar_aba(self, indice: int):
        if self.abas.widget(indice) is not self.painel_lancamento:
            self.abas.removeTab(indice)

    def fechar_avulsas(self):
        for i in reversed(range(self.abas.count())):
            self.fechar_aba(i)
        for lado in (QTabBar.LeftSide, QTabBar.RightSide):               # o lançamento não tem botão de fechar
            if self.abas.tabBar().tabButton(0, lado) is not None:
                self.abas.tabBar().setTabButton(0, lado, None)

    def mostrar(self, widget):
        if self.abas.indexOf(widget) < 0:
            self.abas.addTab(widget, self.titulos_abas[widget])
        self.abas.setCurrentWidget(widget)

    def acoes_avulsos(self, A) -> list:
        return [A(titulo, None, None, lambda w=w: self.mostrar(w)) for w, titulo in self.titulos_abas.items() if w not in (self.painel_lancamento, self.painel_vistas)]

    # ------------------------------------------------------------ lançamento
    def acoes_lancamento(self, A) -> list:
        p = self.painel_lancamento

        def ir(fn):
            def f():
                self.mostrar(p)
                fn()
            return f
        return [A("Importar base (DWG ou DXF)…", None, None, ir(p.dialogo_base)),
                A("Verificar modelo", None, None, ir(p.verificar)),
                A("Corrigir problemas (com autorização)…", None, None, ir(p.dialogo_correcoes)),
                A("Vistas: 3D, elevações e corte", None, None, self.mostrar_vistas),
                A("Definir corte na planta", None, None, self.definir_corte),
                A("Calcular estrutura", None, None, ir(self.calcular_lancamento)),
                A("Memória de cálculo da estrutura (PDF)…", "pdf", None, ir(self._dialogo_memoria_lancamento))]

    def calcular_lancamento(self):
        self.resultado_lancamento = None
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            r = me.calcular(self.painel_lancamento.modelo)
        except ValueError as e:
            QApplication.restoreOverrideCursor()
            self.painel_lancamento.verificar()
            self.mostrar_erro(str(e))
            return None
        QApplication.restoreOverrideCursor()
        self.resultado_lancamento = r
        self.ligar_barras()
        self.painel_lancamento.definir_resultado(r)
        self.painel_resultados.setHtml(html_resultados(r.checks_por_grupo))
        n_ok = sum(e.ok for e in r.elementos)
        self.statusBar().showMessage(f"Estrutura calculada: {n_ok}/{len(r.elementos)} elementos atendem.", 8000)
        return r

    def gerar_relatorio_lancamento(self, caminho: str) -> bool:
        r = self.resultado_lancamento or self.calcular_lancamento()
        ok = r is not None and self.gerar_relatorio_edificio(caminho, r)
        if ok:
            self.guia.marcar("memoria")
        return ok

    def _dialogo_memoria_lancamento(self):
        c, _ = QFileDialog.getSaveFileName(self, "Memória da estrutura", "estrutura.pdf", "PDF (*.pdf)")
        if c:
            self.gerar_relatorio_lancamento(c)

    def elementos_lancamento(self) -> list:
        if self.resultado_lancamento is None:
            return []
        return [replace(e, nome=f"Lançamento {e.nome}") for e in elementos_detalhados(self.resultado_lancamento)]

    # ------------------------------------------------------------ trabalho não salvo
    def pode_descartar(self) -> bool:
        if not (self.interativo and self.painel_lancamento.alterado):
            return True
        return QMessageBox.question(self, "EstrutCALC", "O projeto tem alterações não salvas. Descartá-las?",
                                    QMessageBox.Discard | QMessageBox.Cancel, QMessageBox.Cancel) == QMessageBox.Discard

    def closeEvent(self, ev):
        if self.pode_descartar():
            if self.interativo:
                QSettings("EstrutCALC", "EstrutCALC").setValue("guia", "0" if self.dock_guia.isHidden() else "1")
            super().closeEvent(ev)
        else:
            ev.ignore()

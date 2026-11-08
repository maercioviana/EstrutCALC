"""Janela principal: menus, barras de ferramentas, árvore, propriedades, área de trabalho e resultados."""
import re

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QKeySequence, QUndoCommand, QUndoStack
from PySide6.QtWidgets import (QComboBox, QDockWidget, QDoubleSpinBox, QFileDialog, QFormLayout,
                               QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMessageBox, QScrollArea,
                               QTabWidget, QTextBrowser, QToolBar, QTreeWidget, QTreeWidgetItem, QWidget)

from estrutcalc.core.calculo import (AVISO, COBRIMENTO_CM, ResultadoCalculo, calcular_projeto, d_estimado,
                                     projeto_padrao, viga_de_vaos)
from estrutcalc.io.projeto import ErroProjeto, Projeto, abrir, salvar
from estrutcalc.ui.diagramas import VistaDiagramas
from estrutcalc.ui.icones import icone
from estrutcalc.ui.planta import VistaPlanta
from estrutcalc.ui.resultados import html_erro, html_resultados
from estrutcalc.ui.temas import COR_ICONE, aplicar_tema


class ComandoEditar(QUndoCommand):
    def __init__(self, janela: "JanelaPrincipal", antigo: Projeto, novo: Projeto):
        super().__init__("Editar projeto")
        self.j, self.antigo, self.novo = janela, antigo, novo

    def redo(self):
        self.j._aplicar(self.novo)

    def undo(self):
        self.j._aplicar(self.antigo)


def _spin(minimo, maximo, valor, casas=2, passo=1.0):
    s = QDoubleSpinBox()
    s.setRange(minimo, maximo)
    s.setDecimals(casas)
    s.setSingleStep(passo)
    s.setValue(valor)
    return s


class JanelaPrincipal(QMainWindow):
    def __init__(self, interativo: bool = True):
        super().__init__()
        self.interativo = interativo
        self.setWindowTitle("EstrutCALC")
        self.resize(1280, 800)
        self.projeto: Projeto = projeto_padrao()
        self.ultimo_resultado: ResultadoCalculo | None = None
        self.caminho_atual: str | None = None
        self.tema = "claro"
        self.pilha_desfazer = QUndoStack(self)
        self._acoes_icone: list[tuple[QAction, str]] = []

        self._criar_central()
        self._criar_propriedades()
        self._criar_arvore()
        self._criar_resultados()
        self._criar_acoes_e_menus()
        self.rotulo_aviso = QLabel(AVISO)
        self.statusBar().addPermanentWidget(self.rotulo_aviso)
        self.escrever_formulario(self.projeto)
        self.definir_tema("claro")
        self._redesenhar_planta()

    # ---------- construção ----------
    def _criar_central(self):
        self.abas = QTabWidget()
        self.vista_planta = VistaPlanta()
        self.vista_diagramas = VistaDiagramas()
        self.abas.addTab(self.vista_planta, "Planta")
        self.abas.addTab(self.vista_diagramas, "Diagramas")
        self.setCentralWidget(self.abas)

    def _criar_propriedades(self):
        w = QWidget()
        f = QFormLayout(w)
        self.campo_nome = QLineEdit()
        self.campo_vaos = QLineEdit()
        self.campo_balanco = _spin(0, 20, 0, 2, 0.5)
        self.combo_apoio = QComboBox()
        self.combo_apoio.addItems(["articulado", "engaste"])
        self.campo_b = _spin(10, 200, 20, 1)
        self.campo_h = _spin(15, 300, 50, 1)
        self.combo_classe = QComboBox()
        self.combo_classe.addItems(list(COBRIMENTO_CM))
        self.campo_fck = _spin(20, 90, 25, 0, 5)
        self.rotulo_d = QLabel()
        self.campo_g = _spin(0, 1000, 10, 2)
        self.campo_q = _spin(0, 1000, 5, 2)

        def linha(rotulo, campo, unidade=""):
            h = QHBoxLayout()
            h.addWidget(campo)
            h.addWidget(QLabel(unidade))
            cont = QWidget()
            cont.setLayout(h)
            h.setContentsMargins(0, 0, 0, 0)
            f.addRow(rotulo, cont)

        linha("Nome", self.campo_nome)
        linha("Vãos (separe por ;)", self.campo_vaos, "m")
        linha("Balanço à direita", self.campo_balanco, "m")
        linha("Apoio inicial", self.combo_apoio)
        linha("Largura b", self.campo_b, "cm")
        linha("Altura h", self.campo_h, "cm")
        linha("Agressividade", self.combo_classe, "classe")
        linha("fck", self.campo_fck, "MPa")
        linha("Altura útil d (estimada)", self.rotulo_d)
        linha("Carga permanente g", self.campo_g, "kN/m")
        linha("Carga variável q", self.campo_q, "kN/m")
        for c in (self.campo_nome, self.campo_vaos, self.campo_balanco, self.campo_b, self.campo_h,
                  self.campo_fck, self.campo_g, self.campo_q):
            c.editingFinished.connect(self._ao_editar)
        for c in (self.combo_apoio, self.combo_classe):
            c.activated.connect(lambda _=0: self._ao_editar())
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setWidget(w)
        dock = QDockWidget("Propriedades", self)
        dock.setWidget(rolagem)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, dock)
        self.dock_propriedades = dock

    def _criar_arvore(self):
        self.arvore = QTreeWidget()
        self.arvore.setHeaderLabel("Projeto")
        raiz = QTreeWidgetItem(["Projeto"])
        for nome in ("Materiais", "Viga", "Cargas", "Resultados"):
            raiz.addChild(QTreeWidgetItem([nome]))
        self.arvore.addTopLevelItem(raiz)
        self.arvore.expandAll()
        self.arvore.itemClicked.connect(self._ao_clicar_arvore)
        dock = QDockWidget("Árvore do projeto", self)
        dock.setWidget(self.arvore)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, dock)

    def _criar_resultados(self):
        self.painel_resultados = QTextBrowser()
        dock = QDockWidget("Resultados e verificações", self)
        dock.setWidget(self.painel_resultados)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, dock)
        self.dock_resultados = dock

    def _acao(self, texto, icone_nome, atalho=None, slot=None):
        a = QAction(texto, self)
        if atalho:
            a.setShortcut(QKeySequence(atalho))
        if slot:
            a.triggered.connect(lambda _=False: slot())
        if icone_nome:
            self._acoes_icone.append((a, icone_nome))
        return a

    def _criar_acoes_e_menus(self):
        A = self._acao
        novo = A("Novo", "novo", "Ctrl+N", self.novo_projeto)
        abrir_a = A("Abrir…", "abrir", "Ctrl+O", self._dialogo_abrir)
        salvar_a = A("Salvar", "salvar", "Ctrl+S", self._dialogo_salvar)
        sair = A("Sair", None, "Ctrl+Q", self.close)
        desfazer = self.pilha_desfazer.createUndoAction(self, "Desfazer")
        desfazer.setShortcut(QKeySequence("Ctrl+Z"))
        refazer = self.pilha_desfazer.createRedoAction(self, "Refazer")
        refazer.setShortcut(QKeySequence("Ctrl+Y"))
        self._acoes_icone += [(desfazer, "desfazer"), (refazer, "refazer")]
        modelo = A("Editar viga", "viga", None, lambda: self.campo_vaos.setFocus())
        apoio = A("Apoios", "apoio", None, lambda: self.combo_apoio.setFocus())
        carga = A("Editar cargas", "carga", None, lambda: self.campo_g.setFocus())
        calc = A("Calcular", "calcular", "F5", self.calcular)
        diag = A("Mostrar diagramas", "grafico", None, lambda: self.abas.setCurrentWidget(self.vista_diagramas))
        plan = A("Mostrar planta", "zoom", None, lambda: self.abas.setCurrentWidget(self.vista_planta))
        verif = A("Mostrar verificações", None, None, lambda: self.dock_resultados.show())
        pdf = A("Gerar memória de cálculo (PDF)…", "pdf", "Ctrl+P", self._dialogo_relatorio)
        claro = A("Tema claro", "tema", None, lambda: self.definir_tema("claro"))
        escuro = A("Tema escuro", "tema", None, lambda: self.definir_tema("escuro"))
        sobre = A("Sobre o EstrutCALC", None, None, self._sobre)

        def menu(titulo, acoes):
            m = self.menuBar().addMenu(titulo)
            for a in acoes:
                if a is None:
                    m.addSeparator()
                else:
                    m.addAction(a)

        menu("Arquivo", [novo, abrir_a, salvar_a, None, sair])
        menu("Editar", [desfazer, refazer])
        menu("Modelo", [modelo, apoio])
        menu("Cargas", [carga])
        menu("Calcular", [calc])
        menu("Resultados", [diag, plan, verif])
        menu("Relatório", [pdf])
        menu("Ver", [claro, escuro])
        menu("Ajuda", [sobre])
        for nome, acoes in (("Arquivo", [novo, abrir_a, salvar_a]), ("Desenho", [modelo, apoio, carga]),
                            ("Cálculo", [calc, pdf]), ("Edição", [desfazer, refazer]), ("Vista", [plan, diag])):
            tb = QToolBar(nome)
            tb.setMovable(True)
            for a in acoes:
                tb.addAction(a)
            self.addToolBar(tb)

    def _atualizar_icones(self):
        cor = COR_ICONE[self.tema]
        for a, nome in self._acoes_icone:
            a.setIcon(icone(nome, cor))

    # ---------- formulário <-> projeto ----------
    def ler_formulario(self) -> Projeto:
        texto = self.campo_vaos.text().strip().replace(",", ".")
        vaos = []
        for t in [t for t in re.split(r"[;\s]+", texto) if t]:
            try:
                vaos.append(float(t))
            except ValueError:
                raise ValueError(f'O vão "{t}" não é um número válido.') from None
        if not vaos:
            raise ValueError("Informe ao menos um vão.")
        viga = viga_de_vaos(vaos, self.campo_balanco.value(), self.combo_apoio.currentText())
        b, h = self.campo_b.value() / 100, self.campo_h.value() / 100
        classe = self.combo_classe.currentText()
        secao = {"b": b, "h": h, "d": d_estimado(h, classe), "classe": classe,
                 "cobrimento": COBRIMENTO_CM[classe] / 100}
        return Projeto(self.campo_nome.text() or "Projeto", viga, secao, self.campo_fck.value(), "CA-50",
                       self.campo_g.value() * 1000, self.campo_q.value() * 1000)

    def escrever_formulario(self, p: Projeto):
        campos = (self.campo_nome, self.campo_vaos, self.campo_balanco, self.combo_apoio, self.campo_b,
                  self.campo_h, self.combo_classe, self.campo_fck, self.campo_g, self.campo_q)
        for c in campos:
            c.blockSignals(True)
        xs = sorted(a.x for a in p.viga.apoios)
        self.campo_nome.setText(p.nome)
        self.campo_vaos.setText("; ".join(f"{b - a:g}" for a, b in zip(xs, xs[1:])))
        self.campo_balanco.setValue(p.viga.comprimento - xs[-1])
        self.combo_apoio.setCurrentText(min(p.viga.apoios, key=lambda a: a.x).tipo)
        self.campo_b.setValue(p.secao["b"] * 100)
        self.campo_h.setValue(p.secao["h"] * 100)
        self.combo_classe.setCurrentText(p.secao.get("classe", "II"))
        self.campo_fck.setValue(p.fck_MPa)
        self.campo_g.setValue(p.cargas_g / 1000)
        self.campo_q.setValue(p.cargas_q / 1000)
        self.rotulo_d.setText(f"{p.secao['d'] * 100:.1f} cm")
        for c in campos:
            c.blockSignals(False)

    def _aplicar(self, p: Projeto):
        self.projeto = p
        self.escrever_formulario(p)
        self._redesenhar_planta()

    def _redesenhar_planta(self):
        p = self.projeto
        self.vista_planta.desenhar(p.viga, p.cargas_g / 1000, p.cargas_q / 1000)

    def _confirmar_edicao(self) -> bool:
        """Lê o formulário; se válido e diferente, registra na pilha de desfazer."""
        try:
            novo = self.ler_formulario()
        except ValueError as e:
            self.mostrar_erro(str(e))
            return False
        if novo != self.projeto:
            self.pilha_desfazer.push(ComandoEditar(self, self.projeto, novo))
        return True

    def _ao_editar(self):
        if self._confirmar_edicao():
            self.ultimo_resultado = None

    # ---------- ações ----------
    def mostrar_erro(self, msg: str):
        self.painel_resultados.setHtml(html_erro(msg))
        self.statusBar().showMessage(msg, 8000)
        if self.interativo:
            QMessageBox.warning(self, "EstrutCALC", msg)

    def calcular(self):
        self.ultimo_resultado = None
        if not self._confirmar_edicao():
            return
        try:
            r = calcular_projeto(self.projeto)
        except ValueError as e:
            self.mostrar_erro(str(e))
            return
        self.ultimo_resultado = r
        self.painel_resultados.setHtml(html_resultados(r.checks_por_grupo))
        self.vista_diagramas.desenhar(r)
        self.statusBar().showMessage("Cálculo concluído.", 4000)

    def novo_projeto(self):
        self.caminho_atual = None
        self.pilha_desfazer.clear()
        self.ultimo_resultado = None
        self._aplicar(projeto_padrao())

    def salvar_projeto(self, caminho: str):
        if not self._confirmar_edicao():
            return
        try:
            salvar(self.projeto, caminho)
        except ErroProjeto as e:
            self.mostrar_erro(str(e))
            return
        self.caminho_atual = caminho
        self.statusBar().showMessage(f"Projeto salvo em {caminho}", 4000)

    def abrir_projeto(self, caminho: str):
        try:
            p = abrir(caminho)
        except ErroProjeto as e:
            self.mostrar_erro(str(e))
            return
        self.caminho_atual = caminho
        self.pilha_desfazer.clear()
        self.ultimo_resultado = None
        self._aplicar(p)

    def gerar_relatorio(self, caminho: str):
        if self.ultimo_resultado is None:
            self.calcular()
        if self.ultimo_resultado is None:
            return
        from estrutcalc.report.memoria import gerar_memoria
        gerar_memoria(self.projeto, self.ultimo_resultado, caminho)
        self.statusBar().showMessage(f"Memória de cálculo gerada em {caminho}", 6000)

    def _dialogo_abrir(self):
        c, _ = QFileDialog.getOpenFileName(self, "Abrir projeto", "", "Projeto EstrutCALC (*.ecalc)")
        if c:
            self.abrir_projeto(c)

    def _dialogo_salvar(self):
        c = self.caminho_atual
        if not c:
            c, _ = QFileDialog.getSaveFileName(self, "Salvar projeto", f"{self.projeto.nome}.ecalc",
                                               "Projeto EstrutCALC (*.ecalc)")
        if c:
            self.salvar_projeto(c)

    def _dialogo_relatorio(self):
        c, _ = QFileDialog.getSaveFileName(self, "Gerar memória de cálculo", f"{self.projeto.nome}.pdf", "PDF (*.pdf)")
        if c:
            self.gerar_relatorio(c)

    def _sobre(self):
        QMessageBox.information(self, "EstrutCALC", "EstrutCALC 0.1 — software livre (MIT).\n\n" + AVISO)

    def _ao_clicar_arvore(self, item, _col=0):
        alvo = {"Viga": self.campo_vaos, "Cargas": self.campo_g, "Materiais": self.campo_fck}.get(item.text(0))
        if alvo:
            alvo.setFocus()
        elif item.text(0) == "Resultados":
            self.dock_resultados.show()

    def definir_tema(self, nome: str):
        self.tema = nome
        aplicar_tema(nome)
        self._atualizar_icones()

"""Janela principal: menus, barras de ferramentas, árvore, propriedades, área de trabalho e resultados."""
import re

from PySide6.QtCore import Qt
from dataclasses import replace

from PySide6.QtGui import QAction, QActionGroup, QKeySequence, QUndoCommand, QUndoStack
from PySide6.QtWidgets import (QComboBox, QDockWidget, QDoubleSpinBox, QFileDialog, QFormLayout,
                               QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMessageBox, QScrollArea,
                               QTabWidget, QTextBrowser, QToolBar, QTreeWidget, QTreeWidgetItem, QWidget)

from estrutcalc.core.calculo import (AVISO, COBRIMENTO_CM, ResultadoCalculo, calcular_projeto, d_estimado,
                                     projeto_padrao, viga_de_vaos)
from estrutcalc.core.calculo_laje import ResultadoLajeCalc, calcular_laje
from estrutcalc.core.ferro import ler_edicoes
from estrutcalc.core.laje import Laje
from estrutcalc.core.calculo_pilar import ResultadoPilarCalc, calcular_pilar
from estrutcalc.core.pilar import Pilar
from estrutcalc.core.calculo_portico import ResultadoPortico, calcular_portico
from estrutcalc.core.portico import Portico
from estrutcalc.core.barra_aco import BarraAco
from estrutcalc.core.barra_madeira import BarraMadeira
from estrutcalc.core.calculo_alvenaria import ResultadoAlvenaria, calcular_parede
from estrutcalc.core.parede_alvenaria import ParedeAlvenaria
from estrutcalc.core.calculo_sapata import ResultadoSapata, calcular_sapata
from estrutcalc.core.sapata import Sapata
from estrutcalc.core import cena3d
from estrutcalc.io import dxf as io_dxf, ifc as io_ifc
from estrutcalc.bridge import ingetrazo as ponte
from estrutcalc.core import caixas as caixas_mod
from estrutcalc.core.descida_cargas import ParametrosCargas, ResultadoCargas, descer_cargas
from estrutcalc.core.calculo_madeira import ResultadoMadeira, calcular_barra_madeira
from estrutcalc.core.calculo_aco import ResultadoAco, calcular_barra_aco
from estrutcalc.io.projeto import ErroProjeto, Projeto, abrir, salvar
from estrutcalc.ui.diagramas import VistaDiagramas
from estrutcalc.ui.icones import icone
from estrutcalc.ui.painel_laje import PainelLaje
from estrutcalc.ui.painel_aco import PainelAco
from estrutcalc.ui.painel_3d import Painel3D
from estrutcalc.ui.painel_alvenaria import PainelAlvenaria
from estrutcalc.ui.painel_fundacoes import PainelFundacoes
from estrutcalc.ui.janela_barras import BarrasMixin
from estrutcalc.ui.janela_detalhamento import DetalhamentoMixin
from estrutcalc.ui.janela_cad import CadMixin
from estrutcalc.ui.janela_edificio import EdificioMixin
from estrutcalc.ui.janela_fundacoes import FundacoesMixin
from estrutcalc.ui.janela_lancamento import LancamentoMixin
from estrutcalc.ui.painel_madeira import PainelMadeira
from estrutcalc.ui.painel_pilar import PainelPilar
from estrutcalc.ui.painel_portico import PainelPortico
from estrutcalc.ui.planta import FERRAMENTAS, VistaPlanta
from estrutcalc.ui.resultados import html_cargas, html_erro, html_resultados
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


class JanelaPrincipal(BarrasMixin, LancamentoMixin, CadMixin, EdificioMixin, FundacoesMixin, DetalhamentoMixin, QMainWindow):
    def __init__(self, interativo: bool = True):
        super().__init__()
        self.interativo = interativo
        self.setWindowTitle("EstrutCALC")
        self.resize(1280, 800)
        self.projeto: Projeto = projeto_padrao()
        self.barras: dict = {}                    # barras editadas pelo usuário (ver janela_barras)
        self.ultimo_resultado: ResultadoCalculo | None = None
        self.ultimo_resultado_laje: ResultadoLajeCalc | None = None
        self.ultimo_resultado_pilar: ResultadoPilarCalc | None = None
        self.ultimo_resultado_portico: ResultadoPortico | None = None
        self.ultimo_resultado_aco: ResultadoAco | None = None
        self.ultimo_resultado_madeira: ResultadoMadeira | None = None
        self.ultimo_resultado_alvenaria: ResultadoAlvenaria | None = None
        self.ultimo_resultado_sapata: ResultadoSapata | None = None
        self.cena: list = []
        self.cliente_ingetrazo = ponte.ClienteIngeTrazo()
        self.resultado_cargas: ResultadoCargas | None = None
        self.caminho_atual: str | None = None
        self.tema = "claro"
        self.pilha_desfazer = QUndoStack(self)
        self._acoes_icone: list[tuple[QAction, str]] = []
        self._chave_form = None

        self._criar_central()
        self._criar_propriedades()
        self._criar_arvore()
        self._criar_resultados()
        self._criar_guia()
        self._criar_acoes_e_menus()
        self.rotulo_aviso = QLabel(AVISO)
        self.statusBar().addPermanentWidget(self.rotulo_aviso)
        self.escrever_formulario(self.projeto)
        self.definir_tema("claro")
        self._redesenhar_planta()
        self.painel_resultados.textChanged.connect(self.dock_resultados.show)
        self.dock_resultados.hide()
        self.abas.currentChanged.connect(self._ajustar_barras)
        self._ajustar_barras()

    def _ajustar_barras(self, *_):
        """Árvore, propriedades e ferramentas da viga contínua só aparecem nas abas dela."""
        da_viga = self.abas.currentWidget() in (self.vista_planta, self.vista_diagramas)
        for w in (self.dock_propriedades, self.dock_arvore, *self.barras_viga):
            w.setVisible(da_viga)

    # ---------- construção ----------
    def _criar_central(self):
        self.abas = QTabWidget()
        self._criar_aba_lancamento()
        self.vista_planta = VistaPlanta()
        self.vista_diagramas = VistaDiagramas()
        self.vista_planta.viga_alterada.connect(self._ao_viga_alterada)
        self.vista_planta.posicao_alterada.connect(lambda x: self.statusBar().showMessage(f"x = {x:g} m"))
        self.abas.addTab(self.vista_planta, "Planta")
        self.abas.addTab(self.vista_diagramas, "Diagramas")
        self.painel_laje = PainelLaje()
        self.painel_laje.calcular_pedido.connect(self.calcular_laje)
        self.abas.addTab(self.painel_laje, "Laje")
        self.painel_pilar = PainelPilar()
        self.painel_pilar.calcular_pedido.connect(self.calcular_pilar)
        self.abas.addTab(self.painel_pilar, "Pilar")
        self.painel_portico = PainelPortico()
        self.painel_portico.calcular_pedido.connect(self.calcular_portico)
        self.abas.addTab(self.painel_portico, "Pórtico")
        self.painel_aco = PainelAco()
        self.painel_aco.calcular_pedido.connect(self.calcular_aco)
        self.abas.addTab(self.painel_aco, "Aço")
        self.painel_madeira = PainelMadeira()
        self.painel_madeira.calcular_pedido.connect(self.calcular_madeira)
        self.abas.addTab(self.painel_madeira, "Madeira")
        self.painel_alvenaria = PainelAlvenaria()
        self.painel_alvenaria.calcular_pedido.connect(self.calcular_alvenaria)
        self.abas.addTab(self.painel_alvenaria, "Alvenaria")
        self.painel_fundacoes = PainelFundacoes()
        self.painel_fundacoes.calcular_pedido.connect(self.calcular_sapata_ui)
        self.abas.addTab(self.painel_fundacoes, "Sapata isolada")
        self._criar_abas_fundacoes()
        self._criar_aba_edificio()
        self._criar_aba_desenho()
        self.painel_3d = Painel3D()
        self.painel_3d.montar_pedido.connect(self.montar_cena_3d)
        self.painel_3d.limpar_pedido.connect(self.limpar_cena_3d)
        self.painel_3d.importar_ifc_pedido.connect(self._dialogo_importar_ifc)
        self.painel_3d.importar_dxf_pedido.connect(self._dialogo_importar_dxf)
        self.painel_3d.exportar_ifc_pedido.connect(self._dialogo_exportar_ifc)
        self.painel_3d.exportar_dxf_pedido.connect(self._dialogo_exportar_dxf)
        self.painel_3d.testar_ingetrazo_pedido.connect(self.testar_ingetrazo)
        self.painel_3d.enviar_ingetrazo_pedido.connect(self.enviar_ao_ingetrazo)
        self.painel_3d.ler_ingetrazo_pedido.connect(self.ler_do_ingetrazo)
        self.painel_3d.capturar_ingetrazo_pedido.connect(self.capturar_ingetrazo)
        self.painel_3d.desfazer_ingetrazo_pedido.connect(self.desfazer_ingetrazo)
        self.painel_3d.calcular_cargas_pedido.connect(self.calcular_descida_cargas)
        self.painel_3d.enviar_viga_pedido.connect(self.enviar_viga_ao_modulo)
        self.painel_3d.enviar_pilar_pedido.connect(self.enviar_pilar_ao_modulo)
        self.abas.addTab(self.painel_3d, "3D")
        self._recolher_abas()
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
        self.dock_arvore = dock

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
        imp_ifc = A("Importar IFC…", None, None, self._dialogo_importar_ifc)
        imp_dxf = A("Importar DXF (eixos de barras)…", None, None, self._dialogo_importar_dxf)
        exp_ifc = A("Exportar IFC…", None, None, self._dialogo_exportar_ifc)
        exp_dxf = A("Exportar DXF (elevação)…", None, None, lambda: self._dialogo_exportar_dxf("elevacao"))
        sair = A("Sair", None, "Ctrl+Q", self.close)
        desfazer = A("Desfazer", "desfazer", "Ctrl+Z", self.desfazer)
        refazer = A("Refazer", "refazer", "Ctrl+Y", self.refazer)
        rotulos = {"selecionar": ("Selecionar", "selecionar"), "viga": ("Desenhar viga", "viga"),
                   "articulado": ("Apoio articulado", "apoio"), "engaste": ("Engaste", "engaste"),
                   "pontual": ("Carga pontual", "pontual"), "distribuida": ("Carga distribuída", "carga"),
                   "apagar": ("Apagar", "apagar")}
        self.grupo_ferramentas = QActionGroup(self)
        self.grupo_ferramentas.setExclusive(True)
        self.acao_ferramenta = {}
        for nome in FERRAMENTAS:
            texto, ic = rotulos[nome]
            a = A(texto, ic, None, lambda n=nome: self.definir_ferramenta(n))
            a.setCheckable(True)
            a.setData(nome)
            self.grupo_ferramentas.addAction(a)
            self.acao_ferramenta[nome] = a
        self.acao_ferramenta["selecionar"].setChecked(True)
        T = self.acao_ferramenta
        calc = A("Calcular", "calcular", "F5", self.calcular)
        diag = A("Mostrar diagramas", "grafico", None, lambda: self.mostrar(self.vista_diagramas))
        plan = A("Mostrar planta", "zoom", None, lambda: self.mostrar(self.vista_planta))
        verif = A("Mostrar verificações", None, None, lambda: self.dock_resultados.show())
        pdf = A("Gerar memória de cálculo (PDF)…", "pdf", "Ctrl+P", self._dialogo_relatorio)
        pdf_laje = A("Memória de cálculo da laje (PDF)…", "pdf", None, self._dialogo_relatorio_laje)
        pdf_pilar = A("Memória de cálculo do pilar (PDF)…", "pdf", None, self._dialogo_relatorio_pilar)
        pdf_portico = A("Memória de cálculo do pórtico (PDF)…", "pdf", None, self._dialogo_relatorio_portico)
        pdf_aco = A("Memória de cálculo da barra de aço (PDF)…", "pdf", None, self._dialogo_relatorio_aco)
        pdf_madeira = A("Memória de cálculo da peça de madeira (PDF)…", "pdf", None, self._dialogo_relatorio_madeira)
        pdf_alv = A("Memória de cálculo da parede de alvenaria (PDF)…", "pdf", None, self._dialogo_relatorio_alvenaria)
        pdf_sap = A("Memória de cálculo da sapata (PDF)…", "pdf", None, self._dialogo_relatorio_sapata)
        dxf_sap = A("Prancha da sapata (DXF)…", None, None, self._dialogo_prancha_sapata_dxf)
        pdf_pran = A("Prancha da sapata (PDF)…", "pdf", None, self._dialogo_prancha_sapata_pdf)
        pran = []
        for tipo, rot in (("viga", "da viga"), ("pilar", "do pilar"), ("laje", "da laje")):
            for fmt in ("dxf", "pdf"):
                pran.append(A(f"Prancha {rot} ({fmt.upper()})…", "pdf" if fmt == "pdf" else None, None,
                              lambda _=False, t=tipo, f=fmt: self._dialogo_prancha(t, f)))
        mat_pdf = A("Lista de materiais (PDF)…", "pdf", None, lambda: self._dialogo_materiais("pdf"))
        mat_xlsx = A("Lista de materiais (Excel)…", None, None, lambda: self._dialogo_materiais("xlsx"))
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

        menu("Arquivo", [novo, abrir_a, salvar_a, None, imp_ifc, imp_dxf, exp_ifc, exp_dxf, None, sair])
        menu("Editar", [desfazer, refazer])
        menu("Lançamento", self.acoes_lancamento(A))
        menu("Cálculos avulsos", self.acoes_avulsos(A))
        menu("Modelo", [T["selecionar"], T["viga"], T["articulado"], T["engaste"], T["apagar"]])
        menu("Cargas", [T["pontual"], T["distribuida"]])
        menu("Calcular", [calc])
        menu("Resultados", [diag, plan, verif])
        menu("Relatório", [pdf, pdf_laje, pdf_pilar, pdf_portico, pdf_aco, pdf_madeira, pdf_alv, pdf_sap, dxf_sap, pdf_pran, *pran, None, self.acao_barras(A, "relatorio"), None, mat_pdf, mat_xlsx])
        menu("Fundações", [*self.acoes_fundacoes(A), None, self.acao_barras(A, "fundacoes")])
        menu("Escada e reservatório", [*self.acoes_fundacoes(A, "outros"), None, self.acao_barras(A, "outros")])
        menu("Edifício", [*self.acoes_edificio(A), None, self.acao_barras(A, "edificio")])
        menu("Desenho 2D", self.acoes_desenho(A))
        menu("Ver", [claro, escuro])
        menu("Ajuda", [self.acao_guia(), sobre])
        self.barras_viga = []
        for nome, acoes in (("Arquivo", [novo, abrir_a, salvar_a]), ("Desenho", [T[n] for n in FERRAMENTAS]),
                            ("Cálculo", [calc, pdf]), ("Edição", [desfazer, refazer]), ("Vista", [plan, diag])):
            tb = QToolBar(nome)
            tb.setMovable(True)
            for a in acoes:
                tb.addAction(a)
            self.addToolBar(tb)
            if nome in ("Desenho", "Vista"):
                self.barras_viga.append(tb)
        opc = QToolBar("Opções da ferramenta")
        self.campo_valor_desenho = _spin(0, 10000, 10, 2)
        self.rotulo_unidade_desenho = QLabel(" kN/m ")
        self.combo_tipo_carga = QComboBox()
        self.combo_tipo_carga.addItems(["g — permanente", "q — variável"])
        opc.addWidget(QLabel(" Valor: "))
        opc.addWidget(self.campo_valor_desenho)
        opc.addWidget(self.rotulo_unidade_desenho)
        opc.addWidget(self.combo_tipo_carga)
        self.addToolBar(opc)
        self.barras_viga.append(opc)
        self.campo_valor_desenho.valueChanged.connect(self._sincronizar_opcoes_desenho)
        self.combo_tipo_carga.currentIndexChanged.connect(self._sincronizar_opcoes_desenho)
        self._sincronizar_opcoes_desenho()

    def desfazer(self):
        if self.abas.currentWidget() in (self.painel_lancamento, self.painel_vistas):
            self.painel_lancamento.desfazer()
        else:
            self.pilha_desfazer.undo()

    def refazer(self):
        if self.abas.currentWidget() in (self.painel_lancamento, self.painel_vistas):
            self.painel_lancamento.refazer()
        else:
            self.pilha_desfazer.redo()

    def _sincronizar_opcoes_desenho(self, *_):
        self.vista_planta.valor = self.campo_valor_desenho.value()
        self.vista_planta.tipo_carga = "g" if self.combo_tipo_carga.currentIndex() == 0 else "q"

    def definir_ferramenta(self, nome: str):
        self.vista_planta.ferramenta = nome
        self.rotulo_unidade_desenho.setText(" kN " if nome == "pontual" else " kN/m ")
        self.mostrar(self.vista_planta)

    def _ao_viga_alterada(self, viga):
        novo = replace(self.projeto, viga=viga)
        if novo != self.projeto:
            self.pilha_desfazer.push(ComandoEditar(self, self.projeto, novo))
            self.ultimo_resultado = None

    def _atualizar_icones(self):
        cor = COR_ICONE[self.tema]
        for a, nome in self._acoes_icone:
            a.setIcon(icone(nome, cor))

    # ---------- formulário <-> projeto ----------
    def _chave_geometria(self):
        return (self.campo_vaos.text().strip(), round(self.campo_balanco.value(), 6), self.combo_apoio.currentText())

    def _viga_do_formulario(self):
        if self._chave_geometria() == self._chave_form:
            return self.projeto.viga  # geometria não mexida: preserva apoios e cargas desenhados
        texto = self.campo_vaos.text().strip().replace(",", ".")
        vaos = []
        for t in [t for t in re.split(r"[;\s]+", texto) if t]:
            try:
                vaos.append(float(t))
            except ValueError:
                raise ValueError(f'O vão "{t}" não é um número válido.') from None
        if not vaos:
            raise ValueError("Informe ao menos um vão.")
        nova = viga_de_vaos(vaos, self.campo_balanco.value(), self.combo_apoio.currentText())
        antiga = self.projeto.viga
        nova.distribuidas = [c for c in antiga.distribuidas if c.x1 <= nova.comprimento + 1e-9]
        nova.pontuais = [c for c in antiga.pontuais if c.x <= nova.comprimento + 1e-9]
        return nova

    def ler_formulario(self) -> Projeto:
        viga = self._viga_do_formulario()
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
        self.campo_balanco.setValue(p.viga.comprimento - (xs[-1] if xs else 0.0))
        if xs:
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
        self._chave_form = self._chave_geometria()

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

    def calcular_laje(self):
        self.ultimo_resultado_laje = None
        try:
            r = calcular_laje(self.painel_laje.ler())
        except ValueError as e:
            self.mostrar_erro(str(e))
            return
        self.ultimo_resultado_laje = r
        self.ligar_barras()
        self.painel_laje.desenhar(r)
        self.painel_resultados.setHtml(html_resultados(r.checks_por_grupo))
        self.statusBar().showMessage("Laje calculada.", 4000)

    def gerar_relatorio_laje(self, caminho: str):
        if self.ultimo_resultado_laje is None:
            self.calcular_laje()
        if self.ultimo_resultado_laje is None:
            return
        from estrutcalc.report.memoria import gerar_memoria_laje
        gerar_memoria_laje(self.ultimo_resultado_laje, caminho)
        self.statusBar().showMessage(f"Memória da laje gerada em {caminho}", 6000)

    def _dialogo_relatorio_laje(self):
        c, _ = QFileDialog.getSaveFileName(self, "Gerar memória de cálculo da laje",
                                           f"{self.painel_laje.campo_nome.text()}.pdf", "PDF (*.pdf)")
        if c:
            self.gerar_relatorio_laje(c)

    def calcular_pilar(self):
        self.ultimo_resultado_pilar = None
        try:
            r = calcular_pilar(self.painel_pilar.ler())
        except ValueError as e:
            self.mostrar_erro(str(e))
            return
        self.ultimo_resultado_pilar = r
        self.ligar_barras()
        self.painel_pilar.desenhar(r)
        self.painel_resultados.setHtml(html_resultados(r.checks_por_grupo))
        self.statusBar().showMessage("Pilar dimensionado.", 4000)

    def gerar_relatorio_pilar(self, caminho: str):
        if self.ultimo_resultado_pilar is None:
            self.calcular_pilar()
        if self.ultimo_resultado_pilar is None:
            return
        from estrutcalc.report.memoria import gerar_memoria_pilar
        gerar_memoria_pilar(self.ultimo_resultado_pilar, caminho)
        self.statusBar().showMessage(f"Memória do pilar gerada em {caminho}", 6000)

    def _dialogo_relatorio_pilar(self):
        c, _ = QFileDialog.getSaveFileName(self, "Gerar memória de cálculo do pilar",
                                           f"{self.painel_pilar.campo_nome.text()}.pdf", "PDF (*.pdf)")
        if c:
            self.gerar_relatorio_pilar(c)

    def calcular_portico(self):
        self.ultimo_resultado_portico = None
        try:
            r = calcular_portico(self.painel_portico.ler())
        except ValueError as e:
            self.mostrar_erro(str(e))
            return
        self.ultimo_resultado_portico = r
        self.ligar_barras()
        self.painel_portico.definir_resultado(r)
        self.painel_resultados.setHtml(html_resultados(r.checks_por_grupo))
        self.statusBar().showMessage("Pórtico calculado.", 4000)

    def gerar_relatorio_portico(self, caminho: str):
        if self.ultimo_resultado_portico is None:
            self.calcular_portico()
        if self.ultimo_resultado_portico is None:
            return
        from estrutcalc.report.memoria import gerar_memoria_portico
        gerar_memoria_portico(self.ultimo_resultado_portico, caminho)
        self.statusBar().showMessage(f"Memória do pórtico gerada em {caminho}", 6000)

    def _dialogo_relatorio_portico(self):
        c, _ = QFileDialog.getSaveFileName(self, "Gerar memória de cálculo do pórtico",
                                           f"{self.painel_portico.campo_nome.text()}.pdf", "PDF (*.pdf)")
        if c:
            self.gerar_relatorio_portico(c)

    def calcular_aco(self):
        self.ultimo_resultado_aco = None
        try:
            r = calcular_barra_aco(self.painel_aco.ler())
        except ValueError as e:
            self.mostrar_erro(str(e))
            return
        self.ultimo_resultado_aco = r
        self.painel_aco.desenhar(r)
        self.painel_resultados.setHtml(html_resultados(r.checks_por_grupo))
        self.statusBar().showMessage("Barra de aço verificada.", 4000)

    def gerar_relatorio_aco(self, caminho: str):
        if self.ultimo_resultado_aco is None:
            self.calcular_aco()
        if self.ultimo_resultado_aco is None:
            return
        from estrutcalc.report.memoria import gerar_memoria_aco
        gerar_memoria_aco(self.ultimo_resultado_aco, caminho)
        self.statusBar().showMessage(f"Memória da barra de aço gerada em {caminho}", 6000)

    def _dialogo_relatorio_aco(self):
        c, _ = QFileDialog.getSaveFileName(self, "Gerar memória de cálculo da barra de aço",
                                           f"{self.painel_aco.campo_nome.text()}.pdf", "PDF (*.pdf)")
        if c:
            self.gerar_relatorio_aco(c)

    def calcular_madeira(self):
        self.ultimo_resultado_madeira = None
        try:
            r = calcular_barra_madeira(self.painel_madeira.ler())
        except ValueError as e:
            self.mostrar_erro(str(e))
            return
        self.ultimo_resultado_madeira = r
        self.painel_madeira.desenhar(r)
        self.painel_resultados.setHtml(html_resultados(r.checks_por_grupo))
        self.statusBar().showMessage("Peça de madeira verificada.", 4000)

    def gerar_relatorio_madeira(self, caminho: str):
        if self.ultimo_resultado_madeira is None:
            self.calcular_madeira()
        if self.ultimo_resultado_madeira is None:
            return
        from estrutcalc.report.memoria import gerar_memoria_madeira
        gerar_memoria_madeira(self.ultimo_resultado_madeira, caminho)
        self.statusBar().showMessage(f"Memória da peça de madeira gerada em {caminho}", 6000)

    def _dialogo_relatorio_madeira(self):
        c, _ = QFileDialog.getSaveFileName(self, "Gerar memória de cálculo da peça de madeira",
                                           f"{self.painel_madeira.campo_nome.text()}.pdf", "PDF (*.pdf)")
        if c:
            self.gerar_relatorio_madeira(c)

    # ---------- cena 3D, IFC e DXF ----------
    def _definir_cena(self, cena: list, avisos: list | None = None):
        self.cena = cena
        self.painel_3d.desenhar(cena)
        if avisos:
            self.painel_resultados.setHtml("<h3>Avisos</h3>" + "".join(f"<p>{a}</p>" for a in avisos))

    def montar_cena_3d(self):
        p3 = self.painel_3d
        construtores = {
            "Pórtico": lambda: cena3d.cena_do_portico(self.painel_portico.ler()),
            "Viga": lambda: cena3d.cena_da_viga(self.projeto),
            "Pilar": lambda: cena3d.cena_do_pilar(self.painel_pilar.ler()),
            "Laje": lambda: cena3d.cena_da_laje(self.painel_laje.ler()),
            "Barra de aço": lambda: cena3d.cena_da_barra_aco(self.painel_aco.ler(),
                                                              self.painel_aco.campo_vao.value() or 3.0),
            "Peça de madeira": lambda: cena3d.cena_da_madeira(self.painel_madeira.ler(),
                                                              self.painel_madeira.campo_vao.value() or 3.0),
            "Parede de alvenaria": lambda: cena3d.cena_da_parede(self.painel_alvenaria.ler())}
        cena, cursor = [], 0.0
        try:
            for nome in p3.modulos_marcados():
                grupo = construtores[nome]()
                xs = [x for e in grupo for x in cena3d.malha(e)[0][:, 0]]
                dx = cursor - min(xs)
                for e in grupo:
                    e.p0 = (e.p0[0] + dx, e.p0[1], e.p0[2])
                    e.p1 = (e.p1[0] + dx, e.p1[1], e.p1[2])
                cursor = max(xs) + dx + 2.0
                cena += grupo
        except ValueError as e:
            self.mostrar_erro(str(e))
            return
        self._definir_cena(cena, [] if cena else ["Nenhum módulo marcado para a cena."])
        self.statusBar().showMessage(f"Cena 3D com {len(cena)} elementos.", 4000)

    def limpar_cena_3d(self):
        self._definir_cena([])

    def importar_ifc(self, caminho: str):
        try:
            cena, avisos = io_ifc.importar_ifc(caminho)
        except ValueError as e:
            self.mostrar_erro(str(e))
            return
        self._definir_cena(cena, avisos)
        self.mostrar(self.painel_3d)

    def importar_dxf(self, caminho: str):
        try:
            cena, avisos = io_dxf.importar_dxf(caminho, unidade=self.painel_3d.combo_unidade.currentText(),
                                               plano=self.painel_3d.combo_plano.currentText())
        except ValueError as e:
            self.mostrar_erro(str(e))
            return
        self._definir_cena(cena, avisos)
        self.mostrar(self.painel_3d)

    def _cena_para_exportar(self) -> list | None:
        if not self.cena:
            self.mostrar_erro("A cena 3D está vazia: monte a cena do projeto ou importe um arquivo antes de exportar.")
            return None
        return self.cena

    def exportar_ifc(self, caminho: str):
        cena = self._cena_para_exportar()
        if cena is None:
            return
        try:
            io_ifc.exportar_ifc(cena, caminho, nome_projeto=self.projeto.nome)
        except ValueError as e:
            self.mostrar_erro(str(e))
            return
        self.statusBar().showMessage(f"IFC gravado em {caminho}", 6000)

    def exportar_dxf(self, caminho: str, vista: str = "elevacao"):
        cena = self._cena_para_exportar()
        if cena is None:
            return
        try:
            io_dxf.exportar_dxf(cena, caminho, vista=vista)
        except ValueError as e:
            self.mostrar_erro(str(e))
            return
        self.statusBar().showMessage(f"DXF ({vista}) gravado em {caminho}", 6000)

    # ---------- ponte do IngeTrazo ----------
    def testar_ingetrazo(self):
        try:
            r = self.cliente_ingetrazo.consultar_modelo()
        except ponte.ErroIngeTrazo as e:
            self.mostrar_erro(str(e))
            return
        nomes = ", ".join(r.get("group_names", [])) if isinstance(r, dict) else ""
        self.painel_resultados.setHtml(f"<h3>IngeTrazo conectado</h3><p>Grupos no modelo aberto: {nomes or 'nenhum'}.</p>")
        self.statusBar().showMessage("IngeTrazo conectado.", 4000)

    def enviar_ao_ingetrazo(self):
        cena = self._cena_para_exportar()
        if cena is None:
            return
        try:
            r = self.cliente_ingetrazo.executar_python(ponte.codigo_para_cena(cena))
        except (ponte.ErroIngeTrazo, ValueError) as e:
            self.mostrar_erro(str(e))
            return
        if isinstance(r, dict) and r.get("error"):
            self.mostrar_erro(f"O IngeTrazo recusou o código: {r['error']}")
            return
        self.statusBar().showMessage(
            f"{len(cena)} elementos enviados ao IngeTrazo (Ctrl+Z lá desfaz o envio inteiro).", 8000)

    def ler_do_ingetrazo(self):
        try:
            grupos = ponte.grupos_de_resultado(self.cliente_ingetrazo.executar_python(ponte.codigo_para_ler_modelo()))
        except ponte.ErroIngeTrazo as e:
            self.mostrar_erro(str(e))
            return
        grupos = [g for g in grupos if not g.nome.startswith(ponte.PREFIXO)]
        caixas, avisos = caixas_mod.caixas_de_grupos(grupos)
        if not grupos:
            avisos.append("O modelo do IngeTrazo não tem grupos com geometria (além dos enviados pelo EstrutCALC).")
        elif not caixas:
            avisos.append("Nenhum grupo foi reconhecido: nomeie os grupos ou as camadas com pilar, viga, laje ou parede.")
        self._definir_cena([caixas_mod.elemento_de_caixa(c) for c in caixas], avisos)

    # ---------- descida de cargas ----------
    def calcular_descida_cargas(self):
        self.resultado_cargas = None
        caixas = [caixas_mod.caixa_de_elemento(e) for e in self.cena
                  if e.categoria in ("pilar", "viga", "laje", "parede")]
        if not caixas:
            self.mostrar_erro("A cena não tem pilares, vigas, lajes ou paredes: monte a cena do projeto, importe um IFC "
                              "ou leia o modelo do IngeTrazo (nomeando grupos ou camadas) antes de calcular as cargas.")
            return
        p3 = self.painel_3d
        par = ParametrosCargas(p3.campo_gamma_c.value(), p3.campo_gamma_alv.value(), p3.campo_g_adic.value(),
                               p3.campo_q_laje.value(), p3.campo_tol.value())
        r = descer_cargas(caixas, par)
        self.resultado_cargas = r
        p3.combo_viga_cargas.clear()
        p3.combo_viga_cargas.addItems([v.nome for v in r.vigas])
        p3.combo_pilar_cargas.clear()
        p3.combo_pilar_cargas.addItems([x.nome for x in r.pilares])
        self.painel_resultados.setHtml(html_cargas(r))
        self.statusBar().showMessage("Descida de cargas calculada.", 4000)

    def enviar_viga_ao_modulo(self, nome: str):
        v = next((v for v in (self.resultado_cargas.vigas if self.resultado_cargas else []) if v.nome == nome), None)
        if v is None:
            self.mostrar_erro("Viga não encontrada: calcule a descida de cargas e escolha uma viga da lista.")
            return
        posicoes = sorted(u for _, u in v.apoios)
        vaos = [b - a for a, b in zip(posicoes, posicoes[1:])]
        self.campo_vaos.setText("; ".join(f"{x:g}" for x in vaos))
        self.campo_balanco.setValue(0.0)
        self.campo_g.setValue(round(v.g_linear, 2))
        self.campo_q.setValue(round(v.q_linear, 2))
        self.campo_b.setValue(round(v.secao[0] * 100, 1))
        self.campo_h.setValue(round(v.secao[1] * 100, 1))
        self._confirmar_edicao()
        self.mostrar(self.vista_planta)
        self.statusBar().showMessage(f"Viga {nome} enviada ao módulo Viga (cargas características equivalentes "
                                     "uniformes, com peso próprio).", 8000)

    def enviar_pilar_ao_modulo(self, nome: str):
        x = next((x for x in (self.resultado_cargas.pilares if self.resultado_cargas else []) if x.nome == nome), None)
        if x is None:
            self.mostrar_erro("Pilar não encontrado: calcule a descida de cargas e escolha um pilar da lista.")
            return
        pp = self.painel_pilar
        b, h = sorted((x.secao[0] * 100, x.secao[1] * 100))
        pp.campo_nome.setText(nome)
        pp.campo_b.setValue(b)
        pp.campo_h.setValue(h)
        pp.campo_le_h.setValue(max(x.altura, 0.1))
        pp.campo_le_b.setValue(max(x.altura, 0.1))
        pp.campo_nk.setValue(round(x.ng + x.nq, 1))
        for campo in (pp.campo_ma_h, pp.campo_mb_h, pp.campo_ma_b, pp.campo_mb_b):
            campo.setValue(0.0)
        self.mostrar(pp)
        self.statusBar().showMessage(f"Pilar {nome} enviado ao módulo Pilar (Nk = g + q; momentos zerados).", 8000)

    def capturar_ingetrazo(self):
        try:
            r = self.cliente_ingetrazo.captura_de_tela()
        except ponte.ErroIngeTrazo as e:
            self.mostrar_erro(str(e))
            return
        if not (isinstance(r, dict) and self.painel_3d.mostrar_imagem(r.get("path", ""))):
            self.mostrar_erro("A captura de tela do IngeTrazo não pôde ser carregada.")

    def desfazer_ingetrazo(self):
        try:
            self.cliente_ingetrazo.desfazer()
        except ponte.ErroIngeTrazo as e:
            self.mostrar_erro(str(e))
            return
        self.statusBar().showMessage("Passo desfeito no IngeTrazo.", 4000)

    def _dialogo_importar_ifc(self):
        c, _ = QFileDialog.getOpenFileName(self, "Importar IFC", "", "IFC (*.ifc)")
        if c:
            self.importar_ifc(c)

    def _dialogo_importar_dxf(self):
        c, _ = QFileDialog.getOpenFileName(self, "Importar DXF (eixos de barras)", "", "DXF (*.dxf)")
        if c:
            self.importar_dxf(c)

    def _dialogo_exportar_ifc(self):
        c, _ = QFileDialog.getSaveFileName(self, "Exportar IFC", f"{self.projeto.nome}.ifc", "IFC (*.ifc)")
        if c:
            self.exportar_ifc(c)

    def _dialogo_exportar_dxf(self, vista: str):
        c, _ = QFileDialog.getSaveFileName(self, f"Exportar DXF ({vista})", f"{self.projeto.nome}-{vista}.dxf",
                                           "DXF (*.dxf)")
        if c:
            self.exportar_dxf(c, vista)

    def calcular_alvenaria(self):
        self.ultimo_resultado_alvenaria = None
        try:
            r = calcular_parede(self.painel_alvenaria.ler())
        except ValueError as e:
            self.mostrar_erro(str(e))
            return
        self.ultimo_resultado_alvenaria = r
        self.painel_alvenaria.desenhar(r)
        self.painel_resultados.setHtml(html_resultados(r.checks_por_grupo))
        self.statusBar().showMessage("Parede de alvenaria verificada.", 4000)

    def gerar_relatorio_alvenaria(self, caminho: str):
        if self.ultimo_resultado_alvenaria is None:
            self.calcular_alvenaria()
        if self.ultimo_resultado_alvenaria is None:
            return
        from estrutcalc.report.memoria import gerar_memoria_alvenaria
        gerar_memoria_alvenaria(self.ultimo_resultado_alvenaria, caminho)
        self.statusBar().showMessage(f"Memória da parede gerada em {caminho}", 6000)

    def _dialogo_relatorio_alvenaria(self):
        c, _ = QFileDialog.getSaveFileName(self, "Gerar memória de cálculo da parede de alvenaria",
                                           f"{self.painel_alvenaria.campo_nome.text()}.pdf", "PDF (*.pdf)")
        if c:
            self.gerar_relatorio_alvenaria(c)

    def calcular_sapata_ui(self):
        self.ultimo_resultado_sapata = None
        try:
            r = calcular_sapata(self.painel_fundacoes.ler())
        except ValueError as e:
            self.mostrar_erro(str(e))
            return
        self.ultimo_resultado_sapata = r
        self.ligar_barras()
        self.painel_fundacoes.desenhar(r)
        self.painel_resultados.setHtml(html_resultados(r.checks_por_grupo))
        self.statusBar().showMessage("Sapata dimensionada e verificada.", 4000)

    def _resultado_sapata(self):
        if self.ultimo_resultado_sapata is None:
            self.calcular_sapata_ui()
        return self.ultimo_resultado_sapata

    def gerar_relatorio_sapata(self, caminho: str):
        r = self._resultado_sapata()
        if r is None:
            return
        from estrutcalc.report.memoria import gerar_memoria_sapata
        gerar_memoria_sapata(r, caminho)
        self.statusBar().showMessage(f"Memória da sapata gerada em {caminho}", 6000)

    def exportar_prancha_sapata_dxf(self, caminho: str):
        r = self._resultado_sapata()
        if r is None:
            return
        from estrutcalc.io.dxf_sapata import exportar_dxf_sapata
        exportar_dxf_sapata(r, caminho)
        self.statusBar().showMessage(f"Prancha DXF gerada em {caminho}", 6000)

    def exportar_prancha_sapata_pdf(self, caminho: str):
        r = self._resultado_sapata()
        if r is None:
            return
        from estrutcalc.report.prancha_pdf import gerar_prancha_pdf
        gerar_prancha_pdf(r, caminho)
        self.statusBar().showMessage(f"Prancha PDF gerada em {caminho}", 6000)

    def _dialogo_relatorio_sapata(self):
        c, _ = QFileDialog.getSaveFileName(self, "Memória de cálculo da sapata",
                                           f"{self.painel_fundacoes.campo_nome.text()}.pdf", "PDF (*.pdf)")
        if c:
            self.gerar_relatorio_sapata(c)

    def _dialogo_prancha_sapata_dxf(self):
        c, _ = QFileDialog.getSaveFileName(self, "Prancha da sapata (DXF)",
                                           f"{self.painel_fundacoes.campo_nome.text()}-prancha.dxf", "DXF (*.dxf)")
        if c:
            self.exportar_prancha_sapata_dxf(c)

    def _dialogo_prancha_sapata_pdf(self):
        c, _ = QFileDialog.getSaveFileName(self, "Prancha da sapata (PDF)",
                                           f"{self.painel_fundacoes.campo_nome.text()}-prancha.pdf", "PDF (*.pdf)")
        if c:
            self.exportar_prancha_sapata_pdf(c)

    def calcular(self):
        if self.abas.currentWidget() in (self.painel_lancamento, self.painel_vistas):
            return self.calcular_lancamento()
        if self.abas.currentWidget() is self.painel_edificio:
            return self.calcular_edificio_ui()
        if self.abas.currentWidget() is self.painel_desenho:
            return None
        for tipo_f, painel_f in self.paineis_fund.items():
            if self.abas.currentWidget() is painel_f:
                return self.calcular_fundacao(tipo_f)
        if self.abas.currentWidget() is self.painel_fundacoes:
            return self.calcular_sapata_ui()
        if self.abas.currentWidget() is self.painel_alvenaria:
            return self.calcular_alvenaria()
        if self.abas.currentWidget() is self.painel_madeira:
            return self.calcular_madeira()
        if self.abas.currentWidget() is self.painel_aco:
            return self.calcular_aco()
        if self.abas.currentWidget() is self.painel_portico:
            return self.calcular_portico()
        if self.abas.currentWidget() is self.painel_pilar:
            return self.calcular_pilar()
        if self.abas.currentWidget() is self.painel_laje:
            return self.calcular_laje()
        self.ultimo_resultado = None
        if not self._confirmar_edicao():
            return
        try:
            r = calcular_projeto(self.projeto)
        except ValueError as e:
            self.mostrar_erro(str(e))
            return
        self.ultimo_resultado = r
        self.ligar_barras()
        self.painel_resultados.setHtml(html_resultados(r.checks_por_grupo))
        self.vista_diagramas.desenhar(r)
        self.statusBar().showMessage("Cálculo concluído.", 4000)

    def novo_projeto(self):
        if not self.pode_descartar():
            return
        self.painel_lancamento.de_dict(None)
        self.painel_vistas.limpar()
        self.barras = {}
        self.resultado_lancamento = None
        self.painel_resultados.clear()
        self.fechar_avulsas()
        self.dock_resultados.hide()
        self.caminho_atual = None
        self.pilha_desfazer.clear()
        self.ultimo_resultado = None
        self.ultimo_resultado_laje = None
        self.ultimo_resultado_pilar = None
        self.painel_laje.escrever(Laje())
        self.painel_pilar.escrever(Pilar())
        self.ultimo_resultado_portico = None
        self.painel_portico.escrever(Portico())
        self.ultimo_resultado_aco = None
        self.painel_aco.escrever(BarraAco())
        self.ultimo_resultado_madeira = None
        self.painel_madeira.escrever(BarraMadeira())
        self.ultimo_resultado_alvenaria = None
        self.painel_alvenaria.escrever(ParedeAlvenaria())
        self.ultimo_resultado_sapata = None
        self.painel_fundacoes.escrever(Sapata())
        self.fundacoes_limpar()
        self.edificio_limpar()
        self.desenho_de_dict(None)
        self._aplicar(projeto_padrao())
        self.guia.reiniciar()

    def salvar_projeto(self, caminho: str):
        if not self._confirmar_edicao():
            return
        try:
            salvar(replace(self.projeto, laje=self.painel_laje.para_dict(), pilar=self.painel_pilar.para_dict(),
                                  portico=self.painel_portico.para_dict(), barra_aco=self.painel_aco.para_dict(),
                                  barra_madeira=self.painel_madeira.para_dict(),
                                  parede_alvenaria=self.painel_alvenaria.para_dict(),
                                  sapata=self.painel_fundacoes.para_dict(), fundacoes=self.fundacoes_para_dict(),
                                  edificio=self.edificio_para_dict(), desenho2d=self.desenho_para_dict(),
                                  barras=self.barras or None,
                                  modelo=self.painel_lancamento.para_dict()), caminho)
        except ErroProjeto as e:
            self.mostrar_erro(str(e))
            return
        self.caminho_atual = caminho
        self.painel_lancamento.alterado = False
        self.guia.agendar()
        self.statusBar().showMessage(f"Projeto salvo em {caminho}", 4000)

    def abrir_projeto(self, caminho: str):
        if not self.pode_descartar():
            return
        try:
            p = abrir(caminho)
            barras = ler_edicoes(p.barras)
            self.painel_lancamento.de_dict(p.modelo)
        except (ErroProjeto, ValueError) as e:
            self.mostrar_erro(str(e))
            return
        self.barras = barras
        self.painel_vistas.limpar()
        self.resultado_lancamento = None
        self.fechar_avulsas()
        self.caminho_atual = caminho
        self.pilha_desfazer.clear()
        self.ultimo_resultado = None
        self.ultimo_resultado_laje = None
        self.ultimo_resultado_pilar = None
        self.ultimo_resultado_portico = None
        self.ultimo_resultado_aco = None
        self.ultimo_resultado_madeira = None
        self.ultimo_resultado_alvenaria = None
        self.ultimo_resultado_sapata = None
        for k_ in self.resultados_fund:
            self.resultados_fund[k_] = None
        laje, pilar, portico, aco, madeira = p.laje, p.pilar, p.portico, p.barra_aco, p.barra_madeira
        alvenaria, sapata, fundacoes, edificio, desenho2d = p.parede_alvenaria, p.sapata, p.fundacoes, p.edificio, p.desenho2d
        p = replace(p, laje=None, pilar=None, portico=None, barra_aco=None, barra_madeira=None,
                    parede_alvenaria=None, sapata=None, fundacoes=None, edificio=None, desenho2d=None, barras=None, modelo=None)
        self._aplicar(p)
        if laje:
            self.painel_laje.de_dict(laje)
        if pilar:
            self.painel_pilar.de_dict(pilar)
        if portico:
            self.painel_portico.de_dict(portico)
        if aco:
            self.painel_aco.de_dict(aco)
        if madeira:
            self.painel_madeira.de_dict(madeira)
        if alvenaria:
            self.painel_alvenaria.de_dict(alvenaria)
        if sapata:
            self.painel_fundacoes.de_dict(sapata)
        else:
            self.painel_fundacoes.escrever(Sapata())
            self.painel_fundacoes.desenhar(None)
        self.fundacoes_de_dict(fundacoes)
        self.resultado_edificio = None
        self.edificio_de_dict(edificio)
        self.desenho_de_dict(desenho2d)
        if self.painel_lancamento.para_dict() is None:          # projeto de versão anterior ou só com cálculos avulsos
            if edificio and edificio.get("pilares"):
                self.mostrar(self.painel_edificio)
            self.mostrar(self.vista_planta)
        else:
            self.mostrar(self.painel_lancamento)
        self.guia.reiniciar()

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
        QMessageBox.information(self, "EstrutCALC", "EstrutCALC 0.3.0 — software livre (MIT).\n\n" + AVISO)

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

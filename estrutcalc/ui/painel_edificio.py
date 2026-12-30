"""Aba "Edifício": pavimento tipo (gerador de grade ou desenho com o mouse), tabelas editáveis, isométrica, resultados e fundações sugeridas."""
import re

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QScrollArea,
                               QSpinBox, QSplitter, QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget)

from estrutcalc.cad import geom as g
from estrutcalc.cad.comandos import Selecao
from estrutcalc.cad.comandos_edificio import SessaoEdificio
from estrutcalc.core import pavimento as pv
from estrutcalc.core import pavimento_cad as pc
from estrutcalc.core.desenho_pavimento import desenhar_fundacoes, desenhar_isometrica, desenhar_planta
from estrutcalc.design.fundacoes2 import TIPOS_ESTACA
from estrutcalc.ui.cad_canvas import CanvasCAD

FERRAMENTAS = ("Selecionar", "Pilar", "Viga", "Laje", "Apagar")
PASSO = 0.05
TOL_SNAP = 0.3


def _spin(minimo, maximo, valor, casas=2, passo=1.0):
    s = QDoubleSpinBox()
    s.setRange(minimo, maximo)
    s.setDecimals(casas)
    s.setSingleStep(passo)
    s.setValue(valor)
    return s


def _numeros(texto: str, rotulo: str) -> list:
    saida = []
    for t in [t for t in re.split(r"[;\s]+", texto.strip().replace(",", ".")) if t]:
        try:
            saida.append(float(t))
        except ValueError:
            raise ValueError(f'O {rotulo} "{t}" não é um número válido.') from None
    return saida


CMDS_CAD = (("Mover", "MOVER"), ("Copiar", "COPIAR"), ("Girar 90°", "ROTACIONAR"), ("Espelhar", "ESPELHAR"), ("Matriz", "MATRIZ"),
            ("Esticar", "ESTICAR"), ("Apagar", "APAGAR"))


class ControladorEdificio:
    """Liga a tela CAD ao pavimento: cliques das ferramentas, comandos de edição, captura de pontos e seleção por janela."""

    def __init__(self, painel):
        self.p = painel
        self.ultimo_comando = ""

    def desenhar(self, ax):
        p = self.p
        destaques = {n: "#8ec1f5" for n in p.selecao_multipla}
        desenhar_planta(ax, p.ed, p.selecao, destaques)
        ax.set_title(f"{p.ed.nome}: pavimento tipo ({len(p.ed.pilares)} pilares, {len(p.ed.vigas)} vigas, {len(p.ed.lajes)} lajes)", fontsize=8)

    def limites(self):
        ed = self.p.ed
        if not ed.pilares and not ed.lajes:
            return (-1.0, -1.0, 12.0, 9.0)
        xs = [q.x for q in ed.pilares] + [lj.x0 for lj in ed.lajes] + [lj.x1 for lj in ed.lajes]
        ys = [q.y for q in ed.pilares] + [lj.y0 for lj in ed.lajes] + [lj.y1 for lj in ed.lajes]
        return (min(xs) - 0.5, min(ys) - 0.5, max(xs) + 0.5, max(ys) + 0.5)

    def base_atual(self):
        s = self.p.sessao
        return s.prompt.base if s.ativo and s.prompt is not None else None

    def passo_grade(self):
        return PASSO

    def snap(self, pt, tol, base):
        ed, melhor, dm = self.p.ed, None, tol
        cand = []
        for q in ed.pilares:
            cand += [((q.x, q.y), "centro")] + [((q.x + sx * q.bx / 2, q.y + sy * q.by / 2), "fim") for sx in (-1, 1) for sy in (-1, 1)]
        for v in ed.vigas:
            try:
                a, b = pv.extremos_viga(ed, v)
            except ValueError:
                continue
            cand.append((((a.x + b.x) / 2, (a.y + b.y) / 2), "medio"))
        for lj in ed.lajes:
            cand += [((x, y), "fim") for x in (lj.x0, lj.x1) for y in (lj.y0, lj.y1)] + [(((lj.x0 + lj.x1) / 2, (lj.y0 + lj.y1) / 2), "medio")]
        for q, tipo in cand:
            d = g.dist(pt, q)
            if d < dm:
                melhor, dm = (q, tipo), d
        return melhor

    def ao_clicar(self, raw, pt):
        s = self.p.sessao
        if s.ativo:
            tipo = s.prompt.tipo
            if tipo in ("selecao", "objeto"):
                alvo = pv.elemento_mais_proximo(self.p.ed, raw[0], raw[1])
                if alvo is None:
                    self.p.escrever_log("Nenhum elemento neste ponto.")
                    return
                self.p.responder(s.entrada(Selecao([alvo[1]], ponto=raw)))
            elif tipo in ("ponto", "pontonum"):
                self.p.responder(s.entrada(pt))
            return
        self.p.clicar(pt[0], pt[1])

    def ao_janela(self, p1, p2):
        nomes = pc.na_janela(self.p.ed, p1, p2)
        s = self.p.sessao
        if s.ativo:
            if s.prompt.tipo == "selecao":
                self.p.responder(s.entrada(Selecao(nomes)))
            return
        self.p.selecao_multipla = set(nomes)
        self.p.rotulo_status.setText(f"{len(nomes)} elemento(s) selecionado(s) (use um comando CAD ou Delete).")
        self.p.redesenhar_planta()

    def ao_mover(self, pt):
        self.p.rotulo_coord.setText(f"x = {pt[0]:.3f}   y = {pt[1]:.3f}")
        return self.p.sessao.preview(pt), ""

    def ao_enter(self):
        if self.p.sessao.ativo:
            self.p.responder(self.p.sessao.entrada(""))
        elif self.ultimo_comando:
            self.p.comando(self.ultimo_comando)

    def ao_cancelar(self):
        self.p.responder(self.p.sessao.cancelar())
        self.p.selecao_multipla.clear()
        self.p._pendente = None
        self.p.redesenhar_planta()

    def ao_tecla(self, tecla):
        if tecla == "delete" and not self.p.sessao.ativo and self.p.selecao_multipla:
            self.p.comando("APAGAR")

    def ao_mensagem(self, msg):
        self.p.escrever_log(msg)


class PainelEdificio(QWidget):
    calcular_pedido = Signal()
    elemento_selecionado = Signal(str)          # nome do elemento calculado (ex.: "V3@2") ou "fund:<i>"

    def __init__(self):
        super().__init__()
        self.ed = pv.Edificio()                  # começa vazio: o usuário gera a grade ou desenha
        self.resultado = None
        self.ferramenta = "Selecionar"
        self.selecao: str | None = None
        self._pendente = None                   # primeiro clique da viga (nome do pilar) ou da laje ((x, y))
        padrao = pv.Edificio()

        self.campo_nome = QLineEdit(padrao.nome)
        self.campo_npav = QSpinBox()
        self.campo_npav.setRange(1, 60)
        self.campo_npav.setValue(padrao.n_pavimentos)
        self.campo_pe = _spin(2, 8, padrao.pe_direito, 2, 0.1)
        self.campo_cobertura = QCheckBox("O último pavimento é cobertura")
        self.campo_cobertura.setChecked(padrao.cobertura)
        self.campo_g = _spin(0, 50, padrao.g_adicional, 2, 0.1)
        self.campo_q = _spin(0, 50, padrao.q, 2, 0.5)
        self.campo_g_cob = _spin(0, 50, padrao.g_cobertura, 2, 0.1)
        self.campo_q_cob = _spin(0, 50, padrao.q_cobertura, 2, 0.1)
        self.campo_gamma_alv = _spin(5, 25, padrao.gamma_alvenaria, 1, 1)
        self.campo_sigma = _spin(0.01, 5, padrao.sigma_adm_MPa, 3, 0.05)
        self.campo_estacas = QCheckBox("Usar fundação em estacas (bloco sobre estacas)")
        self.campo_carga_est = _spin(10, 20000, padrao.carga_adm_estaca, 0, 50)
        self.campo_diam_est = _spin(10, 200, padrao.diam_estaca * 100, 0, 5)
        self.combo_tipo_est = QComboBox()
        self.combo_tipo_est.addItems(list(TIPOS_ESTACA))
        self.campo_fck = _spin(20, 50, padrao.fck_MPa, 0, 5)
        self.combo_classe = QComboBox()
        self.combo_classe.addItems(["I", "II", "III", "IV"])
        self.combo_classe.setCurrentText(padrao.classe)
        # gerador
        self.campo_vaos_x = QLineEdit("5; 4")
        self.campo_vaos_y = QLineEdit("4; 3")
        self.campo_bx = _spin(14, 200, 25, 0, 1)
        self.campo_by = _spin(14, 200, 40, 0, 1)
        self.campo_bv = _spin(10, 100, 20, 0, 1)
        self.campo_hv = _spin(20, 200, 50, 0, 5)
        self.campo_hl = _spin(6, 40, 12, 0, 1)
        self.campo_alv = QCheckBox("Alvenaria sobre as vigas do perímetro")

        form_w = QWidget()
        f = QFormLayout(form_w)

        def linha(rotulo, campo, unidade=""):
            h = QHBoxLayout()
            h.setContentsMargins(0, 0, 0, 0)
            h.addWidget(campo)
            h.addWidget(QLabel(unidade))
            cont = QWidget()
            cont.setLayout(h)
            f.addRow(rotulo, cont)

        linha("Nome", self.campo_nome)
        linha("Pavimentos", self.campo_npav)
        linha("Pé-direito", self.campo_pe, "m")
        f.addRow(self.campo_cobertura)
        linha("g adicional (pavimento tipo)", self.campo_g, "kN/m²")
        linha("q (pavimento tipo)", self.campo_q, "kN/m²")
        linha("g da cobertura", self.campo_g_cob, "kN/m²")
        linha("q da cobertura", self.campo_q_cob, "kN/m²")
        linha("Peso específico da alvenaria", self.campo_gamma_alv, "kN/m³")
        linha("Tensão admissível do solo", self.campo_sigma, "MPa")
        f.addRow(self.campo_estacas)
        linha("Carga admissível da estaca", self.campo_carga_est, "kN")
        linha("Diâmetro da estaca", self.campo_diam_est, "cm")
        linha("Tipo de estaca", self.combo_tipo_est)
        linha("fck", self.campo_fck, "MPa")
        linha("Agressividade", self.combo_classe, "classe")
        f.addRow(QLabel("<b>Gerador de grade</b> (substitui o pavimento)"))
        linha("Vãos em x (separe por ;)", self.campo_vaos_x, "m")
        linha("Vãos em y", self.campo_vaos_y, "m")
        linha("Pilar bx × by", self.campo_bx, "cm")
        linha("", self.campo_by, "cm (by)")
        linha("Viga b × h", self.campo_bv, "cm")
        linha("", self.campo_hv, "cm (h)")
        linha("Espessura das lajes", self.campo_hl, "cm")
        f.addRow(self.campo_alv)
        b_gerar = QPushButton("Gerar grade")
        b_gerar.clicked.connect(self.gerar)
        f.addRow(b_gerar)
        f.addRow(QLabel("<b>Desenho na planta</b> (clique na aba Planta)"))
        self.botoes_ferr = {}
        caixa = QHBoxLayout()
        for nome in FERRAMENTAS:
            b = QPushButton(nome)
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, n=nome: self.definir_ferramenta(n))
            self.botoes_ferr[nome] = b
            caixa.addWidget(b)
        cont = QWidget()
        cont.setLayout(caixa)
        f.addRow(cont)
        self.botoes_ferr["Selecionar"].setChecked(True)
        self.rotulo_status = QLabel("Selecionar: clique num elemento da planta.")
        self.rotulo_status.setWordWrap(True)
        f.addRow(self.rotulo_status)
        b_calc = QPushButton("Calcular edifício")
        b_calc.clicked.connect(self.calcular_pedido.emit)
        f.addRow(b_calc)
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setWidget(form_w)

        self.abas = QTabWidget()
        self.selecao_multipla: set = set()
        self.sessao = SessaoEdificio(self.ed)
        self.sessao.ao_modificar = self._apos_edicao_cad
        self.ctrl = ControladorEdificio(self)
        self.canvas_planta = CanvasCAD(self.ctrl)
        self.abas.addTab(self._montar_aba_planta(), "Planta (desenho)")
        self.tab_pilares = self._tabela(["Nome", "x (m)", "y (m)", "bx (cm)", "by (cm)", "Divisa"])
        self.tab_vigas = self._tabela(["Nome", "Pilar 1", "Pilar 2", "b (cm)", "h (cm)", "Alvenaria"])
        self.tab_lajes = self._tabela(["Nome", "x0 (m)", "y0 (m)", "x1 (m)", "y1 (m)", "h (cm)"])
        tabs_dados = QTabWidget()
        tabs_dados.addTab(self.tab_pilares, "Pilares")
        tabs_dados.addTab(self.tab_vigas, "Vigas")
        tabs_dados.addTab(self.tab_lajes, "Lajes")
        self.abas.addTab(tabs_dados, "Tabelas")
        self.fig_iso = Figure(figsize=(6, 5), layout="constrained")
        self.ax_iso = self.fig_iso.add_subplot(projection="3d")
        self.canvas_iso = FigureCanvasQTAgg(self.fig_iso)
        self.campo_colorir = QCheckBox("Colorir por aproveitamento (após calcular)")
        self.campo_colorir.toggled.connect(lambda _=False: self.redesenhar_iso())
        iso_w = QWidget()
        lay = QVBoxLayout(iso_w)
        lay.addWidget(self.campo_colorir)
        lay.addWidget(self.canvas_iso)
        self.abas.addTab(iso_w, "Isométrica")
        self.tab_res = self._tabela(["Pav.", "Tipo", "Elemento", "Status", "Resumo"])
        self.tab_res.cellClicked.connect(self._ao_clicar_resultado)
        self.abas.addTab(self.tab_res, "Resultados")
        self.fig_fund = Figure(figsize=(6, 4), layout="constrained")
        self.ax_fund = self.fig_fund.add_subplot(1, 1, 1)
        self.canvas_fund = FigureCanvasQTAgg(self.fig_fund)
        self.tab_fund = self._tabela(["Tipo", "Pilares", "Dimensões", "Status", "Observação"])
        self.tab_fund.cellClicked.connect(lambda r, _c: self.elemento_selecionado.emit(f"fund:{r}"))
        fund_w = QSplitter(Qt.Vertical)
        fund_w.addWidget(self.canvas_fund)
        fund_w.addWidget(self.tab_fund)
        self.abas.addTab(fund_w, "Fundações")

        divisor = QSplitter()
        divisor.addWidget(rolagem)
        divisor.addWidget(self.abas)
        divisor.setStretchFactor(1, 1)
        raiz = QVBoxLayout(self)
        raiz.addWidget(divisor)
        for t, nome in ((self.tab_pilares, "p"), (self.tab_vigas, "v"), (self.tab_lajes, "l")):
            t.itemChanged.connect(lambda item, n=nome: self._ao_editar(n, item))
        self._atualizar_tudo()
        self.canvas_planta.zoom_extensao()

    # ------------------------------------------------------------ aba da planta com ferramentas CAD
    def _montar_aba_planta(self) -> QWidget:
        linha = QHBoxLayout()
        self.botoes_cad = {}
        for nome, cmd in CMDS_CAD:
            b = QPushButton(nome)
            b.clicked.connect(lambda _=False, c=cmd: self.comando(c))
            self.botoes_cad[cmd] = b
            linha.addWidget(b)
        for nome, fn in (("Desfazer", lambda: self.comando("DESFAZER")), ("Refazer", lambda: self.comando("REFAZER")),
                         ("Zoom extensão", lambda: self.canvas_planta.zoom_extensao())):
            b = QPushButton(nome)
            b.clicked.connect(lambda _=False, f=fn: f())
            linha.addWidget(b)
        self.chk_ortho = QCheckBox("Ortogonal (F8)")
        self.chk_ortho.toggled.connect(lambda v: setattr(self.canvas_planta, "ortho", v))
        self.chk_snap = QCheckBox("Captura (F3)")
        self.chk_snap.setChecked(True)
        self.chk_snap.toggled.connect(lambda v: setattr(self.canvas_planta, "snap_ativo", v))
        linha.addWidget(self.chk_ortho)
        linha.addWidget(self.chk_snap)
        linha.addStretch(1)
        self.rotulo_prompt = QLabel("Comando:")
        self.rotulo_coord = QLabel("x = 0.000   y = 0.000")
        self.linha_cmd = QLineEdit()
        self.linha_cmd.setPlaceholderText("Comandos: M, CO, RO, MI, AR, S (esticar), E, PILAR, V, LAJE, U, REDO  |  pontos: x,y  @dx,dy  @d<ângulo")
        self.linha_cmd.returnPressed.connect(self._enviar_linha)
        self.log_cmd = QPlainTextEdit()
        self.log_cmd.setReadOnly(True)
        self.log_cmd.setMaximumHeight(70)
        v = QVBoxLayout()
        v.addLayout(linha)
        v.addWidget(self.canvas_planta, 1)
        v.addWidget(self.log_cmd)
        info = QHBoxLayout()
        info.addWidget(self.rotulo_prompt, 1)
        info.addWidget(self.rotulo_coord)
        v.addLayout(info)
        v.addWidget(self.linha_cmd)
        w = QWidget()
        w.setLayout(v)
        return w

    def escrever_log(self, msg: str) -> None:
        if msg:
            self.log_cmd.appendPlainText(msg)

    def comando(self, nome: str) -> None:
        if nome not in ("DESFAZER", "REFAZER"):
            self.ctrl.ultimo_comando = nome
            if not self.sessao.ativo and self.selecao_multipla:
                self.sessao.sel = set(self.selecao_multipla)          # seleção prévia (substantivo-verbo)
        self.responder(self.sessao.iniciar(nome))

    def responder(self, resp) -> None:
        if resp.mensagem:
            self.escrever_log(resp.mensagem)
            self.rotulo_status.setText(resp.mensagem)
        self.rotulo_prompt.setText(resp.prompt.texto if resp.prompt is not None else "Comando:")
        if not self.sessao.ativo:
            self.selecao_multipla.clear()
        self.canvas_planta.redesenhar()

    def _enviar_linha(self) -> None:
        texto = self.linha_cmd.text()
        self.linha_cmd.clear()
        if texto:
            self.escrever_log(f"> {texto}")
        base = self.ctrl.base_atual()
        direcao = g.angulo(base, self.canvas_planta.cursor) if base is not None else None
        if not self.sessao.ativo and texto.strip():
            self.ctrl.ultimo_comando = texto.strip()
            if self.selecao_multipla:
                self.sessao.sel = set(self.selecao_multipla)          # seleção prévia (substantivo-verbo)
        self.responder(self.sessao.digitar(texto, direcao))

    def _apos_edicao_cad(self) -> None:
        """Chamado pela sessão depois de cada alteração (inclusive desfazer/refazer): invalida o resultado e redesenha tudo."""
        self.resultado = None
        self.selecao, self._pendente = None, None
        self._atualizar_tudo()

    def _com_historico(self, f, *args):
        """Executa uma edição legada (clique de ferramenta, gerador, tabela) registrando-a no desfazer/refazer."""
        antes = self.sessao._snap()
        r = f(*args)
        if self.sessao._snap() != antes:
            self.sessao.registrar_edicao_externa(antes)
        return r

    # ------------------------------------------------------------ utilitários de tabela
    @staticmethod
    def _tabela(cabecalho: list) -> QTableWidget:
        t = QTableWidget(0, len(cabecalho))
        t.setHorizontalHeaderLabels(cabecalho)
        t.horizontalHeader().setStretchLastSection(True)
        return t

    def _preencher(self, tabela: QTableWidget, linhas: list, editavel=True) -> None:
        tabela.blockSignals(True)
        tabela.setRowCount(len(linhas))
        for i, lin in enumerate(linhas):
            for j, v in enumerate(lin):
                it = QTableWidgetItem(str(v))
                if not editavel:
                    it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                tabela.setItem(i, j, it)
        tabela.blockSignals(False)

    def _atualizar_tabelas(self) -> None:
        ed = self.ed
        self._preencher(self.tab_pilares, [(p.nome, f"{p.x:g}", f"{p.y:g}", f"{p.bx * 100:g}", f"{p.by * 100:g}", p.divisa) for p in ed.pilares])
        self._preencher(self.tab_vigas, [(v.nome, v.p1, v.p2, f"{v.b * 100:g}", f"{v.h * 100:g}", "sim" if v.alvenaria else "não") for v in ed.vigas])
        self._preencher(self.tab_lajes, [(l_.nome, f"{l_.x0:g}", f"{l_.y0:g}", f"{l_.x1:g}", f"{l_.y1:g}", f"{l_.h * 100:g}") for l_ in ed.lajes])

    def _ao_editar(self, qual: str, item: QTableWidgetItem) -> None:
        self._com_historico(self._ao_editar_interno, qual, item)

    def _ao_editar_interno(self, qual: str, item: QTableWidgetItem) -> None:
        i, j, txt = item.row(), item.column(), item.text().strip()
        try:
            if qual == "p":
                p = self.ed.pilares[i]
                if j == 0:
                    antigo, p.nome = p.nome, txt
                    for v in self.ed.vigas:
                        v.p1 = txt if v.p1 == antigo else v.p1
                        v.p2 = txt if v.p2 == antigo else v.p2
                elif j in (1, 2):
                    setattr(p, "x" if j == 1 else "y", float(txt.replace(",", ".")))
                elif j in (3, 4):
                    setattr(p, "bx" if j == 3 else "by", float(txt.replace(",", ".")) / 100)
                else:
                    if txt not in ("", "x0", "x1", "y0", "y1"):
                        raise ValueError('Divisa deve ser vazio, x0, x1, y0 ou y1.')
                    p.divisa = txt
            elif qual == "v":
                v = self.ed.vigas[i]
                if j == 0:
                    v.nome = txt
                elif j in (1, 2):
                    pv.pilar_por_nome(self.ed, txt)
                    setattr(v, "p1" if j == 1 else "p2", txt)
                elif j in (3, 4):
                    setattr(v, "b" if j == 3 else "h", float(txt.replace(",", ".")) / 100)
                else:
                    v.alvenaria = txt.lower() in ("sim", "s", "1", "true", "x")
            else:
                l_ = self.ed.lajes[i]
                if j == 0:
                    l_.nome = txt
                else:
                    v = float(txt.replace(",", "."))
                    setattr(l_, ("x0", "y0", "x1", "y1", "h")[j - 1], v / 100 if j == 5 else v)
            pv.validar(self.ed)
            self.rotulo_status.setText("Valor atualizado.")
        except ValueError as e:
            self.rotulo_status.setText(f"Valor não aceito: {e}")
        self.resultado = None
        self._atualizar_tabelas()
        self.redesenhar_planta()
        self.redesenhar_iso()

    # ------------------------------------------------------------ modelo <-> formulário
    def ler(self) -> pv.Edificio:
        ed = self.ed
        ed.nome = self.campo_nome.text() or "Edifício"
        ed.n_pavimentos, ed.pe_direito, ed.cobertura = self.campo_npav.value(), self.campo_pe.value(), self.campo_cobertura.isChecked()
        ed.g_adicional, ed.q, ed.g_cobertura, ed.q_cobertura = self.campo_g.value(), self.campo_q.value(), self.campo_g_cob.value(), self.campo_q_cob.value()
        ed.gamma_alvenaria, ed.sigma_adm_MPa = self.campo_gamma_alv.value(), self.campo_sigma.value()
        ed.usar_estacas, ed.carga_adm_estaca = self.campo_estacas.isChecked(), self.campo_carga_est.value()
        ed.diam_estaca, ed.tipo_estaca = self.campo_diam_est.value() / 100, self.combo_tipo_est.currentText()
        ed.fck_MPa, ed.classe = self.campo_fck.value(), self.combo_classe.currentText()
        return ed

    def escrever(self, ed: pv.Edificio) -> None:
        self.ed = ed
        self.sessao.ed = ed
        self.sessao._passado.clear()
        self.sessao._futuro.clear()
        self.selecao_multipla.clear()
        self.campo_nome.setText(ed.nome)
        self.campo_npav.setValue(ed.n_pavimentos)
        self.campo_pe.setValue(ed.pe_direito)
        self.campo_cobertura.setChecked(ed.cobertura)
        for c, v in ((self.campo_g, ed.g_adicional), (self.campo_q, ed.q), (self.campo_g_cob, ed.g_cobertura), (self.campo_q_cob, ed.q_cobertura),
                     (self.campo_gamma_alv, ed.gamma_alvenaria), (self.campo_sigma, ed.sigma_adm_MPa), (self.campo_carga_est, ed.carga_adm_estaca),
                     (self.campo_diam_est, ed.diam_estaca * 100), (self.campo_fck, ed.fck_MPa)):
            c.setValue(v)
        self.campo_estacas.setChecked(ed.usar_estacas)
        self.combo_tipo_est.setCurrentText(ed.tipo_estaca)
        self.combo_classe.setCurrentText(ed.classe)
        self.resultado = None
        self.selecao, self._pendente = None, None
        self._atualizar_tudo()
        self.canvas_planta.zoom_extensao()

    def para_dict(self) -> dict:
        return pv.para_dict(self.ler())

    def de_dict(self, dados: dict) -> None:
        self.escrever(pv.de_dict(dados))

    # ------------------------------------------------------------ gerador
    def gerar(self) -> None:
        self._com_historico(self._gerar_interno)
        self.canvas_planta.zoom_extensao()

    def _gerar_interno(self) -> None:
        try:
            novo = pv.gerar_grade(_numeros(self.campo_vaos_x.text(), "vão em x"), _numeros(self.campo_vaos_y.text(), "vão em y"),
                                  self.campo_bx.value() / 100, self.campo_by.value() / 100, self.campo_bv.value() / 100, self.campo_hv.value() / 100,
                                  self.campo_hl.value() / 100, self.campo_alv.isChecked())
        except ValueError as e:
            self.rotulo_status.setText(str(e))
            return
        ed = self.ler()
        ed.pilares, ed.vigas, ed.lajes = novo.pilares, novo.vigas, novo.lajes
        self.resultado, self.selecao, self._pendente = None, None, None
        self.rotulo_status.setText(f"Grade gerada: {len(ed.pilares)} pilares, {len(ed.vigas)} vigas, {len(ed.lajes)} lajes.")
        self._atualizar_tudo()

    # ------------------------------------------------------------ desenho com o mouse
    def definir_ferramenta(self, nome: str) -> None:
        self.ferramenta, self._pendente = nome, None
        for n, b in self.botoes_ferr.items():
            b.setChecked(n == nome)
        dicas = {"Selecionar": "clique num elemento.", "Pilar": "clique onde ficará o pilar.", "Viga": "clique em dois pilares alinhados.",
                 "Laje": "clique em dois cantos opostos.", "Apagar": "clique no elemento a apagar."}
        self.rotulo_status.setText(f"{nome}: {dicas[nome]}")

    def _snap(self, x: float, y: float) -> tuple[float, float]:
        sx = [p.x for p in self.ed.pilares]
        sy = [p.y for p in self.ed.pilares]
        x = min(sx, key=lambda c: abs(c - x)) if sx and min(abs(c - x) for c in sx) <= TOL_SNAP else round(x / PASSO) * PASSO
        y = min(sy, key=lambda c: abs(c - y)) if sy and min(abs(c - y) for c in sy) <= TOL_SNAP else round(y / PASSO) * PASSO
        return x, y

    def clicar(self, x: float, y: float) -> None:
        self._com_historico(self._clicar_interno, x, y)

    def _clicar_interno(self, x: float, y: float) -> None:
        """Trata um clique na planta (coordenadas em metros) conforme a ferramenta; erros viram mensagem."""
        try:
            alvo = pv.elemento_mais_proximo(self.ed, x, y)
            if self.ferramenta == "Selecionar":
                self.selecao = alvo[1] if alvo else None
                self.rotulo_status.setText(f"Selecionado: {alvo[0]} {alvo[1]}." if alvo else "Nada selecionado.")
            elif self.ferramenta == "Pilar":
                sx, sy = self._snap(x, y)
                p = pv.adicionar_pilar(self.ed, sx, sy, self.campo_bx.value() / 100, self.campo_by.value() / 100)
                self.rotulo_status.setText(f"Pilar {p.nome} em ({p.x:g}; {p.y:g}).")
            elif self.ferramenta == "Viga":
                if not alvo or alvo[0] != "pilar":
                    raise ValueError("Clique sobre um pilar.")
                if self._pendente is None:
                    self._pendente = alvo[1]
                    self.rotulo_status.setText(f"Viga: primeiro pilar {alvo[1]}; clique no segundo.")
                else:
                    v = pv.adicionar_viga(self.ed, self._pendente, alvo[1], self.campo_bv.value() / 100, self.campo_hv.value() / 100)
                    self._pendente = None
                    self.rotulo_status.setText(f"Viga {v.nome} criada.")
            elif self.ferramenta == "Laje":
                sx, sy = self._snap(x, y)
                if self._pendente is None:
                    self._pendente = (sx, sy)
                    self.rotulo_status.setText(f"Laje: primeiro canto ({sx:g}; {sy:g}); clique no canto oposto.")
                else:
                    x0, y0 = self._pendente
                    self._pendente = None
                    l_ = pv.adicionar_laje(self.ed, x0, y0, sx, sy, self.campo_hl.value() / 100)
                    self.rotulo_status.setText(f"Laje {l_.nome} criada.")
            elif self.ferramenta == "Apagar":
                if not alvo:
                    raise ValueError("Nada para apagar neste ponto.")
                tipo = pv.remover(self.ed, alvo[1])
                self.rotulo_status.setText(f"{tipo.capitalize()} {alvo[1]} removido(a).")
        except ValueError as e:
            self._pendente = None
            self.rotulo_status.setText(str(e))
        self.resultado = None
        self._atualizar_tudo()

    # ------------------------------------------------------------ desenhos
    def redesenhar_planta(self) -> None:
        self.canvas_planta.redesenhar()

    def redesenhar_iso(self) -> None:
        if not self.ed.pilares:
            self.ax_iso.clear()
            self.canvas_iso.draw_idle()
            return
        desenhar_isometrica(self.ax_iso, self.ed, self.resultado, self.campo_colorir.isChecked())
        self.canvas_iso.draw_idle()

    def _atualizar_tudo(self) -> None:
        self._atualizar_tabelas()
        self.redesenhar_planta()
        self.redesenhar_iso()
        self._mostrar_resultado()

    # ------------------------------------------------------------ resultados
    def definir_resultado(self, res) -> None:
        self.resultado = res
        self._mostrar_resultado()
        self.redesenhar_iso()

    def _mostrar_resultado(self) -> None:
        res = self.resultado
        if res is None:
            self._preencher(self.tab_res, [], False)
            self._preencher(self.tab_fund, [], False)
            self.ax_fund.clear()
            self.canvas_fund.draw_idle()
            return
        self._preencher(self.tab_res, [(e.pavimento, e.tipo, e.nome, "OK" if e.ok else "NÃO ATENDE", e.resumo if e.ok else (e.erro or e.resumo))
                                       for e in sorted(res.elementos, key=lambda e: (e.pavimento, e.tipo, e.nome))], False)
        self._preencher(self.tab_fund, [(f.tipo, ", ".join(f.pilares), f.descricao, "OK" if f.ok else "REVISAR", f.obs) for f in res.fundacoes], False)
        desenhar_fundacoes(self.ax_fund, self.ed, res.fundacoes)
        self.canvas_fund.draw_idle()

    def _ao_clicar_resultado(self, linha: int, _coluna: int) -> None:
        it = self.tab_res.item(linha, 2)
        if it is not None:
            self.elemento_selecionado.emit(it.text())

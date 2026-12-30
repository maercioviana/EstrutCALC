"""Área de lançamento: começa em branco; importa uma base DWG/DXF ou lança do zero eixos, pavimentos, pilares, vigas e lajes."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QFrame, QGridLayout,
                               QGroupBox, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPushButton,
                               QScrollArea, QSlider, QSplitter, QTabWidget, QVBoxLayout, QWidget)

from estrutcalc.cad import base as cad_base
from estrutcalc.cad import geom as g
from estrutcalc.cad.dxf_io import UNIDADES
from estrutcalc.cad.modelo import Desenho
from estrutcalc.core import correcoes as cr
from estrutcalc.core import modelo_estrutural as me
from estrutcalc.core import pavimento as pv
from estrutcalc.core.desenho_pavimento import cor_aproveitamento
from estrutcalc.design.fundacoes2 import TIPOS_ESTACA
from estrutcalc.ui.dialogos_lancamento import DialogoCorrecoes, DialogoElemento, campo as _spin
from estrutcalc.ui.tela_planta import TelaPlanta

FERRAMENTAS = ("Selecionar", "Pilar", "Viga", "Laje", "Apagar")
EIXO = "Eixo por parede"
CORTE = "Corte"
DICAS = {EIXO: "clique dentro de uma parede e depois num segundo ponto. Ortogonal (F8) ligado: vertical ou horizontal; desligado: liga os dois centros.",
         CORTE: "clique em dois pontos por onde o corte passa.",
         "Selecionar": "clique num elemento (Shift soma à seleção); duplo clique edita.",
         "Pilar": "clique onde ficará o pilar; botão direito ou Esc encerra.",
         "Viga": "clique nos pilares em sequência; botão direito ou Esc encerra.", "Laje": "clique em dois cantos opostos; botão direito ou Esc encerra.",
         "Apagar": "clique no elemento a apagar; botão direito ou Esc encerra.", "Calibrar": "clique em dois pontos da base com distância conhecida.",
         "Alinhar": "clique em dois pontos da base que devem ficar na horizontal ou na vertical."}
TOL_ALINHAMENTO_PILAR = 0.05        # pilar clicado quase na linha de outro (ou de um eixo) é alinhado a ele
HISTORICO = 100


def _numeros(texto: str) -> list:
    """'5; 4,5; 3' ou '5 4.5 3' -> [5.0, 4.5, 3.0]"""
    saida = []
    for t in texto.replace(";", " ").split():
        try:
            saida.append(float(t.replace(",", ".")))
        except ValueError:
            raise ValueError(f'O vão "{t}" não é um número válido.') from None
    return saida


def _botao(texto: str, fn, layout=None) -> QPushButton:
    b = QPushButton(texto)
    b.clicked.connect(lambda _=False: fn())
    if layout is not None:
        layout.addWidget(b)
    return b


def _linha(*widgets) -> QWidget:
    w = QWidget()
    h = QHBoxLayout(w)
    h.setContentsMargins(0, 0, 0, 0)
    for x in widgets:
        h.addWidget(QLabel(x) if isinstance(x, str) else x)
    return w


class DialogoUnidade(QDialog):
    """Confirma a unidade da base antes de usá-la, mostrando o tamanho que a planta terá."""

    def __init__(self, largura: float, altura: float, declarado: float | None, mover: bool, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Unidade da base")
        self.combo = QComboBox()
        for nome, k in UNIDADES.items():
            self.combo.addItem(nome, k)
        achado = next((n for n, k in UNIDADES.items() if declarado and abs(k - declarado) < 1e-6), None)
        self.combo.setCurrentText(achado or "m")
        self.rotulo = QLabel()
        self.chk_origem = QCheckBox("Mover o canto inferior esquerdo da base para a origem")
        self.chk_origem.setChecked(mover)
        origem = "O arquivo não declara a unidade: escolha a correta." if declarado is None else (
            f"Unidade declarada no arquivo: {achado}." if achado else f"O arquivo declara uma unidade incomum ({declarado:g} m).")
        if declarado and not achado:
            self.combo.addItem("do arquivo", declarado)
            self.combo.setCurrentText("do arquivo")
        botoes = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        f = QFormLayout(self)
        f.addRow(QLabel(origem))
        f.addRow("1 unidade do desenho =", self.combo)
        f.addRow("A planta terá", self.rotulo)
        f.addRow(self.chk_origem)
        f.addRow(QLabel("Depois é possível acertar a escala com “Calibrar por dois pontos”."))
        f.addRow(botoes)
        self.combo.currentIndexChanged.connect(lambda _=0: self.rotulo.setText(f"{largura * self.fator():.2f} × {altura * self.fator():.2f} m"))
        self.rotulo.setText(f"{largura * self.fator():.2f} × {altura * self.fator():.2f} m")

    def fator(self) -> float:
        return self.combo.currentData()


class PainelLancamento(QWidget):
    modelo_alterado = Signal()
    calcular_pedido = Signal()
    erro = Signal(str)
    atualizado = Signal()                         # qualquer redesenho: o guia confere os passos
    base_calibrada = Signal()
    corte_definido = Signal(tuple, tuple)
    vistas_pedido = Signal()

    def __init__(self):
        super().__init__()
        self.interativo = True
        self.modelo = me.Modelo()
        self.base: Desenho | None = None
        self.atual = 0
        self.ferramenta = "Selecionar"
        self.selecao: list = []
        self.cores: dict = {}                     # nome -> cor do último cálculo do pavimento atual
        self.resultado = None
        self.alterado = False
        self.iniciado = False                     # sai da tela inicial
        self._pendente = None
        self._passado: list = []
        self._futuro: list = []
        self._escrevendo = False

        self.tela = TelaPlanta()
        self.tela.clicado.connect(self.clicar)
        self.tela.duplo_clique.connect(self.editar_no_ponto)
        self.tela.movido.connect(self.mover_cursor)
        self.tela.tecla.connect(self.tecla)

        abas = QTabWidget()
        abas.addTab(self._rolagem(self._aba_lancar()), "Lançar")
        abas.addTab(self._rolagem(self._aba_pavimentos()), "Pavimentos")
        abas.addTab(self._rolagem(self._aba_base()), "Base")
        abas.addTab(self._rolagem(self._aba_geral()), "Geral")
        abas.setMinimumWidth(max(340, abas.widget(0).widget().minimumSizeHint().width() + 40))   # sem cortar os campos
        self.abas_lado = abas

        direita = QWidget()
        v = QVBoxLayout(direita)
        v.setContentsMargins(0, 0, 0, 0)
        barra = QHBoxLayout()
        _botao("Desfazer", self.desfazer, barra)
        _botao("Refazer", self.refazer, barra)
        _botao("Zoom extensão", self.tela.zoom_extensao, barra)
        self.chk_snap = QCheckBox("Captura (F3)")
        self.chk_snap.setChecked(True)
        self.chk_snap.toggled.connect(lambda x: setattr(self.tela, "snap_ativo", x))
        self.chk_ortho = QCheckBox("Ortogonal (F8)")
        self.chk_ortho.toggled.connect(lambda x: setattr(self.tela, "ortho", x))
        barra.addWidget(self.chk_snap)
        barra.addWidget(self.chk_ortho)
        barra.addStretch(1)
        self.rotulo_pav = QLabel()
        self.rotulo_coord = QLabel()
        barra.addWidget(self.rotulo_pav)
        barra.addWidget(self.rotulo_coord)
        v.addLayout(barra)

        pilha = QWidget()
        grade = QGridLayout(pilha)
        grade.setContentsMargins(0, 0, 0, 0)
        grade.addWidget(self.tela, 0, 0)
        self.inicio = self._cartao_inicial()
        grade.addWidget(self.inicio, 0, 0, Qt.AlignCenter)
        v.addWidget(pilha, 1)
        self.rotulo_status = QLabel()
        self.rotulo_status.setWordWrap(True)
        v.addWidget(self.rotulo_status)
        self.lista_avisos = QListWidget()
        self.lista_avisos.setMaximumHeight(110)
        self.lista_avisos.itemClicked.connect(self._ao_clicar_aviso)
        self.lista_avisos.hide()
        v.addWidget(self.lista_avisos)

        divisor = QSplitter()
        divisor.addWidget(abas)
        divisor.addWidget(direita)
        divisor.setStretchFactor(1, 1)
        raiz = QHBoxLayout(self)
        raiz.addWidget(divisor)
        self.definir_ferramenta("Selecionar")
        self._atualizar_tudo()

    # ------------------------------------------------------------ construção
    @staticmethod
    def _rolagem(w: QWidget) -> QScrollArea:
        s = QScrollArea()
        s.setWidgetResizable(True)
        s.setWidget(w)
        return s

    def _cartao_inicial(self) -> QFrame:
        c = QFrame()
        c.setFrameShape(QFrame.StyledPanel)
        c.setAutoFillBackground(True)
        v = QVBoxLayout(c)
        v.setContentsMargins(28, 22, 28, 22)
        v.addWidget(QLabel("<h2>Projeto em branco</h2>Como deseja começar?"))
        self.botao_importar = _botao("Importar base de arquitetura (DWG ou DXF)…", self.dialogo_base, v)
        self.botao_zero = _botao("Lançar a estrutura do zero", self.comecar_do_zero, v)
        v.addWidget(QLabel("Para abrir um projeto salvo, use Arquivo ▸ Abrir."))
        return c

    def _aba_lancar(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        eixos = QGroupBox("1. Grade de eixos (vãos em m, separados por ;)")
        f = QFormLayout(eixos)
        f.setRowWrapPolicy(QFormLayout.WrapAllRows)      # rótulo em cima: cabe na largura do painel
        self.combo_sequencia = QComboBox()
        self.combo_sequencia.addItem("Verticais 1, 2, 3 · horizontais A, B, C", "y")
        self.combo_sequencia.addItem("Verticais A, B, C · horizontais 1, 2, 3", "x")
        self.campo_vaos_x, self.campo_vaos_y = QLineEdit(), QLineEdit()
        self.campo_vaos_x.setPlaceholderText("ex.: 4; 3,5; 4")
        self.campo_vaos_y.setPlaceholderText("ex.: 5; 3")
        f.addRow("Sequência", self.combo_sequencia)
        f.addRow("Vãos entre eixos verticais", self.campo_vaos_x)
        f.addRow("Vãos entre eixos horizontais", self.campo_vaos_y)
        f.addRow(_botao("Criar / substituir eixos", self.criar_eixos))
        b = _botao("Eixo pelo centro das paredes (2 cliques)", lambda: self.definir_ferramenta(EIXO))
        b.setCheckable(True)
        b.setToolTip("Precisa de uma base importada. Ortogonal (F8) ligado: eixo vertical ou horizontal; desligado: em qualquer ângulo.")
        self.botoes = {EIXO: b}
        f.addRow(b)
        self.lista_eixos = QListWidget()
        self.lista_eixos.setMaximumHeight(90)
        self.lista_eixos.setSelectionMode(QListWidget.ExtendedSelection)
        self.lista_eixos.itemDoubleClicked.connect(lambda _: self._dialogo_nome_eixo())
        f.addRow("Eixos lançados (duplo clique renomeia)", self.lista_eixos)
        f.addRow(_botao("Apagar eixos marcados na lista", self.apagar_eixos))
        v.addWidget(eixos)
        grade = QGridLayout()
        for n, nome in enumerate(FERRAMENTAS):
            b = _botao(nome, lambda nome=nome: self.definir_ferramenta(nome))
            b.setCheckable(True)
            self.botoes[nome] = b
            grade.addWidget(b, n // 3, n % 3)
        v.addLayout(grade)

        caixa = QGroupBox("Seções dos novos elementos e da seleção (cm)")
        f = QFormLayout(caixa)
        self.campo_bx, self.campo_by = _spin(14, 200, 20, 0), _spin(14, 200, 30, 0)
        self.campo_bv, self.campo_hv = _spin(10, 100, 15, 0), _spin(20, 200, 40, 0, 5)
        self.campo_hl = _spin(6, 40, 10, 0)
        self.chk_alvenaria = QCheckBox("com alvenaria em cima")
        f.addRow("Pilar bx × by", _linha(self.campo_bx, "×", self.campo_by))
        self.campo_ang = _spin(-180, 180, 0, 1, 5)
        self.campo_ang.setToolTip("Sentido anti-horário. Vale para os próximos pilares e, com “Aplicar seções”, para os selecionados. 90° troca bx e by.")
        f.addRow("Giro do pilar (°)", self.campo_ang)
        f.addRow("Viga b × h", _linha(self.campo_bv, "×", self.campo_hv))
        f.addRow("", self.chk_alvenaria)
        f.addRow("Laje: espessura", self.campo_hl)
        self.rotulo_selecao = QLabel("Nada selecionado.")
        self.rotulo_selecao.setWordWrap(True)
        f.addRow(self.rotulo_selecao)
        self.botao_aplicar = _botao("Aplicar seções à seleção", self.aplicar_secoes)
        f.addRow(self.botao_aplicar)
        self.botao_girar = _botao("Girar pilares selecionados 90°", self.girar_pilares)
        f.addRow(self.botao_girar)
        self.campo_px, self.campo_py = _spin(-10000, 10000, 0, 3, 0.05), _spin(-10000, 10000, 0, 3, 0.05)
        self.linha_posicao = _linha("x", self.campo_px, "y", self.campo_py, _botao("Mover", self.mover_selecionado))
        f.addRow("Posição (m)", self.linha_posicao)
        v.addWidget(caixa)

        _botao("Verificar modelo", self.verificar, v)
        _botao("Corrigir problemas (pede sua autorização)…", self.dialogo_correcoes, v)
        _botao("Vistas: 3D, elevações e corte", self.vistas_pedido.emit, v)
        _botao("Calcular estrutura (F5)", self.calcular_pedido.emit, v)
        v.addStretch(1)
        return w

    def _aba_pavimentos(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.addWidget(QLabel("De baixo para cima:"))
        self.lista_pav = QListWidget()
        self.lista_pav.currentRowChanged.connect(self._ao_trocar_pavimento)
        v.addWidget(self.lista_pav)
        _botao("Copiar para um novo pavimento acima", self.copiar_pavimento, v)
        _botao("Novo pavimento vazio acima", self.novo_pavimento, v)
        _botao("Remover pavimento", self.remover_pavimento, v)
        caixa = QGroupBox("Pavimento atual")
        f = QFormLayout(caixa)
        self.campo_nome_pav = QLineEdit()
        self.campo_pe = _spin(2, 8, 3, 2, 0.1)
        self.campo_g, self.campo_q = _spin(0, 50, 1.5, 2, 0.1), _spin(0, 50, 2, 2, 0.5)
        f.addRow("Nome", self.campo_nome_pav)
        f.addRow("Pé-direito (m)", self.campo_pe)
        f.addRow("g adicional (kN/m²)", self.campo_g)
        f.addRow("q (kN/m²)", self.campo_q)
        v.addWidget(caixa)
        self.campo_nome_pav.editingFinished.connect(self._ao_editar_pavimento)
        for c in (self.campo_pe, self.campo_g, self.campo_q):
            c.setKeyboardTracking(False)                       # só vale ao terminar de digitar
            c.valueChanged.connect(lambda _=0.0: self._ao_editar_pavimento())
        v.addStretch(1)
        return w

    def _aba_base(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        _botao("Importar base (DWG ou DXF)…", self.dialogo_base, v)
        _botao("Calibrar escala por dois pontos", lambda: self.definir_ferramenta("Calibrar"), v)
        _botao("Alinhar por dois pontos", lambda: self.definir_ferramenta("Alinhar"), v)
        _botao("Remover base", self.remover_base, v)
        self.opacidade = QSlider(Qt.Horizontal)
        self.opacidade.setRange(10, 100)
        self.opacidade.setValue(50)
        self.opacidade.valueChanged.connect(lambda x: self.tela.esmaecer(x / 100))
        v.addWidget(_linha("Intensidade", self.opacidade))
        v.addWidget(QLabel("Camadas da base:"))
        self.lista_camadas = QListWidget()
        self.lista_camadas.itemChanged.connect(self._ao_marcar_camada)
        v.addWidget(self.lista_camadas, 1)
        return w

    def _aba_geral(self) -> QWidget:
        w = QWidget()
        f = QFormLayout(w)
        self.campo_nome = QLineEdit()
        self.campo_fck = _spin(20, 50, 25, 0, 5)
        self.combo_classe = QComboBox()
        self.combo_classe.addItems(["I", "II", "III", "IV"])
        self.campo_gamma_alv = _spin(5, 25, 14, 1)
        self.campo_sigma = _spin(0.01, 5, 0.25, 3, 0.05)
        self.chk_estacas = QCheckBox("Fundação em estacas")
        self.campo_carga_est = _spin(10, 20000, 600, 0, 50)
        self.campo_diam_est = _spin(10, 200, 30, 0, 5)
        self.combo_tipo_est = QComboBox()
        self.combo_tipo_est.addItems(list(TIPOS_ESTACA))
        for rotulo, c in (("Nome", self.campo_nome), ("fck (MPa)", self.campo_fck), ("Agressividade (classe)", self.combo_classe),
                          ("Peso da alvenaria (kN/m³)", self.campo_gamma_alv), ("Tensão adm. do solo (MPa)", self.campo_sigma),
                          ("", self.chk_estacas), ("Carga adm. da estaca (kN)", self.campo_carga_est),
                          ("Diâmetro da estaca (cm)", self.campo_diam_est), ("Tipo de estaca", self.combo_tipo_est)):
            f.addRow(rotulo, c)
        self.campo_nome.editingFinished.connect(self._ao_editar_geral)
        for c in (self.campo_fck, self.campo_gamma_alv, self.campo_sigma, self.campo_carga_est, self.campo_diam_est):
            c.setKeyboardTracking(False)
            c.valueChanged.connect(lambda _=0.0: self._ao_editar_geral())
        for c in (self.combo_classe, self.combo_tipo_est):
            c.currentIndexChanged.connect(lambda _=0: self._ao_editar_geral())
        self.chk_estacas.toggled.connect(lambda _=False: self._ao_editar_geral())
        return w

    # ------------------------------------------------------------ histórico
    def _editar(self, fn) -> bool:
        """Executa uma alteração do modelo como um passo de desfazer; erro de validação vira mensagem e nada muda."""
        antes = me.para_dict(self.modelo)
        try:
            fn()
        except ValueError as e:
            self.modelo = me.de_dict(antes)
            self._pendente = None
            self._atualizar_tudo()
            self.avisar(str(e))
            return False
        if me.para_dict(self.modelo) != antes:
            self._passado = (self._passado + [antes])[-HISTORICO:]
            self._futuro.clear()
            self._mudou()
        self._atualizar_tudo()
        return True

    def _mudou(self) -> None:
        self.alterado, self.resultado, self.cores = True, None, {}
        self.modelo_alterado.emit()

    def _voltar(self, origem: list, destino: list) -> None:
        if not origem:
            return
        destino.append(me.para_dict(self.modelo))
        self.modelo = me.de_dict(origem.pop())
        self.atual = min(self.atual, len(self.modelo.pavimentos) - 1)
        self.selecao, self._pendente = [], None
        self._mudou()
        self._atualizar_tudo()

    def desfazer(self) -> None:
        self._voltar(self._passado, self._futuro)

    def refazer(self) -> None:
        self._voltar(self._futuro, self._passado)

    # ------------------------------------------------------------ mensagens e atualização
    def avisar(self, texto: str) -> None:
        self.rotulo_status.setText(texto)

    def comecar_do_zero(self) -> None:
        self.iniciado = True
        self.inicio.hide()
        self.definir_ferramenta("Pilar")
        self.tela.zoom_extensao()
        self.abas_lado.setCurrentIndex(0)
        self.campo_vaos_x.setFocus()
        self.avisar("Comece pela grade de eixos (escolha a sequência e informe os vãos) ou clique na tela para lançar pilares sem grade.")

    def definir_ferramenta(self, nome: str) -> None:
        if nome in ("Calibrar", "Alinhar", EIXO) and self.base is None:
            for n, b in self.botoes.items():
                b.setChecked(n == self.ferramenta)
            self.avisar("Importe uma base primeiro.")
            return
        self.ferramenta, self._pendente = nome, None
        for n, b in self.botoes.items():
            b.setChecked(n == nome)
        self.tela.setCursor(Qt.ArrowCursor if nome == "Selecionar" else Qt.CrossCursor)
        self.tela.previa((0, 0))
        self.avisar(f"{nome}: {DICAS[nome]}")

    def _atualizar_tudo(self) -> None:
        self._escrevendo = True
        m = self.modelo
        pav = m.pavimentos[self.atual]
        self.lista_pav.clear()
        for i, p in enumerate(m.pavimentos):
            self.lista_pav.addItem(f"{p.nome}  (topo a {m.nivel(i):.2f} m: {len(p.pilares)} P, {len(p.vigas)} V, {len(p.lajes)} L)")
        self.lista_pav.setCurrentRow(self.atual)
        self.campo_nome_pav.setText(pav.nome)
        self.campo_pe.setValue(pav.pe_direito)
        self.campo_g.setValue(pav.g)
        self.campo_q.setValue(pav.q)
        p = m.parametros
        self.campo_nome.setText(p["nome"])
        self.campo_fck.setValue(p["fck_MPa"])
        self.combo_classe.setCurrentText(p["classe"])
        self.campo_gamma_alv.setValue(p["gamma_alvenaria"])
        self.campo_sigma.setValue(p["sigma_adm_MPa"])
        self.chk_estacas.setChecked(p["usar_estacas"])
        self.campo_carga_est.setValue(p["carga_adm_estaca"])
        self.campo_diam_est.setValue(p["diam_estaca"] * 100)
        self.combo_tipo_est.setCurrentText(p["tipo_estaca"])
        self.lista_eixos.clear()
        for e in m.eixos:
            onde = {"x": f"x = {e.pos:.3f} m", "y": f"y = {e.pos:.3f} m"}.get(e.direcao) or f"inclinado, {g.angulo(e.p1, e.p2) % 180:.1f}°"
            self.lista_eixos.addItem(f"{e.nome}   ({onde})")
        self._escrevendo = False
        self.rotulo_pav.setText(f"{pav.nome}   ")
        nomes = {e.nome for e in pav.pilares + pav.vigas + pav.lajes}
        self.selecao = [n for n in self.selecao if n in nomes]
        self._mostrar_selecao()
        self.inicio.setVisible(not self.iniciado and m.vazio and self.base is None)
        self.redesenhar()

    def redesenhar(self) -> None:
        self.tela.desenhar_modelo(self.modelo, self.atual, self.selecao, self.cores)
        self.atualizado.emit()

    # ------------------------------------------------------------ pavimentos e parâmetros
    def _ao_trocar_pavimento(self, linha: int) -> None:
        if self._escrevendo or linha < 0 or linha == self.atual:
            return
        self.atual, self.selecao, self._pendente = linha, [], None
        self._colorir()
        self._atualizar_tudo()

    def _ao_editar_pavimento(self) -> None:
        if self._escrevendo:
            return
        pav = self.modelo.pavimentos[self.atual]
        valores = (self.campo_nome_pav.text().strip() or pav.nome, self.campo_pe.value(), self.campo_g.value(), self.campo_q.value())

        def f():
            p = self.modelo.pavimentos[self.atual]
            p.nome, p.pe_direito, p.g, p.q = valores
        self._editar(f)

    def _ao_editar_geral(self) -> None:
        if self._escrevendo:
            return
        valores = {"nome": self.campo_nome.text().strip() or "Estrutura 1", "fck_MPa": self.campo_fck.value(), "classe": self.combo_classe.currentText(),
                   "gamma_alvenaria": self.campo_gamma_alv.value(), "sigma_adm_MPa": self.campo_sigma.value(), "usar_estacas": self.chk_estacas.isChecked(),
                   "carga_adm_estaca": self.campo_carga_est.value(), "diam_estaca": round(self.campo_diam_est.value() / 100, 4),
                   "tipo_estaca": self.combo_tipo_est.currentText()}
        self._editar(lambda: self.modelo.parametros.update(valores))

    def copiar_pavimento(self) -> None:
        def f():
            self.atual = me.copiar_pavimento(self.modelo, self.atual)
        self._editar(f)

    def novo_pavimento(self) -> None:
        def f():
            self.atual = me.copiar_pavimento(self.modelo, self.atual)
            p = self.modelo.pavimentos[self.atual]
            p.pilares, p.vigas, p.lajes = [], [], []
        self._editar(f)

    def remover_pavimento(self) -> None:
        def f():
            me.remover_pavimento(self.modelo, self.atual)
            self.atual = max(0, min(self.atual, len(self.modelo.pavimentos) - 1))
        self._editar(f)

    def criar_eixos(self) -> None:
        def f():
            me.definir_eixos(self.modelo, _numeros(self.campo_vaos_x.text()), _numeros(self.campo_vaos_y.text()),
                             letras_em=self.combo_sequencia.currentData())
        if self._editar(f) and self.modelo.eixos:
            self.iniciado = True
            self.inicio.hide()
            self.tela.zoom_extensao()
            self.avisar(f"{len(self.modelo.eixos)} eixo(s) criado(s) a partir da origem.")

    def _eixo_no_cursor(self, x: float, y: float):
        """(parede sob o cursor, eixo que o segundo clique criaria ali). Levanta ValueError se não dá para criar."""
        parede = cad_base.parede_em(self.tela.indice, (x, y), self.tela.tol())
        if self._pendente is None:
            return parede, None
        return parede, me.eixo_das_paredes(self._pendente, (x, y), parede, self.chk_ortho.isChecked())

    def _lancar_eixo(self, x: float, y: float) -> None:
        try:
            parede, eixo = self._eixo_no_cursor(x, y)
        except ValueError as e:                                # o primeiro ponto continua valendo
            self.avisar(str(e))
            return
        if self._pendente is None:
            self._pendente = parede
            self.avisar(f"Parede de {parede.espessura * 100:.1f} cm: clique no segundo ponto do eixo." if parede else me.SEM_PAREDE)
            return
        self._pendente = None
        if self._editar(lambda: me.adicionar_eixo(self.modelo, eixo, self.combo_sequencia.currentData())):
            self.avisar(f"Eixo {eixo.nome} criado; clique na próxima parede; botão direito ou Esc encerra.")

    def _previa_eixo(self, x: float, y: float) -> None:
        try:
            parede, eixo = self._eixo_no_cursor(x, y)
        except ValueError:
            parede, eixo = None, None
        ponto = parede.centro if parede else (x, y)
        if eixo:
            a, b = self._pendente.centro, ponto                # a prévia corre sobre a reta que será criada
            de, ate = (g.pe_da_perpendicular(q, *me.reta(eixo)) for q in (a, b))
            self.tela.previa(ate, "eixo", de)
        else:
            self.tela.previa(ponto, "eixo" if parede else None, self._pendente.centro if self._pendente else None)

    def _dialogo_nome_eixo(self) -> None:
        i = self.lista_eixos.currentRow()
        nome, ok = QInputDialog.getText(self, "Nome do eixo", "Nome:", text=self.modelo.eixos[i].nome)
        if ok:
            self._editar(lambda: me.renomear_eixo(self.modelo, i, nome))

    def apagar_eixos(self) -> None:
        marcados = {self.lista_eixos.row(item) for item in self.lista_eixos.selectedItems()}
        if not marcados:
            self.avisar("Marque na lista os eixos a apagar.")
            return

        def f():
            self.modelo.eixos = [e for i, e in enumerate(self.modelo.eixos) if i not in marcados]
        self._editar(f)

    # ------------------------------------------------------------ cliques na tela
    def _base_do_elastico(self):
        if self._pendente is None:
            return None
        if self.ferramenta == "Viga":
            p = next((p for p in self.modelo.pavimentos[self.atual].pilares if p.nome == self._pendente), None)
            if p is None:                                      # o pilar inicial sumiu (outro pavimento, apagado)
                self._pendente = None
                return None
            return (p.x, p.y)
        return self._pendente

    def mover_cursor(self, x: float, y: float) -> None:
        if self.ferramenta == EIXO:
            self.rotulo_coord.setText(f"x = {x:.3f}   y = {y:.3f} m")
            self._previa_eixo(x, y)
            return
        base = self._base_do_elastico()
        p, tipo = self.tela.ponto_efetivo((x, y), base)
        self.rotulo_coord.setText(f"x = {p[0]:.3f}   y = {p[1]:.3f} m")
        contorno = None
        if self.ferramenta == "Pilar":
            contorno = pv.cantos_retangulo(*p, self.campo_bx.value() / 100, self.campo_by.value() / 100, self.campo_ang.value())
        self.tela.previa(p, tipo if self.ferramenta not in ("Selecionar", "Apagar") else None, base, self.ferramenta == "Laje", contorno)

    def tecla(self, nome: str) -> None:
        if nome == "esc":
            self.selecao = []
            self.definir_ferramenta("Selecionar")              # terminou o comando: a seta de edição fica disponível
            self._atualizar_tudo()
        elif nome == "delete":
            self.apagar_selecao()
        elif nome == "f3":
            self.chk_snap.toggle()
        elif nome == "f8":
            self.chk_ortho.toggle()

    def clicar(self, x: float, y: float, somar: bool = False) -> None:
        planta = self.modelo.planta(self.atual)
        f = self.ferramenta
        if f in ("Selecionar", "Apagar"):
            alvo = pv.elemento_mais_proximo(planta, x, y, self.tela.tol())
            if f == "Selecionar":
                nome = alvo[1] if alvo else None
                if somar:
                    self.selecao = [n for n in self.selecao if n != nome] if nome in self.selecao else self.selecao + ([nome] if nome else [])
                else:
                    self.selecao = [nome] if nome else []
                self._mostrar_selecao()
                self.redesenhar()
            elif alvo:
                self._editar(lambda: pv.remover(self.modelo.planta(self.atual), alvo[1]))
            return
        if f == EIXO:
            self._lancar_eixo(x, y)
            return
        p, tipo = self.tela.ponto_efetivo((x, y), self._base_do_elastico())
        if f == "Pilar":
            self._lancar_pilar(*p, exato=tipo == "eixo")
        elif f == "Viga":
            self._lancar_viga(x, y, p)
        elif f == "Laje":
            self._lancar_laje(p)
        elif f == CORTE:
            self._lancar_corte(p)
        else:
            self._ajustar_base(p)

    def _lancar_corte(self, p) -> None:
        if self._pendente is None:
            self._pendente = p
            self.avisar("Corte: clique no segundo ponto.")
        elif g.dist(self._pendente, p) < 0.10:
            self.avisar("Os dois pontos do corte estão muito próximos: clique mais longe.")
        else:
            a = self._pendente
            self.definir_ferramenta("Selecionar")
            self.corte_definido.emit(a, p)

    def _alinhado(self, valor: float, direcao: str) -> float:
        cand = [e.pos for e in self.modelo.eixos if e.direcao == direcao]
        cand += [getattr(p, direcao) for pav in self.modelo.pavimentos for p in pav.pilares]
        perto = min(cand, key=lambda c: abs(c - valor), default=None)
        return perto if perto is not None and abs(perto - valor) <= TOL_ALINHAMENTO_PILAR else valor

    def _lancar_pilar(self, x: float, y: float, exato: bool = False) -> None:
        if not exato:                                          # sobre um eixo inclinado, alinhar tiraria o pilar do eixo
            x, y = self._alinhado(x, "x"), self._alinhado(y, "y")
        bx, by = self.campo_bx.value() / 100, self.campo_by.value() / 100
        criado, ang = [], self.campo_ang.value()
        if self._editar(lambda: criado.append(me.adicionar_pilar(self.modelo, self.atual, x, y, bx, by, ang))):
            self.avisar(f"Pilar {criado[0].nome} em ({criado[0].x:g}; {criado[0].y:g}) m.")

    def _lancar_viga(self, x: float, y: float, p) -> None:
        planta = self.modelo.planta(self.atual)
        alvo = pv.elemento_mais_proximo(planta, p[0], p[1], self.tela.tol())
        if not alvo or alvo[0] != "pilar":
            alvo = pv.elemento_mais_proximo(planta, x, y, self.tela.tol())
        if not alvo or alvo[0] != "pilar":
            self.avisar("Viga: clique sobre um pilar.")
            return
        if self._pendente is None:
            self._pendente = alvo[1]
            self.avisar(f"Viga: começa em {alvo[1]}; clique no próximo pilar.")
            return
        inicio, criada = self._pendente, []

        def f():
            v = pv.adicionar_viga(self.modelo.planta(self.atual), inicio, alvo[1], self.campo_bv.value() / 100, self.campo_hv.value() / 100)
            v.alvenaria = self.chk_alvenaria.isChecked()
            criada.append(v)
        if self._editar(f):
            self._pendente = alvo[1]
            self.avisar(f"Viga {criada[0].nome} criada; continue ou encerre com o botão direito.")

    def _lancar_laje(self, p) -> None:
        if self._pendente is None:
            self._pendente = p
            self.avisar("Laje: clique no canto oposto.")
            return
        (x0, y0), self._pendente = self._pendente, None
        criada = []
        if self._editar(lambda: criada.append(pv.adicionar_laje(self.modelo.planta(self.atual), x0, y0, p[0], p[1], self.campo_hl.value() / 100))):
            self.avisar(f"Laje {criada[0].nome} criada.")

    # ------------------------------------------------------------ seleção
    def _mostrar_selecao(self) -> None:
        pav = self.modelo.pavimentos[self.atual]
        unico = self.selecao[0] if len(self.selecao) == 1 else None
        pilar = next((p for p in pav.pilares if p.nome == unico), None)
        self.linha_posicao.setEnabled(pilar is not None)
        for b in (self.botao_aplicar, self.botao_girar):
            b.setEnabled(bool(self.selecao))
        if not self.selecao:
            self.rotulo_selecao.setText("Nada selecionado.")
            return
        texto = "Selecionado: " + ", ".join(self.selecao)
        e = next((e for e in pav.pilares + pav.vigas + pav.lajes if e.nome == unico), None)
        if isinstance(e, pv.PilarP):
            self.campo_bx.setValue(e.bx * 100)
            self.campo_by.setValue(e.by * 100)
            self.campo_ang.setValue(e.ang)
            self.campo_px.setValue(e.x)
            self.campo_py.setValue(e.y)
        elif isinstance(e, pv.VigaP):
            self.campo_bv.setValue(e.b * 100)
            self.campo_hv.setValue(e.h * 100)
            self.chk_alvenaria.setChecked(e.alvenaria)
            texto += f" ({e.p1}–{e.p2})"
        elif isinstance(e, pv.LajeP):
            self.campo_hl.setValue(e.h * 100)
            texto += f" ({e.x1 - e.x0:.2f} × {e.y1 - e.y0:.2f} m)"
        self.rotulo_selecao.setText(texto)

    def aplicar_secoes(self) -> None:
        valores = (self.campo_bx.value() / 100, self.campo_by.value() / 100, self.campo_bv.value() / 100, self.campo_hv.value() / 100,
                   self.chk_alvenaria.isChecked(), self.campo_hl.value() / 100, self.campo_ang.value())
        selecao = set(self.selecao)

        def f():
            pav = self.modelo.pavimentos[self.atual]
            bx, by, bv, hv, alv, hl, ang = valores
            for p in pav.pilares:
                if p.nome in selecao:
                    p.bx, p.by = bx, by
                    pv.definir_giro(p, ang)
            for v in pav.vigas:
                if v.nome in selecao:
                    v.b, v.h, v.alvenaria = bv, hv, alv
            for lj in pav.lajes:
                if lj.nome in selecao:
                    lj.h = hl
        self._editar(f)

    def girar_pilares(self) -> None:
        selecao = set(self.selecao)

        def f():
            for p in self.modelo.pavimentos[self.atual].pilares:
                if p.nome in selecao:
                    p.bx, p.by = p.by, p.bx
        self._editar(f)

    def editar_no_ponto(self, x: float, y: float) -> None:
        """Duplo clique com a seta: abre os dados do elemento sob o cursor."""
        if self.ferramenta != "Selecionar" or not self.interativo:
            return
        alvo = pv.elemento_mais_proximo(self.modelo.planta(self.atual), x, y, self.tela.tol())
        if alvo is None:
            return
        dialogo = DialogoElemento(self._elemento(alvo[1]), self)
        if dialogo.exec() == QDialog.Accepted:
            self.editar_elemento(alvo[1], dialogo.valores())

    def _elemento(self, nome: str):
        pav = self.modelo.pavimentos[self.atual]
        return next(e for e in pav.pilares + pav.vigas + pav.lajes if e.nome == nome)

    def editar_elemento(self, nome: str, valores: dict) -> bool:
        def f():
            v, e = dict(valores), self._elemento(nome)
            if "x" in v:
                x, y, ang = v.pop("x"), v.pop("y"), v.pop("ang")
                if (x, y) != (e.x, e.y):
                    me.mover_pilar(self.modelo, self.atual, nome, x, y)
            for chave, valor in v.items():
                setattr(e, chave, valor)
            if isinstance(e, pv.PilarP):
                pv.definir_giro(e, ang)
        return self._editar(f)

    def mover_selecionado(self) -> None:
        if len(self.selecao) == 1:
            nome, x, y = self.selecao[0], self.campo_px.value(), self.campo_py.value()
            self._editar(lambda: me.mover_pilar(self.modelo, self.atual, nome, x, y))

    def apagar_selecao(self) -> None:
        selecao = list(self.selecao)
        if not selecao:
            return

        def f():
            planta = self.modelo.planta(self.atual)
            for nome in selecao:
                if any(e.nome == nome for e in planta.pilares + planta.vigas + planta.lajes):
                    pv.remover(planta, nome)
        self.selecao = []
        self._editar(f)

    # ------------------------------------------------------------ base de arquitetura
    def dialogo_base(self) -> None:
        c, _ = QFileDialog.getOpenFileName(self, "Importar base de arquitetura", "", "Desenho CAD (*.dwg *.dxf)")
        if c:
            self.importar_base(c)

    def importar_base(self, caminho: str, fator: float | None = None, para_origem: bool | None = None) -> bool:
        """Lê o arquivo, confirma a unidade (diálogo, quando interativo e sem `fator`) e usa o desenho como base."""
        self.avisar("Lendo a base…")
        self.setCursor(Qt.WaitCursor)
        try:
            d, avisos = cad_base.abrir_base(caminho, 1.0)
        except ValueError as e:
            self.erro.emit(str(e))
            return False
        finally:
            self.unsetCursor()
        limites = d.limites()
        if limites is None:
            self.erro.emit("A base não tem nada visível para desenhar. " + " ".join(avisos))
            return False
        if para_origem is None:
            para_origem = self.modelo.vazio
        if fator is None and self.interativo:
            dlg = DialogoUnidade(limites[2] - limites[0], limites[3] - limites[1], d.fator_declarado, para_origem, self)
            if dlg.exec() != QDialog.Accepted:
                self.avisar("Importação cancelada.")
                return False
            fator, para_origem = dlg.fator(), dlg.chk_origem.isChecked()
        if fator is None:
            fator = d.fator_declarado or 1.0
            if d.fator_declarado is None:
                avisos.insert(0, "O arquivo não declara a unidade: foi assumido metro. Confira as medidas.")
        cad_base.transformar(d, lambda p: (p[0] * fator, p[1] * fator))
        if para_origem:
            cad_base.mover_para_origem(d)
        self.definir_base(d)
        b = d.limites()
        self._mostrar_avisos([(None, t) for t in avisos])
        self.avisar(f"Base importada: {len(d.entidades)} objeto(s), {b[2] - b[0]:.2f} × {b[3] - b[1]:.2f} m. Confira uma medida conhecida.")
        return True

    def definir_base(self, d: Desenho | None, ajustar_vista: bool = True) -> None:
        self.base = d
        self._escrevendo = True
        self.lista_camadas.clear()
        for c in (sorted(d.camadas.values(), key=lambda c: c.nome.lower()) if d else []):
            item = QListWidgetItem(c.nome)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked if c.visivel else Qt.Unchecked)
            self.lista_camadas.addItem(item)
        self._escrevendo = False
        self.tela.definir_base(d, self.opacidade.value() / 100)
        if d is not None:
            self.iniciado = True
            self.alterado = True
        self._atualizar_tudo()
        if ajustar_vista:
            self.tela.zoom_extensao()

    def _ao_marcar_camada(self, item) -> None:
        if self._escrevendo or self.base is None:
            return
        self.base.camadas[item.text()].visivel = item.checkState() == Qt.Checked
        self.tela.definir_base(self.base, self.opacidade.value() / 100)
        self.alterado = True

    def remover_base(self) -> None:
        if self.base is None:
            return
        if self.interativo and QMessageBox.question(self, "EstrutCALC", "Remover a base importada? Esta ação não pode ser desfeita "
                                                    "(o arquivo original não é alterado).") != QMessageBox.Yes:
            return
        self.definir_base(None)
        self.alterado = True

    def _ajustar_base(self, p) -> None:
        if self._pendente is None:
            self._pendente = p
            self.avisar(f"{self.ferramenta}: clique no segundo ponto.")
            return
        p1, self._pendente = self._pendente, None
        if self.ferramenta == "Alinhar":
            self.alinhar_base(p1, p)
        else:
            atual = g.dist(p1, p)
            valor, ok = QInputDialog.getDouble(self, "Calibrar", f"Distância real entre os pontos (m). Hoje mede {atual:.3f} m:", atual, 0.001, 100000, 3)
            if ok:
                self.calibrar_base(p1, p, valor)
        self.definir_ferramenta("Selecionar")

    def calibrar_base(self, p1, p2, distancia: float) -> None:
        try:
            k = cad_base.calibrar(self.base, p1, p2, distancia)
        except ValueError as e:
            self.erro.emit(str(e))
            return
        self.definir_base(self.base)
        self.base_calibrada.emit()
        extra = "" if self.modelo.vazio else " Os elementos já lançados NÃO mudaram de lugar: confira-os."
        self.avisar(f"Base reescalada por {k:.6g}.{extra}")

    def alinhar_base(self, p1, p2) -> None:
        try:
            ang = cad_base.alinhar(self.base, p1, p2)
        except ValueError as e:
            self.erro.emit(str(e))
            return
        self.definir_base(self.base, ajustar_vista=False)
        self.avisar(f"Base girada {ang:.3f}°.")

    # ------------------------------------------------------------ verificação e resultados
    def _mostrar_avisos(self, avisos: list) -> None:
        """`avisos`: (Aviso | None, texto)."""
        self.lista_avisos.clear()
        for a, texto in avisos:
            item = QListWidgetItem(("✖ " if a is not None and a.grave else "• ") + texto)
            item.setData(Qt.UserRole, None if a is None else (a.pavimento, a.elemento))
            self.lista_avisos.addItem(item)
        self.lista_avisos.setVisible(bool(avisos))

    def _ao_clicar_aviso(self, item) -> None:
        alvo = item.data(Qt.UserRole)
        if alvo is None:
            return
        self.atual = min(alvo[0], len(self.modelo.pavimentos) - 1)
        self.selecao = [alvo[1]] if alvo[1] else []
        self._colorir()
        self._atualizar_tudo()

    def verificar(self) -> list:
        avisos = me.verificar(self.modelo)
        self._mostrar_avisos([(a, a.texto) for a in avisos])
        graves = sum(a.grave for a in avisos)
        self.avisar("Modelo sem problemas encontrados." if not avisos else f"{graves} erro(s) e {len(avisos) - graves} aviso(s).")
        return avisos

    def dialogo_correcoes(self) -> None:
        propostas = cr.propor(self.modelo)
        resolvidos = {(p.pavimento, p.elemento) for p in propostas}
        sem = [a.texto for a in self.verificar() if (a.pavimento, a.elemento) not in resolvidos]
        if not propostas and not sem:
            self.avisar("Nenhum problema encontrado: não há o que corrigir.")
            return
        dialogo = DialogoCorrecoes(propostas, sem, self)
        if dialogo.exec() == QDialog.Accepted:
            self.aplicar_correcoes(dialogo.marcadas())

    def aplicar_correcoes(self, propostas: list) -> None:
        """Aplica só as propostas autorizadas, num único passo de desfazer."""
        novo, falhas = cr.aplicar(self.modelo, propostas)

        def f():
            self.modelo = novo
        self._editar(f)
        self.verificar()
        self.avisar(f"{len(propostas) - len(falhas)} correção(ões) aplicada(s); Ctrl+Z desfaz." + "".join(f" Não aplicada: {t}" for t in falhas))

    def definir_resultado(self, res) -> None:
        self.resultado = res
        self._colorir()
        avisos = [(a, a.texto) for a in me.verificar(self.modelo)] + [(None, t) for t in res.avisos]
        self._mostrar_avisos(avisos)
        self.redesenhar()
        ruins = [e.nome for e in res.elementos if not e.ok]
        self.avisar("Calculado: todos os elementos atendem." if not ruins else
                    f"Calculado: {len(ruins)} elemento(s) não atendem (em vermelho): {', '.join(ruins[:8])}{'…' if len(ruins) > 8 else ''}")

    def _colorir(self) -> None:
        self.cores = {e.nome.split("@")[0]: cor_aproveitamento(e.util, e.ok)
                      for e in (self.resultado.elementos if self.resultado else []) if e.pavimento == self.atual + 1}

    # ------------------------------------------------------------ projeto
    def para_dict(self) -> dict | None:
        if self.modelo.vazio and self.base is None:
            return None
        return {"estrutura": me.para_dict(self.modelo), "base": self.base.para_dict() if self.base else None}

    def de_dict(self, d: dict | None) -> None:
        """Carrega (ou, com None, limpa) o lançamento. Levanta ValueError se os dados estiverem danificados."""
        try:
            modelo = me.de_dict(d["estrutura"]) if d else me.Modelo()
            base = Desenho.de_dict(d["base"]) if d and d.get("base") else None
        except (KeyError, TypeError, AttributeError) as e:
            raise ValueError("O lançamento gravado no projeto está incompleto ou danificado.") from e
        self.modelo, self.atual, self.selecao, self._pendente = modelo, 0, [], None
        self._passado, self._futuro, self.resultado, self.cores = [], [], None, {}
        self.iniciado = d is not None
        self.campo_vaos_x.clear()
        self.campo_vaos_y.clear()
        letras_em = "x" if any(e.direcao == "x" and e.nome.isalpha() for e in modelo.eixos) or any(e.direcao == "y" and e.nome.isdigit() for e in modelo.eixos) else "y"
        self.combo_sequencia.setCurrentIndex(self.combo_sequencia.findData(letras_em))
        self._mostrar_avisos([])
        self.definir_base(base, ajustar_vista=False)
        self.definir_ferramenta("Selecionar")
        self.tela.zoom_extensao()
        self.alterado = False

    def showEvent(self, ev):
        super().showEvent(ev)
        if not getattr(self, "_vista_ajustada", False):
            self._vista_ajustada = True
            self.tela.zoom_extensao()
